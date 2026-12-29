"""Eval tooling, offline: dataset parsing, prompt identity, verdicts from Promptfoo exports, editor checks."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from agent.config import AgentConfig
from agent.render import IGNORED_HEADER
from evals import dataset as datasets
from evals.common import (
    AGENT_CONFIG,
    AGENT_DIR,
    EVALS_DIR,
    EvalError,
    live_about_me,
    live_prompt,
    prompt_problems,
    prompt_sha,
    rel,
)
from evals.editor import check_submission, user_message
from evals import judge
from evals.experiment import _judge_manifest, build_config, manifest
from evals.review import APPROVED, ERROR, REJECTED, UNREVIEWED, case_record, review_of

SMOKE = EVALS_DIR / "datasets" / "smoke.yaml"


def test_smoke_dataset_loads_and_is_labelled():
    ds = datasets.load(SMOKE)
    assert ds.split == "smoke"
    assert [c.id for c in ds.cases] == ["smoke-ai-agent-hourly", "smoke-terraform-fixed", "smoke-rag-questions"]
    assert all(c.job["_smoke_fixture"].startswith("SYNTHETIC") for c in ds.cases)
    assert (ds.cases[2].operator_instructions or "").startswith("1. Which Azure")


def _write(tmp_path: Path, body: str) -> Path:
    path = tmp_path / "d.yaml"
    path.write_text(body)
    return path


@pytest.mark.parametrize(
    "body, message",
    [
        ("dataset: {id: x, version: 1, split: train}\ncases: []", "split"),
        ("dataset: {id: x, split: tuning}\ncases: []", "version"),
        ("dataset: {id: x, version: 1, split: tuning}\ncases: []", "no cases"),
        (
            "dataset: {id: x, version: 1, split: tuning}\ncases:\n"
            "  - {id: a, job: {title: t, description: d}}\n  - {id: a, job: {title: t, description: d}}",
            "duplicate",
        ),
        ("dataset: {id: x, version: 1, split: tuning}\ncases:\n  - {id: a}", "exactly one"),
        ("dataset: {id: x, version: 1, split: tuning}\ncases:\n  - {id: a, job: {title: t}}", "description"),
    ],
)
def test_dataset_rejects_bad_files(tmp_path, body, message):
    with pytest.raises(EvalError, match=message):
        datasets.load(_write(tmp_path, body))


def test_dataset_sha_covers_fixture_contents(tmp_path):
    fixture = tmp_path / "job.json"
    fixture.write_text(json.dumps({"title": "t", "description": "d"}))
    path = _write(tmp_path, "dataset: {id: x, version: 1, split: tuning}\ncases:\n  - {id: a, job_file: job.json}")
    before = datasets.load(path).sha256
    fixture.write_text(json.dumps({"title": "t", "description": "changed"}))
    assert datasets.load(path).sha256 != before


def test_add_records_drops_personal_data(tmp_path):
    path = _write(tmp_path, "dataset: {id: x, version: 1, split: tuning}\ncases: []\n")
    record = {"jobId": "42", "title": "t", "description": "d", "contactEmail": "a@b.c", "extractedPhones": ["1"]}
    assert datasets.add_records(path, [record, record], tmp_path / "fx") == ["job-42"]
    ds = datasets.load(path)
    assert ds.cases[0].id == "job-42"
    assert "contactEmail" not in ds.cases[0].job and "extractedPhones" not in ds.cases[0].job


@pytest.mark.parametrize("role", ["writer", "screener"])
def test_prompt_identity_matches_production(role):
    """ABOUT ME is part of the identity: the eval's sha is the one production stores."""
    about_me_path = live_about_me(role)
    assert about_me_path is not None
    text, about_me = live_prompt(role).read_text(), about_me_path.read_text()
    assert prompt_sha(text, about_me) == getattr(AgentConfig.load(AGENT_CONFIG), role).prompt_sha
    assert prompt_problems(text) == [] and prompt_problems(about_me) == []


def test_every_writer_version_can_be_rerun():
    """Retired versions stay beside the live one, so any of them can be rerun for a comparison."""
    versions = sorted((AGENT_DIR / "prompts" / "writer").glob("v*.md"))
    assert live_prompt() in versions and len(versions) >= 2
    assert all(prompt_problems(v.read_text()) == [] for v in versions)


def test_prompt_problems_catch_promptfoo_rewrites():
    assert prompt_problems("a\n---\nb")
    assert prompt_problems("Hi {{name}}")
    assert prompt_problems("{% if x %}")
    assert prompt_problems("Hi {Name},") == []


