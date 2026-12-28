# FairBill Bench v4 rules

There are 24 rules, V01 to V24. The code is in `medbill_bench/v4/rules.py`, and every citation with its quoted wording is in `medbill_bench/v4/sources.py`. The pilot cases use V01 to V10. The 150-case set uses all 24. They are also tested on fixtures that are not benchmark cases (`medbill_bench/v4/fixtures.py`).

A rule reads only the facts printed in the papers and the CMS values listed below. If a case holds something a rule was not written for, such as a code missing from the reference file, the rule stops with `OutOfScope`. It never answers "no finding" by default.

## The rules

"NCCI manual" is the 2026 Medicare NCCI Policy Manual. "Ch. 12" is chapter 12 of the Medicare Claims Processing Manual. "Reference" is `data/v4_reference.json`, an extract of `data/cms_reference_2026q4.db`.

| Rule | What is wrong | Amount | Source | Table used |
|---|---|---|---|---|
| V01 | Emergency cost sharing already paid was not counted toward the deductible | Overcharge on the later bill | 45 CFR 149.110(b)(3)(v) | None |
| V02 | A self-pay bill is at least $400 over the good faith estimate | Amount over the estimate, can be disputed | 45 CFR 149.610, 149.620; 5 U.S.C. 6103 for business days | None |
| V03 | A charity patient with insurance is billed above the amounts generally billed | Amount over the limit | 26 CFR 1.501(r)-5(b)(2) | None |
| V04 | A debt was reported to credit agencies too early | $0, a rights problem | 26 CFR 1.501(r)-1(b)(18), 1.501(r)-6(b), (c) | `hospitals` for ownership values |
| V05 | Cost sharing on covered preventive care | The cost sharing | 45 CFR 147.130; HRSA and USPSTF lists | None |
| V06 | A refund is owed after a corrected claim | The refund | Papers in the case | None |
| V07 | Surprise bill consent was given too late | Amount over the in-network share | 45 CFR 149.420 | None |
| V08 | Wrong charity tier | Amount over the correct tier | Federal Register 2026-00755 | None |
| V09 | More drug units billed than the packages held | Coinsurance on the extra units | CMS Part B limits and NDC crosswalk, October 2026 | `asp_payment_limit`, `ndc_hcpcs`, `ncci_mue`, `pfs_rvu` |
| V10 | A test in the 3 days before admission was billed apart from the stay | The copay | Medicare Claims Processing Manual ch. 3, 40.3.B | `opps_addendum_b` |
| V11 | A recovery visit was billed during the 90-day surgery package | Patient's share of the visit | Ch. 12, 40.1.A, 40.1.B, 40.1.E, 40.2.A.1 | `pfs_rvu` (global days), via Reference |
| V12 | The office price was charged for a hospital outpatient | Patient's share of the price difference | Ch. 12, 20.4.2; ch. 26, 10.5 | `pfs_rvu`, `gpci`, `conversion_factors`, via Reference |
| V13 | A second scope of the same family was charged at full price | Patient's share of the base scope fee | Ch. 12, 40.6.C.13 | `pfs_rvu` (base scope, multiple procedure flag), `gpci`, via Reference |
| V14 | Modifier 59, XS or XE was used without a separate site or session, or on a pair with indicator 0 | The column 2 line | NCCI manual, I-14, I-17, I-18 | `ncci_ptp`, via Reference |
| V15 | Anesthesia time units or the half price for directed cases are wrong | Billed less corrected price | Ch. 12, 50.C, 50.G | None. Base units and unit price are printed on the bill |
| V16 | An in-network bill is above the share on the plan's statement | The difference | Papers in the case | None |
| V17 | All claims together cost the patient more than what was left of the plan's yearly limit | Amount over what was left, one finding for the case | CMS sample benefits summary and 45 CFR 149.110(b)(3)(v), 149.120(b), 149.120(c)(5) | None |
| V18 | The hospital and the doctor both billed the reading of one test | The line of the one who did not read it | Ch. 12, 30.3 | `pfs_rvu` (reading-only flag), via Reference |
| V19 | A code was billed next to the code that includes it, with no modifier | The column 2 line | NCCI manual, Intro-3, Intro-5 | `ncci_ptp`, via Reference |
| V20 | More units than the Medicare limit for one day | The units above the limit | NCCI manual, I-28, I-32, chapter V, section G.6 | `ncci_mue`, via Reference |
| V21 | The same line is on the bill twice | The second line | Medicare Claims Processing Manual ch. 4, 20.6.5 | None |
| V22 | A self-pay line is at least 5 times the Medicare rate | Charge less the Medicare rate, can be disputed | The 5x line is this benchmark's own, not a law | `opps_addendum_b` for hospitals, `pfs_rvu` and `gpci` for doctors, via Reference |
| V23 | An out-of-network emergency bill is above the in-network share | The difference | 45 CFR 149.410(a) | None |
| V24 | An eligible self-pay patient did not get charity care | Amount over what the policy allows | The hospital's printed policy, 26 CFR 1.501(r)-1(b)(3), -5(a)(1), -6(c)(3)(iii), and Federal Register 2026-00755 | Poverty guidelines, via Reference |

