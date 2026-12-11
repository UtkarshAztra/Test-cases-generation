"""Step 7 — Exporter: ports of Phase 0 `build.py` write_json / write_review / write_xlsx (spec 03 Step 7, spec 02 §2)."""
from __future__ import annotations

import json
from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from . import schemas
from .result import StoryResult
from .rules import QMETRY_HEADERS, load_settings, normalise_ui_type

DEFAULT_NOTE = "UI test cases only. Status New, owner empty. TEST_USER / TEST_PASSWORD are placeholders."
RUN_TAGS = ("not-repeatable", "run-last", "blocked")


# ---------------------------------------------------------------- helpers

def _ui_types(c: dict) -> list[str]:
    return list(c.get("ui_test_types") or c.get("ui_types") or [])


def _case_out(c: dict) -> dict:
    """Test case as written to JSON: `ui_types` (Phase 0 module name) becomes `ui_test_types`."""
    out = {k: v for k, v in c.items() if k != "ui_types"}
    out["ui_test_types"] = _ui_types(c)
    return out


def _lab(c: dict, label: str) -> bool:
    return label in (c.get("labels") or [])


def _plan_rows(result: StoryResult) -> list[tuple[str, bool, str]]:
    rows = (result.plan or {}).get("ui_types") or []
    out = []
    for r in rows:
        if isinstance(r, dict):
            out.append((r.get("type", ""), bool(r.get("applies")), r.get("why") or ""))
        else:
            t, a, w = r
            out.append((t, bool(a), w or ""))
    return out


def stats(result: StoryResult) -> dict:
    cs = result.cases
    return dict(cases=len(cs), acs=len(result.acs),
                acs_cov=len({a for c in cs for a in c.get("covers", [])} & set(result.acs)),
                kd=sum(_lab(c, "known-defect") for c in cs), nr=sum(_lab(c, "not-repeatable") for c in cs),
                rl=sum(_lab(c, "run-last") for c in cs), flags=len(result.open_flags),
                bl=sum(_lab(c, "blocked") for c in cs), nc=sum(_lab(c, "needs-confirmation") for c in cs),
                steps=sum(len(c["steps"]) for c in cs), mins=sum(c["estimated_minutes"] for c in cs))


def md_escape(s) -> str:
    return str(s if s is not None else "").replace("|", "\\|").replace("\n", "<br>")


def _issue_tuple(i) -> tuple[str, str, str]:
    if isinstance(i, dict):
        return (str(i.get("kind", "")), str(i.get("case", "")), str(i.get("detail", "")))
    if isinstance(i, (tuple, list)) and len(i) >= 3:
        return (str(i[0]), str(i[1]), str(i[2]))
    return ("note", "-", str(i))


def _item_text(x) -> str:
    if isinstance(x, str):
        return x
    if isinstance(x, (tuple, list)) and len(x) >= 3:
        return f"{x[0]} — {x[1]}: {x[2]}"
    if isinstance(x, dict):
        if {"kind", "case", "detail"} <= set(x):
            return f"{x['kind']} — {x['case']}: {x['detail']}"
        main = x.get("flag") or x.get("issue") or x.get("text") or x.get("detail") or ""
        cases = x.get("cases") or x.get("case_ids") or []
        fix = x.get("fix") or x.get("action") or ""
        s = main + (f" ({', '.join(cases)})" if cases else "")
        return s + (f" — fix: {fix}" if fix else "") if s else json.dumps(x, ensure_ascii=False)
    return str(x)


def _tc(case_id: str) -> str:
    return "TC" + case_id.split("-TC")[1] if "-TC" in case_id else case_id


# ---------------------------------------------------------------- JSON

