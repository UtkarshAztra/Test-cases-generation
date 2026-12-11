"""Dashboard: trace reader (store.trace_runs) and the pure aggregation (ui/dashboard.py).
Spec: .claude/specs/Phase1/improvements/dashboard/03.dashboard.md"""
import copy
import json
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest

from testcase_gen.agent import rules
from testcase_gen.ui import dashboard as D
from testcase_gen.ui import store as S
from testcase_gen.ui import types_summary as TS

REPO = Path(__file__).resolve().parents[2]


def _cfg(tmp_path):
    return SimpleNamespace(out_dir=tmp_path / "out")


def _write_trace(tmp_path, key, run_id, lines):
    d = tmp_path / "out" / key / "trace"
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"{run_id}.jsonl"
    p.write_text("".join((l if isinstance(l, str) else json.dumps(l)) + "\n" for l in lines), encoding="utf-8")
    return p


def _line(step="write", ok=True, ts="2026-12-09T10:00:10+00:00", **kw):
    return {"run_id": "x", "ts": ts, "story": "AUR-1", "step": step, "attempt": 1, "model": "m",
            "messages": [{"role": "user", "content": "SECRET PROMPT"}], "response": "SECRET RESPONSE",
            "errors": ["boom"], "ok": ok, "input_tokens": 10, "output_tokens": 5, "latency_s": 1.5, **kw}


# ---------------------------------------------------------------- T1 trace_runs
def test_trace_runs_keeps_only_numeric_fields(tmp_path):
    _write_trace(tmp_path, "AUR-1", "20261209T100000Z-aaaaaa",
                 [_line(), "not json", json.dumps([1, 2]), {"step": "event", "event": "x", "ts": "2026"}])
    runs = S.trace_runs(_cfg(tmp_path), "AUR-1")
    assert len(runs) == 1 and len(runs[0]["lines"]) == 1
    line = runs[0]["lines"][0]
    assert set(line) <= set(S.TRACE_KEEP)
    assert "SECRET" not in json.dumps(runs)


def test_trace_runs_missing_folder_and_order(tmp_path):
    assert S.trace_runs(_cfg(tmp_path), "AUR-1") == []
    _write_trace(tmp_path, "AUR-1", "20261209T100000Z-aaaaaa", [_line()])
    _write_trace(tmp_path, "AUR-1", "20261210T100000Z-bbbbbb", [_line()])
    assert [r["run_id"] for r in S.trace_runs(_cfg(tmp_path), "AUR-1")] == [
        "20261210T100000Z-bbbbbb", "20261209T100000Z-aaaaaa"]


def test_trace_runs_cache_hit_and_reread(tmp_path, monkeypatch):
    p = _write_trace(tmp_path, "AUR-1", "20261209T100000Z-aaaaaa", [_line()])
    calls = []
    real = S._read_trace
    monkeypatch.setattr(S, "_read_trace", lambda path: calls.append(path) or real(path))
    S.trace_runs(_cfg(tmp_path), "AUR-1")
    S.trace_runs(_cfg(tmp_path), "AUR-1")
    assert len(calls) == 1  # unchanged file: cached
    with open(p, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(_line(step="plan")) + "\n")
    runs = S.trace_runs(_cfg(tmp_path), "AUR-1")
    assert len(calls) == 2 and len(runs[0]["lines"]) == 2


def test_trace_runs_returns_copies(tmp_path):
    _write_trace(tmp_path, "AUR-1", "20261209T100000Z-aaaaaa", [_line()])
    S.trace_runs(_cfg(tmp_path), "AUR-1")[0]["lines"][0]["step"] = "changed"
    assert S.trace_runs(_cfg(tmp_path), "AUR-1")[0]["lines"][0]["step"] == "write"


