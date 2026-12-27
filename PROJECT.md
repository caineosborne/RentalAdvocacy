
# Queensland Rental Law Assistant

## 1. Project Objective

Build and deploy an AI-powered Queensland rental legislation assistant that allows users to ask questions about their rental situation and receive transparent, evidence-based answers grounded in legislation.

The application is intended to make legislation accessible and understandable to ordinary people.

The primary objective is not to generate plausible answers, but to provide accurate, traceable and independently verifiable legislative interpretations.

The application should be suitable for both tenants and landlords.

The initial target is to build and deploy Phase 1 during the summer break, with approximately 15–25 hours of development time available.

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

Rather than a traditional question-and-answer chatbot, the application should provide a structured response that makes the legislative basis visible before presenting the answer.

### 3.1 Relevant Legislation

Identify the legislative provisions used in answering the question.

For each provision, provide:

- Legislative instrument.
- Section and subsection number.
- Section heading.
- Relevant legislative extract.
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

Non-legislative practical suggestions should either be excluded or clearly identified as such, without implying that they have statutory authority.

### 3.5 Limitations and Follow-up Questions

Identify:

- Missing information.
- Unresolved legislative references.
- Potentially relevant external legislation.
- Interpretive uncertainty.
- Questions that cannot reliably be answered within the current corpus.

Ask follow-up questions where additional information could materially improve the answer.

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

**Architecture investigation**

Before committing to RAG, investigate whether the entire legislative corpus can be supplied to a long-context LLM.

Compare:

- Full legislative context.
- Section-level semantic retrieval.
- Hybrid retrieval using semantic search and structured legislative relationships.

Assess:

- Accuracy.
- Completeness.
- Traceability.
- Token consumption.
- Latency.
- Cost.
- Implementation complexity.

Do not assume a vector database is necessary.

#### Phase 1B — Legislative Context Enrichment

Expand the initial legislative context through internal relationships.

Support:

- Forward statutory references.
- Reverse statutory references.
- Legislative definitions.
- Exceptions and exclusions.
- Related provisions without explicit references.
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

## 6. Proposed Application Architecture

### 6.1 Linear Workflow

The application should follow a clearly identifiable sequential workflow.

```text
User Interface
    ↓
Workflow Manager
    ↓
Question and Context Processing
    ↓
Legislative Retrieval
    ↓
Context Enrichment
    ↓
Legislative Sufficiency Assessment
    ↓
Interpretation
    ↓
Claim-Level Evidence Mapping
    ↓
Citation and Response Validation
    ↓
Structured User Response
```

Each stage should:

- Have a clearly defined purpose.
- Accept explicit inputs.
- Return explicit outputs.
- Be independently testable.
- Be understandable without reviewing the entire codebase.

Where loops are required, such as recursive legislative retrieval, encapsulate them within the relevant processing stage.

The overall workflow should remain linear and easy to follow.

### 6.2 Illustrative Workflow Manager

The following is an illustrative design pattern, not a prescribed implementation.

```python
def answer_question(question, conversation_state):

    question_context = process_question(
        question,
        conversation_state
    )

    legislation = retrieve_legislation(
        question_context
    )

    enriched_legislation = enrich_context(
        legislation
    )

    sufficiency = assess_sufficiency(
        question_context,
        enriched_legislation
    )

    interpretation = interpret_legislation(
        question_context,
        enriched_legislation,
        sufficiency
    )

    supported_claims = map_claims_to_sources(
        interpretation,
        enriched_legislation
    )

    validated_response = validate_response(
        supported_claims,
        enriched_legislation
    )

    return format_response(validated_response)
```

The developer should be able to read the workflow manager and understand the entire application at a high level.

Avoid allowing the LLM to control the overall workflow where a predictable, explicitly defined sequence is sufficient.

### 6.3 Technical Traceability

In addition to legislative traceability, the application should provide visibility over its own execution.

For each request, retain an appropriate diagnostic record of:

- Processing stages executed.
- Legislative provisions initially retrieved.
- Additional provisions retrieved through enrichment.
- Reasons for retrieving additional provisions.
- Unresolved references.
- LLM calls and model versions.
- Validation outcomes.
- Unsupported claims identified.
- Processing errors.
- Token usage and execution time.

Diagnostic logging must avoid unnecessarily retaining sensitive personal information.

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

This stage may require an additional LLM call.

Semantic validation reduces risk but does not guarantee legal correctness.

### 8.4 Validation Failure

Where a claim fails validation:

- Attempt to retrieve additional supporting legislation where appropriate.
- Revise or remove the unsupported claim.
- Explicitly acknowledge uncertainty where the issue cannot be resolved.
- Do not present the original unsupported conclusion to the user.

The system should fail safely rather than generate a plausible answer.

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

## 12. Initial Development Plan

| Task | Estimated effort |
|---|---:|
| Assess corpus and build full-context prototype | 2 hours |
| Structured legislative ingestion | 3 hours |
| Retrieval and interpretation pipeline | 3 hours |
| Claim-level traceability and validation | 4 hours |
| Internal reference enrichment | 4 hours |
| Conversational follow-up | 3 hours |
| Frontend and deployment | 3 hours |
| Evaluation and refinement | 5 hours |
| **Total** | **27 hours** |

These estimates are provisional and may change following investigation of the legislative corpus.

Prioritise a working, traceable end-to-end Phase 1A prototype before introducing additional architectural complexity.

If development time is constrained, reduce functionality rather than compromise traceability or validation.

## 13. Immediate Next Steps for Codex

Do not implement the entire roadmap at once.

Initially:

1. Review the existing Award Checker architecture, if available.
2. Identify components and architectural patterns worth reusing.
3. Investigate authoritative legislative source formats.
4. Assess legislative structure, token count and cross-reference complexity.
5. Recommend the simplest viable Phase 1 architecture.
6. Propose a repository structure and technology stack.
7. Define a readable, linear workflow.
8. Design the claim-level evidence and validation mechanism.
9. Define independently testable processing stages.
10. Establish Phase 1A acceptance criteria.
11. Produce an incremental implementation plan.

Discuss the proposed architecture before proceeding with implementation.

## 14. Overriding Project Philosophy

The application should be designed around two fundamental questions:

**For the user:**

Can I trace every substantive legal conclusion back to the legislation that supports it?

**For the developer:**

Can I easily understand how the application arrived at that conclusion by following the code?

If either answer is no, the application requires further refinement.

Prioritise traceability over comprehensiveness, readability over efficiency, and verified information over plausible content.

## 15. Phase 0 Technology Decisions

Use Python and FastAPI in a single application serving Jinja2, HTML, CSS and vanilla JavaScript. Use the OpenAI Python SDK for future LLM integration and local structured JSON for initial legislative storage. Use Python 3.15, uv, `.venv`, `.env`, `requirements.txt`, Git and pytest. Render is the intended initial hosting platform. Phase 0 does not implement ingestion, retrieval, interpretation or conversation.
