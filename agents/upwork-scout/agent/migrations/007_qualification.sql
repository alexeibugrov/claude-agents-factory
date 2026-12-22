-- Qualification, structured screening and submission registration. Additive only: no existing
-- row or column changes.

-- One deterministic decision per job, before the screener; `rules` keeps the thresholds in force, so a
-- later threshold change does not rewrite history.
CREATE TABLE filter_decisions (
  job_id     text PRIMARY KEY REFERENCES jobs(job_id),
  decided_at timestamptz NOT NULL DEFAULT now(),
  passed     boolean NOT NULL,
  reasons    text[] NOT NULL DEFAULT '{}',
  signals    jsonb NOT NULL DEFAULT '{}',
  rules      jsonb NOT NULL DEFAULT '{}'
);
CREATE INDEX filter_decisions_passed ON filter_decisions (passed, decided_at);

-- The screener's structured verdict: primary specialization (S1-S7), main strengths and risks.
ALTER TABLE screenings ADD COLUMN specialization text;
ALTER TABLE screenings ADD COLUMN strengths text[] NOT NULL DEFAULT '{}';
ALTER TABLE screenings ADD COLUMN risks text[] NOT NULL DEFAULT '{}';
-- New pipeline status: below_threshold (filtering mode: screened, kept, not posted).

-- A job the operator reported as submitted on Upwork (a "sent" reply). One row per job: a repeated
-- command never moves submitted_at.
CREATE TABLE submissions (
  job_id       text PRIMARY KEY REFERENCES jobs(job_id),
  submitted_at timestamptz NOT NULL DEFAULT now(),
  submitted_by bigint,         -- Telegram user id of the reply
  chat_id      text,
  message_id   bigint          -- the "sent" reply
);
