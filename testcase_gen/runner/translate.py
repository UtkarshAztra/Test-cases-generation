"""Step translator: plain-language case steps -> validated, cached, person-approved action scripts.

`validate(script, case)` is safety layer 1 (the guard is layers 2-3). Value strings may hold only
literals from the case's input data plus these tokens, resolved by the runner at fill time:
  $TEST_USER, $TEST_PASSWORD           optional suffix :upper, :lower or :swapcase
  $REPEAT(<text>,<n>)                  <text> repeated n times (n must appear in the input data)
Scripts are cached at <out_dir>/<story>/scripts/<id>.json keyed by `source_hash`; the approval file
<out_dir>/<story>/scripts/APPROVAL.md lists a hash per script and is invalidated by any change.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import date
from pathlib import Path

from testcase_gen.agent import schemas
from testcase_gen.agent.rules import ALLOWED_VERBS
from testcase_gen.agent.trace import EMAIL_RE, redact

SECRET_TOKENS = ("TEST_USER", "TEST_PASSWORD")
SECRET_RE = re.compile(r"\$(TEST_USER|TEST_PASSWORD)(?::(upper|lower|swapcase))?(?![A-Za-z0-9_])")
REPEAT_RE = re.compile(r"\$REPEAT\(([^,()]{1,20}),\s*(\d{1,5})\)")
ANY_TOKEN_RE = re.compile(r"\$[A-Za-z_][A-Za-z0-9_:]*")
EXPECT_VERBS = {"expect_text", "expect_visible", "expect_disabled", "wait_for_text"}
NAME_FIELDS = ("target", "label", "text", "role", "name")
EXAMPLE_DOMAINS = ("example.com", "example.org", "example.net")
SNIPPETS_DIR = Path(__file__).resolve().parents[1] / "prompts" / "snippets"
APPROVAL = "APPROVAL.md"


class ScriptInvalid(RuntimeError):
    def __init__(self, case_id: str, errors: list[str] | str):
        self.case_id = case_id
        self.errors = [errors] if isinstance(errors, str) else list(errors)
        super().__init__(f"script for {case_id} is invalid: " + "; ".join(self.errors)[:500])


# ---- validation ------------------------------------------------------------------------------
def _norm(s: str) -> str:
    return " ".join(str(s).split()).lower()


def _never_click(cfg=None) -> list[str]:
    if cfg is None:
        from testcase_gen.agent.config import load_config
        cfg = load_config()
    return [w.lower() for w in (cfg.run.never_click or []) if w]


def _input_text(case: dict) -> str:
    return "\n".join(str(s.get("input_data") or "") for s in case.get("steps", []))


def _case_text(case: dict) -> str:
    parts = [case.get("summary", ""), case.get("description", "")]
    for s in case.get("steps", []):
        parts += [s.get("step_description", ""), s.get("input_data", ""), s.get("expected_outcome", "")]
    return "\n".join(str(p or "") for p in parts)


def _value_errors(where: str, value, case: dict) -> list[str]:
    if not isinstance(value, str):
        return []
    inputs = _norm(_input_text(case))
    rest = value
    for m in REPEAT_RE.finditer(value):
        if m.group(2) not in _input_text(case):
            return [f"{where}: $REPEAT count {m.group(2)} is not in the case's input data"]
    rest = REPEAT_RE.sub(" ", rest)
    rest = SECRET_RE.sub(" ", rest)
    unknown = ANY_TOKEN_RE.findall(rest)
    if unknown:
        return [f"{where}: unknown token {unknown[0]!r} (allowed: $TEST_USER, $TEST_PASSWORD, $REPEAT(text,n))"]
    lit = rest.strip()
    if not lit:
        return []
    for em in EMAIL_RE.findall(lit):
        dom = em.rsplit("@", 1)[-1].lower()
        if not (dom in EXAMPLE_DOMAINS and _norm(em) in inputs):
            return [f"{where}: raw email-like value; use $TEST_USER or an example.com address from the input data"]
    if "[REDACTED:" in redact(EMAIL_RE.sub(" ", lit)):
        return [f"{where}: holds a raw secret value; use a $NAME token"]
    if re.fullmatch(r"-?\d+(\.\d+)?", lit):
        if lit in _case_text(case):
            return []
        return [f"{where}: number {lit!r} is not in the case"]
    if _norm(lit) not in inputs:
        return [f"{where}: value {lit[:40]!r} is not a literal from the case's input data"]
    return []


FLAG_VALUES = {  # verbs whose "value" is a runner switch, not text typed on the page
    "expect_text": {"absent", "hidden", "not shown"},
    "expect_visible": {"absent", "hidden", "not shown"},
    "expect_disabled": {"enabled", "disabled"},
    "throttle": {"slow 3g", "fast 3g", "off"},
}


RUNNER_DOES_IT = re.compile(r"incognito|private (browser|window)|new (browser )?window|scroll", re.I)


def _credential_errors(where: str, value: str, step: dict) -> list[str]:
    """$TEST_USER/$TEST_PASSWORD only where the step asks for them: a step whose input data gives another
    value (a wrong password, an unknown example address) must type that value, not the real login."""
    data = str(step.get("input_data") or "")
    text = data + " " + str(step.get("step_description") or "")
    out = []
    for m in SECRET_RE.finditer(value):
        if data.strip() and m.group(1) not in text:
            out.append(f"{where}: step {step.get('step_no')} gives {data.strip()[:40]!r}, not {m.group(1)}; "
                       f"type the value the step gives")
    return out


def _is_flag(verb, value) -> bool:
    return isinstance(value, str) and _norm(value) in FLAG_VALUES.get(verb, set())


def validate(script: dict, case: dict, cfg=None) -> list[str]:
    """Return readable errors ([] when the script is safe and complete for this case)."""
    if not isinstance(script, dict):
        return ["<root>: script must be an object"]
    errors = [e for e in schemas.validate("action_script", script)
              if not re.match(r"actions/\d+/do:", e)]
    actions = script.get("actions") if isinstance(script.get("actions"), list) else []
    never = _never_click(cfg)
    steps = {int(s["step_no"]): s for s in case.get("steps", []) if "step_no" in s}
    by_step: dict[int, list[dict]] = {}
    for i, a in enumerate(actions):
        if not isinstance(a, dict):
            continue
        where = f"actions/{i}"
        st = a.get("step")
        if isinstance(st, int):
            by_step.setdefault(st, []).append(a)
            if steps and st not in steps:
                errors.append(f"{where}: step {st} is not a step of {case.get('id')}")
        verb = a.get("do")
        if verb is not None and verb not in ALLOWED_VERBS:
            errors.append(f"{where}: verb {verb!r} is not allowed")
        hit = next((f for f in NAME_FIELDS if isinstance(a.get(f), str)
                    and any(w in a[f].lower() for w in never)), None)
        if hit:
            errors.append(f"{where}: {hit} {a[hit]!r} matches never_click; emit a manual step instead")
        if verb == "goto" and isinstance(a.get("target"), str) and "://" in a["target"]:
            errors.append(f"{where}: goto target must be a path relative to AURORA_URL, not a full address")
        if "value" in a and not _is_flag(verb, a.get("value")):
            errors += _value_errors(f"{where}/value", a.get("value"), case)
        if verb in ("fill", "select") and isinstance(a.get("value"), str) and st in steps:
            errors += _credential_errors(f"{where}/value", a["value"], steps[st])
        if verb in EXPECT_VERBS:
            tok = next((f for f in NAME_FIELDS if isinstance(a.get(f), str) and ANY_TOKEN_RE.search(a[f])), None)
            if tok:
                errors.append(f"{where}: {tok} {a[tok]!r} holds a $ token; a check must name on-screen text "
                              f"(typed secrets are never shown on the page)")
        if a.get("manual") and RUNNER_DOES_IT.search(str(a.get("why") or "")):
            errors.append(f"{where}: step {st} must not be manual: every case already starts in a fresh private "
                          f"browser window and the runner scrolls to elements by itself (use goto, or the next check)")
    first_manual = min((s for s, acts in by_step.items() if any(x.get("manual") for x in acts)), default=None)
    for no, s in sorted(steps.items()):
        if first_manual is not None and no > first_manual:
            continue                      # never run: the case stops at the manual step
        acts = by_step.get(no, [])
        if not acts:
            errors.append(f"step {no}: no actions and not manual")
            continue
        if any(x.get("manual") for x in acts):
            continue
        if str(s.get("expected_outcome") or "").strip() and not any(x.get("do") in EXPECT_VERBS for x in acts):
            errors.append(f"step {no}: expected outcome has no expect_* or wait_for_text action")
    return errors


def source_hash(case: dict, page_model: dict | None = None) -> str:
    src = {
        "id": case.get("id"),
        "steps": case.get("steps"),
        "labels": case.get("labels"),
        "notes": case.get("description"),
        "known_defect_expect": case.get("known_defect_expect"),
        "page_model": page_model if page_model is not None else case.get("page_model"),
    }
    return hashlib.sha256(json.dumps(src, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]


# ---- cache paths -----------------------------------------------------------------------------
def scripts_dir(out_dir, story: str) -> Path:
    return Path(out_dir) / story / "scripts"


def script_path(out_dir, story: str, case_id: str) -> Path:
    return scripts_dir(out_dir, story) / f"{case_id}.json"


def load_snippets() -> dict:
    out = {}
    for p in sorted(SNIPPETS_DIR.glob("*.json")):
        out[p.stem] = json.loads(p.read_text(encoding="utf-8"))
    return out


def _case_for_prompt(case: dict) -> dict:
    keys = ("id", "summary", "description", "labels", "steps", "known_defect_expect", "saves_data",
            "wrong_signins")
    return {k: case[k] for k in keys if k in case}


# ---- translation -----------------------------------------------------------------------------
def translate(case: dict, page_model: dict | None, client, out_dir) -> dict:
    """Return the cached script when its source_hash matches, else ask the LLM (step `translate`).

    Raises ScriptInvalid when the LLM cannot produce a valid script within llm.schema_retries.
    """
    from testcase_gen.agent.llm import StepFailed, render

    page_model = page_model if page_model is not None else case.get("page_model") or {}
    cid, story = case["id"], case.get("story") or case["id"].rsplit("-TC", 1)[0]
    h = source_hash(case, page_model)
    path = script_path(out_dir, story, cid)
    bad = path.with_suffix(".invalid.json")
    cfg = getattr(client, "cfg", None)
    if path.exists():
        try:
            cached = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            cached = None
        if cached and cached.get("source_hash") == h and not validate(cached, case, cfg):
            return cached
    ctx = {
        "case_id": cid, "source_hash": h, "case": _case_for_prompt(case), "page_model": page_model,
        "allowed_verbs": ", ".join(ALLOWED_VERBS), "never_click": ", ".join(_never_click(cfg)),
        "snippets": load_snippets(),
    }
    msgs = render("translate", ctx)

    def check(obj):
        return validate({**obj, "case": cid, "source_hash": h} if isinstance(obj, dict) else obj, case, cfg)

    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        obj = client.complete_json("translate", msgs, "action_script", extra_check=check)
    except StepFailed as e:
        if path.exists():
            path.unlink()                 # never leave a stale script behind for an old hash
        bad.write_text(redact(json.dumps({"case": cid, "source_hash": h, "errors": e.error}, indent=1)),
                       encoding="utf-8")
        raise ScriptInvalid(cid, e.error) from e
    script = {"case": cid, "source_hash": h, "actions": obj.get("actions", [])}
    path.write_text(redact(json.dumps(script, indent=1, ensure_ascii=False), keep_examples=True), encoding="utf-8")
    if bad.exists():
        bad.unlink()
    return script


def translate_all(cases: list[dict], client, out_dir) -> dict:
    """{case id: script | None}. None = script invalid (the case becomes Skipped "script invalid")."""
    out: dict = {}
    for c in cases:
        story = c.get("story") or c["id"].rsplit("-TC", 1)[0]
        if getattr(client, "story", None) != story and hasattr(client, "start_story"):
            client.start_story(story)
        try:
            out[c["id"]] = translate(c, c.get("page_model"), client, out_dir)
        except ScriptInvalid:
            out[c["id"]] = None
    return out


# ---- approval --------------------------------------------------------------------------------
def script_hash(script: dict) -> str:
    body = {"case": script.get("case"), "source_hash": script.get("source_hash"), "actions": script.get("actions")}
    return hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:12]


def _current_scripts(story: str, out_dir) -> dict[str, str]:
    d = scripts_dir(out_dir, story)
    out = {}
    if d.is_dir():
        for p in sorted(d.glob("*.json")):
            if p.name.endswith(".invalid.json"):
                continue
            try:
                s = json.loads(p.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                continue
            out[s.get("case") or p.stem] = script_hash(s)
    return out


def read_approval(story: str, out_dir) -> dict[str, dict]:
    p = scripts_dir(out_dir, story) / APPROVAL
    rows: dict[str, dict] = {}
    if not p.exists():
        return rows
    for line in p.read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 3 and cells[0].startswith(story) and "-TC" in cells[0]:
            rows[cells[0]] = {"hash": cells[1].strip("` "), "approved": cells[2].strip("` ").lower() == "true",
                              "role": cells[3] if len(cells) > 3 else "", "date": cells[4] if len(cells) > 4 else ""}
    return rows


def write_approval(story: str, out_dir) -> Path:
    """Write APPROVAL.md; keeps an approval only while the script's hash is unchanged."""
    current = _current_scripts(story, out_dir)
    old = read_approval(story, out_dir)
    lines = [
        f"# Script approval: {story}",
        "",
        "A person reviews every script in this folder before the first live run. For each approved script,",
        "set `approved` to `true` and fill in the reviewer role (a role, never a name) and the date.",
        "Changing a script changes its hash and clears its approval. `testcase-gen test` refuses to run",
        "this story until every listed script is approved.",
        "",
        f"Written: {date.today().isoformat()}",
        "",
        "| Case | Script hash | approved | Reviewer role | Date |",
        "|---|---|---|---|---|",
    ]
    for cid, h in sorted(current.items()):
        o = old.get(cid)
        keep = bool(o and o["hash"] == h and o["approved"])
        lines.append(f"| {cid} | {h} | {'true' if keep else 'false'} | {o['role'] if keep else ''} | "
                     f"{o['date'] if keep else ''} |")
    p = scripts_dir(out_dir, story) / APPROVAL
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return p


def is_approved(story: str, out_dir) -> bool:
    """True only when every current script of the story is approved with its current hash."""
    current = _current_scripts(story, out_dir)
    if not current:
        return False
    rows = read_approval(story, out_dir)
    return all(cid in rows and rows[cid]["approved"] and rows[cid]["hash"] == h for cid, h in current.items())
