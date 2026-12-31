"""Resolve statutory citations from the publisher's HTML and build local indexes."""

from collections import defaultdict
import json
import re
from urllib.parse import parse_qs, unquote, urlsplit

from app.legislation import DATA, INSTRUMENTS

INDEX_PATH = DATA / "processed" / "references.json"
INDEX_VERSION = 3
ACT = "act-2008-073"
REGULATION = "sl-2025-0089"
HOST = "www.legislation.qld.gov.au"
NUMBER = r"\d+[A-Za-z]*(?:\([0-9A-Za-z]+\))*"
SECTION = re.compile(
    rf"(?<!\w)(?P<form>sections?|ss?\.?|clauses?|cls?\.?)\s+"
    rf"(?P<items>{NUMBER}(?:(?:\s*,\s*|\s+(?:and|or|to)\s+){NUMBER})*)",
    re.IGNORECASE,
)
SUBSECTION = re.compile(r"(?<!\w)subsections?\s*\((\d+[A-Za-z]*)\)", re.IGNORECASE)
CONTAINER = re.compile(
    r"\b(chapter|part|division|subdivision|schedule|ch|pt|div|sdiv|sch)\.?\s+(\d+[A-Za-z]*)\b",
    re.IGNORECASE,
)
SCHEDULE = r"sch\.\d+[A-Za-z]*"
SCHEDULE_CLAUSE = re.compile(rf"(?P<schedule>{SCHEDULE})-sec\.(?P<number>\d+[A-Za-z]*)(?:-oc\.\d+)?$")
TITLE = r"[A-Z][\w’'() -]*? (?:Act|Regulation|Rules) \d{4}"
FOLLOWING_TITLE = re.compile(rf"\s+of (?:the )?({TITLE})(?:\s*\([A-Za-z]+\))?")
PRECEDING_TITLE = re.compile(rf"({TITLE})(?:\s*\([A-Za-z]+\))?\s*,\s*$")
ACT_TITLE = "residential tenancies and rooming accommodation act 2008"
REGULATION_TITLE = "residential tenancies and rooming accommodation regulation 2025"
ACT_SECTION_RULE = "a reference to a numbered section is a reference to the section in the " + ACT_TITLE
PREFIX = {
    "chapter": "ch", "part": "pt", "division": "div", "subdivision": "sdiv", "schedule": "sch",
    "ch": "ch", "pt": "pt", "div": "div", "sdiv": "sdiv", "sch": "sch",
}


def reference(label, line, *, target=None, status="resolved", url=None, subsection=None):
    return {
        "label": label, "line": line, "target": target,
        "status": status, "url": url, "subsection": subsection,
    }


def subsection_exists(record, subsection):
    # Subsections may have explicit anchors, or only a numbered paragraph in the HTML.
    return (
        any(re.search(rf"(?:^|-)ssec\.{re.escape(subsection)}(?:-|$)", a, re.IGNORECASE)
            for a in record["anchors"])
        or any(re.match(rf"^\({re.escape(subsection)}\)(?:\s|$)", line, re.IGNORECASE)
               for line in record["lines"])
    )


def resolve_anchor(instrument, anchor, label, corpus, anchors, line, url=None, subsection=None):
    anchor = unquote(anchor)
    key = f"{instrument}:{anchor}"
    target = anchors.get(key.casefold())
    if not target:
        match = re.search(r"-ssec\.(\d+[A-Za-z]*)(?:-|$)", anchor)
        if match:
            subsection = match.group(1)
            target = anchors.get(f"{instrument}:{anchor[:match.start()]}".casefold())
    if target and subsection and not subsection_exists(corpus[target], subsection):
        target = None
    return reference(
        label, line, target=target, status="resolved" if target else "unresolved",
        url=url, subsection=subsection,
    )


def linked_reference(link, record, corpus, anchors):
    url, label, line = link["url"], link["label"], link["line"]
    parts = urlsplit(url)
    query = parse_qs(parts.query)
    source = record["instrument"]["id"]
    instrument = query.get("doc.id", [None])[0]
    if not instrument:
        match = re.search(r"/((?:act|sl)-\d{4}-[\w]+)(?:/|$)", parts.path)
        instrument = match.group(1) if match else None
    if (instrument and instrument not in INSTRUMENTS) or parts.hostname not in {None, HOST}:
        if instrument or (parts.hostname and "legislation.gov" in parts.hostname):
            return reference(label, line, status="external", url=url)
        return None
    anchor = query.get("id", [parts.fragment])[0]
    if not anchor:
        # Instrument title links are not pinpoint references.
        return None
    subsection = re.search(r"\d[A-Za-z]*\((\d+[A-Za-z]*)\)", label)
    return resolve_anchor(
        instrument or source, anchor, label, corpus, anchors, line, url,
        subsection.group(1) if subsection else None,
    )


def linked_pinpoint_matches(entry, number, clause):
    citation = SECTION.match(entry["label"])
    if citation and citation["form"].casefold().startswith("cl") != clause:
        return False
    return re.search(rf"\b{re.escape(number)}\b", entry["label"], re.IGNORECASE)


