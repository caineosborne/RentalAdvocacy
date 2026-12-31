"""Expand selected legislative evidence with bounded, deterministic local lookups."""

from collections import deque
from dataclasses import dataclass
import json
import os
import re

from app.model import tokenizer

METHOD_LABELS = {
    "initial": "Initial RAG retrieval",
    "procedure": "Procedure lookup",
    "forward": "Forward reference",
    "reverse": "Reverse reference",
    "definition": "Legislative definition",
    "mandatory": "Mandatory dependency",
    "on_demand": "Requested by the model",
}
COMMON = set("""
    a about an and are as at be been by can could did do does during for from given had has
    have how i if in into is it its may me more must my no not of on or our over section shall
    should so that the their them then there these they this those to under up us use was were
    what when where which who will with would you your act agreement tenancy premises
""".split())


@dataclass(frozen=True)
class EnrichmentSettings:
    max_clause_depth: int = 2
    max_clauses: int = 14
    max_definitions: int = 28
    max_added_tokens: int = 6_000
    reverse_per_source: int = 2
    container_per_reference: int = 4

    @classmethod
    def from_environment(cls):
        defaults = cls()
        values = {
            name: int(os.getenv("RENTAL_ENRICH_" + name.upper(), str(default)))
            for name, default in vars(defaults).items()
        }
        if any(value < 0 for value in values.values()):
            raise ValueError("Legislative enrichment limits must be nonnegative.")
        return cls(**values)


def provenance(method, parent=None, reason="", depth=0, clause_depth=0):
    return {
        "method": method, "label": METHOD_LABELS[method], "parent": parent,
        "reason": reason, "depth": depth, "clause_depth": clause_depth,
    }


def words(text):
    return set(re.findall(r"[a-z][a-z0-9]+", text.casefold())) - COMMON


def dictionary_entries(index):
    """Index evidence IDs for definitions, without treating a section-local term as global."""
    entries = {}
    for definitions in index["definitions"].values():
        for definition in definitions:
            identifier = definition["id"]
            entries[identifier] = definition
    return entries


def applicable_definitions(term, index, record, definition=None):
    """Find definitions in the same instrument and prefer the narrowest applicable scope."""
    scope = record["scope"]
    instrument = record["instrument"]["id"]
    scopes = [f"{instrument}:{key}" for key in scope] + [record["id"]]
    if definition and definition["owner"] not in scopes:
        scopes.append(definition["owner"])
    applicable = [
        item for item in index["definitions"].get(term, []) if item["instrument"] == instrument
        and (item["scope"] is None or item["scope"] in scopes)
    ]
    scoped = [item for item in applicable if item["scope"] is not None]
    if not scoped:
        return applicable
    most_specific = max(scopes.index(item["scope"]) for item in scoped)
    return [item for item in scoped if scopes.index(item["scope"]) == most_specific]


def term_matches(text, index, record, definition=None, *, question_words=None):
    lines = [" ".join(line.casefold().split()) for line in text.splitlines()]
    text = " ".join(lines)
    if question_words is not None:
        qualifier = re.compile(r"\b(?:except|exempt|excludes?|does not apply|unless|only if|provided that)\b")
        important = {0}
        for number, line in enumerate(lines):
            if qualifier.search(line) or words(line) & question_words:
                important.update(range(number, min(number + 3, len(lines))))
        topical_text = " ".join(lines[number] for number in sorted(important) if number < len(lines))
    else:
        topical_text = text
    for term in sorted(index["definitions"], key=lambda term: (-len(term), term)):
        if len(term) < 2 or term in {"new", "former", "act", "regulation"}:
            continue
        # Common plural variants retain word boundaries and never match inside unrelated words.
        pattern = re.compile(rf"(?<!\w){re.escape(term)}(?:s|es)?(?!\w)")
        if not pattern.search(text):
            continue
        applicable = applicable_definitions(term, index, record, definition)
        scoped = any(item["scope"] is not None for item in applicable)
        if not scoped and question_words is not None and not pattern.search(topical_text):
            continue
        if definition and question_words is not None and not scoped and not words(term) & question_words:
            # Dictionary-to-dictionary expansion needs a topic match; explicit signposts still run below.
            continue
        for item in applicable:
            if not definition or item["id"] != definition["id"]:
                yield term, item


