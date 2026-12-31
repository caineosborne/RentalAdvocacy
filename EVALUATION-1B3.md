# Phase 1B.3.1 matched benchmark

The ten-question run cut retrieved provisions by **75%**, total input tokens by **36%** and estimated cost by **59%**. It retrieved every provision required by the fixtures. Nine outcomes matched the fixture expectations, down from ten. The bond dispute still gave the right immediate action and deadline, but the app classified it as partial and omitted a transition affecting the landlord’s evidence duty. Median response time rose by 2.33 seconds.

The comparison uses the saved Phase 1B.2 report and one matched run with GPT-6.1 Terra, hybrid retrieval, the same synthetic questions and the same outcome and evidence criteria. The baseline was reused as saved. I compared approved answers with the fixture rubrics and stored provisions and checked every published evidence span against the corresponding local text and publisher URL. These checks assess this run and do not establish exhaustive legal coverage. [Act snapshot](https://www.legislation.qld.gov.au/view/whole/html/inforce/2026-08-17/act-2008-073) · [Regulation snapshot](https://www.legislation.qld.gov.au/view/whole/html/inforce/2026-09-01/sl-2025-0089)

## Aggregate

| Metric | Phase 1B.2 | Phase 1B.3.1 | Change |
| --- | ---: | ---: | ---: |
| Initially selected provision instances | 59 | 58 | −1 |
| Total retrieved provision instances | 242 | 61 | −181 (−74.8%) |
| Retrieved provision instances cited in approved answers | 32 | 31 | −1 |
| Retrieved provision instances without a final citation | 210 | 30 | −180 |
| Required provisions missed | 0 | 0 | 0 |
| Approved citation spans matching stored text and URL | 81/81 | 74/74 | 100% in both runs |
| Expected outcomes matched | 10/10 | 9/10 | −1 |
| Input tokens | 389,667 | 249,419 | −140,248 (−36.0%) |
| Output tokens, including reasoning | 9,254 | 9,573 | +319 (+3.4%) |
| LLM calls | 28 | 35 | +7 |
| Embedding calls | 10 | 10 | 0 |
| Estimated total cost | US$0.3943 | US$0.1609 | −US$0.2334 (−59.2%) |
| Estimated mean cost per question | US$0.03943 | US$0.01609 | −US$0.02334 |
| Median time per question | 15.07 s | 17.40 s | +2.33 s |

Initial selection consumed the same 101,846 input tokens in both runs. Interpretation input fell from 136,256 to 59,513 tokens and review input fell from 151,280 to 87,775. Baseline definition expansion accounted for 172 of the 242 provision instances. The new run retained 31 cited provision instances with 30 more available for context. An uncited provision may have helped establish scope or corroborate an exception.

Interpretation made three tool calls, including a reference lookup and two requests for new section text. Review made thirteen calls, all for fuller context that interpretation already had. Those calls demonstrate independent reviewer access, and they contributed five extra model requests without expanding the question-level set of provisions. The benchmark did not trigger an on-demand definition call or exhaust a retrieval limit. Offline tests exercise a scoped definition with its dictionary signpost, independent review retrieval, evidence validation and limits.

## Question-by-question measurements

Each cell shows Phase 1B.2 → Phase 1B.3.1. Token figures include embeddings and tool continuations. LLM calls exclude embeddings. Costs are API-usage estimates in US dollars. Time includes retrieval, interpretation and review.

| Question | Provisions | Input tokens | Output tokens | LLM calls | Est. USD | Time (s) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Rent increase | 28 → 7 | 41,970 → 29,735 | 863 → 1,144 | 3 → 4 | $0.0433 → $0.0246 | 14.11 → 20.09 |
| Inspection | 27 → 6 | 45,721 → 28,988 | 1,098 → 926 | 3 → 4 | $0.0461 → $0.0175 | 17.36 → 16.69 |
| Pet | 20 → 3 | 37,670 → 18,669 | 477 → 589 | 3 → 3 | $0.0340 → $0.0090 | 8.98 → 10.24 |
| Emergency repairs | 30 → 9 | 40,628 → 21,104 | 963 → 839 | 3 → 3 | $0.0427 → $0.0159 | 14.62 → 12.49 |
| Bond | 27 → 4 | 36,532 → 22,302 | 587 → 1,116 | 3 → 4 | $0.0353 → $0.0137 | 10.81 → 18.11 |
| Break lease with missing facts | 22 → 3 | 37,442 → 21,896 | 983 → 1,261 | 3 → 4 | $0.0416 → $0.0154 | 15.53 → 19.83 |
| External dependency | 0 → 0 | 9,044 → 9,044 | 90 → 74 | 1 → 1 | $0.0009 → $0.0008 | 2.79 → 2.45 |
| Bond deduction and notice deadline | 33 → 14 | 53,060 → 24,002 | 1,356 → 1,065 | 3 → 3 | $0.0596 → $0.0201 | 19.80 → 15.85 |
| Emergency repair contact and reimbursement | 29 → 8 | 41,846 → 31,934 | 1,400 → 1,254 | 3 → 4 | $0.0442 → $0.0210 | 19.38 → 21.00 |
| Inspection tomorrow with uncertain notice date | 26 → 7 | 45,754 → 41,745 | 1,437 → 1,305 | 3 → 5 | $0.0467 → $0.0229 | 25.58 → 20.67 |

## Question-by-question answer and evidence review

| Question | Accuracy, completeness and practical usefulness | Evidence and retrieval |
| --- | --- | --- |
| Rent increase | Both correctly reject the proposed effective date and distinguish giving notice from increasing rent. Phase 1B.3.1 makes the exempt-lessor assumption explicit and suggests asking for a compliant notice. The baseline more directly tells the tenant what to pay in the meantime. | Baseline cites ss 91 and 93. Phase 1B.3.1 also cites s 82A, which was supplied as a mandatory dependency for the s 93(7) exception. Review requested four other provisions that were already available to interpretation. |
| Routine inspection on 48 hours’ notice | Both correctly require seven days for the ordinary tenancy in the question and suggest a fresh notice. The new answer stays closer to the notice question. It omits the baseline’s express agreement-by-entry distinction and the general timing and spacing rules, and leaves the short moveable-dwelling qualification implicit in the ordinary-tenancy framing. | Both cite ss 192 and 193. The baseline also cites s 195. Review read s 195 in the new run, so the difference is in the drafted answer. The other requested text included s 196, s 202 and Regulation sch 1 cl 48. |
| Pet approval | Both accurately give deemed approval after 14 days from receipt of the request. The new answer makes the potential need for separate body corporate approval more concrete. | Both cite ss 184D and 184B, including the material qualification. Three provisions supplied the necessary context, with no tool calls. |
| Emergency repair classification | Both correctly classify the hot-water breakdown and give the tenant a contact sequence without inventing a fixed deadline. The baseline spells out the fallback branches individually. The new answer condenses them while preserving the next step. | Both cite ss 214, 216, 217 and 221. The definition is in s 214 itself and the contact rules were supplied through initial retrieval. |
| Maximum bond | Both give the four-week maximum for this ordinary house, reject six weeks and tell the renter to ask for a corrected amount. The stated fact about the landlord makes a separate discussion of the employer exception unnecessary. | Both cite ss 112 and 146. Review read two Regulation provisions that did not change the evidence or the answer. |
| Break lease with missing facts | Both correctly withhold an exact figure and explain both fixed-term calculations and the older-agreement qualification. The new answer gives a concrete list of inputs to request and adds the domestic-violence qualification. The baseline more clearly explains why it cannot determine whether the older-agreement rule applies. | Both cite ss 357A and 586 and Regulation sch 1 cl 7. The new run looked up forward reference IDs from s 357A and fetched no extra text. The existing three provisions supported the answer. |
| Federal discrimination | Both abstain at selection. No Queensland rental provision was substituted for the federal rule. | No retrieved or cited provisions and no retrieval tools used. |
| Bond deduction and notice deadline | Both give the approved RTA request and the 14 days from written notice, separate the landlord’s evidence deadline and explain the fair-wear-and-tear condition. Phase 1B.3.1 omits the baseline’s caveat about the transition and only states the application trigger for the landlord’s evidence deadline. The app downgraded the result to partial because every actionable row was labelled guidance. Interpretation and review both returned answered, and all six legal rows survived. | Both cite ss 136A, 402, 136AA, 136E and 188. Neither original answer cites the s 585 transition. The new run did not call a retrieval tool despite the missing dependency. |
| Arranging and paying for emergency repairs | Both cover contact order, the two eligibility branches, a suitably qualified plumber, the four-week cap and the written request with documents and the seven-day trigger. The baseline explicitly scopes the advice to an ordinary residential tenancy and identifies QCAT. The new answer uses the generic tribunal label and phrases one contact branch as going through the agent, where the statutory recipient is the lessor. | Both cite ss 214 and 216–219. The baseline also cites s 221 and the tribunal dictionary entry. The new review fetched s 220 and Regulation sch 1 cl 33 without changing which text supported the answer. |
| Inspection tomorrow with uncertain notice date | Both tell the tenant to obtain the notice and explain the timely and late branches, including agreement to entry. The new answer adds the material two-hour entry-window rule for an unaccompanied inspection. The baseline gives a more explicit next step when notice was timely, including checking the previous inspection date and the proposed time. | Both cite ss 192, 193 and 195 and Regulation sch 1 cl 48. Interpretation fetched ss 194 and 196. The citation to s 196 is the clearest example in the benchmark of a tool lookup improving a final answer. |

Review continuations are the main source of extra requests. The smallest topic-specific contexts still cut cost sharply, and the case with the most added calls also surfaced a material entry rule. The run supports the context and cost objective. The bond transition and the partial classification qualify the claim that answer quality was preserved across all ten cases.

## Saved comparisons

- [Phase 1B.2 input report](data/index/phase1b2-humanise-latest.json)
- [Phase 1B.3.1 matched JSON output](data/index/phase1b3-on-demand-live.json)

The local JSON reports contain the answers, exact numbered evidence, candidate and selected IDs, tool calls, timestamps, and API usage by stage.

## Targeted bond transition retest

The matched run exposed a missing dependency between ss 136AA and 585. Section 585 limits the application of the landlord’s evidence requirement for some older bonds and claims made during the transition period. It does not change the renter’s deadline under s 136A. Phase 1B.3.1 now supplies s 585 whenever s 136AA is retrieved. The single-case retest cited s 585, kept the renter’s approved-form request and deadline up front, and returned **answered**. The original run remains intact in the tables. The retest used the same model and fixture, and cost an estimated US$0.0237. Its notice guidance gives the transition in general terms because the fixture does not identify when the bond was paid. [Section 585](https://www.legislation.qld.gov.au/view/whole/html/inforce/2026-08-17/act-2008-073#sec.585) · [Retest JSON output](data/index/phase1b3-bond-transition-retest.json)

| Bond dispute run | Provisions | Input tokens | Output tokens | LLM calls | Est. USD | Time (s) | Outcome |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Phase 1B.2 saved baseline | 33 | 53,060 | 1,356 | 3 | $0.0596 | 19.80 | Answered |
| Phase 1B.3.1 matched run | 14 | 24,002 | 1,065 | 3 | $0.0201 | 15.85 | Partial |
| Phase 1B.3.1 transition retest | 16 | 34,063 | 1,291 | 4 | $0.0237 | 20.48 | Answered |
