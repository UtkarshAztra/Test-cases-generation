"""Live, read-only QMetry check (TCGEN_LIVE=1). Uses QMETRY_BASE_URL / QMETRY_API_KEY from .env.

The client is created read-only, so any create/update call would raise before it is sent.
"""
from __future__ import annotations

import json

import pytest

from testcase_gen.agent import config as C
from testcase_gen.agent import qmetry as Q

pytestmark = pytest.mark.live


def test_live_qmetry_preview_read_only(tmp_path):
    cfg = C.load_config().with_paths(out=tmp_path / "out")
    client = Q.client_from_config(cfg)                 # read-only
    pid = cfg.qmetry.project_id
    assert {p["name"] for p in client.priorities(pid)}, "no priorities returned"
    assert {s["name"] for s in client.statuses(pid)}, "no statuses returned"
    assert isinstance(client.labels(pid), list) and isinstance(client.folders(pid), list)
    assert {r["name"] for r in client.execution_results(pid)} >= {"Pass", "Fail", "Blocked"}

    d = tmp_path / "out" / "KAN-8"
    d.mkdir(parents=True)
    case = {"id": "KAN-8-TC01", "summary": "Live preview probe", "priority": "Critical", "status": "New", "owner": "",
            "labels": ["supply-protection", "smoke"], "category": "Smoke", "estimated_minutes": 1,
            "module": "Supply Protection", "requirement_id": "KAN-8", "covers": ["AC1"], "ui_test_types": ["Smoke"],
            "description": "Test ID: KAN-8-TC01\nGoal: probe.", "steps": [
                {"step_no": 1, "step_description": "Open", "input_data": "", "expected_outcome": "Opens"}]}
    (d / "KAN-8-testcases.json").write_text(json.dumps({"story": "KAN-8", "test_cases": [case]}), encoding="utf-8")
    plan = Q.preview(cfg, client=client)
    assert len(plan.items) == 1 and plan.items[0]["story"] == "KAN-8"
    assert not [p for p in plan.problems if p["kind"] == "story link"], plan.render()
    assert [m for m, p in client.calls if not (m == "GET" or p.endswith("/search"))] == []
