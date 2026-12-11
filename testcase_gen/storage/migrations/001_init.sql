-- TestCase-Gen storage schema v1 (spec .claude/specs/Phase1/improvements/postgres-storage/05, §4.2).
-- Every table has ns (namespace, default 'main'; eval trials use their own). Documents are `json` (keeps key
-- order and text exactly, so exports match the original files); small metadata is jsonb.

CREATE TABLE runs (
  ns              text NOT NULL DEFAULT 'main',
  run_id          text NOT NULL,
  kind            text NOT NULL CHECK (kind IN ('generate', 'eval', 'judge', 'quality', 'test_run', 'import')),
  story           text,
  jira_key        text,
  status          text NOT NULL CHECK (status IN ('running', 'done', 'issues', 'failed', 'stopped')),
  started_at      timestamptz NOT NULL DEFAULT now(),
  ended_at        timestamptz,
  model           text,
  config_hash     text,
  knowledge_hash  text,
  llm_calls       integer,
  failed_attempts integer,
  input_tokens    bigint,
  output_tokens   bigint,
  note            text,
  source          text NOT NULL DEFAULT 'agent' CHECK (source IN ('agent', 'import')),
  parent_run_id   text,
  meta            jsonb NOT NULL DEFAULT '{}'::jsonb,
  PRIMARY KEY (ns, run_id)
);
CREATE INDEX runs_story ON runs (ns, story, started_at DESC);

-- One row per LLM call line of the trace. `record` is the whole masked line (what the .jsonl held).
CREATE TABLE llm_calls (
  ns            text NOT NULL DEFAULT 'main',
  run_id        text NOT NULL,
  seq           integer NOT NULL,
  story         text,
  ts            timestamptz,
  step          text,
  attempt       integer,
  model         text,
  prompt_hash   text,
  call_key      text,
  ok            boolean,
  input_tokens  integer,
  output_tokens integer,
  finish_reason text,
  latency_s     double precision,
  replayed      boolean NOT NULL DEFAULT false,
  record        json NOT NULL,
  PRIMARY KEY (ns, run_id, seq),
  FOREIGN KEY (ns, run_id) REFERENCES runs (ns, run_id) ON DELETE CASCADE
);
CREATE INDEX llm_calls_replay ON llm_calls (ns, story, call_key);

-- Trace lines with step = "event".
CREATE TABLE run_events (
  ns      text NOT NULL DEFAULT 'main',
  run_id  text NOT NULL,
  seq     integer NOT NULL,
  story   text,
  ts      timestamptz,
  event   text,
  record  json NOT NULL,
  PRIMARY KEY (ns, run_id, seq),
  FOREIGN KEY (ns, run_id) REFERENCES runs (ns, run_id) ON DELETE CASCADE
);

