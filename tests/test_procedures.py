import json

from app.enrichment import EnrichmentSettings, enrich_context
from app.legislation import load_corpus
from app.references import load_reference_index
from app.retrieval import RetrievalSettings, hybrid_search, retrieval_units
from app.workflow import Decision, Interpretation, Review, Row, Selection, SelectionItem, Span, answer_question


ACT = "act-2008-073:sec."


def candidates_for(question, corpus, limit=36):
    units = retrieval_units(corpus)
    return hybrid_search(question, units, None, RetrievalSettings(method="keyword", candidate_count=limit))


def test_procedure_candidates_keep_bond_and_repairs_steps_together():
    corpus = load_corpus()
    bond = candidates_for("The agent wants to deduct cleaning from my bond.", corpus, limit=3)
    repairs = candidates_for("The hot water system stopped working. Can I arrange emergency repairs?", corpus, limit=3)
    assert {ACT + part for part in ("188", "125", "136", "136A", "136AA", "136B", "136E", "402")} <= bond.keys()
    assert {ACT + part for part in ("214", "216", "217", "218", "219", "220")} <= repairs.keys()
    assert bond[ACT + "136A"]["procedure_topic"]
    assert repairs[ACT + "219"]["procedure_topic"]


def test_procedure_lookup_respects_scope_and_avoids_unrelated_questions():
    corpus = load_corpus()
    for question in (
        "What is the maximum bond?",
        "Can I switch from a fixed-term agreement?",
        "How much do I pay for hot water?",
        "My rooming accommodation needs emergency repairs. What should I do?",
    ):
        assert not any(record["procedure_topic"] for record in candidates_for(question, corpus).values())
    rooming = candidates_for("Can they keep my bond? Accommodation type: rooming accommodation", corpus)
    assert rooming[ACT + "253"]["procedure_topic"]
    assert not rooming.get(ACT + "188", {}).get("procedure_topic")


def test_bond_notice_period_survives_model_selection_and_is_cited():
    question = "The agent claimed my bond for cleaning. I received the RTA notice today."
    corpus = load_corpus()
    units = retrieval_units(corpus)
    index = load_reference_index(corpus)
    candidates = candidates_for(question, corpus)
    notice_id = ACT + "136A"
    deadline_line = next(
        i for i, text in enumerate(corpus[notice_id]["lines"], start=1) if "within 14 days" in text
    )

    def ask(schema, instructions, payload):
        if schema is Selection:
            # Even if selection only identifies the condition rule, keep the procedure in view.
            assert notice_id in payload
            return Selection(provisions=[SelectionItem(provision_id=ACT + "188", reason="Condition at handover")])
        if schema is Interpretation:
            context = json.loads(payload)
            records = {item["id"]: item for item in context["provisions"]}
            assert records[notice_id]["provenance"]["method"] == "procedure"
            return Interpretation(outcome="answered", rows=[
                Row(kind="answer", basis="explicit_requirement",
                    statement="If you dispute the deduction, lodge a dispute resolution request within 14 days of receiving the written notice.",
                    evidence=[Span(provision_id=notice_id, first_line=deadline_line, last_line=deadline_line)]),
                Row(kind="practical_tip", statement="notices", evidence=[]),
                Row(kind="practical_tip", statement="Wait until next month", evidence=[]),
                Row(kind="guidance", statement="You have no legal deadline.", evidence=[]),
            ])
        assert schema is Review
        context = json.loads(payload)
        assert context["rows"]["row:1"]["statement"] == "It’s worth keeping a copy of the notice and noting when you received it."
        assert list(context["rows"]) == ["row:0", "row:1"]
        return Review(outcome="answered", decisions=[
            Decision(key="row:0", approved=True), Decision(key="row:1", approved=True),
            Decision(key=f"reason:{ACT}188", approved=True),
        ])

    def enrich(selected):
        return enrich_context(question, selected, corpus, units, index, EnrichmentSettings())

    result = answer_question(question, candidates, ask, enrich=enrich)
    assert result["outcome"] == "answered"
    assert result["rows"][0]["evidence"][0]["citation_label"] == "Act s 136A(2)"
    assert result["rows"][1]["kind"] == "practical_tip"
    assert result["rows"][1]["evidence"] == []
    assert len(result["rows"]) == 2
