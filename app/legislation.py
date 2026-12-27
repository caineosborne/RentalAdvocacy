"""Ingest the official HTML snapshots and look up provisions by source anchor."""

import argparse
import hashlib
import json
import re
from datetime import date
from pathlib import Path
from urllib.parse import urljoin
from urllib.request import urlopen

from bs4 import BeautifulSoup, NavigableString

DATA = Path(__file__).resolve().parents[1] / "data"
ORIGIN = "https://www.legislation.qld.gov.au"
INSTRUMENTS = {
    "act-2008-073": "Certain provisions commenced 30 April 2009; most commenced 1 July 2009.",
    "sl-2025-0089": "Commenced 1 September 2025.",
}
HEADING_CLASSES = {
    "HeadingParagraph", "ChapterHeadingParagraph", "PartHeadingParagraph",
    "OtherHeadingParagraph", "ScheduleHeadingParagraph",
}
BLOCK_TAGS = {"blockquote", "p", "div", "tr", "li", "br", "hr"}


def parse_instrument(html, instrument, retrieved_on):
    """Read in publication order; use the publisher's anchors as stable IDs."""
    page = BeautifulSoup(html, "html.parser")
    content = page.select_one("#fragview .content")
    version_links = page.select(f'a[href^="/view/whole/html/inforce/"][href$="/{instrument}"]')
    versions = {link["href"] for link in version_links}
    if content is None or len(versions) != 1:
        raise ValueError(f"Missing or ambiguous official document metadata for {instrument}")
    version_path = versions.pop()
    version = date.fromisoformat(version_path.split("/")[-2]).isoformat()
    if version > retrieved_on:
        raise ValueError("Source version is later than retrieval date")

    title = content.select_one(".TopHeadingSpan").get_text(strip=True)
    source_url = ORIGIN + version_path
    records = {}
    heading_path = {}
    current = None
    pending = []
    lines = []
    line_depths = []
    depth = 0

    def finish_line():
        text = " ".join("".join(pending).split())
        if text:
            lines.append(text)
            line_depths.append(depth)
        pending.clear()

    def new_record(anchor, label, heading, kind):
        nonlocal current, lines, line_depths
        finish_line()
        lines = []
        line_depths = []
        if anchor in records:
            raise ValueError(f"Duplicate source anchor: {anchor}")
        parent_path = [
            item for key, item in heading_path.items()
            if kind != "heading" or anchor.startswith(key + "-")
        ]
        current = {
            "id": f"{instrument}:{anchor}", "kind": kind, "label": label,
            "heading": heading, "hierarchy": parent_path, "url": source_url + "#" + anchor,
            "lines": lines, "line_depths": line_depths, "definitions": [],
            "references": [], "reference_links": [], "anchors": {},
            "scope": list(heading_path) if kind != "heading" else [
                key for key in heading_path if anchor.startswith(key + "-")
            ],
            "images": [], "tables": [],
        }
        records[anchor] = current

    def record_link(node, line):
        href = node["href"]
        next_text = node.next_sibling if isinstance(node.next_sibling, NavigableString) else ""
        suffix = re.match(r"(?:\([0-9A-Za-z]+\))+", next_text)
        current["references"].append(href)
        current["reference_links"].append({
            "url": urljoin(source_url, href),
            "label": " ".join(node.get_text().split()) + (suffix.group() if suffix else ""),
            "line": line,
        })

    def walk(node):
        nonlocal depth
        if isinstance(node, NavigableString):
            if current is not None:
                pending.append(str(node))
            return
        classes = set(node.get("class", []))
        if classes & {"view-history-note", "TopHeadingSpan"} or node.name in {"script", "style"}:
            return
        heading_node = node.select_one(".HeadingName, .PartHeadingName") if classes & HEADING_CLASSES else None
        if node.name == "p" and heading_node is not None:
            anchor = node.select_one("a[name]")["name"]
            label = node.select_one(".HeadingStyle, .HeadingNumber").get_text(strip=True)
            heading = " ".join(heading_node.get_text().split())
            kind = "section" if "HeadingParagraph" in classes else "heading"
            new_record(anchor, label, heading, kind)
            if kind == "heading":
                for key in list(heading_path):
                    if not anchor.startswith(key + "-"):
                        del heading_path[key]
                heading_path[anchor] = f"{label} {heading}"
            for link in node.select("a[href]"):
                record_link(link, None)
            return
        if node.name == "img" and current is not None:
            finish_line()
            current["images"].append({
                "url": urljoin(ORIGIN, node["src"]),
                "label": node.get("alt", "Source image"),
                "after_line": len(lines),
            })
        if node.name == "a" and current is not None:
            anchor = node.get("name", "")
            if anchor:
                current["anchors"][anchor] = len(lines) + 1
            if re.search(r"(?:^|-)def\.", anchor):
                current["definitions"].append({
                    "anchor": anchor,
                    "term": node.parent.get_text(strip=True),
                    "line": len(lines) + 1,
                })
            if node.get("href"):
                record_link(node, len(lines) + 1)
        block = node.name in BLOCK_TAGS
        if block:
            finish_line()
        if node.name == "blockquote" and "FlatParagraph" not in classes:
            depth += 1
        table_cell = node.name in {"td", "th"} and current is not None
        if table_cell:
            finish_line()
            first_line = len(lines) + 1
        if node.name == "table" and current is not None:
            current["tables"].append([])
        if node.name == "tr" and current is not None:
            current["tables"][-1].append([])
        for child in node.children:
            walk(child)
        if "ListNumber" in classes:
            pending.append(" ")
        if block or table_cell:
            finish_line()
        if table_cell:
            current["tables"][-1][-1].append({
                "first_line": first_line, "last_line": len(lines),
                "rowspan": int(node.get("rowspan", 1)), "colspan": int(node.get("colspan", 1)),
            })
        if node.name == "blockquote" and "FlatParagraph" not in classes:
            depth -= 1

    new_record("frnt", "", title, "front")
    walk(content)
    finish_line()

    for record in records.values():
        record["references"] = list(dict.fromkeys(
            urljoin(source_url, link) for link in record["references"]
        ))
        record["text"] = "\n".join(record["lines"])
    if "sec.1" not in records or not any(key.startswith("sch.") for key in records):
        raise ValueError(f"Incomplete legislative document: {instrument}")
    return {
        "id": instrument, "title": title, "version": version, "retrieved_on": retrieved_on,
        "commencement": INSTRUMENTS[instrument], "source_url": source_url,
        "current_url": f"{ORIGIN}/view/whole/html/current/{instrument}",
        "sha256": hashlib.sha256(html).hexdigest(), "records": records,
    }


