"""Rate every question of an unsolved exam for the operator's risk of a miss; list the ones to study.

Usage: uv run python -m agent.assess <exam id>   (reads exams/<id>.md, writes results/<id>.json)
"""

import argparse
import json
import re

from agent.analyze import ask
from agent.ocr import ROOT, load_config, parse_json


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exam", help="exam id, e.g. 17")
    args = parser.parse_args()

    cfg = load_config("assessor")
    # Strip RIGHT/WRONG labels so a solved exam can be scored blind.
    exam = re.sub(r"^(## Q\d+) — (?:RIGHT|WRONG)$", r"\1", (ROOT / "exams" / f"{args.exam}.md").read_text(), flags=re.M)

    from litellm.llms.chatgpt.authenticator import Authenticator

    Authenticator().get_access_token()
    print(f"Assessing exam {args.exam} with {cfg['model']} (effort {cfg['effort']})", flush=True)
    rated = parse_json(ask(cfg, cfg["system_prompt_file"], exam))["questions"]

    out = ROOT / "results" / f"{args.exam}.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(rated, ensure_ascii=False, indent=2))

    flagged = [q for q in rated if q["risk"] >= cfg["flag_risk"]]
    print(f"\n{len(flagged)} of {len(rated)} questions to take (risk >= {cfg['flag_risk']}):\n")
    for q in flagged:
        print(f"  Q{q['number']:<3} risk {q['risk']}  {q['concept']} — {q['why']}")
    print(f"\nNumbers: {', '.join(str(q['number']) for q in flagged)}")
    print(f"All ratings: {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
