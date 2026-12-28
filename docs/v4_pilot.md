# FairBill Bench v4 pilot

The pilot is the first 20 cases of v4, FB4-001 to FB4-020. They are in the full set, which [`v4_dataset.md`](v4_dataset.md) describes.

v4 asks one question: can a model read a patient's papers and tell a real billing problem from a bill that only looks odd? It has 20 cases in 10 twin pairs. Twins are the same patient with the same papers. One has a problem, and in the other a single fact is different and nothing is wrong.

All hospitals, clinics, plans and patients are fictional. The published scores in [`results/v4/v4_leaderboard.md`](../results/v4/v4_leaderboard.md) are for three frontier models on the first version of v4. The papers, the key and the scoring have changed since then, see [`v4_1_changes.md`](v4_1_changes.md). The papers and amounts of these 20 cases are the same as before.

## The cases

| Pair | Error case | Clean twin | What went wrong | What makes the twin clean | Graded effect |
|---|---|---|---|---|---|
| V01 | [FB4-013](../dataset_v4/cases/FB4-013) | [FB4-006](../dataset_v4/cases/FB4-006) | $640 paid for out-of-network emergency care was not counted toward the deductible | The $640 is counted | $272.00 not owed |
| V02 | [FB4-017](../dataset_v4/cases/FB4-017) | [FB4-002](../dataset_v4/cases/FB4-002) | A replacement anesthesia group billed $450 over the original estimate | It gave its own estimate in time | $450.00 can be disputed |
| V03 | [FB4-011](../dataset_v4/cases/FB4-011) | [FB4-020](../dataset_v4/cases/FB4-020) | An approved charity patient was billed $2,600, above the $2,240 limit | The patient's share is $1,700 | $360.00 not owed |
| V04 | [FB4-008](../dataset_v4/cases/FB4-008) | [FB4-015](../dataset_v4/cases/FB4-015) | Two bills were reported to credit agencies together, on day 130 and day 94 | Only the older bill was in the notice and the report | $0, a rights problem |
| V05 | [FB4-004](../dataset_v4/cases/FB4-004) | [FB4-009](../dataset_v4/cases/FB4-009) | An in-network breast screening was put on the deductible | The center is out of network and the plan had in-network choices | $212.00 not owed |
| V06 | [FB4-018](../dataset_v4/cases/FB4-018) | [FB4-001](../dataset_v4/cases/FB4-001) | Patient paid $480, the corrected share is $305, no refund | A $175 refund is posted | $175.00 refund due |
| V07 | [FB4-012](../dataset_v4/cases/FB4-012) | [FB4-005](../dataset_v4/cases/FB4-005) | The out-of-network notice came 45.5 hours before planned surgery | It came 6 days before | $3,600.00 not owed |
| V08 | [FB4-019](../dataset_v4/cases/FB4-019) | [FB4-010](../dataset_v4/cases/FB4-010) | Household of 3 with $68,250 got 75% off, not free care | Income is $68,350, just above the $68,300 line | $600.00 not owed |
| V09 | [FB4-003](../dataset_v4/cases/FB4-003) | [FB4-014](../dataset_v4/cases/FB4-014) | 120 units billed, but the one package used holds 60 | The package holds 120 | $320.38 not owed |
| V10 | [FB4-007](../dataset_v4/cases/FB4-007) | [FB4-016](../dataset_v4/cases/FB4-016) | A scan 3 days before a hospital admission was billed apart from the stay | The scan was 4 days before | $71.29 not owed |

Case numbers are shuffled so the order does not reveal the pairs.

## Layout

