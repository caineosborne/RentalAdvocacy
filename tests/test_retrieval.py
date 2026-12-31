from datetime import datetime, timedelta
from types import SimpleNamespace

import numpy as np
import pytest

from app.legislation import load_corpus
from app.model import ModelUnavailable, response_usage
from app.retrieval import (
    DIMENSIONS, RetrievalSettings, embedding_inputs, hybrid_search, retrieval_units, update_index,
)
from app.workflow import Selection, SelectionItem, answer_question


def vector(axis):
    values = np.zeros(DIMENSIONS)
    values[axis] = 1
    return values


def test_hybrid_combines_semantic_keyword_and_explicit_matches(tmp_path):
    corpus = load_corpus()
    identifiers = [f"act-2008-073:sec.{number}" for number in (93, 112, 193)]
    units = {key: corpus[key] for key in identifiers}
    index = tmp_path / "embeddings.npz"
    update_index(embedding_inputs(units), lambda texts: [vector(i) for i in range(len(texts))], index)
    candidates = hybrid_search(
        "What is the inspection notice under section 193?", units, lambda _: [vector(1)],
        RetrievalSettings(semantic_count=1, keyword_count=1, candidate_count=3), index,
    )
    assert list(candidates) == [identifiers[2], identifiers[1]]
    assert candidates[identifiers[2]]["explicit_match"]
    assert candidates[identifiers[2]]["keyword_rank"] == 1
    assert candidates[identifiers[1]]["semantic_rank"] == 1


def test_dual_query_merge_preserves_explicit_references_and_both_rankings(tmp_path):
    corpus = load_corpus()
    original, shared, explicit, rewritten = (f"act-2008-073:sec.{number}" for number in (93, 112, 193, "357A"))
    units = {key: corpus[key] for key in (original, shared, explicit, rewritten)}
    index = tmp_path / "embeddings.npz"
    update_index(embedding_inputs(units), lambda texts: [vector(i) for i in range(len(texts))], index)
    search = "Property manager mentioned section 193 while I was packing up"
    normalised = "Ending a tenancy, access by the lessor and financial consequences under section 357A"

    def embed(queries):
        assert queries == [search, normalised]
        return [2 * vector(0) + vector(1), 2 * vector(3) + vector(1)]

    trace = {}
    candidates = hybrid_search(search, units, embed, RetrievalSettings(semantic_count=2, keyword_min=1e6, candidate_count=4),
                               index, normalised_query=normalised, trace=trace)
    assert list(candidates) == [explicit, shared, original, rewritten]
    assert candidates[explicit]["explicit_match"] and not candidates[rewritten]["explicit_match"]
    assert candidates[shared]["original_query_rank"] == candidates[shared]["normalised_query_rank"] == 3
    assert trace == {"original_ids": [explicit, original, shared], "normalised_ids": [explicit, rewritten, shared]}


def test_index_reuses_unchanged_rows_and_detects_stale_index(tmp_path):
    index = tmp_path / "embeddings.npz"
    calls = []

    def embed(texts):
        calls.append(texts)
        return [vector(0)] * len(texts)

    assert update_index({"a": "first", "b": "second"}, embed, index) == 2
    assert update_index({"a": "first", "b": "second"}, embed, index) == 0
    assert update_index({"b": "second", "a": "revised"}, embed, index) == 1
    assert calls == [["first", "second"], ["revised"]]
    key = "act-2008-073:sec.93"
    units = {key: load_corpus()[key]}
    with pytest.raises(ModelUnavailable, match="out of date"):
        hybrid_search("rent increase?", units, embed, RetrievalSettings(), index)
    assert len(calls) == 2


def test_dictionary_candidates_and_schedule_clauses_preserve_source_text():
    corpus = load_corpus()
    candidates = retrieval_units(corpus)
    entry = candidates["act-2008-073:sch.2-def.agent"]
    assert entry["text"].startswith("agent")
    assert entry["text"] in corpus["act-2008-073:sch.2"]["text"]
    assert entry["url"].endswith("#sch.2-def.agent")
    key = "sl-2025-0089:sch.6-sec.8"
    assert candidates[key] == corpus[key]


def test_selector_cannot_retrieve_provision_outside_candidates():
    units = retrieval_units(load_corpus())
    key = "act-2008-073:sec.93"

    def ask(schema, _, prompt):
        assert schema is Selection
        assert "act-2008-073:sec.112" not in prompt
        return Selection(provisions=[
            SelectionItem(provision_id="act-2008-073:sec.112", reason="Unseen provision")
        ])

    assert answer_question("rent increase?", {key: units[key]}, ask)["sections"] == []


def test_keyword_mode_runs_without_index_or_embedding(tmp_path):
    result = hybrid_search(
        "What does s 93 say about rent increases?", retrieval_units(load_corpus()), None,
        RetrievalSettings(method="keyword"), tmp_path / "absent.npz",
    )
    assert "act-2008-073:sec.93" in result
    assert all(item["semantic_rank"] is None for item in result.values())


@pytest.mark.parametrize("model,input_tokens,expected", [
    ("gpt-6.2-sol", 100_000, .164),
    ("gpt-6.2-sol", 300_000, 1.108),
    ("gpt-6.1-terra", 100_000, .082),
    ("gpt-6.1-terra", 300_000, .554),
    ("gpt-6-luna", 100_000, .0084),
    ("gpt-6-luna", 300_000, .0558),
    ("another-structured-output-model", 100_000, None),
])
def test_usage_counts_cached_and_reasoning_tokens_once(model, input_tokens, expected):
    response = SimpleNamespace(id="synthetic", model="resolved-model-id", usage=SimpleNamespace(
        input_tokens=input_tokens, output_tokens=4000,
        input_tokens_details=SimpleNamespace(cached_tokens=40_000),
        output_tokens_details=SimpleNamespace(reasoning_tokens=3000),
    ))
    started_at = "2026-12-28T00:00:00.000+00:00"
    result = response_usage(response, model, "Selection", .314, started_at)
    assert result["model"] == model
    assert result["response_model"] == "resolved-model-id"
    assert result["started_at"] == started_at
    assert datetime.fromisoformat(result["finished_at"]).utcoffset() == timedelta(0)
    assert result["input_tokens"] == input_tokens
    assert result["cached_input_tokens"] == 40_000
    assert result["output_tokens"] == 4000
    assert result["reasoning_tokens"] == 3000
    if expected is None:
        assert result["estimated_usd"] is None
    else:
        assert result["estimated_usd"] == pytest.approx(expected)


def test_cleaning_query_cues_retrieve_methods_and_required_condition():
    from app.retrieval import keyword_ranking

    units = retrieval_units(load_corpus())
    question = "I'm moving out. Do I need to pay the agent's cleaner if I clean the place myself?"
    matches = keyword_ranking(question, units, RetrievalSettings())
    assert {"act-2008-073:sec.171", "act-2008-073:sec.188"} <= matches.keys()


def test_inspection_cues_preserve_both_regimes_for_conflicting_details():
    from app.retrieval import keyword_ranking

    units = retrieval_units(load_corpus())
    question = (
        "I live in rooming accommodation and got a written notice yesterday for a routine inspection today. "
        "Is this enough notice?\nAccommodation type: general residential tenancy\nAgreement type: periodic agreement"
    )
    matches = keyword_ranking(question, units, RetrievalSettings())
    assert {"act-2008-073:sec.193", "act-2008-073:sec.258"} <= matches.keys()