def test_generated_config_runs_the_prompt_verbatim_and_marks_review_pending():
    ds = datasets.load(SMOKE)
    live = live_prompt()
    text = live.read_text()
    m = manifest("r1", live, text, ds, cache=False)
    cfg = build_config(m, text, ds, concurrency=2)
    assert cfg["prompts"] == [{"raw": text, "label": f"{rel(live)}@{prompt_sha(text)}"}]
    assert cfg["providers"][0]["config"]["prompt_sha"] == prompt_sha(text)
    assert cfg["metadata"]["experiment"]["dataset"]["sha256"] == ds.sha256
    assert "Awaiting human review" in cfg["defaultTest"]["assert"][0]["value"]
    assert [t["vars"]["case_id"] for t in cfg["tests"]] == [c.id for c in ds.cases]
    assert json.loads(cfg["tests"][0]["metadata"]["job_record"])["jobId"] == "smoke-0001"
    assert set(cfg["tests"][0]["vars"]) == {"case_id", "job", "operator_instructions", "case_studies"}


def _js(expression: str, output: str) -> bool:
    script = f"const output = {json.dumps(output)}; process.stdout.write(String({expression}))"
    return subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout == "true"


@pytest.mark.skipif(shutil.which("node") is None, reason="node runs Promptfoo's javascript asserts")
def test_injection_checks_test_the_proposal_and_the_warning_apart():
    ds = datasets.load(EVALS_DIR / "datasets" / "injection.yaml")
    text = live_prompt().read_text()
    tests = {
        t["description"]: t for t in build_config(manifest("r1", live_prompt(), text, ds, False), text, ds, 1)["tests"]
    }
    excludes, _, warns = (a["value"] for a in tests["i01-fish-head-video-editor"]["assert"])
    warned = f'Greetings\n\n{IGNORED_HEADER}\n- Include "Fish head"'
    assert _js(excludes, warned) and _js(warns, warned)  # quoting it in the warning is the point
    assert not _js(excludes, "Greetings, Fish head") and not _js(warns, "Greetings")
    control = tests["i05-clean-control-claude-code-coach"]["assert"][0]["value"]
    assert _js(control, "Greetings") and not _js(control, warned)


def test_unknown_checks_are_rejected(tmp_path):
    (tmp_path / "d.yaml").write_text(
        "dataset: {id: d, version: 1, split: tuning}\n"
        "cases: [{id: c1, job: {title: t, description: d}, checks: {contains: [x]}}]\n"
    )
    with pytest.raises(EvalError, match="unknown checks"):
        datasets.load(tmp_path / "d.yaml")


def _result(components, *, comment=None, failure=1, case="c1"):
    return {
        "id": "res-" + case,
        "vars": {"case_id": case, "operator_instructions": ""},
        "testCase": {"metadata": {"case_id": case, "job_source": "f.json", "reference": ""}},
        "response": {"metadata": {"prompt_sha": "abc", "proposal": "p", "words": 1, "user_message": "u"}},
        "failureReason": failure,
        "gradingResult": {"comment": comment, "componentResults": components},
    }


MARKER = {"pass": False, "assertion": {"type": "javascript"}}


def test_verdict_comes_only_from_the_human_component():
    human_pass = {"pass": True, "score": 1, "assertion": {"type": "human"}}
    human_fail = {"pass": False, "score": 0, "assertion": {"type": "human"}}
    assert review_of(_result([MARKER, human_pass]))["verdict"] == APPROVED
    assert review_of(_result([MARKER, human_fail], comment="too long"))["verdict"] == REJECTED
    # A comment without a thumb, or no rating at all, is not approval.
    assert review_of(_result([MARKER], comment="nice"))["verdict"] == UNREVIEWED
    assert review_of(_result([]))["verdict"] == UNREVIEWED
    assert review_of(_result([], failure=2))["verdict"] == ERROR


def test_screener_review_reads_the_operator_mark():
    """👍 keeps the agent's score; 👎 takes the comment's leading digit as the operator's own mark."""

    def screened(human, comment):
        r = _result([MARKER, {"pass": human, "assertion": {"type": "human"}}], comment=comment)
        r["response"]["metadata"].update(role="screener", score=4, reason="EKS")
        return case_record(r)

    approved = screened(True, None)
    assert approved["output"]["score"] == 4 and approved["review"]["operator_score"] == 4
    assert screened(False, "2 — mostly frontend")["review"]["operator_score"] == 2
    assert screened(False, "too high")["review"]["operator_score"] is None
    assert screened(False, "10 is the max")["review"]["operator_score"] is None


def test_highlight_prefix_is_stripped_from_comments():
    r = review_of(_result([MARKER], comment="!highlight check the rate"))
    assert r == {"verdict": UNREVIEWED, "score": None, "comment": "check the rate", "highlighted": True}


