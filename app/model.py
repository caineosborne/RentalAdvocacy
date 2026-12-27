"""OpenAI boundary with explicit local context and output budgets."""

import json
import os
from functools import lru_cache
from time import perf_counter

import tiktoken
from dotenv import load_dotenv
from openai import OpenAI

DEFAULT_MODEL = "gpt-6.2-sol"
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


def response_usage(response, model, stage, elapsed):
    usage = getattr(response, "usage", None)
    event = {
        "stage": stage, "model": model, "response_id": getattr(response, "id", None),
        "seconds": round(elapsed, 3), "estimated_usd": None,
        "service_tier": getattr(response, "service_tier", None),
    }
    if usage is None:
        return event
    details = usage.input_tokens_details
    cached = getattr(details, "cached_tokens", 0) or 0
    reasoning = getattr(usage.output_tokens_details, "reasoning_tokens", 0) or 0
    # Standard US dollar list rates per million tokens for GPT-6.2 Sol.
    long_context = usage.input_tokens > 272_000
    input_rate, cached_rate, output_rate = (4.0, .20, 15.0) if long_context else (2.0, .10, 10.0)
    writes = getattr(details, "cache_write_tokens_details", None)
    half_hour = getattr(writes, "ttl_30m_tokens", 0) or 0
    twelve_hour = getattr(writes, "ttl_12h_tokens", 0) or 0
    uncached = usage.input_tokens - cached - half_hour - twelve_hour
    cost = (uncached * input_rate + cached * cached_rate + usage.output_tokens * output_rate
            + half_hour * (5 if long_context else 2.5)
            + twelve_hour * (10 if long_context else 5)) / 1_000_000
    return {
        **event, "input_tokens": usage.input_tokens, "uncached_input_tokens": uncached,
        "cached_input_tokens": cached, "output_tokens": usage.output_tokens,
        "reasoning_tokens": reasoning, "cache_write_30m_tokens": half_hour,
        "cache_write_12h_tokens": twelve_hour, "estimated_usd": round(cost, 9),
    }


def configured_embeddings(model, dimensions, measurements=None):
    client = configured_client()

    def embed(texts):
        start = perf_counter()
        response = client.embeddings.create(
            model=model, dimensions=dimensions, input=texts, encoding_format="float",
        )
        if measurements is not None:
            tokens = response.usage.prompt_tokens
            measurements.append({
                "stage": "Embedding", "model": model, "input_tokens": tokens,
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
    model = os.getenv("OPENAI_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL
    if model != DEFAULT_MODEL:
        raise ModelUnavailable("Set OPENAI_MODEL=gpt-6.2-sol. This app has verified context limits for that model.")

    def ask_model(schema, instructions, content):
        estimated_input = input_tokens(schema, instructions, content) + REQUEST_OVERHEAD
        if estimated_input > MAX_INPUT_TOKENS or estimated_input + OUTPUT_BUDGET > CONTEXT_WINDOW:
            raise ModelUnavailable("The legislation and question exceed the configured model context budget.")
        start = perf_counter()
        response = client.responses.parse(
            model=model,
            instructions=instructions,
            input=content,
            text_format=schema,
            max_output_tokens=OUTPUT_BUDGET,
            reasoning={"effort": "low"},
            service_tier="default",
            truncation="disabled",
            store=False,
        )
        if measurements is not None:
            measurements.append(response_usage(response, model, schema.__name__, perf_counter() - start))
        if response.status != "completed" or response.output_parsed is None:
            raise ModelUnavailable("The model returned no complete, structured result.")
        return response.output_parsed

    return ask_model
