
# Queensland Rental Law Assistant

## 1. Project Objective

Build a Queensland rental legislation research assistant for residential tenants. It helps people understand their rights, obligations and practical options in plain Australian English, while keeping the reasoning and legislative evidence visible.

The current implementation is a single-question local prototype through Phase 1B.2. It uses two official legislative snapshots and does not resolve questions that require outside sources or unavailable historical versions. [ROADMAP.md](ROADMAP.md) records current status and [EVALUATION.md](EVALUATION.md) records the measured benchmark results.

## 2. Fundamental Design Principles

### 2.1 Traceability — Primary Product Requirement

Traceability is the most important requirement of this application and its primary differentiator from a general-purpose AI chatbot.

**Every substantive legal claim, conclusion, instruction, recommendation or piece of guidance must be directly traceable to an authoritative legislative source.**

The application must demonstrate:

- What legislation was used.
- Which specific provisions support each conclusion.
- How those provisions have been interpreted.
- Which facts and assumptions underpin the interpretation.
- Whether any exceptions or conditions apply.
- Where uncertainty remains.

It is not sufficient to provide a list of legislative references alongside an answer. There must be an explicit relationship between each substantive claim and the legislation supporting it.

For an active house fire, the app can also show fixed emergency guidance from the Queensland Fire Department. It appears ahead of rental advice and is presented as safety guidance.

The application must distinguish between:

| Classification | Description |
|---|---|
| Legislative requirement | Something explicitly stated in legislation |
| Legislative interpretation | A conclusion derived from one or more provisions |
| User-provided fact | Information supplied by the user |
| Assumption | An unconfirmed fact used in the interpretation |
| Uncertainty | Something that cannot reliably be determined |
| External dependency | Something requiring sources outside the current corpus |

The LLM must not:

- Guess legislative requirements.
- Invent legislative provisions or citations.
- Fill gaps using its general knowledge of rental law.
- Present common practice as a legislative requirement.
- Provide unsupported legal instructions or recommendations.
- Present an uncertain interpretation as an established fact.

If the available legislation does not support a conclusion, the application must explicitly acknowledge this.

**An incomplete but supported answer is preferable to a comprehensive but unsupported answer.**

### 2.2 Code Readability — Primary Engineering Requirement

The codebase should prioritise readability, transparency and maintainability over computational efficiency.

The developer should be able to follow the execution of the application from the initial user question through to the final response without navigating unnecessary layers of abstraction.

Design principles:

- Prefer linear, sequential workflows.
- Use clearly named Python functions.
- Make inputs and outputs explicit.
- Keep each processing stage independently understandable and testable.
- Use descriptive variable names.
- Avoid unnecessary classes, inheritance and design patterns.
- Avoid hidden execution paths and implicit state changes.
- Avoid premature optimisation.
- Avoid unnecessary dependencies and frameworks.
- Prefer straightforward implementations over clever implementations.
- Introduce concurrency, caching and other optimisations only when justified by measured performance.

A modest amount of code duplication is preferable to an abstraction that makes the application significantly harder to understand.

The application should be modular, but modularity should support readability rather than introduce unnecessary complexity.

**If there is a choice between a more efficient implementation and a more readable implementation, default to readability unless the performance difference is material.**

### 2.3 Deterministic Where Possible

Use deterministic code for operations that do not require interpretation.

Examples:

- Legislative ingestion.
- Section lookup.
- Explicit cross-reference resolution.
- Duplicate detection.
- Citation validation.
- Source version management.
- Workflow orchestration.
- Response structure validation.

Use LLMs where semantic understanding or interpretation is genuinely required.

### 2.4 Evidence-Driven Development

Introduce architectural complexity only where testing demonstrates a need.

Do not assume that the application requires:

- A vector database.
- An agentic framework.
- Multiple agents.
- A graph database.
- Complex orchestration.
- A distributed architecture.

Start with the simplest viable solution and evaluate its performance.

## 3. User Experience

Show “What should I do?” first, with a direct answer, next steps and inline citations. Use “What does the law say?” for the explanation and material exceptions. Keep facts, assumptions, retrieval candidates and operational details available on demand, and show the full retrieved provisions below the answer.

### 3.1 Relevant Legislation

Identify the legislative provisions used in answering the question.

