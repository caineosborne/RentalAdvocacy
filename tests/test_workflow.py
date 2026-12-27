import json
from pathlib import Path

import pytest

from app.legislation import DATA, INSTRUMENTS, load_corpus, parse_instrument
from app.model import CONTEXT_WINDOW, OUTPUT_BUDGET, REQUEST_OVERHEAD, input_tokens
from app.workflow import (
    SELECT, Decision, Interpretation, Review, Row, Selection, SelectionItem, Span,
    answer_question, retrieve_sections, validate_evidence,
)

CASES = json.loads(Path(__file__).with_name("cases.json").read_text())


@pytest.fixture(scope="module")
def corpus():
    return load_corpus()


@pytest.mark.parametrize("instrument,count,schedules", [
    ("act-2008-073", 742, 2),
    ("sl-2025-0089", 395, 8),
])
def test_processed_data_reproduces_source(instrument, count, schedules):
    assert instrument in INSTRUMENTS
    processed = json.loads((DATA / "processed" / f"{instrument}.json").read_text())
    raw = (DATA / "raw" / f"{instrument}.html").read_bytes()
    assert processed == parse_instrument(raw, instrument, processed["retrieved_on"])
    records = processed["records"]
    assert sum(record["kind"] == "section" for record in records.values()) == count
    assert all(f"sch.{number}" in records for number in range(1, schedules + 1))
    assert records[f"sch.{schedules}"]["definitions"]
    assert records["sec.2"]["url"].endswith("#sec.2")


def test_source_structure(corpus):
    rent = corpus["act-2008-073:sec.91"]
    assert any("Rent" in item for item in rent["hierarchy"])
    assert rent["lines"][1].startswith("(a)")
    assert rent["line_depths"][1] > rent["line_depths"][0]
    assert any(record["tables"] for record in corpus.values())
    assert corpus["sl-2025-0089:sec.32"]["images"][0]["label"] == "Formula"


@pytest.mark.parametrize("case", CASES, ids=[case["topic"] for case in CASES])
def test_case_with_scripted_model(corpus, case):
    """Check retrieval and claim wiring against human-authored expectations."""
    stages = []
    def ask(schema, instructions, payload):
        stages.append(schema)
        if schema is Selection:
            for identifier in case["required"]:
                assert identifier in payload
            if case is CASES[0]:
                assert input_tokens(schema, SELECT, payload) + OUTPUT_BUDGET + REQUEST_OVERHEAD < CONTEXT_WINDOW
            return Selection(provisions=[
                SelectionItem(provision_id=identifier, reason=corpus[identifier]["heading"])
                for identifier in case["required"]
            ])
        if schema is Interpretation:
            assert {item["id"] for item in json.loads(payload)["provisions"]} == set(case["required"])
            spans = []
            for identifier, first, last, expected in case["evidence"]:
                assert expected in " ".join(corpus[identifier]["lines"][first - 1:last])
                spans.append(Span(provision_id=identifier, first_line=first, last_line=last))
            kind = "answer" if case["outcome"] == "answered" else "missing"
            return Interpretation(outcome=case["outcome"], rows=[
                Row(kind=kind, statement=case["claim"], evidence=spans)
            ])
        assert schema is Review
        review_input = json.loads(payload)
        return Review(outcome=case["outcome"], decisions=[
            Decision(key=key, approved=True)
            for key in [*review_input["rows"], *review_input["relevance_reasons"]]
        ])

    result = answer_question(case["question"], corpus, ask)
    assert [section["id"] for section in result["sections"]] == case["required"]
    assert result["outcome"] == case["outcome"]
    assert stages == ([Selection, Interpretation, Review] if case["required"] else [Selection])
    if case["evidence"]:
        assert result["rows"][0]["statement"] == case["claim"]
        for citation, (identifier, first, last, _) in zip(result["rows"][0]["evidence"], case["evidence"], strict=True):
            assert citation["text"] == "\n".join(corpus[identifier]["lines"][first - 1:last])


def test_unknown_sections_and_invalid_evidence_are_dropped(corpus):
    existing = "act-2008-073:sec.93"
    selection = Selection(provisions=[
        SelectionItem(provision_id=key, reason="Rent increases") for key in [existing, "fake", existing]
    ])
    retrieved = retrieve_sections(selection, corpus)
    assert list(retrieved) == [existing]
    draft = Interpretation(outcome="answered", rows=[
        Row(kind="answer", statement="Uncited claim", evidence=[]),
        Row(kind="answer", statement="Bad line", evidence=[
            Span(provision_id=existing, first_line=0, last_line=1)
        ]),
        Row(kind="guidance", statement="Citation not retrieved", evidence=[
            Span(provision_id="act-2008-073:sec.91", first_line=1, last_line=1)
        ]),
    ])
    assert validate_evidence(draft, retrieved) == {}


def test_review_rejects_conclusion_even_with_real_citation(corpus):
    identifier = "act-2008-073:sec.93"
    selection = Selection(provisions=[SelectionItem(provision_id=identifier, reason="Timing of rent")])
    draft = Interpretation(outcome="answered", rows=[
        Row(kind="answer", statement="Rent can increase weekly.", evidence=[
            Span(provision_id=identifier, first_line=1, last_line=1)
        ]),
        Row(kind="guidance", statement="Pay the increase immediately.", evidence=[
            Span(provision_id=identifier, first_line=1, last_line=1)
        ]),
    ])
    review = Review(outcome="insufficient", decisions=[
        Decision(key="row:0", approved=False),
        Decision(key="row:1", approved=True),
        Decision(key="row:1", approved=True),
    ])
    script = {Selection: selection, Interpretation: draft, Review: review}
    result = answer_question("Can rent increase weekly?", corpus, lambda schema, *_: script[schema])
    assert result["outcome"] == "insufficient"
    assert result["rows"] == []
    assert len(result["sections"]) == 1