-- steps/*.json, kept per run (files keep only the last run's).
CREATE TABLE step_outputs (
  id        bigserial UNIQUE,
  ns        text NOT NULL DEFAULT 'main',
  run_id    text NOT NULL,
  name      text NOT NULL CHECK (name ~ '^[0-9]-[a-z0-9-]+$'),
  story     text NOT NULL,
  saved_at  timestamptz NOT NULL DEFAULT now(),
  body      json NOT NULL,
  PRIMARY KEY (ns, run_id, name)
);
CREATE INDEX step_outputs_story ON step_outputs (ns, story, name, id DESC);

-- The final output: every version of <story>-testcases.json (agent runs, UI edits, imports).
CREATE TABLE case_file_versions (
  ns               text NOT NULL DEFAULT 'main',
  story            text NOT NULL,
  version_no       integer NOT NULL,
  content_version  text NOT NULL,
  saved_at         timestamptz NOT NULL DEFAULT now(),
  source           text NOT NULL,
  run_id           text,
  doc              json NOT NULL,
  PRIMARY KEY (ns, story, version_no)
);

CREATE VIEW case_files AS
  SELECT DISTINCT ON (ns, story) ns, story, version_no, content_version, saved_at, source, run_id, doc
  FROM case_file_versions ORDER BY ns, story, version_no DESC;

CREATE VIEW test_cases AS
  SELECT f.ns, f.story, c->>'id' AS case_id, c->>'priority' AS priority, c->'ui_test_types' AS ui_test_types,
         c->'covers' AS covers, c->>'summary' AS summary, c AS "case"
  FROM case_files f, json_array_elements(f.doc->'test_cases') AS c;

CREATE VIEW review_rounds AS
  SELECT f.ns, f.story, r AS round FROM case_files f, json_array_elements(
    CASE WHEN json_typeof(f.doc->'review_rounds') = 'array' THEN f.doc->'review_rounds' ELSE '[]'::json END) AS r;

CREATE VIEW open_flags AS
  SELECT f.ns, f.story, x AS flag FROM case_files f, json_array_elements(
    CASE WHEN json_typeof(f.doc->'open_flags') = 'array' THEN f.doc->'open_flags' ELSE '[]'::json END) AS x;

-- knowledge/decisions bookkeeping
CREATE TABLE questions (
  ns         text NOT NULL DEFAULT 'main',
  id         text NOT NULL,
  pos        integer NOT NULL,
  status     text,
  story      text,
  body       json NOT NULL,
  updated_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (ns, id)
);

CREATE TABLE decisions (
  ns         text NOT NULL DEFAULT 'main',
  id         text NOT NULL,
  pos        integer NOT NULL,
  body       json NOT NULL,
  decided_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (ns, id)
);

CREATE TABLE id_registry (
  ns   text PRIMARY KEY DEFAULT 'main',
  doc  json NOT NULL
);

-- Exact bytes of decisions/decisions.json and .md, so knowledge_hash equals the files-mode value.
CREATE TABLE knowledge_files (
  ns    text NOT NULL DEFAULT 'main',
  rel   text NOT NULL,
  body  bytea NOT NULL,
  PRIMARY KEY (ns, rel)
);

-- QMetry
CREATE TABLE qmetry_map (
  ns          text PRIMARY KEY DEFAULT 'main',
  doc         json NOT NULL,
  updated_at  timestamptz NOT NULL DEFAULT now()
);

CREATE VIEW qmetry_cases AS
  SELECT m.ns, c.key AS case_id, c.value->>'key' AS qmetry_key, c.value->>'id' AS qmetry_id,
         c.value->>'story' AS jira_story, c.value->>'folder' AS folder, c.value AS rec
  FROM qmetry_map m, json_each(m.doc->'cases') AS c;

CREATE TABLE commit_log (
  id       bigserial PRIMARY KEY,
  ns       text NOT NULL DEFAULT 'main',
  story    text NOT NULL,
  ts       timestamptz,
  action   text,
  code     text,
  result   text,
  counts   jsonb,
  message  text,
  record   json NOT NULL
);
CREATE INDEX commit_log_story ON commit_log (ns, story, ts);

-- Evals (gold overlap, quality score, trials) and test-run results
CREATE TABLE eval_runs (
  ns          text NOT NULL DEFAULT 'main',
  eval_id     text NOT NULL,
  kind        text NOT NULL CHECK (kind IN ('gold', 'quality', 'experiment', 'regression', 'step_parity')),
  started_at  timestamptz NOT NULL DEFAULT now(),
  ended_at    timestamptz,
  model       text,
  params      jsonb NOT NULL DEFAULT '{}'::jsonb,
  summary     json,
  PRIMARY KEY (ns, eval_id)
);

CREATE TABLE eval_trials (
  ns             text NOT NULL DEFAULT 'main',
  eval_id        text NOT NULL,
  trial          text NOT NULL,
  trial_ns       text,
  gold_matched   integer,
  gold_total     integer,
  gold_overlap   numeric,
  score          json,
  verdicts       json,
  leakage        jsonb,
  quality        json,
  quality_score  numeric,
  PRIMARY KEY (ns, eval_id, trial)
);

CREATE TABLE test_runs (
  ns             text NOT NULL DEFAULT 'main',
  run_id         text NOT NULL,
  story          text,
  meta           json,
  plan           json,
  artifacts_dir  text,
  PRIMARY KEY (ns, run_id)
);

CREATE TABLE test_results (
  ns       text NOT NULL DEFAULT 'main',
  run_id   text NOT NULL,
  case_id  text NOT NULL,
  result   text,
  notes    text,
  data     json NOT NULL,
  PRIMARY KEY (ns, run_id, case_id)
);

-- UI: job states and the story list cache
CREATE TABLE ui_state (
  ns          text NOT NULL DEFAULT 'main',
  name        text NOT NULL,
  doc         json NOT NULL,
  updated_at  timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (ns, name)
);