For each provision, provide:

- Legislative instrument.
- Section and subsection number.
- Section heading.
- Full retrieved provision with numbered lines and retrieval provenance.
- Link to the authoritative source.
- Legislative version or effective date.

### 3.2 Interpretation and Assumptions

Explain:

- How each relevant provision applies to the user's circumstances.
- How multiple provisions interact.
- Which exceptions and conditions apply.
- Which facts have been supplied by the user.
- Which assumptions have been made.
- Which information remains unknown.

Provide a concise, evidence-based explanation of the interpretation rather than an unsupported conclusion.

### 3.3 Answer

Provide a clear, accessible answer to the original question.

Every substantive legal claim within the answer must reference the specific legislative provision or provisions supporting it.

Where multiple provisions are required to support a conclusion, identify all material supporting provisions.

Where the answer depends on an assumption, make that dependency explicit.

### 3.4 Guidance and Next Steps

Where the legislation supports a practical action, explain that action and identify its legislative basis.

Distinguish between:

- Actions explicitly required by legislation.
- Rights or options available under legislation.
- Practical suggestions that are not legislative requirements.

Optional recordkeeping tips are reviewed and labelled separately from cited legal guidance. Lead with the common-case result and next action. When a missing fact determines which rule applies, explain both actionable outcomes up front.

### 3.5 Limitations and Missing Information

Identify:

- Missing information.
- Unresolved legislative references.
- Potentially relevant external legislation.
- Interpretive uncertainty.
- Questions that cannot reliably be answered within the current corpus.

List missing facts that could materially change the answer. The current app accepts optional tenancy details on the initial form. Conversational follow-up belongs to Phase 1C.

## 4. Legislative Corpus

Phase 1 is restricted to two core legislative instruments:

- Residential Tenancies and Rooming Accommodation Act 2008 (Queensland).
- Residential Tenancies and Rooming Accommodation Regulation 2025 (Queensland).

Use authoritative versions from the Queensland legislation website.

Confirm the current versions and commencement dates during ingestion.

Phase 1 will not retrieve:

- External legislation.
- Case law.
- QCAT decisions.
- RTA guidance.
- General internet sources.

The LLM's existing knowledge must not be treated as an additional authoritative source.

The application must acknowledge that the two legislative instruments do not necessarily provide a complete answer to every rental law question.

## 5. Development Roadmap

### Phase 1 — Core Legislative Assistant

Phase 1 should be independently deployable and useful without any subsequent phases.

#### Phase 1A — Legislative Retrieval and Interpretation

Build the initial question-and-answer pipeline.

Functionality:

- Ingest the Act and Regulation.
- Preserve legislative structure and hierarchy.
- Identify relevant provisions based on a user question.
- Interpret the retrieved legislation.
- Generate structured, source-linked responses.
- Validate legislative citations and extracts.
- Identify missing facts.
- Identify insufficient legislative coverage.
- Prevent unsupported legal conclusions from reaching the user.

The original full-context prototype established a working baseline. The live app now uses local semantic similarity and BM25 ranking to narrow the selection prompt. The model selects from those candidates. Targeted local lookups keep payment, notice and dispute provisions together for bond deductions, and contact, authorisation, spending and reimbursement provisions together for emergency repairs. Keyword-only retrieval is available for comparison. The full-context prototype remains available at Git revision `0fca7ba` and does not run as part of the live app.

#### Phase 1B — Legislative Context Enrichment

Expand the initial legislative context through internal relationships.

Support:

- Forward statutory references.
- Reverse statutory references.
- Legislative definitions.
- Exceptions and exclusions.
- References between the Act and Regulation.

Illustrative example:

```text
Question
    → Section 12
        → Section 10
            → Definition 3
        → Section 15
```

All material retrieved provisions should be made available to the interpretation stage.

Where relationships are explicit, resolve them deterministically rather than making unnecessary LLM calls.

Maintain a record of why each provision was retrieved.

For example:

```text
Section 12 — Initial question retrieval
Section 10 — Explicit reference from Section 12
Definition 3 — Definition referenced by Section 10
Section 15 — Potential exception to Section 12
```

This creates traceability not only over the final answer but also over the retrieval process.

Use recursive retrieval with:

