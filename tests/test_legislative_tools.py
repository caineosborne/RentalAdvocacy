import json
from types import SimpleNamespace

from openai.types.responses import ResponseReasoningItem
from openai.types.responses.parsed_response import ParsedResponseFunctionToolCall

from app import model
from app.legislation import load_corpus
from app.legislative_tools import LegislativeLookup, RetrievalStage, ToolLimits
from app.references import load_reference_index
from app.retrieval import retrieval_units
from app.workflow import Decision, Interpretation, Review, Row, Selection, SelectionItem, Span, answer_question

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


def test_limits_are_applied_before_returning_any_required_parts_of_a_provision():
    lookup = lookup_for("Can the agent enter?", ToolLimits(max_provisions=1, max_calls=2))
    stage = RetrievalStage(lookup, "Interpretation", {})
    blocked = json.loads(stage.invoke("get_provision", {"provision_id": ACT + "sec.193"}))
    assert blocked == {"status": "context_limit"}
    assert not stage.available
    result = json.loads(stage.invoke("get_provision", {"provision_id": ACT + "sec.192"}))
    assert len(result["provisions"]) == 1
    assert stage.invoke("get_provision", {"provision_id": ACT + "sec.192"}) == '{"status":"tool_limit"}'
    review = RetrievalStage(lookup, "Review", stage.available)
    repeated = json.loads(review.invoke("get_provision", {"provision_id": ACT + "sec.192"}))
    assert repeated["already_available"] == [ACT + "sec.192"]
    assert not repeated["provisions"]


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
