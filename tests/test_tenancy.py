from datetime import UTC, datetime

import pytest

from app import tenancy
from app.legislation import load_corpus
from app.workflow import (
    Decision, Interpretation, Review, Row, Selection, SelectionItem, Span, answer_question,
)


def test_not_sure_does_not_apply_a_default():
    details = tenancy.Question(
        question="Can my rent increase next month?",
        accommodation_type="not_sure",
        agreement_type="not_sure",
    ).case_details()

    assert details["unknown_on_form"]["accommodation_type"] == "user selected Not sure"
    assert details["unknown_on_form"]["agreement_type"] == "user selected Not sure"
    assert "accommodation_type" not in details["defaults"]
    assert "agreement_type" not in details["defaults"]


def test_signing_and_commencement_are_distinct_and_conflicting_dates_are_flagged():
    form = tenancy.Question(
        question="How much will I owe if I leave early?",
        agreement_signed="2026-08-10",
        agreement_start="2026-09-01",
        agreement_end="2026-08-31",
        event_date="2026-10-01",
    )
    details = form.case_details()
    assert details["user_supplied"]["agreement_signed"] == "2026-08-10"
    assert details["user_supplied"]["agreement_start"] == "2026-09-01"
    assert details["user_supplied"]["agreement_end"] == "2026-08-31"
    assert details["form_conflicts"]
    assert "event_date" not in details["defaults"]


def test_queensland_date_uses_local_day_boundary(monkeypatch):
    class Clock:
        @staticmethod
        def now(zone):
            return datetime(2026, 12, 27, 14, 5, tzinfo=UTC).astimezone(zone)

    monkeypatch.setattr(tenancy, "datetime", Clock)
    assert tenancy.queensland_today().isoformat() == "2026-12-28"


def test_scope_abstention_without_an_extra_model_call():
    identifier = "act-2008-073:sec.93"
    record = load_corpus()[identifier]

    def ask(schema, *_):
        assert schema is Selection
        return Selection(provisions=[], outside_scope=True)

    result = answer_question("Can I deduct my rent on a federal tax return?", {identifier: record}, ask)
    assert result["outcome"] == "outside_scope"
    assert not result["rows"]
    assert result["diagnostics"]["stopped_after"] == "selection"


@pytest.mark.parametrize("review_outcome, expected", [("answered", "answered"), ("insufficient", "partial")])
def test_evidence_review_keeps_supported_interpretation_when_a_separate_claim_fails(review_outcome, expected):
    identifier = "act-2008-073:sec.188"
    record = load_corpus()[identifier]
    index = next(i for i, line in enumerate(record["lines"], 1) if line.startswith("(4)"))
    valid_span = Span(provision_id=identifier, first_line=index, last_line=index)
    selection = Selection(provisions=[SelectionItem(provision_id=identifier, reason="Condition at handover")])
    draft = Interpretation(outcome="answered", rows=[
        Row(kind="answer", basis="supported_interpretation",
            statement="This section sets the condition you need to achieve rather than a cleaning method.",
            evidence=[valid_span]),
        Row(kind="guidance", basis="explicit_requirement", statement="Do not clean anything.",
            evidence=[valid_span]),
    ])
    review = Review(outcome=review_outcome, decisions=[
        Decision(key="row:0", approved=True), Decision(key="row:1", approved=False),
        Decision(key=f"reason:{identifier}", approved=True),
    ])
    outputs = {Selection: selection, Interpretation: draft, Review: review}

    result = answer_question(
        "What does the end-of-tenancy cleaning duty require?",
        {identifier: record}, lambda schema, *_: outputs[schema],
    )

    assert result["outcome"] == expected
    assert len(result["rows"]) == 1
    assert result["rows"][0]["basis"] == "supported_interpretation"
    assert result["rows"][0]["evidence"][0]["citation_label"] == "Act s 188(4)"
    assert result["diagnostics"]["legal_rows_approved"] == 1


def test_current_rule_alone_does_not_raise_historical_abstention_to_partial():
    identifier = "act-2008-073:sec.93"
    record = load_corpus()[identifier]
    responses = {
        Selection: Selection(provisions=[SelectionItem(provision_id=identifier, reason="Current rent rules")]),
        Interpretation: Interpretation(outcome="insufficient", rows=[
            Row(kind="limitation", statement="The relevant historical version is unavailable.", evidence=[]),
            Row(kind="interpretation", basis="explicit_requirement",
                statement="The current rule has a minimum period.", evidence=[
                    Span(provision_id=identifier, first_line=1, last_line=1),
                ]),
        ]),
        Review: Review(outcome="insufficient", decisions=[
            Decision(key="row:0", approved=True),
            Decision(key="row:1", approved=True),
            Decision(key=f"reason:{identifier}", approved=True),
        ]),
    }
    result = answer_question("Was my 2010 rent increase lawful?", {identifier: record}, lambda schema, *_: responses[schema])
    assert result["outcome"] == "insufficient"
    assert not any(row["kind"] == "answer" for row in result["rows"])
