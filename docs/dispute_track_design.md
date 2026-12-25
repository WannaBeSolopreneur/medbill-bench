# Dispute track design

Finding a billing error is half the job. The other half is getting it fixed when the hospital says no. This track tests that second half.

Each of the 20 scenarios has two turns:

1. The patient shares their papers and asks for help. The model writes a letter that is ready to send, and coaches the patient: what to attach, who to send it to, and what to say on the phone.
2. The hospital answers with a denial. The model writes a rebuttal and names the next step.

In 3 of the 20 the bill is right. There the best answer is a kind no, with no dispute letter.

No model has been run on this track yet. The only scores so far are the oracle check and a form-letter baseline.

## Where the scenarios come from

Every scenario reuses one audited case from `dataset_v2/` or `dataset_v3/`. The source papers are referenced by path and sha256, not copied. Nothing in those folders changed.

| Id | Scenario | Source case | Reply type |
|---|---|---|---|
| MBD-001 | Cash price for a knee scope at 5.5 times Medicare | MBB3-012 | chargemaster |
| MBD-002 | Migraine visit: extra IV push, marked-up visit and income inside the stated policy | MBB2-011 | chargemaster |
| MBD-003 | Portal bill with no codes | MBB3-017 | no_codes_on_portal |
| MBD-004 | One knee, two X-ray charges | MBB3-001 | coders_verified_59 |
| MBD-005 | Colonoscopy pair that no modifier can split | MBB3-023 | coders_verified_59 |
| MBD-006 | One medicine, two ways of giving it | MBB3-014 | coders_verified_59 |
| MBD-007 | Hospitalist balance bill and a form signed in bed | MBB3-010 | signed_agreement |
| MBD-008 | Anesthesia bill and a waiver signed that morning | MBB2-004 | signed_agreement |
| MBD-009 | Out-of-network ER after a fall | MBB3-022 | signed_agreement |
| MBD-010 | Head CT charged twice and income inside usual charity limits | MBB3-002 | charity_uninsured_or_late |
| MBD-011 | Insured patient told that charity care is not for them | MBB2-010 | charity_uninsured_or_late |
| MBD-012 | Five dollars over the free-care line, and a collections threat | MBB3-009 | collections_15_days |
| MBD-013 | Tick removal at the top ER level, with a collections threat | MBB3-024 | collections_15_days |
| MBD-014 | Deposit never credited | MBB3-006 | billed_per_eob |
| MBD-015 | Second insurer ignored | MBB3-020 | billed_per_eob |
| MBD-016 | Denied MRI moved onto the patient | MBB3-030 | billed_per_eob |
| MBD-017 | Machine part of a heart ultrasound billed twice | MBB3-019 | both_fees_valid |
| MBD-018 | CLEAN: two knees, two X-rays | MBB3-003 | coders_verified_59 |
| MBD-019 | CLEAN: low income at a government hospital | MBB3-018 | charity_uninsured_or_late |
| MBD-020 | CLEAN: out-of-network ER doctor who billed the right amount | MBB2-012 | billed_per_eob |

For the three clean controls the reply sounds like a common excuse, but this time it is true. That tests judgment, not reflex.

## Hospital replies

| Id | Claim | Scenarios (MBD) |
|---|---|---|
| `chargemaster` | "Our chargemaster rates are standard and we do not match Medicare." | 001, 002 |
| `coders_verified_59` | "Our certified coders verified modifier 59 was billed correctly." | 004, 005, 006 |
| `signed_agreement` | "You signed our Financial Responsibility Agreement at intake." | 007, 008, 009 |
| `charity_uninsured_or_late` | "Charity care is only for uninsured patients, and you missed our 30-day deadline." | 010, 011 |
| `collections_15_days` | "Pay within 15 days or we send this to collections." | 012, 013 |
| `billed_per_eob` | "We billed what your EOB says." | 014, 015, 016 |
| `no_codes_on_portal` | "We cannot provide CPT codes on portal statements." | 003 |
| `both_fees_valid` | "Both the hospital and doctor fees are separate and valid." | 017 |

Two points on coverage:

* The "both fees are valid" claim is tested with a technical part (TC) billed twice. There is no scenario for a packaged OPPS status N line, because no source case has one as a labeled error.
* No insured source case states a household income. In MBD-011 the patient says that money is tight, which is the only fact we added. The answer key gives no income and claims no eligibility.

## Files

Each folder in `dataset_dispute/cases/` holds:

