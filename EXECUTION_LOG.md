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

# Execution log: Phase1/improvements/Phase1/01 test types summary

Plan: `.claude/plans/Phase1/improvements/Phase1/01.test-types-summary.plan.md`. Branch: `main` (working tree only). Nothing is committed or pushed.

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

---

# Execution log: Phase1/improvements/review-details/02 review details

Plan: `.claude/plans/Phase1/improvements/review-details/02.review-details.plan.md`

## 2026-12-10: baseline
- `uv run python -m pytest testcase_gen/tests -q` → 377 passed, 9 skipped. The earlier mlflow failure no longer shows.

## 2026-12-10: T1–T5 summary and loaders
- Added `testcase_gen/ui/review_summary.py`: the 13-rule catalogue, `rule_id`, `kind_rule` and `summarise()`, which is pure and never raises.
- Added `store.load_step`, `load_steps` and `agent_baseline` (read-only).
- Verify:
  - The oracle on real files matches spec §1.2.
    - AUR-201: 18 of 26 pass, 8 with issues; ACs 3/1/11/10/1 with notes on AC1 and AC5; round 1 is 3/1/7 and the fix changed 9 cases; round 2 is 4/3/7; 8 · 3 · 11; 14 open.
    - AUR-202: 5 with issues. AUR-203: 6.
  - Every reviewer rule text in the 3 files maps to a known rule.
  - `test_ui_review_summary.py`: 33 passed.

## 2026-12-10: T6 API
- `server.testcases_view` adds `review_summary`. Code rules are re-run with `check_rules.check` and the saved `2-ui-map`. Errors give `{available: false, error: true}` and a log line.
- Verify: `test_ui_api.py` → 18 passed (4 new: after generate, edited after save, AC gap on save, no LLM on GET).

## 2026-12-10: T7–T9 UI and e2e
- Added a one-line `#review` block with the Rules, Coverage, Review rounds and Still open sections, the case header badges (`n issues`, `edited`), and the "Playbook adherence" editor block.
- `S.typeFilter` became `S.filter` {type|rule|ac}. `setTypeFilter` is kept as a wrapper.
- Fixes during the run:
  1. The rule chip container was `.tchips`, which broke `test_types_summary_filter_and_gap` (it counts `.tchips .tchip`). Renamed to `.rchips` with `.rchip` chips (shared CSS). The old test is untouched.
  2. `.act` collided with the commit preview class; renamed to `.oact`.
  3. Open items repeated the case id; the `<case>: ` prefix is stripped from the detail.
  4. In my e2e tests, Esc was pressed on a non-focusable `<details>`, and a selector matched the rule row twice (failed list plus "Show all"). Fixed in the tests.
- Verify: `test_ui_e2e.py` → 11 passed (3 new). Screenshots: `out/_ui/e2e/review-1280-{light,dark}.png`, checked by eye. "accuracy" appears nowhere in `index.html`.

## 2026-12-10: T10 regression
- Full suite → 417 passed (+40 new), 9 skipped, 0 failed.
- `git status`: the plan's 6 files plus 2 new files. `EXECUTION_LOG.md` and `test_ui_types_summary.py` were already modified by the earlier folder-path update.
- No `history/` was created under `out/AUR-20*`; the real files are unchanged. The manual KAN-4 check was done through the e2e test on a tmp copy of the real AUR-201 file and steps; KAN-5/6 through the oracle.
- KAN-7/8 are not generated, so they were not checked with real data.

## 2026-12-10: Dashboard plan 03 (`.claude/plans/Phase1/improvements/dashboard/03.dashboard.plan.md`)
- Baseline: 415 passed, 9 skipped (`test_tracking.py` ignored).
- T1: `store.trace_runs` reads `out/<story>/trace/*.jsonl` and keeps only step, attempt, ok, latency, tokens, ts and replayed. It caches by size and mtime.
- T2–T4: new `ui/dashboard.py` with `run_stats`, `story_row`, `overall` and `public`. It is pure and never raises.
- T5: `GET /api/dashboard` in `server.py`. It reads the story list from the cache only (or the `out/` folders if there is no cache). The open-questions filter is now a shared `open_questions()` helper.
- T7–T8: UI. A Dashboard header button and `S.view`. The page has 5 tiles, a priority bar, the type chart, the agent activity table and the stories table (Enter or click opens a story). Only existing CSS variables are used.
- Fixes during the run (checked by eye on the screenshots):
  1. The activity table was clipped. The grid is now 4fr/5fr and the time format is shorter.
  2. The left list showed old statuses. The dashboard now refreshes the list quietly.
  3. The stories table overflowed at 1280 px. The title moved to a second line and the last-run date is shorter.
