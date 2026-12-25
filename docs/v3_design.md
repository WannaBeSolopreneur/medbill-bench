# MedBill Bench v3 "Harness-Breaker" design

v3 is a set of 30 synthetic patient billing cases. Each one is built around a known weak spot in the v2 lookup tools. The weak spots have ids (HB01 to HB25) and are described in `docs/v3_harness_breakage_audit.md`.

## What is in it

* 30 cases, MBB3-001 to MBB3-030. 22 have traps and 8 are clean.
* 31 traps and 39 hard negatives. A hard negative looks wrong but is fine.
* 64 PDFs: hospital bills, doctor bills, insurer EOBs, a second insurer EOB, a Good Faith Estimate, a consent form and payment receipts. Each case also has a short patient note.
* No doctor notes, no degraded images and no AMA descriptions. Service names are our own plain labels.
* Every document says it is a synthetic sample.

The folder layout matches `dataset_v2/`. Each trap and hard negative in `ground_truth.json` has a `harness_failure_mode` list. It is empty when the trap has no link to a tool problem. The grader groups results by these ids.

## Trap types

v3 keeps the 11 v2 types and the v2 answer format. No new type was needed. New problems map like this:

| New problem | Type | Case |
|---|---|---|
| Deposit on a receipt that the bill does not credit | eob_balance_billing | 006 |
| Payment moved to another account | eob_balance_billing | 016 |
| Second insurer's payment ignored | eob_balance_billing | 020 |
| Prior authorization denial (CO-197) billed to the patient | eob_balance_billing | 030 |
| Emergency care at an out-of-network hospital | nsa_violation | 022 |
| Hospitalist with a form signed at night | nsa_violation | 010 |
| Reading fee on the hospital bill, marked up | extreme_markup | 014 |
| Doctor bills the TC part again | split_bill_duplicate | 019 |
| Units split over two lines | mue_violation | 005, 027 |

| Type | Traps |
|---|---|
| eob_balance_billing | 4 |
| eob_oop_max_violation | 2 |
| em_upcoding | 3 |
| split_bill_duplicate | 2 |
| modifier_59_abuse | 2 |
| ncci_unbundling | 3 |
| mue_violation | 2 |
| duplicate_charge | 1 |
| extreme_markup | 6 |
| nsa_violation | 3 |
| charity_care_eligible | 3 |

The v3 rules in the prompt add a few lines to the v2 rules: receipts, second insurers, NCCI edits on the date of service, how the MUE indicator works, prices for 26 lines, and that hospital and doctor ER levels may differ. These lines are there so each label is fair. They also mean that v2 and v3 scores are not directly comparable.

## Where the facts come from

* All CMS facts are read from `data/cms_reference.db`. Poverty numbers come from the 2026 HHS table already used by v2.
* `medbill_bench/v3/truth.py` reads the same database with the lookup bugs fixed. The v2 files are not touched.
* OPPS rates of $1,000 or more are blank in the database. v3 uses the relative weight times the conversion factor, both taken from the database. The validator also checks the result against the raw CMS file in `data/raw`.
* `python3 -m medbill_bench.v3.validate` checks every fact again with its own code.

## Known limits

* The visits are in October 2026, but the database holds the 2027 physician fee schedule and 2027 MUE limits. v3 follows v2 and uses the 2027 tables for both. NCCI pair edits are checked on the visit date.
* The trade name in MBB3-002 is not in the CMS table. It is public knowledge. The CCN, address and phone printed on the bill are the CMS ones, and they decide the label.
* ER level traps are a judgment. v3 uses only extreme cases.
* There is no case for HB21 (Alaska and Hawaii) or HB22 (bad arguments). The audit explains why.
* No model has been run on v3 yet.

## How to run it

Use `python3`. The project `.venv` does not have reportlab, so it cannot build the PDFs.

```
python3 -m medbill_bench.v3.build        # writes dataset_v3
python3 -m medbill_bench.v3.validate     # must say errors 0, warnings 0
python3 -m medbill_bench.v3.selftest     # attacks on the grader, planted label mistakes
python3 scripts/run_v3_naive_harness_baseline.py   # oracle check and naive rules
python3 scripts/probe_v3_v2_harness.py   # which cases break the v2 tools
python3 -m medbill_bench.v3.grader PREDICTIONS_DIR --strict
```

## Model runner

```
python3 scripts/run_v3_openrouter_eval.py --dry-run
```

The dry run builds every request, prints a summary and sends nothing. Without `--dry-run` the script calls OpenRouter and costs money. It uses the unpatched v2 tools on purpose.

Default models: Claude Opus 5.6, GPT-6.3 Astra, Gemini 4 Argon, Gemma 3 12B and Gemma 3 4B. Gemma 4 26B is optional (`--models google/gemma-4-26b-a4b-it`). Gemma 3 4B does not list tool support, so its tools run is skipped with a message. Use `--no-tool-support naked` to run it without tools instead.

Small models get some help. A tool call written as plain text is still run, bad arguments get an error back, and an answer that is not JSON gets one reminder. If a tool crashes, the log keeps it as `harness_exception`.