def load_corpus(data=DATA, *, include_empty=False):
    """Check snapshot integrity before making its lookup data available."""
    corpus = {}
    for instrument in INSTRUMENTS:
        stored = json.loads((data / "processed" / f"{instrument}.json").read_text(encoding="utf-8"))
        raw = (data / "raw" / f"{instrument}.html").read_bytes()
        if hashlib.sha256(raw).hexdigest() != stored["sha256"]:
            raise ValueError(f"Source snapshot changed for {instrument}; reprocess it first")
        metadata = {key: value for key, value in stored.items() if key != "records"}
        for record in stored["records"].values():
            if record["text"] or include_empty:
                corpus[record["id"]] = {**record, "instrument": metadata}
    return corpus


def corpus_text(corpus):
    return "\n\n".join(
        f"{record['id']} | {record['instrument']['title']} | "
        f"{' / '.join(record['hierarchy'] + [record['label'] + ' ' + record['heading']])}\n"
        f"{record['text']}"
        for record in corpus.values()
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--retrieved-on", required=True, type=date.fromisoformat)
    parser.add_argument("--download", action="store_true", help="Refresh both official snapshots")
    args = parser.parse_args()
    parsed = []
    for instrument in INSTRUMENTS:
        path = DATA / "raw" / f"{instrument}.html"
        if args.download:
            with urlopen(f"{ORIGIN}/view/whole/html/current/{instrument}", timeout=60) as response:
                html = response.read()
        else:
            html = path.read_bytes()
        parsed.append((path, html, parse_instrument(html, instrument, args.retrieved_on.isoformat())))

    for path, html, document in parsed:
        if args.download:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(html)
        processed = DATA / "processed" / path.with_suffix(".json").name
        processed.parent.mkdir(parents=True, exist_ok=True)
        processed.write_text(json.dumps(document, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"{document['title']} ({document['version']}): {len(document['records'])} records")

    from app.references import build_reference_index, write_reference_index

    reference_index = build_reference_index(load_corpus(include_empty=True))
    write_reference_index(reference_index, DATA / "processed" / "references.json")
    print(f"Reference index: {len(reference_index['forward'])} sources with references")

    import tiktoken

    encoding = tiktoken.get_encoding("o200k_base")
    print(f"Selection corpus: {len(encoding.encode_ordinary(corpus_text(load_corpus()))):,} tokens")


if __name__ == "__main__":
    main()
