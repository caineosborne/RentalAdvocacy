"""Build and search a local hybrid index of natural legislative provisions."""

import argparse
from collections import Counter
from dataclasses import dataclass
import hashlib
import json
import math
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from zipfile import BadZipFile

import numpy as np
import tiktoken
from dotenv import load_dotenv

from app.procedures import procedure_candidates
from app.legislation import DATA, corpus_text, load_corpus
from app.model import ModelUnavailable, configured_embeddings

INDEX = DATA / "index" / "embeddings.npz"
EMBEDDING_MODEL = "text-embedding-3-small"
DIMENSIONS = 1536
INDEX_VERSION = 1


@dataclass(frozen=True)
class RetrievalSettings:
    semantic_count: int = 24
    keyword_count: int = 24
    candidate_count: int = 36
    semantic_min: float = -1
    keyword_min: float = 0
    method: str = "hybrid"
    normalise_query: bool = True

    @classmethod
    def from_environment(cls):
        settings = cls(
            semantic_count=int(os.getenv("RENTAL_RAG_SEMANTIC_COUNT", "24")),
            keyword_count=int(os.getenv("RENTAL_RAG_KEYWORD_COUNT", "24")),
            candidate_count=int(os.getenv("RENTAL_RAG_CANDIDATE_COUNT", "36")),
            semantic_min=float(os.getenv("RENTAL_RAG_SEMANTIC_MIN", "-1")),
            keyword_min=float(os.getenv("RENTAL_RAG_KEYWORD_MIN", "0")),
            method=os.getenv("RENTAL_RETRIEVAL_METHOD", "hybrid").strip().lower(),
            normalise_query=os.getenv("RENTAL_NORMALISE_QUERY", "1") == "1",
        )
        if settings.method not in {"hybrid", "keyword"}:
            raise ValueError("RENTAL_RETRIEVAL_METHOD must be hybrid or keyword.")
        if min(settings.semantic_count, settings.keyword_count, settings.candidate_count) < 1:
            raise ValueError("Retrieval counts must be positive.")
        if not -1 <= settings.semantic_min <= 1 or not 0 <= settings.keyword_min < math.inf:
            raise ValueError("Invalid retrieval threshold.")
        return settings


def retrieval_units(corpus):
    """Keep sections intact and expose individual dictionary entries by their source anchors."""
    units = {}
    for identifier, record in corpus.items():
        if record["kind"] == "front":
            continue
        if record["heading"] != "Dictionary" or not record["definitions"] or record["kind"] != "heading":
            units[identifier] = record
            continue
        definitions = record["definitions"]
        starts = sorted({definition["line"] - 1 for definition in definitions})
        ends = dict(zip(starts, [*starts[1:], len(record["lines"])], strict=True))
        for definition in definitions:
            first = definition["line"] - 1
            end = ends[first]
            if end <= first:
                raise ValueError(f"Invalid dictionary line range: {definition['anchor']}")
            lines = record["lines"][first:end]
            entry_id = f"{record['instrument']['id']}:{definition['anchor']}"
            units[entry_id] = {
                **record, "id": entry_id, "kind": "definition", "heading": definition["term"],
                "url": record["instrument"]["source_url"] + "#" + definition["anchor"],
                "lines": lines, "text": "\n".join(lines),
                "line_depths": record["line_depths"][first:end], "definitions": [definition],
                "references": [], "images": [], "tables": [],
            }
    return units


def embedding_inputs(units):
    return {identifier: corpus_text({identifier: record}) for identifier, record in units.items()}


def input_hashes(inputs):
    return {key: hashlib.sha256(text.encode()).hexdigest() for key, text in inputs.items()}


def read_index(path):
    with np.load(path, allow_pickle=False) as archive:
        metadata = json.loads(archive["metadata"].item())
        vectors = archive["vectors"]
    if (
        metadata["version"] != INDEX_VERSION or metadata["model"] != EMBEDDING_MODEL
        or metadata["dimensions"] != DIMENSIONS
        or vectors.shape != (len(metadata["hashes"]), DIMENSIONS)
        or not np.isfinite(vectors).all()
        or not np.allclose(np.linalg.norm(vectors, axis=1), 1, atol=1e-4)
    ):
        raise ValueError("Incompatible or invalid embedding index.")
    return metadata["hashes"], vectors


