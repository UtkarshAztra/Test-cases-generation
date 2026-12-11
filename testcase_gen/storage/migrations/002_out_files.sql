-- Rendered reports the agent writes next to the case file in files mode (<story>-review.md, change lists).
-- They are built from the full generate result, which the case file alone does not hold, so they are kept
-- as the exact bytes written at generate time; `db export` and the UI download serve them unchanged.
CREATE TABLE out_files (
  ns        text NOT NULL DEFAULT 'main',
  rel       text NOT NULL,
  story     text NOT NULL,
  run_id    text,
  saved_at  timestamptz NOT NULL DEFAULT now(),
  body      bytea NOT NULL,
  PRIMARY KEY (ns, rel)
);