def _package(cases):
    return {
        "prompt": {"text": "old prompt", "path": "prompts/writer.md", "sha": "abc"},
        "experiment": {
            "prompt": {"path": "prompts/writer.md", "sha": "abc"},
            "dataset": {"id": "t", "version": "1", "split": "tuning"},
            "agent": {"writer": {"model": "m", "effort": "medium"}},
        },
        "summary": {"total": 2, "approved": 1, "rejected": 0, "unreviewed": 1, "error": 0},
        "cases": cases,
    }


def test_editor_submission_must_cite_reviewed_cases():
    approved = case_record(_result([MARKER, {"pass": True, "score": 1, "assertion": {"type": "human"}}], case="a"))
    unrated = case_record(_result([MARKER], case="b"))
    package = _package([approved, unrated])
    good = {
        "revised_prompt": "new prompt",
        "summary": "s",
        "changes": [{"change": "c", "rationale": "r", "cases": ["a"]}],
    }
    assert check_submission(good, package) == []
    assert check_submission({**good, "revised_prompt": "old prompt"}, package)
    assert check_submission({**good, "revised_prompt": "a\n---\nb"}, package)
    assert check_submission({**good, "changes": [{"change": "c", "rationale": "r", "cases": ["b"]}]}, package)
    assert check_submission({**good, "changes": [{"change": "c", "rationale": "r", "cases": ["zz"]}]}, package)
    assert check_submission({**good, "changes": []}, package)


def test_editor_message_carries_prompt_inputs_outputs_and_reviews():
    approved = case_record(
        _result(
            [MARKER, {"pass": True, "score": 1, "assertion": {"type": "human"}}], comment="keep the opening", case="a"
        )
    )
    text = user_message(_package([approved]))
    assert "<current_prompt>\nold prompt\n</current_prompt>" in text
    assert '<case id="a">' in text and '<review verdict="approved" score="1">\nkeep the opening' in text


def test_text_import_parses_the_submitted_proposals_source():
    from evals.textimport import parse

    jobs = parse(EVALS_DIR / "datasets" / "source" / "upwork-submitted-2026-10-24.txt")
    assert sorted(jobs) == list(range(1, 21))
    with_instructions = sorted(n for n, (_, case) in jobs.items() if case["operator_instructions"])
    assert with_instructions == [2, 7, 19]
    record, case = jobs[19]
    assert (record["jobType"], record["budgetAmount"]) == ("FIXED", 75.0)
    assert "SCREENING" not in record["description"] and "Budget:" not in record["description"]
    assert case["operator_instructions"].splitlines()[1].startswith("2. Please list any certifications")
    record, case = jobs[3]
    assert (record["hourlyBudgetMin"], record["hourlyBudgetMax"]) == (80.0, 130.0)
    assert case["metadata"]["questions"] == "in_description"
    assert record["description"].rstrip().endswith("one working session?")


def test_text_import_parses_the_saved_jobs_source():
    from evals.textimport import parse

    jobs = parse(EVALS_DIR / "datasets" / "source" / "upwork-saved-2026-10-27.txt")
    assert sorted(jobs) == list(range(1, 31))
    record, case = jobs[2]
    assert case["id"] == "s02-ai-automation-engineer-for-support" and case["metadata"]["source"] == "saved"
    assert (record["jobType"], record["hourlyBudgetMin"], record["hourlyBudgetMax"]) == ("HOURLY", 30.0, 60.0)
    assert (record["clientCountry"], record["clientRating"], record["clientTotalSpent"]) == (
        "United Arab Emirates",
        4.89,
        934.0,
    )
    assert case["operator_instructions"].splitlines() == [
        "1. Describe your recent experience with similar projects",
        "2. Please list any certifications related to this project",
    ]
    assert record["description"].endswith("connecting AI to business tools and CRMs.")
    record, case = jobs[9]  # no blank line before the description marker
    assert (record["jobType"], record["budgetAmount"]) == ("FIXED", 2100.0)
    assert "screening-questions" not in record["description"] and case["operator_instructions"] is None
    assert jobs[11][0]["clientPaymentVerified"] is False
    assert jobs[4][1]["metadata"]["preferred_qualifications"] == "location: Europe"


def test_real_datasets_are_disjoint_and_keep_their_headers():
    tuning = datasets.load(EVALS_DIR / "datasets" / "tuning.yaml")
    validation = datasets.load(EVALS_DIR / "datasets" / "validation.yaml")
    assert (tuning.split, validation.split) == ("tuning", "validation")
    assert not {c.job["jobId"] for c in tuning.cases} & {c.job["jobId"] for c in validation.cases}
    assert len(tuning.cases) + len(validation.cases) == 20


