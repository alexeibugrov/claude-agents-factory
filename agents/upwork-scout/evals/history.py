"""Historical screener evals: stratified samples of stored jobs, human labels, and metrics against them.

Production outcomes are case metadata for sampling only, never labels. README: Historical evaluations."""

from __future__ import annotations

import json
import random
import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

from evals.common import EVALS_DIR, EvalError, rel
from evals.dataset import add_records

LABELS_DIR = EVALS_DIR / "labels"
DATASETS_DIR = EVALS_DIR / "datasets"
DIMENSIONS = ("search", "outcome", "budget", "client", "theme")

# A rough theme from the title, for spreading the sample only; the screener decides the real class.
_THEMES = (
    ("S7", r"secur|complian|pentest|red.?team|gdpr|soc ?2"),
    ("S1", r"consult|advis|cto|architect|strateg|due diligence|assessment|review|audit"),
    ("S3", r"\brag\b|knowledge|search|copilot|\bmcp\b|document|retrieval|vector"),
    ("S4", r"eval|observab|production|mlops|llmops|inference|deploy|gpu"),
    ("S5", r"claude code|cursor|coding agent|developer productivity|code review"),
    ("S6", r"devops|kubernetes|k8s|terraform|aws|azure|gcp|cloud|ci/?cd|sre|platform|infrastructure"),
    ("S2", r"agent|automation|chatbot|\bai\b|llm|gpt|n8n|voice"),
)


@dataclass(frozen=True)
class Candidate:
    record: dict[str, Any]
    strata: dict[str, str]
    meta: dict[str, Any]

    @property
    def job_id(self) -> str:
        return str(self.record["jobId"])


def _budget(r: dict[str, Any]) -> str:
    if str(r.get("jobType") or "").upper() == "FIXED":
        amount = r.get("budgetAmount")
        if amount is None:
            return "fixed-unknown"
        return "fixed-<200" if amount < 200 else "fixed-200-999" if amount < 1000 else "fixed-1000+"
    top = r.get("hourlyBudgetMax")
    if top is None:
        return "hourly-unstated"
    return "hourly-<60" if top < 60 else "hourly-60-99" if top < 100 else "hourly-100+"


def _client(r: dict[str, Any]) -> str:
    spent, verified = r.get("clientTotalSpent") or 0, r.get("clientPaymentVerified")
    rated = (r.get("clientReviewCount") or 0) > 0 and (r.get("clientRating") or 0) >= 4.5
    if verified and spent >= 1000 and rated:
        return "established"
    if not spent:
        return "new"
    return "mixed"


def _outcome(row: dict[str, Any]) -> str:
    if row.get("submitted") or row.get("delivered") or row.get("requested"):
        return "applied"
    status = row.get("status") or ""
    if status in ("prefiltered", "skipped_repost", "skipped_stale", "below_threshold"):
        rule = str(row.get("reason") or status).split(":", 1)[0]
        return f"rejected-{rule}"
    if row.get("offered"):
        return "offered-ignored"
    return f"other-{status}"


def _theme(title: str) -> str:
    text = title.lower()
    return next((code for code, pattern in _THEMES if re.search(pattern, text)), "other")


