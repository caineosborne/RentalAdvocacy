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
