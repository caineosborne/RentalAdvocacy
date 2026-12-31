import json


from app.enrichment import EnrichmentSettings, enrich_context, term_matches
from app.legislation import load_corpus
from app.references import ACT, REGULATION, build_reference_index, load_reference_index
from app.retrieval import retrieval_units
from app.workflow import (
    Decision, Interpretation, Review, Row, Selection, SelectionItem, Span, answer_question,
)


def record(anchor, lines, *, instrument=ACT, heading="", kind="section", scope=(), links=(), definitions=()):
    return {
        "id": f"{instrument}:{anchor}", "kind": kind, "label": anchor, "heading": heading,
        "lines": lines, "text": "\n".join(lines), "scope": list(scope), "hierarchy": list(scope),
        "references": [link["url"] for link in links], "reference_links": list(links),
        "line_depths": [0] * len(lines), "anchors": {}, "definitions": list(definitions),
        "images": [], "tables": [], "url": f"https://www.legislation.qld.gov.au/view/html/current/{instrument}#{anchor}",
        "instrument": {"id": instrument, "title": instrument, "version": "2026-08-17", "sha256": instrument,
                       "source_url": f"https://www.legislation.qld.gov.au/view/html/current/{instrument}"},
    }


def corpus_of(*records):
    return {item["id"]: item for item in records}


def run(initial, corpus, settings=EnrichmentSettings(), question="rent notice"):
    units = retrieval_units(corpus)
    index = build_reference_index(corpus)
    return enrich_context(question, {initial["id"]: initial}, corpus, units, index, settings)


def test_forward_chain_stops_at_configurable_depth_and_deduplicates_cycle():
    first = record("sec.1", ["See section 2(1)."])
    second = record("sec.2", ["(1) See sections 1 and 3."])
    third = record("sec.3", ["See section 4."])
    fourth = record("sec.4", ["Text needed at the third hop."])
    corpus = corpus_of(first, second, third, fourth)

    selected, notices = run(first, corpus)
    assert list(selected) == [first["id"], second["id"], third["id"]]
    assert selected[second["id"]]["provenance"]["parent"] == first["id"]
    assert "subsection (1)" in selected[second["id"]]["provenance"]["reason"]
    assert selected[third["id"]]["provenance"]["clause_depth"] == 2
    assert any(n["target"] == fourth["id"] and n["kind"] == "clause depth limit" for n in notices)
    expanded, notices = run(first, corpus, EnrichmentSettings(max_clause_depth=3))
    assert fourth["id"] in expanded
    assert not notices


def test_cross_instrument_pinpoint_and_external_links():
    external_url = "https://www.legislation.qld.gov.au/link?doc.id=act-2003-052&id=sec.10"
    source = record("sec.5", [
        "For section 12(2) of the Act, a requirement applies.",
        "See section 10 of the Housing Act 2003.",
        "See section 99.",
    ], instrument=REGULATION, links=[
        {"url": "https://www.legislation.qld.gov.au/link?doc.id=act-2008-073&id=sec.12",
         "label": "section 12(2)", "line": 1},
        {"url": external_url, "label": "section 10", "line": 2},
    ])
    target = record("sec.12", ["(1) First.", "(2) Second."])
    selected, notices = run(source, corpus_of(source, target))

    assert target["id"] in selected
    assert "subsection (2)" in selected[target["id"]]["provenance"]["reason"]
    assert any(n["kind"] == "external legislation" and n["url"] == external_url for n in notices)
    assert any(n["kind"] == "unresolved reference" and "99" in n["label"] for n in notices)


def test_historical_and_bare_external_references_are_not_replaced_with_current_sections():
    first = record("sec.1", ["See former section 3.", "See section 3 of the Housing Act 2003."])
    third = record("sec.3", ["A current section with a different meaning."])
    retrieved, notices = run(first, corpus_of(first, third))

    assert list(retrieved) == [first["id"]]
    assert {item["kind"] for item in notices} == {"unresolved reference", "external legislation"}


