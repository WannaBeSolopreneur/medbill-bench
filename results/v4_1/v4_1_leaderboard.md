# FairBill Bench v4.1 leaderboard (local, not published)

Version 4.1 fixes the answer key, the rules and the papers of 16 public cases. The original v4 results are kept unchanged in results/v4.

## Full score, no tools track (the headline)

Only Claude Opus 5.6 has a full v4.1 score. It answered the 16 changed cases again on December 27, 2026. Its other 84 answers are the original v4 answers, graded with the v4.1 key.

| Model | Cases fully right | Problems found | Right total owed | False alarms, all cases | Certain dollars saved | Dollars lost to misses | Dollars wrongly challenged |
|---|---|---|---|---|---|---|---|
| Claude Opus 5.6 | 72 of 79 (91.1%) | 121 of 125 | 95 of 99 | 1 | $58,450.50 of $59,269.35 (98.6%) | $818.85 | $26.00 |

## Partial scores: the 84 cases whose papers did not change

GPT-6.3 Astra and Gemini 4 Argon were not run again, to save money. These rows grade their original answers on the 84 cases whose papers and prompt did not change. They are partial results and are not full scores. Claude Opus 5.6 is graded on the same 84 cases so the rows can be compared.

| Model | Cases fully right | Problems found | Right total owed | False alarms | Certain dollars saved | Dollars lost to misses | Dollars wrongly challenged |
|---|---|---|---|---|---|---|---|
| Claude Opus 5.6 (partial) | 59 of 65 (90.8%) | 99 of 102 | 79 of 83 | 1 in 1 case | $43,022.23 of $43,308.23 (99.3%) | $286.00 | $26.00 |
| GPT-6.3 Astra (partial) | 57 of 65 (87.7%) | 99 of 102 | 78 of 83 | 6 in 6 cases | $40,695.71 of $43,308.23 (94.0%) | $2,612.52 | $1,050.15 |
| Gemini 4 Argon (partial) | 48 of 65 (73.8%) | 91 of 102 | 69 of 83 | 11 in 8 cases | $38,089.83 of $43,308.23 (88.0%) | $5,218.40 | $1,135.43 |

## How money saved is counted

1. Potential is the sum of the answer key's amounts in the fixed order, so no dollar is counted twice.
2. Saved is what the rules engine removes when only the problems the model got right are corrected. A problem counts only with the right rule, amount and cited lines.
3. Certain dollars are amounts that are not owed or must be refunded. They are the headline. Disputable dollars, such as prices far above Medicare, are reported apart.
4. False alarms are not subtracted from dollars saved. The dollars a model challenged without reason are reported apart as dollars wrongly challenged.
5. Dollars lost to misses are potential minus saved.
6. In the no tools track, problems that need a Medicare price lookup are left out of both saved and potential.

Disputable dollars, Claude Opus 5.6, all 100 cases: $3,156.00 saved against a potential of $2,870.00. Saved can be higher than potential here, because a disputable problem found on dollars that also carry a missed certain problem removes those dollars too.

## Other views

With tools track, for reference only. The models answered without tools, so this view also requires the Medicare price problems. Claude Opus 5.6: 64 of 80 cases fully right, 123 of 140 problems found.

Original v4 metric with the v4.1 key, Claude Opus 5.6: 64 of 80. The published v4 scores were 53, 46 and 45 of 80 for Claude Opus 5.6, GPT-6.3 Astra and Gemini 4 Argon.

## Run settings

1. One run per model per case, through OpenRouter.
2. Temperature 0 was sent only to Gemini 4 Argon. The other two models used their defaults.
3. Reasoning was left at each provider's default.
4. The answer limit was 32,000 tokens.
5. The original v4 runs were on December 27, 2026, from 9:04 PM to 9:42 PM CST. The Claude Opus 5.6 rerun of the 16 changed cases was on December 27, 2026, from 11:29 PM to 11:31 PM CST.

## Open questions before publishing

1. In FB4-076 all three models flagged a $26 doctor's reading line (71046-26) on the hospital's outpatient bill. The key scores it as a false alarm. Medicare usually has the doctor bill a reading on a CMS-1500, so a certified coder should check this design.
2. When problems share dollars, the key accepts the fixed-order amount and one other amount. An answer that splits shared dollars in a third consistent way is marked wrong, as in FB4-088.
