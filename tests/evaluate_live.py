"""Evaluate hybrid retrieval on synthetic questions and report measured API usage."""

import argparse
from dataclasses import replace
import json
import random
import sys
from pathlib import Path
from time import perf_counter

from dotenv import load_dotenv

from app.legislative_tools import LegislativeLookup, ToolLimits
from app.legislation import load_corpus
from app.references import load_reference_index
from app.model import configured_embeddings, configured_model, configured_model_id, utc_timestamp
from app.query_normalisation import normalise_question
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
        "provision_count_delta": len(current) - len(previous),
        "input_tokens_delta": report["input_tokens"] - usage_total(baseline.get("calls", []), "input_tokens"),
        "output_tokens_delta": report["output_tokens"] - usage_total(baseline.get("calls", []), "output_tokens"),
    }


def usage_total(calls, field):
    return sum(call.get(field, 0) for call in calls)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-paid", action="store_true", help="Allow billable calls for synthetic cases")
    parser.add_argument("--topic", action="append", help="Run only this topic (repeat to select multiple cases)")
    parser.add_argument("--refinement", action="store_true", help="Include Phase 1B.2 cases and outcome expectations")
    parser.add_argument("--base-sample", type=int, metavar="N", help="Randomly sample N of the new base questions")
    parser.add_argument("--matched", action="store_true", help="Run the ten Phase 1B.2 practical-answer benchmark cases")
    parser.add_argument("--paraphrases", action="store_true", help="Include unseen query-normalisation cases")
    parser.add_argument("--normalisation", choices=("on", "off"), help="Override query normalisation for this run")
    parser.add_argument("--report", type=Path, help="Save each completed case to a local JSON report")
    parser.add_argument("--baseline", type=Path, help="Optional saved baseline report as a JSON array")
    args = parser.parse_args()
    if not args.allow_paid:
        parser.error("This evaluation requires --allow-paid")
    cases = json.loads(Path(__file__).with_name("cases.json").read_text())
    if args.base_sample is not None:
        if args.refinement or args.matched or args.topic or args.paraphrases:
            parser.error("--base-sample selects its own questions")
        questions = json.loads(Path(__file__).with_name("cases_base.json").read_text())
        if not 1 <= args.base_sample <= len(questions):
            parser.error(f"--base-sample must be between 1 and {len(questions)}")
        chosen = random.sample(range(len(questions)), args.base_sample)
        cases = [{"topic": f"Base Q{index + 1:02}", "question": questions[index]} for index in chosen]
    if args.refinement or args.matched:
        refinement = json.loads(Path(__file__).with_name("cases_refinement.json").read_text())
        for case in cases:
            case["outcome"] = refinement["outcomes"].get(case["topic"], case["outcome"])
        matched_topics = {
            "Bond deduction and notice deadline", "Emergency repair contact and reimbursement",
            "Inspection tomorrow with uncertain notice date",
        }
        cases.extend(case for case in refinement["cases"] if not args.matched or case["topic"] in matched_topics)
    if args.paraphrases:
        cases.extend(json.loads(Path(__file__).with_name("cases_normalisation.json").read_text()))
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
    if args.normalisation is not None:
        settings = replace(settings, normalise_query=args.normalisation == "on")
    corpus = load_corpus()
    units = retrieval_units(corpus)
    reference_index = load_reference_index(corpus)
    tool_limits = ToolLimits.from_environment()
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
        normalisation = normalise_question(form.question.strip(), calls, enabled=settings.normalise_query)
        rewritten = (form.search_query(details, question=normalisation["query"])
                     if normalisation["status"] == "used" else None)
        ranking = {}
        candidates = hybrid_search(search_question, units, embed, settings, normalised_query=rewritten, trace=ranking)

        lookup = LegislativeLookup(search_question, units, reference_index, tool_limits)

        result = answer_question(form.question, candidates, ask, case_details=details, lookup=lookup)
        retrieved = [section["id"] for section in result["sections"]]
        expected_outcome = case.get("outcome")
        required = set(case.get("required", []))
        missing = sorted(required - set(retrieved))
        failures += bool(missing) or (expected_outcome is not None and result["outcome"] != expected_outcome)
        priced = [call["estimated_usd"] for call in calls if call["estimated_usd"] is not None]
        report = {
            "model": model, "method": settings.method,
            "run_started_at": run_started_at, "started_at": started_at, "finished_at": utc_timestamp(),
            "topic": case["topic"], "question": case["question"],
            "normalisation": normalisation, "search_ranking": ranking,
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
            "tool_calls": result.get("tool_calls", []),
            "evidence_ids": sorted({span["provision_id"] for row in result["rows"] for span in row["evidence"]}),
            "input_tokens": usage_total(calls, "input_tokens"),
            "output_tokens": usage_total(calls, "output_tokens"),
            "missing_from_candidates": sorted(required - candidates.keys()) if "required" in case else None,
            "missing_from_initial_selection": sorted(required - set(result.get("initial_ids", []))) if "required" in case else None,
            "missing_expected_provisions": missing if "required" in case else None, "outcome": result["outcome"],
            "expected_outcome": expected_outcome, "human_review_rubric": case.get("rubric"),
            "form": case.get("form", {}), "diagnostics": result.get("diagnostics", {}),
            "rows": result["rows"], "calls": calls,
            "elapsed_seconds": round(perf_counter() - start, 3),
            "estimated_total_usd": round(sum(priced), 9) if len(priced) == len(calls) else None,
        }
        report["baseline_comparison"] = compare_results(report, baseline.get(case["topic"]))
        reports.append(report)
        save_report()
        summary = f"{report['finished_at']} {model} | {case['topic']}: {result['outcome']}"
        if expected_outcome is not None:
            summary += f" (expected {expected_outcome}, {len(missing)} required provisions missed)"
        print(summary, file=sys.stderr, flush=True)
    run_finished_at = utc_timestamp()
    for report in reports:
        report["run_finished_at"] = run_finished_at
    save_report()
    if not args.report:
        print(json.dumps(reports, ensure_ascii=False, indent=2))
    return int(failures > 0)


if __name__ == "__main__":
    raise SystemExit(main())
