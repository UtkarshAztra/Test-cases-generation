"""Compare an agent results.xlsx with the Phase 0 run (plan 04 T43).

    uv run python -m testcase_gen.eval.phase0_run_compare out/results/results.xlsx \
        My_docs/testcase-gen-agent/test-results/results.xlsx [--md diff.md]

Prints totals per result class and every case whose result differs. Exit 0 = same classes, 1 = differences
(each one needs a line in results-summary.md: dev data drift, script-side, or new finding).
"""
from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

from testcase_gen.agent.rules import RESULTS

ALIASES = {"fail (known defect)": "Failed (known defect)", "fail (needs confirmation)": "Failed (needs confirmation)",
           "passed": "Pass", "failed": "Fail"}


def normalise_result(v) -> str:
    s = " ".join(str(v or "").split())
    return ALIASES.get(s.lower(), next((r for r in RESULTS if r.lower() == s.lower()), s))


def read_results(path) -> dict[str, dict]:
    import openpyxl
    ws = openpyxl.load_workbook(path, read_only=True, data_only=True)["Results"]
    rows = list(ws.iter_rows(values_only=True))
    hdr_i = next(i for i, r in enumerate(rows) if r and r[0] == "Test ID")
    hdr = list(rows[hdr_i])
    ci = {h: hdr.index(h) for h in ("Test ID", "Story", "Result")}
    out = {}
    for r in rows[hdr_i + 1:]:
        if r and r[ci["Test ID"]]:
            out[str(r[ci["Test ID"]]).strip()] = {"story": r[ci["Story"]], "result": normalise_result(r[ci["Result"]])}
    return out


def compare(agent_path, phase0_path) -> dict:
    a, p = read_results(agent_path), read_results(phase0_path)
    diffs = [{"test_id": t, "phase0": p[t]["result"], "agent": a[t]["result"]}
             for t in sorted(set(a) & set(p)) if a[t]["result"] != p[t]["result"]]
    res = {
        "totals": {"agent": Counter(v["result"] for v in a.values()),
                   "phase0": Counter(v["result"] for v in p.values())},
        "differences": diffs,
        "missing_in_agent": sorted(set(p) - set(a)),
        "extra_in_agent": sorted(set(a) - set(p)),
    }
    res["match"] = not (diffs or res["missing_in_agent"] or res["extra_in_agent"])
    return res


def to_markdown(res: dict) -> str:
    lines = ["| Result | Phase 0 | Agent |", "|---|---|---|"]
    for r in RESULTS:
        lines.append(f"| {r} | {res['totals']['phase0'].get(r, 0)} | {res['totals']['agent'].get(r, 0)} |")
    lines.append(f"| Total | {sum(res['totals']['phase0'].values())} | {sum(res['totals']['agent'].values())} |")
    lines += ["", f"Differences: {len(res['differences'])}"]
    lines += [f"- {d['test_id']}: Phase 0 {d['phase0']} -> agent {d['agent']}" for d in res["differences"]]
    if res["missing_in_agent"]:
        lines.append("Missing in agent results: " + ", ".join(res["missing_in_agent"]))
    if res["extra_in_agent"]:
        lines.append("Only in agent results: " + ", ".join(res["extra_in_agent"]))
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("agent")
    ap.add_argument("phase0")
    ap.add_argument("--md", default=None, help="also write the comparison as markdown")
    args = ap.parse_args(argv)
    res = compare(args.agent, args.phase0)
    text = to_markdown(res)
    print(text)
    if args.md:
        Path(args.md).write_text(text, encoding="utf-8")
    return 0 if res["match"] else 1


if __name__ == "__main__":
    sys.exit(main())
