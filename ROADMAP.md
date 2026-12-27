# Roadmap

- **Phase 0 — Project initialisation:** minimal application, documentation, environment and tests. Ready for review.
- **Phase 1A — Legislative retrieval and interpretation:** local private prototype implemented. Both official consolidations are ingested, and the 250,973-token corpus fits the configured model budget. The interface displays retrieved provisions, interpretation and evidence-linked answers. Offline tests cover the workflow with scripted model responses. Live retrieval and human interpretation evaluation are pending paid API authorization.
- **Phase 1A — Hybrid retrieval:** local embedding index, BM25 and semantic rank fusion, explicit section matches, a collapsed candidate list, and per-call API token and cost reporting. The original full-context implementation is tagged locally for reference. The first seven-question live run found all eight expected provisions in the candidate and selected sets. Five outcomes exactly matched expectations. The pet and lease-break cases returned partial answers and need review before treating the benchmark as passing. The run used an estimated US$0.3326 across 26 calls. A paid full-context comparison was not run.
- **Phase 1B — Legislative context enrichment:** resolve internal references, definitions and related provisions; limited testing.
- **Phase 1C — Conversational follow-up:** maintain structured facts and reassess conclusions; public beta only after satisfactory validation and legal review.
- **Phase 2 — Wider legislative coverage:** explicit external references, then possible implicit dependencies.
- **Phase 3 — Case law:** staged investigation of published tribunal decisions, appeals and judgments.

Phases 2 and 3 are independent. See PROJECT.md for requirements, acceptance criteria and scope.