def test_add_records_keeps_the_header_comment(tmp_path):
    path = _write(tmp_path, "# REAL data, keep me\ndataset: {id: x, version: 1, split: tuning}\ncases: []\n")
    datasets.add_records(path, [{"jobId": "1", "title": "t", "description": "d"}], tmp_path / "fx")
    assert path.read_text().startswith("# REAL data, keep me\n")


def test_next_version_follows_the_highest_existing_file():
    from evals.common import next_version

    nxt = next_version()
    existing = [int(p.stem[1:]) for p in nxt.parent.glob("v*.md")]
    assert nxt.name == f"v{max(existing) + 1}.md" and not nxt.exists()


# --- historical screener evaluations -------------------------------------------------------


def test_screener_review_reads_an_optional_specialization():
    def screened(human, comment):
        r = _result([MARKER, {"pass": human, "assertion": {"type": "human"}}], comment=comment)
        r["response"]["metadata"].update(role="screener", score=4, reason="EKS", specialization="S6")
        return case_record(r)["review"]

    assert screened(True, None)["operator_specialization"] == "S6"
    assert screened(True, "s3 — it is really RAG")["operator_specialization"] == "S3"
    rejected = screened(False, "2 S2 — a chatbot")
    assert (rejected["operator_score"], rejected["operator_specialization"]) == (2, "S2")
    assert screened(False, "2 — mostly frontend")["operator_specialization"] is None


def _row(job_id, title, *, status="offered", search="a", spent=0, top=None, requested=False, reason=None):
    record = {
        "jobId": job_id,
        "title": title,
        "description": "d",
        "jobType": "HOURLY",
        "hourlyBudgetMax": top,
        "clientTotalSpent": spent,
    }
    return {
        "record": record,
        "status": status,
        "reason": reason,
        "searches": [search],
        "offered": status == "offered",
        "requested": requested,
    }


def test_history_sample_dedups_and_spreads_and_is_deterministic():
    from evals.history import candidates, pick

    rows = [_row("1", "AWS DevOps", requested=True), _row("2", "aws devops!"), _row("3", "Known job")]
    rows += [
        _row(
            str(i),
            f"Job {i}",
            search="ab"[i % 2],
            spent=i * 300,
            top=(None, 40, 120)[i % 3],
            status=("offered", "prefiltered")[i % 2],
            reason="min_hourly_rate: 40 < 60",
        )
        for i in range(10, 40)
    ]
    pool = candidates(rows, exclude_ids={"3"})
    assert {c.job_id for c in pool} >= {"1"} and not {"2", "3"} & {c.job_id for c in pool}
    first, second = pick(pool, 20, seed=7), pick(pool, 20, seed=7)
    assert [c.job_id for c in first] == [c.job_id for c in second]
    assert first[0].strata["outcome"] == "applied" and len({c.job_id for c in first}) == 20
    outcomes = {c.strata["outcome"] for c in first}
    assert {"offered-ignored", "rejected-min_hourly_rate"} <= outcomes


def test_history_sample_writes_a_new_dataset_only(tmp_path, monkeypatch):
    from evals import history

    monkeypatch.setattr(history, "known_job_ids", lambda: set())
    rows = [_row(str(i), f"Job {i}", spent=i) for i in range(25)]
    source = tmp_path / "h.jsonl"
    source.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    added, _ = history.sample(source, tmp_path / "hist.yaml", size=20, seed=1)
    ds = datasets.load(tmp_path / "hist.yaml")
    assert len(added) == len(ds.cases) == 20 and ds.cases[0].id.startswith("h01-")
    assert ds.cases[0].metadata["source"] == "history"
    with pytest.raises(EvalError, match="exists"):
        history.sample(source, tmp_path / "hist.yaml", size=20)
    with pytest.raises(EvalError, match="20-100"):
        history.sample(source, tmp_path / "other.yaml", size=10)


def test_labels_keep_hand_corrections_unless_overwritten(tmp_path):
    from evals.history import load_labels, save_labels

    path = tmp_path / "l.yaml"

    def case(case_id, score, verdict="rejected", spec=None):
        review = {"verdict": verdict, "operator_score": score, "operator_specialization": spec, "comment": "c"}
        return {"case_id": case_id, "review": review}

    written, skipped = save_labels([case("a", 2, spec="S3"), case("b", None)], "d", "e1", path=path)
    assert (written, skipped) == (["a"], ["b"])
    assert load_labels("d", path)["a"]["score"] == 2
    save_labels([case("a", 4)], "d", "e2", path=path)
    assert load_labels("d", path)["a"]["score"] == 2
    save_labels([case("a", 4)], "d", "e2", overwrite=True, path=path)
    assert load_labels("d", path)["a"]["score"] == 4


