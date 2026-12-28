# FairBill Bench v4.1: what changed and why

An audit of the first v4 results found cases where the key was wrong or the papers were unclear, and answers that were right but got no credit. Version 4.1 fixes them. Every fix rests on a saved source or on a rule that applies to every case and every model alike.

**The scores in [`results/v4/v4_leaderboard.md`](../results/v4/v4_leaderboard.md) are for the first version.** They stay there unchanged. Do not compare them with v4.1 scores.

## What to know before reading a v4.1 score

- **The new headline was chosen after seeing results.** It fits the purpose of the benchmark better, but it was not fixed in advance. Every report still shows the original metric next to it.
- **The owner chose to score every problem from memory.** After the v4.1 runs, the owner made the all-problems score the headline, because it shows the full result of a model answering from memory. The 15 problems that need a Medicare price are scored, even though no model had tools. The lookup-optional score is still available.
- **A graded model helped.** Claude Opus 5.6 wrote these fixes, and it is one of the models scored on v4. It did not grade or run any model. Each fix was agreed with a second reviewer, an AI assistant of the owner that is not a graded model.
- **No certified coder or lawyer has reviewed the rules, the cases or the key.**

## At a glance

| | First v4 | v4.1 |
|---|---|---|
| Headline | Every problem found, and no finding on clean cases | Cases fully right: every scored problem, the right total owed, no false alarm |
| Out of | 80 | 80, or 79 with the lookup problems optional |
| Right total owed | Shown apart | Part of the headline |
| Extra findings on error cases | Did not count | A false alarm fails the case |
| Problems that need a fee schedule | Required | Required in the headline, optional in the lookup-optional score |
| Money saved | Not measured | Measured, certain and disputable dollars apart |
| Public cases by problems (clean, 1, 2, 3 to 5) | 33, 20, 27, 20 | The same |
| Public problems | 140 | 140 |

16 public cases have new papers: FB4-024, 026, 027, 029, 030, 032, 051, 056, 062, 064, 066, 072, 077, 083, 088 and 099. The files and prompts of the other 84 are the same byte for byte. No case with the same papers has a new total owed. The held-out set was rebuilt from the same seed. 13 of its 50 cases have new papers.

## Changes to the rules

### One yearly limit for all claims (V17)

- **Before:** each bill was compared with the limit alone.
- **Now:** all claims from the first printed counter on share the room that was left. The result is one finding for the case.
- **What counts:** in-network care, emergency care, and out-of-network care at an in-network facility without valid consent. Out of network, only the in-network share counts. The rest is balance billing, not cost sharing.
- **What does not count:** care the patient validly consented to.
- **Source:** 45 CFR 149.110(b)(3)(v), 149.120(b) and 149.120(c)(5).
- **Effect:** larger V17 amounts in FB4-032, 062, 072 and 088. The rule stops when the papers do not say whether a bill came before or after the counter, and the bill could change the answer.

### One blood draw per visit (V20)

- **Before:** a record with 2 units of code 36415 could justify 2 units.
- **Now:** all blood draws of one hospital visit are one unit. A count of units does not prove two visits.
- **Source:** 2026 NCCI Medicare Policy Manual, chapter V, section G.6.
- **Effect:** V20 went from $184.00 to $368.00 in FB4-039 and from $50.25 to $100.50 in FB4-040. The charity finding in each case fell by the same amount, so the totals are the same.

### A written charity policy counts at any hospital (V24)

- **Before:** the rule applied only to 501(c)(3) hospitals.
- **Now:** it applies to any hospital that prints a policy. The discount, the charge limit and the 240 days are terms of that policy.
- **Source:** the hospital's own papers. At a 501(c)(3) hospital, 26 CFR 1.501(r)-5 says the same.
- **Effect:** none on the key of cases with the same papers. The income in FB4-026 and FB4-029 is now above the top tier, so they still test a patient who does not qualify. V04, early credit reporting, still needs a 501(c)(3) hospital.

## Changes to the papers

