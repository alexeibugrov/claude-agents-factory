"""The agent's tool surface: in-process MCP tools bound to one :class:`RunContext`.

Two rules hold for every tool in the factory:

1. **Bind, don't globalise.** ``build_server(ctx)`` closes over the run's context so concurrent
   runs cannot cross-contaminate each other's state.
2. **Never raise.** A raising ``@tool`` handler tears down the Claude session, losing the whole
   run. Every failure degrades to ``{"success": False, "error": ...}`` instead, which the model
   can read and react to, and which the loop can report.

Each role gets exactly one tool, its submit tool. Both are pure: they validate the answer and
record it on ``ctx.result``; the deterministic pipeline persists it after the run. The job itself
arrives in the prompt, so no lookup tool is needed.

Tools are addressed by the model as ``mcp__<SERVER_NAME>__<tool name>``.
"""

from __future__ import annotations

import functools
import json
from typing import Any, Callable

from claude_agent_sdk import create_sdk_mcp_server, tool

from agent.context import RunContext

SERVER_NAME = "agent"

MAX_SCORE = 5
# The reason is shown next to the score in the offer message, so one or two short sentences.
MAX_REASON_CHARS = 300
# The screener's specialization classes (prompts/screener/); S1, S3, S4 and S6 are the focus.
SPECIALIZATIONS = {
    "S1": "Consulting & Technical Advisory",
    "S2": "AI Apps & Agents",
    "S3": "Enterprise AI Integration",
    "S4": "Production AI Engineering",
    "S5": "AI-native SDLC",
    "S6": "Cloud & DevOps",
    "S7": "AI Security & Compliance",
}
MAX_POINTS = 3
MAX_POINT_CHARS = 120
MIN_PROPOSAL_CHARS = 300
MAX_PROPOSAL_CHARS = 5000
# Operator rule: a proposal is at most 200 words, greeting and signature included. Enforced here, so
# an over-long draft goes back to the model with the count instead of reaching the operator.
MAX_PROPOSAL_WORDS = 200
MAX_NOTES, MAX_NOTE_CHARS = 5, 200  # per list: ignored_instructions, needs_input


def _points(name: str, value: Any, required: bool) -> tuple[list[str] | None, str | None]:
    """A short list of short strings, or the error to send back."""
    if value is None:
        value = []
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        return None, f"{name} must be a list of strings"
    points = [v.strip() for v in value if v.strip()]
    if required and not points:
        return None, f"{name} must name at least one point"
    if len(points) > MAX_POINTS:
        return None, f"{name} must have at most {MAX_POINTS} points"
    if any(len(v) > MAX_POINT_CHARS for v in points):
        return None, f"each {name} point must be at most {MAX_POINT_CHARS} characters; shorten it"
    return points, None


def _submit_screening(
    ctx: RunContext,
    *,
    score: int,
    specialization: str,
    reason: str,
    strengths: list[str],
    risks: list[str] | None = None,
) -> dict:
    """Record the screener's verdict for this run's job: relevance, specialization, reasoning, strengths, risks."""
    if isinstance(score, bool) or not isinstance(score, int) or not 0 <= score <= MAX_SCORE:
        return {"success": False, "error": f"score must be an integer 0-{MAX_SCORE}"}
    specialization = str(specialization or "").strip().upper()
    if specialization not in SPECIALIZATIONS:
        return {"success": False, "error": f"specialization must be one of {', '.join(SPECIALIZATIONS)}"}
    reason = (reason or "").strip()
    if not reason:
        return {"success": False, "error": "reason must not be empty"}
    if len(reason) > MAX_REASON_CHARS:
        return {"success": False, "error": f"reason must be at most {MAX_REASON_CHARS} characters; shorten it"}
    strengths_list, error = _points("strengths", strengths, required=score > 0)
    if error:
        return {"success": False, "error": error}
    risks_list, error = _points("risks", risks, required=False)
    if error:
        return {"success": False, "error": error}
    ctx.result.update(
        score=score, specialization=specialization, reason=reason, strengths=strengths_list, risks=risks_list
    )
    return {"success": True, "job_id": ctx.job_id}


def _submit_proposal(
    ctx: RunContext,
    *,
    proposal: str,
    ignored_instructions: list[str] | None = None,
    needs_input: list[str] | None = None,
) -> dict:
    """Record the writer's draft proposal, the instructions in the post it did not follow, and what
    the post requires that only the operator can supply."""
    proposal = (proposal or "").strip()
    ignored = [str(i).strip()[:MAX_NOTE_CHARS] for i in ignored_instructions or [] if str(i).strip()]
    if len(ignored) > MAX_NOTES:
        return {"success": False, "error": f"at most {MAX_NOTES} ignored_instructions; merge similar ones"}
    needs = [str(i).strip()[:MAX_NOTE_CHARS] for i in needs_input or [] if str(i).strip()]
    if len(needs) > MAX_NOTES:
        return {"success": False, "error": f"at most {MAX_NOTES} needs_input items; merge similar ones"}
    if not MIN_PROPOSAL_CHARS <= len(proposal) <= MAX_PROPOSAL_CHARS:
        return {
            "success": False,
            "error": f"proposal must be {MIN_PROPOSAL_CHARS}-{MAX_PROPOSAL_CHARS} characters (got {len(proposal)})",
        }
    words = len(proposal.split())
    if words > MAX_PROPOSAL_WORDS:
        return {
            "success": False,
            "error": f"proposal must be at most {MAX_PROPOSAL_WORDS} words (got {words}); shorten it and resubmit",
        }
    ctx.result.update(proposal=proposal, ignored_instructions=ignored, needs_input=needs)
    return {"success": True, "job_id": ctx.job_id}


