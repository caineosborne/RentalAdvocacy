"""Evaluate hybrid retrieval on synthetic questions and report measured API usage."""

import argparse
import json
import sys
from pathlib import Path
from time import perf_counter

from dotenv import load_dotenv

from app.enrichment import EnrichmentSettings, enrich_context
from app.legislation import load_corpus
from app.references import load_reference_index
from app.model import configured_embeddings, configured_model, configured_model_id, utc_timestamp
from app.retrieval import DIMENSIONS, EMBEDDING_MODEL, RetrievalSettings, hybrid_search, retrieval_units
from app.tenancy import Question
from app.workflow import answer_question


def compare_results(report, baseline):
    """Compare with saved baseline output without making a full-context call."""
    if baseline is None:
        return None
    current, previous = set(report["retrieved"]), set(baseline["retrieved"])
    return {
        "new_only": sorted(current - previous),
        "baseline_only": sorted(previous - current),
        "baseline_missing_expected_provisions": baseline.get("missing_expected_provisions"),
        "baseline_outcome": baseline.get("outcome"),
        "baseline_calls": baseline.get("calls"),
        "baseline_estimated_total_usd": baseline.get("estimated_total_usd"),
        "baseline_elapsed_seconds": baseline.get("elapsed_seconds"),
        "baseline_rows": baseline.get("rows"),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-paid", action="store_true", help="Allow billable calls for synthetic cases")
    parser.add_argument("--topic", action="append", help="Run only this topic (repeat to select multiple cases)")
    parser.add_argument("--refinement", action="store_true", help="Include Phase 1B.2 cases and outcome expectations")
    parser.add_argument("--report", type=Path, help="Save each completed case to a local JSON report")
    parser.add_argument("--baseline", type=Path, help="Optional saved Phase 1A or full-context report as a JSON array")
    args = parser.parse_args()
    if not args.allow_paid:
        parser.error("This evaluation requires --allow-paid")
    cases = json.loads(Path(__file__).with_name("cases.json").read_text())
    if args.refinement:
        refinement = json.loads(Path(__file__).with_name("cases_refinement.json").read_text())
        for case in cases:
            case["outcome"] = refinement["outcomes"].get(case["topic"], case["outcome"])
        cases.extend(refinement["cases"])
    if args.topic:
        unknown = set(args.topic) - {case["topic"] for case in cases}
        if unknown:
            parser.error("Unknown topics: " + ", ".join(sorted(unknown)))
        cases = [case for case in cases if case["topic"] in args.topic]
    baseline = {
        item["topic"]: item for item in json.loads(args.baseline.read_text())
    } if args.baseline else {}
    load_dotenv()
    model = configured_model_id()
    run_started_at = utc_timestamp()
    settings = RetrievalSettings.from_environment()
    corpus = load_corpus()
    units = retrieval_units(corpus)
    reference_index = load_reference_index(corpus)
    enrichment_settings = EnrichmentSettings.from_environment()
    reports = []
    failures = 0
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        with args.report.open("x", encoding="utf-8") as file:
            file.write("[]\n")

    def save_report():
        if args.report:
            temporary = args.report.with_suffix(".json.tmp")
            temporary.write_text(json.dumps(reports, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            temporary.replace(args.report)

    for case in cases:
        started_at = utc_timestamp()
        start = perf_counter()
        print(f"{started_at} {model} | Starting {case['topic']}", file=sys.stderr, flush=True)
        calls = []
        ask = configured_model(calls)
        embed = configured_embeddings(EMBEDDING_MODEL, DIMENSIONS, calls) if settings.method == "hybrid" else None
        form = Question(question=case["question"], **case.get("form", {}))
        details = form.case_details()
        search_question = form.search_query(details)
        candidates = hybrid_search(search_question, units, embed, settings)

        def enrich(selected):
            return enrich_context(search_question, selected, corpus, units, reference_index, enrichment_settings)

        result = answer_question(form.question, candidates, ask, case_details=details, enrich=enrich)
        retrieved = [section["id"] for section in result["sections"]]
        required = set(case["required"])
        missing = sorted(required - set(retrieved))
        failures += bool(missing) or result["outcome"] != case["outcome"]
        priced = [call["estimated_usd"] for call in calls if call["estimated_usd"] is not None]
        report = {
            "model": model, "method": settings.method,
            "run_started_at": run_started_at, "started_at": started_at, "finished_at": utc_timestamp(),
            "topic": case["topic"], "question": case["question"],
            "candidate_ids": list(candidates), "retrieved": retrieved,
            "initial_ids": result.get("initial_ids", []),
            "procedure_provisions": [
                section["id"] for section in result["sections"] if section["provenance"]["method"] == "procedure"
            ],
            "added_provisions": {
                section["id"]: section["provenance"]
                for section in result["sections"] if section["id"] not in result.get("initial_ids", [])
            },
            "dependencies": result["dependencies"],
            "missing_from_candidates": sorted(required - candidates.keys()),
            "missing_from_initial_selection": sorted(required - set(result.get("initial_ids", []))),
            "missing_expected_provisions": missing, "outcome": result["outcome"],
            "expected_outcome": case["outcome"], "human_review_rubric": case["rubric"],
            "form": case.get("form", {}), "diagnostics": result.get("diagnostics", {}),
            "rows": result["rows"], "calls": calls,
            "elapsed_seconds": round(perf_counter() - start, 3),
            "estimated_total_usd": round(sum(priced), 9) if len(priced) == len(calls) else None,
        }
        report["baseline_comparison"] = compare_results(report, baseline.get(case["topic"]))
        reports.append(report)
        save_report()
        print(
            f"{report['finished_at']} {model} | {case['topic']}: {result['outcome']} "
            f"(expected {case['outcome']}, {len(missing)} required provisions missed)",
            file=sys.stderr, flush=True,
        )
    run_finished_at = utc_timestamp()
    for report in reports:
        report["run_finished_at"] = run_finished_at
    save_report()
    if not args.report:
        print(json.dumps(reports, ensure_ascii=False, indent=2))
    return int(failures > 0)


if __name__ == "__main__":
    raise SystemExit(main())
