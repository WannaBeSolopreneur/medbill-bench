# FairBill Bench v4: the 150 cases

100 cases are public in `dataset_v4/`. 50 are held out and are not in this repository. The published scores in [`results/v4/v4_leaderboard.md`](../results/v4/v4_leaderboard.md) are for three frontier models on the first version of v4. The papers, the key and the scoring have changed since then, see [`v4_1_changes.md`](v4_1_changes.md).

| Problems in the case | Public | Held out | All | Lite |
|---|---|---|---|---|
| None (clean) | 33 | 17 | 50 | 8 |
| 1 | 20 | 10 | 30 | 7 |
| 2 | 27 | 13 | 40 | 8 |
| 3 to 5 | 20 | 10 | 30 | 7 |
| **Total** | **100** | **50** | **150** | **30** |

Every rule from V01 to V24 is broken at least 4 times in the public set, twice in the held-out set and once in lite. `dataset_v4/composition.json` has the exact counts. For the held-out set it and `splits.json` give numbers only.

- **Pilot:** FB4-001 to FB4-020 are the pilot cases, unchanged ([`v4_pilot.md`](v4_pilot.md)).
- **Twins:** each of the 30 single-problem cases has a clean twin with only the deciding facts changed. The other 20 clean cases stand alone and have several documents.
- **Look-alikes:** many cases hold lines that look wrong and are right, such as a visit on day 91 after surgery, units exactly at the limit, or an income just above a charity cutoff. The answer files list them as hard negatives.
- **Lite** is a public subset in `dataset_v4/lite.json`.

## How a case is made

| File in `medbill_bench/v4/` | What it does |
|---|---|
| `roster.py` | Chooses the problems, look-alikes, state, names and case numbers from a seed |
| `families.py` | Writes ten kinds of story: self-pay, insured, Medicare office, planned surgery, emergency, consent, screening, corrected claim, charity discount, Medicare stay |
| `world.py` | Works out the right amounts from the planned problems. It does not use `rules.py` |
| `composition.py` | Counts the cases, checks the targets, picks lite |

The validator reads the finished documents and works out the findings again with `rules.py`. The two must agree on every finding, amount and balance. Both were written by the same author, so a shared misreading of a rule would not show.

CMS rates, unit limits, code pairs and package sizes come from `data/v4_reference.json`. Each new answer file lists the ones it uses under `reference_values`, with the table, and the validator looks each one up in the database again. Charges, plan terms, hospital policies, incomes, people and places are made up.

## Check it

```bash
python3 -m medbill_bench.v4.validate
python3 -m medbill_bench.v4.twin_diff
python3 -m medbill_bench.v4.selftest
python3 -m medbill_bench.v4.composition          # --write also rewrites splits, lite and composition
python3 -m medbill_bench.v4.lean_check           # Lean 4 proofs, add --private for the held-out set
python3 -m medbill_bench.v4.oracle --out /tmp/oracle
python3 -m medbill_bench.v4.grader --strict /tmp/oracle
python3 -m medbill_bench.v4.grader --strict --track lookup-optional /tmp/oracle
python3 -m medbill_bench.v4.grader PREDICTIONS --only dataset_v4/lite.json
```

`validate`, `twin_diff`, `selftest`, `oracle` and `grader` take `--dataset dataset_v4_private` for the held-out set. Give `oracle` an `--out` folder outside the repository then, because its files are the answer key.

A fresh clone can run these without the CMS databases, which git ignores. Without `data/cms_reference_2026q4.db` and the saved CMS source files, `validate` skips the checks that compare the reference values and the quoted sources with them, and prints each one as `SKIPPED`. Build the database with `python3 scripts/build_cms_db_2026q4.py` to run every check.

## Run a model

`scripts/run_v4_openrouter_eval.py` runs OpenRouter models on v4. It sends only the patient prompt from `medbill_bench/v4/prompt.py`, never the answer key or the facts, and there are no tools. Any OpenRouter model id works. The key is read from `OPENROUTERKEY`.

