"""Question-local retrieval of numbered evidence from the existing legislation index."""

import json
import os
from collections import defaultdict
from dataclasses import dataclass

from app.enrichment import applicable_definitions, dictionary_entries, links_for, provenance, reverse_candidates, words
from app.model import tokenizer


@dataclass(frozen=True)
class ToolLimits:
    max_calls: int = 4
    max_rounds: int = 2
    max_provisions: int = 6
    max_tokens: int = 2400
    max_references: int = 8

    @classmethod
    def from_environment(cls):
        values = {
            name: int(os.getenv("RENTAL_TOOLS_" + name.upper(), str(default)))
            for name, default in vars(cls()).items()
        }
        if any(value < 0 for value in values.values()):
            raise ValueError("Legislative tool limits must be nonnegative.")
        return cls(**values)


def tool(name, description, **parameters):
    return {
        "type": "function", "name": name, "description": description, "strict": True,
        "parameters": {
            "type": "object", "properties": parameters, "required": list(parameters),
            "additionalProperties": False,
        },
    }


ID = {"type": "string", "description": "Exact provision ID, including its source prefix."}
TOOLS = [
    tool("get_provision", "Read a provision by exact ID, or retrieve relevant contents of a schedule, part or division.",
         provision_id=ID),
    tool("get_definition", "Read the definition of a material term in the scope of a provision. Use the singular term as written in the legislation.",
         term={"type": "string"}, provision_id=ID),
    tool("get_references", "Find reference IDs and headings, including provisions that cite this provision. Returns leads only.",
         provision_id=ID, direction={"type": "string", "enum": ["forward", "reverse"]}),
]

# These small groups pair operative rules with the provisions needed to read them in context.
# Keys and targets refer to the fixed local consolidation. Ordinary links are discovery leads.
MANDATORY = {
    "act-2008-073:sec.93": ("act-2008-073:sec.82A",),
    "act-2008-073:sec.91": ("act-2008-073:sec.93",),
    "act-2008-073:sec.193": ("act-2008-073:sec.192",),
    "act-2008-073:sec.146": ("act-2008-073:sec.112",),
    "act-2008-073:sec.184D": ("act-2008-073:sec.184B",),
    "act-2008-073:sec.357A": ("act-2008-073:sec.586",),
    "act-2008-073:sec.136A": ("act-2008-073:sec.402",),
    "act-2008-073:sec.136AA": ("act-2008-073:sec.585",),
    "act-2008-073:sec.219": ("act-2008-073:sec.218",),
}


def source_identity(record):
    return {"source_id": record["instrument"]["id"], "authority": "legislation"}


def token_count(payload):
    return len(tokenizer().encode_ordinary(json.dumps(payload, ensure_ascii=False, separators=(",", ":"))))


def evidence_context(record):
    return {
        "id": record["id"], **source_identity(record), "heading": record["heading"],
        "label": record["label"], "hierarchy": record["hierarchy"],
        "version": record["instrument"]["version"], "url": record["url"],
        "images_without_text": record["images"], "tables": record["tables"],
        "line_depths": record["line_depths"],
        "lines": dict(enumerate(record["lines"], start=1)),
    }


