# 006 — aws-exam-assessor

Plan = the task prompt confirmed by the operator on 2026-10-28 (via `/task-prompt-writer`), plus
the decisions taken at confirmation.

## Goal

The operator is preparing for **AWS SAA-C03** with 20 practice exams (50–60 questions each). Three
are done (~12 mistakes each). For the remaining 17, surface only the questions they are likely to
get wrong.

## Decisions

- Separate project at [agents/aws-exam-assessor/](../../../agents/aws-exam-assessor/), unrelated to
  `upwork-scout`; branch `feat/aws-exam-assessor` off `main`.
- **Local tool**, run on demand in the devcontainer — no Dockerfile, CI caller, or VM stack.
- OCR via **LiteLLM's `chatgpt/` provider** (ChatGPT-subscription device-code login, no API key).
  Requires `chatgpt.com` + `auth.openai.com` in the firewall allowlist (operator approved).
- Photos are gitignored; OCR'd markdown exams are committed.

## Steps

1. Scaffold the project; write the OCR script (folder of photos → markdown).
2. OCR the ~50 photos of exam **Леха1** → test set.
3. OCR the 3 solved exams, one markdown file each.
4. Mark each solved question passed/failed from the operator's wrong-answer numbers.
5. Analyse passed vs failed → weak / less-proficient / difficult topics and technologies.
6. Write the assessor prompt (versioned, with examples from passed and failed questions).
7. Run the assessor on Леха1 → list of question numbers likely to be hard.

## Acceptance criteria

1. Self-contained project folder under `agents/`.
2. OCR script turns a folder of photos into markdown through LiteLLM + ChatGPT subscription.
3. Леха1 test set: every question with its number and answer options.
4. 3 solved exams in markdown, each question marked passed/failed.
5. Written analysis of weak/difficult topics with evidence from failed questions.
6. Assessor prompt with examples.
7. Assessor run on Леха1 returns a list of question numbers.
