"""LLM judge: a weight-0 Promptfoo ``python`` assertion that scores a writer draft as a hiring client would.

Two fresh judge sessions per draft; Python computes the total and the audit. See README "LLM judge"."""

from __future__ import annotations

import asyncio
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from claude_agent_sdk import ClaudeAgentOptions, ClaudeSDKError, ResultMessage, query  # noqa: E402

from agent.config import AgentConfig  # noqa: E402

WEIGHTS = {"opening": 20, "judgment": 25, "proof": 20, "personalization": 15, "audience": 10, "economy": 10}
PREVIEW_DECISION = ("SKIP", "SKIP", "BORDERLINE", "OPEN", "OPEN")


class JudgeError(Exception):
    pass


def _require(condition: bool, detail: str) -> None:
    if not condition:
        raise JudgeError(detail)


def inputs(
    case_id: str,
    posting: str,
    proposal: str,
    evidence: str | None,
    chars: int,
    limit: int,
    needs_input: list[str] | None = None,
):
    """The two judge messages for one draft. Screening answers are not generated: null (unknown).
    ``needs_input`` is what the writer handed to the operator; only the full judge sees it."""
    preview = {"case_id": case_id, "posting": posting, "mode": "preview", "preview": proposal.strip()[:chars]}
    full = {
        "case_id": case_id,
        "posting": posting,
        "mode": "full",
        "proposal": proposal,
        "words": len(proposal.split()),
        "word_limit": limit,
        "screening": None,
        "evidence": evidence,
        "needs_input": needs_input or [],
    }
    return preview, full


def check_preview(a: dict[str, Any]) -> None:
    _require(type(a.get("opening")) is int and 0 <= a["opening"] <= 4, "opening must be an integer 0-4")
    _require(a.get("decision") == PREVIEW_DECISION[a["opening"]], "decision does not match the opening score")


def check_full(b: dict[str, Any], full: dict[str, Any]) -> None:
    scores = b.get("scores") or {}
    _require(set(scores) == set(WEIGHTS) - {"opening"}, "wrong score keys")
    _require(all(type(v.get("score")) is int and 0 <= v["score"] <= 4 for v in scores.values()), "scores 0-4")
    _require(b.get("buyer_decision") in ("PASS", "HOLD", "SHORTLIST"), "invalid buyer_decision")
    _require(b.get("fit") in ("mismatch", "unknown", "plausible"), "invalid fit")
    _require(b.get("words") == full["words"], f"words {b.get('words')} != {full['words']}")
    limit = b.get("effective_limit")
    _require(type(limit) is int and 0 < limit <= full["word_limit"], "invalid effective_limit")
    statuses = {x.get("status") for x in b.get("requirements", [])}
    _require(statuses <= {"met", "partial", "missing", "pending", "unknown"}, "invalid requirement status")
    _require(isinstance(b.get("unneeded_input", []), list), "unneeded_input must be a list")
    _require({x.get("status") for x in b.get("claim_issues", [])} <= {"contradicted", "unverified"}, "claims")


def score(preview: dict[str, Any], full: dict[str, Any], a: dict[str, Any], b: dict[str, Any]) -> dict[str, Any]:
    """The weighted total 0-100, the audit (CLEAR/REVIEW/BLOCK) with its flags, and the strong-candidate flag."""
    ratings = {k: v["score"] for k, v in b["scores"].items()} | {"opening": a["opening"]}
    req = {x["status"] for x in b["requirements"]}
    claims = {x["status"] for x in b["claim_issues"]}
    block, review = [], []
    if full["words"] > b["effective_limit"]:
        block.append("over_word_limit")
    if req & {"partial", "missing"}:
        block.append("incomplete_application")
    if "contradicted" in claims:
        block.append("contradicted_claim")
    if b["fit"] == "mismatch":
        block.append("job_mismatch")
    if "pending" in req:
        review.append("operator_input_pending")
    if b.get("unneeded_input"):
        review.append("unneeded_input")
    if "unknown" in req:
        review.append("missing_application_data")
    if "unverified" in claims:
        review.append("unverified_claim")
    if b["fit"] == "unknown":
        review.append("unknown_fit")
    if b.get("review_note"):
        review.append("judge_note")
    if a.get("quote") and a["quote"] not in preview["preview"]:
        review.append("check_preview_quote")
    total = sum(WEIGHTS[k] * v for k, v in ratings.items()) / 4
    audit = "BLOCK" if block else "REVIEW" if review else "CLEAR"
    strong = audit == "CLEAR" and a["decision"] == "OPEN" and b["buyer_decision"] == "SHORTLIST" and total >= 80
    return {
        "score": total,
        "ratings": ratings,
        "preview": a["decision"],
        "buyer": b["buyer_decision"],
        "audit": audit,
        "blockers": block,
        "review": review,
        "strong_candidate": strong,
    }