def bare_sections(text, record, corpus, anchors, line, linked, agreement_parts, schedule_clauses):
    source = record["instrument"]["id"]
    local_anchor = record["id"].split(":", 1)[1]
    schedule_match = re.match(SCHEDULE, local_anchor)
    schedule = schedule_match.group().casefold() if schedule_match else None
    for match in SECTION.finditer(text):
        # A former provision cannot be resolved against a current consolidation.
        before = text[:match.start()]
        historical = re.search(r"\b(?:former|repealed|pre-amended)\s*$", before, re.IGNORECASE)
        tail = text[match.end():]
        clause = match["form"].casefold().startswith("cl")
        explicit_schedule = re.match(r"\s+(?:of|in)\s+(?:this schedule\b|schedule\s+(\d+[A-Za-z]*)\b)",
                                     tail, re.IGNORECASE)
        local = clause or explicit_schedule is not None
        target_schedule = f"sch.{explicit_schedule[1].casefold()}" if explicit_schedule and explicit_schedule[1] else schedule
        if clause and not target_schedule:
            continue
        named = FOLLOWING_TITLE.match(tail)
        if not named and schedule:
            named = PRECEDING_TITLE.search(before)
        title = named.group(1).casefold().removeprefix("the ") if named else ""
        if title == ACT_TITLE:
            instrument = ACT
        elif title == REGULATION_TITLE:
            instrument = REGULATION
        elif named:
            if not any(item["status"] == "external" for item in linked):
                yield reference(f"{match.group()} ({named.group(1)})", line, status="external")
            continue
        elif local or re.match(r"\s+of (?:this|the) regulation\b", tail, re.IGNORECASE):
            instrument = source
        elif source == REGULATION and (
            re.match(r"\s+of the Act\b", tail, re.IGNORECASE)
            or re.search(r"\bAct,\s*$", before)
            or (schedule in agreement_parts and schedule in record["scope"])
        ):
            instrument = ACT
        else:
            instrument = source
        items = re.findall(NUMBER, match.group("items"))
        if re.search(r"\bto\b", match.group("items"), re.IGNORECASE):
            if len(items) == 2 and all(item.isdigit() for item in items) and 0 <= int(items[1]) - int(items[0]) <= 12:
                items = [str(number) for number in range(int(items[0]), int(items[1]) + 1)]
            else:
                yield reference(match.group(), line, status="unresolved")
        for item in items:
            number, _, rest = item.partition("(")
            subsection = rest.split(")", 1)[0] or None
            if any(linked_pinpoint_matches(entry, number, clause) for entry in linked):
                continue
            label = f"{'clause' if clause else 'section'} {item}"
            if historical:
                yield reference(label, line, status="unresolved")
                continue
            anchor = f"sec.{number}"
            if local:
                candidates = schedule_clauses.get((instrument, target_schedule, number.casefold()), ())
                if len(candidates) != 1:
                    yield reference(label, line, status="unresolved", subsection=subsection)
                    continue
                anchor = candidates[0].split(":", 1)[1]
            yield resolve_anchor(instrument, anchor, label, corpus, anchors, line, subsection=subsection)
    for match in SUBSECTION.finditer(text):
        if not subsection_exists(record, match.group(1)):
            yield reference(match.group(), line, status="unresolved", subsection=match.group(1))


def bare_containers(text, record, corpus, anchors, line, linked):
    source = record["instrument"]["id"]
    if any(item["status"] == "external" for item in linked):
        return
    matches = list(CONTAINER.finditer(text))
    for index, match in enumerate(matches):
        if re.search(r"\b(?:former|repealed)\s*$", text[:match.start()], re.IGNORECASE):
            yield reference(match.group(), line, status="unresolved")
            continue
        if any(match.group().casefold() in item["label"].casefold() for item in linked):
            continue
        chain = [match]
        for later in matches[index + 1:]:
            if not re.fullmatch(r"[\s,]+", text[chain[-1].end():later.start()]):
                break
            chain.append(later)
        if index and re.fullmatch(r"[\s,]+", text[matches[index - 1].end():match.start()]):
            continue
        anchor = "-".join(f"{PREFIX[m.group(1).lower()]}.{m.group(2)}" for m in chain)
        tail = text[chain[-1].end():]
        instrument = ACT if source == REGULATION and re.match(r"\s+of the Act\b", tail) else source
        direct = anchors.get(f"{instrument}:{anchor}".casefold())
        scoped = [
            anchors[f"{instrument}:{parent}-{anchor}".casefold()]
            for parent in reversed(record["scope"]) if instrument == source
            and f"{instrument}:{parent}-{anchor}".casefold() in anchors
        ]
        target = direct or (scoped[0] if scoped else None)
        if not target:
            possible = [key for key, entry in corpus.items()
                        if entry["kind"] == "heading" and key.startswith(instrument + ":")
                        and key.casefold().endswith("-" + anchor.casefold())]
            target = possible[0] if len(possible) == 1 else None
        yield reference(
            text[match.start():chain[-1].end()], line,
            target=target, status="resolved" if target else "unresolved",
        )


