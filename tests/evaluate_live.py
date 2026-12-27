"""Run the fixed synthetic cases and print claims for human interpretation review."""

import argparse
import json
from pathlib import Path

from app.legislation import load_corpus
from app.model import configured_model
from app.workflow import answer_question


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-paid", action="store_true", help="Allow billable calls for synthetic cases")
    parser.add_argument("--topic", help="Run only the case with this topic")
    args = parser.parse_args()
    if not args.allow_paid:
        parser.error("This evaluation requires --allow-paid")
    cases = json.loads(Path(__file__).with_name("cases.json").read_text())
    if args.topic:
        cases = [case for case in cases if case["topic"] == args.topic]
        if not cases:
            parser.error("Unknown topic")
    corpus = load_corpus()
    ask = configured_model()
    failures = 0
    for case in cases:
        result = answer_question(case["question"], corpus, ask)
        retrieved = [section["id"] for section in result["sections"]]
        missing = sorted(set(case["required"]) - set(retrieved))
        outcome = result["outcome"]
        failures += bool(missing) or outcome != case["outcome"]
        print(json.dumps({
            "topic": case["topic"], "question": case["question"], "retrieved": retrieved,
            "missing_expected_provisions": missing, "outcome": outcome,
            "expected_outcome": case["outcome"], "human_review_rubric": case["rubric"],
            "rows": result["rows"],
        }, ensure_ascii=False, indent=2))
    return int(failures > 0)


if __name__ == "__main__":
    raise SystemExit(main())