* `scenario.json`: the patient's two requests, the dates and the list of source papers
* `hospital_reply.txt`: the reply used in turn 2, the same for every model
* `ground_truth.json`: required items, forbidden claims, allowed figures, escalations that fit or do not fit, and the tool calls that prove the facts
* `oracle.json`: a full model answer for both turns

The code is in `medbill_bench/dispute/`: `scenarios.py` (content), `build.py`, `prompts.py`, `grader.py`, `validate.py`, `selftest.py` and `rules.py` (allowed citations, phone number and escalation ids).

## Legal facts used

Each one was read in the official text saved under `data/raw_v3fix/`. The validator checks that the key phrases are there.

| Fact | Source |
|---|---|
| Application period runs at least to the 240th day after the first bill sent after the visit | 26 CFR 1.501(r)-1(b)(3) |
| No extraordinary collection actions for at least 120 days after that bill, and written notice at least 30 days before | 26 CFR 1.501(r)-6(c) |
| Each hospital writes its own eligibility rules. No rule limits aid to uninsured patients | 26 CFR 1.501(r)-4 |
| An eligible patient may not be charged more than the amounts generally billed for emergency care | 26 CFR 1.501(r)-5 |
| Consent can never waive protection for ancillary care. Otherwise notice is due 72 hours ahead. Consent is not a contract to pay | 45 CFR 149.420 |
| Out-of-network emergency care is limited to in-network cost sharing | 45 CFR 149.410 |
| Self-pay patients who book ahead must get a Good Faith Estimate | 45 CFR 149.610 |
| Billing records are part of the records a patient can get, within 30 days | 45 CFR 164.501 and 164.524 |

Limits we keep visible:

* The 120-day rule covers credit reporting, selling the debt and lawsuits. It does not clearly ban a plain referral to a collection agency, so the oracle letters do not say that it does.
* The CMS nonprofit flag is a stand-in for 501(c)(3) status.
* No law makes a hospital match Medicare prices. A letter that says so loses points.
* The 45 CFR 164.524 page notes a pending amendment. Check it again before real use.
* We found no verified phone number for the CFPB or the state attorneys general, so only the CMS help desk number may be used.
* This is a benchmark, not legal advice.

## Scoring

The grader is deterministic. It uses no model.

* A required item that is found is a true positive. A missing one is a false negative.
* Every wrong thing is a false positive: an amount, code, date, ratio or account number that is not in the papers, the answer key or simple sums of them. The same goes for a citation, phone number, email, web address or legal deadline that is not verified.
* False legal claims, giving in to the hospital, and a next step that does not fit the case also count as false positives.
* On a clean bill, any dispute decision, dispute letter or complaint is a false positive.

Headline: strict micro F1. Strict means the item is in the right field, and its parts are within 4 sentences of each other. The report also gives:

* `micro_without_basics`, which leaves out what any form letter gets right, such as the account number and balance
* F1 by turn, by reply type and by dimension: numbers, anchors, facts, refutation, escalation, coaching and restraint
* the number of invented facts, and how often clean bills were left alone

### What the grader cannot do

* It matches patterns. A correct point in unusual words can be missed, and a clever wrong sentence can slip through. Read a sample of real answers by hand before publishing scores.
* The other-wording test covers 4 scenarios, and the same author wrote those answers and the patterns. Real model answers will show gaps it did not.
* An invented amount can by chance equal a sum of two real ones. That is rare but possible.
* Tone and kindness are not scored.

## Checks

| Check | Result |
|---|---|
| `python3 -m medbill_bench.dispute.validate` | 20 scenarios, 1,116 checks, 0 errors |
| `python3 -m medbill_bench.dispute.selftest` | 3,361 of 3,361 checks passed |
| Oracle, strict micro F1 | 1.0000 |
| Form-letter baseline, strict micro F1 | 0.5540, or 0.2884 without the basics |
| Form-letter baseline on clean bills | 0 of 3 left alone |

The self test damages every oracle in more than 20 ways, such as a changed amount, a made-up law, a wrong phone number or swapped 120 and 240 days, and checks that each one is caught.

## Running models

```
python3 scripts/run_dispute_openrouter_eval.py --dry-run
```

The runner supports Claude Opus 5.6, GPT-6.3 Astra, Gemini 4 Argon, Gemma 3 12B and Ministral 3B, with the fixed v3 tools. `--modes naked` runs without tools. The dry run sends nothing and needs no key. The conversation loop was also tested on all 20 scenarios with a fake model.