# ---------------------------------------------------------------- T2 run_stats
def test_run_stats_counts_and_duration():
    lines = [{"step": "plan", "ok": True, "ts": "2026-12-09T10:00:30+00:00", "input_tokens": 5, "output_tokens": 1},
             {"step": "write", "ok": False, "ts": "2026-12-09T10:01:00+00:00", "input_tokens": 5},
             {"step": "write", "ok": True, "ts": "2026-12-09T10:02:00.600000+00:00"},
             {"step": "reviewer", "ok": True, "ts": "2026-12-09T10:03:00+00:00"},
             {"step": "reviewer", "ok": True, "ts": "2026-12-09T10:00:05+00:00", "replayed": True, "input_tokens": 99}]
    before = copy.deepcopy(lines)
    s = D.run_stats("20261209T100000Z-abc123", lines)
    assert s["started_at"] == "2026-12-09T10:00:00+00:00" and s["duration_s"] == 180
    assert (s["llm_calls"], s["failed_attempts"], s["replayed"], s["reviewer_ok"]) == (4, 1, 1, 1)
    assert (s["input_tokens"], s["output_tokens"]) == (10, 1)
    assert lines == before


def test_run_stats_bad_run_id_and_empty():
    s = D.run_stats("weird", [{"ts": "2026-12-09T10:00:00+00:00"}, {"ts": "2026-12-09T10:00:42+00:00"}])
    assert s["started_at"] == "2026-12-09T10:00:00+00:00" and s["duration_s"] == 42
    e = D.run_stats("20261209T100000Z-x", [])
    assert e["duration_s"] is None and e["llm_calls"] == 0
    assert D.run_stats(None, "junk")["llm_calls"] == 0


@pytest.mark.parametrize("key,dur,calls,failed", [("AUR-201", 867, 21, 6), ("AUR-202", 378, 12, 1),
                                                  ("AUR-203", 584, 15, 3)])
def test_run_stats_real_traces(key, dur, calls, failed):
    cfg = SimpleNamespace(out_dir=REPO / "out")
    if not (REPO / "out" / key / "trace").is_dir():
        pytest.skip(f"out/{key}/trace not present")
    runs = S.trace_runs(cfg, key)
    s = D.run_stats(runs[-1]["run_id"], runs[-1]["lines"])  # the oldest run = the 2026-12-09 one
    assert (s["duration_s"], s["llm_calls"], s["failed_attempts"], s["reviewer_ok"]) == (dur, calls, failed, 2)


# ---------------------------------------------------------------- T3 story_row
def _status(key="KAN-4", ik="AUR-201", st="committed"):
    return {"key": key, "internal_key": ik, "summary": "Sign in", "status": st, "status_text": st.title()}


def _data(n=3, run="20261209T100000Z-aaaaaa"):
    return {"note": f"Generated by TestCase-Gen agent (run {run}); 1 input / 1 output tokens, 0 events.",
            "outline": [{}] * n, "review_rounds": [{}, {}],
            "test_cases": [{"id": f"AUR-201-TC0{i}", "priority": p} for i, p in
                           zip(range(1, n + 1), ["Critical", "High", "Medium", "Low"])]}


def _ts_sum():
    return {"available": True, "applied": 2, "gaps": 1, "other": [],
            "types": [{"type": t, "applies": t in ("Smoke", "Accessibility"), "count": 1 if t == "Smoke" else 0}
                      for t in rules.FLAGGED_UI_TYPES]}


def _rs_sum():
    return {"available": True, "totals": {"cases": 3, "pass_all": 2, "with_issues": 1, "edited_since_review": 0},
            "coverage": {"covered": 1, "total": 2, "acs": [{"state": "covered"}, {"state": "gap"}]},
            "open": [{}, {}, {}]}


def _runs():
    line = {"step": "reviewer", "ok": True, "ts": "2026-12-09T10:05:00+00:00"}
    return [{"run_id": "20261208T100000Z-old000", "lines": [dict(line, ts="2026-12-08T10:01:00+00:00")]},
            {"run_id": "20261209T100000Z-aaaaaa", "lines": [line]}]


