# Plan: upwork-scout portfolio case studies for the writer

- **Date:** 2026-12-27
- **Scope:** Standard
- **Status:** Draft for review (brief and decisions confirmed by the operator)

## 1. Summary

Turn the 12 portfolio case studies that arrived as zips in `agents/upwork-scout/case-studies/` into a
per-case directory tree committed to git. Route them to the writer by screener specialization, so the
writer sees only cases relevant to the job's category, and add a writer eval of about 30 cases. The
biggest risk is the writer presenting design-stage reference architectures as delivered client work.
Prompt v7 and `writer_limits` address that, and human review of the eval checks it.

## 2. Goal and non-goals

**Goal:** structured case studies in git, specialization routing into `render.writer_prompt`, writer
prompt v7, a writer eval about 30 cases long, and outputs ready for human review.

**Non-goals:** AI-04A-D, which are missing and were reported to the operator. A baseline run without
case studies. Screener changes. Committing the raw zips or the images.

**Delivered scope (updated at review, 2026-12-29).** The operator widened the task during execution;
[notes.md](notes.md) records each decision. Delivered on top of the goal above: AI-04A-D (added by
the operator); the cases recast as implemented work for German companies; writer prompts v8-v16,
with v16 live and a 200-word cap; a role-level ABOUT ME for the writer; `needs_input` (tool field,
migration 008, the Telegram warning); and an LLM judge (`evals/judge.py`, judge prompts v1-v2) that
scores every writer eval beside the human review.

## 3. Current state

- 14 untracked zips sit in `agents/upwork-scout/case-studies/` (`ls`). They hold 12 distinct cases:
  AI-01, AI-02 (inside `Upwork-AWS-Azure.zip`, with `Upwork-Architecture-References.md`), AI-02B,
  AI-03A/B/C, AI-05A/B/C and DevOps-01/02/03. The bundle zips (`AI-05-…`, `DevOps-01-03-…`) are
  byte-identical to the single zips, and `DevOps-01-AWS-ECS-CICD (1).zip` is a duplicate. **AI-04A-D
  are missing.**
- Each case has one `.md` file (YAML frontmatter, then a body with an image link, a Mermaid
  `<details>` block and a trailing links line), one `.png` and one `.svg`.
- Specialization codes S1-S7 are defined in `agents/upwork-scout/agent/tools.py:34`. The writer prompt
  is assembled in `agents/upwork-scout/agent/render.py:100`, and drafts are triggered from
  `agents/upwork-scout/agent/pipeline.py:297` (`_draft_requested`). The config loader is
  `agents/upwork-scout/agent/config.py:193` (`AgentConfig`). The live writer prompt is
  `prompts/writer/v6.md`.
- `.dockerignore` excludes `evals/`, `tests/`, `scripts/` and `deploy/`. `prompts/` is scp'd, not
  baked into the image.
- The eval sources exist: `evals/runs/_live-top/live-top-2026-12-27.jsonl` and
  `evals/runs/_all-jobs/screened-jobs-full.json`. Fixtures live under `evals/datasets/fixtures/<set>/`.

## 4. Evidence map

| Source | What it tells us |
| --- | --- |
| `ls agents/upwork-scout/case-studies/` | 14 zips, 12 distinct cases, AI-04 absent |
| `agents/upwork-scout/agent/tools.py:34` | `SPECIALIZATIONS` S1-S7 |
| `agents/upwork-scout/agent/render.py:100` | `writer_prompt` signature, where `<case_studies>` will be appended |
| `agents/upwork-scout/agent/pipeline.py:297` | `_draft_requested`, the draft trigger |
| `agents/upwork-scout/agent/config.py:193,280-301` | `AgentConfig` and prompt-file loading |
| `agents/upwork-scout/.dockerignore` | what the image excludes today |
| `ls agents/upwork-scout/evals/datasets/` | existing dataset/fixture layout to mirror |

## 5. Patterns to mirror

| Category | Source | Pattern |
| --- | --- | --- |
| Optional file-backed config | `agent/config.py:292-301` | path resolved against base dir; a clear `AgentConfigError` on a bad file |
| Prompt versioning | `agent_config.yaml:23` | a new `vN.md`; rollback is one config line |
| Dataset + fixtures | `evals/datasets/screener.yaml` + `fixtures/screener/` | a yaml dataset that references fixture files |

## 6. Architecture and trade-offs

- **Case studies baked into the image**, not scp'd like `prompts/`. They are content that changes with
  the code, and CI rebuilds the image on every deploy. Images are excluded via `.dockerignore`
  because the writer reads only text.
- **Static routing table (`index.yaml`)** rather than letting the model pick from all 12. This is
  cheaper, deterministic and reviewable, and the screener has already chosen the specialization.
- **Strip the image link, the Mermaid block and the links line at render time** rather than storing a
  second copy. That keeps one source of truth per case.

## 7. Assumptions

- **A1:** Each job's specialization is the one from its latest screening. An unscreened job gets no
  cases. *Rationale: the brief.*
- **A2:** `case_studies_index` is optional. If the key is absent, the writer behaves exactly as it
  does today. *Rationale: safe rollback and test isolation.*
- **A3:** S5 maps to no cases. *Rationale: the brief's routing table.*

## 8. Open questions (blocking)

None. The assumptions cover all gaps.

## 9. Target state

- `case-studies/<CASE-ID>/{case.md, diagram.png, diagram.svg}` for the 12 cases, with links in
  `case.md` rewritten. `case-studies/_references/architecture-references.md`. `case-studies/index.yaml`
  with the mapping S1: AI-01, AI-02B, DevOps-01/02/03; S2: AI-02, AI-03A/B/C; S3: AI-02, AI-02B, AI-03A,
  AI-05A/B/C; S4: AI-01, AI-02B, AI-03B; S5: none; S6: DevOps-01/02/03; S7: AI-01, AI-02B, DevOps-01.
  All of it is committed and the zips are deleted.
