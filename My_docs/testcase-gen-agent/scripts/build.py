"""Generate the Aurora Phase 0 UI test cases (JSON, review reports, QMetry Excel).

Usage (from any folder):
    python build.py                 # writes to <testcase-gen-agent>/test-cases (overwrites existing files)
    python build.py --out <folder>  # writes to another folder
    python build.py --dry-run       # runs all checks and prints stats, writes nothing
"""
import argparse, json, re, sys, os
from collections import OrderedDict
from pathlib import Path
import openpyxl
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side

HERE = Path(__file__).resolve().parent            # .../My_docs/testcase-gen-agent/scripts
sys.path.insert(0, str(HERE))
from common import QUALITY_BANNED
import s201, s202, s203, s204, s205

MY_DOCS = HERE.parent.parent                       # .../My_docs
DEFAULT_OUT = HERE.parent / "test-cases"
STORIES_FILE = MY_DOCS / "Agent-TestCase-Gen" / "phase0" / "jira-input" / "aurora-jira-stories-real.json"
OUT = str(DEFAULT_OUT)
STORIES = json.load(open(STORIES_FILE, encoding="utf-8"))
SUMMARY = {i["key"]: i["fields"]["summary"] for i in STORIES["issues"]}
DATE = "2 Dec 2026"

DECISIONS = {
    "AUR-201": [1, 2, 3],
    "AUR-202": [4, 9],
    "AUR-203": [9, 10],
    "AUR-204": [4, 5, 6, 7],
    "AUR-205": [7, 8, 9, 11],
}
DECISION_TEXT = {
    1: "Login errors expect the server's own message (AC4, test-data.md); cases labelled known-defect.",
    2: "Lockout uses the defaults (5 tries, 15 minutes); cases marked Run last, with one successful sign-in afterwards.",
    3: "Single sign-on is off in dev; no SSO cases.",
    4: "Unsaved edits are lost with no warning on window switch, page leave or refresh (intended).",
    5: "Partial save failure: expected result is kept (valid rows saved, invalid row keeps its value, red error stays), but the team has not answered; labelled needs-confirmation (assumptions.md, decision 4, 2 Dec 2026).",
    6: "Override has no maximum (no maximum-boundary case); Reason limit is 500 characters.",
    7: "No success or confirmation messages after Save or Approve.",
    8: "Quantity 0 making Approve fail for all rows is a defect; expected: other rows approved (known-defect).",
    9: "Functionality, not numbers: amounts are only checked as shown.",
    10: "Home Supply Protection card is dummy data; no cases for its numbers.",
    11: "Approve cases: precondition \"fresh recommendation data\", labelled not-repeatable.",
}


def check(mod):
    issues = []
    acs = set(mod.ACS)
    covered = set(a for c in mod.CASES for a in c["covers"])
    for a in sorted(acs - covered):
        issues.append(("coverage", a, "no case covers this acceptance criterion"))
    for a in sorted(covered - acs):
        issues.append(("coverage", a, "case cites an unknown AC"))
    ids = [c["id"] for c in mod.CASES]
    if len(ids) != len(set(ids)):
        issues.append(("ids", "-", "duplicate case ids"))
    for c in mod.CASES:
        txt = json.dumps(c, ensure_ascii=False)
        for w in QUALITY_BANNED:
            for s in c["steps"]:
                for f in ("step_description", "expected_outcome"):
                    if re.search(r"\b" + re.escape(w) + r"\b", s[f], re.I):
                        issues.append(("vague word", c["id"], f"step {s['step_no']} {f}: '{w}'"))
        for s in c["steps"]:
            if not s["expected_outcome"].strip() or not s["step_description"].strip():
                issues.append(("empty step", c["id"], f"step {s['step_no']}"))
        for part in ("Goal:", "Preconditions:", "Acceptance criteria covered:", "Assumptions:"):
            if part not in c["description"]:
                issues.append(("description", c["id"], f"missing {part}"))
        if c["labels"][0] not in ("login", "supply-protection"):
            issues.append(("labels", c["id"], "first label is not the page label"))
        kd = "known-defect" in c["labels"]
        if kd != ("Known defect" in c["description"]):
            issues.append(("known-defect", c["id"], "label and note do not match"))
        nr = "not-repeatable" in c["labels"]
        if nr and "Fresh recommendation data" not in c["description"]:
            issues.append(("not-repeatable", c["id"], "missing fresh-data precondition"))
        if ("Approve" in c["summary"] or "approved" in c["summary"]) and any("Click" in s["step_description"] and "Approve" in s["step_description"] for s in c["steps"]) \
                and not nr and "greyed out, click it" not in txt:
            issues.append(("not-repeatable", c["id"], "clicks Approve but not labelled not-repeatable"))
        if "blocked" in c["labels"] and "can run only when" not in c["description"]:
            issues.append(("blocked", c["id"], "missing 'can run only when' precondition"))
        if "needs-confirmation" in c["labels"] and "not a confirmed defect" not in c["description"]:
            issues.append(("needs-confirmation", c["id"], "missing note"))
        if "run-last" in c["labels"] and "RUN LAST" not in c["description"]:
            issues.append(("run-last", c["id"], "Run last note missing"))
        if re.search(r"@aztra|password\s*[:=](?!\s*(TEST|WrongPass|the|\"|\\\"))", txt, re.I):
            issues.append(("credentials", c["id"], "possible real credential"))
        if c["status"] != "New" or c["owner"] != "":
            issues.append(("fields", c["id"], "status/owner"))
    for t, applies, why in mod.UI_TYPES:
        if applies and not why.startswith("Covered by") and not any(t in c["ui_types"] for c in mod.CASES):
            issues.append(("ui type", t, "applies but no case is tagged with it"))
    return issues


