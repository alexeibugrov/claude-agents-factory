"""Portfolio case studies: the committed set loads, routing follows the index, the writer's text is trimmed."""

from pathlib import Path

import pytest

from agent import render
from agent.cases import CaseStudies, CaseStudyError, load, writer_text
from agent.config import AgentConfig
from agent.tools import SPECIALIZATIONS

CASE = """---
case_id: X-01
stage: design_only
matches: [one, two]
writer_use: "I designed X."
writer_limits: "Never claim Y."
---

# Title

Body text.

![diagram](diagram.png)

<details>
<summary>Mermaid</summary>

flowchart

</details>

[Editable diagram](diagram.svg) · [Ref](https://example.com)
"""


def test_the_committed_index_routes_every_specialization_to_existing_cases():
    cfg = AgentConfig.load()
    assert set(cfg.case_studies.routes) == set(SPECIALIZATIONS)
    for spec in SPECIALIZATIONS:
        for case_id, text in cfg.case_studies.for_specialization(spec):
            assert text.startswith(f"case_id: {case_id}\n")
            assert "writer_limits:" in text
            assert "```mermaid" not in text and "diagram.png" not in text


def test_writer_text_keeps_the_writers_fields_and_drops_the_assets():
    text = writer_text(CASE)
    assert text.startswith(
        "case_id: X-01\nstage: design_only\nwriter_use: I designed X.\nwriter_limits: Never claim Y."
    )
    assert "matches" not in text
    assert "# Title\n\nBody text." in text
    assert "diagram" not in text and "Mermaid" not in text and "example.com" not in text


def _write_index(tmp_path: Path, body: str) -> Path:
    (tmp_path / "X-01").mkdir()
    (tmp_path / "X-01" / "case.md").write_text(CASE)
    index = tmp_path / "index.yaml"
    index.write_text(body)
    return index


def test_routing_returns_only_the_listed_cases(tmp_path):
    cases = load(_write_index(tmp_path, "specializations:\n  S6: [X-01]\n  S5: []\n"))
    assert [c for c, _ in cases.for_specialization("S6")] == ["X-01"]
    assert cases.for_specialization("S5") == []
    assert cases.for_specialization("S1") == []
    assert cases.for_specialization(None) == []


@pytest.mark.parametrize(
    "body, message",
    [
        ("specializations:\n  S9: [X-01]\n", "unknown specializations"),
        ("specializations:\n  S6: [X-02]\n", "X-02"),
    ],
)
def test_a_bad_index_fails_at_load(tmp_path, body, message):
    with pytest.raises(CaseStudyError, match=message):
        load(_write_index(tmp_path, body))


def test_writer_prompt_carries_the_cases_after_the_job():
    job = {"title": "T", "description": "D"}
    prompt = render.writer_prompt(job, case_studies=[("X-01", "case text")])
    assert prompt.index("</job>") < prompt.index(
        '<case_studies>\n<case id="X-01">\ncase text\n</case>\n</case_studies>'
    )
    assert "<case_studies>" not in render.writer_prompt(job, case_studies=[])
    assert CaseStudies().for_specialization("S1") == []


def test_the_writer_sees_who_each_committed_case_was_for():
    for text in AgentConfig.load().case_studies.texts.values():
        assert "\nclient: a German company\n" in text and "stage: design_only" not in text