## Guardrails

Each of these has a self-test that changes one fact and checks that the result flips.

- **V02:** business days leave out weekends and federal holidays. No holiday list is among the saved files, so `holidays.py` works out the 2026 dates from 5 U.S.C. 6103, and each date is tested. The saved rule text does not define "business day", so this is our reading.
- **V04:** the hospital must be a 501(c)(3) organization. The case prints a nonprofit ownership value from the CMS hospital table and the tax status. The table alone does not prove 501(c)(3) status. The rule does not apply to a for-profit hospital.
- **V10:** the test must come from the same hospital or an entity it wholly owns or operates. The manual also covers entities "under arrangements", which this rule leaves out.
- **V11:** the day of surgery is day 0. The day before through day 90 is included, and day 91 can be billed. It must be the same practice, a visit about recovery, and no handover of aftercare.
- **V12:** the place of care on the visit record wins over the code on the bill.
- **V14:** indicator 0 pairs stay bundled even with a separate site and session. XS needs a separate site, XE a separate session, and 59 either one.
- **V17:** the counter on a plan statement holds what came before that claim. So the claim with the first counter and every claim processed later share the room that was left, in the order of processing.
  - In-network care counts in full. Emergency care out of network, and out-of-network care at an in-network facility, count up to the in-network share.
  - Care the patient validly consented to does not count.
  - The rule stops when the papers do not say whether a bill came before or after the counter and the bill could change the answer. It also stops when the counter may hold dollars of an earlier claim that are not owed.
- **V18:** the report must name who read the test.
- **V19 and V20:** a different body side, or another modifier that allows the pair, clears V19. For V20, limits with indicator 3 can be exceeded when the record shows the units. All blood draws (36415) of one hospital visit are one unit, and a count of units in the record does not prove two visits.
- **V21:** a repeat modifier, a body side modifier or a record of two services clears the line.
- **V22:** one cent below 5x is not a finding. Self-pay bills only.
- **V23:** emergency care only. Ground ambulance is out of scope.
- **V24:** the application must be complete and sent by day 240 after the first bill. The discount, the limit of amounts generally billed and the 240 days are terms of the hospital's own printed policy, so the rule holds at any hospital that prints one, also a for-profit one.

V11 to V15, V19 and V20 are Medicare coding rules. They run only when the bill shows its `Bill type` and either Medicare Part coverage or `Coding rules: Medicare (CMS)`.

## Several problems in one case

A case can hold 2 to 5 problems. The rules run in one fixed order, and each works on what the earlier ones left:

| Step | Rules, in order |
|---|---|
| 1. Take off lines that should not be there | V10, V21, V18, V19, V14, V11 |
| 2. Cut units | V09, V15, V20 |
| 3. Correct prices | V12, V13, V02, V22 |
| 4. Cap the patient's share | V05, V07, V23, V16, V01, V17, V24, V08, V03 |
| 5. Refunds and rights | V06, V04 |

A problem's amount is what its step removes, so the amounts add up to the full correction and no dollar is counted twice.

Lines, units and self-pay anesthesia charges that come off in steps 1 and 2 also lower the bill's total charges. V02 compares that lower total with the estimate, so the overrun must still be at least $400 after the earlier corrections.

**Example (fixture M03).** A $420 bill holds a $200 duplicate. The plan's statement says the share is $190, and $150 is left of the yearly limit.

| Problem | Removes | Left |
|---|---|---|
| V21 duplicate | $200 | $220 |
| V16 plan's statement | $30 | $190 |
| V17 yearly limit | $40 | $150 |

### How it is graded