- Duplicate detection.
- Circular reference protection.
- Configurable depth and context limits.
- Visibility of unresolved references.
- Visibility of retrieval limits being reached.

Detect references to external legislation, but do not retrieve them during Phase 1.

#### Phase 1B.2 — Tenant experience and interpretation

The single-question assistant addresses Queensland tenants in plain Australian English. It gives the validated answer and practical options first, followed by interpretation, full legislative evidence and collapsed retrieval diagnostics. Inline citations link to the provision and identify a supporting subsection where the stored lines make that clear.

Optional tenancy details separate accommodation type, agreement type, signing, commencement, end and event dates. The current date in Queensland anchors relative dates. Explicit facts override defaults. A selection of “Not sure” remains uncertain. The assistant flags conflicting facts and uses an ordinary private residential tenancy and a current or prospective situation only as working assumptions where appropriate. Fixed-term status matters only where it changes the answer.

The interpretation and review stages distinguish express legislative rules from reasonable interpretations supported by the cited provisions. Review checks each claim independently and preserves supported portions. Generic caveats or undisputed defaults do not make an otherwise supported answer partial. A question is outside scope if it materially requires unavailable outside authority. An insufficient outcome is reserved for cases with no meaningful supported answer.

The seven original Terra cases and eight refinement fixtures have been evaluated. [EVALUATION.md](EVALUATION.md) records coverage, outcome differences, targeted retests, estimated cost and latency. The fixtures and model review do not establish legal correctness. Review this single-question experience before proceeding to Phase 1C.

#### Phase 1C — Conversational Follow-up

Support both assistant-initiated and user-initiated follow-up questions.

**Assistant-initiated follow-up**

Identify missing facts that could materially affect the answer and request clarification.

**User-initiated follow-up**

Allow users to ask subsequent questions about the same circumstances.

Maintain structured conversational state, distinguishing:

- Facts supplied by the user.
- Assumptions made by the application.
- Unresolved questions.
- Previously retrieved legislation.
- Previous conclusions.
- Supporting legislative sources.

Reassess earlier conclusions when new information becomes available.

Do not simply append new information to the previous answer without reconsidering the applicable legislation.

Previous LLM-generated answers must not become authoritative sources for subsequent answers.

### Phase 2 — Wider Legislative Coverage

Optional expansion beyond the core rental legislation.

#### Phase 2A — Explicit External References

Retrieve provisions from other legislative instruments explicitly referenced by the core legislation.

Extend the recursive retrieval architecture across legislative boundaries.

#### Phase 2B — Implicit Legislative Dependencies

Identify situations where additional legislation may be relevant despite not being explicitly referenced.

Potential examples include:

- Anti-discrimination legislation.
- Body corporate legislation.
- Domestic violence legislation.
- Tribunal legislation.
- Property law.

This is a more complex, LLM-driven discovery problem and should not be implemented until there is evidence of user demand.

### Phase 3 — Case Law

Introduce relevant judicial and tribunal interpretations.

#### Phase 3A — QCAT Residential Tenancy Decisions

Build a searchable corpus of published QCAT residential tenancy decisions.

Extract:

- Case citation.
- Decision date.
- Relevant legislative provisions.
- Material facts.
- Legal issues.
- Findings and reasoning.
- Outcome.

Link decisions to the legislative provisions they interpret.

#### Phase 3B — QCAT Appeal Decisions

Expand coverage to appeal decisions and consider their relative authority.

#### Phase 3C — Queensland Court Judgments

Include relevant higher court decisions interpreting rental legislation.

#### Phase 3D — Wider Australian Case Law

Potentially investigate relevant decisions from other jurisdictions.

This is optional and significantly increases complexity.

Case law retrieval must eventually account for legislative amendments, judicial hierarchy, conflicting decisions, subsequent appeals and factual distinctions.

Published decisions are not necessarily a complete representation of all tenancy disputes.

Phases 2 and 3 are independent development streams. Phase 2B does not need to be completed before Phase 3A.

## 6. Application Architecture

```text
Question, optional tenancy details and Queensland date
    → Hybrid candidate ranking
    → Model selection of provision identifiers
    → Local provision lookup and bounded context enrichment
    → Model interpretation with claim-level line spans
    → Deterministic citation checks and separate model evidence review
    → Answer, interpretation, full provisions and diagnostics
```

