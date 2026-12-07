# Execution log — Phase 1 TestCase-Gen agent

Plans: `.claude/plans/Phase1/` (order 02 → 03 → 06 → 05 → 04). Branch `phase1/testcase-gen`.

## 2026-12-04 — 02.data-and-contracts / T1
- Action: package skeleton `testcase_gen/` (run.py, cli.py, __main__), pyproject deps (openpyxl, jsonschema, pyyaml, playwright, openai), script `testcase-gen`, hatch packages, pytest `live` marker, `out/` in .gitignore.
- Verify: `uv sync` ok; `uv run testcase-gen --help` lists 7 subcommands; `pytest test_cli.py` pass.
- Plan change: CLI handlers live in `testcase_gen/cli.py` (run.py only parses) to keep run.py small.

## 2026-12-04 — 02 / T2–T5
- Action: config.py (Config/Section, secret name map AURORA_ID/AURORA_PASSWORD → TEST_USER/TEST_PASSWORD), trace.py (redact, Trace), llm.py (FakeAdapter, DatabricksAdapter, render, complete_json w/ retries + extra_check, budget).
- Verify: offline 17 passed; live `test_llm_live.py` pass (Databricks `databricks-claude-sonnet-5-5`).
- Fix 1: live call failed — `databricks auth token --host` ambiguous (DEFAULT, adb-…, aurora profiles share one host). Root cause: no profile given. Fix: `llm.databricks_profile: DEFAULT` (env DATABRICKS_CONFIG_PROFILE overrides).
- Fix 2: 400 "model does not support the temperature parameter" (Claude 5.5 endpoints). Fix: adapter drops `temperature` for endpoints that reject it and remembers per model.
- Plan change: D1 provisional = writer/steps `databricks-claude-sonnet-5-5`, reviewer/judge `databricks-claude-opus-5-5` (config only).

## 2026-12-04 — 02 / T6–T10
- Action: seed_knowledge.py (25 files incl. 12 screenshots; home/menu screenshots → ui_common/screens), playbook split (5 files, verbatim §4.1–4.5), 13 schemas (+ writer_output, judge), schemas.py with $ref registry, migrate_decisions.py (D-001…D-015, id_registry, questions.json), eval/extract_gold.py.
- Verify: `seed_knowledge --check` OK; 25 passed; 83 gold cases validate against `test_case_file`; AC counts 5/6/9/4/2; id_registry AUR-201=30, AUR-203=16.
- Plan change: none.

## 2026-12-04 — 03 / T12 + shared types
- Action: agent/rules.py (UI types, labels, verbs, headers, load_settings), agent/result.py (StoryResult shared by exporter + pipeline).
- Verify: test_rules 3 passed; gold UI-type names equal rules.UI_TYPES.

## 2026-12-04 — 03 / T11, T13–T17 (worker: ports)
- Action: read_story.py, check_rules.py (build.py check() port + 4 agent checks), export.py (write_json/write_review/write_xlsx/export_all).
- Verify: 66 tests; gold → 0 issues (83 cases); combined Excel 374 step rows, cell-for-cell equal to gold `aurora-testcases.xlsx` from row 3; review headings ⊇ gold.
- Notes: estimate = ceil(steps + extra_minutes) (gold TC29/TC03 used extra minutes not stored in JSON → estimate check only on agent cases); credential check extended from `@aztra` to any non-example email domain; `story_input` disallows extra keys, so reader warnings go to an optional `warnings` list.

## 2026-12-04 — 03 / T18–T25 (lead)
- Action: knowledge.py (page docs + assumption IDs "Login A1"/"SP A1", example picker), page_model.py (+ verify_messages), map_ui.py, plan_cases.py (+ check_plan), write_cases.py (assemble_description, finalize, assign_ids, batched write/fix), review_cases.py (reviewer + review_loop), pipeline.py, cli generate/check; prompts page_model/map_ui/plan/write/fix/review + snippets/shared_steps.md.
- Verify: offline suites green (writer fixtures hand-written, not gold); live page models 5/5 built and schema-valid (215 s).
- Fixes: (1) previous cases use `entity_key` + labels, not `ui_test_types` → picker maps UI types to label words; (2) gold message "Login failed (today, …)" → verbatim check ignores a trailing "(comment)"; (3) mapper now adds referenced page-doc assumptions in code instead of re-asking the LLM; (4) stray \x08 bytes from heredoc escaping in human_loop.py → fixed with Edit.
- Plan change: reviewer step name `reviewer` (model override) uses prompt file `review.md` (PROMPT_FILE map).