def test_story_row_committed_full():
    states = {f"AUR-201-TC0{i}": {"state": "committed"} for i in (1, 2)} | {"AUR-201-TC03": {"state": "changed"}}
    out = D.story_row(_status(), _data(), case_states=states, type_summary=_ts_sum(), review_summary=_rs_sum(),
                      questions_open=4, runs=_runs(), baseline_count=3, written_count=3)
    r = out["row"]
    assert (r["cases"], r["qmetry_committed"], r["qmetry_changed"]) == (3, 2, 1)
    assert (r["types_applied"], r["types_total"], r["type_gaps"]) == (2, 13, 1)
    assert (r["acs_covered"], r["acs_total"], r["gap_acs"], r["gaps"]) == (1, 2, 1, 2)
    assert (r["pass_all"], r["with_issues"], r["open_flags"], r["open_questions"]) == (2, 1, 3, 4)
    assert r["last_run"] == "2026-12-09T10:00:00+00:00" and r["error"] is None
    cur, old = out["runs"]
    assert cur["result"] == D.CURRENT and (cur["planned"], cur["written"], cur["after_review"]) == (3, 3, 3)
    assert cur["review_rounds"] == 2 and cur["duration_s"] == 300
    assert old["result"] == D.REPLACED and old["planned"] is None and old["review_rounds"] == 1


def test_story_row_no_cases_no_runs():
    out = D.story_row(_status("KAN-8", "AUR-205", "none"), None, questions_open=10, runs=[])
    r = out["row"]
    assert r["cases"] is None and r["open_questions"] == 10 and r["last_run"] is None and out["runs"] == []


def test_story_row_run_without_file():
    out = D.story_row(_status("KAN-8", "AUR-205", "failed"), None, runs=_runs()[:1])
    assert out["runs"][0]["result"] == D.NO_FILE


def test_story_row_without_review_data():
    r = D.story_row(_status(), _data(), case_states={}, type_summary={"available": False},
                    review_summary={"available": False}, runs=[])["row"]
    assert r["review_missing"] and r["pass_all"] is None and r["types_applied"] is None


def test_story_row_never_raises_and_does_not_mutate():
    data = _data()
    before = copy.deepcopy(data)
    D.story_row(_status(), data, case_states={}, type_summary=_ts_sum(), review_summary=_rs_sum(), runs=_runs())
    assert data == before
    bad = D.story_row(_status(), {"test_cases": "nope", "note": 5}, case_states="x", type_summary=[],
                      review_summary=7, runs="y")
    assert bad["row"]["cases"] == 0 or bad["row"]["error"] == D.STORY_ERROR


# ---------------------------------------------------------------- T4 overall
def _ov(rows):
    return D.overall(rows, priorities=["Critical", "High", "Medium", "Low"], priority_map={"Critical": "Blocker"},
                     flagged_types=rules.FLAGGED_UI_TYPES, short=TS.SHORT, usability_note=TS.USABILITY_NOTE)


def test_overall_sums_rows():
    a = D.story_row(_status(), _data(), case_states={"AUR-201-TC01": {"state": "committed"}},
                    type_summary=_ts_sum(), review_summary=_rs_sum(), questions_open=2, runs=[])["row"]
    b = D.story_row(_status("KAN-6", "AUR-203", "draft"), {**_data(2), "test_cases": [
        {"id": "x1", "priority": "High"}, {"id": "x2", "priority": "Weird"}]}, case_states={},
        type_summary=_ts_sum(), review_summary={"available": False}, questions_open=1, runs=[])["row"]
    c = D.story_row(_status("KAN-8", "AUR-205", "none"), None, questions_open=5)["row"]
    o = _ov([a, b, c])
    st = o["stories"]
    assert st == {"total": 3, "generated": 2, "committed": 1, "draft": 1, "not_started": 1}
    assert st["committed"] + st["draft"] + st["not_started"] == st["total"]
    assert o["cases"]["total"] == 5 and o["cases"]["committed"] == 1
    assert [(p["name"], p["count"]) for p in o["cases"]["by_priority"]] == [
        ("Critical", 1), ("High", 2), ("Medium", 1), ("Low", 0), ("Other", 1)]
    assert o["cases"]["by_priority"][0]["label"] == "Critical (Blocker in QMetry)"
    assert [t["type"] for t in o["types"]] == list(rules.FLAGGED_UI_TYPES)
    assert o["types"][0]["count"] == 2 and o["types"][0]["stories_applied"] == ["KAN-4", "KAN-6"]
    assert o["adherence"] == {"pass_all": 2, "with_issues": 1, "cases": 3, "edited_since_review": 0,
                              "stories_without_review": 1}
    assert o["open"] == {"questions": 8, "review_flags": 3}
    assert "_types" not in D.public(a) and "key" in D.public(a)