- `app/tenancy.py` separates supplied details, unknowns and factual defaults.
- `app/legislation.py` parses the official HTML and writes versioned JSON. `app/references.py` builds the local legislation indexes during ingestion.
- `app/retrieval.py` ranks candidates using the local embedding index and BM25. `app/enrichment.py` follows explicit links and selects scoped definitions and relevant reverse references within configured limits.
- `app/workflow.py` handles selection, interpretation and claim validation. `app/model.py` handles model configuration, API calls and usage estimates.
- `app/main.py` connects these stages to the Jinja interface. The page receives only the approved answer rows and the retrieved source material.

The interface shows retrieval provenance, unresolved dependencies and the API token counts and estimated cost for each call. Synthetic evaluation reports also record stage outcomes and timing, and are saved locally when requested. Avoid storing users' questions or personal details in diagnostics.

## 7. Legislative Data Structure

Legislation should be ingested according to its natural structure rather than arbitrary token-based chunks.

Potential section-level schema:

```json
{
  "instrument_id": "RTRA_2008",
  "section_id": "12",
  "chapter": "",
  "part": "",
  "division": "",
  "heading": "",
  "text": "",
  "internal_references": [],
  "external_references": [],
  "defined_terms": [],
  "effective_from": "",
  "source_version": "",
  "source_url": ""
}
```

Preserve:

- Chapters, parts and divisions.
- Sections and subsections.
- Schedules and dictionaries.
- Legislative definitions.
- Internal and external references.
- Source versions and effective dates.

Support direct section lookup independently of semantic retrieval.

A relational database or structured local files may be sufficient for Phase 1.

A dedicated graph database is not required.

## 8. Claim-Level Evidence and Validation

### 8.1 Structured Claims

The application should represent substantive legal conclusions as individual claims with associated evidence.

Illustrative schema:

```json
{
  "claim_id": "claim_001",
  "claim": "A substantive legal conclusion",
  "claim_type": "legislative_interpretation",
  "supporting_sources": [
    {
      "instrument_id": "RTRA_2008",
      "section_id": "12",
      "subsection": "1",
      "supporting_extract": "...",
      "source_url": "..."
    }
  ],
  "interpretation_summary": "...",
  "user_facts": [],
  "assumptions": [],
  "limitations": [],
  "validation_status": "pending"
}
```

This allows the application to validate individual claims rather than treating the entire generated response as an unstructured block of text.

### 8.2 Deterministic Validation

Programmatically verify:

- The cited legislative instrument exists.
- The cited section and subsection exist.
- Quoted extracts match the authoritative source.
- The cited source was available within the interpretation context.
- Every substantive legal claim has supporting evidence.
- Source links are valid and appropriately constructed.
- The relevant legislative version has been identified.

### 8.3 Semantic Validation

A valid citation does not necessarily mean that the cited provision supports the conclusion.

An additional semantic validation stage should assess:

- Whether the cited legislation actually supports the claim.
- Whether the interpretation contradicts the source.
- Whether material conditions have been omitted.
- Whether relevant exceptions have been considered.
- Whether assumptions have been presented as facts.
- Whether the response goes beyond the available evidence.

The live app uses a separate model call for evidence review.

Semantic validation reduces risk but does not guarantee legal correctness.

### 8.4 Validation Failure

Where a claim fails validation:

- Remove the unsupported claim.
- Preserve supported portions of the answer.
- Explicitly acknowledge uncertainty when material information or authority is missing.

The app does not restart retrieval after evidence review.

## 9. Lessons from the Award Checker

The previous Award Checker project demonstrated that LLMs perform relatively well when answering targeted legislative questions but struggle with exhaustive identification of every potentially applicable provision.

The Rental Law Assistant should benefit from more targeted user questions.

However, completeness remains a significant risk, particularly where exceptions or exclusions exist elsewhere in the legislation.

The biggest risk is not necessarily hallucination, but omission.

Reuse architectural principles and lessons from the Award Checker, including:

- Separation of retrieval and interpretation.
- Structured legislative extraction.
- Deterministic validation.
- Independent workflow stages.
- Regression testing.
- Explicit management of LLM limitations.
- Traceability of legislative conclusions.

Prefer a clean implementation rather than automatically forking the Award Checker.

