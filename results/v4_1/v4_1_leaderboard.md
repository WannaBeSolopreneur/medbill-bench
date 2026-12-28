# FairBill Bench v4.1 leaderboard

Version 4.1 fixes the answer key, the rules and the papers of 16 public cases. The original v4 results are kept unchanged in results/v4.

## Full score, all 100 public cases and all 140 problems (the headline)

Every model answered from memory, without tools. All 140 problems are scored, including the 15 whose amount depends on a Medicare price. This is the grader's default, the all-problems score. The owner chose it because it shows the full result of a model answering from memory. Claude Opus 5.6, GPT-6.3 Astra and Gemini 4 Argon answered the 16 changed cases again, and their other 84 answers are their original v4 answers, graded with the v4.1 key. Gemma 3 12B answered all 100 cases once on December 28, 2026.

| Model | Cases fully right | Problems found | Right total owed | False alarms | F1 | Certain dollars saved | Dollars lost to misses | Dollars wrongly challenged |
|---|---|---|---|---|---|---|---|---|
| Claude Opus 5.6 | 64 of 80 (80.0%) | 123 of 140 | 89 of 99 | 1 in 1 case | 0.932 | $58,652.36 of $59,848.93 (98.0%) | $1,196.57 | $26.00 |
| GPT-6.3 Astra | 58 of 80 (72.5%) | 120 of 140 | 86 of 99 | 8 in 8 cases | 0.896 | $55,559.98 of $59,848.93 (92.8%) | $4,288.95 | $1,366.15 |
| Gemini 4 Argon | 50 of 80 (62.5%) | 112 of 140 | 78 of 99 | 12 in 9 cases | 0.848 | $52,954.10 of $59,848.93 (88.5%) | $6,894.83 | $1,279.55 |
| Gemma 3 12B | 0 of 80 (0.0%) | 13 of 140 | 21 of 99 | 142 in 82 cases | 0.088 | $3,149.68 of $59,848.93 (5.3%) | $56,699.25 | $106,849.64 |

## How the columns are counted

1. A case is fully right when every scored problem is found with the right rule, amount and cited lines, the total owed is right, and no false alarm is raised. A twin pair counts once.
2. A problem is found only with the right rule, the right amount and the right cited lines. A finding with the right lines and a wrong amount counts as a miss.
3. False alarms are counted on every case, not only on clean ones. A finding that cites a missed problem's evidence counts as a miss, not as a false alarm.
4. F1 is 2 x TP / (2 x TP + FP + FN). TP is the scored problems found. FP is the false alarms. FN is the scored problems that were not found.

## How money saved is counted

1. Potential is the sum of the answer key's amounts in the fixed order, so no dollar is counted twice.
2. Saved is what the rules engine removes when only the problems the model got right are corrected.
3. Certain dollars are amounts that are not owed or must be refunded. They are the headline. Disputable dollars, such as prices far above Medicare, are reported apart.
4. False alarms are not subtracted from dollars saved. The dollars a model challenged without reason are reported apart as dollars wrongly challenged.
5. Dollars lost to misses are potential minus saved.
6. The full score counts every problem in both saved and potential. The lookup-optional score leaves the problems that need a Medicare price out of both.

| Model | Disputable dollars saved | Disputable potential |
|---|---|---|
| Claude Opus 5.6 | $3,156.00 | $9,786.40 |
| GPT-6.3 Astra | $3,156.00 | $9,786.40 |
| Gemini 4 Argon | $1,920.00 | $9,786.40 |
| Gemma 3 12B | $0.00 | $9,786.40 |

Disputable dollars saved can be higher than their potential, because a disputable problem found on dollars that also carry a missed certain problem removes those dollars too.

## Other views

Original v4 metric with the v4.1 key, out of 80:

- Claude Opus 5.6: 64 of 80. Published v4 score: 53 of 80.
- GPT-6.3 Astra: 58 of 80. Published v4 score: 46 of 80.
- Gemini 4 Argon: 53 of 80. Published v4 score: 45 of 80.
- Gemma 3 12B: 0 of 80. Not run on the first v4.

Lookup-optional score (grader option --track lookup-optional). The 15 problems that need a Medicare price are optional, and four cases that hold only such problems are left out, so it is out of 79:

- Claude Opus 5.6: 72 of 79 cases fully right, 121 of 125 problems found, 1 false alarm, F1 0.980, certain dollars saved $58,450.50 of $59,269.35.
- GPT-6.3 Astra: 67 of 79 cases fully right, 120 of 125 problems found, 8 false alarms, F1 0.949, certain dollars saved $55,559.98 of $59,269.35.
- Gemini 4 Argon: 59 of 79 cases fully right, 112 of 125 problems found, 12 false alarms, F1 0.900, certain dollars saved $52,954.10 of $59,269.35.
- Gemma 3 12B: 1 of 79 cases fully right, 13 of 125 problems found, 142 false alarms, F1 0.093, certain dollars saved $3,149.68 of $59,269.35.

## Run settings

1. One run per model per case, through OpenRouter.
2. Temperature 0 was sent to Gemini 4 Argon and Gemma 3 12B. Claude Opus 5.6 and GPT-6.3 Astra used their defaults.
3. Reasoning was left at each provider's default.
4. The answer limit was 32,000 tokens, except for Gemma 3 12B, whose limit was 16,384 tokens, its listed output limit.
5. The original v4 runs were on December 27, 2026, from 9:04 PM to 9:42 PM CST. The 16 changed cases were answered again on December 27, 2026, from 11:29 PM to 11:31 PM CST for Claude Opus 5.6, and on December 28, 2026, from 12:24 AM to 12:31 AM CST for GPT-6.3 Astra and Gemini 4 Argon. Gemma 3 12B answered all 100 cases on December 28, 2026, from 12:50 AM to 12:58 AM CST. Its answer to FB4-088 could not be read twice and was read on the third try.

## Known limits

1. In FB4-076 Claude Opus 5.6, GPT-6.3 Astra and Gemini 4 Argon all flagged a $26 doctor's reading line (71046-26) on the hospital's outpatient bill. The key scores it as a false alarm. Medicare usually has the doctor bill a reading on a CMS-1500, so a certified coder should check this design.
2. When problems share dollars, the key accepts the fixed-order amount and one other amount. An answer that splits shared dollars in a third consistent way is marked wrong, as in FB4-088.
3. The rules have not been reviewed by a certified coder or a lawyer.
