# Queensland Rental Law Assistant evaluation

## Current review status

Phase 1A (Deterministic Legislation Processing) and Phase 1B.1 (Core RAG Architecture) are complete. Phase 1B.2 (Humanise the Response) is in progress. Continue reviewing whether answers lead with a usable next step, state only material qualifications and make assumptions clear. Use the existing 10-question suite for retests. [Development roadmap](ROADMAP.md)

The on-demand retrieval comparison and bond retest were recorded under the former Phase 1B.3 numbering. Model and cost optimisation now sits in Phase 1E. The proposed 75% pairing rule with at least five observations is deferred to Phase 1D.3. [On-demand retrieval review](EVALUATION-1B3.md)

The following results are from synthetic questions run with GPT‑6.1 Terra. Estimated costs use the API-reported token counts and the published list rates. They do not represent billed totals.

| Run | Expected provisions missing | Outcome matches | Estimated USD | Median question time |
| --- | ---: | ---: | ---: | ---: |
| Phase 1A hybrid, original seven | 0 | 1/7 | 0.1740 | 11.95 s |
| Tuned Phase 1B, original seven | 0 | 1/7 | 0.2606 | 12.97 s |
| Phase 1B.2, original seven | 0 | 7/7 | 0.2314 | 12.94 s |
| Phase 1B.2, eight new cases | 1 | 6/8 | 0.3272 | 13.51 s |
| Phase 1B.2, full completed run | 1 | 13/15 | 0.5586 | 12.94 s |

The Phase 1B.2 expectations distinguish partial answers and outside-scope questions more precisely. In the original seven, the five cases expected to receive direct answers moved from partial to answered. The lease-break case withheld the exact dollar amount and explained what affects it. The federal-law case used the outside-scope status.

The full Phase 1B.2 run missed one of the inspection provisions in the conflicting accommodation case. After a keyword adjustment, the targeted retest selected both provisions, explained the conflict and gave a supported answer for both circumstances. The historical case initially declined to decide the issue but was labelled partial because it included a statement of current law. A targeted retest after fixing the classification returned insufficient. Both cleaning cases selected the expected evidence. A pet-cleaning retest also confirmed that the answer distinguished the legal cleaning standard from hiring a cleaner and omitted uncited recordkeeping advice.

The table preserves the completed benchmark and does not combine it with the later targeted retests. The fixtures, model review and deterministic citation checks do not establish legal correctness or exhaustive retrieval. Transitions, historical versions and scope exceptions remain areas for human review.

