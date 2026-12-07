import pytest

from testcase_gen.agent.rules import RESULTS
from testcase_gen.runner.run_cases import StepResults, classify

NOTE = ('Goal: x\nNotes: Known defect (Login A1, fix confirmed): today the red box shows "Login failed" '
        'instead of the expected text.')


def sr(failed_at=None, actual=None, **kw):
    s = StepResults("C", failed_at_step=failed_at, actual=actual)
    for k, v in kw.items():
        setattr(s, k, v)
    return s


ROWS = [
    # (labels, case extra, step results, expected result)
    ([], {}, sr(), "Pass"),
    (["login"], {}, sr(manual_at=3), "Pass"),
    ([], {}, sr(2, 'The page showed "Oops".'), "Fail"),
    (["known-defect"], {"known_defect_expect": "Login failed"}, sr(2, 'The page showed "Login failed".'),
     "Failed (known defect)"),
    (["known-defect"], {"known_defect_expect": "Login failed"}, sr(2, "The page showed  \"LOGIN\n failed\"."),
     "Failed (known defect)"),
    (["known-defect"], {"known_defect_expect": "Login failed"},
     sr(2, 'The page showed "Email and password are required.".'), "Fail"),               # AUR-201-TC10 (D14)
    (["known-defect"], {"description": NOTE}, sr(2, 'The page showed "Login failed".'), "Failed (known defect)"),
    (["known-defect"], {}, sr(2, 'The page showed "Login failed".'), "Fail"),              # nothing to compare
    (["known-defect"], {"known_defect_expect": "Login failed"}, sr(), "Pass"),
    (["needs-confirmation"], {}, sr(5, "red box not shown"), "Failed (needs confirmation)"),
    (["blocked"], {}, sr(), "Blocked"),
    ([], {}, sr(not_finished=True), "Not finished"),
    ([], {}, {"failed_at_step": None, "skipped": True}, "Skipped"),
    ([], {}, {"failed_at_step": 1, "actual": "x"}, "Fail"),
]


@pytest.mark.parametrize("labels,extra,steps,expected", ROWS)
def test_classify(labels, extra, steps, expected):
    case = {"id": "C", "labels": labels, "description": "Goal: x", **extra}
    got = classify(case, steps)
    assert got == expected and got in RESULTS