def links_for(identifier, record, index, definitions):
    definition = definitions.get(identifier)
    if not definition:
        return index["forward"].get(identifier, [])
    # A dictionary entry is a slice of its parent; avoid inheriting links from other entries.
    first = definition["line"]
    last = first + len(record["lines"]) - 1
    return [
        link for link in index["forward"].get(definition["owner"], [])
        if link["line"] is not None and first <= link["line"] <= last
    ]


def reverse_candidates(identifier, record, universe, index, question_words, *, min_relevance=3, include_tables=False):
    parent_words = words(record["heading"])
    ranked = []
    seen = set()
    for link in index["reverse"].get(identifier, []):
        source = link["source"]
        other = universe.get(source)
        if not other or source in seen:
            continue
        if other["kind"] != "section" and not (include_tables and other["kind"] == "heading" and other["tables"]):
            continue
        seen.add(source)
        heading = words(other["heading"])
        line_number = link["line"] or 0
        text = other["lines"][line_number - 1] if 0 < line_number <= len(other["lines"]) else ""
        relevance = 3 * len(heading & question_words) + len(words(text) & question_words)
        relevance += 2 * len(heading & parent_words)
        if re.search(r"\b(exception|exemption|exclusion|transitional|existing|non-application)\b",
                     other["heading"], re.IGNORECASE):
            relevance += 1
        if relevance >= min_relevance:
            ranked.append((relevance, source, link))
    return [link for _, _, link in sorted(ranked, key=lambda item: (-item[0], item[1]))]