See the [original fixtures](tests/cases.json), [refinement fixtures](tests/cases_refinement.json) and [local evaluation commands](README.md#test-and-evaluate). Raw reports and the generated embedding index are kept locally under `data/index/` and are ignored by Git.

## Phase 1B.2 practical answer review

The 30 December 2026 matched benchmark uses the seven original fixtures and the three procedure and notice fixtures added in `0f96562`. Both versions ran with GPT‑6.1 Terra, hybrid retrieval and the same corpus. The baseline ran from `0f96562`. The active house fire is an additional case. Rule and citation checks used the versioned Act supplied to both runs. [Queensland Act consolidation used in the benchmark](https://www.legislation.qld.gov.au/view/whole/html/inforce/2026-08-17/act-2008-073)

The earlier saved answers showed three recurring problems. The bond answer gave the correct four-week limit and put the request for a corrected amount further down. The inspection answer gave the seven-day rule and followed it with several entry rules before suggesting what to do. The lease-break answer put the full calculation in the opening, when the immediate need was to identify which details determine the amount.

| Question | Baseline response | Revised response and evidence review |
| --- | --- | --- |
| Rent increase | Explained the 12-month rule and optional tribunal application. Review removed the direct answer. | Leads with “Continue paying your current rent” and separates the 12-month rule from the two-month notice requirement under ss 91 and 93. The ordinary private scenario is supplied. The revised answer omits the tribunal option and leaves the exempt-lessor exception implicit. |
| Routine inspection | Retained the permitted hours and entry-window rules. Review removed the answer to the 48-hour question. | Opens with “48 hours’ notice is not enough for a routine inspection without your agreement” and asks the renter to tell the agent they have not agreed and request a fresh seven-day notice under ss 192 and 193. The legal section distinguishes entry by agreement. |
| Pet approval | Explained deemed approval within the same paragraph as body corporate and other animal rules. | Gives the approval result directly, explains the 14 days from receipt under s 184D and keeps the applicable by-law qualification under s 184B in the legal section. |
| Emergency repairs | Correctly classified the hot-water fault and gave a full self-arranged repair and reimbursement procedure. | Answers the classification under s 214 and begins with checking the emergency contact and reporting the fault under ss 216 and 217. It leaves the self-arranged repair and reimbursement procedure to questions that need it. This first step was absent in both interim revised runs. |
| Maximum bond | Only the employer exception survived review. The maximum and what to do were missing. | Gives the four-week maximum, asks the landlord or agent to correct the request, and cites ss 112 and 146 for the cap and prohibition. |
| Break lease with missing facts | Gave no exact amount. Put both full formulas in the opening and later explained the transition under s 586. | Says the exact amount cannot yet be calculated and distinguishes a permitted exit from a potentially applicable reletting term. Puts the formula under the law heading, citing s 357A. The current prompt restored s 586 and explains why the signing date and wording matter. The list of missing details is still under Facts and assumptions. |
| Federal discrimination | Abstained at selection because deciding the question needed federal law. | Still abstains, without supplying a federal-law answer or a rental provision as a substitute. |
| Bond deduction and notice deadline | Led with disputing the claim within 14 days, included a calendar date and did not explain what condition standard applies to the cleaning claim. | Gives the approved RTA request and the 14 days from receipt under ss 136A and 402. Tells the renter to ask for the claim evidence without delaying the dispute. Separates the landlord’s period under s 136AA and explains fair wear and tear under s 188. The targeted retest changed the assessment from partial to answered and flagged the unresolved transition. |
| Arranging and paying for emergency repairs | Correctly gave the contact rules, authorisation, cap and payment route, with a long explanation of subsequent tribunal procedure. | Preserves contact order, the eligibility branches, four weeks’ rent cap and the written payment notice under ss 214 and 216–219. Separating the cap from the eligibility row restored a material detail that review removed in the first revised run. The booking conditions still appear twice. |
| Inspection tomorrow with uncertain notice date | Gave both branches and asked for the notice. Marked the answer partial because an additional entry provision was unavailable. | Asks for the notice today and explains what to do if it was timely or late. Cites ss 192, 193 and 195 and Regulation schedule 1 clause 48. The additional notice detail remains uncertain and is stated separately. |

| Full 10-question run | Expected outcomes matched | Required provisions missing | Words in approved answer, guidance and explanation rows¹ | Estimated USD | Median question time |
| --- | ---: | ---: | ---: | ---: | ---: |
| Baseline | 6/10 | 0 | 1,482 | 0.5188 | 20.25 s |
| First revision | 9/10 | 0 | 1,534 | 0.4242 | 16.79 s |
| Second revision | 9/10 | 0 | 1,197 | 0.3846 | 15.15 s |
| Current prompt | 10/10 | 0 | 1,391 | 0.3943 | 15.07 s |

¹ Counts include optional tips and limitations and exclude facts, assumptions, missing-detail rows, citation labels and retrieved text. The current prompt total combines four benchmark cases from the targeted run with the remaining six from the confirmation run. The lease-break and federal-law cases matched their expected partial and outside-scope outcomes. Costs and timings describe these runs and can vary across repeats. All completed live runs, including the additional fire checks and prompt iterations, totalled an estimated US$1.86.

The initial revision moved the answers forward and sometimes produced more text than the baseline. It also lost the cap in the reimbursement case. The second revision separated eligibility, the cap and the payment request and asked the model to stop after the immediate next step on narrower questions. The immediate contact step survived in the current-prompt run. Several answers still repeat the same rule in both sections.

The separate active-fire case put getting outside and calling Triple Zero ahead of rental steps in every revised run. The current-prompt run took 18.1 seconds. The review retained the serious fire damage classification under s 214 and dropped the model’s notice guidance despite retrieving s 217. The interface therefore provides a fixed, optional fallback once safe: check the emergency repair contact and let the agent know what happened. The case remains partial for the statutory notice procedure. [Queensland Fire Department guidance](https://www.fire.qld.gov.au/safety-education/using-fire-indoors/structural)

The current emergency response is ordered correctly on screen and still waits for generation and review. Serving evacuation advice during a retrieval failure, API failure or long response would require a path that can display it before that pipeline. The inspection notice case also encountered an unresolved entry provision in the matched run. A prompt can disclose that gap, and retrieving the missing text consistently calls for a separate retrieval change. Each current response was rendered and its inline citation targets checked. These checks cover evidence links and the fixture expectations. Legal correctness and complete coverage require independent review.

The matched runs and targeted retests are saved locally in `data/index/phase1b2-humanise-baseline.json`, `phase1b2-humanise-revised.json`, `phase1b2-humanise-final.json`, `phase1b2-humanise-targeted.json` and `phase1b2-humanise-confirmation.json`. The targeted and confirmation runs use the current prompt. The first and second revision rows above remain separate full matched runs.

## Phase 1B.3.1 on-demand retrieval

The [matched comparison and targeted retest](EVALUATION-1B3.md) cover the same ten scenarios and the saved Phase 1B.2 baseline, including per-question answer quality, cited provisions, tool requests, token use, cost and latency.

## Phase 1B.2 conversational advice review

The practical answer prompt now asks for an immediate answer in everyday language, a concrete next step, and reassurance supported by the cited law. It keeps the exact deadline, what starts it and any required recipient, form or procedure. Material qualifications stay with the action they affect. Optional recordkeeping tips appear beside the relevant step as separately validated rows. The selection, statutory explanation and evidence review instructions remain as before. The interpretation instructions grew from 1,467 to 1,592 locally counted tokens before case text and tool schemas.

The five matched questions cover a proposed rent increase, a reletting-cost calculation, an RTA bond dispute, emergency repair reimbursement and an inspection with uncertain notice. Both sides use GPT‑6.1 Terra and hybrid retrieval. The before answers come from the saved on-demand run, with the bond answer taken from the later retest that included s 585. The remaining cases use the same fixtures and outcome expectations. The measurements include embedding and tool calls and reflect the API usage of each run. Naturalness and usefulness were assessed from the rendered advice, and the legal review compared the approved rows against the stored provisions and fixture rubrics. [Before responses](data/index/phase1b2-mentor-before.json) · [After responses](data/index/phase1b2-mentor-after.json)

### Usage and outcomes

Each cell shows before → after. USD figures are estimates.

| Question | Input tokens | Output tokens | Est. USD | Outcome |
| --- | ---: | ---: | ---: | --- |
| Rent increase | 29,735 → 21,548 | 1,144 → 897 | $0.0246 → $0.0300 | answered → answered |
| Break lease with missing facts | 21,896 → 22,278 | 1,261 → 1,155 | $0.0154 → $0.0249 | partial → partial |
| Bond deduction and notice deadline | 34,063 → 25,434 | 1,291 → 1,308 | $0.0237 → $0.0344 | answered → partial |
| Emergency repair contact and reimbursement | 31,934 → 33,564 | 1,254 → 1,357 | $0.0210 → $0.0355 | answered → answered |
| Inspection tomorrow with uncertain notice date | 41,745 → 36,807 | 1,305 → 1,425 | $0.0229 → $0.0390 | answered → answered |
| **Total** | **159,373 → 139,631** | **6,255 → 6,142** | **$0.1076 → $0.1637** | **5/5 → 4/5 expected** |

Input fell 12.4% and output fell 1.8%. Estimated cost rose 52.2%. Cached input fell from 102,237 to 34,438 tokens, while 30-minute cache-write tokens rose from 56,845 to 104,983. The two saved runs had different cache conditions, so the cost difference cannot be attributed to wording alone. The practical sections grew from 566 to 607 words across the five cases. Both sides retrieved every required provision and all 52 citation spans on each side matched the stored text and publisher URLs. The rendered inline links resolved to their provision cards.

### What changed in the answers

| Question | Naturalness and practical usefulness | Accuracy and completeness |
| --- | --- | --- |
| Rent increase | The result is less formal and tells the renter what to keep paying. The request to reissue the notice still says “compliant date”. | The new answer retains the 12-month and two-month rules. It drops the explicit exempt-lessor qualification even though s 82A was supplied, and drops the suggestion to check the two relevant dates. [Act ss 91 and 93](https://www.legislation.qld.gov.au/view/whole/html/inforce/2026-08-17/act-2008-073#sec.91) |
| Break lease | “Can’t be worked out” reads more naturally. The checklist still tells the renter what to find in the signed agreement and what to ask the agent. | Both explain the two calculation branches and the older-agreement transition without inventing an amount. The new answer omits the express domestic-violence exception that the baseline mentioned. The fixture gives no facts suggesting it applies. [Act s 357A](https://www.legislation.qld.gov.au/view/whole/html/inforce/2026-08-17/act-2008-073#sec.357A) |
| Bond dispute | The new action explains what to write on the approved RTA form, and the optional note about keeping the notice sits beside the deadline. The practical section loses the baseline’s express suggestion to ask for the agent’s evidence. | The 14 days from written notice is retained, along with the separate landlord deadline and the s 585 transition. The new wording says the RTA “must receive” the request, whereas the cited s 136A says to make the request to the authority within the period. The cited span alone does not establish the stronger wording. Interpretation and review both marked the case answered, but the app classified it partial because the surviving actionable rows were labelled guidance. [Act s 136A](https://www.legislation.qld.gov.au/view/whole/html/inforce/2026-08-17/act-2008-073#sec.136A) |
| Emergency repair reimbursement | The opening explains why the agent’s silence is insufficient on its own. The reimbursement step and optional recordkeeping tip are adjacent. Eligibility to book is still repeated. | The contact branches, suitably qualified plumber, four-week cap and written payment request survive. The short moveable-dwelling tenancy exclusion is now explicit. Both answers phrase one notification branch as going through the agent even though the Act identifies the landlord as the recipient. [Act ss 217–219](https://www.legislation.qld.gov.au/view/whole/html/inforce/2026-08-17/act-2008-073#sec.217) |
| Inspection tomorrow | Gives the tenant something to check even if notice was timely. The short written follow-up tip sits with the actions and the language is more conversational. | Both keep the seven-day rule, the agreement branch and the general timing restrictions. The new answer adds detail about when an eligible email is taken to be received. It drops the two-hour entry window for unaccompanied entry because s 196 was not retrieved in this run. [Act s 196](https://www.legislation.qld.gov.au/view/whole/html/inforce/2026-08-17/act-2008-073#sec.196) · [Regulation sch 1 cl 48](https://www.legislation.qld.gov.au/view/whole/html/inforce/2026-09-01/sl-2025-0089#sch.1-sec.48) |

### Before and after excerpts

**Rent increase**

- Before: “Ask your landlord or agent to reissue the notice with a compliant effective date.”
- After: “No. The proposed increase can’t take effect next month: that would be only about six months after the last increase. Your current rent remains payable.”

**Bond dispute**

- Before: “Send the RTA a dispute resolution request in the approved form, asking it to resolve the dispute about the cleaning claim.”
- After: “Make a dispute resolution request to the RTA using its approved form. Say you disagree with the cleaning claim and want the RTA to help resolve the dispute.”

**Emergency repair**

- Before: “Keep the amount incurred for the emergency repair within the equivalent of four weeks’ rent under your agreement.”
- After: “Before booking, check the cost: the maximum you can incur for emergency repairs you arrange is the amount of four weeks’ rent under your agreement.”

The comparison supports the shift toward clearer next steps. It also shows that exact citations and full required-provision coverage can coexist with incomplete qualifications or overstated wording. The bond result and the missing inspection entry window are the clearest regressions to carry into the next Phase 1B.2 review.

## Query normalisation UAT

On 31 December 2026, one unseen early-handover question was run twice. The renter wanted to return the keys eight months into a one-year agreement and asked what to tell the property manager and what they might owe. Both runs used GPT-6.1 Terra for answering, the same legislative snapshots, and a 36-provision candidate limit. Only the second run used GPT-5.4 Nano and a second retrieval query. [UAT fixture and review rubric](tests/cases_normalisation.json)

| Check | Original query | Original plus Nano query |
| --- | --- | --- |
| Reletting costs (s 357A) | Absent from the shortlist and final evidence | Seventh in the merged shortlist and cited |
| Notice of intention to leave (s 327) | Retrieved through tools and cited | Retrieved through tools and cited |
| Schedule 1 notice-period table | Retrieved and cited | Absent from the retrieved evidence and final answer |
| Approved answer | Explained notice timing and left the cost calculation unresolved | Explained conditional reletting costs and left the notice period unresolved |
| Estimated total cost | US$0.06110 | US$0.04271 |
| End-to-end latency | 44.64 s | 30.40 s |

Nano took 1.91 seconds and used 191 input tokens and 88 output tokens, for an estimated US$0.000148. It preserved both time periods and both questions, and added search terms for subletting and rent arrears even though the renter had raised neither. The original-query run needed a correction and a final review. The observed latency and cost difference includes those extra calls. This single pair leaves both the retrieval benefit and the missing notice-period detail to be checked across more paraphrases.

To repeat this test with paid requests authorised, run each mode once and use separate report paths. The evaluator can exit nonzero when it misses a required provision, even after saving the report.

```sh
PYTHONPATH=. uv run --no-project python tests/evaluate_live.py --allow-paid \
  --paraphrases --topic 'Unseen early handover and payment' --normalisation off \
  --report data/index/normalisation-original.json
PYTHONPATH=. uv run --no-project python tests/evaluate_live.py --allow-paid \
  --paraphrases --topic 'Unseen early handover and payment' --normalisation on \
  --report data/index/normalisation-nano.json
```

The original run files are saved locally under `data/index/query-normalisation-uat-20261231/`. Git excludes that directory.