- Verify:
  - `test_ui_dashboard.py`: 17 passed. Real files match spec §1.2: 64 cases, 40 in QMetry, priorities 5/26/30/3, ACs 20/20, 45 of 64, 40 questions, 27 flags, run times 867/378/584 s.
  - API: 7 new tests passed. The dashboard equals the story view, there are no external calls, and no trace or question text is returned. It took 103 ms cold and 62 ms warm on a copy of the real data.
  - e2e: 4 new tests passed. Screenshots: `out/_ui/e2e/dashboard-1280-{light,dark}.png` and `dashboard-stories-1280-{light,dark}.png`.
  - Full suite: 443 passed, 9 skipped. `test_tracking.py` now also passes (2 passed).
- T10 (`run_stats` at export) was not done, because D1 was not approved. Nothing was written to `out/AUR-*`.

---

# Execution log: Phase1/improvements/open-questions-chat/04 open questions chat

Plan: `.claude/plans/Phase1/improvements/open-questions-chat/04.open-questions-chat.plan.md`

## 2026-12-10: baseline
- Clean tree. Real `knowledge/decisions/*.json` sha256 recorded.
- Full suite → 445 passed, 9 skipped. The run overlapped the start of T1, so treat it as approximate.

## 2026-12-10: T1 human_loop
- `record_decision` was split into `record_answer(question_id, ans, kn_root, also=())`. `record_decision` now parses the file and calls it.
- Added `mark_ask_team(ids, on, kn_root)`, a module `RLock` around `collect_questions`, `record_answer` and `mark_ask_team`, and an "(ask the team)" mark in `questions.md`.
- Verify: `test_human_loop.py` → 10 passed (5 new). The CLI path and the UI path give byte-identical decisions and md files.

## 2026-12-10: T2 ui/questions.py
- A pure view: dedupe by OQ number for story questions and by normalised text otherwise; source order; why lines; options; ACs; counts; team text; redaction (example emails kept).
- Verify: 17 unit tests. The real data gives KAN-4 16, KAN-5 11, KAN-6 7, KAN-7 7, KAN-8 13, total 54 (= spec §1.2).

## 2026-12-10: T3 API
- Added `GET /api/questions`, `POST /api/questions/answer`, `POST /api/questions/ask-team` and `GET /api/questions/team-text`. Story rows come from `dashboard_rows()` (the cache only).
- Fix: after answering a stored story question, its Jira OQ came back as "not stored", so the count did not drop. Root cause: only open stored questions blocked the Jira OQ. Answered or withdrawn story_oq questions now hide it too, with a unit test.
- Fix: the temporary id `AUR-202:OQ1` gave a 404 after the question was stored. `find()` now also matches `<ik>:<OQn>`.
- Verify: 6 new API tests (counts, answer stored, answer not-stored OQ, errors, ask-team and team text, no LLM/Jira/QMetry calls).

## 2026-12-10: T4–T6 UI and e2e
- Added the `#qBtn` with its story · total badge, the `#qLine` that replaces the "Open questions (N)" list, and the `#qChat` flow (cards, Save, Skip, Ask the team or Unmark, Back, next story, Finish), the finish screen (affected stories, re-generate through the existing route with a confirm, copy with a textarea fallback).
- Verify:
  - `test_questions_chat_kan5` passes. The badge was `11 · 54`. Answer → D-016 in the tmp `decisions.json` and `10 · 53`; skip; mark; back shows "Unmark"; finish "Answered 1 · skipped 1 · ask the team 1"; the team text has the marked question; the re-generate job started; QMetry writes 0.
  - Screenshots `qchat-1280-{light,dark}.png` and `qchat-button-1280.png`, checked by eye: the button doesn't cover the commit bar.
  - The existing 15 e2e tests pass.
- Test fix: `page.evaluate("navigator.clipboard.writeText = …")` was called by Playwright because the expression evaluates to a function. It is now wrapped in an arrow function.

## 2026-12-10: T7 regression
- Full suite → 474 passed (+29), 9 skipped, 0 failed.
- The real `knowledge/decisions/*.json` hashes are unchanged.
- `git status` shows only the planned files. QV and HL chat calls appear only in `server.py`.
- No manual answering on real knowledge (by design).

