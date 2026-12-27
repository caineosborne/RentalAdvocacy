"""Evaluate hybrid retrieval on synthetic questions and report measured API usage."""

import argparse
import json
from pathlib import Path
from time import perf_counter

from dotenv import load_dotenv

from app.legislation import load_corpus
from app.model import configured_embeddings, configured_model
from app.retrieval import DIMENSIONS, EMBEDDING_MODEL, RetrievalSettings, hybrid_search, retrieval_units
from app.workflow import answer_question


def compare_results(report, baseline):
    """Compare with saved baseline output without making a full-context call."""
    if baseline is None:
        return None
    current, previous = set(report["retrieved"]), set(baseline["retrieved"])
    return {
        "hybrid_only": sorted(current - previous),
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
    parser.add_argument("--topic", help="Run only the case with this topic")
    parser.add_argument("--baseline", type=Path, help="Optional saved full-context report as a JSON array")
    args = parser.parse_args()
    if not args.allow_paid:
        parser.error("This evaluation requires --allow-paid")
    cases = json.loads(Path(__file__).with_name("cases.json").read_text())
    if args.topic:
        cases = [case for case in cases if case["topic"] == args.topic]
        if not cases:
            parser.error("Unknown topic")
    baseline = {
        item["topic"]: item for item in json.loads(args.baseline.read_text())
    } if args.baseline else {}
    load_dotenv()
    settings = RetrievalSettings.from_environment()
    units = retrieval_units(load_corpus())
    reports = []
    failures = 0
    for case in cases:
        start = perf_counter()
        calls = []
        ask = configured_model(calls)
        embed = configured_embeddings(EMBEDDING_MODEL, DIMENSIONS, calls) if settings.method == "hybrid" else None
        candidates = hybrid_search(case["question"], units, embed, settings)
        result = answer_question(case["question"], candidates, ask)
        retrieved = [section["id"] for section in result["sections"]]
        required = set(case["required"])
        missing = sorted(required - set(retrieved))
        failures += bool(missing) or result["outcome"] != case["outcome"]
        priced = [call["estimated_usd"] for call in calls if call["estimated_usd"] is not None]
        report = {
            "method": settings.method, "topic": case["topic"], "question": case["question"],
            "candidate_ids": list(candidates), "retrieved": retrieved,
            "missing_from_candidates": sorted(required - candidates.keys()),
            "missing_expected_provisions": missing, "outcome": result["outcome"],
            "expected_outcome": case["outcome"], "human_review_rubric": case["rubric"],
            "rows": result["rows"], "calls": calls,
            "elapsed_seconds": round(perf_counter() - start, 3),
            "estimated_total_usd": round(sum(priced), 9) if len(priced) == len(calls) else None,
        }
        report["baseline_comparison"] = compare_results(report, baseline.get(case["topic"]))
        reports.append(report)
    print(json.dumps(reports, ensure_ascii=False, indent=2))
    return int(failures > 0)


if __name__ == "__main__":
    raise SystemExit(main())