class LegislativeLookup:
    def __init__(self, question, units, index, limits):
        self.units = units
        self.index = index
        self.definitions = dictionary_entries(index)
        self.question_words = words(question)
        self.limits = limits
        self.containers = defaultdict(list)
        # Include text attached to structural headings, such as tables within schedule divisions.
        for key, record in units.items():
            if record["kind"] in {"section", "heading"} and record["text"]:
                for scope in record["scope"]:
                    self.containers[f"{record['instrument']['id']}:{scope}"].append(key)

    def target_id(self, identifier):
        if identifier not in self.units and identifier in self.definitions:
            return self.definitions[identifier]["owner"]
        return identifier

    def ranked_members(self, identifier):
        def relevance(key):
            record = self.units[key]
            heading_matches = words(record["heading"]) & self.question_words
            text_matches = words(record["text"]) & self.question_words
            return 3 * len(heading_matches) + len(text_matches)

        return sorted(self.containers.get(identifier, ()), key=relevance, reverse=True)

    def references(self, identifier, direction):
        record = self.units[identifier]
        found = {}
        if direction == "forward":
            links = links_for(identifier, record, self.index, self.definitions)
        else:
            links = reverse_candidates(identifier, record, self.units, self.index, self.question_words,
                                       min_relevance=0, include_tables=True)
        for link in links:
            target = self.target_id(link["target"] if direction == "forward" else link["source"])
            other = self.units.get(target)
            if link["status"] != "resolved":
                key = (link["status"], link["label"], link["url"])
                found[key] = {"label": link["label"], "status": link["status"], "line": link["line"]}
            elif target in self.containers:
                for member in self.ranked_members(target):
                    item = self.units[member]
                    found.setdefault(member, {"id": member, **source_identity(item), "heading": item["heading"]})
            elif other and other["text"] and target != identifier:
                found.setdefault(target, {
                    "id": target, **source_identity(other), "heading": other["heading"],
                    "line": link["line"], "subsection": link["subsection"],
                })
        return list(found.values())

    def definition_ids(self, term, record, identifier):
        applicable = applicable_definitions(term, self.index, record, self.definitions.get(identifier))
        targets = {}
        for definition in applicable:
            target = self.target_id(definition["id"])
            targets[target] = None
            # A dictionary entry may only point to the section that defines the same term.
            if target == definition["id"]:
                for link in links_for(target, self.units[target], self.index, self.definitions):
                    referred = self.target_id(link["target"])
                    other = self.units.get(referred)
                    if (link["status"] == "resolved" and other
                            and any(item["term"].casefold() == term for item in other["definitions"])):
                        targets[referred] = None
        return list(targets), applicable[0]["term"] if applicable else None

    def notices(self, record):
        return [
            {"parent": record["id"], "kind": "external legislation" if link["status"] == "external" else "unresolved reference",
             "label": link["label"], "target": link["target"], "url": link["url"]}
            for link in links_for(record["id"], record, self.index, self.definitions)
            if link["status"] != "resolved"
        ]

    def context(self, record):
        data = evidence_context(record)
        if record["kind"] == "heading" and record["tables"]:
            # A plain single-line cell is just its line number. Preserve ranges and merged cells.
            data["tables"] = [
                [[cell["first_line"] if cell["first_line"] == cell["last_line"]
                  and cell["rowspan"] == cell["colspan"] == 1 else cell for cell in row] for row in table]
                for table in record["tables"]
            ]
            # Keep full table rows within budget. Table cross-references are available through get_references.
            return data
        # Keep the initial leads compact. The tool exposes more detail for individual provisions.
        leads = []
        for link in links_for(record["id"], record, self.index, self.definitions):
            target = self.target_id(link["target"])
            if ((target in self.units or target in self.containers) and target != record["id"]
                    and target not in leads and link["status"] == "resolved"):
                leads.append(target)
        if leads:
            data["forward_reference_ids"] = leads[:self.limits.max_references]
        return data

    def complete(self, records):
        """Add the fixed mandatory dependencies without traversing ordinary references."""
        records = dict(records)
        pending = list(records)
        for parent in pending:
            for target in MANDATORY.get(parent, ()):
                if target in records:
                    continue
                record = self.units.get(target)
                if not record or not record["text"]:
                    raise ValueError(f"Missing mandatory legislative provision {target}")
                reason = "Needed to read the related provision in context."
                records[target] = self.traced(record, "mandatory", parent, reason)
                pending.append(target)
        return records

    @staticmethod
    def traced(record, method, parent, reason):
        return {**record, **source_identity(record), "reason": reason,
                "provenance": provenance(method, parent, reason, depth=int(parent is not None))}

    def initial_context(self, selected):
        return self.complete({
            key: self.traced(record, "procedure" if record.get("procedure_topic") else "initial", None, record["reason"])
            for key, record in selected.items()
        })