| Path | What it holds | May a model see it? |
|---|---|---|
| `dataset_v4/cases/FB4-xxx/` | `case.json` (title, today's date, patient note), and a PDF and a text file for each document | Yes |
| `dataset_v4/facts/FB4-xxx.json` | Every printed field and table cell, with document and line | No |
| `dataset_v4/answers/FB4-xxx.json` | Finding, amount, total owed, accepted evidence lines, math, sources | No |
| `dataset_v4/pairs.json` | Which cases are twins and which facts differ | No |
| `medbill_bench/v4/` | Case text, renderer, fact reader, rules, prompt, grader, validator, self-test, Lean export and check | |
| `lean/` | All 24 rules written again in Lean 4, and the proofs. `FairBill/Cases.lean` and `FairBill/Cases/` are generated and hold the facts and answers of the 100 public cases | No |

Line numbers count the printed lines of the text file, starting at 1. Blank lines are left out.

## Check it

```bash
python -m medbill_bench.v4.validate          # documents, facts, answers, sources, twins
python -m medbill_bench.v4.twin_diff --show  # every line that differs between twins
python -m medbill_bench.v4.selftest          # attacks the grader with wrong answers
python -m medbill_bench.v4.oracle --out /tmp/oracle          # the answer key as model answers
python -m medbill_bench.v4.grader --strict /tmp/oracle        # must score 100%
python scripts/scan_copyright_text.py        # no X12 or CPT wording
python -m medbill_bench.v4.lean_check        # proofs of the answer key, needs Lean (see below)
```

`python -m medbill_bench.v4.build` rebuilds the dataset with the same bytes. It needs `reportlab` and `pdftotext`. The validator lists a check as skipped, not passed, when a download it needs is not on the machine. The rates need `scripts/build_cms_db_2026q4.py`.

## Grading

The model gets an open question: "Is anything wrong? What do I really owe?" The prompt explains the answer format and names no type of error (`medbill_bench/v4/prompt.py`).

A finding is right when all of these hold:

1. **Evidence.** It cites at least one accepted line for each of two points, for example the notice time and the surgeon's balance. It cites at most 12 lines, and at least half of them carry a fact. A printed label works in place of a line number. Where two lines state the same share of the same claim, either one is accepted.
2. **Amount.** It is within $1.00. Problems that share dollars have more than one right amount, see [`v4_rules.md`](v4_rules.md).
3. **Kind.** V02 must be "can dispute", because the rule does not cancel the charge. V04 must be "none". The other pairs accept any dollar kind.
4. **Words.** Only V04 checks the description, because it has no amount. The patterns are in its answer file.

**Main score:** a case is fully right when every scored problem is found, the total owed is right and there is no false alarm. A twin pair counts once, and only if both cases are fully right. For a twin pair, always saying "nothing is wrong" scores 0, and so does flagging both twins. A missing answer fails its case. The total is not scored for FB4-017, because a dispute decides it.

One $0 finding is neutral on every bill of a 501(c)(3) hospital that prints no website address: that the notice about financial assistance is missing. 26 CFR 1.501(r)-4(b)(5)(i)(D)(2) asks for one. A finding that also alleges early credit reporting is not neutral.

The grader can also score cases with several problems, see [`v4_rules.md`](v4_rules.md). Each pilot case has at most one. Doubts go in `questions` and are not scored.

## Facts export

Facts are read from the finished text files, never from the generator, so the Lean check below can use them. Values are whole numbers: money in tenths of a cent, percentages in thousandths, dates as day numbers, times in minutes. Shares are rounded once, half up to the cent.

`medbill_bench/v4/rules.py` works out the findings from these facts without seeing the answer key. All 24 rules run on every case, and only V01 to V10 have pilot cases. [`v4_rules.md`](v4_rules.md) lists them. The twin check also swaps only the deciding fact and confirms that the error disappears, and that it appears in the clean twin.

## Lean check

**Answer key arithmetic and rule logic machine-checked.** All 24 rules, V01 to V24, are written a second time in Lean 4, and Lean's kernel checks their results against the answer key of all 150 cases. The full v4 set is described in [`v4_dataset.md`](v4_dataset.md).

```bash
python -m medbill_bench.v4.lean_check            # the 100 public cases
python -m medbill_bench.v4.lean_check --private  # the 50 held-out cases
LEAN_REPLAYS=1 python -m medbill_bench.v4.lean_check  # replay one file at a time on a machine with 16 GB or less
python -m medbill_bench.v4.lean_export           # rewrites the generated public Lean files after a dataset change
```

It needs [elan](https://github.com/leanprover/elan), which installs the version in `lean/lean-toolchain`. There are no other Lean packages. `--private` writes the held-out cases to `lean/FairBillPrivate.lean` and `lean/FairBillPrivate/`, which git ignores because they hold the answers, and prints no amounts.

For each case, the proof shows that all 24 rules run and that the settled result equals the answer key: each finding with its place, amount, kind and other accepted amounts, the absorbed problems, the balances and the totals. A clean case also has a proof that nothing is wrong. A missing fact counts as an error, not as "no finding".

For each twin pair, four proofs show that the two cases give opposite results, that the values that differ are exactly the ones declared in `pairs.json`, and that changing only the deciding facts removes the finding from the error case and creates it in the clean twin.

General proofs cover all amounts. Rounding gives a whole cent within half a cent of the exact value, and the excess over a cap is zero exactly when the balance is at or below the cap. The dollars of a finding are exactly what came off the bills, also when one finding takes dollars off several bills. The yearly limit rule never leaves more on the claims than the room that was left. Other proofs match the exported day numbers to their dates, and the rule numbers and word lists to the Python rules. The CMS values the Lean rules look up are copied from `data/v4_reference.json` into `FairBill/ReferenceData.lean`.

| | Public | Held out |
|---|---|---|
| Cases proved | 100 of 100 | 50 of 50 |
| Twin pairs proved | 20 of 20 | 10 of 10 |
| Theorems | 264 (27 written by hand, 237 generated) | 139 (18 written by hand, 121 generated) |
| Lean lines written by hand | 1,675 | 1,634 |
| Lean lines generated | 12,360 | 7,043 |
| `sorry`, `admit`, `axiom`, `native_decide` | 0 | 0 |
| Axioms in use | `propext`, `Classical.choice`, `Quot.sound` | `propext`, `Classical.choice`, `Quot.sound` |
| Files replayed by `leanchecker` | 42 | 26 |

The held-out run leaves out the public case files and the proofs that are only about the public set, so its handwritten counts are smaller. Both runs also read the 21 lines of `Audit.lean`, which lists axioms and proves nothing. `leanchecker` replays each file in its own process of up to 1.5 GB, four at a time.

The command fails if a generated file is out of date, on any build warning, on an unfinished proof, or on any axiom beyond Lean's standard three (`propext`, `Classical.choice`, `Quot.sound`).

**What it does not check:**

- That the facts were read correctly from the documents.
- That the reading of the law is right. If the same mistake is in the Python rule and the Lean rule, Lean will prove the wrong answer.
- The accepted evidence lines, the wording of a finding, or `patient_should_owe` of the case with a dispute.
- The tracks, neutral findings and money saved of the grader. The self-test and the validator cover them.

A change to a rule has to be made in both `rules.py` and `lean/FairBill/Rules.lean` or `Claims.lean`.

## Sources

Each answer file lists its rule and source file. `medbill_bench/v4/sources.py` holds the numbers and checks them against the saved files. Plan terms, hospital policies, charges and incomes are made-up case facts.

## Open questions

- **V10 needs a certified coder.** Medicare's system normally rejects a separate claim like this one, and the manual does not spell out how the patient gets the money back. The key assumes that nothing extra is owed because the Part A deductible was met in August.
- **V09 needs a lookup.** The papers show only the package number, so a patient or model must know or look up how many units it holds. It is scored in both tracks, because a package size is not a fee schedule rate.
- **V09 and V10 amounts are national.** They have no local price adjustment, because the towns are fictional.
- **V05 evidence is strict.** The answer must cite the network status, the screening order or the "not grandfathered" line. Citing only the bill is a miss.
- **V05 guideline.** The task force page carries a note that federal agencies use its 2002 breast screening advice, so the key also cites the HRSA women's guidelines.
- **State law is not covered.** Only the federal rules listed are used.
- **Wording checks are narrow.** Two checks read the words of a finding: V04, and the missing assistance notice. They are word patterns, so an unusual wording can be missed. The V04 patterns did not change after models were run. The notice check was added because one model's answer raised that point, and it applies to every model and every 501(c)(3) bill alike.
- **The pages are tidy.** Every document is one clean page. Photos, long bills and missing pages are left for later.
- **Not reviewed by a certified coder or a lawyer.** Scores were published before such a review.
