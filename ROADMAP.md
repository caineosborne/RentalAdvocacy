# Rental Advocacy – Development Roadmap

## Phase 1A – Deterministic Legislation Processing

**Complete**

- Extract and structure legislation.
- Maintain clause hierarchy and source traceability.
- Identify definitions and legislative cross-references.

## Phase 1B – Retrieval and Response

### 1B.1 – Core RAG Architecture

**Complete**

- Retrieve relevant legislative provisions.
- Resolve forward and reverse references.
- Retrieve relevant definitions.
- Generate grounded answers with legislative citations.
- Normalise search queries with Nano and merge both searches within the existing candidate limit. The QA view exposes both rankings. Broader paraphrase coverage remains a UAT task after the first paired test. [Query normalisation evaluation](EVALUATION.md#query-normalisation-uat)

### 1B.2 – Humanise the Response

**In progress**

- Separate **What should I do?** from **What does the law say?**
- Lead with practical, actionable guidance.
- Apply the 80/20 principle.
- Reduce unnecessary qualifications and legalistic language.
- Balance reasonable assumptions against unsupported conclusions.
- Retest using the existing 10-question test suite.

## Phase 1C – Conversational Q&A

- Enable follow-up questions.
- Retain relevant conversational context.
- Allow clarification of the user's circumstances.
- Retrieve additional legislative provisions where necessary.
- Avoid unnecessary repetition and retrieval.

## Phase 1D – Paired Clauses Management

### 1D.1 – Visibility

- Expose existing manually configured clause pairings.
- Identify additional clauses frequently retrieved together.

### 1D.2 – Manual Management

- Provide an interface to review, add, amend and remove clause pairings.
- Maintain an auditable record of changes.

### 1D.3 – Automated Improvement

- Monitor recurring on-demand clause retrieval.
- Consider automatically pairing clauses retrieved in at least 75% of relevant queries, with a minimum of five observations.
- Validate automated pairings against retrieval quality.

## Phase 1E – Model and Cost Optimisation

Previously **1B.3**.

- Review model selection across the complete workflow.
- Identify opportunities to use cheaper models.
- Reduce redundant retrieval and token consumption.
- Benchmark accuracy, cost and response time.
- Target US$0.01 per query, including follow-up questions.

On-demand legislative retrieval is already implemented. The completed benchmark was recorded under the previous phase number. [Matched benchmark and targeted retest](EVALUATION-1B3.md)

## Phase 2 – QCAT Decisions

- Confirm source licensing and permitted ingestion methods.
- Develop the ingestion and processing pipeline.
- Incorporate relevant decisions alongside legislation.
- Clearly distinguish legislative requirements from tribunal interpretations.
- Extend the testing framework.

## Phase 3 – Wider Legislation

- Identify relevant supporting Queensland legislation.
- Expand the legislative knowledge base.
- Develop cross-legislation retrieval and reasoning.