- `agent/cases.py` loads and validates the case studies and renders them. The config wires it in,
  the writer prompt includes it, the pipeline passes it, and the image contains `case-studies/`
  without images.
- `prompts/writer/v7.md` is live.
- `evals/datasets/writer-cases.yaml` exists with about 30 cases, and one run's outputs can be opened
  in the Promptfoo viewer.

## 10. Implementation steps

### Phase 1 — Preparation

- [ ] Extract each distinct zip into a scratch directory. Verify the bundles against the single zips
  (`cmp`) and check the duplicate.
- [ ] Create the per-case tree, rewrite the image/svg links in each `case.md`, move the references doc,
  and write `index.yaml`. Delete the zips.

### Phase 2 — Implementation

- [ ] `agent/cases.py`: load the index and each `case.md`. Validate that case IDs exist and S-codes are
  in `SPECIALIZATIONS`. Render the frontmatter fields `case_id`, `stage`, `demo_status`, `provider`,
  `writer_use` and `writer_limits`, plus the body without the image, Mermaid and links lines.
- [ ] `agent/config.py`: read the optional top-level `case_studies_index` onto `AgentConfig`.
  `agent_config.yaml`: set `case_studies_index: case-studies/index.yaml` and point the writer's
  `system_prompt_file` at `prompts/writer/v7.md`.
- [ ] `agent/render.py`: add a `case_studies` parameter to `writer_prompt`. When cases are present,
  append a `<case_studies>` block.
- [ ] `agent/pipeline.py`: `_draft_requested` resolves the cases for the latest screening's
  specialization.
- [ ] `Dockerfile`: add `COPY case-studies/`. `.dockerignore`: add `case-studies/**/*.png` and
  `case-studies/**/*.svg`.
- [ ] `prompts/writer/v7.md` = v6 plus guidance on using the case studies. They are reference designs
  (design stage, demo planned, no client delivery). One of them may serve as the single case study
  when it matches the client's problem better than the delivered projects in ABOUT ME. Otherwise it
  gets at most one sentence alongside the delivered project. Obey `writer_limits`. No links, no
  invented results.
- [ ] `evals/provider.py`: pass the cases for the specialization in the case metadata, record the case
  IDs in each output's metadata, and record the case-studies sha in the manifest.
- [ ] `evals/datasets/writer-cases.yaml` (split `tuning`) plus `fixtures/writer-cases/`. It holds the
  15 distinct live-top jobs (dropping the repost) and about 15 AI jobs from `screened-jobs-full.json`
  with score >= 3, spread over S1-S5 and S7.
- [ ] Tests: the loader (bad ID, bad S-code, missing file), rendering (stripping), the writer prompt
  with and without cases, and the pipeline passing the cases (unscreened → none).

### Phase 3 — Validation

- [ ] `uv run pytest -q`, `ruff check`, `docker build` (confirm no png/svg in the image).
- [ ] `uv run python -m evals run --dataset evals/datasets/writer-cases.yaml` with v7. Report where the
  run is and how to open it in the viewer.
- [ ] `/task-review`, resolve the block-tier findings, then human review of the outputs.

### Phase 4 — Rollout

- [ ] Commit on `feat/upwork-scout-screener` once the operator approves. No PR or deploy is part of
  this plan.

## 11. Dependencies and sequencing

Phase 1 before `cases.py`, because the tests use the real tree. Prompt v7 and the dataset can be
written in parallel with the code. The eval run needs the provider change.

## 12. Validation

| Check | Command | Expected |
| --- | --- | --- |
| Tests | `uv run pytest -q` | green |
| Lint | `ruff check` | clean |
| Image | `docker build` and list `/app/case-studies` in the image | md files and index present, no png/svg |
| Routing | the new pytest cases | S5 → none, unscreened → none, S3 → 6 IDs |
| Eval | `uv run python -m evals run --dataset evals/datasets/writer-cases.yaml` | about 30 outputs, case IDs in the metadata |

## 13. Rollback

- Prompt: point `writer.system_prompt_file` back at v6.
- Feature: remove `case_studies_index`. The writer then behaves exactly as it does today (A2).
- Content: `git revert` the commit. The zips are not needed again, because the tree is the source.

## 14. Risks and challenges

| Risk | Likelihood | Impact | Mitigation |
| --- | --- | --- | --- |
| Writer claims reference designs as delivered work | Medium | High (client trust) | v7 wording, `writer_limits`, human review of the eval |
| Prompt bloat from 6 cases on S3 | Medium | Cost/quality | the stripped render; check token size in the eval |
| Link rewrite misses a path | Low | Broken docs | grep for the old filenames after the rewrite |
| A missing index entry crashes drafting | Low | Drafts fail | validate at config load (fail fast), with tests |
| AI-04A-D arrive later | — | — | a new directory plus index lines (§18) |

## 15. Escalation triggers hit

None. The work stays on the feature branch, with no shared infra, secrets or schema involved. Proceed
via standard PR later.

## 16. Observability and security impact

The eval manifest gains the case-studies sha, and output metadata gains the case IDs. Log the case
IDs passed per draft. No secrets or IAM changes. The case content is the operator's own and is
committed by decision.

## 17. Approval checklist

- [ ] Scope confirmed
- [ ] Assumptions accepted
- [ ] Open questions resolved
- [ ] Rollback accepted
- [ ] Escalation triggers acknowledged

## 18. Out of scope / follow-ups

- Add AI-04A-D when they arrive.
- A baseline comparison eval without case studies, which was declined for now.
- Removing the temporary feature-branch deploy caller before merge (commit `02539fe`).
