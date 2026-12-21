"""Find the operator's weak topics from solved exams and write them up as an assessor prompt.

Each exam is labelled and analysed on its own into analysis/<exam>.md, then the drafts are merged.
Usage: uv run python -m agent.analyze <out.md> [--exams 1 7]
"""

import argparse
import re
import sys
from pathlib import Path

import yaml

from agent.ocr import ROOT, load_config, response_text


def label(exam_md: str, wrong: set[int]) -> str:
    """Tag every question heading with the operator's result; re-labelling is a no-op."""
    return re.sub(
        r"^## Q(\d+)(?: — (?:RIGHT|WRONG))?$",
        lambda m: f"## Q{m[1]} — {'WRONG' if int(m[1]) in wrong else 'RIGHT'}",
        exam_md,
        flags=re.MULTILINE,
    )


def ask(cfg: dict, prompt_file: str, text: str) -> str:
    import litellm

    response = litellm.responses(
        model=cfg["model"],
        instructions=(ROOT / prompt_file).read_text(),
        input=[{"role": "user", "content": [{"type": "input_text", "text": text}]}],
        reasoning={"effort": cfg["effort"]},
    )
    return response_text(response).strip() + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, help="where to write the merged assessor prompt")
    parser.add_argument("--exams", nargs="+", help="exam ids from exams/failed.yaml (default: all)")
    args = parser.parse_args()

    cfg = load_config("analyst")
    failed = yaml.safe_load((ROOT / "exams" / "failed.yaml").read_text())
    exams = args.exams or list(failed)
    missing = [exam for exam in exams if not failed.get(exam)]
    if missing:
        sys.exit(f"No wrong-answer numbers in exams/failed.yaml for: {', '.join(missing)}")

    from litellm.llms.chatgpt.authenticator import Authenticator

    Authenticator().get_access_token()
    drafts_dir = ROOT / "analysis"
    drafts_dir.mkdir(exist_ok=True)
    drafts = []
    for exam in exams:
        exam_file = ROOT / "exams" / f"{exam}.md"
        labelled = label(exam_file.read_text(), set(failed[exam]))
        exam_file.write_text(labelled)
        # A finished draft is kept, so an interrupted run resumes; delete it to redo that exam.
        draft = drafts_dir / f"{exam}.md"
        if not draft.exists():
            print(f"Analysing exam {exam} with {cfg['model']} (effort {cfg['effort']})", flush=True)
            draft.write_text(ask(cfg, cfg["system_prompt_file"], labelled))
        drafts.append(draft.read_text())

    if len(drafts) == 1:
        args.out.write_text(drafts[0])
    else:
        print(f"Merging {len(drafts)} drafts", flush=True)
        args.out.write_text(ask(cfg, cfg["merge_prompt_file"], "\n\n---\n\n".join(drafts)))
    print(f"Wrote {args.out}")


if __name__ == "__main__":
    main()
