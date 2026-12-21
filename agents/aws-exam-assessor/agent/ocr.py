"""OCR a folder of exam photos into one markdown file, via LiteLLM's ChatGPT-subscription provider.

Usage: uv run python -m agent.ocr <photos_dir> <out.md> [--title NAME]
"""

import argparse
import base64
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
IMAGE_TYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}


def load_config(section: str) -> dict:
    return yaml.safe_load((ROOT / "agent_config.yaml").read_text())[section]


def natural_key(path: Path) -> list:
    return [int(part) if part.isdigit() else part.lower() for part in re.split(r"(\d+)", path.name)]


def list_photos(photos_dir: Path) -> list[Path]:
    photos = sorted((p for p in photos_dir.iterdir() if p.is_file()), key=natural_key)
    unsupported = [p.name for p in photos if p.suffix.lower() not in IMAGE_TYPES]
    if unsupported:
        sys.exit(f"Unsupported files (convert to jpg/png/webp): {', '.join(unsupported)}")
    return photos


def parse_json(text: str) -> dict:
    text = text.strip()
    fenced = re.match(r"^```(?:json)?\s*(.*?)\s*```$", text, re.DOTALL)
    return json.loads(fenced.group(1) if fenced else text)


def response_text(response) -> str:
    def get(obj, key):
        return obj.get(key) if isinstance(obj, dict) else getattr(obj, key, None)

    parts = []
    for item in get(response, "output") or []:
        if get(item, "type") == "message":
            parts += [get(c, "text") or "" for c in get(item, "content") or [] if get(c, "type") == "output_text"]
    return "".join(parts)


def ocr_photo(photo: Path, model: str, system_prompt: str) -> dict:
    import litellm

    image = base64.b64encode(photo.read_bytes()).decode()
    response = litellm.responses(
        model=model,
        instructions=system_prompt,
        input=[
            {
                "role": "user",
                "content": [
                    {"type": "input_text", "text": "Transcribe this photo."},
                    {"type": "input_image", "image_url": f"data:{IMAGE_TYPES[photo.suffix.lower()]};base64,{image}"},
                ],
            }
        ],
    )
    return parse_json(response_text(response))


def ocr_cached(photo: Path, cache_dir: Path, model: str, system_prompt: str) -> dict:
    cached = cache_dir / f"{photo.name}.json"
    if cached.exists():
        return json.loads(cached.read_text())
    result = ocr_photo(photo, model, system_prompt)
    # Write-then-rename so an interrupted run never leaves a half-written cache file.
    tmp = cached.with_suffix(".tmp")
    tmp.write_text(json.dumps(result, ensure_ascii=False, indent=2))
    tmp.replace(cached)
    print(f"  ocr'd {photo.name}: {len(result['questions'])} question(s)", flush=True)
    return result


def merge_questions(pages: list[dict]) -> list[dict]:
    """Join a question split across photos: a repeated number joins the earlier question with that number,
    even if it was photographed twice. Photos are screenshotted one question at a time in order, so an
    unnumbered photo continues the previous question when its text starts the same, else it is the next one.
    """
    merged: list[dict] = []
    for page in pages:
        for q in page["questions"]:
            if q.get("number") is None and merged:
                prev_text, text = merged[-1].get("text") or "", q.get("text") or ""
                if text and text[:60] not in prev_text:
                    q = {**q, "number": (merged[-1]["number"] or 0) + 1}
            same = [m for m in merged if q.get("number") is not None and m["number"] == q["number"]]
            prev = same[0] if same else merged[-1] if merged else None
            if prev is None or (q.get("number") is not None and q["number"] != prev["number"]):
                merged.append({**q, "options": list(q.get("options") or [])})
                continue
            if q.get("text") and q["text"] not in prev["text"]:
                prev["text"] = f"{prev['text']}\n\n{q['text']}".strip()
            labels = {o["label"] for o in prev["options"]}
            prev["options"] += [o for o in q.get("options") or [] if o["label"] not in labels]
            for key in ("chosen", "correct", "explanation"):
                if q.get(key) and not prev.get(key):
                    prev[key] = q[key]
    return merged


def render_markdown(title: str, questions: list[dict]) -> str:
    lines = [f"# {title}", ""]
    for i, q in enumerate(questions, 1):
        lines += [f"## Q{q.get('number') or f'?{i}'}", "", q.get("text", "").strip(), ""]
        if (q.get("select") or 1) > 1:
            lines += [f"*Choose {q['select']}.*", ""]
        lines += [f"- **{o['label']}.** {o['text']}" for o in q.get("options") or []]
        lines.append("")
        marks = [f"**{k.capitalize()}:** {', '.join(q[k])}" for k in ("chosen", "correct") if q.get(k)]
        if marks:
            lines += [" · ".join(marks), ""]
        if q.get("explanation"):
            lines += ["\n".join(f"> {line}" for line in q["explanation"].strip().splitlines()), ""]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("photos_dir", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--title", help="exam name for the markdown heading (default: folder name)")
    parser.add_argument("--limit", type=int, help="only the first N photos (trial run)")
    args = parser.parse_args()

    cfg = load_config("ocr")
    system_prompt = (ROOT / cfg["system_prompt_file"]).read_text()
    photos = list_photos(args.photos_dir)[: args.limit]
    cache_dir = ROOT / ".ocr_cache" / args.photos_dir.name
    cache_dir.mkdir(parents=True, exist_ok=True)

    # The device-code login needs the main thread; do it once before the worker pool starts.
    from litellm.llms.chatgpt.authenticator import Authenticator

    Authenticator().get_access_token()

    print(f"OCR {len(photos)} photos with {cfg['model']}", flush=True)
    with ThreadPoolExecutor(max_workers=cfg["workers"]) as pool:
        pages = list(pool.map(lambda p: ocr_cached(p, cache_dir, cfg["model"], system_prompt), photos))

    questions = sorted(merge_questions(pages), key=lambda q: q.get("number") or 0)
    args.out.write_text(render_markdown(args.title or args.photos_dir.name, questions))
    print(f"Wrote {len(questions)} questions to {args.out}")


if __name__ == "__main__":
    main()
