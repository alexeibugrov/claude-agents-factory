# 007 — upwork-scout: qualification, screener v3, historical evals, `sent`

**Date:** 2026-12-21 · **Branch:** `feat/upwork-scout-screener`

Written by the main agent from the operator's Q1-2027 brief (pasted task) and two answered questions.

## Evidence (VM, 2026-12-21, read-only)

- 899 jobs, 2026-10-23 → 2026-10-28. **No new jobs since 2026-10-28**; after the 2026-12-21 17:13 redeploy
  the agent restart-loops on `Telegram session … is not logged in` (operator re-login needed).
- 678 scrape runs: avg ~2 items/run, `maxResults: 10` hit 2 times → no loss from the cap at 30 min.
  Run duration median 33 s, p90 52 s, searches sequential. Publish → first seen: p10 6, p50 17, p90 30 min.
- `screenings` is empty: production never screened. 5 proposals (4 delivered).
- Field availability (non-empty / 899): payment verified 709, rating 899 (but 390 are `0` with 0
  reviews = no rating), review count 899, total spent 896 (347 are 0), applicants 878, engagementType
  804 (FULL_TIME 271), hourlyBudgetMax 533 (271 hourly without rate), budgetAmount 95.
- Hire rate, total hires, avg hourly paid, contracts, invites, interviewing, last activity: **absent**.
  The actor exposes them only with `enrichDetails` + the operator's Upwork session bearer token.

## Operator decisions (2026-12-21)

- Full-time: keep every offer. The `exclude_engagement_types` rule ships **off** (null).
- Discovery interval: **15 minutes**.

## Design

1. Searches: keep the three (names = state keys unchanged), `amount=200-`; S6 phrases → `devops-cloud`;
   S1+S3+S4 phrases → new 4th search `advisory-enterprise-ai` (the others are near the 80-word cap).
   Searches run in parallel (`apify.max_parallel_searches`). interval 15 min.
2. Hard filters (prefilter.py): all failing rules recorded, not just the first; repost and max-age
   move from ingest into the same stage; new `exclude_engagement_types`; thresholds 60 / 200.
   Soft signals: `settings.signals`, true/false/null per signal, never reject. Both stored in a new
   `filter_decisions` table (one row per job) with the thresholds in force.
3. Screener v3 prompt + `submit_screening(score, specialization S1-S7, reason, strengths, risks)`;
   the screener no longer sees client/applicant facts. `pipeline.screening_mode: evaluation |
   filtering` + `min_publish_score`; filtering parks low scores as `below_threshold`.
4. Telegram offer: compact, adds job age, engagement, specialization, rating/reviews.
5. `sent` reply → `submissions` row (idempotent, first timestamp kept), confirmation reply.
6. Evals: `scripts/export_history.sql` → `evals sample-history` (stratified, deterministic) →
   `evals/datasets/historical.yaml`; human labels in `evals/labels/<dataset>.yaml` via `evals label`;
   `evals metrics <eval>...` for agreement, FP/FN, precision/recall per threshold, class accuracy.
7. Migration 007 (additive). README.