def normalize(vectors, count):
    matrix = np.asarray(vectors, dtype=np.float32)
    if matrix.shape != (count, DIMENSIONS) or not np.isfinite(matrix).all():
        raise ValueError("Unexpected embedding dimensions or values.")
    norms = np.linalg.norm(matrix, axis=1)
    if not np.isfinite(norms).all() or np.any(norms == 0):
        raise ValueError("Invalid embedding vector length.")
    return matrix / norms[:, None]


def update_index(inputs, embed, path=INDEX):
    hashes = input_hashes(inputs)
    try:
        old_hashes, old_vectors = read_index(path)
    except (FileNotFoundError, ValueError, KeyError, BadZipFile):
        old_hashes, old_vectors = {}, []
    if list(old_hashes.items()) == list(hashes.items()):
        return 0

    old = dict(zip(old_hashes, old_vectors, strict=True))
    vectors = {key: old[key] for key, digest in hashes.items() if old_hashes.get(key) == digest}
    pending = [key for key in hashes if key not in vectors]
    # Check every unit before sending the first batch. Sections are never truncated.
    encoding = tiktoken.get_encoding("cl100k_base") if pending else None
    batches = []
    batch = []
    batch_tokens = 0
    for key in pending:
        size = len(encoding.encode_ordinary(inputs[key]))
        if size > 8192:
            raise ValueError(f"Legislative unit exceeds the embedding limit: {key}")
        if len(batch) >= 64 or batch_tokens + size > 200_000:
            batches.append(batch)
            batch, batch_tokens = [], 0
        batch.append(key)
        batch_tokens += size
    if batch:
        batches.append(batch)
    for keys in batches:
        matrix = normalize(embed([inputs[key] for key in keys]), len(keys))
        vectors.update(zip(keys, matrix, strict=True))

    metadata = {"version": INDEX_VERSION, "model": EMBEDDING_MODEL, "dimensions": DIMENSIONS, "hashes": hashes}
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, suffix=".npz", delete=False) as file:
        temporary = Path(file.name)
    try:
        np.savez_compressed(temporary, metadata=json.dumps(metadata), vectors=np.stack([vectors[key] for key in hashes]))
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)
    return len(pending)


def load_vectors(inputs, path=INDEX):
    try:
        hashes, vectors = read_index(path)
    except (ValueError, KeyError, OSError, BadZipFile) as error:
        raise ModelUnavailable("Build the local embedding index before asking questions. See the README.") from error
    if hashes != input_hashes(inputs):
        raise ModelUnavailable("The local embedding index is out of date. Rebuild it before asking questions.")
    return hashes, vectors


def words(text):
    return re.findall(r"[a-z0-9]+", text.casefold())


def keyword_ranking(question, units, settings):
    """BM25 over full text, with the title weighted twice."""
    search_text = question.casefold()
    if re.search(r"\b(?:clean(?:ing|ers?|ed)?|carpets?)\b", search_text) and re.search(
        r"\b(?:end|leav\w*|mov\w* out|handover|vacat\w*|bond|nominated|company|professional\w*)\b",
        search_text,
    ):
        search_text += " fair wear and tear same condition start of tenancy supply of goods and services nominated supplier"
    if re.search(r"\binspect(?:ion|ions|ing)?\b", search_text) and re.search(
        r"\b(?:notice|entry|enter|routine|permission|consent)\b", search_text,
    ):
        search_text += " grounds for entry notice of entry entry notice inspect premises reasonable time approved form"
    query = set(words(search_text)) - {"a", "an", "the", "is", "it", "i", "of", "to", "for", "my", "can", "in"}
    documents = {
        key: Counter(words(record["text"] + " " + (record["heading"] + " ") * 2))
        for key, record in units.items()
    }
    lengths = {key: doc.total() for key, doc in documents.items()}
    average = sum(lengths.values()) / max(1, len(lengths))
    frequencies = Counter(term for doc in documents.values() for term in query.intersection(doc))
    weights = {
        term: math.log1p((len(documents) - count + .5) / (count + .5))
        for term, count in frequencies.items()
    }
    scores = {}
    for key, doc in documents.items():
        length_factor = 1.5 * (.25 + .75 * lengths[key] / max(average, 1))
        score = sum(weights[term] * doc[term] * 2.5 / (doc[term] + length_factor)
                    for term in sorted(query.intersection(doc)))
        if score > settings.keyword_min:
            scores[key] = score
    ranked = sorted(scores, key=lambda key: (-scores[key], key))[:settings.keyword_count]
    return {key: scores[key] for key in ranked}


