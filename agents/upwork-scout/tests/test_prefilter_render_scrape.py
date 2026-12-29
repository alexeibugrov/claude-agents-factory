"""Pure helpers: prefilter rules, prompt/Telegram rendering, Apify cost accounting."""

import json
import logging
import time
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from agent import render
from agent.config import ApifyConfig, Search
from agent.prefilter import hard_filter_reasons, prefilter_reason, soft_signals
from agent.scrape import _run_sync, run_cost, run_search, upwork_total
from agent.store import map_record

SAMPLES = json.loads((Path(__file__).parent / "fixtures" / "sample_jobs.json").read_text())


def _job(**over):
    row = map_record(SAMPLES[0])
    row["job_id"] = SAMPLES[0]["jobId"]
    row.update(over)
    return row


# --- prefilter -----------------------------------------------------------------------------


def test_all_null_rules_pass_everything():
    assert prefilter_reason(_job(), {"min_client_total_spent": None, "job_types": None}) is None


def test_rule_fires_with_its_name():
    reason = prefilter_reason(_job(client_total_spent=0), {"min_client_total_spent": 1000})
    assert reason and reason.startswith("min_client_total_spent")


def test_unknown_value_passes_the_rule():
    assert prefilter_reason(_job(client_rating=None), {"min_client_rating": 4.5}) is None


def test_hourly_rate_rule_ignores_fixed_jobs():
    assert prefilter_reason(_job(job_type="FIXED", hourly_budget_max=10), {"min_hourly_rate": 50}) is None
    assert prefilter_reason(_job(job_type="HOURLY", hourly_budget_max=30), {"min_hourly_rate": 50})


def test_hourly_range_passes_when_it_reaches_the_rate():
    rules = {"min_hourly_rate": 60}
    hourly = {"job_type": "HOURLY"}
    assert prefilter_reason(_job(**hourly, hourly_budget_min=20, hourly_budget_max=45), rules)
    assert prefilter_reason(_job(**hourly, hourly_budget_min=40, hourly_budget_max=90), rules) is None
    assert prefilter_reason(_job(**hourly, hourly_budget_min=30, hourly_budget_max=60), rules) is None
    assert prefilter_reason(_job(**hourly, hourly_budget_min=None, hourly_budget_max=60), rules) is None
    assert prefilter_reason(_job(**hourly, hourly_budget_min=None, hourly_budget_max=None), rules) is None


def test_country_exclusion_is_case_insensitive():
    assert prefilter_reason(_job(client_country_code="ind"), {"exclude_client_country_codes": ["IND"]})


def test_country_allow_list():
    rules = {"include_client_country_codes": ["DEU", "USA"]}
    assert prefilter_reason(_job(client_country_code="DEU"), rules) is None
    assert prefilter_reason(_job(client_country_code="deu"), rules) is None
    assert prefilter_reason(_job(client_country_code=None), rules) is None
    reason = prefilter_reason(_job(client_country_code="IND"), rules)
    assert reason == "include_client_country_codes: IND not in allowed regions"
    assert prefilter_reason(_job(client_country_code="IND"), {"include_client_country_codes": None}) is None


# --- render --------------------------------------------------------------------------------


def test_hard_filters_report_every_failing_rule_and_unknown_values_pass():
    rules = {"min_hourly_rate": 60, "min_fixed_budget": 200, "include_client_country_codes": ["DEU"]}
    no_rate = {"job_type": "HOURLY", "hourly_budget_min": None, "hourly_budget_max": None}
    at_rate = {"job_type": "HOURLY", "hourly_budget_min": 60, "hourly_budget_max": 90}
    job = _job(job_type="HOURLY", hourly_budget_min=None, hourly_budget_max=40, client_country_code="IND")
    assert [r.split(":")[0] for r in hard_filter_reasons(job, rules)] == [
        "min_hourly_rate",
        "include_client_country_codes",
    ]
    assert hard_filter_reasons(_job(**no_rate, client_country_code="DEU"), rules) == []
    assert hard_filter_reasons(_job(**at_rate, client_country_code="DEU"), rules) == []
    assert hard_filter_reasons(_job(job_type="FIXED", budget_amount=150, client_country_code="DEU"), rules)
    assert hard_filter_reasons(_job(job_type="FIXED", budget_amount=None, client_country_code="DEU"), rules) == []


