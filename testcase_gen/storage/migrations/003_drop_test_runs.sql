-- The test runner was removed (Phase 1 keeps generation only): drop its result tables and the
-- 'test_run' run kind from databases created before 001_init.sql stopped creating them.
DROP TABLE IF EXISTS test_results;
DROP TABLE IF EXISTS test_runs;
ALTER TABLE runs DROP CONSTRAINT IF EXISTS runs_kind_check;
ALTER TABLE runs ADD CONSTRAINT runs_kind_check CHECK (kind IN ('generate', 'eval', 'judge', 'quality', 'import'));