def case_file_doc(result: StoryResult) -> dict:
    """The <story>-testcases.json document, schema-checked (raises ValueError when not valid)."""
    data: dict = {
        "story": result.key,
        "story_summary": result.summary,
        "generated": result.generated,
        "note": result.note or DEFAULT_NOTE,
        "page_model": result.page_model or {},
        "assumptions": list((result.ui_map or {}).get("assumptions") or []),
        "ui_type_plan": list((result.plan or {}).get("ui_types") or []),
        "outline": list((result.plan or {}).get("outline") or []),
        "acceptance_criteria": dict(result.acs),
        "test_cases": [_case_out(c) for c in result.cases],
    }
    if result.review is not None:
        data["review"] = result.review
    data.update({
        "review_rounds": result.review_rounds,
        "issues": [dict(zip(("kind", "case", "detail"), _issue_tuple(i))) for i in result.issues],
        "open_flags": result.open_flags,
        "not_written": result.not_written,
        "decisions_applied": list(result.decisions_applied),
        "questions": result.questions,
        "warnings": list(result.warnings),
        "knowledge_hash": result.knowledge_hash,
        "config_hash": result.config_hash,
        "prompt_hashes": dict(result.prompt_hashes),
        "model": result.model,
    })
    if result.changes:
        data["changes"] = result.changes
    errs = schemas.validate("test_case_file", data)
    if errs:
        raise ValueError(f"{result.key}: test case file is not schema-valid: {errs[:5]}")
    return data


def write_json(result: StoryResult, out_dir) -> Path:
    data = case_file_doc(result)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{result.key}-testcases.json"
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    return path


# ---------------------------------------------------------------- review report

