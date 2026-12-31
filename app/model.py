"""OpenAI boundary with explicit local context and output budgets."""

import json
import os
from datetime import UTC, datetime
from functools import lru_cache
from time import perf_counter

import tiktoken
from dotenv import load_dotenv
from openai import OpenAI

DEFAULT_MODEL = "gpt-6.1-terra"
# Standard USD per million tokens: input, cached input, output, 30m write, 12h write.
STANDARD_RATES = {
    "gpt-6-luna": ((.10, .01, .50, .125, .25), (.20, .02, .75, .25, .50)),
    "gpt-6.1-terra": ((1.0, .05, 5.0, 1.25, 2.50), (2.0, .10, 7.50, 2.50, 5.0)),
    "gpt-6.2-sol": ((2.0, .10, 10.0, 2.50, 5.0), (4.0, .20, 15.0, 5.0, 10.0)),
}
CONTEXT_WINDOW = 1_050_000
MAX_INPUT_TOKENS = 922_000
OUTPUT_BUDGET = 8_192
REQUEST_OVERHEAD = 4_096


class ModelUnavailable(Exception):
    pass


@lru_cache(maxsize=1)
def tokenizer():
    return tiktoken.get_encoding("o200k_base")


def input_tokens(schema, instructions, content):
    count = tokenizer().encode_ordinary
    return sum(len(count(part)) for part in (instructions, content, json.dumps(schema.model_json_schema())))


def configured_client():
    load_dotenv()
    if os.getenv("RENTAL_ENABLE_MODEL") != "1" or not os.getenv("OPENAI_API_KEY"):
        raise ModelUnavailable("Model access is disabled. Configure a key and enable it locally.")
    return OpenAI(timeout=120, max_retries=0)


def utc_timestamp():
    return datetime.now(UTC).isoformat(timespec="milliseconds")


def configured_model_id():
    return os.getenv("OPENAI_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL


def response_usage(response, model, stage, elapsed, started_at=None):
    usage = getattr(response, "usage", None)
    event = {
        "stage": stage, "model": model, "response_id": getattr(response, "id", None),
        "response_model": getattr(response, "model", None),
        "started_at": started_at, "finished_at": utc_timestamp(),
        "seconds": round(elapsed, 3), "estimated_usd": None,
        "service_tier": getattr(response, "service_tier", None),
    }
    if usage is None:
        return event
    details = usage.input_tokens_details
    cached = getattr(details, "cached_tokens", 0) or 0
    reasoning = getattr(usage.output_tokens_details, "reasoning_tokens", 0) or 0
    writes = getattr(details, "cache_write_tokens_details", None)
    half_hour = getattr(writes, "ttl_30m_tokens", 0) or 0
    twelve_hour = getattr(writes, "ttl_12h_tokens", 0) or 0
    uncached = usage.input_tokens - cached - half_hour - twelve_hour
    cost = None
    if model in STANDARD_RATES:
        short_rates, long_rates = STANDARD_RATES[model]
        rates = long_rates if usage.input_tokens > 272_000 else short_rates
        counts = (uncached, cached, usage.output_tokens, half_hour, twelve_hour)
        cost = round(sum(count * rate for count, rate in zip(counts, rates, strict=True)) / 1_000_000, 9)
    return {
        **event, "input_tokens": usage.input_tokens, "uncached_input_tokens": uncached,
        "cached_input_tokens": cached, "output_tokens": usage.output_tokens,
        "reasoning_tokens": reasoning, "cache_write_30m_tokens": half_hour,
        "cache_write_12h_tokens": twelve_hour, "estimated_usd": cost,
    }


def configured_embeddings(model, dimensions, measurements=None):
    client = configured_client()

    def embed(texts):
        started_at = utc_timestamp()
        start = perf_counter()
        response = client.embeddings.create(
            model=model, dimensions=dimensions, input=texts, encoding_format="float",
        )
        if measurements is not None:
            tokens = response.usage.prompt_tokens
            measurements.append({
                "stage": "Embedding", "model": model, "input_tokens": tokens,
                "response_model": getattr(response, "model", None),
                "started_at": started_at, "finished_at": utc_timestamp(),
                "cached_input_tokens": 0, "output_tokens": 0, "reasoning_tokens": 0,
                "seconds": round(perf_counter() - start, 3),
                "estimated_usd": round(tokens * .02 / 1_000_000, 9),
            })
        ordered = sorted(response.data, key=lambda item: item.index)
        if [item.index for item in ordered] != list(range(len(texts))):
            raise ModelUnavailable("The embedding response did not match the request.")
        return [item.embedding for item in ordered]

    return embed


def configured_model(measurements=None):
    client = configured_client()
    model = configured_model_id()
    known_model = model in STANDARD_RATES

    def ask_model(schema, instructions, content, *, retrieval_stage=None, stage_label=None):
        options = {"reasoning": {"effort": "low"}} if known_model else {}
        history = [{"role": "user", "content": content}] if retrieval_stage else content
        rounds = 0
        while True:
            tool_options = {}
            if retrieval_stage and retrieval_stage.limits.max_rounds and retrieval_stage.limits.max_calls:
                can_call = retrieval_stage.can_call and rounds < retrieval_stage.limits.max_rounds
                tool_options = {
                    "tools": retrieval_stage.tools,
                    "tool_choice": "auto" if can_call else "none",
                    "include": ["reasoning.encrypted_content"],
                }
            if known_model:
                payload = history if isinstance(history, str) else json.dumps(history, ensure_ascii=False)
                estimated_input = input_tokens(schema, instructions, payload + json.dumps(tool_options)) + REQUEST_OVERHEAD
                if estimated_input > MAX_INPUT_TOKENS or estimated_input + OUTPUT_BUDGET > CONTEXT_WINDOW:
                    raise ModelUnavailable("The legislation and question exceed the configured model context budget.")
            started_at = utc_timestamp()
            start = perf_counter()
            response = client.responses.parse(
                model=model, instructions=instructions, input=history, text_format=schema,
                max_output_tokens=OUTPUT_BUDGET, service_tier="default", truncation="disabled",
                store=False, **options, **tool_options,
            )
            if measurements is not None:
                measurements.append(response_usage(
                    response, model, stage_label or schema.__name__, perf_counter() - start, started_at,
                ))
            if response.status != "completed":
                raise ModelUnavailable("The model returned no complete, structured result.")
            calls = [item for item in response.output if item.type == "function_call"] if tool_options else []
            if not calls:
                if response.output_parsed is None:
                    raise ModelUnavailable("The model returned no complete, structured result.")
                return response.output_parsed
            if tool_options["tool_choice"] == "none":
                raise ModelUnavailable("The model requested retrieval beyond the configured limits.")

            # Replay reasoning and calls for stateless continuation. The server does not store the conversation.
            history = list(history)
            for item in response.output:
                history.append(item.model_dump(mode="json", exclude_none=True, exclude={
                    "parsed_arguments": True, "content": {"__all__": {"parsed"}},
                }))
            for call in calls:
                arguments = call.parsed_arguments
                history.append({
                    "type": "function_call_output", "call_id": call.call_id,
                    "output": retrieval_stage.invoke(call.name, arguments if isinstance(arguments, dict) else {}),
                })
            rounds += 1

    return ask_model