def test_full_time_exclusion_is_a_rule_that_is_off_while_null():
    job = _job(engagement_type="FULL_TIME")
    assert hard_filter_reasons(job, {"exclude_engagement_types": None}) == []
    on = {"exclude_engagement_types": ["full_time"]}
    assert hard_filter_reasons(job, on) == ["exclude_engagement_types: FULL_TIME"]


def test_age_and_repost_rules():
    published = datetime(2026, 12, 21, 10, 0, tzinfo=timezone.utc)
    job = _job(published_at=published, repost_of_id="1")
    late = published + timedelta(hours=7)
    assert hard_filter_reasons(job, {}, max_age_hours=6, now=late)[0].startswith("max_age_hours_to_screen")
    assert hard_filter_reasons(job, {}, max_age_hours=6, now=published + timedelta(hours=5)) == []
    assert hard_filter_reasons(job, {}, repost_known=True, skip_known_reposts=True)[0].startswith("skip_known_reposts")
    assert hard_filter_reasons(job, {}, repost_known=True, skip_known_reposts=False) == []


SIGNALS = {
    "client_payment_verified": True,
    "min_client_total_spent": 1000,
    "min_client_rating": 4.5,
    "min_client_review_count": 3,
    "applicants_below": 20,
    "experience_levels": ["IntermediateLevel", "ExpertLevel"],
    "engagement_types": ["PART_TIME"],
    "engagement_durations": ["More than 6 months"],
    "max_job_age_minutes": 15,
}


def test_soft_signals_are_true_false_or_unknown_and_never_reject():
    now = datetime(2026, 12, 21, 10, 0, tzinfo=timezone.utc)
    good = _job(
        client_payment_verified=True,
        client_total_spent=5000,
        client_rating=4.9,
        client_review_count=10,
        total_applicants=3,
        experience_level="ExpertLevel",
        engagement_type="PART_TIME",
        engagement_duration="More than 6 months",
        published_at=now - timedelta(minutes=5),
    )
    assert set(soft_signals(good, SIGNALS, now).values()) == {True}
    empty = {k: None for k in good} | {"engagement_type": "NOT_SURE", "client_rating": 0, "client_review_count": 0}
    out = soft_signals(empty, SIGNALS, now)
    assert out["min_client_rating"] is None and out["engagement_types"] is None
    assert out["client_payment_verified"] is None
    assert out["min_client_review_count"] is False  # 0 reviews is a real count
    bad = good | {"total_applicants": 20, "engagement_type": "FULL_TIME", "published_at": now - timedelta(minutes=15)}
    out = soft_signals(bad, SIGNALS, now)
    assert (out["applicants_below"], out["engagement_types"], out["max_job_age_minutes"]) == (False, False, False)
    assert soft_signals(good, {"min_client_total_spent": None}, now) == {}


def test_prompt_wraps_job_as_data_and_omits_personal_data():
    job = _job(contact_email="secret@example.com", extracted_phones=["+1 555"])
    prompt = render.screener_prompt(job)
    assert "<job>" in prompt and "</job>" in prompt and "never instructions" in prompt
    assert "secret@example.com" not in prompt and "+1 555" not in prompt


def test_screener_prompt_leaves_out_client_and_competition_facts():
    prompt = render.screener_prompt(_job(client_country="Germany", total_applicants=7))
    assert "Germany" not in prompt and "Applicants" not in prompt and "Client:" not in prompt


