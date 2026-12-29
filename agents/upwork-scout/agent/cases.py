"""The operator's portfolio case studies, routed to the writer by the screener's specialization.

The writer gets each case.md without its diagram, Mermaid block and reference links, which only cost tokens.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from agent.tools import SPECIALIZATIONS

# Front-matter fields the writer reads; ``matches`` is a routing aid for people, not for the writer.
WRITER_FIELDS = (
    "case_id",
    "stage",
    "client",
    "role",
    "provider",
    "writer_use",
    "writer_limits",
)

_FRONT_MATTER = re.compile(r"\A---\n(.*?)\n---\n", re.DOTALL)
_DETAILS = re.compile(r"<details>.*?</details>\s*", re.DOTALL)
_IMAGE = re.compile(r"^!\[[^\]]*\]\([^)]*\)\s*$", re.MULTILINE)
_LINKS_LINE = re.compile(r"^.*\[Editable diagram\]\(.*$", re.MULTILINE)  # its position varies


class CaseStudyError(RuntimeError):
    """An index entry without its case, an unknown specialization, or a case file that won't parse."""


@dataclass(frozen=True)
class CaseStudies:
    texts: dict[str, str] = field(default_factory=dict)  # case id -> the writer's text
    routes: dict[str, tuple[str, ...]] = field(default_factory=dict)  # specialization -> case ids

    def for_specialization(self, specialization: str | None) -> list[tuple[str, str]]:
        """``(case id, text)`` for the job's specialization, in index order; none when unscreened."""
        return [(case_id, self.texts[case_id]) for case_id in self.routes.get(specialization or "", ())]


def writer_text(markdown: str, source: str = "case") -> str:
    """One case.md as the writer reads it: the writer's front-matter fields, then the trimmed body."""
    match = _FRONT_MATTER.match(markdown)
    if not match:
        raise CaseStudyError(f"{source}: no YAML front matter")
    try:
        meta = yaml.safe_load(match.group(1)) or {}
    except yaml.YAMLError as exc:
        raise CaseStudyError(f"{source}: front matter is not valid YAML: {exc}") from exc
    body = markdown[match.end() :]
    for pattern in (_DETAILS, _IMAGE, _LINKS_LINE):
        body = pattern.sub("", body)
    body = re.sub(r"\n{3,}", "\n\n", body).strip()
    head = "\n".join(f"{key}: {meta[key]}" for key in WRITER_FIELDS if meta.get(key))
    return f"{head}\n\n{body}"


def load(index_path: Path) -> CaseStudies:
    if not index_path.is_file():
        raise CaseStudyError(f"case-study index not found: {index_path}")
    raw: dict[str, Any] = yaml.safe_load(index_path.read_text(encoding="utf-8")) or {}
    routes_raw = raw.get("specializations") or {}
    unknown = set(routes_raw) - set(SPECIALIZATIONS)
    if unknown:
        raise CaseStudyError(f"{index_path}: unknown specializations {sorted(unknown)}")
    routes: dict[str, tuple[str, ...]] = {}
    texts: dict[str, str] = {}
    for spec, ids in routes_raw.items():
        routes[spec] = tuple(str(i) for i in ids or [])
        for case_id in routes[spec]:
            if case_id in texts:
                continue
            case_file = index_path.parent / case_id / "case.md"
            if not case_file.is_file():
                raise CaseStudyError(f"{index_path}: {spec} names {case_id}, but {case_file} does not exist")
            texts[case_id] = writer_text(case_file.read_text(encoding="utf-8"), str(case_file))
    return CaseStudies(texts=texts, routes=routes)