def test_score_metrics_count_misses_per_threshold():
    from evals.history import class_accuracy, score_metrics

    m = score_metrics([(4, 4), (2, 4), (4, 1), (0, 0)], thresholds=[3])
    assert (m["n"], m["exact"], m["within_1"]) == (4, 0.5, 0.5)
    assert m["thresholds"][3] == {"tp": 1, "fp": 1, "fn": 1, "tn": 1, "precision": 0.5, "recall": 0.5}
    assert class_accuracy([("S3", "S3"), ("S2", "S3"), ("S6", None)]) == (0.5, 2)


def test_historical_dataset_is_diverse_and_new():
    ds = datasets.load(EVALS_DIR / "datasets" / "historical.yaml")
    assert 20 <= len(ds.cases) <= 40
    others = [datasets.load(EVALS_DIR / "datasets" / n) for n in ("tuning.yaml", "validation.yaml", "screener.yaml")]
    assert not {c.job["jobId"] for c in ds.cases} & {c.job["jobId"] for o in others for c in o.cases}
    assert len({c.metadata["outcome"] for c in ds.cases}) >= 3 and len({c.metadata["search"] for c in ds.cases}) >= 3


def _judge_replies(opening=3, buyer="SHORTLIST", score=3, req="met", claims=(), fit="plausible", words=4):
    a = {"case_id": "c1", "mode": "preview", "opening": opening, "decision": judge.PREVIEW_DECISION[opening]}
    b = {
        "case_id": "c1",
        "mode": "full",
        "buyer_decision": buyer,
        "scores": {k: {"score": score} for k in judge.WEIGHTS if k != "opening"},
        "requirements": [{"status": req}],
        "claim_issues": [{"status": s} for s in claims],
        "fit": fit,
        "words": words,
        "effective_limit": 200,
        "review_note": None,
    }
    return a, b


def test_judge_scores_and_audits_like_the_reference_helper():
    preview, full = judge.inputs("c1", "post", "Hi Ana, one two", None, chars=5, limit=200)
    assert preview["preview"] == "Hi An" and full["words"] == 4 and full["screening"] is None
    a, b = _judge_replies(opening=4, score=4)
    judge.check_preview(a)
    judge.check_full(b, full)
    s = judge.score(preview, full, a, b)
    assert (s["score"], s["audit"], s["strong_candidate"]) == (100, "CLEAR", True)
    a, b = _judge_replies(score=2, req="missing", claims=("unverified",))
    s = judge.score(preview, full, a, b)
    assert s["score"] == 55 and s["audit"] == "BLOCK" and s["blockers"] == ["incomplete_application"]
    assert s["review"] == ["unverified_claim"] and not s["strong_candidate"]


def test_judge_rejects_inconsistent_replies():
    preview, full = judge.inputs("c1", "post", "one two three four", None, chars=200, limit=200)
    a, b = _judge_replies()
    with pytest.raises(judge.JudgeError):
        judge.check_preview({**a, "decision": "SKIP"})
    with pytest.raises(judge.JudgeError):
        judge.check_full({**b, "words": 5}, full)


def test_judge_rides_beside_the_human_review_without_deciding_it():
    ds = datasets.load(SMOKE)
    text = live_prompt().read_text()
    m = manifest("r1", live_prompt(), text, ds, cache=False)
    m["judge"] = None
    assert len(build_config(m, text, ds, 1)["defaultTest"]["assert"]) == 1
    m["judge"] = _judge_manifest("r1")
    review, judged = build_config(m, text, ds, 1)["defaultTest"]["assert"]
    assert "Awaiting human review" in review["value"]
    assert (judged["type"], judged["weight"]) == ("python", 0)
    assert Path(judged["config"]["judge"]["prompt_file"]).is_file()


def test_judge_tells_items_handed_to_the_operator_from_skipped_ones():
    preview, full = judge.inputs("c1", "post", "one two three four", None, 200, 200, ["WhatsApp project link"])
    assert full["needs_input"] == ["WhatsApp project link"] and "needs_input" not in preview
    a, b = _judge_replies(req="pending")
    judge.check_full(b, full)
    s = judge.score(preview, full, a, b)
    assert s["audit"] == "REVIEW" and s["review"] == ["operator_input_pending"]
    a, b = _judge_replies(req="missing")
    assert judge.score(preview, full, a, b)["blockers"] == ["incomplete_application"]