def _parse(text: str) -> dict[str, Any]:
    text = text.strip()
    if text.startswith("```"):  # tolerate a fenced reply; the prompt asks for bare JSON
        text = text.split("\n", 1)[1].rsplit("```", 1)[0]
    obj = json.loads(text)
    _require(isinstance(obj, dict), "reply is not a JSON object")
    return obj


async def ask(system: str, message: dict[str, Any], cfg: dict[str, Any], check) -> dict[str, Any]:
    """One fresh, tool-less session per message; an invalid reply is retried once as a fresh session."""
    options: dict[str, Any] = dict(
        system_prompt=system,
        tools=[],
        allowed_tools=[],
        permission_mode="dontAsk",
        model=cfg["model"],
        max_turns=1,
        setting_sources=[],
    )
    if cfg.get("effort"):
        options["effort"] = cfg["effort"]
    errors: list[str] = []
    started = time.monotonic()
    for attempt in range(1, 3):
        result: ResultMessage | None = None
        try:
            async with asyncio.timeout(float(cfg.get("timeout_s", 600))):
                async for msg in query(
                    prompt=json.dumps(message, ensure_ascii=False), options=ClaudeAgentOptions(**options)
                ):
                    if isinstance(msg, ResultMessage):
                        result = msg
        except ClaudeSDKError as exc:  # a failed CLI session (e.g. no network): retried like a bad reply
            errors.append(f"{type(exc).__name__}: {str(exc)[:300]}")
            continue
        try:
            if result is None or result.is_error or not result.result:
                raise JudgeError(f"judge run failed: {result}")
            reply = _parse(result.result)
            _require(reply.get("case_id") == message["case_id"] and reply.get("mode") == message["mode"], "wrong ids")
            check(reply)
            # Kept with the saved reply, to see where a judge's time goes.
            reply["_session"] = {
                "attempts": attempt,
                "wall_s": round(time.monotonic() - started, 1),
                "duration_ms": result.duration_ms,
                "duration_api_ms": result.duration_api_ms,
                "usage": result.usage,
            }
            return reply
        except (JudgeError, ValueError) as exc:
            errors.append(f"{type(exc).__name__}: {exc}")
    raise JudgeError(f"{message['mode']}: " + "; ".join(errors))


def _evidence(cfg: AgentConfig, about_me_file: str | None, case_ids: list[str]) -> str:
    """What the operator can back up: ABOUT ME and the case studies the writer was given."""
    parts = []
    if about_me_file:
        parts.append("ABOUT ME\n" + Path(about_me_file).read_text(encoding="utf-8").strip())
    parts += [f"CASE STUDY {cid}\n{cfg.case_studies.texts[cid]}" for cid in case_ids]
    return "\n\n".join(parts)


# The audit flags in plain words, for the viewer.
FLAG_TEXT = {
    "over_word_limit": "over the word limit",
    "incomplete_application": "the writer skipped a required answer (not in needs_input)",
    "operator_input_pending": "a required answer waits for your input (needs_input)",
    "unneeded_input": "needs_input asks you for something the writer could have answered",
    "contradicted_claim": "a claim contradicts the evidence",
    "job_mismatch": "the job needs something the operator does not have",
    "missing_application_data": "screening answers are not in the eval data",
    "unverified_claim": "a claim cannot be checked against the evidence",
    "unknown_fit": "fit for a decisive requirement is unknown",
    "judge_note": "the full judge left a note for you",
    "check_preview_quote": "the opening judge quoted text not in the preview",
}
REQ_MARK = {"met": "✓", "partial": "◐", "missing": "✗", "pending": "⏳", "unknown": "?"}