def write_json(mod):
    data = OrderedDict(story=mod.KEY, story_summary=SUMMARY[mod.KEY], generated=DATE,
                       note="Phase 0 output. UI test cases only. Status New, owner empty. TEST_USER / TEST_PASSWORD are placeholders.",
                       page_model=mod.PAGE_MODEL, acceptance_criteria=mod.ACS,
                       test_cases=[{k: v for k, v in c.items() if k != "ui_types"} | {"ui_test_types": c["ui_types"]} for c in mod.CASES])
    with open(os.path.join(OUT, f"{mod.KEY}-testcases.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def lab(c, l):
    return l in c["labels"]


def stats(mod):
    cs = mod.CASES
    return dict(cases=len(cs), acs=len(mod.ACS), acs_cov=len(set(a for c in cs for a in c["covers"]) & set(mod.ACS)),
                kd=sum(lab(c, "known-defect") for c in cs), nr=sum(lab(c, "not-repeatable") for c in cs),
                rl=sum(lab(c, "run-last") for c in cs), flags=len(mod.FLAGS),
                bl=sum(lab(c, "blocked") for c in cs), nc=sum(lab(c, "needs-confirmation") for c in cs),
                steps=sum(len(c["steps"]) for c in cs), mins=sum(c["estimated_minutes"] for c in cs))


def md_escape(s):
    return s.replace("|", "\\|").replace("\n", "<br>")


def write_review(mod, issues):
    st = stats(mod)
    cs = mod.CASES
    L = [f"# {mod.KEY} review report", "",
         f"**Story:** {SUMMARY[mod.KEY]}  ",
         f"**Generated:** {DATE} (Phase 0, Claude Code baseline)  ",
         f"**Files:** `{mod.KEY}-testcases.json`, rows in `aurora-testcases.xlsx`", "",
         "## Summary", "",
         "| Test cases | Steps | Est. minutes | ACs covered | Known-defect | Needs confirmation | Blocked | Not-repeatable | Run last | Open flags |",
         "|---|---|---|---|---|---|---|---|---|---|",
         f"| {st['cases']} | {st['steps']} | {st['mins']} | {st['acs_cov']} of {st['acs']} | {st['kd']} | {st['nc']} | {st['bl']} | {st['nr']} | {st['rl']} | {st['flags']} |", "",
         "Priorities: " + ", ".join(f"{p} {sum(c['priority'] == p for c in cs)}" for p in ("Critical", "High", "Medium", "Low")) + ".", "",
         "Sources: the story (Jira JSON), `context/pages/*.md`, `context/test-data.md`, `context/ui-patterns.md`, screenshots, the playbook (agent-idea.md section 4) "
         "and the previous test cases (style only).", "",
         "## Page model", "", "```json", json.dumps(mod.PAGE_MODEL, ensure_ascii=False, indent=2), "```", "",
         "## Acceptance criteria coverage", "",
         "| AC | Criterion (short) | Cases |", "|---|---|---|"]
    for a, t in mod.ACS.items():
        ids = [c["id"].split("-TC")[1] for c in cs if a in c["covers"]]
        L.append(f"| {a} | {md_escape(t)} | {', '.join('TC' + i for i in ids) or '**none**'} |")
    L += ["", "## UI test type coverage", "", "Only the playbook's UI types (section 4.1) are checked.", "",
          "| UI test type | Applies? | Why | Cases |", "|---|---|---|---|"]
    for t, applies, why in mod.UI_TYPES:
        ids = [c["id"].split("-TC")[1] for c in cs if t in c["ui_types"]]
        L.append(f"| {t} | {'Yes' if applies else 'No'} | {md_escape(why)} | {', '.join('TC' + i for i in ids) or '—'} |")
    L += ["", "Usability (type 14) is a checklist item and is not flagged.", "",
          "## Test cases", "", "| ID | Summary | Priority | Category | Labels | Covers | Est. min |", "|---|---|---|---|---|---|---|"]
    for c in cs:
        L.append(f"| {c['id']} | {md_escape(c['summary'])} | {c['priority']} | {c['category']} | {', '.join(c['labels'])} | {', '.join(c['covers']) or '—'} | {c['estimated_minutes']} |")
    L += ["", "## Team decisions applied", ""]
    L += [f"- Decision {n}: {DECISION_TEXT[n]}" for n in DECISIONS[mod.KEY]]
    L += ["", "## Review rounds", ""]
    L += [f"- {n}" for n in mod.REVIEW_NOTES]
    L += ["", "**Final automated quality check** (AC coverage, one goal and description parts, no vague words, every step has an expected outcome, "
          "page label first, known-defect / not-repeatable / run-last labels match their notes, no real credentials, Status New, Owner empty): "
          + ("all passed." if not issues else f"{len(issues)} issue(s) left:")]
    for i in issues:
        L.append(f"- {i[0]} — {i[1]}: {i[2]}")
    L += ["", "## Open flags (for a person to decide)", "", "| # | Flag | Detail | Suggested action |", "|---|---|---|---|"]
    for n, (f, d, a) in enumerate(mod.FLAGS, 1):
        L.append(f"| {n} | {md_escape(f)} | {md_escape(d)} | {md_escape(a)} |")
    L += ["", "## Not written (out of scope or excluded)", ""] + [f"- {s}" for s in mod.SKIPPED]
    kd = [c for c in cs if lab(c, "known-defect")]
    if kd:
        L += ["", "## Known-defect cases", "", "These cases expect the intended behaviour and will fail until the defect is fixed:", ""]
        L += [f"- {c['id']}: {c['summary']}" for c in kd]
    ncs = [c for c in cs if lab(c, "needs-confirmation")]
    if ncs:
        L += ["", "## Needs-confirmation cases", "", "The team has not confirmed the expected result. A failure here is not a confirmed defect until the team answers:", ""]
        L += [f"- {c['id']}: {c['summary']}" for c in ncs]
    run_tags = ("not-repeatable", "run-last", "blocked")
    nr = [c for c in cs if any(lab(c, t) for t in run_tags)]
    if nr:
        L += ["", "## Run order notes", "", "blocked = can run only when the needed data exists in dev.", ""]
        L += [f"- {c['id']} ({', '.join(l for l in c['labels'] if l in run_tags)}): {c['summary']}" for c in nr]
    with open(os.path.join(OUT, f"{mod.KEY}-review.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(L) + "\n")


def write_xlsx(mods):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Test Cases"
    head = ["Summary", "Description", "Priority", "Status", "Labels", "Owner", "Test Case Category", "Estimated Time (In Minutes)",
            "Module", "Requirement ID", "Step No.", "Step Description", "Input Data", "Expected Outcome"]
    ws.append(["Aurora UI test cases, Phase 0 (AUR-201 to AUR-205). QMetry import layout, one row per step. Status New, Owner empty."])
    ws.append([])
    ws.append(head)
    hfill = PatternFill("solid", fgColor="DDEBF7")
    thin = Side(style="thin", color="BFBFBF")
    for cell in ws[3]:
        cell.font = Font(bold=True)
        cell.fill = hfill
        cell.alignment = Alignment(wrap_text=True, vertical="top")
    ws["A1"].font = Font(bold=True, size=12)
    band = PatternFill("solid", fgColor="F7F7F7")
    k = 0
    for m in mods:
        for c in m.CASES:
            k += 1
            for s in c["steps"]:
                first = s["step_no"] == 1
                row = [c["summary"], c["description"], c["priority"], c["status"], ", ".join(c["labels"]), None,
                       c["category"], c["estimated_minutes"], c["module"], c["requirement_id"]] if first else [None] * 10
                row += [s["step_no"], s["step_description"], s["input_data"] or None, s["expected_outcome"]]
                ws.append(row)
                for cell in ws[ws.max_row]:
                    cell.alignment = Alignment(wrap_text=True, vertical="top")
                    cell.border = Border(top=thin if first else None)
                    if k % 2 == 0:
                        cell.fill = band
    widths = [40, 60, 10, 8, 30, 8, 14, 12, 16, 12, 7, 55, 30, 60]
    for i, w in enumerate(widths):
        ws.column_dimensions[openpyxl.utils.get_column_letter(i + 1)].width = w
    ws.freeze_panes = "B4"
    ws.auto_filter.ref = f"A3:N{ws.max_row}"

    s2 = wb.create_sheet("Summary")
    s2.append(["Story", "Story summary", "Test cases", "Steps", "Est. minutes", "ACs covered", "Known-defect", "Needs confirmation",
               "Blocked", "Not-repeatable", "Run last", "Open flags"])
    for m in mods:
        st = stats(m)
        s2.append([m.KEY, SUMMARY[m.KEY], st["cases"], st["steps"], st["mins"], f"{st['acs_cov']} of {st['acs']}", st["kd"], st["nc"],
                   st["bl"], st["nr"], st["rl"], st["flags"]])
    tot = [stats(m) for m in mods]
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
    for line in ["How to use this file",
                 "1. Sheet \"Test Cases\" follows qmetry-import-template.xlsx: headers on row 3, one test case = one block of rows; the first row holds the case fields and step 1.",
                 "2. In QMetry's import wizard, map each column header to the matching QMetry field. Owner is left empty for the Testing Lead.",
                 "3. The first line of each Description is the generator's test ID (e.g. AUR-201-TC01), used by the review reports.",
                 "4. Labels: known-defect = expected result describes the intended behaviour and fails until the defect is fixed; "
                 "not-repeatable = needs fresh recommendation data; run-last = blocks the test account for a while; "
                 "blocked = can run only when the needed data exists in dev; needs-confirmation = expected result not yet confirmed by the team, so a failure is not a confirmed defect.",
                 "5. All labels, categories, modules (Authentication, Supply Protection) and requirement IDs (AUR-201 to AUR-205) used here are in the demo QMetry settings (qmerty-demo-settings/qmetry-demo-settings.json, Demo / assumed). Check them against the real QMetry project before import.",
                 "6. TEST_USER, TEST_PASSWORD and AURORA_URL are placeholders; real values are given to the tester separately."]:
        s3.append([line])
    s3.column_dimensions["A"].width = 140
    s3["A1"].font = Font(bold=True)
    wb.save(os.path.join(OUT, "aurora-testcases.xlsx"))


def main():
    global OUT
    ap = argparse.ArgumentParser(description="Generate Aurora Phase 0 UI test cases.")
    ap.add_argument("--out", default=str(DEFAULT_OUT), help="output folder (default: test-cases next to this scripts folder)")
    ap.add_argument("--dry-run", action="store_true", help="run checks and print stats; write nothing")
    a = ap.parse_args()
    OUT = a.out
    mods = [s201, s202, s203, s204, s205]
    allok = True
    if not a.dry_run:
        os.makedirs(OUT, exist_ok=True)
    for m in mods:
        iss = check(m)
        if iss:
            allok = False
            for i in iss:
                print(m.KEY, *i)
        if not a.dry_run:
            write_json(m)
            write_review(m, iss)
    if not a.dry_run:
        write_xlsx(mods)
    for m in mods:
        print(m.KEY, stats(m))
    print(("DRY RUN, nothing written. " if a.dry_run else f"Written to {OUT}. ") + ("OK" if allok else "ISSUES"))
    return 0 if allok else 1


if __name__ == "__main__":
    sys.exit(main())