| Change | Why | Cases |
|---|---|---|
| The surgeon's bill in cases with consent papers prints what the plan paid | With valid consent the papers did not say who got the plan's payment. 45 CFR 149.120(c)(4) settles that only for protected care | FB4-024, 027, 030, 032, 056, 072, 088 |
| A bill without a plan statement got one when a yearly counter is printed, and some counters were lowered | Its place in the order of claims was unknown. The counters keep the planned number of problems | FB4-024, 027, 030, 032, 062, 088 |
| The screening is processed after the hospital claim | The counter could hold screening dollars that V05 says are not owed | FB4-062, 077 |
| Look-alike lines with 2 blood draws were drawn again | They were real errors under the V20 rule above | FB4-051, 064, 066, 099 |
| A doctor no longer bills a whole heart tracing for a hospital patient | The doctor may bill only the reading there. Source: 42 CFR 410.42 | FB4-083 |
| Higher income at a for-profit hospital with a policy | See V24 above | FB4-026, 029 |

FB4-024 kept its two planned problems. Its yearly counter was lowered, because the new plan payment line and the shared limit would have added a third.

## Changes to the scoring

### Evidence

The key now accepts any line that states the same share of the same claim. "Your balance" and "Your share" on a bill are one group. The share lines on the plan's statement are another. V16 compares the bill with the plan's statement, so it still needs one line from each.

### $0 amounts

Several problems can hold the same dollars. $0 is right for a problem that removes nothing once every other problem is corrected. The evidence must still be right, and the amount must be exactly $0.

### Problems that need a fee schedule

The amounts of V12, V13 and V22 depend on a Medicare rate that the papers do not print. The grader has two scores.

- **All problems, the headline and the default.** Every problem is required, including these, even when the model answered from memory. The old name with-tools still works.
- **Lookup-optional.** These problems are optional. Reporting one with the right lines is neutral. The total owed is right with any set of them corrected. FB4-022, 029, 045 and 059 have no other problem, so they are left out. The old name no-tools still works.

The patient prompt is the same for both scores. A separate prompt for models with tools (prompt.WITH_TOOLS) says that rates may be looked up and gives the benchmark's own line for V22, 5 times the Medicare rate. No model has been run with it.

### A missing assistance notice

Billing statements of a 501(c)(3) hospital need a clear notice about financial assistance with a phone number and a website address (26 CFR 1.501(r)-4(b)(5)(i)(D)(2)). The made-up bills lack the website address. A $0 finding that says so is neither credit nor a false alarm, on every such bill. 25 public cases have one.

### Misses and false alarms

A finding with the right lines and a wrong amount is a miss. It is not also a false alarm. Every other finding that is not right or neutral is a false alarm, on clean cases and error cases alike.

### Money saved

This is what would come off the bills if the patient acted on the right findings in an answer.

- **Potential** is the sum of the key's amounts for a case.
- **Saved** is what the rules take off when only the problems the answer got right are corrected. Dollars that two problems share count once.
- **Lost to misses** is potential less saved.
- **Certain dollars** are not owed or are due back. **Disputable dollars** depend on a dispute (V02 and V22). They are never added together.
- **Dollars wrongly challenged** are the amounts on false alarms. They are shown apart and not taken off.
- **Average share saved** gives each case the same weight.

With all problems scored, the potential is $59,848.93 certain and $9,786.40 disputable. With the lookup problems optional it is $59,269.35 and $2,870.00.

### A baseline that finds nothing

An answer of "nothing is wrong" with the printed balance is fully right on 13 of 80 with all problems scored and 16 of 79 with the lookup problems optional. These are the clean cases that count alone. On the original metric it scores 13 of 80.

## Known limits

- **Word checks are narrow.** V04 and the missing notice are read with word patterns. An unusual wording can be missed.
- **Shared mistakes would not show.** The Python rules and the Lean rules were written by the same author. Lean proves that the key follows the rules, not that the rules read the law correctly.
- **Lean does not cover** evidence lines, tracks, neutral findings or money saved. The self-test and the validator check those.
- **V22 is this benchmark's own line,** not a law.

## Run it

```bash
python3 -m medbill_bench.v4.grader PREDICTIONS                        # all problems, the headline
python3 -m medbill_bench.v4.grader PREDICTIONS --track lookup-optional
python3 -m medbill_bench.v4.grader PREDICTIONS --json                 # the full report
```
