# Queensland Rental Law Assistant

A local Phase 1A prototype for asking questions about Queensland rental legislation and inspecting the statutory evidence for each claim.

## Run locally

Use [uv](https://docs.astral.sh/uv/) and Python 3.15.

```sh
uv python install 3.15
uv venv --python 3.15
uv pip install -r requirements.txt
cp .env.example .env
uv run --no-project uvicorn app.main:app --reload
```

Open <http://127.0.0.1:8000/>. To enable live questions, set `OPENAI_API_KEY` and `RENTAL_ENABLE_MODEL=1` in your local `.env`. The app reads `OPENAI_MODEL` and defaults to `gpt-6.2-sol`. Phase 1A supports this model for the full-corpus workflow. Each question can make up to three billable requests. The app sends questions to OpenAI with response storage disabled and does not log their contents. Leave out identifying details. The first token count may download the public tokenizer vocabulary.

## Legislative snapshots

| Queensland Legislation source | Consolidation | Retrieved | Original commencement |
| --- | --- | --- | --- |
| [Residential Tenancies and Rooming Accommodation Act 2008](https://www.legislation.qld.gov.au/view/whole/html/inforce/2026-08-17/act-2008-073) | 17 August 2026 | 28 December 2026 | Certain provisions on 30 April 2009 and most on 1 July 2009 ([legislative history](https://www.legislation.qld.gov.au/view/whole/html/current/act-2008-073/lh)) |
| [Residential Tenancies and Rooming Accommodation Regulation 2025](https://www.legislation.qld.gov.au/view/whole/html/inforce/2026-09-01/sl-2025-0089) | 1 September 2026 | 28 December 2026 | 1 September 2025 (s 2) |

Original HTML is in `data/raw/`. Generated lookup files in `data/processed/` include the source digest, version and retrieval date. The parser keeps publication order, hierarchy, paragraph markers and nesting, schedule clauses, definition anchors, hyperlinks and table cell boundaries. Text renders with normalized whitespace and without editorial amendment history. The original formatting and nontext formula are available through the official source links. This corpus is a pair of snapshots. Earlier events may require a different version.

Rebuild from the bundled snapshots using their actual retrieval date.

```sh
uv run --no-project python -m app.legislation --retrieved-on 2026-12-28
```

To update both snapshots from the official current pages, run `uv run --no-project python -m app.legislation --download --retrieved-on YYYY-MM-DD` with the actual Queensland retrieval date. Review changes in source structure and update version-specific test expectations when the instruments change.

## How answers are built

1. The model reads the full processed text and selects provision IDs.
2. Python resolves these IDs to the stored source text and assigns line numbers.
3. The model drafts individual statements, citing line spans for every legal claim.
4. Python rejects invalid citations and copies evidence from the stored text. A separate model call reviews whether that evidence supports the whole claim, including conditions and exceptions. Unsupported claims are withheld and the app can give a partial answer or abstain.

The full selection corpus is **250,973 tokens** with `o200k_base`, including provision identifiers and headings. The app estimates request tokens locally using `o200k_base`, with 8,192 output tokens and 4,096 tokens reserved for request framing. The estimate fits GPT-6.2 Sol’s documented [922,000-token input limit and 1,050,000-token context window](https://developers.openai.com/api/docs/models/gpt-6.2-sol). Provider accounting and account rate limits still apply. Context fit does not measure retrieval accuracy.

The app has only the two displayed consolidations. A material missing provision, fact or outside source may prevent a conclusion. Model review can miss errors even when citations and excerpts are exact.

## Test and evaluate

```sh
uv run --no-project pytest -q
```

The offline tests check snapshot reproduction, lookup, evidence spans, fail-closed review behavior and the question route with scripted model responses. [Evaluation cases](tests/cases.json) include expected citations and interpretation rubrics for human review.

With paid requests authorized and configured, run the synthetic cases from the project root.

```sh
PYTHONPATH=. uv run --no-project python tests/evaluate_live.py --allow-paid
```

Use `--topic 'Pet'` for one case. The runner checks expected retrieval coverage and outcome and prints claims with exact supporting lines for human assessment against the rubrics. Offline tests do not establish live retrieval or interpretation accuracy.

See [PROJECT.md](PROJECT.md) for the project brief and [ROADMAP.md](ROADMAP.md) for phase status.
