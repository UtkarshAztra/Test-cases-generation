"""Step 5: writer (LLM) + deterministic case finishing (IDs, description, estimate)."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from testcase_gen.agent import rules
from testcase_gen.agent.check_rules import estimate_minutes
from testcase_gen.agent.knowledge import Knowledge
from testcase_gen.agent.llm import PROMPTS_DIR, render

AGENT_ONLY = ("outline_key", "description_parts", "saves_data", "irreversible", "wrong_signins",
              "known_defect_expect", "extra_minutes")
MODULE_BY_PAGE = {"login": "Authentication", "supply-protection": "Supply Protection"}


@dataclass
class StoryCtx:
    story: dict
    page_model: dict
    ui_map: dict
    plan: dict
    kn: Knowledge
    settings: dict
    examples_per_case: int = 3
    batch_size: int = 10
    previous: list[dict] = field(default_factory=list)
    registry: dict = field(default_factory=dict)

    @property
    def key(self) -> str:
        return self.story["key"]

    @property
    def label(self) -> str:
        return self.story["page_labels"][0]

    @property
    def acs(self) -> dict:
        return {a["id"]: a["text"] for a in self.story["acceptance_criteria"]}


# ---------------------------------------------------------------- finishing
def assemble_description(case_id: str, parts: dict, covers: list[str]) -> str:
    """Same layout as Phase 0 common.tc()."""
    assumptions = parts.get("assumptions") or []
    if isinstance(assumptions, str):
        assumptions = [assumptions] if assumptions.strip() else []
    desc = [f"Test ID: {case_id}", f"Goal: {parts.get('goal', '').strip()}",
            f"Preconditions: {parts.get('preconditions', '').strip()}",
            f"Acceptance criteria covered: {', '.join(covers) if covers else 'None directly (story description / UI docs)'}",
            f"Assumptions: {'; '.join(assumptions) if assumptions else 'None'}"]
    if parts.get("notes"):
        desc.append(f"Notes: {parts['notes'].strip()}")
    return "\n".join(desc)


def finalize(case: dict, story: dict, settings: dict) -> dict:
    c = dict(case)
    c["status"] = "New"
    c["owner"] = ""
    c["requirement_id"] = story["key"]
    comps = [m for m in story.get("components", []) if m in settings.get("modules", [])]
    c["module"] = comps[0] if comps else MODULE_BY_PAGE.get(story["page_labels"][0], story["page_labels"][0])
    c["covers"] = list(c.get("covers") or [])
    c["ui_test_types"] = [rules.normalise_ui_type(t) for t in c.get("ui_test_types", [])]
    for i, s in enumerate(c.get("steps", []), 1):
        s["step_no"] = i
        s.setdefault("input_data", "")
        if s["input_data"] is None:
            s["input_data"] = ""
    c.setdefault("extra_minutes", 0)
    c["estimated_minutes"] = estimate_minutes(c)
    if c.get("id"):
        c["description"] = assemble_description(c["id"], c.get("description_parts") or {}, c["covers"])
    return c


def _tokens(s: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", (s or "").lower()))


def jaccard(a: str, b: str) -> float:
    ta, tb = _tokens(a), _tokens(b)
    return len(ta & tb) / len(ta | tb) if ta | tb else 0.0


def _num(cid: str) -> int:
    return int(cid.rsplit("TC", 1)[1])


def assign_ids(new: list[dict], previous: list[dict], registry: dict, story: str,
               threshold: float = 0.8) -> tuple[list[dict], list[str]]:
    """Keep previous IDs for matched cases; new cases get the next number never used.
    Returns (cases with id, removed previous ids). Updates `registry[story]` in place."""
    prev = [p for p in previous if p.get("id")]
    used: set[str] = set()
    out: list[dict | None] = [None] * len(new)
    # 1) outline_key
    by_key = {p.get("outline_key"): p for p in prev if p.get("outline_key")}
    for i, c in enumerate(new):
        p = by_key.get(c.get("outline_key"))
        if p and p["id"] not in used:
            out[i] = dict(c, id=p["id"])
            used.add(p["id"])
    # 2) same covers + same ui types + similar summary (greedy by similarity)
    pairs = []
    for i, c in enumerate(new):
        if out[i] is not None:
            continue
        for p in prev:
            if p["id"] in used:
                continue
            if sorted(c.get("covers", [])) == sorted(p.get("covers", [])) and \
                    sorted(c.get("ui_test_types", [])) == sorted(p.get("ui_test_types", p.get("ui_types", []))):
                sim = jaccard(c.get("summary", ""), p.get("summary", ""))
                if sim >= threshold:
                    pairs.append((sim, i, p["id"]))
    for sim, i, pid in sorted(pairs, key=lambda x: (-x[0], x[1], x[2])):
        if out[i] is None and pid not in used:
            out[i] = dict(new[i], id=pid)
            used.add(pid)
    # 3) the rest: next free number
    top = max([registry.get(story, 0)] + [_num(p["id"]) for p in prev] +
              [_num(c["id"]) for c in out if c])
    for i, c in enumerate(new):
        if out[i] is None:
            top += 1
            out[i] = dict(c, id=f"{story}-TC{top:02d}")
    registry[story] = max(registry.get(story, 0), top)
    removed = [p["id"] for p in prev if p["id"] not in used]
    return [c for c in out if c is not None], removed


# ---------------------------------------------------------------- LLM
def _common_ctx(ctx: StoryCtx) -> dict:
    s = ctx.settings
    return {
        "quality_rules": ctx.kn.playbook("quality_rules"), "priority_rules": ctx.kn.playbook("priority_rules"),
        "shared_steps": (PROMPTS_DIR / "snippets" / "shared_steps.md").read_text(encoding="utf-8"),
        "run_labels": "\n".join(f'  - {k}: "{v}"' for k, v in rules.RUN_LABELS.items()),
        "categories": s["categories"], "all_labels": sorted(rules.all_labels(s)),
        "story_key": ctx.key, "page_model": ctx.page_model,
        "ui_map": {"names": ctx.ui_map.get("names", {}), "assumptions": ctx.ui_map.get("assumptions", []),
                   "open_questions": ctx.ui_map.get("questions", [])},
        "decisions": ctx.kn.decisions(story=ctx.key),
    }


def batches(outline: list[dict], size: int) -> list[list[dict]]:
    """Group by first UI type (stable), then cut into chunks of `size`."""
    groups: dict[str, list[dict]] = {}
    for o in outline:
        groups.setdefault((o.get("ui_types") or ["?"])[0], []).append(o)
    out, cur = [], []
    for items in groups.values():
        for o in items:
            cur.append(o)
            if len(cur) >= size:
                out.append(cur)
                cur = []
    if cur:
        out.append(cur)
    return out


def _clean(case: dict) -> dict:
    c = {k: v for k, v in case.items() if k not in ("id", "description", "estimated_minutes", "status", "owner",
                                                    "module", "requirement_id")}
    return c


def _check_batch(obj: dict, keys: list[str]) -> list[str]:
    got = [c.get("outline_key") for c in obj.get("test_cases", [])]
    missing = [k for k in keys if k not in got]
    return [f"missing cases for outline keys: {missing}"] if missing else []


def write(plan: dict, ctx: StoryCtx, client) -> list[dict]:
    base = _common_ctx(ctx)
    cases: list[dict] = []
    for batch in batches(plan["outline"], ctx.batch_size):
        types = sorted({t for o in batch for t in o.get("ui_types", [])})
        ex = ctx.kn.pick_examples(ctx.label, types, ctx.examples_per_case)
        msgs = render("write", {**base, "story": ctx.story, "test_data": ctx.kn.test_data_for(ctx.label),
                                "examples": ex, "outline": batch, "n_items": len(batch)})
        keys = [o["key"] for o in batch]
        out = client.complete_json("write", msgs, "writer_output", extra_check=lambda o, k=keys: _check_batch(o, k))
        by_key = {c["outline_key"]: c for c in out["test_cases"]}
        cases.extend(by_key[k] for k in keys if k in by_key)
    return _finish(cases, ctx)


def _finish(cases: list[dict], ctx: StoryCtx) -> list[dict]:
    cases = [finalize(c, ctx.story, ctx.settings) for c in cases]
    with_ids, _removed = assign_ids(cases, ctx.previous, ctx.registry, ctx.key)
    return [finalize(c, ctx.story, ctx.settings) for c in with_ids]


def fix(cases: list[dict], findings: list[dict], ctx: StoryCtx, client) -> list[dict]:
    """Re-write only cases named in findings (plus new cases for case-less findings); merge by outline_key."""
    named = {f.get("case") for f in findings if f.get("case")}
    named |= {f"{ctx.key}-{n}" for n in named if n and not n.startswith(ctx.key)}  # "TC09" -> "AUR-205-TC09"
    targets = [c for c in cases if c["id"] in named]
    base = _common_ctx(ctx)
    # Batch like the writer: one call per <= batch_size target cases, so a big story never hits the
    # output-token limit. Case-less findings (missing coverage -> new cases) go with the first batch.
    size = max(1, ctx.batch_size)
    chunks = [targets[i:i + size] for i in range(0, len(targets), size)] or [[]]
    fixed: dict[str, dict] = {}
    for n, chunk in enumerate(chunks):
        ids = {c["id"] for c in chunk}
        mine = [f for f in findings
                if (f.get("case") and (f["case"] in ids or f"{ctx.key}-{f['case']}" in ids))
                or (not f.get("case") and n == 0)]
        msgs = render("fix", {**base, "acs": ctx.acs, "findings": mine, "cases": [_clean(c) for c in chunk]})
        keys = [c["outline_key"] for c in chunk]
        out = client.complete_json("fix", msgs, "writer_output", extra_check=lambda o, k=keys: _check_batch(o, k))
        fixed.update({c["outline_key"]: c for c in out["test_cases"]})
    merged = []
    for c in cases:
        if c.get("outline_key") in fixed:
            merged.append(dict(fixed.pop(c["outline_key"]), id=c["id"]))
        else:
            merged.append(c)
    merged.extend(fixed.values())  # new cases (no id yet)
    have = [c for c in merged if c.get("id")]
    new = [c for c in merged if not c.get("id")]
    if new:
        new_ids, _ = assign_ids([finalize(c, ctx.story, ctx.settings) for c in new], cases, ctx.registry, ctx.key)
        # assign_ids may match a new case to an existing one; never reuse an id already in `have`
        taken = {c["id"] for c in have}
        for c in new_ids:
            if c["id"] in taken:
                ctx.registry[ctx.key] = ctx.registry.get(ctx.key, 0) + 1
                c["id"] = f"{ctx.key}-TC{ctx.registry[ctx.key]:02d}"
            taken.add(c["id"])
        have.extend(new_ids)
    return [finalize(c, ctx.story, ctx.settings) for c in have]


def load_registry(kn_root: Path, store=None) -> dict:
    if store is not None and store.kind != "files":
        return store.registry()
    p = Path(kn_root) / "decisions" / "id_registry.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def save_registry(kn_root: Path, registry: dict, store=None) -> None:
    if store is not None and store.kind != "files":
        store.save_registry(registry)
        return
    p = Path(kn_root) / "decisions" / "id_registry.json"
    p.write_text(json.dumps(registry, indent=2), encoding="utf-8")