def _norm_title(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", title.lower()).strip()


def known_job_ids(root: Path = DATASETS_DIR) -> set[str]:
    """Job ids already used by any dataset fixture, so a new sample never repeats one."""
    ids = set()
    for fixture in root.glob("fixtures/**/*.json"):
        try:
            job_id = json.loads(fixture.read_text()).get("jobId")
        except (json.JSONDecodeError, AttributeError):
            continue
        if job_id:
            ids.add(str(job_id))
    return ids


def candidates(rows: Iterable[dict[str, Any]], exclude_ids: set[str]) -> list[Candidate]:
    out, titles = [], set()
    for row in rows:
        r = row.get("record") or {}
        job_id, title = str(r.get("jobId") or ""), str(r.get("title") or "")
        if not job_id or job_id in exclude_ids or not (r.get("description") or r.get("descriptionMarkdown")):
            continue
        key = _norm_title(title)
        if not key or key in titles:
            continue
        titles.add(key)
        searches = row.get("searches") or []
        strata = {
            "search": searches[0] if searches else "unknown",
            "outcome": _outcome(row),
            "budget": _budget(r),
            "client": _client(r),
            "theme": _theme(title),
        }
        meta = {
            "title": title,
            "source": "history",
            **{f"{k}": v for k, v in strata.items()},
            "searches": searches,
            "status": row.get("status"),
            "reason": row.get("reason"),
            "applied": strata["outcome"] == "applied",
        }
        out.append(Candidate(r, strata, meta))
    return out


def pick(pool: list[Candidate], size: int, seed: int) -> list[Candidate]:
    """Applied jobs first (at most a quarter), then greedily the job that adds the most diversity:
    the sum over dimensions of 1 / (1 + times its value was already picked). Deterministic per seed."""
    rng = random.Random(seed)
    order = pool[:]
    rng.shuffle(order)
    counts: dict[str, Counter[str]] = {d: Counter() for d in DIMENSIONS}
    chosen: list[Candidate] = []

    def take(c: Candidate) -> None:
        chosen.append(c)
        order.remove(c)
        for d in DIMENSIONS:
            counts[d][c.strata[d]] += 1

    for c in [c for c in order if c.strata["outcome"] == "applied"][: max(1, size // 4)]:
        take(c)
    while order and len(chosen) < size:
        take(max(order, key=lambda c: sum(1 / (1 + counts[d][c.strata[d]]) for d in DIMENSIONS)))
    return chosen


def _slug(title: str) -> str:
    words = _norm_title(title).split()[:6]
    return "-".join(words) or "job"


def sample(
    history: Path, dataset: Path, *, size: int = 30, seed: int = 2027, prefix: str = "h"
) -> tuple[list[str], dict[str, Counter]]:
    """20-40 jobs make a labelled set; up to 100 a screening pool to pick edge cases from."""
    if not 20 <= size <= 100:
        raise EvalError("a historical dataset holds 20-100 jobs")
    if dataset.exists():
        raise EvalError(f"{rel(dataset)} exists: labels refer to its cases, so write a new dataset file instead")
    # split("\n"), not splitlines(): job text may hold U+2028, which is legal inside a JSON string.
    rows = [json.loads(line) for line in history.read_text().split("\n") if line.strip()]
    pool = candidates(rows, known_job_ids())
    if len(pool) < size:
        raise EvalError(f"only {len(pool)} usable jobs in {rel(history)}; need {size}")
    chosen = pick(pool, size, seed)
    dataset_id = re.sub(r"[^a-z0-9-]+", "-", dataset.stem.lower())
    dataset.parent.mkdir(parents=True, exist_ok=True)
    dataset.write_text(
        f"# Screener historical evaluation: {size} jobs sampled from production Postgres ({history.name}),\n"
        f"# stratified by {', '.join(DIMENSIONS)} (seed {seed}). Labels: evals/labels/{dataset_id}.yaml.\n"
        f"# metadata.outcome is what happened in production: context, never a label.\n"
        + yaml.safe_dump(
            {
                "dataset": {
                    "id": dataset_id,
                    "version": 1,
                    "split": "tuning",
                    "description": f"{size} historical jobs for screener calibration, sampled with seed {seed}.",
                },
                "cases": [],
            },
            sort_keys=False,
        )
    )
    cases = {
        c.job_id: {"id": f"{prefix}{i:0{max(2, len(str(size)))}d}-{_slug(c.meta['title'])}", "metadata": c.meta}
        for i, c in enumerate(chosen, 1)
    }
    added = add_records(dataset, [c.record for c in chosen], dataset.parent / "fixtures" / dataset_id, cases)
    spread = {d: Counter(c.strata[d] for c in chosen) for d in DIMENSIONS}
    return added, spread


# --- labels ------------------------------------------------------------------------------


def labels_path(dataset_id: str) -> Path:
    return LABELS_DIR / f"{dataset_id}.yaml"


def load_labels(dataset_id: str, path: Path | None = None) -> dict[str, dict[str, Any]]:
    path = path or labels_path(dataset_id)
    if not path.is_file():
        return {}
    raw = yaml.safe_load(path.read_text()) or {}
    return dict(raw.get("labels") or {})


def save_labels(
    cases: list[dict[str, Any]], dataset_id: str, eval_id: str, *, overwrite: bool = False, path: Path | None = None
) -> tuple[list[str], list[str]]:
    """Reviewed screener outputs → labels. Returns (written, skipped) case ids. A label already in the
    file is kept unless ``overwrite``: a hand correction must not be lost to a later review."""
    path = path or labels_path(dataset_id)
    labels = load_labels(dataset_id, path)
    written, skipped = [], []
    for c in cases:
        r = c["review"]
        if r.get("operator_score") is None or (c["case_id"] in labels and not overwrite):
            skipped.append(c["case_id"])
            continue
        labels[c["case_id"]] = {
            "score": r["operator_score"],
            "specialization": r.get("operator_specialization"),
            "note": r.get("comment"),
            "from_eval": eval_id,
            "verdict": r["verdict"],
            "labeled_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        written.append(c["case_id"])
    path.parent.mkdir(parents=True, exist_ok=True)
    header = (
        f"# Human-reviewed screener labels for dataset {dataset_id}: the ground truth for `evals metrics`.\n"
        "# Written by `evals label`; edit a score or specialization by hand to correct it.\n"
    )
    body = yaml.safe_dump({"dataset": dataset_id, "labels": labels}, sort_keys=True, allow_unicode=True)
    path.write_text(header + body)
    return written, skipped


# --- metrics -----------------------------------------------------------------------------


def score_metrics(pairs: list[tuple[int, int]], thresholds: Iterable[int] = range(1, 6)) -> dict[str, Any]:
    """(agent score, human score) pairs → agreement and, per threshold t, the confusion of score >= t."""
    n = len(pairs)
    out: dict[str, Any] = {
        "n": n,
        "exact": sum(a == h for a, h in pairs) / n if n else None,
        "within_1": sum(abs(a - h) <= 1 for a, h in pairs) / n if n else None,
        "mae": sum(abs(a - h) for a, h in pairs) / n if n else None,
        "bias": sum(a - h for a, h in pairs) / n if n else None,  # > 0: the screener rates higher
        "thresholds": {},
    }
    for t in thresholds:
        tp = sum(a >= t and h >= t for a, h in pairs)
        fp = sum(a >= t and h < t for a, h in pairs)
        fn = sum(a < t and h >= t for a, h in pairs)
        tn = n - tp - fp - fn
        out["thresholds"][t] = {
            "tp": tp,
            "fp": fp,
            "fn": fn,
            "tn": tn,
            "precision": tp / (tp + fp) if tp + fp else None,
            "recall": tp / (tp + fn) if tp + fn else None,
        }
    return out


def class_accuracy(pairs: list[tuple[str | None, str | None]]) -> tuple[float | None, int]:
    labeled = [(a, h) for a, h in pairs if h]
    if not labeled:
        return None, 0
    return sum(a == h for a, h in labeled) / len(labeled), len(labeled)


def _pct(value: float | None) -> str:
    return "-" if value is None else f"{value:.0%}"


def _num(value: float | None, fmt: str) -> str:
    return "-" if value is None else format(value, fmt)


def metrics_lines(
    evals: list[tuple[str, dict[str, Any], list[dict[str, Any]]]], labels: dict[str, Any], threshold: int
) -> list[str]:
    """Report for one or more evals (label, experiment, cases) on the same labels, side by side."""
    lines: list[str] = []
    for name, exp, cases in evals:
        scored = [c for c in cases if c["case_id"] in labels and c["output"].get("score") is not None]
        pairs = [(c["output"]["score"], int(labels[c["case_id"]]["score"])) for c in scored]
        m = score_metrics(pairs)
        acc, n_class = class_accuracy(
            [(c["output"].get("specialization"), labels[c["case_id"]].get("specialization")) for c in scored]
        )
        unlabeled = sorted({c["case_id"] for c in cases} - set(labels))
        lines += [
            f"{name}: {exp['prompt']['path']}@{exp['prompt']['sha']}"
            f" on {exp['dataset']['id']}@{exp['dataset']['version']}",
            f"  labeled outputs {m['n']} (unlabeled cases {len(unlabeled)}, unrated outputs"
            f" {sum(1 for c in cases if c['output'].get('score') is None)})",
            f"  agreement: exact {_pct(m['exact'])}, within 1 {_pct(m['within_1'])}, MAE"
            f" {_num(m['mae'], '.2f')}, bias {_num(m['bias'], '+.2f')}"
            f"; specialization accuracy {_pct(acc)} of {n_class}",
            f"  {'threshold':<10} {'TP':>3} {'FP':>3} {'FN':>3} {'TN':>3}  precision  recall",
        ]
        for t, row in m["thresholds"].items():
            mark = "  <- publish threshold" if t == threshold else ""
            lines.append(
                f"  score >= {t:<2} {row['tp']:>3} {row['fp']:>3} {row['fn']:>3} {row['tn']:>3}"
                f"  {_pct(row['precision']):>9}  {_pct(row['recall']):>6}{mark}"
            )
        fns = [c for c in scored if labels[c["case_id"]]["score"] >= threshold > c["output"]["score"]]
        fps = [c for c in scored if c["output"]["score"] >= threshold > labels[c["case_id"]]["score"]]
        for title, group in (("false negatives (missed: fix these first)", fns), ("false positives", fps)):
            lines.append(f"  {title} at {threshold}: {len(group)}")
            for c in group:
                lines.append(
                    f"    {c['case_id']}: agent {c['output']['score']} vs yours {labels[c['case_id']]['score']}"
                    f" — {c['output'].get('reason') or ''}"
                )
        lines.append("")
    return lines
