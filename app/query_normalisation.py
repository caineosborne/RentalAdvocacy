"""Rewrite a question for retrieval without changing the question used for answering."""

from time import perf_counter

from openai import OpenAIError

from app.model import ModelUnavailable, configured_client, response_usage, utc_timestamp


NANO_MODEL = "gpt-5.4-nano"
STAGE = "Query normalisation"
PROMPT = """You are a query normalisation assistant for a Queensland residential tenancy law application.

Users will often describe rental and real estate situations using everyday language rather than the terminology used in legislation.

Rewrite the user's question into a search query that captures the underlying intent and relevant legal concepts.

Instructions:
- Preserve all material facts, dates, durations and circumstances.
- Focus on the underlying question rather than the literal wording.
- Where appropriate, include relevant legislative terminology and alternative expressions of the same concept.
- Preserve uncertainty and do not introduce unsupported assumptions.
- Capture all material aspects of the question, including secondary questions.
- Do not provide legal advice, answer the question or identify specific legislative sections.
- Return only the normalised search query.
"""


def normalise_question(question, measurements, *, enabled):
    if not enabled:
        return {"status": "disabled", "query": None, "usage": None}

    started_at, start = utc_timestamp(), perf_counter()
    try:
        response = configured_client().responses.create(
            model=NANO_MODEL, instructions=PROMPT, input=question,
            reasoning={"effort": "none"}, max_output_tokens=1536, timeout=10,
            service_tier="default", truncation="disabled", store=False,
        )
    except (OpenAIError, ModelUnavailable):
        usage = response_usage(None, NANO_MODEL, STAGE, perf_counter() - start, started_at)
        measurements.append(usage)
        return {"status": "fallback", "query": None, "usage": usage}

    usage = response_usage(response, NANO_MODEL, STAGE, perf_counter() - start, started_at)
    if "input_tokens" in usage:
        # Published Standard rates per million tokens for GPT-5.4 nano.
        cached = usage["cached_input_tokens"]
        cost = (usage["input_tokens"] - cached) * .20 + cached * .02 + usage["output_tokens"] * 1.25
        usage["estimated_usd"] = round(cost / 1_000_000, 9)
    measurements.append(usage)

    query = " ".join((response.output_text or "").split()) if response.status == "completed" else ""
    if not 1 <= len(query) <= 4000 or not any(character.isalnum() for character in query):
        return {"status": "fallback", "query": None, "usage": usage}
    status = "unchanged" if query.casefold() == " ".join(question.split()).casefold() else "used"
    return {"status": status, "query": query, "usage": usage}