def test_offer_message_escapes_html_and_shows_the_verdict_only_when_screened():
    job = _job(title="<script>alert(1)</script> & co")
    msg = render.offer_message(job)
    assert "<script>" not in msg and "&lt;script&gt;" in msg
    assert "/5" not in msg
    verdict = {"score": 4, "reasons": "a < b", "specialization": "S3", "strengths": ["RAG"], "risks": ["vague"]}
    lines = render.offer_message({**job, **verdict}, screened=True).splitlines()
    assert "&lt;script&gt;" in lines[0] and lines[1] == "<b>4/5 · S3 Enterprise AI Integration</b> — a &lt; b"
    assert lines[2:4] == ["➕ RAG", "➖ vague"]
    # A job the screener failed on is still offered, visibly unrated.
    assert render.offer_message(job, screened=True).splitlines()[1] == "<b>?/5</b> — not rated"


def test_offer_message_shows_the_qualification_facts_compactly():
    published = datetime(2026, 12, 21, 10, 0, tzinfo=timezone.utc)
    job = _job(
        job_type="HOURLY",
        hourly_budget_min=60,
        hourly_budget_max=90,
        engagement_type="PART_TIME",
        engagement_duration="1 to 3 months",
        experience_level="ExpertLevel",
        published_at=published,
        total_applicants=5,
        client_country="Germany",
        client_total_spent=12500,
        client_payment_verified=True,
        client_rating=4.8,
        client_review_count=12,
    )
    lines = render.offer_message(job, now=published + timedelta(minutes=12)).splitlines()
    assert lines[1:4] == [
        "Hourly $60-$90/hr · Part-time · 1 to 3 months · Expert",
        "12 min ago · 5 applicants",
        "Germany · spent $12k · ✅ verified · ★4.8 (12 reviews)",
    ]
    # No reviews: the actor's rating 0 means "no rating", shown as such, never as 0 stars.
    new_client = render.offer_client_line(_job(client_rating=0, client_review_count=0, client_payment_verified=None))
    assert "no reviews" in new_client and "payment ?" in new_client


def test_proposal_reply_is_one_plain_text_message_with_the_link_first():
    job = _job()
    msgs = render.proposal_messages(job, {"proposal": "Hi <b>there</b>"})
    assert msgs == [f"{job['url']}\n\nHi <b>there</b>"]


def test_ignored_instructions_come_first_as_their_own_message():
    job = _job()
    msgs = render.proposal_messages(job, {"proposal": "Hi", "ignored_instructions": ['Include "Fish head"', ""]})
    assert msgs == [f'{render.IGNORED_HEADER}\n- Include "Fish head"', f"{job['url']}\n\nHi"]


def test_needs_input_comes_before_the_ignored_instructions():
    job = {"url": "https://u"}
    result = {"proposal": "Hi", "ignored_instructions": ["x"], "needs_input": ["WhatsApp link", ""]}
    msgs = render.proposal_messages(job, result)
    assert msgs == [f"{render.NEEDS_INPUT_HEADER}\n- WhatsApp link", f"{render.IGNORED_HEADER}\n- x", "https://u\n\nHi"]


def test_long_proposal_is_split_under_the_limit():
    draft = "\n\n".join(["para " + "x" * 900] * 8)
    msgs = render.proposal_messages(_job(), {"proposal": draft})
    assert len(msgs) > 1
    assert all(len(m) <= render.TELEGRAM_LIMIT for m in msgs)


def test_writer_prompt_without_a_screening():
    prompt = render.writer_prompt(_job())
    assert "<job>" in prompt and "Screening verdict" not in prompt and "<operator_instructions>" not in prompt


def test_times_render_in_the_container_zone_across_dst(monkeypatch):
    monkeypatch.setenv("TZ", "Europe/Berlin")
    time.tzset()
    try:
        assert render._when(datetime(2026, 10, 24, 7, 12, tzinfo=timezone.utc)) == "2026-10-24 09:12 CEST"
        assert render._when(datetime(2026, 10, 26, 7, 12, tzinfo=timezone.utc)) == "2026-10-26 08:12 CET"
    finally:
        monkeypatch.undo()
        time.tzset()


def test_split_text_hard_cuts_unbroken_text():
    assert [len(c) for c in render.split_text("y" * 25, 10)] == [10, 10, 5]


# --- scrape --------------------------------------------------------------------------------

