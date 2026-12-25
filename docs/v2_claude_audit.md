# MedBill Bench v2 (Hard Mode): adversarial audit

Date: 2026-12-24. Scope: `medbill_bench/v2/`, `dataset_v2/`, `results/v2/`. No v1 file changed (840 files compared by hash before and after).

## Final numbers

| Check | Before | After |
| --- | --- | --- |
| `validate` | 0 errors (weaker checks) | 0 errors, 0 warnings, 99 PDFs |
| Oracle micro F1, strict | 1.0000 | 1.0000 (ORACLE CHECK PASSED) |
| Naive baseline micro F1 | 0.5361 | **0.4681** |
| Naive macro F1 | 0.3891 | 0.3357 |
| Naive precision / recall | 0.8387 / 0.3939 | 0.7857 / 0.3333 |
| Naive exact-case rate | 0.2750 | 0.2250 |
| Naive false positives on clean cases | 0.2000 | 0.3000 |

- The naive baseline script is unchanged. The old dataset scored with the new grader still gives 0.5361, so the drop comes from harder documents, not harsher grading.
- Still 40 cases, 30 trap and 10 clean, seed 2026, 66 traps over all 11 types (5 to 8 each). Two builds in a row gave identical text and labels.
- No frontier model has been run on the new version. Any earlier v2 model scores are not comparable.

## Wrong labels found and fixed

- **MBB2-005 (clean)**: the bill asked for $811 but the label said the patient owed $1,738, because a CT the hospital had reversed was still sent to the plan.
- **Correct patient balance** was typed by hand and inconsistent. Some "correct" amounts still included the duplicate or unbundled charge. One rule now computes it for every bill, and it is null only when it cannot be known (upcoded visit, or a doctor bill that should have been read-only).
- **ER copay**: MBB2-035's EOB ignored the plan's own $250 ER copay. MBB2-014 printed a $50 office copay that was never applied, which made the coinsurance trap ambiguous.
- **Unlabeled markup**: "ketorolac" on self-pay bills 11 and 16 could be read as J1885, whose Medicare rate is $0.57. Those lines were replaced.
- **MBB2-033**: two shaver blades can be legitimate. The duplicate is now a second "recovery room FIRST hour".

## Giveaways found and fixed

- **Patient notes** often stated the answer ("the same spot", "no shots anywhere else", "I never signed anything", "first said not covered, then corrected", "I hit my out-of-pocket max"). All 40 notes were rewritten as plain facts in one style, and the validator now rejects such phrases.
- **Revised EOBs** appeared only in trap cases and explained the error in red. They now carry a neutral line, and a clean case has one too.
- **Modifiers**: 59 appeared only on traps and XS only on clean cases. Both now appear on each side.
- **Denial codes**: CO-16 and CO-97 appeared only in traps. Clean cases now have both, handled correctly.
- **Out-of-network doctor** nearly always meant a trap. A clean case now has one who billed exactly the lawful amount.
- **Out-of-pocket max and deductible**: clean cases now include one that reaches the max mid-claim and one that uses up the last $170 of deductible, both correct.
- **Line order**: duplicates were always the last line. UB-04 bills now sort by revenue code and other layouts use posting order.
- **Prices**: typed-in prices were round and markup multiples were obvious (12.2x, 9.3x). All prices now vary, markup traps sit at about 5.1x to 6.6x, and fair lines go up to 4.95x.
- **Layouts**: only 1 of 10 UB-04 bills was clean. Clean share is now 20% to 30% in every layout.
- **Wording that leaked labels**: "INSURANCE DENIED - TRANSFERRED TO PATIENT", "Page 7 of the day-of-surgery registration packet", and the EOB sentence telling the doctor not to bill more were removed or made neutral.
- Hospital names and footers do not reveal nonprofit status. The footer is the same on every bill.

## Realism fixes

- Portal bills no longer show procedure codes, a common patient complaint. Insured patients can find them on the EOB; self-pay cases need inference.
- EOBs show generic service types instead of the hospital's own wording, and column names differ by insurer.
- Out-of-network claims now use real out-of-network benefits (higher coinsurance, PR-45), so the lawful in-network share must be recomputed.
- Payments post after the EOB date, not on the day of service. Some hospitals post payment and write-off as one amount. One trap has a partial write-off instead of none.
- Some self-pay bills have an uninsured discount. One charity trap now falls in the 50% tier instead of free care.
- Two duplicates are posted late, one day and three days after the visit.
- Facts corrected: a 6-year-old with an adult birth date, patients old enough for Medicare, a work injury (workers' comp), a possibly free screening colonoscopy, and overnight "admissions" billed as outpatient visits.

## Grader changes (prediction format unchanged)

- Missing or broken files used to score as perfect on clean cases and as full hard-negative resistance. They now earn nothing.
- Citing every line used to match any line-level trap. A finding may now cite only the trap's own lines and its partner line.
- Leaving out line numbers no longer avoids a hard-negative failure. Leaving out the document only works when one document is possible.
- Dollar tolerance is $1.00 flat (was up to 1% of the amount), with exact-to-the-cent rates also reported. NaN and infinity never count.
- New scores: `fully_reconciled_case_rate`, `clean_control_pass_rate`, and rates over all labeled items.
- The prompt now spells out the dollar rules, overlap between types, and when a balance is null.

## Stronger checks

- `validate` now recomputes every EOB, compares every bill with its latest EOB, recomputes No Surprises Act amounts, confirms NCCI edits were in effect on the service date, and warns about features seen only in trap or only in clean cases.
- New `python3 -m medbill_bench.v2.selftest`: 17 attempts to game the grader and 11 planted mistakes for the validator. All 28 pass.

## Known limits

- MUE limits and NCCI edits are from the Q1 2027 files and doctor rates are 2027, while service dates are fall 2026. The edits used were all in effect by then. MUE limits and rates could not be checked against 2026 tables offline.
- The local OPPS table has no rate for 45380 or 29881, so plan allowed amounts there are a synthetic share of charges.
- A rule engine that reads codes and prices still does well on extreme markup (F1 0.86) and charity care (0.77), because those are mostly table lookups.
- With 10 clean cases, small trap/clean differences remain (for example, modifiers 80, 91 and XU appear once each). Clean notes are slightly longer (median 62 vs 55 words).
- Upcoding labels rest on clear-cut cases, not on an official CMS leveling table.
