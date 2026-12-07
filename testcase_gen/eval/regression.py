"""T30 regression gate: run before merging changes to prompts/, knowledge/playbook/, rules.py or model config.

1. port parity + seeded-fault + guard tests (offline, always)
2. one gold comparison run (live, only with --live), compared with eval/baseline.json:
   fails if the score is more than 3 points below the recorded median.
Usage: python -m testcase_gen.eval.regression [--live]
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
GOLD = REPO / "My_docs" / "testcase-gen-agent" / "test-cases"
OFFLINE_TESTS = ["testcase_gen/tests/test_port_parity.py", "testcase_gen/tests/test_check_rules.py",
                 "testcase_gen/tests/test_review_loop.py", "testcase_gen/tests/test_export.py"]
TOLERANCE = 0.03


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", action="store_true", help="also run one gold comparison")
    a = ap.parse_args(argv)
    tests = OFFLINE_TESTS + [t for t in ("testcase_gen/tests/test_guard.py",) if (REPO / t).exists()]
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", *tests], cwd=REPO)
    if r.returncode != 0:
        print("REGRESSION: offline gate failed")
        return 1
    print("offline gate: OK")
    if not a.live:
        return 0
    base_p = HERE / "baseline.json"
    if not base_p.exists():
        print("no baseline.json yet: run `testcase-gen compare --repeats 3` first")
        return 2
    base = json.loads(base_p.read_text(encoding="utf-8"))
    from testcase_gen.agent.config import load_config
    from testcase_gen.eval.compare_gold import run_compare
    cfg = load_config()
    med, runs = run_compare(cfg.with_paths(out=cfg.out_dir / "regression"), GOLD, 1)
    floor = base["median_overall"] - TOLERANCE
    print(f"score {med:.1%} vs baseline {base['median_overall']:.1%} (floor {floor:.1%})")
    return 0 if med >= floor and all(r["valid"] for r in runs) else 1


if __name__ == "__main__":
    sys.exit(main())
