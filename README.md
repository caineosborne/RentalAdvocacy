# Queensland Rental Law Assistant

A local prototype for asking questions about Queensland rental legislation and inspecting the statutory evidence for each claim. Phase 1B.2, Humanise the Response, is in progress. See the [development roadmap](ROADMAP.md).

## Run locally

Use [uv](https://docs.astral.sh/uv/) and Python 3.15.

```sh
uv python install 3.15
uv venv --python 3.15
uv pip install -r requirements.txt
test -e .env || cp .env.example .env
uv run --no-project uvicorn app.main:app --reload
```

Open <http://127.0.0.1:8000/>. To enable live questions, set `OPENAI_API_KEY` and `RENTAL_ENABLE_MODEL=1` in your local `.env`. Set `OPENAI_MODEL` to a model available to your OpenAI project that supports text input and Structured Outputs in the Responses API. It defaults to `gpt-6.1-terra`. Restart the app after changing `.env`. Your shell environment takes precedence over `.env`. Each hybrid question makes one embedding request and separate model requests for selection, interpretation and review, with extra calls for tool continuations or an evidence correction. Query normalisation adds one GPT-5.4 nano request by default. Set `RENTAL_NORMALISE_QUERY=0` to use only the original query. Expand the usage panel to see individual calls. The app sends questions to OpenAI with response storage disabled and does not write query text to server logs. Leave out identifying details. The first token count may download the public tokenizer vocabulary.

The app is for Queensland tenants. The page puts the question and optional tenancy details first, followed by the validated answer, practical next steps and material exceptions. Inline citations jump to the full provision. Below the answer are the interpretation and assumptions, all retrieved legislation, and the collapsed technical candidate list.

The agreement signing, commencement and end dates remain unknown unless supplied. The app uses the Queensland date for relative timing. Unless your question or optional details indicate otherwise, the working scenario is a current or prospective matter under an ordinary private residential tenancy. Fixed-term and periodic status are considered where they affect the answer. “Not sure” is preserved as uncertainty. A historical question may need a version outside the stored snapshots.

## Inspect retrieval in QA

Open **Retrieval QA** from the home page or visit <http://127.0.0.1:8000/qa>. Submit a test question and expand the stage you want to inspect.

- **01 · Question and tenancy details** shows the original search query, the Nano rewrite, its token counts, estimated cost and latency. It also shows when normalisation was disabled, returned an equivalent query, or fell back to the original.
- **02 · Find potentially relevant provisions** shows each search's ranking and the merged shortlist sent to selection. Expand a candidate for its text or copy the provision headings for a UAT note.
- Compare **Choose what goes into the first draft**, **Draft the answer and look up more evidence**, and **Review the claims against the evidence** to see which provisions each stage received. The **Tenant answer** panel shows the approved output from the same run.

For a manual A/B check, run the same question and tenancy details with `RENTAL_NORMALISE_QUERY=0` and `RENTAL_NORMALISE_QUERY=1`. Restart the app between settings. Check that the rewrite preserves the facts and each part of the question, then compare the merged shortlist, the approved answer and total usage. The live pair so far improved coverage of reletting costs but lost the notice-period detail. [Query normalisation evaluation](EVALUATION.md#query-normalisation-uat)

OpenAI lists GPT-5.4 Nano for shutdown on 1 April 2027. If the model becomes unavailable, search falls back to the original query. [OpenAI deprecation schedule](https://developers.openai.com/api/docs/deprecations)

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

1. Nano rewrites the question for search. Hybrid retrieval runs BM25 and embedding search independently for the original and rewritten queries, with the embeddings sent in one batch. The two results are merged by reciprocal rank and deduplicated by provision ID within the existing candidate limit. Original explicit references and procedure provisions keep their priority. If Nano fails or repeats the same query, the app searches once with the original. The QA view shows the normalised query, both rankings and the Nano call's usage and timing for the current run.
2. The model sees only the ranked candidates and selects the directly relevant provisions. Expand **Retrieval candidates** to see everything it considered and why it ranked.
3. Python supplies the selected provisions with a small set of mandatory dependencies and compact reference leads. The interpretation model can request full provisions, scoped definitions or reference IDs from the local index.
4. The model drafts express rules and supported interpretations using numbered legislative lines. Python copies exact evidence, rejects invalid spans and sends the draft, cited provisions and reference leads to a separate evidence review. Review can request more context within its own budget. Unsupported claims are withheld individually. The answer leads with the common-case result and what the renter can do next. Optional recordkeeping tips are checked separately and shown alongside the steps they support.

The usage panel reports the provider's token counts by call, including cached input and reasoning tokens. Billed output already includes reasoning tokens. Cost estimates use the published Standard rates for GPT-6.1 Terra, GPT-6.2 Sol, GPT-6 Luna, GPT-5.4 Nano and embeddings. The provider checks context limits for answer models without a local rate and context configuration. Requests disable truncation. The original full-corpus selection workflow is preserved at Git revision `0fca7ba`. [Standard rates](https://developers.openai.com/api/docs/pricing) · [Nano rates](https://developers.openai.com/api/docs/models/gpt-5.4-nano)

The app has only the two displayed consolidations. A material missing provision, fact or outside source may prevent a conclusion. Model review can miss errors even when citations and excerpts are exact.

## On-demand legislative retrieval

Ingestion generates `data/processed/references.json` from the two stored HTML snapshots. It indexes forward and reverse references, scoped definition anchors and structural membership. Reprocessing the snapshots regenerates the index. Existing embeddings can be reused when the retrieval-unit text stays the same.

The tools expose numbered Act and Regulation sections, schedule clauses and individual dictionary entries using the existing provision IDs. They retain the source ID, authority classification, version and publisher URL. Definition lookups prefer the nearest applicable scope. Dictionary signposts identify the provision to read next. Reference lookups return leads without supplying their full text. Legislative coverage stays limited to the local snapshots.

Each stage has its own limits in `.env.example`. By default each stage can execute four tool calls in two rounds, add six provisions within an estimated 2,400-token retrieval budget, and display up to eight leads per reference lookup. Selected material and its fixed mandatory dependencies are supplied before optional retrieval. Optional requests that would exceed the budget return a limit status. A tool continuation can incur an additional model call and replay previous context. The diagnostics record the stage, returned IDs and results. Approved evidence links resolve against the exact text available to interpretation.

## Test and evaluate

```sh
uv run --no-project pytest -q
```

The offline tests check snapshot reproduction, lookup, evidence spans, fail-closed review behavior and the question route with scripted model responses. [Baseline cases](tests/cases.json) and [refinement cases](tests/cases_refinement.json) include expected citations and interpretation rubrics for human review. [EVALUATION.md](EVALUATION.md) summarises the measured results.

With paid requests authorized and configured, run the synthetic cases from the project root.

```sh
PYTHONPATH=. uv run --no-project python tests/evaluate_live.py --allow-paid
```

Add `--matched --baseline data/index/phase1b2-humanise-latest.json` for the ten matched Phase 1B.2 cases. Use `--topic 'Pet'` for one case or repeat `--topic` for a subset. Add `--refinement` for the additional cases and the Phase 1B.2 outcome expectations. Use `--report data/index/report-name.json` to save each completed case as the run progresses. The older fixture expectations and reports are preserved. Progress output includes UTC timestamps and the configured model ID. The JSON report records UTC timestamps for the run, each case and each API call, and records the model returned by OpenAI when available. It also includes candidates, initial selections, enriched provisions and their provenance, unresolved dependencies, expected provisions missing at each stage, claim evidence for the human rubric, API token usage by call, estimated cost and end-to-end time. Use `--baseline PATH` to compare against an earlier saved report supplied as a JSON array with a topic field per case. Differences in provisions and outcomes should be checked against the authoritative sources and the rubric. The current runner only makes requests with the configured retrieval method. Offline tests do not establish live retrieval or interpretation accuracy.

The [new base questions](tests/cases_base.json) can be sampled with `--base-sample 5`. The report records the sampled question numbers and exact wording. These questions have no scored expectations yet. Use `--paraphrases` to include [query normalisation cases](tests/cases_normalisation.json) with review rubrics. Run the same cases with `--normalisation off` and `--normalisation on`, using a separate `--report` path for each run. The JSON records both rankings, Nano usage, final evidence, approved answer rows and total latency.

See [PROJECT.md](PROJECT.md) for the project brief and [ROADMAP.md](ROADMAP.md) for phase status.
