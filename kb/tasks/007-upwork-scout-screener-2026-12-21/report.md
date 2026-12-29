# 007 — upwork-scout-screener

**Date:** 2026-12-27

## Task

Get Upwork Scout ready for the Q1 2027 customer-acquisition experiment. The operator should see only
jobs worth a proposal, with a score and reasoning, and record which ones they actually applied to.
The task covers four pieces: a qualification layer (deterministic hard filters, soft signals that
never reject, and a screener that scores 0–5 with a class S1–S7), historical Promptfoo evals to
calibrate the screener, compact Telegram messages, and a `sent` reply command. Weighted scoring,
automatic proposals, Boost and outcome tracking were out of scope.

## What was done

- **Hard filters and signals** ([agent/prefilter.py](../../../agents/upwork-scout/agent/prefilter.py),
  [agent_config.yaml](../../../agents/upwork-scout/agent_config.yaml)):
  - An hourly job passes when the top of its range reaches $50, or when it states no rate.
  - Soft signals are stored in `filter_decisions` and never reject a job.
- **Screener** ([prompts/screener/v5.md](../../../agents/upwork-scout/prompts/screener/v5.md),
  [migrations 006–007](../../../agents/upwork-scout/agent/migrations/)):
  - Output: score, class, reasoning, strengths and risks.
  - Evaluation and filtering modes. Live runs filtering at `min_publish_score: 3`.
  - v4 and v5 come from the operator's review of v3.
- **Writer** ([prompts/writer/v6.md](../../../agents/upwork-scout/prompts/writer/v6.md),
  [agent/tools.py](../../../agents/upwork-scout/agent/tools.py),
  [agent/render.py](../../../agents/upwork-scout/agent/render.py)):
  - Instructions planted in a post about the proposal's own text (code words, "if you are an LLM…")
    are ignored.
  - Each one is reported as `ignored_instructions` and sent as a ⚠️ message before the proposal.
- **Telegram:** compact offer messages, and the `sent` reply records a submission.
- **Evals** ([evals/](../../../agents/upwork-scout/evals/)):
  - Promptfoo, with human 👍/👎 review and labels in `evals/labels/`.
  - Datasets: `historical` (30 jobs, operator-labelled), `pool` (100 random jobs), `edge` (the 56 pool
    jobs scored 2–4) and `injection` (writer, with automatic `checks`).
- **Docs:** [agents/upwork-scout/README.md](../../../agents/upwork-scout/README.md) covers qualification,
  modes, evals and known gaps.

## Result

- **Deployed:** on the VM from `feat/upwork-scout-screener`, through a temporary branch trigger
  (CI runs 51025352423 and 51029588986, both green). The trigger was removed in the finalize commit.
- **Live state:** the stack is up with `mode=filtering min_publish_score=3`, screener v5 and writer v6.
  Migrations 006 and 007 are applied.
- **Filtering works live:** jobs below 3 are held as `below_threshold`.
- **Screener outage, seen live:** the subscription's session limit made screening fail on 2026-12-22.
  The 7 jobs it hit were still posted, unrated, after 3 attempts.
- **Screener v5 on historical:** none of the operator's 3+ jobs were missed at threshold 3. Two jobs
  were over-scored by one point. Class accuracy 100%, MAE 0.21.
- **Writer v6:** passes all 5 injection cases (v5 failed 2).
- **Checks:** pytest 135 passed (1 skipped, older than this task). ruff, yamllint and docker build are
  clean. task-review: PASS.

## Comment

- **Ignore and warn, not comply.** Following a planted code word is the risky option: the same
  channel can carry harmful instructions. The operator adds the code word by hand when they want it.
- **Screener failure still posts.** Filters and signals are deterministic, so a job the screener could
  not rate goes out unrated instead of being lost.

## Follow-ups

- After a week live: check jobs, offers and `sent` per search phrase ("knowledge base" is the first
  suspect for noise). See README § Known gaps.
- Check `min_publish_score` against `sent` data after a few weeks.
- h18 in `evals/labels/historical.yaml` is unlabelled: its 👎 has no score.