def write_review(result: StoryResult, out_dir, issues=None) -> Path:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    issues = result.issues if issues is None else issues
    st = stats(result)
    cs = result.cases
    key = result.key
    L = [f"# {key} review report", "",
         f"**Story:** {result.summary}  ",
         f"**Generated:** {result.generated} (TestCase-Gen agent{', model ' + result.model if result.model else ''})  ",
         f"**Files:** `{key}-testcases.json`, `{key}-testcases.xlsx`, rows in the combined workbook", "",
         "## Summary", "",
         "| Test cases | Steps | Est. minutes | ACs covered | Known-defect | Needs confirmation | Blocked | Not-repeatable | Run last | Open flags |",
         "|---|---|---|---|---|---|---|---|---|---|",
         f"| {st['cases']} | {st['steps']} | {st['mins']} | {st['acs_cov']} of {st['acs']} | {st['kd']} | {st['nc']} | {st['bl']} | {st['nr']} | {st['rl']} | {st['flags']} |", "",
         "Priorities: " + ", ".join(f"{p} {sum(c['priority'] == p for c in cs)}" for p in ("Critical", "High", "Medium", "Low")) + ".", "",
         "Sources: the story (Jira JSON), `knowledge/ui_docs/<page>/page.md`, `knowledge/ui_common/` (test data, UI patterns), "
         "the playbook (`knowledge/playbook/`), team decisions and the previous test cases (style only).", "",
         "## Page model", "", "```json", json.dumps(result.page_model or {}, ensure_ascii=False, indent=2), "```", "",
         "## Acceptance criteria coverage", "",
         "| AC | Criterion (short) | Cases |", "|---|---|---|"]
    for a, t in result.acs.items():
        ids = [_tc(c["id"]) for c in cs if a in c.get("covers", [])]
        L.append(f"| {a} | {md_escape(t)} | {', '.join(ids) or '**none**'} |")
    L += ["", "## UI test type coverage", "", "Only the playbook's UI types (section 4.1) are checked.", "",
          "| UI test type | Applies? | Why | Cases |", "|---|---|---|---|"]
    rows = _plan_rows(result)
    if not rows:   # no plan stored: list the types the cases are tagged with
        seen: list[str] = []
        for c in cs:
            for t in _ui_types(c):
                if t not in seen:
                    seen.append(t)
        rows = [(t, True, "Tagged on cases (no plan stored)") for t in seen]
    for t, applies, why in rows:
        tn = normalise_ui_type(t)
        ids = [_tc(c["id"]) for c in cs if tn in [normalise_ui_type(x) for x in _ui_types(c)]]
        L.append(f"| {t} | {'Yes' if applies else 'No'} | {md_escape(why)} | {', '.join(ids) or '—'} |")
    L += ["", "Usability (type 14) is a checklist item and is not flagged.", ""]
    checklist = (result.plan or {}).get("usability_checklist") or []
    if checklist:
        L += ["Usability checklist:", ""] + [f"- {_item_text(x)}" for x in checklist] + [""]
    L += ["## Test cases", "", "| ID | Summary | Priority | Category | Labels | Covers | Est. min |", "|---|---|---|---|---|---|---|"]
    for c in cs:
        L.append(f"| {c['id']} | {md_escape(c['summary'])} | {c['priority']} | {c['category']} | {', '.join(c['labels'])} | {', '.join(c.get('covers', [])) or '—'} | {c['estimated_minutes']} |")
    L += ["", "## Team decisions applied", ""]
    L += [f"- {d}: {result.decision_texts[d]}" if d in result.decision_texts else f"- {d}" for d in result.decisions_applied] \
        or ["- None."]
    L += ["", "## Review rounds", ""]
    if not result.review_rounds:
        L.append("- No review rounds recorded.")
    for r in result.review_rounds:
        if not isinstance(r, dict):
            L.append(f"- {_item_text(r)}")
            continue
        ri, fl, qi = r.get("rule_issues") or [], r.get("flags") or [], r.get("quality_issues") or []
        L.append(f"- Round {r.get('round', '?')}: {len(ri)} rule issue(s), {len(fl)} reviewer flag(s), {len(qi)} quality issue(s)"
                 + ("." if ri or fl or qi else "; nothing to fix."))
        L += [f"  - rule: {_item_text(x)}" for x in ri]
        L += [f"  - flag: {_item_text(x)}" for x in fl]
        L += [f"  - quality: {_item_text(x)}" for x in qi]
    L += ["", "**Final automated quality check** (AC coverage, one goal and description parts, no vague words, every step has an expected outcome, "
          "page label first, known-defect / not-repeatable / run-last labels match their notes, no real credentials, Status New, Owner empty): "
          + ("all passed." if not issues else f"{len(issues)} issue(s) left:")]
    for i in issues:
        k, c, d = _issue_tuple(i)
        L.append(f"- {k} — {c}: {d}")
    L += ["", "## Open flags (for a person to decide)", "", "| # | Flag | Detail | Suggested action |", "|---|---|---|---|"]
    for n, f in enumerate(result.open_flags, 1):
        if isinstance(f, dict):
            fl, d, a = f.get("flag", ""), f.get("detail", ""), f.get("action", "")
        else:
            fl, d, a = (list(f) + ["", "", ""])[:3]
        L.append(f"| {n} | {md_escape(fl)} | {md_escape(d)} | {md_escape(a)} |")
    L += ["", "## Not written (out of scope or excluded)", ""]
    for s in result.not_written:
        if isinstance(s, dict):
            L.append(f"- {s.get('what', '')}: {s.get('why', '')}" if s.get("why") else f"- {s.get('what', '')}")
        else:
            L.append(f"- {s}")
    kd = [c for c in cs if _lab(c, "known-defect")]
    if kd:
        L += ["", "## Known-defect cases", "", "These cases expect the intended behaviour and will fail until the defect is fixed:", ""]
        L += [f"- {c['id']}: {c['summary']}" for c in kd]
    ncs = [c for c in cs if _lab(c, "needs-confirmation")]
    if ncs:
        L += ["", "## Needs-confirmation cases", "", "The team has not confirmed the expected result. A failure here is not a confirmed defect until the team answers:", ""]
        L += [f"- {c['id']}: {c['summary']}" for c in ncs]
    nr = [c for c in cs if any(_lab(c, t) for t in RUN_TAGS)]
    if nr:
        L += ["", "## Run order notes", "", "blocked = can run only when the needed data exists in dev.", ""]
        L += [f"- {c['id']} ({', '.join(l for l in c['labels'] if l in RUN_TAGS)}): {c['summary']}" for c in nr]
    # ---- agent additions
    L += ["", "## Page model warnings", ""] + ([f"- {w}" for w in result.warnings] or ["- None."])
    L += ["", "## Questions raised", ""]
    if result.questions:
        for q in result.questions:
            if isinstance(q, dict):
                src = ", ".join(x for x in (q.get("source"), q.get("source_ref")) if x)
                L.append(f"- {q.get('id', '?')}{' (' + src + ')' if src else ''}: {q.get('text', '')}")
            else:
                L.append(f"- {q}")
    else:
        L.append("- None.")
    L += ["", "## Run metadata", "", "| Item | Value |", "|---|---|",
          f"| Model | {md_escape(result.model or '—')} |",
          f"| Generated | {md_escape(result.generated)} |",
          f"| Knowledge hash | {md_escape(result.knowledge_hash or '—')} |",
          f"| Config hash | {md_escape(result.config_hash or '—')} |"]
    L += [f"| Prompt hash: {md_escape(k)} | {md_escape(v)} |" for k, v in sorted(result.prompt_hashes.items())]
    if result.changes:
        L += ["", "## Changes since last version", ""]
        for k, v in result.changes.items():
            if isinstance(v, (list, tuple)):
                L.append(f"- {k}: {len(v)}")
                L += [f"  - {_item_text(x)}" for x in v]
            else:
                L.append(f"- {k}: {v}")
    path = out_dir / f"{key}-review.md"
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(L) + "\n")
    return path


