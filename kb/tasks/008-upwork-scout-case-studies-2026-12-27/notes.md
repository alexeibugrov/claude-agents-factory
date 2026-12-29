# Notes: upwork-scout case studies

Operator feedback and decisions during execution.

- 2026-12-27: the raw zips are deleted, not committed. There is no baseline eval (case studies only).
  Work stays on `feat/upwork-scout-screener`.
- 2026-12-27: AI-04A-D are missing from the delivered zips. The operator has been informed.

## Queued at finalize

- agents/upwork-scout/README.md: document case-studies/ (layout per case, index.yaml routing, AI-04 missing), `case_studies_index` in Configuration, image-baked vs prompts/ scp'd, writer v7, the writer-cases eval dataset and how to view it.
- AI-02 case.md normalized: its `writer_use` held limits text → moved to `writer_limits`; `writer_use` set to the case's own body sentence. Tell the operator to confirm.
- 2026-12-29: AI-04A-D delivered and integrated (S2/S3/S4/S6). Operator: S5 + unscreened jobs get no cases → added to README Known gaps as a follow-up task; remind at finalize.
- 2026-12-29: operator: keep full inline cases for now; catalog + read_case tool flagged as a future improvement (README Known gaps), portfolio will grow fast.
- 2026-12-29: writer v8 (match on the client's problem not shared tech; lead with the case for AI app/automation jobs; confident framing). AI-02B dropped from S1 routing.
- 2026-12-29: promptfoo.db was page-level corrupted (eval-I8J, aborted 2026-12-22 all-jobs screener run, 4 unrated results); rebuilt without it, 30 ratings kept, damaged copy in scratchpad. Consider a promptfoo skill note.
- 2026-12-29: writer v9-v12 iterated with the operator on 5- and 10-case evals. v12 (operator's spec): adaptive openings A/B/C, mandatory requests answered or flagged, FDE as credential, name from signature, 0-2 audience-adapted questions, 200-word hard cap.
- README at finalize: writer-only ABOUT ME (`writer.about_me_file`, prompts/about-me/writer-v2.md); screener keeps v1. 200-word cap in tools.py (was 350). New `needs_input` field → migration 008 + "⛔ Not ready to send" Telegram warning. Rate: never in ABOUT ME; a requested rate/price is flagged via needs_input.

## LLM judge (2026-12-29)

- Operator supplied `Upwork_Judge_v1` (commercial effectiveness from the client's view) plus a scoring
  helper. Added as `evals/judges/upwork-judge-v1.txt` (verbatim, frozen) and `evals/judge.py`: a
  Promptfoo `python` assertion, weight 0, two fresh sessions (preview / full), weighted total and
  CLEAR/REVIEW/BLOCK audit computed in Python. Settings under `judge:` in `evals/settings.yaml`;
  `run --no-judge` opts out. Raw replies land in `runs/<run_id>/judge/<case>.json`.
- README "LLM judge" section written on the operator's request (2026-12-29), not deferred.

## Writer v13, judge v2, cases as delivered work (2026-12-29)

- Operator: the cases are real implementations for German companies; the case files were written
  synthetically. All 16 case.md now say `stage: implemented` (AI-01 `delivered`), `client: a German
  company`, "designed and implemented"; `writer_limits` keep confidentiality, "anonymized examples",
  no metrics, and the true design limits (approval before send, read-only agent, ...). `client` is
  now a writer field; `demo_status` dropped.
- Operator directives for v13: closing woven into the message (no fixed call paragraph);
  availability only when asked; never mention price or rate (entered in Upwork's bid fields, not in
  needs_input); less text to read. Merged with my v12 review items and a separate reviewer's
  "Writer vNext" prompt. v13 is live in agent_config.yaml.
- Judge v2 = the reviewer's v2 prompt + needs_input (`pending` status, `unneeded_input`) + pricing
  out of scope; preview 100 characters. README judge section updated.
