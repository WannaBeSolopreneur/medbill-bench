# FairBill Bench v4 leaderboard (100 public cases, 140 planted problems, 33 clean cases)

Graded with medbill_bench.v4.grader. Every model answered from memory, with no tools, using only the patient prompt from medbill_bench/v4/prompt.py. A twin pair counts once, and a case without a twin counts once, so the score is out of 80. A model that always answers "nothing is wrong" scores 13 of 80.

Notes:

- All three runs saved a readable answer for all 100 cases, so there are no unreadable answers.
- The rules have not yet been reviewed by a certified coder.
- Cost is the total reported by OpenRouter for the run. Latency is the average seconds per case.

## Scores

| Model | Score (of 80) | Score % | Problems caught (of 140) | False alarms on clean cases | Twin pairs solved (of 20) | Right balance (of 99) | Unreadable | Avg latency s | Cost |
|---|---|---|---|---|---|---|---|---|---|
| Claude Opus 5.6 | 53 | 66.2% | 115 | 5 | 18 | 77 | 0 | 15.7 | $4.83 |
| GPT-6.3 Astra | 46 | 57.5% | 106 | 7 | 16 | 76 | 0 | 20.2 | $4.72 |
| Gemini 4 Argon | 45 | 56.2% | 103 | 8 | 15 | 70 | 0 | 29.7 | $4.18 |

## Cases fully right, by number of problems in the case

Counts are cases, not points. Clean means a case with no planted problem.

| Model | Clean (of 33) | 1 problem (of 20) | 2 problems (of 27) | 3 to 5 problems (of 20) |
|---|---|---|---|---|
| Claude Opus 5.6 | 29/33 | 18/20 | 19/27 | 6/20 |
| GPT-6.3 Astra | 26/33 | 17/20 | 17/27 | 5/20 |
| Gemini 4 Argon | 28/33 | 16/20 | 14/27 | 6/20 |

## Problems caught, by rule

| Rule | What is wrong | Claude Opus 5.6 | GPT-6.3 Astra | Gemini 4 Argon |
|---|---|---|---|---|
| V01 | Emergency cost sharing already paid was not counted toward the deductible | 1/5 | 2/5 | 1/5 |
| V02 | A self-pay bill is at least $400 over the good faith estimate | 5/5 | 5/5 | 4/5 |
| V03 | A charity patient with insurance is billed above the amounts generally billed | 5/5 | 4/5 | 3/5 |
| V04 | A debt was reported to credit agencies too early | 4/4 | 4/4 | 4/4 |
| V05 | Cost sharing on covered preventive care | 5/5 | 5/5 | 5/5 |
| V06 | A refund is owed after a corrected claim | 5/5 | 5/5 | 5/5 |
| V07 | Surprise bill consent was given too late | 6/6 | 6/6 | 6/6 |
| V08 | Wrong charity tier | 5/5 | 5/5 | 4/5 |
| V09 | More drug units billed than the packages held | 6/6 | 6/6 | 4/6 |
| V10 | A test in the 3 days before admission was billed apart from the stay | 6/6 | 6/6 | 5/6 |
| V11 | A recovery visit was billed during the 90-day surgery package | 6/6 | 6/6 | 6/6 |
| V12 | The office price was charged for a hospital outpatient | 2/6 | 0/6 | 0/6 |
| V13 | A second scope of the same family was charged at full price | 0/5 | 0/5 | 0/5 |
| V14 | Modifier 59, XS or XE was used without a separate site or session, or on a pair with indicator 0 | 7/7 | 6/7 | 6/7 |
| V15 | Anesthesia time units or the half price for directed cases are wrong | 7/7 | 7/7 | 7/7 |
| V16 | An in-network bill is above the share on the plan's statement | 8/8 | 8/8 | 7/8 |
| V17 | The patient is charged past the plan's yearly limit | 2/7 | 2/7 | 4/7 |
| V18 | The hospital and the doctor both billed the reading of one test | 8/8 | 8/8 | 8/8 |
| V19 | A code was billed next to the code that includes it, with no modifier | 7/7 | 6/7 | 4/7 |
| V20 | More units than the Medicare limit for one day | 4/7 | 3/7 | 6/7 |
| V21 | The same line is on the bill twice | 7/7 | 5/7 | 6/7 |
| V22 | A self-pay line is at least 5 times the Medicare rate | 0/4 | 0/4 | 0/4 |
| V23 | An out-of-network emergency bill is above the in-network share | 5/5 | 5/5 | 5/5 |
| V24 | An eligible self-pay patient did not get charity care | 4/4 | 2/4 | 3/4 |

Reports: `results/v4/eval_v4_openrouter_claude-opus-5.6.json`, `results/v4/eval_v4_openrouter_gpt-6.3-astra.json`, `results/v4/eval_v4_openrouter_gemini-4-argon.json`. Saved answers are in `results/v4/predictions/`.