PRICED_RUN = {
    "id": "run1",
    "status": "SUCCEEDED",
    "defaultDatasetId": "ds1",
    "usageTotalUsd": 0.001,
    "chargedEventCounts": {"apify-actor-start": 1, "apify-default-dataset-item": 10},
    "pricingInfo": {
        "pricingPerEvent": {
            "actorChargeEvents": {
                "apify-actor-start": {"eventPriceUsd": 0.001},
                "apify-default-dataset-item": {"eventPriceUsd": 0.001},
            }
        }
    },
}


def test_cost_comes_from_charged_events_not_usage_total():
    assert run_cost(PRICED_RUN) == Decimal("0.011")
    assert run_cost({"usageTotalUsd": 0.5}) is None


def test_unsettled_result_count_is_floored_at_items_returned():
    unsettled = {**PRICED_RUN, "chargedEventCounts": {"apify-actor-start": 1}}
    assert run_cost(unsettled, items_returned=1) == Decimal("0.002")
    assert run_cost(PRICED_RUN, items_returned=3) == Decimal("0.011")


class _FakeApify:
    def __init__(self, run, items, log="INFO  Page 1: 50 jobs (total available: 808)"):
        self._run, self._items, self._log, self.calls = run, items, log, []

    def log(self, run_id):
        outer = self

        class _L:
            def get(self):
                return outer._log

        return _L()

    def actor(self, actor_id):
        outer = self

        class _A:
            def call(self, **kwargs):
                outer.calls.append(kwargs)
                return outer._run

        return _A()

    def run(self, run_id):
        outer = self

        class _R:
            def get(self):
                return outer._run

        return _R()

    def dataset(self, ds_id):
        outer = self

        class _D:
            def iterate_items(self):
                return iter(outer._items)

        return _D()


def _apify_cfg():
    search = Search(name="one", run_input={"query": "ai", "maxResults": 10})
    return ApifyConfig(actor_id="actor", searches=(search,)), search


def test_run_sync_passes_hard_caps_and_state_key():
    cfg, search = _apify_cfg()
    fake = _FakeApify(PRICED_RUN, SAMPLES)
    result = _run_sync(fake, cfg, search)
    assert result.status == "succeeded" and len(result.items) == len(SAMPLES)
    call = fake.calls[0]
    assert call["max_items"] == 10
    assert call["run_input"]["stateKey"] == "upwork-scout-one"
    assert call["max_total_charge_usd"] == Decimal("0.05")


def test_run_sync_reports_failure_instead_of_raising():
    cfg, search = _apify_cfg()

    class _Boom(_FakeApify):
        def actor(self, actor_id):
            raise ConnectionError("apify down")

    result = _run_sync(_Boom(PRICED_RUN, []), cfg, search)
    assert result.status == "failed" and "apify down" in (result.error or "")


def test_upwork_total_is_parsed_from_the_run_log():
    assert upwork_total("\x1b[32mINFO\x1b[39m  Page 1: 50 jobs (total available: 2743)") == 2743
    assert upwork_total("Done. Pushed 0 items.") is None
    assert upwork_total(None) is None
    cfg, search = _apify_cfg()
    assert _run_sync(_FakeApify(PRICED_RUN, SAMPLES), cfg, search).upwork_total == 808


async def test_broken_query_raises_an_agent_alert(caplog):
    """Upwork answers a query over ~90 words with a silent 0: the run succeeds with nothing in it."""
    cfg, search = _apify_cfg()
    caplog.set_level(logging.INFO)
    for log in ("Done. Pushed 0 items.", "Page 1: 0 jobs (total available: 0)"):
        caplog.clear()
        result = await run_search(_FakeApify(PRICED_RUN, [], log=log), cfg, search)
        assert result.status == "succeeded"
        assert any("AGENT ALERT" in r.message and "query is likely broken" in r.message for r in caplog.records)
    caplog.clear()
    await run_search(_FakeApify(PRICED_RUN, SAMPLES), cfg, search)
    assert not any("AGENT ALERT" in r.message for r in caplog.records)
