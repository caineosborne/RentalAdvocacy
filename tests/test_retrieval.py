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


@pytest.mark.parametrize("input_tokens,expected", [(100_000, .164), (300_000, 1.108)])
def test_usage_counts_cached_and_reasoning_tokens_once(input_tokens, expected):
    response = SimpleNamespace(id="synthetic", usage=SimpleNamespace(
        input_tokens=input_tokens, output_tokens=4000,
        input_tokens_details=SimpleNamespace(cached_tokens=40_000),
        output_tokens_details=SimpleNamespace(reasoning_tokens=3000),
    ))
    result = response_usage(response, "gpt-6.2-sol", "Selection", .314)
    assert result["input_tokens"] == input_tokens
    assert result["cached_input_tokens"] == 40_000
    assert result["output_tokens"] == 4000
    assert result["reasoning_tokens"] == 3000
    assert result["estimated_usd"] == pytest.approx(expected)
