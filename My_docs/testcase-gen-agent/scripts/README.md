# Test case generator scripts (Phase 0)

These scripts produce the Aurora UI test cases in `../test-cases/`. The test cases are written as Python data, one file per story. `build.py` checks them and exports them.

## Files

| File | What it does |
|---|---|
| `build.py` | Main script. It loads the five story files, runs the reviewer checks, then writes the outputs. The checks are: every AC covered, every applicable UI type has a case, no vague words, every step has an expected outcome, description parts present, labels match notes, no real credentials, Status New, Owner empty. The outputs are `<story>-testcases.json`, `<story>-review.md` and `aurora-testcases.xlsx` (QMetry import layout, one row per step, plus Summary and How to use sheets). |
| `common.py` | Shared helpers. It holds the `tc()` builder that turns a case into QMetry fields (description, steps, estimated time), the shared Supply Protection preconditions and steps (open the page, switch window, save, refresh, pick a row) and the list of banned vague words. |
| `s201.py` | AUR-201 Sign in: 30 cases. It also holds the acceptance criteria, page model, UI test type coverage, open flags, skipped items and review notes. |
| `s202.py` | AUR-202 Open Supply Protection and switch windows: 11 cases, plus the same sections. |
| `s203.py` | AUR-203 Alerts panel, distribution panel and table: 16 cases, plus the same sections. |
| `s204.py` | AUR-204 Override, Reason, Ignore and Save: 21 cases, plus the same sections. |
| `s205.py` | AUR-205 Approve: 7 cases, plus the same sections. |
| `__pycache__/` | Python's compiled cache. You can delete it safely; Python recreates it. |

## Inputs read

- Stories: `../../Agent-TestCase-Gen/phase0/jira-input/aurora-jira-stories-real.json` (used only for story titles).

The paths are resolved from the location of `build.py`. The scripts work from any current folder as long as the `My_docs` layout is kept.

## Regenerate all test cases

```
python build.py
```

Run it from this folder. Requirements are Python 3.9 or later and `openpyxl`. **This overwrites the files in `../test-cases/`.**

Safer options:

```
python build.py --dry-run            # run the checks and print counts; write nothing
python build.py --out <other folder> # write the outputs somewhere else to compare first
```

The script ends with `OK` (exit code 0) when every check passes, or lists the issues and ends with `ISSUES` (exit code 1).

## Changing cases

- Edit the case in `sNNN.py`.
- Then run `python build.py --dry-run` to check it.
- Then run `python build.py` to write the outputs.

Test IDs (`AUR-201-TC01` …) come from the number passed to `c(n, …)`. Keep them stable once the cases are imported into QMetry.

No real credentials are used. `TEST_USER`, `TEST_PASSWORD` and `AURORA_URL` are placeholders.