def extract_references(record, corpus, anchors, agreement_parts, schedule_clauses):
    by_line = defaultdict(list)
    for link in record["reference_links"]:
        item = linked_reference(link, record, corpus, anchors)
        if item:
            by_line[link["line"]].append(item)
    result = []
    seen = set()
    for line, text in [(None, record["heading"]), *enumerate(record["lines"], 1)]:
        linked = by_line[line]
        for item in [
            *linked, *bare_sections(text, record, corpus, anchors, line, linked, agreement_parts, schedule_clauses),
            *bare_containers(text, record, corpus, anchors, line, linked),
        ]:
            key = (item["target"] or item["url"] or item["label"], item["status"], item["subsection"])
            if record["kind"] == "heading" and record["heading"] == "Dictionary":
                key = (*key, item["line"])
            if key not in seen and item["target"] != record["id"]:
                seen.add(key)
                result.append(item)
    return result


def build_reference_index(corpus):
    anchors = {key.casefold(): key for key in corpus}
    for key, record in corpus.items():
        prefix = record["instrument"]["id"] + ":"
        for anchor in record["anchors"]:
            # A named definition is a separate evidence unit. Other anchors resolve to their section.
            target = prefix + anchor if re.search(r"(?:^|-)def\.", anchor) else key
            anchors.setdefault((prefix + anchor).casefold(), target)
    # Definitions are linked using their real targets, but bounds checks use the owning provision.
    owners = {**corpus}
    # The Regulation's agreement interpretation distinguishes numbered Act sections from its clauses.
    # The clause part excludes the preceding tenancy-information items that reuse the same numbers.
    agreement_parts = {
        record["scope"][0].casefold(): record["scope"][1]
        for record in corpus.values()
        if (record["instrument"]["id"] == REGULATION and len(record["scope"]) >= 2
            and re.fullmatch(SCHEDULE, record["scope"][0])
            and any(ACT_SECTION_RULE in text.casefold() for text in record["lines"]))
    }
    schedule_clauses = defaultdict(list)
    for key, record in corpus.items():
        instrument, anchor = key.split(":", 1)
        clause = SCHEDULE_CLAUSE.fullmatch(anchor)
        if clause and record["kind"] == "section":
            schedule = clause["schedule"].casefold()
            clause_part = agreement_parts.get(schedule) if instrument == REGULATION else None
            if not clause_part or clause_part in record["scope"]:
                schedule_clauses[instrument, schedule, clause["number"].casefold()].append(key)
        for definition in record["definitions"]:
            owners.setdefault(f"{record['instrument']['id']}:{definition['anchor']}", record)
    forward, reverse, containers = {}, defaultdict(list), defaultdict(list)
    definitions = defaultdict(list)
    for key, record in corpus.items():
        if record["kind"] == "section" and record["text"]:
            for scope in record["scope"]:
                containers[f"{record['instrument']['id']}:{scope}"].append(key)
        links = extract_references(record, owners, anchors, agreement_parts, schedule_clauses)
        if links:
            forward[key] = links
        for item in links:
            if item["target"]:
                reverse[item["target"]].append({"source": key, **item})
        for definition in record["definitions"]:
            term = definition["term"].casefold()
            if definition["anchor"].endswith("-note") or term in {"note—", "example—", "examples—"}:
                continue
            prefix = record["instrument"]["id"] + ":"
            scope = key
            if record["kind"] == "heading" and record["heading"] == "Dictionary":
                scope = None
            else:
                match = re.search(
                    r"\b(?:in|for) this (chapter|part|division|subdivision|schedule)\b",
                    " ".join(record["lines"][:definition["line"]]), re.IGNORECASE,
                )
                if match:
                    marker = PREFIX[match.group(1).lower()] + "."
                    scope = next((prefix + item for item in reversed(record["scope"])
                                  if item.split("-")[-1].startswith(marker)), key)
            definitions[term].append({
                "id": prefix + definition["anchor"], "owner": key, "scope": scope,
                "instrument": record["instrument"]["id"], **definition,
            })
    return {
        "version": INDEX_VERSION,
        "sources": {record["instrument"]["id"]: record["instrument"]["sha256"] for record in corpus.values()},
        "forward": forward, "reverse": dict(reverse), "containers": dict(containers),
        "definitions": dict(definitions),
    }


def write_reference_index(index, path=INDEX_PATH):
    path.with_suffix(".tmp").write_text(json.dumps(index, ensure_ascii=False, separators=(",", ":")) + "\n")
    path.with_suffix(".tmp").replace(path)


def load_reference_index(corpus, path=INDEX_PATH):
    index = json.loads(path.read_text(encoding="utf-8"))
    sources = {record["instrument"]["id"]: record["instrument"]["sha256"] for record in corpus.values()}
    if index["version"] != INDEX_VERSION or index["sources"] != sources:
        raise ValueError("The legislative reference index is stale. Reprocess the source snapshots.")
    return index