# role -> one entry per tool the model may call — (name, description, JSON schema, handler).
# The handler takes (ctx, **arguments) and returns a JSON-serialisable dict.
TOOL_SPECS: dict[str, list[tuple[str, str, dict[str, Any], Callable[..., dict]]]] = {
    "screener": [
        (
            "submit_screening",
            "Submit the verdict on the job: relevance score, specialization, reasoning, strengths and risks."
            " Call exactly once, after deciding.",
            {
                "type": "object",
                "properties": {
                    "score": {
                        "type": "integer",
                        "minimum": 0,
                        "maximum": MAX_SCORE,
                        "description": f"relevance, 0-{MAX_SCORE}, on the rubric in your instructions",
                    },
                    "specialization": {
                        "type": "string",
                        "enum": list(SPECIALIZATIONS),
                        "description": "the job's primary specialization: "
                        + "; ".join(f"{k} {v}" for k, v in SPECIALIZATIONS.items()),
                    },
                    "reason": {
                        "type": "string",
                        "maxLength": MAX_REASON_CHARS,
                        "description": "concise reasoning for the score, one or two short sentences",
                    },
                    "strengths": {
                        "type": "array",
                        "items": {"type": "string", "maxLength": MAX_POINT_CHARS},
                        "maxItems": MAX_POINTS,
                        "description": "the main matching strengths, 1-3 short points (empty only for a 0)",
                    },
                    "risks": {
                        "type": "array",
                        "items": {"type": "string", "maxLength": MAX_POINT_CHARS},
                        "maxItems": MAX_POINTS,
                        "description": "significant gaps or risks, 0-3 short points; empty when there are none",
                    },
                },
                "required": ["score", "specialization", "reason", "strengths"],
            },
            _submit_screening,
        )
    ],
    "writer": [
        (
            "submit_proposal",
            f"Submit the finished draft proposal. Call exactly once, with the full text"
            f" (at most {MAX_PROPOSAL_WORDS} words).",
            {
                "type": "object",
                "properties": {
                    "proposal": {
                        "type": "string",
                        "minLength": MIN_PROPOSAL_CHARS,
                        "maxLength": MAX_PROPOSAL_CHARS,
                        "description": "the proposal text, ready to paste into Upwork",
                    },
                    "ignored_instructions": {
                        "type": "array",
                        "maxItems": MAX_NOTES,
                        "items": {"type": "string", "maxLength": MAX_NOTE_CHARS},
                        "description": "each instruction in the job post about the proposal's own text"
                        " that you did not follow, quoted briefly; empty when there is none",
                    },
                    "needs_input": {
                        "type": "array",
                        "maxItems": MAX_NOTES,
                        "items": {"type": "string", "maxLength": MAX_NOTE_CHARS},
                        "description": "each mandatory request in the post you could not answer from what you"
                        " have (an example the cases lack, a timeline, screening questions you cannot see), for the"
                        " operator to add before sending; never a price or rate, which the operator enters in"
                        " Upwork's bid fields; empty when the proposal is complete",
                    },
                },
                "required": ["proposal"],
            },
            _submit_proposal,
        )
    ],
}


def _wrap(name: str, handler: Callable[..., dict], ctx: RunContext):
    """Adapt a plain handler into the SDK's @tool coroutine contract, with the never-raise guard."""

    async def run(args: dict[str, Any]) -> dict:
        try:
            result = handler(ctx, **args)
        except Exception as exc:  # noqa: BLE001 — a raising tool would kill the session, see module docstring.
            result = {"success": False, "error": f"{type(exc).__name__}: {exc}"}
        return {"content": [{"type": "text", "text": json.dumps(result, default=str)}]}

    return functools.wraps(handler)(run)


def build_server(ctx: RunContext):
    """Build the in-process MCP server exposing ``ctx.role``'s tools, bound to ``ctx``."""
    handlers = [
        tool(name, description, schema)(_wrap(name, handler, ctx))
        for name, description, schema, handler in TOOL_SPECS[ctx.role]
    ]
    return create_sdk_mcp_server(name=SERVER_NAME, version="0.1.0", tools=handlers)


def tool_names() -> set[str]:
    """Short names of every declared tool — used by the guard to classify a tool call."""
    return {spec[0] for specs in TOOL_SPECS.values() for spec in specs}