def test_overall_never_raises():
    assert _ov("junk")["stories"]["total"] == 0
    assert _ov([{"cases": "x"}, None])["stories"]["total"] == 1


# ---------------------------------------------------------------- real files (spec §1.2)
@pytest.fixture
def real_client(tmp_path):
    """The real saved files copied to tmp (read-only source), served by the real app without Jira/QMetry/LLM."""
    src = REPO / "out"
    need = [src / "_ui" / "stories.json", src / "qmetry-map.json"] + \
        [src / k / f"{k}-testcases.json" for k in ("AUR-201", "AUR-202", "AUR-203")]
    if not all(p.exists() for p in need):
        pytest.skip("real out/ files not present")
    from fastapi.testclient import TestClient

    from testcase_gen.agent import config as C
    from testcase_gen.agent.trace import clear_secrets
    from testcase_gen.ui.server import create_app
    out = tmp_path / "out"
    (out / "_ui").mkdir(parents=True)
    shutil.copyfile(src / "_ui" / "stories.json", out / "_ui" / "stories.json")
    shutil.copyfile(src / "qmetry-map.json", out / "qmetry-map.json")
    for k in ("AUR-201", "AUR-202", "AUR-203"):
        shutil.copytree(src / k, out / k, ignore=shutil.ignore_patterns("history"))
    kroot = tmp_path / "knowledge"
    shutil.copytree(REPO / "testcase_gen" / "knowledge", kroot)
    cfg = C.load_config().with_paths(out=out, knowledge=kroot)
    yield TestClient(create_app(cfg, jira_client=object(), qmetry_client=object()))
    clear_secrets()


def test_real_numbers_match_spec(real_client):
    j = real_client.get("/api/dashboard").json()
    o = j["overall"]
    assert o["stories"] == {"total": 5, "generated": 3, "committed": 2, "draft": 1, "not_started": 2}
    assert (o["cases"]["total"], o["cases"]["committed"]) == (64, 40)
    assert [p["count"] for p in o["cases"]["by_priority"]] == [5, 26, 30, 3]
    assert o["coverage"] == {"acs_covered": 20, "acs_total": 20, "gap_acs": 0, "gap_types": 0}
    assert (o["adherence"]["pass_all"], o["adherence"]["with_issues"], o["adherence"]["cases"]) == (45, 19, 64)
    assert o["open"]["review_flags"] == 27
    if o["open"]["questions"] != 40:              # the real questions file changes as the team answers / adds
        print("knowledge changed since the dashboard spec:", o["open"])
    assert {t["short"]: t["count"] for t in o["types"]} == {
        "Smoke": 3, "Functional": 29, "Validation": 5, "Negative": 5, "Boundary": 4, "Equivalence": 12,
        "UI flow": 8, "States & messages": 41, "Visual / layout": 1, "Accessibility": 5, "Responsive": 0,
        "Cross-browser": 0, "Formats": 0}
    rows = {r["key"]: r for r in j["stories"]}
    assert [(rows[k]["cases"], rows[k]["types_applied"], rows[k]["pass_all"], rows[k]["open_flags"],
             rows[k]["qmetry_committed"]) for k in ("KAN-4", "KAN-5", "KAN-6")] == [
        (26, 9, 18, 14, 26), (14, 5, 9, 6, 14), (24, 6, 18, 7, 0)]
    assert rows["KAN-8"]["cases"] is None
    oq = {k: rows[k]["open_questions"] for k in ("KAN-4", "KAN-5", "KAN-6", "KAN-8")}
    if oq != {"KAN-4": 15, "KAN-5": 10, "KAN-6": 5, "KAN-8": 10}:   # real questions file: changes as the team works
        print("knowledge changed since the dashboard spec:", oq)
    runs = {r["story_key"]: r for r in j["runs"]}
    assert [(runs[k]["duration_s"], runs[k]["llm_calls"], runs[k]["failed_attempts"], runs[k]["review_rounds"],
             runs[k]["planned"], runs[k]["written"], runs[k]["after_review"]) for k in ("KAN-4", "KAN-5", "KAN-6")] == [
        (867, 21, 6, 2, 26, 26, 26), (378, 12, 1, 2, 14, 14, 14), (584, 15, 3, 2, 24, 24, 24)]
