# Execution log: UI-01 rev 2 (TestCase-Gen workbench UI)

Plan: `D:/work/CCA/Project/Test-cases-generation/.claude/plans/UI/Phase1/01.testcase-workbench-ui.plan.md`
Branch: `ui/phase1-workbench` (main worktree). Nothing is committed or pushed.

## 2026-12-08: T1 branch and baseline
- Action: `git switch -c ui/phase1-workbench`. uv created `.venv` from the lockfile.
- Verify: `uv run python -m pytest testcase_gen/tests -q` → 266 passed, 9 skipped.
- Plan change: use `python -m pytest`, because App Control blocks the venv's pytest.exe.

## 2026-12-08: T2 config
- Action: added the `ui:` block to agent.yaml (`push_enabled: false`), plus `test_ui_config.py`.
- Verify: 8 passed (with test_config.py).

## 2026-12-08: T3 and T4 wrap jira_source and qmetry
- Action: added `ui/errors.py`, `ui/stories.py` and `ui/push.py`, plus their tests. No new HTTP clients.
- Verify: 14 passed. `git diff --stat testcase_gen/agent` is empty.
- Fix: the commit test counted main's "created label" log lines as cases. The test now matches case lines only.

## 2026-12-08: T5–T7 store, case rules, status
- Action: added `ui/store.py`, `ui/cases.py`, `ui/status.py`, plus `test_ui_store_cases_status.py`.
- Verify: 11 passed.

## 2026-12-08: T8 jobs
- Action: added `ui/jobs.py`. Progress comes through the adapter's `step` argument. Cancel takes effect at the next LLM call. The commit job wraps `qmetry.push`.
- Verify: 5 passed (done with steps and files, input stop, cancel and 409, restart recovery, commit items).

## 2026-12-08: T9–T14 API and CLI
- Action: added `ui/server.py`, `tests/ui_fake_server.py`, `test_ui_api.py`, and the `ui` subcommand in run.py and cli.py.
- Fix: empty `covers` made agent output unsaveable (422). It is now a note (plan revised).
- Verify: the API tests pass. The full suite is 312 passed, 9 skipped. Real server smoke test: health returns booleans only, and a POST without the header gets 403.

## 2026-12-08: T15–T18 front end and e2e
- Action: added `ui/static/index.html`, built from the demo's look. All data is inserted with textContent (0 innerHTML). Added `test_ui_e2e.py` (Playwright).
- Fix: two test-only problems: the search assumed demo titles, and the dry-run check read an earlier toast.
- Verify: 7 passed. 4 screenshots in `out/_ui/e2e/`, checked by eye in light and dark at 1440 and 800 px.

## 2026-12-08: T19 secrets
- Action: added `test_ui_secrets.py`. It sets canary secrets, runs the full fake flow plus Jira and QMetry 401s, and searches responses, logs and every file under the tmp out.
- Verify: 1 passed. The Jira host appears only in the `jira.url` link.
- Full suite: 320 passed, 9 skipped.

## 2026-12-08: T20 live Jira read (read-only)
- Verify: KAN-4..8 map to AUR-201..205, all converted with no stops. AC counts are 5/6/9/4/2, which match the AUR file.

## 2026-12-08: T21 live generation of KAN-8 through the UI
- Action: started the UI with the `.env` loaded in-process, then clicked Generate on KAN-8 in headless Chromium.
- Steps seen in order: Reading story 1 s → Page model 10 s → Mapping UI 54 s → Planning 85 s → Writing cases 159 s → Reviewing 436 s → Saving files 612 s. Total 613 s.
- Verify:
  - result: 21 cases, and the left side shows "Draft (21 cases)";
  - `out/AUR-205/` has the JSON, review report and xlsx;
  - schema errors 0; IDs match `AUR-205-TCnn`;
  - `testcase-gen check --dir out/AUR-205` → ACs 2/2, issues 0, OK;
  - 0 of 7 `.env` values found anywhere under out/.
- Extra, read-only: a live QMetry preview through the API gives project KAN, create 21, no problems; it would create the folder `Aurora/Supply Protection` and 2 labels. Push is off, and nothing was approved or sent.

## T22 live QMetry commit: NOT RUN (manual, waiting for the user's go-ahead)

---

# Execution log: improvements/01 test types summary

Plan: `.claude/plans/improvements/Phase1/01.test-types-summary.plan.md`. Branch: `main` (working tree only). Nothing is committed or pushed.

## 2026-12-09: baseline
- Verify: `uv run python -m pytest testcase_gen/tests -q` → 359 passed, 9 skipped, 1 failed.
- The failure (`test_tracking.py::test_log_run_local_sqlite_store`, mlflow `EvaluationDataset` ImportError) was there before this work and is unrelated to it.

## 2026-12-09: T1 and T2 summary function and unit tests
- Action: added `testcase_gen/ui/types_summary.py` and `tests/test_ui_types_summary.py`.
- Verify: KAN-4 (AUR-201) → Smoke 1, Functional 6, Validation 5, Negative 5, Boundary 4, Equivalence 2, UI flow 2, States & messages 17, Accessibility 3; Visual / layout not applied with 1 case; gaps 0. This matches spec §1.2. Unit tests: 15 passed, including the real files AUR-201, 202 and 203.

## 2026-12-09: T3 and T4 API field
- Action: `server.py` got 1 import line and 1 key line. Added `test_type_summary_after_generate_and_save`.
- Verify: test_ui_api + unit tests → 29 passed.

## 2026-12-09: T5 UI
- Fix: the existing e2e test `test_add_case_and_commit_then_changed` failed.
  - Root cause: it clicks the first `.chip` on the page (the AC chip in the editor), and the new type chips came first.
  - Fix: type chips use their own `.tchip` / `.tchips` classes with the same look. The existing tests are unchanged.
- Additions not in the plan:
  - the "Counts are from the last save" hint is a span that `markDirty()` reveals, because `markDirty()` doesn't re-render;
  - the `null` summary is guarded, because DOM `append(null)` would print "null";
  - a selected gap chip keeps its red outline;
  - the "Doesn't apply" open state survives re-renders (`S.naOpen`).
- Verify: existing e2e → 7 passed.

## 2026-12-09: T6 e2e
- Action: added `test_types_summary_filter_and_gap`. It covers chips, the filter, Show all order, toggle and Esc, the Doesn't apply reasons, the 2-row limit at 1280 px, a gap fixture in the tmp dir, and light and dark screenshots.
- Verify: passed. Screenshots in `out/_ui/e2e/types-1280-{light,dark,gap-dark}.png` were checked by eye.
- Real KAN-4 check (scratch script, isolated fake server with a copy of the real AUR-201 file):
  - the chips match the numbers above; the header says "9 apply"; "Doesn't apply (4)" shows the reasons;
  - Negative → "Test cases (5 of 26) · Negative input"; Show all → 26;
  - the real file is unchanged.

## 2026-12-09: T7 regression
- Verify: full suite → 376 passed (+17 new), 9 skipped, and the same 1 earlier mlflow failure.
- `git status` shows exactly the 6 planned files. The `server.py` diff is 2 lines. `types_summary.py` has no LLM or network references.