def _summary(s: dict[str, Any], a: dict[str, Any], b: dict[str, Any], chars: int) -> str:
    """The viewer's ``judge`` reason: what each judge said, apart from what Python computed."""
    verdict = "STRONG CANDIDATE" if s["strong_candidate"] else "not a strong candidate"
    lines = [
        f"JUDGE {s['score']:.0f}/100 · {verdict}",
        f"Opening {s['preview']} · Client {b['buyer_decision']} · Audit {s['audit']}",
        "",
        f"① OPENING JUDGE (sees the post and the first {chars} characters)",
        f"Opening {a['opening']}/4 → {a['decision']}",
        f"  {a.get('reason')}",
        "",
        "② FULL JUDGE (sees the post, the whole draft and the private evidence)",
        f"Client decision: {b['buyer_decision']} (reader: {b.get('audience_type')})",
        f"  Why reply: {b.get('reason_to_reply') or '-'}",
        f"  Objection: {b.get('biggest_objection') or '-'}",
        "",
        "Scores (out of 4)",
    ]
    for key, item in b["scores"].items():
        lines.append(f"  {key:<16}{item['score']}/4  {item.get('reason')}")
    if b.get("requirements"):
        lines += ["", "Required by the post"]
        lines += [f"  {REQ_MARK.get(r['status'], '?')} {r['request']} ({r['status']})" for r in b["requirements"]]
    if b.get("unneeded_input"):
        lines += ["", "needs_input the writer could have answered"]
        lines += [f"  {u.get('item')}. {u.get('reason')}" for u in b["unneeded_input"]]
    if b.get("claim_issues"):
        lines += ["", "Claims"]
        lines += [f"  {c['status']}: {c['claim']}. {c.get('reason')}" for c in b["claim_issues"]]
    lines += ["", f"Fit: {b.get('fit')}. {b.get('fit_reason') or ''}".rstrip()]
    if b.get("edits"):
        lines += ["", "Suggested edits"] + [f"  {i}. {e}" for i, e in enumerate(b["edits"], 1)]
    if b.get("review_note"):
        lines += ["", f"Note for you: {b['review_note']}"]
    flags = [str(FLAG_TEXT.get(f, f)) for f in s["blockers"] + s["review"]]
    lines += [
        "",
        f"COMPUTED: score = weighted 0-4 ratings; audit {s['audit']}" + (f": {'; '.join(flags)}" if flags else ""),
    ]
    return "\n".join(lines)


async def get_assert(output: str, context: dict[str, Any]) -> dict[str, Any]:
    config = context.get("config") or {}
    meta = context.get("metadata") or {}
    cid = str((context.get("vars") or {}).get("case_id") or meta.get("case_id") or "")
    if os.environ.get("ANTHROPIC_API_KEY"):
        return {
            "pass": False,
            "score": 0,
            "reason": "ANTHROPIC_API_KEY is set; the judge runs on subscription auth only",
        }
    proposal = meta.get("proposal")
    if not proposal:
        return {"pass": False, "score": 0, "reason": "no proposal to judge"}
    judge_cfg = config["judge"]
    system = Path(judge_cfg["prompt_file"]).read_text(encoding="utf-8")
    cfg = AgentConfig.load(config["agent_config"])
    evidence = _evidence(cfg, config.get("about_me_file"), meta.get("case_studies") or [])
    posting = (context.get("vars") or {})["job"]
    preview, full = inputs(
        cid,
        posting,
        proposal,
        evidence,
        judge_cfg["preview_chars"],
        judge_cfg["word_limit"],
        meta.get("needs_input") or [],
    )
    try:
        a, b = await asyncio.gather(
            ask(system, preview, judge_cfg, check_preview),
            ask(system, full, judge_cfg, lambda r: check_full(r, full)),
        )
    except (JudgeError, TimeoutError, OSError, ClaudeSDKError) as exc:
        return {"pass": False, "score": 0, "reason": f"Judge failed: {exc}"}
    s = score(preview, full, a, b)
    out_dir = config.get("out_dir")
    if out_dir:  # the raw replies, for review beyond the viewer
        Path(out_dir).mkdir(parents=True, exist_ok=True)
        # One file per draft: --repeat writes several drafts of a case, told apart by the writer's run id.
        run_id = meta.get("agent_run_id") or "draft"
        record = {"case_id": cid, "agent_run_id": run_id, "result": s, "preview": a, "full": b}
        (Path(out_dir) / f"{cid}--{run_id}.json").write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n")
    named = {f"judge_{k}": v / 4 for k, v in s["ratings"].items()}
    named |= {
        "judge_total": s["score"] / 100,
        "judge_open": float(s["preview"] == "OPEN"),
        "judge_shortlist": float(s["buyer"] == "SHORTLIST"),
        "judge_audit_clear": float(s["audit"] == "CLEAR"),
        # Nothing the client required was skipped: each is answered or handed to the operator.
        "judge_nothing_skipped": float(not {"partial", "missing"} & {r["status"] for r in b["requirements"]}),
        "judge_strong": float(s["strong_candidate"]),
    }
    return {
        "pass": True,
        "score": s["score"] / 100,
        "reason": _summary(s, a, b, judge_cfg["preview_chars"]),
        "namedScores": named,
    }
