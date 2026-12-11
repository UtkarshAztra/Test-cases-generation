"""T30 regression gate: run before merging changes to prompts/, knowledge/playbook/, rules.py or model config.

Runs the port parity + seeded-fault + guard tests (offline).
Usage: python -m testcase_gen.eval.regression
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
OFFLINE_TESTS = ["testcase_gen/tests/test_port_parity.py", "testcase_gen/tests/test_check_rules.py",
                 "testcase_gen/tests/test_review_loop.py", "testcase_gen/tests/test_export.py"]


def main(argv=None) -> int:
    tests = OFFLINE_TESTS + [t for t in ("testcase_gen/tests/test_guard.py",) if (REPO / t).exists()]
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", *tests], cwd=REPO)
    if r.returncode != 0:
        print("REGRESSION: offline gate failed")
        return 1
    print("offline gate: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
