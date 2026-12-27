"""OpenAI boundary with explicit local context and output budgets."""

import json
import os
from functools import lru_cache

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


def configured_model():
    load_dotenv()
    if os.getenv("RENTAL_ENABLE_MODEL") != "1" or not os.getenv("OPENAI_API_KEY"):
        raise ModelUnavailable("Model access is disabled. Configure a key and enable it locally.")
    model = os.getenv("OPENAI_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL
    if model != DEFAULT_MODEL:
        raise ModelUnavailable("Set OPENAI_MODEL=gpt-6.2-sol. This app has verified context limits for that model.")
    client = OpenAI(timeout=120, max_retries=0)

    def ask_model(schema, instructions, content):
        estimated_input = input_tokens(schema, instructions, content) + REQUEST_OVERHEAD
        if estimated_input > MAX_INPUT_TOKENS or estimated_input + OUTPUT_BUDGET > CONTEXT_WINDOW:
            raise ModelUnavailable("The legislation and question exceed the configured model context budget.")
        response = client.responses.parse(
            model=model,
            instructions=instructions,
            input=content,
            text_format=schema,
            max_output_tokens=OUTPUT_BUDGET,
            reasoning={"effort": "low"},
            truncation="disabled",
            store=False,
        )
        if response.status != "completed" or response.output_parsed is None:
            raise ModelUnavailable("The model returned no complete, structured result.")
        return response.output_parsed

    return ask_model