# ---------------------------------------------------------------- QMetry Excel

def _header_values(c: dict, s: dict, first: bool) -> dict:
    case = {"Summary": c["summary"], "Description": c["description"], "Priority": c["priority"], "Status": c["status"],
            "Labels": ", ".join(c["labels"]), "Owner": None, "Test Case Category": c["category"],
            "Estimated Time (In Minutes)": c["estimated_minutes"], "Module": c["module"],
            "Requirement ID": c["requirement_id"]} if first else {}
    step = {"Step No.": s["step_no"], "Step Description": s["step_description"],
            "Input Data": s.get("input_data") or None, "Expected Outcome": s["expected_outcome"]}
    return case | step


def write_xlsx(results: list[StoryResult], path, *, headers: list[str] | None = None) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if headers is None:
        try:
            headers = list(load_settings()["headers"]) or QMETRY_HEADERS
        except (OSError, ValueError, KeyError):
            headers = QMETRY_HEADERS
    keys = [r.key for r in results]
    product = (results[0].story.get("product") if results else "") or "Aurora"
    span = f"{keys[0]} to {keys[-1]}" if len(keys) > 1 else (keys[0] if keys else "")
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Test Cases"
    ws.append([f"{product} UI test cases ({span}). QMetry import layout, one row per step. Status New, Owner empty."])
    ws.append([])
    ws.append(list(headers))
    hfill = PatternFill("solid", fgColor="DDEBF7")
    thin = Side(style="thin", color="BFBFBF")
    for cell in ws[3]:
        cell.font = Font(bold=True)
        cell.fill = hfill
        cell.alignment = Alignment(wrap_text=True, vertical="top")
    ws["A1"].font = Font(bold=True, size=12)
    band = PatternFill("solid", fgColor="F7F7F7")
    k = 0
    for r in results:
        for c in r.cases:
            k += 1
            for i, s in enumerate(c["steps"]):
                first = i == 0
                vals = _header_values(c, s, first)
                ws.append([vals.get(h) for h in headers])
                for cell in ws[ws.max_row]:
                    cell.alignment = Alignment(wrap_text=True, vertical="top")
                    cell.border = Border(top=thin if first else None)
                    if k % 2 == 0:
                        cell.fill = band
    widths = [40, 60, 10, 8, 30, 8, 14, 12, 16, 12, 7, 55, 30, 60]
    for i, w in enumerate(widths[:len(headers)]):
        ws.column_dimensions[get_column_letter(i + 1)].width = w
    ws.freeze_panes = "B4"
    ws.auto_filter.ref = f"A3:{get_column_letter(len(headers))}{ws.max_row}"

    s2 = wb.create_sheet("Summary")
    s2.append(["Story", "Story summary", "Test cases", "Steps", "Est. minutes", "ACs covered", "Known-defect", "Needs confirmation",
               "Blocked", "Not-repeatable", "Run last", "Open flags"])
    tot = []
    for r in results:
        st = stats(r)
        tot.append(st)
        s2.append([r.key, r.summary, st["cases"], st["steps"], st["mins"], f"{st['acs_cov']} of {st['acs']}", st["kd"], st["nc"],
                   st["bl"], st["nr"], st["rl"], st["flags"]])
    s2.append(["Total", "", sum(t["cases"] for t in tot), sum(t["steps"] for t in tot), sum(t["mins"] for t in tot),
               f"{sum(t['acs_cov'] for t in tot)} of {sum(t['acs'] for t in tot)}", sum(t["kd"] for t in tot), sum(t["nc"] for t in tot),
               sum(t["bl"] for t in tot), sum(t["nr"] for t in tot), sum(t["rl"] for t in tot), sum(t["flags"] for t in tot)])
    for cell in s2[1]:
        cell.font = Font(bold=True)
        cell.fill = hfill
    for cell in s2[s2.max_row]:
        cell.font = Font(bold=True)
    for col, w in zip("ABCDEFGHIJKL", [10, 70, 11, 8, 12, 12, 13, 13, 9, 14, 9, 10]):
        s2.column_dimensions[col].width = w

    s3 = wb.create_sheet("How to use")
    modules = sorted({c["module"] for r in results for c in r.cases})
    for line in ["How to use this file",
                 "1. Sheet \"Test Cases\" follows qmetry-import-template.xlsx: headers on row 3, one test case = one block of rows; the first row holds the case fields and step 1.",
                 "2. In QMetry's import wizard, map each column header to the matching QMetry field. Owner is left empty for the Testing Lead.",
                 "3. The first line of each Description is the generator's test ID (e.g. AUR-201-TC01), used by the review reports.",
                 "4. Labels: known-defect = expected result describes the intended behaviour and fails until the defect is fixed; "
                 "not-repeatable = needs fresh recommendation data; run-last = blocks the test account for a while; "
                 "blocked = can run only when the needed data exists in dev; needs-confirmation = expected result not yet confirmed by the team, so a failure is not a confirmed defect.",
                 f"5. All labels, categories, modules ({', '.join(modules)}) and requirement IDs ({span}) used here are in the QMetry settings (config/qmetry_settings.json, Demo / assumed). Check them against the real QMetry project before import.",
                 "6. TEST_USER, TEST_PASSWORD and AURORA_URL are placeholders; real values are given to the tester separately."]:
        s3.append([line])
    s3.column_dimensions["A"].width = 140
    s3["A1"].font = Font(bold=True)
    wb.save(path)
    return path


# ---------------------------------------------------------------- all outputs

def _get(obj, key, default=None):
    if obj is None:
        return default
    if isinstance(obj, dict):
        return obj.get(key, default)
    try:
        return getattr(obj, key)
    except (AttributeError, KeyError):
        return default


def export_all(results: list[StoryResult], cfg, out_dir) -> list[Path]:
    """Per story: out_dir/<story>/{json, review, xlsx (if excel.per_story)}; combined workbook in out_dir."""
    out_dir = Path(out_dir)
    excel = _get(cfg, "excel", {}) or {}
    per_story = _get(excel, "per_story", True)
    combined = _get(excel, "combined", True)
    name = _get(excel, "combined_name", "aurora-testcases.xlsx")
    paths: list[Path] = []
    for r in results:
        d = out_dir / r.key
        paths.append(write_json(r, d))
        paths.append(write_review(r, d))
        if per_story:
            paths.append(write_xlsx([r], d / f"{r.key}-testcases.xlsx"))
    if combined and results:
        paths.append(write_xlsx(results, out_dir / name))
    return paths