def enrich_context(question, initial, corpus, units, index, settings):
    """Return evidence plus dependency notices; never retrieve outside the local corpus."""
    universe = {**corpus, **units}
    definitions = dictionary_entries(index)
    retrieved = {
        key: {**record, "provenance": provenance("procedure" if record.get("procedure_topic") else "initial", reason=record.get("reason", ""))}
        for key, record in initial.items()
    }
    pending = deque(retrieved)
    expanded = {}
    unresolved = []
    seen_notices = set()
    totals = {"clauses": 0, "definitions": 0, "tokens": 0}
    question_words = words(question)

    def notice(parent, kind, label, target=None, url=None):
        key = (parent, kind, target or url or label)
        if key not in seen_notices:
            seen_notices.add(key)
            unresolved.append({"parent": parent, "kind": kind, "label": label, "target": target, "url": url})

    def add(target, parent, method, reason, label, *, clause_hop=None):
        parent_depth = retrieved[parent]["provenance"]
        clause_depth = parent_depth["clause_depth"] + int(method != "definition" if clause_hop is None else clause_hop)
        chain_depth = parent_depth["depth"] + 1
        trace = provenance(method, parent, reason, chain_depth, clause_depth)
        if target in retrieved:
            if clause_depth < retrieved[target]["provenance"]["clause_depth"]:
                retrieved[target]["provenance"] = trace
                pending.append(target)
            return
        if clause_depth > settings.max_clause_depth:
            notice(parent, "clause depth limit", label, target)
            return
        record = universe.get(target)
        if record is None or not record["text"]:
            notice(parent, "unresolved reference", label, target)
            return
        count = "definitions" if method == "definition" else "clauses"
        limit = settings.max_definitions if method == "definition" else settings.max_clauses
        if totals[count] >= limit:
            notice(parent, f"{count} limit", label, target)
            return
        payload = json.dumps({
            "id": target, "heading": record["heading"], "hierarchy": record["hierarchy"],
            "lines": dict(enumerate(record["lines"], 1)), "line_depths": record["line_depths"],
            "references": record["references"], "tables": record["tables"], "provenance": trace,
            "url": record["url"], "images": record["images"],
        }, ensure_ascii=False)
        tokens = len(tokenizer().encode_ordinary(payload))
        if totals["tokens"] + tokens > settings.max_added_tokens:
            notice(parent, "context token limit", label, target)
            return
        totals[count] += 1
        totals["tokens"] += tokens
        retrieved[target] = {**record, "provenance": trace, "reason": reason}
        pending.append(target)

    while pending:
        identifier = pending.popleft()
        record = retrieved[identifier]
        depth = record["provenance"]["clause_depth"]
        if identifier in expanded and expanded[identifier] <= depth:
            continue
        expanded[identifier] = depth
        definition = definitions.get(identifier)
        for term, item in term_matches(
            record["heading"] + "\n" + record["text"], index, record, definition,
            question_words=question_words,
        ):
            target = item["id"] if item["id"] in units else item["owner"]
            if target != identifier:
                add(target, identifier, "definition", f'Contains the applicable definition of “{term}”.', term)
                # Follow dictionary signposts promptly, before broad contextual references fill the budget.
                if target in retrieved and target in definitions and target in units:
                    for link in links_for(target, units[target], index, definitions):
                        referred = link["target"]
                        if link["status"] != "resolved" or not referred or referred in index["containers"]:
                            continue
                        if referred in definitions and referred not in units:
                            referred = definitions[referred]["owner"]
                        ref_record = universe.get(referred)
                        if ref_record and any(d["term"].casefold() == term for d in ref_record["definitions"]):
                            add(referred, target, "definition",
                                f'The dictionary directs readers to this provision for “{term}”.',
                                link["label"], clause_hop=True)

        links = links_for(identifier, record, index, definitions)
        for link in links:
            label, target = link["label"], link["target"]
            if link["status"] != "resolved":
                kind = "external legislation" if link["status"] == "external" else "unresolved reference"
                notice(identifier, kind, label, target, link["url"])
                continue
            if target in definitions and target not in units:
                target = definitions[target]["owner"]
            reason = f'Explicitly referenced as “{label}”.'
            if link["subsection"]:
                reason += f' The full provision includes subsection ({link["subsection"]}).'
            members = [
                key for key in index["containers"].get(target, [])
                if key in universe and universe[key]["text"]
            ]
            if members:
                # A composite citation such as part 1, division 3 names its narrowest linked container.
                if any(other["line"] == link["line"] and
                       (other["target"] or "").startswith(target + "-") for other in links):
                    continue
                if target in universe and universe[target]["text"]:
                    add(target, identifier, "forward", reason, label)
                ranked = sorted(members, key=lambda key: -len(words(universe[key]["heading"]) & question_words))
                selected = [key for key in ranked if key not in retrieved]
                for key in selected[:settings.container_per_reference]:
                    add(key, identifier, "forward", reason + " This provision is inside that container.", label)
                remaining = sum(key not in retrieved for key in members)
                if remaining:
                    notice(identifier, "container not fully retrieved", f"{label} ({remaining} provisions not included)", target)
            else:
                method = "definition" if link["target"] in definitions else "forward"
                add(target, identifier, method, reason, label)

        # Reverse references from selected sections are most useful; do not fan out from glossary entries.
        reverse = [link for link in reverse_candidates(identifier, record, universe, index, question_words)
                   if link["source"] not in retrieved]
        for rank, link in enumerate(reverse):
            source = link["source"]
            if rank >= settings.reverse_per_source:
                notice(identifier, "reverse reference limit", universe[source]["heading"], source)
            else:
                add(source, identifier, "reverse", f'Cites this parent provision as “{link["label"]}” and matches the topic.', link["label"])

    notices = [
        item for item in unresolved
        if item["kind"] == "container not fully retrieved" or item["target"] not in retrieved
    ]
    return retrieved, notices