- **Each problem** is scored on its own by evidence, amount and kind. One finding cannot count for two problems. The report also gives results by rule.
- **Amounts:** when problems share dollars, three amounts are right: the one from the fixed order, the problem on its own, and the problem corrected last. In the example, V16 accepts $30 or $230. When the problem removes nothing once all others are corrected, $0 is right too, with any kind and with the same evidence. It must be exactly $0.
- **Total owed** is scored apart, and shared dollars may be removed only once. If a price can be disputed, the total before and after the dispute are both right.
- **Absorbed problems** are real, but an earlier step already took all their dollars. Reporting one is neutral. The grader does not see rule names, so a repeated finding is also neutral when it has the same lines and amount as an absorbed problem.
- **Misses and false alarms:** a finding with the right lines and a wrong amount is a miss of that problem, not also a false alarm. A second report of a problem that was already right is a false alarm.
- **Clean cases** must have no findings, apart from the neutral notice in [`v4_pilot.md`](v4_pilot.md).
- **Hard negatives** are lines that look wrong and are not. The report counts findings that flag one.

### Two scores

The amounts of V12, V13 and V22 depend on a Medicare fee schedule rate that the papers do not print. No other rule needs one.

| Grader option | Lookup problems | Total owed |
|---|---|---|
| `all-problems`, the default and the headline (old name `with-tools`) | Required, even when the model answered from memory | Right when all are corrected |
| `lookup-optional` (old name `no-tools`) | Optional. Reporting one with the right lines is neutral, and it holds no dollars in money saved | Right with any set of them corrected |

An error case with nothing but lookup problems is left out of the lookup-optional score.

### Money saved

Money saved is what would come off the patient's bills if they acted on the right findings in an answer.

- **Potential:** the sum of the key's amounts in the fixed order.
- **Saved:** the rules run again and correct only the problems the answer got right. What they remove is the money saved. Shared dollars count once. A problem that was found also saves the dollars it shares with one that was missed.
- **Lost to misses:** potential less saved.
- **Certain and disputable** dollars are kept apart. Certain dollars are not owed or are due back. Disputable ones depend on a dispute (V02 and V22).
- **Dollars wrongly challenged** are the amounts on false alarms. They are not taken off the money saved.
- **Average share saved** gives each case the same weight, because one case can hold a large part of all dollars.

If a case has a certain and a disputable problem on the same dollars and only the disputable one is found, the disputable dollars saved can be more than their potential.

## Adding cases

1. Add new codes to `CODES` in `scripts/build_v4_reference.py` and run it. `--check` compares the file with the database.
2. Write the case in the format of `fixtures.py`, or add to a family in `families.py` (see [`v4_dataset.md`](v4_dataset.md)). The validator needs `Bill type` on each bill.
3. Print the fields the rules read:

| Rule | Fields besides the bill lines |
|---|---|
| V11 | Procedure code, Date of surgery, Practice, Aftercare given to another practice, Visit date, Reason for visit |
| V12, V13 | Medicare payment locality, Your coinsurance rate, Place of service code or Place of care |
| V14 | A procedures table with body site and session |
| V15 | Base units, Time units billed, Price per unit, Share of full price billed, anesthesia start and end, Cases directed at the same time |
| V16, V17, V23 | Patient account, Date processed, Network status, Type of care, Place of care network status, Your share, Your in-network share, amount counted toward the yearly limit. In a case with a counter, each bill needs a plan statement |
| V18 | Test date, Test code, Read by |
| V20, V21 | A units table when the record explains the units |
| V24 | `aid_application` and `aid_policy` documents, Hospital ownership, Tax status, First bill date |

A surgeon's bill in a case with consent papers must print the plan payment. A doctor's bill for care at a hospital may hold only the reading of a test (42 CFR 410.42).

V20 refuses a bill whose lines for the same code have different unit prices, because the papers would not say which units come off.

## Left out, and why

- **CMS anesthesia base units.** The only saved base unit file is from 2022. CMS is said to have kept the values for 2026, but that page is not among the saved files. V15 therefore prints the base units on the bill as a case fact and checks only the time units and the half price.
- **Office visit level upcoding.** Left out on purpose, because the right level is a judgment call.
- **Other global periods, single-case direction, modifiers XP and XU, and codes with a unit limit of 0.** The rules stop on these.

## Limits to review

- **No certified coder has reviewed the rules.**
- **V09 needs a package size** and V08 and V24 need the poverty guidelines. The papers do not print them. They are scored in both tracks, because they are not fee schedule rates.
- **V18's citation is narrow.** The manual wording is about hearing tests. No general rule on one reading per test was found in the saved files.
- **V20 removes only the extra units.** Medicare first denies every unit on the line until the claim is corrected.
- **V22 and V10 use national hospital rates** with no local wage adjustment.
- **Lean proves all 24 rules on all 150 cases.** See the Lean check in [`v4_pilot.md`](v4_pilot.md).