```bash
python3 scripts/run_v4_openrouter_eval.py --set lite --models google/gemma-3-12b-it --dry-run   # builds the requests, sends nothing
python3 scripts/run_v4_openrouter_eval.py --set lite --models anthropic/claude-opus-5.6 --workers 4 --out results/v4_1
python3 scripts/run_v4_openrouter_eval.py --models anthropic/claude-opus-5.6 --workers 4 --out results/v4_1          # all 100 public cases
python3 -m medbill_bench.v4.grader results/v4_1/predictions/openrouter_claude-opus-5.6 --only dataset_v4/lite.json
```

Answers are saved in `predictions/openrouter_<model>/` under the `--out` folder, which is `results/v4` unless you name another one. That folder holds the first published answers, so name a new one. Saved answers are skipped on the next run, so a stopped run resumes with the same command. The runner grades the chosen set at the end.

## The held-out set

`dataset_v4_private/` is ignored by git. It is built from the seed in `dataset_v4_private/SEED`:

```bash
python3 -m medbill_bench.v4.build --private              # rebuilds the same 50 cases from SEED
python3 -m medbill_bench.v4.build --private --new-seed   # first build only, never replaces a SEED
```

- **Back up `SEED` somewhere private.** Git does not have it, and without it these 50 cases cannot be rebuilt.
- **Never publish `SEED`.** With this code it gives every held-out case and answer.
- A change to the generator or to `data/v4_reference.json` can change the cases. Keep the commit used with any published score.
- The build stops if git would track the folder.

The generator is public, so the kinds of story are known. Only the cases themselves are secret.

## Scoring

The headline is **cases fully right**: every scored problem found, the right total owed and no false alarm. A twin pair counts once, and only if both cases are fully right. [`v4_pilot.md`](v4_pilot.md) says when one finding is right, and [`v4_rules.md`](v4_rules.md) covers shared dollars, the two scores and money saved.

| | All problems (headline, default) | Lookup-optional |
|---|---|---|
| V12, V13 and V22, whose amounts need a fee schedule | Required | Optional |
| Units (twin pairs and single cases) | 80 | 79 |
| Scored problems | 140 | 125 |
| Potential certain dollars | $59,848.93 | $59,269.35 |
| Potential disputable dollars | $9,786.40 | $2,870.00 |
| Score for answering "nothing is wrong" and the printed balance every time | 13 of 80 | 16 of 79 |

FB4-022, FB4-029, FB4-045 and FB4-059 hold only lookup problems, so the lookup-optional score leaves them out. Their clean twins, where they have one, count as single cases. That is why answering "nothing is wrong" scores more there.

The original v4 metric is still in every report. It asks for every problem and leaves out the total owed and extra findings on error cases. "Nothing is wrong" scores 13 of 80 on it.

## Limits to review

- **No certified coder or lawyer has reviewed the cases or the key.** They were checked by code, by the author and by AI models. One of those models is also a graded model. It did not grade any model's answers.
- **Small Medicare amounts.** Some problems are only $5 to $20, because the patient pays 20% of a low fee. Grading allows $1.00 either way.
- **V12 with V13:** a Medicare bill has both rules in play only when both are broken.
- **Medicare coding rules on self-pay and commercial bills** apply only because the bill prints `Coding rules: Medicare (CMS)`.
- **Drugs:** V09 uses ten drugs with the CMS payment limit and package sizes for the quarter.
- **Dates before October 1, 2026:** a few surgeries are earlier, but their 90-day package is looked up in the Q4 2026 file.
- **Clean pages only.** There are no photos or distorted scans.

## Lean check

All 24 rules are written a second time in Lean 4. Lean proves 100 of 100 public cases and 20 of 20 public twin pairs, and 50 of 50 held-out cases and 10 of 10 held-out twin pairs, with no `sorry`, `admit` or added axiom. The held-out Lean files are in `lean/FairBillPrivate/`, which git ignores. See the Lean check in [`v4_pilot.md`](v4_pilot.md).
