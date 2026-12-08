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
