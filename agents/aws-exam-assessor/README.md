# aws-exam-assessor

Finds the questions in an AWS **SAA-C03** practice exam that the operator is likely to get wrong,
so the remaining practice exams can be studied by working only those questions. It is a **local
tool** run on demand in the devcontainer: there is no Docker image, CI caller, or VM stack.

## Pipeline

```text
mock-tests/<exam>/*.png ──agent.ocr──▶ exams/<exam>.md          (LiteLLM → ChatGPT subscription)
solved exams + wrong-answer numbers ──▶ topic analysis ──▶ prompts/assessor/v<N>.md
exams/<new exam>.md + assessor prompt ──▶ list of question numbers to study
```

## OCR

```bash
cd ${AGENTS}/aws-exam-assessor
uv run python -m agent.ocr mock-tests/17 exams/17.md --title "Mock 17"
```

- Photos go in `mock-tests/<exam>/` (gitignored), as jpg, png, or webp. They are read in natural
  filename order (`IMG_2` before `IMG_10`), so name them in question order.
- Each photo is transcribed to JSON by the model in [agent_config.yaml](agent_config.yaml), using
  the prompt in [prompts/ocr/](prompts/ocr/). Results are cached per photo in `.ocr_cache/`, so a
  re-run only does new photos. Delete a cached file to redo that photo.
- A question split across two photos is joined back together: a continuation photo has no
  number, or the same number as before.
- The output is committed under `exams/`: number, text, options, and, when the screen shows them,
  the chosen and correct answers and the explanation.

### Auth

The `chatgpt/*` provider uses the operator's **ChatGPT subscription**, not an OpenAI API key. On
the first run LiteLLM prints a device code. Open `https://auth.openai.com/codex/device`, enter the
code, and the token is stored in `~/.config/litellm/chatgpt/auth.json`, outside the repo, and
refreshed automatically after that. Egress to `chatgpt.com` and `auth.openai.com` is allowlisted
in [init-firewall.sh](../../.devcontainer/init-firewall.sh).

## Analysis

```bash
uv run python -m agent.analyze prompts/assessor/v2.md            # every exam with results
uv run python -m agent.analyze prompts/assessor/v2.md --exams 1 7
```

Wrong-answer numbers per solved exam live in [exams/failed.yaml](exams/failed.yaml). The script
tags each question heading in `exams/<exam>.md` as `RIGHT` or `WRONG`, then sends each exam **on its
own** to the `analyst` model in [agent_config.yaml](agent_config.yaml). Each run writes a draft
assessor prompt to `analysis/<exam>.md` using [prompts/analyst/](prompts/analyst/). A finished draft
is reused, so delete it to redo that exam. A final call merges the drafts into one prompt using
[prompts/merge/](prompts/merge/). Review the output before pointing the `assessor` config at it.