## 2026-12-04 — 05 / T31–T34 (lead)
- Action: human_loop.py (collect_questions, parse_answer, record_decision, affected_stories, pending_decisions/stories_to_regenerate, diff_versions, change list); pipeline keeps history/ and writes out/changes/*.md; CLI questions/decide/generate --affected.
- Verify: test_human_loop 5 passed (dedupe, Q-ids stable, D-016 created, refuse re-answer, AUR-204-only regeneration, TC17 relabel diff).
- Plan change: story OQs reach questions.json via the mapper (which sees the decisions) — code cannot tell semantically which Phase 0 decision answers which OQ; OQ→cases linked via the OQ's `source_assumption`.

## 2026-12-04 — 06 / T26, T27, T29, T30 code (lead)
- Action: eval/step_parity.py (scores page_model/ui_type_plan stored in out/ JSON, no new LLM calls), eval/compare_gold.py (candidates, batched LLM judge 8 gold cases/call, one-to-one, score, leakage scan of prompts, spot_check.csv, --rescore), agent/tracking.py (optional MLflow), eval/regression.py, eval/experiments.py, prompts/judge.md, single_prompt_baseline.md.
- Verify: gold-vs-gold 83/83; leakage detected/cleared; MLflow run logged with redacted params/artifacts (sqlite store; file store refused by current MLflow).
- Plan change: judge batches 8 gold cases per call (cost) instead of one call per gold case; ID-based leakage check dropped (agent and gold share the AUR-20x-TCnn ID space) — summary-in-prompt scan only.
- Config: llm.max_output_tokens 16000 → 32000 (writer batches reached 14.4k tokens).

## 2026-12-04 — 04 / T36–T43 (worker: runner) + T42 CLI (lead)
- Action (worker): runner/{load_filter,guard,translate,restore,run_cases,report}.py, prompts/translate.md, 6 snippets, eval/phase0_run_compare.py, local fixture site (127.0.0.1 only), 9 test files.
- Action (lead): runner/cli_test.py (load → filter → translate → APPROVAL.md gate → run_all → write_results → questions); `test --cases/--run-fields`; test_cli_test.py.
- Verify: full suite 207 passed, 7 skipped. Guard tests: Approve refused by name, aria-label and CSS; approve requests aborted; fixture approve counter 0; the 5th wrong sign-in is refused (server sees 4); hosts not on the allow list are refused.
- Config: `llm.steps.translator` → `translate` (the old name never applied); `max_calls_per_story` 60 → 100.

## 2026-12-04 — 03 live run 1
- Fail: AUR-201 `fix` step: invalid JSON, output truncated at 36.5k chars. Root cause: one unbatched fix call rewrote every flagged case.
- Fix: `write_cases.fix` batches target cases by `writer_batch_size`; case-less findings go with batch 1. Offline suite still green.
- Plan change: Revisions added to all five plan files.

## 2026-12-04 — 03 live run 1 result
- AUR-202 OK: 26 cases, 113 steps, ACs 6/6, 2 review rounds, 0 rule issues, 14 open flags.
- AUR-201, AUR-203: fix output truncated (16k cap at run start). AUR-204: 3rd fix attempt finished (`stop`) but dropped 8 of the cases it was asked to rewrite. All three share one root cause: an unbatched fix call over every flagged case. They are covered by the batched fix and the 32k cap.
- AUR-205: not run. Databricks refresh token for profile DEFAULT expired (needs `databricks auth login --profile DEFAULT`, a person's action).
- Fix: cli stops with a one-line login message on a Databricks auth error instead of a traceback.
