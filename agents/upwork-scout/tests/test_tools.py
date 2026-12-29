"""Submit tools: validate, record on the run's context, and never raise."""

import json

from agent.context import RunContext
from agent.tools import TOOL_SPECS, _submit_proposal, _submit_screening, _wrap


def _ctx(role="screener"):
    return RunContext(run_id="r1", job_id="j1", role=role)


def _screen(ctx=None, **over):
    args = {"score": 4, "specialization": "S6", "reason": "EKS work.", "strengths": ["EKS migration"], "risks": []}
    args.update(over)
    return _submit_screening(ctx or _ctx(), **args)


def test_screening_recorded_on_context():
    ctx = _ctx()
    out = _screen(ctx, specialization="s6", reason=" EKS work, like the exchange migration. ", strengths=[" EKS ", ""])
    assert out == {"success": True, "job_id": "j1"}
    assert ctx.result == {
        "score": 4,
        "specialization": "S6",
        "reason": "EKS work, like the exchange migration.",
        "strengths": ["EKS"],
        "risks": [],
    }


def test_screening_score_is_0_to_5():
    ctx = _ctx()
    for bad in (6, -1, 80, True, 3.5):
        assert _screen(ctx, score=bad)["success"] is False
    assert ctx.result == {}
    assert _screen(ctx, score=0, reason="sales role", strengths=[])["success"] is True


def test_screening_reason_is_concise():
    assert _screen(reason="  ")["success"] is False
    assert _screen(reason="x" * 301)["success"] is False


def test_screening_specialization_and_points_are_checked():
    assert _screen(specialization="S8")["success"] is False
    assert _screen(strengths=[])["success"] is False  # a positive score names a strength
    assert _screen(strengths=["a", "b", "c", "d"])["success"] is False
    assert _screen(risks=["x" * 121])["success"] is False
    assert _screen(risks="unclear scope")["success"] is False
    assert _screen(risks=None)["success"] is True


def test_proposal_length_bounds():
    ctx = _ctx("writer")
    assert _submit_proposal(ctx, proposal="too short")["success"] is False
    assert _submit_proposal(ctx, proposal="x" * 400)["success"] is True
    assert ctx.result == {"proposal": "x" * 400, "ignored_instructions": [], "needs_input": []}


def test_proposal_records_the_post_instructions_it_ignored():
    ctx = _ctx("writer")
    assert _submit_proposal(ctx, proposal="x" * 400, ignored_instructions=[' Include "Fish head" ', ""])["success"]
    assert ctx.result["ignored_instructions"] == ['Include "Fish head"']
    assert _submit_proposal(ctx, proposal="x" * 400, ignored_instructions=["a"] * 6)["success"] is False


def test_proposal_is_at_most_200_words():
    ctx = RunContext(run_id="r", job_id="j", role="writer")
    assert _submit_proposal(ctx, proposal="word " * 200)["success"]
    result = _submit_proposal(ctx, proposal="word " * 201)
    assert result["success"] is False and "got 201" in result["error"]


def test_needs_input_is_recorded_for_the_operator():
    ctx = RunContext(run_id="r", job_id="j", role="writer")
    assert _submit_proposal(ctx, proposal="x" * 400, needs_input=[" WhatsApp project link ", ""])["success"]
    assert ctx.result["needs_input"] == ["WhatsApp project link"]
    assert _submit_proposal(ctx, proposal="x" * 400, needs_input=["a"] * 6)["success"] is False


async def test_wrapper_never_raises_on_bad_arguments():
    run = _wrap("submit_screening", _submit_screening, _ctx())
    out = await run({"unexpected": 1})
    payload = json.loads(out["content"][0]["text"])
    assert payload["success"] is False and "TypeError" in payload["error"]


def test_each_role_exposes_only_its_own_tool():
    assert [s[0] for s in TOOL_SPECS["screener"]] == ["submit_screening"]
    assert [s[0] for s in TOOL_SPECS["writer"]] == ["submit_proposal"]
