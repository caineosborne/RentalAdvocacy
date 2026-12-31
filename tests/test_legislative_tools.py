import json
from pathlib import Path
from types import SimpleNamespace

from openai.types.responses import ResponseReasoningItem
from openai.types.responses.parsed_response import ParsedResponseFunctionToolCall

from app import model
from app.legislation import load_corpus
from app.legislative_tools import LegislativeLookup, RetrievalStage, ToolLimits
from app.references import load_reference_index
from app.retrieval import retrieval_units
from app.workflow import Correction, Decision, Interpretation, Review, Row, Selection, SelectionItem, Span, answer_question

ACT = "act-2008-073:"


def lookup_for(question, limits=ToolLimits()):
    corpus = load_corpus()
    return LegislativeLookup(question, retrieval_units(corpus), load_reference_index(corpus), limits)


def test_stages_retrieve_independently_and_validate_only_read_evidence():
    lookup = lookup_for("How much notice is required for a routine inspection?")
    rule, grounds, timing = (ACT + f"sec.{section}" for section in (193, 192, 195))
    definition = ACT + "sch.2-def.longtenancymoveabledwelling"

    def ask(schema, instructions, payload, *, retrieval_stage=None):
        if schema is Selection:
            return Selection(provisions=[SelectionItem(provision_id=rule, reason="Notice of entry")])
        context = json.loads(payload)
        supplied = {record["id"] for record in context["provisions"]}
        if schema is Interpretation:
            assert supplied == {rule, grounds}
            references = json.loads(retrieval_stage.invoke("get_references", {
                "provision_id": grounds, "direction": "reverse",
            }))
            assert ACT + "sec.196" in {lead["id"] for lead in references["references"]}
            assert timing not in retrieval_stage.available
            result = json.loads(retrieval_stage.invoke("get_definition", {
                "provision_id": rule, "term": "Long Tenancy (moveable dwelling)",
            }))
            assert result["provisions"][0]["id"] == definition
            assert result["provisions"][0]["authority"] == "legislation"
            assert result["provisions"][1]["id"] == ACT + "sec.51"
            return Interpretation(outcome="answered", rows=[
                Row(kind="answer", statement="Notice is required.",
                    evidence=[Span(provision_id=rule, first_line=1, last_line=3)]),
                Row(kind="condition", statement="Entry must be at a reasonable time.",
                    evidence=[Span(provision_id=timing, first_line=1, last_line=3)]),
            ])
        assert supplied == {rule, grounds}
        assert [*context["rows"]] == ["row:0"]
        result = json.loads(retrieval_stage.invoke("get_provision", {"provision_id": timing}))
        assert result["provisions"][0]["id"] == timing
        return Review(outcome="answered", decisions=[Decision(key="row:0", approved=True)])

    result = answer_question("What notice is required?", {rule: lookup.units[rule]}, ask, lookup=lookup)
    assert result["initial_ids"] == [rule]
    assert [item["id"] for item in result["sections"]] == [rule, grounds, definition, ACT + "sec.51", timing]
    assert [item["stage"] for item in result["tool_calls"]] == ["Interpretation", "Interpretation", "Review"]
    assert [item["provision_id"] for item in result["rows"][0]["evidence"]] == [rule]
    assert not result["diagnostics"]["correction_applied"]


