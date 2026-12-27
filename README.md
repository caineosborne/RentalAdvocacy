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

Open <http://127.0.0.1:8000/>. To enable live questions, set `OPENAI_API_KEY` and `RENTAL_ENABLE_MODEL=1` in your local `.env`. The app reads `OPENAI_MODEL` and defaults to `gpt-6.2-sol`. Phase 1A supports this model for the full-corpus workflow. Each hybrid question makes one embedding request and up to three billable LLM requests. Expand **Token usage and estimated cost** to see individual calls. The app sends questions to OpenAI with response storage disabled and does not log their contents. Leave out identifying details. The first token count may download the public tokenizer vocabulary.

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

## Build the retrieval index

After configuring your API key, build the index once as the final step of legislative ingestion.

```sh
uv run --no-project python -m app.retrieval --allow-paid
```

The command sends only public legislative text and structural headings to OpenAI's [text-embedding-3-small](https://developers.openai.com/api/docs/models/text-embedding-3-small). The initial 1,383 units use about 264,740 embedding input tokens, or US$0.0053 at the published Standard rate. The generated NumPy index is local and ignored by Git. Rerun the command after updating the snapshots. Identical embedding inputs reuse their stored vectors. A missing or stale index stops hybrid retrieval with a setup message before making a question embedding request.

`RENTAL_RETRIEVAL_METHOD=hybrid` is the default. Use `keyword` for a keyword-only comparison or while setting up the index. The environment settings in `.env.example` control each search's candidate count, score threshold and the final candidate limit. The initial limits are 24 semantic matches, 24 keyword matches and up to 36 combined candidates.

## How answers are built

1. Hybrid retrieval embeds the question, ranks local legislative units by cosine similarity, and ranks headings and text by BM25. Explicit references are prioritised, and the two ranked lists are merged by provision ID.
2. The model sees only the ranked candidates and selects the directly relevant provisions. Expand **Retrieval candidates** to see everything it considered and why it ranked.
3. Python retrieves the selected legislative text and assigns excerpt line numbers. Natural retrieval units include Act and Regulation sections, schedule clauses and individual dictionary entries.
4. The model drafts claims using those numbered lines. Python copies the exact evidence text, rejects invalid spans and sends the draft to a separate evidence review. Unsupported claims are withheld.

The usage panel reports the provider's token counts by call, including cached input and reasoning tokens. Reasoning tokens are included in billed output and are counted only once. Dollar figures are estimates using published [GPT-6.2 Sol rates](https://developers.openai.com/api/docs/models/gpt-6.2-sol) and embedding rates. They are not invoice totals. The app does not send full-corpus selection requests. The original 250,973-token selection workflow is preserved at the local Git tag `phase-1a-full-context`.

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

Use `--topic 'Pet'` for one case. The JSON report includes candidates, selected provision IDs, expected provisions missing at each stage, claim evidence for the human rubric, API token usage by call, estimated cost and end-to-end time. Use `--baseline PATH` to compare against an existing full-context report supplied as a JSON array keyed by case topic. Differences in provisions and outcomes should be checked against the authoritative sources and the rubric. The current runner only makes requests with the configured retrieval method. Offline tests do not establish live retrieval or interpretation accuracy.

See [PROJECT.md](PROJECT.md) for the project brief and [ROADMAP.md](ROADMAP.md) for phase status.
