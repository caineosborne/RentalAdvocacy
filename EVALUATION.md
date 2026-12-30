# Queensland Rental Law Assistant evaluation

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