Review existing code for reusable components, but only reuse code where it reduces development, testing or maintenance effort without compromising readability.

The primary value of the previous project is the knowledge gained, not necessarily the code itself.

## 10. Testing and Evaluation

Build an evaluation framework alongside the application.

### 10.1 Representative Questions

Test questions covering:

- Rent increases.
- Bonds.
- Inspections and entry.
- Repairs and maintenance.
- Minimum housing standards.
- Pets.
- Breaking leases.
- Notice periods.
- Domestic violence.
- Discrimination.
- Questions requiring external legislation.
- Broad questions requiring comprehensive legislative coverage.

### 10.2 Evaluation Metrics

| Metric | Objective |
|---|---|
| Claim traceability | Every substantive legal claim has identifiable supporting legislation |
| Source accuracy | Legislative references and extracts are correct |
| Evidence relevance | Cited provisions genuinely support the associated claim |
| Retrieval precision | Retrieved provisions are relevant |
| Retrieval recall | Material provisions are not omitted |
| Interpretation accuracy | Conclusions follow from the legislation |
| Exception coverage | Relevant exceptions are considered |
| Assumption handling | Missing facts are identified |
| Abstention | Unsupported answers are avoided |
| Conversational accuracy | New facts correctly update conclusions |
| Code readability | Execution can be easily followed and understood |
| Cost | Economically viable per question |
| Latency | Acceptable user experience |

### 10.3 Primary Acceptance Criteria

The following should be treated as core acceptance criteria:

- 100% of substantive legal claims presented to users must have identifiable supporting legislative references.
- 100% of legislative quotations must match the authoritative source.
- No fabricated legislative references.
- No unsupported legal instructions presented as established requirements.
- Clear identification of assumptions and uncertainty.
- Clear identification of questions outside the application's scope.

These are target requirements, not guarantees that the application will always interpret legislation correctly.

Use independently verified expected answers rather than relying exclusively on another LLM to assess correctness.

Include adversarial questions, ambiguous circumstances, misleading premises and situations where the application should decline to provide a definitive answer.

## 11. Deployment

Phase 1 should be independently deployable and useful without Phases 2 or 3.

Proposed release stages:

- Phase 1A: Private prototype.
- Phase 1B: Limited testing.
- Phase 1C: Public beta, subject to satisfactory validation and appropriate legal review.

Public release requirements:

- Claim-level legislative traceability.
- Authoritative legislative source links.
- Legislative version information.
- Clear scope limitations.
- Appropriate legal information disclaimers.
- Explicit uncertainty and abstention.
- API rate limiting.
- Token and cost controls.
- Privacy safeguards.
- Error handling and monitoring.

Position the application as a **Queensland rental legislation research assistant**, not an AI lawyer or substitute for professional legal advice.

A disclaimer alone is not sufficient to address legal liability.

## 12. Current Development Plan

The local prototype through Phase 1B.2 is implemented. It covers legislative ingestion, hybrid ranking, bounded enrichment, claim-level evidence review and the tenant-facing answer flow. The evaluation suite documents both observed improvements and remaining limitations.

## 13. Next Review

1. Review single-question answers with Queensland tenants and people with relevant legal expertise.
2. Check that substantive conclusions, exceptions and transitions are accurately supported, including edge cases that the synthetic fixtures do not cover.
3. Review retrieval omissions, costs, latency and accessibility before deciding whether to start Phase 1C or prepare a deployment.

Phase 1C, wider legislation, case law and public deployment remain future work.

## 14. Overriding Project Philosophy

The application should be designed around two fundamental questions:

**For the user:**

Can I trace every substantive legal conclusion back to the legislation that supports it?

**For the developer:**

Can I easily understand how the application arrived at that conclusion by following the code?

If either answer is no, the application requires further refinement.

Prioritise traceability over comprehensiveness, readability over efficiency, and verified information over plausible content.

## 15. Technology Choices

The local app uses Python 3.15, FastAPI, Jinja, HTML, CSS and vanilla JavaScript. It uses the OpenAI Python SDK with GPT-6.1 Terra as the default model, `text-embedding-3-small` for embeddings, NumPy for local similarity search, JSON for processed legislation and pytest for regression tests. Dependencies are installed with uv. Render remains a possible hosting target after release requirements are met.