def explicit_references(question, units):
    sections = set(re.findall(r"\b(?:sections?|s\.?|ss\.?)\s*(\d+[a-z]*)\b", question.casefold()))
    schedules = set(re.findall(r"\b(?:schedule|sch\.?)\s*(\d+)\b", question.casefold()))
    matches = []
    for key in units:
        anchor = key.split(":", 1)[1].lower()
        if anchor.startswith("sec.") and anchor[4:] in sections:
            matches.append(key)
        elif any(anchor == f"sch.{number}" or
                 any(anchor == f"sch.{number}-sec.{section}" for section in sections)
                 for number in schedules):
            matches.append(key)
    return matches


def rank_query(question, units, settings, similarity, explicit, procedure):
    semantic = sorted(
        (key for key, score in similarity.items() if score >= settings.semantic_min),
        key=lambda key: (-similarity[key], key),
    )[:settings.semantic_count]
    keyword = keyword_ranking(question, units, settings)
    semantic_ranks = {key: rank for rank, key in enumerate(semantic, 1)}
    keyword_ranks = {key: rank for rank, key in enumerate(keyword, 1)}
    pool = (set(semantic) | set(keyword) | explicit) - procedure.keys()

    def rank(key):
        score = sum(1 / (60 + ranks[key]) for ranks in (semantic_ranks, keyword_ranks) if key in ranks)
        return key not in explicit, -score, key

    # Reserve the finite procedure set before filling the ordinary search budget.
    ranked = [*procedure, *sorted(pool, key=rank)[:max(0, settings.candidate_count - len(procedure))]]
    return {
        key: {
            **units[key], "semantic_rank": semantic_ranks.get(key),
            "keyword_rank": keyword_ranks.get(key), "explicit_match": key in explicit,
            "semantic_score": float(similarity[key]) if key in semantic_ranks else None,
            "keyword_score": keyword.get(key), "procedure_topic": procedure.get(key),
        }
        for key in ranked
    }


def hybrid_search(question, units, embed, settings, path=INDEX, *, normalised_query=None, trace=None):
    queries = [question]
    if normalised_query and normalised_query != question:
        queries.append(normalised_query)
    similarities = [{} for _ in queries]
    if settings.method == "hybrid":
        hashes, vectors = load_vectors(embedding_inputs(units), path)
        query_vectors = normalize(embed(queries), len(queries))
        similarities = [dict(zip(hashes, vectors @ query, strict=True)) for query in query_vectors]

    # Only the original question can reserve procedure provisions or assert an explicit citation.
    explicit = set(explicit_references(question, units))
    procedure = procedure_candidates(question, units)
    original = rank_query(question, units, settings, similarities[0], explicit, procedure)
    if len(queries) == 1:
        if trace is not None:
            trace.update(original_ids=list(original), normalised_ids=[])
        return original

    normalised = rank_query(normalised_query, units, settings, similarities[1], explicit, procedure)
    original_ranks = {key: rank for rank, key in enumerate(original, 1)}
    normalised_ranks = {key: rank for rank, key in enumerate(normalised, 1)}
    if trace is not None:
        trace.update(original_ids=list(original), normalised_ids=list(normalised))

    def fused_rank(key):
        score = sum(1 / (60 + ranks[key]) for ranks in (original_ranks, normalised_ranks) if key in ranks)
        return key not in explicit, -score, original_ranks.get(key, math.inf), key

    pool = (original.keys() | normalised.keys()) - procedure.keys()
    ranked = [*procedure, *sorted(pool, key=fused_rank)[:max(0, settings.candidate_count - len(procedure))]]
    return {
        key: {**(original.get(key) or normalised[key]), "original_query_rank": original_ranks.get(key),
              "normalised_query_rank": normalised_ranks.get(key)}
        for key in ranked
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-paid", action="store_true", help="Authorize embedding requests for changed provisions")
    args = parser.parse_args()
    if not args.allow_paid:
        parser.error("Building or updating the index requires --allow-paid.")
    load_dotenv()
    inputs = embedding_inputs(retrieval_units(load_corpus()))
    usage = []

    def embed(texts):
        return configured_embeddings(EMBEDDING_MODEL, DIMENSIONS, usage)(texts)

    changed = update_index(inputs, embed)
    print(json.dumps({"units": len(inputs), "embedded": changed, "calls": usage}, indent=2))


if __name__ == "__main__":
    main()
