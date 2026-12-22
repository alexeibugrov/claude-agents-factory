"""Deterministic qualification before the screener: hard filters reject (every failing rule is
reported; unknown values pass), soft signals never do (True / False / None). README: Qualification."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any


def _upper(value: Any) -> str:
    return str(value or "").upper()


def client_rating(job: dict[str, Any]) -> float | None:
    """The client's rating, or None when it has none: the actor reports a client without reviews as 0."""
    rating = job.get("client_rating")
    if rating is None or (float(rating) == 0 and not job.get("client_review_count")):
        return None
    return float(rating)


def hard_filter_reasons(
    job: dict[str, Any],
    rules: dict[str, Any],
    *,
    repost_known: bool = False,
    skip_known_reposts: bool = False,
    max_age_hours: float | None = None,
    now: datetime | None = None,
) -> list[str]:
    """Every failing hard rule as ``"<rule>: <detail>"``; empty when the job passes."""
    reasons: list[str] = []

    def active(key: str) -> bool:
        return rules.get(key) is not None

    if skip_known_reposts and repost_known:
        reasons.append(f"skip_known_reposts: repost of known job {job.get('repost_of_id')}")
    published = job.get("published_at")
    if max_age_hours is not None and published is not None and now is not None:
        if now - published > timedelta(hours=max_age_hours):
            reasons.append(f"max_age_hours_to_screen: published {published.isoformat()} > {max_age_hours}h ago")

    job_type = _upper(job.get("job_type"))
    if active("min_hourly_rate") and job_type == "HOURLY":
        # The range passes when its top reaches the rate; an unstated top passes.
        top = job.get("hourly_budget_max")
        if top is not None and float(top) < float(rules["min_hourly_rate"]):
            reasons.append(f"min_hourly_rate: {top} < {rules['min_hourly_rate']}")
    if active("min_fixed_budget") and job_type == "FIXED":
        budget = job.get("budget_amount")
        if budget is not None and float(budget) < float(rules["min_fixed_budget"]):
            reasons.append(f"min_fixed_budget: {budget} < {rules['min_fixed_budget']}")
    if active("job_types") and job_type and job_type not in {_upper(t) for t in rules["job_types"]}:
        reasons.append(f"job_types: {job.get('job_type')} not in {sorted(_upper(t) for t in rules['job_types'])}")
    if active("exclude_engagement_types"):
        engagement = _upper(job.get("engagement_type"))
        if engagement and engagement in {_upper(t) for t in rules["exclude_engagement_types"]}:
            reasons.append(f"exclude_engagement_types: {job.get('engagement_type')}")

    code = _upper(job.get("client_country_code"))
    if active("exclude_client_country_codes") and code:
        if code in {_upper(c) for c in rules["exclude_client_country_codes"]}:
            reasons.append(f"exclude_client_country_codes: {job.get('client_country_code')}")
    if active("include_client_country_codes") and code:
        if code not in {_upper(c) for c in rules["include_client_country_codes"]}:
            reasons.append(f"include_client_country_codes: {job.get('client_country_code')} not in allowed regions")

    if active("require_payment_verified") and rules["require_payment_verified"]:
        if job.get("client_payment_verified") is False:
            reasons.append("require_payment_verified: client payment not verified")
    if active("min_client_total_spent"):
        spent = job.get("client_total_spent")
        if spent is not None and float(spent) < float(rules["min_client_total_spent"]):
            reasons.append(f"min_client_total_spent: {spent} < {rules['min_client_total_spent']}")
    if active("min_client_rating"):
        rating = client_rating(job)
        if rating is not None and rating < float(rules["min_client_rating"]):
            reasons.append(f"min_client_rating: {rating} < {rules['min_client_rating']}")
    if active("min_client_review_count"):
        reviews = job.get("client_review_count")
        if reviews is not None and int(reviews) < int(rules["min_client_review_count"]):
            reasons.append(f"min_client_review_count: {reviews} < {rules['min_client_review_count']}")
    if active("max_total_applicants"):
        applicants = job.get("total_applicants")
        if applicants is not None and int(applicants) > int(rules["max_total_applicants"]):
            reasons.append(f"max_total_applicants: {applicants} > {rules['max_total_applicants']}")
    return reasons


def prefilter_reason(job: dict[str, Any], rules: dict[str, Any]) -> str | None:
    """The first failing ``settings.prefilter`` rule, or None if the job passes them all."""
    reasons = hard_filter_reasons(job, rules)
    return reasons[0] if reasons else None


def _at_least(value: Any, threshold: Any) -> bool | None:
    return None if value is None else float(value) >= float(threshold)


# Values the actor uses for "the client did not say": neutral, like a missing field.
_UNSTATED = {"NOT_SURE"}


def _one_of(value: Any, allowed: list[Any]) -> bool | None:
    if not value or _upper(value) in _UNSTATED:
        return None
    return _upper(value) in {_upper(a) for a in allowed}


def soft_signals(job: dict[str, Any], signals: dict[str, Any], now: datetime) -> dict[str, bool | None]:
    """One entry per configured signal: True positive, False negative, None unknown. Never rejects."""
    out: dict[str, bool | None] = {}
    for key, threshold in signals.items():
        if threshold is None:
            continue
        if key == "client_payment_verified":
            paid = job.get("client_payment_verified")
            out[key] = None if paid is None else paid is bool(threshold)
        elif key == "min_client_total_spent":
            out[key] = _at_least(job.get("client_total_spent"), threshold)
        elif key == "min_client_rating":
            out[key] = _at_least(client_rating(job), threshold)
        elif key == "min_client_review_count":
            out[key] = _at_least(job.get("client_review_count"), threshold)
        elif key == "applicants_below":
            applicants = job.get("total_applicants")
            out[key] = None if applicants is None else int(applicants) < int(threshold)
        elif key == "experience_levels":
            out[key] = _one_of(job.get("experience_level"), threshold)
        elif key == "engagement_types":
            out[key] = _one_of(job.get("engagement_type"), threshold)
        elif key == "engagement_durations":
            out[key] = _one_of(job.get("engagement_duration"), threshold)
        elif key == "max_job_age_minutes":
            published = job.get("published_at")
            out[key] = None if published is None else now - published < timedelta(minutes=float(threshold))
    return out