def test_schedule_sections_and_clauses_resolve_to_distinct_namespaces():
    source = record("sch.1-sec.1", [
        "See s 2(1) and clause 2(2).",
        "See section 2(3) of this schedule.",
        "See clause 2 of schedule 3.",
        "See clause 4.",
    ], scope=["sch.1"], links=[{"url": "https://www.legislation.qld.gov.au/view/html/current/act-2008-073#sec.2",
                                "label": "s 2(1)", "line": 1}])
    act_section = record("sec.2", ["(1) Text in the Act body."])
    clause = record("sch.1-sec.2", ["(2) A local clause.", "(3) Further local text."], scope=["sch.1"])
    other_clause = record("sch.3-sec.2", ["A clause in another schedule."], scope=["sch.3"])
    unrelated_section = record("sec.4", ["A body section is not a local clause."])
    other_schedule = record("sch.3", [], kind="heading")
    index = build_reference_index(corpus_of(source, act_section, clause, other_schedule, other_clause, unrelated_section))

    assert [(link["line"], link["target"], link["subsection"], link["status"])
            for link in index["forward"][source["id"]]] == [
        (1, act_section["id"], "1", "resolved"),
        (1, clause["id"], "2", "resolved"),
        (2, clause["id"], "3", "resolved"),
        (3, other_clause["id"], None, "resolved"),
        (3, other_schedule["id"], None, "resolved"),
        (4, None, None, "unresolved"),
    ]


def test_official_schedule_references_follow_the_agreement_interpretation_rule():
    index = load_reference_index(load_corpus(include_empty=True))
    forward = index["forward"]
    table = f"{ACT}:sch.1-pt.1-div.1"
    assert any(link["line"] == 13 and link["target"] == f"{ACT}:sec.286" for link in forward[table])
    assert any(link["source"] == table and link["line"] == 13 for link in index["reverse"][f"{ACT}:sec.286"])

    agency = f"{REGULATION}:sch.1-sec.47"
    assert {link["target"] for link in forward[agency]} == {f"{ACT}:sec.{number}" for number in (24, 25, 206)}
    assert any(link["source"] == agency for link in index["reverse"][f"{ACT}:sec.206"])
    assert any(link["target"] == f"{REGULATION}:sec.10" for link in forward[f"{REGULATION}:sch.1"])
    assert any(link["target"] == f"{REGULATION}:sch.1-sec.8-oc.2" and link["subsection"] == "1"
               for link in forward[f"{REGULATION}:sch.1-sec.7"])
    assert all(link["target"] != f"{ACT}:sec.24" for link in forward[f"{REGULATION}:sch.1-sec.48"])


def test_container_references_limit_to_relevant_members_and_flag_the_rest():
    source = record("sec.1", ["See part 2, division 1 and schedule 1."], scope=["ch.1", "ch.1-pt.1"])
    division = record("ch.1-pt.2-div.1", [], kind="heading", heading="Division 1")
    schedule = record("sch.1", [], kind="heading", heading="Schedule 1")
    less_relevant = record("sec.2", ["Terms."], scope=["ch.1-pt.2-div.1"], heading="General administration")
    relevant = record("sec.3", ["The notice must be given."], scope=["ch.1-pt.2-div.1"], heading="Rent notice")
    scheduled = record("sch.1-sec.1", ["Schedule term."], scope=["sch.1"])
    corpus = corpus_of(source, division, schedule, less_relevant, relevant, scheduled)

    selected, notices = run(source, corpus, EnrichmentSettings(container_per_reference=1))

    assert relevant["id"] in selected and scheduled["id"] in selected
    assert less_relevant["id"] not in selected
    assert any(n["kind"] == "container not fully retrieved" and n["target"] == division["id"] for n in notices)


def test_reverse_index_and_filter_find_relevant_exception_not_unrelated_source():
    target = record("sec.1", ["A rule."], heading="Rent notice")
    exception = record("sec.2", ["Section 1 does not apply to these rent increases."], heading="Rent exception")
    unrelated = record("sec.3", ["See section 1."], heading="Membership appointments")
    corpus = corpus_of(target, exception, unrelated)
    index = build_reference_index(corpus)

    assert {link["source"] for link in index["reverse"][target["id"]]} == {exception["id"], unrelated["id"]}
    selected, _ = run(target, corpus)
    assert selected[exception["id"]]["provenance"]["method"] == "reverse"
    assert unrelated["id"] not in selected