## 2026-12-10 — open-questions-chat / follow-up: navigation, filters, big view
- Action: index.html chat rewritten on a fixed queue with a status per question (open | skipped | team | answered): Back/Forward arrows (mark nothing), "Question X of N" + Go to number, filters All / Unanswered / Skipped / Ask the team with counts, Skip no longer re-queues (stays in place, marked), marked questions answerable any time, single status line, history list, summary gains Back to questions + Skipped (n) / Ask the team (n), reopen always lands on the questions at the last position (new questions merged at the end), big view (list · card · history) with expand/shrink, Esc shrinks then closes. Saving answers unchanged (same /api/questions/answer + record_answer); no server change.
- Tests: updated test_questions_chat_kan5; new e2e test_qchat_back_forward_jump, test_qchat_filters_and_single_status, test_qchat_back_to_questions_and_reopen, test_qchat_expand_shrink (screenshots qchat-big-1280-{light,dark}.png, qchat-small-1280.png). test_ask_team_and_team_text now clears marks in its test copy first.
- Verify: `uv run python -m pytest -q` → 477 passed, 9 skipped, 1 failed: test_ui_dashboard.py::test_real_numbers_match_spec expects 40 stored open questions; the real questions.json now has 43 (changed in the UI at 12:17, not by this work). Dashboard test left untouched (owned by the dashboard session). Real knowledge sha256 unchanged by the run. UI restarted on :8765.
- Plan change: none (follow-up request outside plan 04).

## 2026-12-10 — Plan 05 postgres-storage / T1, T3 (offline), T5–T7, T17, parts of T9/T18/T19
- Action: storage switch (`storage.backend: files | postgres`, `--storage`), `testcase_gen/storage/` (contract, FileStore, db CLI, PgStore placeholder), compose file, generate/export/resume/questions/decisions/registry/QMetry map/commit log/UI store on the store; in-memory database-like store for tests.
- Verify: full suite 555 passed, 10 skipped, 4 failed (the same real-data drift tests that fail without these changes); files-mode byte check identical before/after; `knowledge_hash` unchanged (`a485834344180b5d`); UI API suite passes on files and on the in-memory store; postgres-mode UI flow (generate, edit, downloads, preview, commit, dashboard) writes no file.
- Blocked: T2 — Application Control blocks the psycopg DLL; Docker/WSL not installed. T4, T8–T16, T20, T21 wait.
- Plan change: Revisions in `.claude/plans/Phase1/improvements/postgres-storage/05.postgres-storage.plan.md` (only the password is a secret; decisions hashed from exact bytes; UI readers stay in ui/store; contract additions).

## 2026-12-10 — Plan 05 postgres-storage: live database (after WSL + Docker install)
- Action: driver pg8000; WSL 3.0.5 + Docker Desktop installed (user OK); PgStore (`storage/pg.py`), migrations 001/002, `db migrate|check|import|export` (`storage/dbtools.py`); `db up` migrates; live-Postgres tests (`tests/pg_live.py`, `test_storage_pg.py`, third param in contract and UI API tests); 4 real-data/timing tests fixed to wait for the redraw / print on data drift.
- Verify: import of real out/ + decisions, export byte-identical (41/41, xlsx cells equal); `db check` OK; live KAN-4 generate on Postgres (24 cases, version 2 kept beside the imported version 1, real files untouched); full suite 602 passed, 10 skipped, 0 failed.
- Blocked/open: `testcase-gen.exe` launcher blocked by Application Control (use `python -m testcase_gen.run`); README (T20) and QMetry push (T21 step 7, needs user OK) not done.

## 2026-12-11 — Postgres is the default storage
- Action: `agent.yaml` `storage.backend: postgres` (user request). Test conftest's offline config pins `storage.backend: files` so tests never touch the real database; `test_shipped_defaults_are_jira_and_qmetry` extended to check the shipped default. Mapping doc: `experiments/exp/postgres-storage-mapping.html`.
- Verify: `load_config()` → PgStore, namespace main, `db check` OK; full suite 602 passed, 10 skipped, 0 failed; row counts in namespace main identical before and after the suite.
- Note: with Docker or the container stopped, every command stops with "The database is not running. Start it with `testcase-gen db up`." Use `--storage files` for a one-off files run.