class RetrievalStage:
    tools = TOOLS

    def __init__(self, lookup, stage, available):
        self.lookup = lookup
        self.stage = stage
        self.limits = lookup.limits
        self.available = dict(available)
        self.added = {}
        self.calls = []
        self.tokens = 0

    @property
    def can_call(self):
        return len(self.calls) < self.limits.max_calls and self.tokens < self.limits.max_tokens

    def invoke(self, name, arguments):
        identifier = arguments.get("provision_id")
        identifier = identifier if isinstance(identifier, str) else None
        direction = arguments.get("direction")
        term = arguments.get("term")
        parent = self.lookup.target_id(identifier)
        record = self.lookup.units.get(parent)
        targets = []
        matched_term = None
        if not self.can_call:
            result = {"status": "tool_limit"}
        elif name == "get_provision" and parent in self.lookup.containers:
            result = self.read_container(parent)
            targets = [parent]
        elif not record or not record["text"]:
            result = {"status": "provision_unavailable"}
        elif name == "get_references" and direction in ("forward", "reverse"):
            links = self.lookup.references(parent, direction)
            result = {"status": "ok", "references": links[:self.limits.max_references],
                      "omitted": max(0, len(links) - self.limits.max_references)}
            tokens = token_count(result)
            if self.tokens + tokens > self.limits.max_tokens:
                result = {"status": "context_limit"}
            else:
                self.tokens += tokens
        elif name == "get_provision":
            targets = [parent]
            result = self.read(targets, None, "on_demand")
        elif name == "get_definition" and isinstance(term, str):
            targets, matched_term = self.lookup.definition_ids(" ".join(term.casefold().split()), record, identifier)
            result = self.read(targets, parent, "definition") if targets else {"status": "definition_unavailable"}
        else:
            result = {"status": "invalid_request"}
        if name == "get_provision":
            result.setdefault("coverage", "complete" if result["status"] == "ok" else "unsuccessful")
        # Store only canonical source IDs and corpus-derived results in diagnostics.
        self.calls.append({
            "stage": self.stage, "tool": name if name in {item["name"] for item in TOOLS} else "unknown",
            "provision_id": identifier if record or parent in self.lookup.containers else None,
            "direction": direction if direction in ("forward", "reverse") else None,
            "term": matched_term,
            "targets": targets, "status": result["status"],
            "returned": [item["id"] for item in result.get("provisions", [])],
            "already_available": result.get("already_available", []),
            "references": result.get("references", []), "omitted": result.get("omitted", 0),
        })
        if "coverage" in result:
            self.calls[-1].update({key: result[key] for key in ("coverage", "remaining_count", "remaining_provisions")
                                   if key in result})
        return json.dumps(result, ensure_ascii=False, separators=(",", ":"))

    def read_container(self, identifier):
        members = self.lookup.ranked_members(identifier)
        root = self.lookup.units.get(identifier)
        if root and root["tables"]:
            members.insert(0, identifier)
        already_available = [key for key in members if key in self.available]
        unread = set(members) - self.available.keys()
        records, payload = {}, []
        token_budget = self.limits.max_tokens - self.tokens
        provision_budget = self.limits.max_provisions - len(self.added)
        for key in members:
            if len(records) >= provision_budget:
                break
            if key in self.available or key in records:
                continue
            group = self.prepare([key], identifier if key != identifier else None, "on_demand")
            group = {key: record for key, record in group.items() if key not in records}
            if len(records) + len(group) > provision_budget:
                continue
            next_payload = payload + [self.lookup.context(record) for record in group.values()]
            remaining_count = len(unread - records.keys() - group.keys())
            result = self.container_result(next_payload, already_available, remaining_count)
            if token_count(result) <= token_budget:
                records.update(group)
                payload = next_payload

        remaining = [key for key in members if key not in records and key not in self.available]
        result = self.container_result(payload, already_available, len(remaining))
        for key in remaining[:self.limits.max_references]:
            lead = {"id": key, "heading": self.lookup.units[key]["heading"]}
            with_lead = {**result, "remaining_provisions": [*result["remaining_provisions"], lead]}
            if token_count(with_lead) > token_budget:
                break
            result = with_lead
        tokens = token_count(result)
        if tokens > token_budget:
            return {"status": "context_limit"}
        self.available.update(records)
        self.added.update(records)
        self.tokens += tokens
        return result

    @staticmethod
    def container_result(payload, already_available, remaining_count):
        if not remaining_count:
            status, coverage = "ok", "complete"
        elif payload or already_available:
            status, coverage = "partial", "partial"
        else:
            status, coverage = "context_limit", "unsuccessful"
        return {"status": status, "coverage": coverage, "provisions": payload,
                "already_available": already_available, "remaining_count": remaining_count,
                "remaining_provisions": []}

    def prepare(self, targets, parent, method):
        records = {
            key: self.lookup.traced(self.lookup.units[key], method, parent, "Retrieved by " + self.stage.lower() + ".")
            for key in targets if key not in self.available
        }
        return {key: record for key, record in self.lookup.complete(records).items() if key not in self.available}

    def read(self, targets, parent, method):
        records = self.prepare(targets, parent, method)
        payload = [self.lookup.context(record) for record in records.values()]
        tokens = token_count(payload)
        if len(self.added) + len(records) > self.limits.max_provisions or self.tokens + tokens > self.limits.max_tokens:
            return {"status": "context_limit"}
        self.tokens += tokens
        self.available.update(records)
        self.added.update(records)
        return {"status": "ok", "already_available": [key for key in targets if key not in records], "provisions": payload}