def test_scoped_definitions_and_dictionary_signposts_use_exact_text():
    topic = record("sec.1", ["A pet or permit is required."], scope=["ch.2", "ch.2-pt.1"], heading="Pets")
    local = record("sec.2", ["In this part—", "pet means a domestic animal."], scope=topic["scope"],
                   definitions=[{"anchor": "sec.2-def.pet", "term": "pet", "line": 2}])
    foreign = record("sec.3", ["In this part—", "pet means something else."], scope=["ch.3", "ch.3-pt.1"],
                     definitions=[{"anchor": "sec.3-def.pet", "term": "pet", "line": 2}])
    dictionary = record("sch.2", ["permit see section 4.", "pet see section 3."], heading="Dictionary", kind="heading",
                        definitions=[
                            {"anchor": "sch.2-def.permit", "term": "permit", "line": 1},
                            {"anchor": "sch.2-def.pet", "term": "pet", "line": 2},
                        ])
    signpost = record("sec.4", ["A permit is a written approval."],
                      definitions=[{"anchor": "sec.4-def.permit", "term": "permit", "line": 1}])
    selected, _ = run(topic, corpus_of(topic, local, foreign, dictionary, signpost), question="Do I need a permit for a pet?")

    assert selected[local["id"]]["provenance"]["method"] == "definition"
    assert foreign["id"] not in selected
    assert f"{ACT}:sch.2-def.pet" not in selected
    entry = selected[f"{ACT}:sch.2-def.permit"]
    assert entry["text"] == "permit see section 4."
    assert selected[signpost["id"]]["provenance"]["clause_depth"] == 1


def test_context_budget_surfaces_omitted_dependency():
    first = record("sec.1", ["See section 2."])
    other = record("sec.2", ["An applicable requirement."])
    selected, notices = run(first, corpus_of(first, other), EnrichmentSettings(max_added_tokens=0))
    assert list(selected) == [first["id"]]
    assert any(n["kind"] == "context token limit" and n["target"] == other["id"] for n in notices)


def test_official_index_preserves_source_references_and_rebuilds():
    corpus = load_corpus(include_empty=True)
    index = load_reference_index(corpus)
    assert index == build_reference_index(corpus)
    water = f"{REGULATION}:sec.32"
    assert any(link["target"] == f"{ACT}:sec.166" and link["subsection"] == "11"
               for link in index["forward"][water])
    assert any(ref["source"] == water for ref in index["reverse"][f"{ACT}:sec.166"])
    pet_record = corpus[f"{ACT}:sec.184D"]
    matches = list(term_matches("pet pets PET", index, pet_record))
    assert {item["owner"] for term, item in matches if term == "pet"} == {f"{ACT}:sec.184A"}


def test_workflow_interprets_enriched_text_without_extra_model_call():
    first = record("sec.1", ["See section 2."])
    second = record("sec.2", ["An applicable requirement."])
    stages = []

    def ask(schema, instructions, payload):
        stages.append(schema)
        if schema is Selection:
            assert second["id"] not in payload
            return Selection(provisions=[SelectionItem(provision_id=first["id"], reason="Initial relevance")])
        context = json.loads(payload)
        assert any(item["id"] == second["id"] and item["provenance"]["method"] == "forward"
                   for item in context["provisions"])
        if schema is Interpretation:
            return Interpretation(outcome="answered", rows=[
                Row(kind="answer", statement="An applicable requirement.", evidence=[
                    Span(provision_id=second["id"], first_line=1, last_line=1),
                ]),
            ])
        return Review(outcome="answered", decisions=[
            Decision(key="row:0", approved=True),
            Decision(key=f"reason:{first['id']}", approved=True),
        ])

    result = answer_question(
        "What is the requirement?", corpus_of(first), ask,
        enrich=lambda selected: run(next(iter(selected.values())), corpus_of(first, second)),
    )
    assert stages == [Selection, Interpretation, Review]
    assert result["rows"][0]["evidence"][0]["text"] == second["text"]
    assert result["initial_ids"] == [first["id"]]


def test_container_membership_excludes_empty_provisions_from_ingestion():
    source = record("sec.1", ["See schedule 1."])
    schedule = record("sch.1", [], kind="heading", heading="Schedule 1")
    empty = record("sch.1-sec.1", [], scope=["sch.1"], heading="Repealed")
    operative = record("sch.1-sec.2", ["A current requirement."], scope=["sch.1"])
    corpus = corpus_of(source, schedule, empty, operative)
    index = build_reference_index(corpus)

    assert index["containers"][schedule["id"]] == [operative["id"]]
    usable = {source["id"]: source, operative["id"]: operative}
    selected, notices = enrich_context(
        "What do I need to do?", {source["id"]: source}, usable, usable, index,
        EnrichmentSettings(),
    )
    assert operative["id"] in selected
    assert empty["id"] not in selected
    assert not notices