def test_review_evidence_can_correct_the_draft_once_with_fresh_validation():
    question = "Can the agent require me to leave in two weeks because the owner is selling?"
    lookup = lookup_for(question)
    sale = ACT + "sec.286"
    table = ACT + "sch.1-pt.1-div.1"
    pinpoint = Span(provision_id=table, first_line=13, last_line=14)
    request = Correction(issue="The sale notice table answers the missing timing question.", evidence=[pinpoint])
    stages = []

    def ask(schema, instructions, payload, *, retrieval_stage=None, stage_label=None):
        stages.append(stage_label or schema.__name__)
        if schema is Selection:
            return Selection(provisions=[SelectionItem(provision_id=sale, reason="Notice to leave on sale")])
        data = json.loads(payload)
        if stage_label == "Revised interpretation":
            assert retrieval_stage is None
            assert {item["id"] for item in data["provisions"]} == {sale, table}
            assert data["correction"]["evidence"] == [pinpoint.model_dump()]
            return Interpretation(outcome="answered", rows=[
                Row(kind="answer", statement="The sale notice has a two-month minimum and cannot end a fixed term early.",
                    evidence=[pinpoint]),
                Row(kind="guidance", statement="Unsupported revised guidance.",
                    evidence=[Span(provision_id=table, first_line=99, last_line=100)]),
            ])
        if stage_label == "Final review":
            assert retrieval_stage is None
            assert list(data["rows"]) == ["row:0"]
            assert data["rows"]["row:0"]["evidence"][0]["citation_label"] == "Act sch 1 pt 1 div 1"
            return Review(outcome="answered", decisions=[Decision(key="row:0", approved=True)], correction=request)
        if schema is Interpretation:
            return Interpretation(outcome="partial", rows=[Row(kind="limitation", statement="Timing is unresolved.", evidence=[])])
        retrieval_stage.invoke("get_provision", {"provision_id": table})
        return Review(outcome="partial", decisions=[Decision(key="row:0", approved=True)], correction=request)

    trace = {}
    result = answer_question(question, {sale: lookup.units[sale]}, ask, lookup=lookup, trace=trace)
    assert stages == ["Selection", "Interpretation", "Review", "Revised interpretation", "Final review"]
    assert result["outcome"] == "answered" and result["diagnostics"]["correction_applied"]
    assert len(result["rows"]) == 1 and result["rows"][0]["evidence"][0]["provision_id"] == table
    assert trace["correction"]["claims"][1]["validated"] is None


def test_correction_rejects_evidence_already_read_or_outside_retrieved_lines():
    from app.workflow import correction_sources

    table = ACT + "sch.1-pt.1-div.1"
    record = lookup_for("Notice to leave").units[table]
    for draft_sources, added, span in (
        ({table: record}, {table: record}, Span(provision_id=table, first_line=13, last_line=14)),
        ({}, {table: record}, Span(provision_id=table, first_line=99, last_line=100)),
        ({}, {}, Span(provision_id=table, first_line=13, last_line=14)),
    ):
        assert not correction_sources(Correction(issue="Timing gap", evidence=[span]), draft_sources, added)


def test_limits_are_applied_before_returning_any_required_parts_of_a_provision():
    lookup = lookup_for("Can the agent enter?", ToolLimits(max_provisions=1, max_calls=2))
    stage = RetrievalStage(lookup, "Interpretation", {})
    blocked = json.loads(stage.invoke("get_provision", {"provision_id": ACT + "sec.193"}))
    assert blocked == {"status": "context_limit", "coverage": "unsuccessful"}
    assert not stage.available
    result = json.loads(stage.invoke("get_provision", {"provision_id": ACT + "sec.192"}))
    assert len(result["provisions"]) == 1
    assert json.loads(stage.invoke("get_provision", {"provision_id": ACT + "sec.192"})) == {
        "status": "tool_limit", "coverage": "unsuccessful",
    }
    review = RetrievalStage(lookup, "Review", stage.available)
    repeated = json.loads(review.invoke("get_provision", {"provision_id": ACT + "sec.192"}))
    assert repeated["already_available"] == [ACT + "sec.192"]
    assert not repeated["provisions"]


def test_sale_notice_schedule_fits_after_sections_missed_by_rag():
    question = json.loads(Path(__file__).with_name("cases_base.json").read_text())[13]
    sale, ending, notice = (ACT + f"sec.{section}" for section in (286, 277, 326))
    schedule = ACT + "sch.1"
    table = schedule + "-pt.1-div.1"
    lookup = lookup_for(question)
    stage = RetrievalStage(lookup, "Interpretation", {})
    reverse = json.loads(stage.invoke("get_references", {"provision_id": sale, "direction": "reverse"}))
    assert any(lead["id"] == table and lead["line"] == 13 for lead in reverse["references"])

    def ask(schema, instructions, payload, *, retrieval_stage=None):
        if schema is Selection:
            return Selection(provisions=[SelectionItem(provision_id=sale, reason="Notice to leave on sale")])
        if schema is Interpretation:
            for key in (notice, ending):
                result = json.loads(retrieval_stage.invoke("get_provision", {"provision_id": key}))
                assert result["coverage"] == "complete"
                provision, = result["provisions"]
                assert list(provision["lines"].values()) == lookup.units[key]["lines"]

            result = json.loads(retrieval_stage.invoke("get_provision", {"provision_id": schedule}))
            assert (result["status"], result["coverage"], result["remaining_count"]) == ("partial", "partial", 5)
            provision, = result["provisions"]
            assert provision["id"] == table
            assert provision["tables"][0][6] == [13, 14]
            assert "sale contract (s 286)" in provision["lines"]["13"]
            assert "2 months" in provision["lines"]["14"]
            assert "not before the end of a fixed term agreement" in provision["lines"]["14"]
            assert retrieval_stage.tokens <= lookup.limits.max_tokens
            assert len(retrieval_stage.added) == 3
            return Interpretation(outcome="answered", rows=[
                Row(kind="answer", statement="A sale notice cannot require you to leave in two weeks. "
                    "It must allow at least two months after notice is given and, if your lease is fixed-term, "
                    "cannot require you to leave before the term ends.", evidence=[
                        Span(provision_id=notice, first_line=14, last_line=14),
                        Span(provision_id=table, first_line=13, last_line=14),
                    ]),
            ])

        context = json.loads(payload)
        assert table in {item["id"] for item in context["provisions"]}
        assert context["rows"]["row:0"]["evidence"][1]["citation_label"] == "Act sch 1 pt 1 div 1"
        return Review(outcome="answered", decisions=[Decision(key="row:0", approved=True)])

    result = answer_question(question, {sale: lookup.units[sale]}, ask, lookup=lookup)
    assert result["outcome"] == "answered"
    assert "cannot require you to leave before the term ends" in result["rows"][0]["statement"]
    assert result["tool_calls"][-1]["coverage"] == "partial"


def test_container_coverage_and_empty_headings_under_existing_limits():
    lookup = lookup_for("What is the scope of the Act?")
    part = ACT + "ch.1-pt.2"
    assert part not in lookup.units
    stage = RetrievalStage(lookup, "Review", {})
    complete = json.loads(stage.invoke("get_provision", {"provision_id": part}))
    assert complete["status"] == "ok" and complete["coverage"] == "complete"
    assert complete["remaining_count"] == 0
    assert [item["id"] for item in complete["provisions"]] == [ACT + "sec.5"]

    lookup = lookup_for("How much notice to leave is needed?", ToolLimits(max_provisions=0))
    stage = RetrievalStage(lookup, "Review", {})
    result = json.loads(stage.invoke("get_provision", {"provision_id": ACT + "sch.1-pt.1"}))
    assert result["status"] == "context_limit" and result["coverage"] == "unsuccessful"
    assert result["remaining_count"] == 3
    assert ACT + "sch.1-pt.1-div.1" in {lead["id"] for lead in result["remaining_provisions"]}
    assert not result["provisions"] and not stage.available


def test_model_replays_tool_calls_without_storing_the_response(monkeypatch):
    lookup = lookup_for("What notice is required?", ToolLimits(max_rounds=1))
    stage = RetrievalStage(lookup, "Interpretation", {})
    requests = []
    result = Interpretation(outcome="insufficient", rows=[])

    def parse(**kwargs):
        requests.append(kwargs)
        if len(requests) == 1:
            return SimpleNamespace(status="completed", output_parsed=None, output=[
                ResponseReasoningItem(id="rs_1", type="reasoning", summary=[], encrypted_content="ciphertext"),
                ParsedResponseFunctionToolCall(
                    name="get_provision", type="function_call", call_id="call_1",
                    arguments='{"provision_id":"act-2008-073:sec.192"}',
                    parsed_arguments={"provision_id": ACT + "sec.192"},
                ),
            ])
        return SimpleNamespace(status="completed", output_parsed=result, output=[])

    monkeypatch.setattr(model, "configured_client", lambda: SimpleNamespace(responses=SimpleNamespace(parse=parse)))
    measurements = []
    ask = model.configured_model(measurements)
    assert ask(Interpretation, "Read the evidence.", "Case", retrieval_stage=stage) == result
    assert [item["tool_choice"] for item in requests] == ["auto", "none"]
    assert all(not item["store"] for item in requests)
    _, reasoning, call, output = requests[1]["input"]
    assert reasoning["encrypted_content"] == "ciphertext"
    assert "parsed_arguments" not in call
    assert output["call_id"] == "call_1"
    assert json.loads(output["output"])["provisions"][0]["id"] == ACT + "sec.192"
    assert [event["stage"] for event in measurements] == ["Interpretation", "Interpretation"]
