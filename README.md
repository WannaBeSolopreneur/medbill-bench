# MedBill Bench

**Fight unfair US medical bills with 100% open-source, on-device AI.**

MedBill Bench is a public, reproducible benchmark for checking US medical bills. It uses realistic synthetic itemized bills with exact answer keys, built on public CMS data: the Medicare Physician Fee Schedule RVUs and GPCIs, OPPS Addendum B hospital outpatient rates, NCCI bundling edits and MUE unit limits, CMS Hospital General Information for nonprofit charity care, and the No Surprises Act rules.

**Live interactive site: [wannabesolopreneur.github.io/medbill-bench](https://wannabesolopreneur.github.io/medbill-bench/)**

![MedBill Bench landing page](site/previews/hero_desktop.png)

## The goal

Patients get bills with duplicate charges, unbundled procedures, unit limit violations, huge markups over Medicare rates, math errors, missed charity care, and surprise bills. Finding the error is only half the fight, because hospital billing offices often push back.

The long-term goal is a truly 100% offline, open-source consumer bill auditor and dispute coach that runs on a phone, so private health and billing data never leaves the device. This benchmark measures how close we are.

## What is in the repo

| Part | Folder | What it tests |
|---|---|---|
| v1 | `dataset/` | 50 synthetic UB-04 and CMS-1500 style bills, including phone-photo versions |
| v2 Hard Mode | `dataset_v2/` | 40 multi-document cases (bill, EOB, doctor bill, estimate, consent) with 66 traps and 10 clean controls |
| v3 Harness-Breaker | `dataset_v3/` | 30 cases built to break the CMS lookup harness, with 31 traps, 39 hard negatives and 8 clean controls |
| v4 | `dataset_v4/` | 100 public cases with 0 to 5 billing problems, graded on cited evidence. 50 more cases are held out. Three frontier models have v4.1 scores. See [`docs/v4_dataset.md`](docs/v4_dataset.md) and [`docs/v4_1_changes.md`](docs/v4_1_changes.md) |
| Dispute Coach | `dataset_dispute/` | 20 two-turn scenarios where the model writes a dispute email, then answers a hospital denial |
| CMS harness | `medbill_bench/v3/` | Deterministic lookups and checks for rates, NCCI, MUE, EOB math, payments and the No Surprises Act |
| Landing page | `site/` | Static 3D interactive page with the leaderboards |

## Results

### v2 Hard Mode (40 cases)

| Model | Mode | Micro F1 | Exact case | Clean false positives |
|---|---|---|---|---|
| Gemini 4 Argon | CMS tools | 1.0000 | 100% | 0/10 |
| Claude Opus 5.6 | CMS tools | 0.9925 | 97.5% | 0/10 |
| GPT-6.3 Astra | CMS tools | 0.9925 | 97.5% | 0/10 |
| Grok 4.7 | CMS tools | 0.9925 | 97.5% | 0/10 |
| Claude Opus 5.6 | naked | 0.9612 | 87.5% | 0/10 |
| GPT-6.3 Astra | naked | 0.9385 | 80.0% | 2/10 |
| Gemini 4 Argon | naked | 0.9219 | 75.0% | 1/10 |
| Grok 4.7 | naked | 0.8739 | 75.0% | 0/10 |
| Naive script | code | 0.4681 | 22.5% | 3/10 |

Grok 4.7 naked timed out on 2 cases, which were scored as misses. Full tables are in [`results/v2/v2_leaderboard.md`](results/v2/v2_leaderboard.md).

### v3 Harness-Breaker (30 cases)

The v3 audit found 25 failure modes in the first harness, including 3,896 hospital OPPS rates of $1,000 or more that were lost by a parsing bug. The old tools gave wrong or misleading output on 18 of 30 cases and changed the final answer on 11 of 30. After the fix, both numbers are 0 of 30.

| Model | Mode | Micro F1 | Exact case | Clean false positives |
|---|---|---|---|---|
| GPT-6.3 Astra | fixed v3 tools | 1.0000 | 100% | 0/8 |
| Gemini 4 Argon | fixed v3 tools | 1.0000 | 100% | 0/8 |
| Claude Opus 5.6 | fixed v3 tools | 1.0000 | 100% | 0/8 |
| Claude Opus 5.6 | naked | 0.9375 | 86.7% | 3/8 |
| GPT-6.3 Astra | naked | 0.9206 | 86.7% | 2/8 |
| **Deterministic script** | **fixed v3 harness** | **0.9123** | **86.7%** | **0/8** |
| Gemini 4 Argon | naked | 0.8525 | 70.0% | 4/8 |
| Gemma 4 26B-A4B | fixed v3 tools | 0.5085 | 33.3% | 3/8 |
| Gemma 3 12B | naked | 0.2975 | 3.3% | 8/8 |
| Ministral 3B (phone-sized) | fixed v3 tools | 0.2791 | 10.0% | 7/8 |
| Gemma 3 12B | fixed v3 tools | 0.2564 | 6.7% | 8/8 |
| Ministral 3B (phone-sized) | naked | 0.2222 | 3.3% | 7/8 |
| Gemma 3 4B (phone-sized) | naked | 0.1017 | 0.0% | 8/8 |

**Headline finding for on-device AI.** With the fixed harness, all three frontier models scored a perfect 1.0000. Small models did not, even with the same perfect tools. Ministral 3B made 1,676 tool calls, often with bad arguments, and Gemma 3 12B never called a tool. The local deterministic harness script alone reached **0.9123 F1 with 0 of 8 clean bills falsely flagged, for $0**, beating naked Gemini 4 Argon (0.8525) and nearly tying naked GPT-6.3 Astra (0.9206). So the promising phone design is harness-first: local code runs the CMS, NCCI, MUE, EOB and No Surprises Act checks, and a small on-device model reads the bill and writes the plain-English explanation and dispute letters.

Full tables are in [`results/v3/v3_leaderboard.md`](results/v3/v3_leaderboard.md), the audit is in [`docs/v3_harness_breakage_audit.md`](docs/v3_harness_breakage_audit.md), and the fix report is in [`docs/v3_harness_fix_report.md`](docs/v3_harness_fix_report.md).

### v4.1 (100 public cases)

Three frontier models and Gemma 3 12B answered the 100 public cases from memory, with no tools. All 140 problems are scored, including the 15 whose amount depends on a Medicare price. A twin pair counts once, so the headline is out of 80. The three frontier models answered the 16 cases changed in version 4.1 again, and their other 84 answers are their original answers graded with the v4.1 key. Gemma 3 12B answered all 100 cases once on December 28, 2026. See [`docs/v4_1_changes.md`](docs/v4_1_changes.md).

| Model | Cases fully right (of 80) | Problems found (of 140) | Right total owed (of 99) | False alarms | F1 | Certain dollars saved (of $59,848.93) |
|---|---|---|---|---|---|---|
| Claude Opus 5.6 | 64 (80.0%) | 123 | 89 | 1 | 0.932 | $58,652.36 (98.0%) |
| GPT-6.3 Astra | 58 (72.5%) | 120 | 86 | 8 | 0.896 | $55,559.98 (92.8%) |
| Gemini 4 Argon | 50 (62.5%) | 112 | 78 | 12 | 0.848 | $52,954.10 (88.5%) |
| Gemma 3 12B | 0 (0.0%) | 13 | 21 | 142 | 0.088 | $3,149.68 (5.3%) |

F1 is 2 x TP / (2 x TP + FP + FN), where TP is problems found, FP is false alarms and FN is problems missed. A finding with the right lines and a wrong amount counts as a miss. With the 15 Medicare price problems made optional (`--track lookup-optional`, out of 79), Claude Opus 5.6, GPT-6.3 Astra, Gemini 4 Argon and Gemma 3 12B had 72, 67, 59 and 1 cases fully right. Full tables, money saved and run settings are in [`results/v4_1/v4_1_leaderboard.md`](results/v4_1/v4_1_leaderboard.md).

### v4 (first version, kept for the record)

The first published v4 scores used the first papers, key and scoring. They were 53, 46 and 45 of 80 for Claude Opus 5.6, GPT-6.3 Astra and Gemini 4 Argon. Full tables are in [`results/v4/v4_leaderboard.md`](results/v4/v4_leaderboard.md).

### Dispute Coach and hospital pushback

Each of the 20 scenarios has two turns. Turn 1 grades the first dispute email and a coaching checklist for the patient. Turn 2 gives the model a realistic hospital billing denial and grades the rebuttal email and the next escalation step. Three scenarios are clean controls where the hospital is right and the model should tell the patient not to dispute.

The hospital replies use 8 real-world denial tactics: chargemaster excuses, "our coders verified modifier 59", intake financial agreements used against No Surprises Act rights, charity care myths, short collections threats that ignore the 120-day hold on extraordinary collection actions, EOB, deposit and secondary insurer excuses, missing procedure codes on portal bills, and double-billed technical fees.

The deterministic grader checks dollar amounts, codes, legal citations, deadlines, phone numbers, whether the pushback was refuted, the escalation choice and clean-bill restraint, and it penalizes invented facts. The answer key scores 1.0000. A generic form letter scores 0.5540 (0.2884 without the easy fields) and leaves 0 of 3 clean bills alone. No model has been run on this track yet.

## Reproduce

```bash
git clone https://github.com/WannaBeSolopreneur/medbill-bench.git
cd medbill-bench
python3 -m venv .venv && source .venv/bin/activate
pip install -e .
sudo apt-get install poppler-utils   # provides pdftotext

# Build the local CMS reference database (downloads the public CMS files)
python3 scripts/build_cms_db.py
python3 scripts/verify_cms_db.py
```

Validate the datasets and run the answer-key and baseline checks:

```bash
python3 -m medbill_bench.v2.validate
python3 -m medbill_bench.v3.validate
python3 -m medbill_bench.dispute.validate
python3 -m medbill_bench.v4.validate
python3 -m medbill_bench.v4.selftest
python3 -m medbill_bench.v4.lean_check   # Lean 4 proofs of the 100 public v4 cases, needs Lean 4, see docs/v4_pilot.md
python3 -m medbill_bench.v4.lean_check --private   # the same for the 50 held-out cases, if they are on this machine
python3 scripts/verify_v3_harness.py

python3 scripts/run_v2_naive_harness_baseline.py
python3 scripts/run_v3_naive_fixed_harness_baseline.py
python3 scripts/run_dispute_naive_baseline.py

python3 -m medbill_bench.v2.grader --strict results/v2/predictions/oracle
python3 -m medbill_bench.v3.grader --strict results/v3/predictions/oracle
```

### v4

A fresh clone can check, run and grade v4 without the CMS databases, which git ignores. The runner, the oracle and the grader read only the files in `dataset_v4/`. `validate` also passes, but without the Q4 2026 database and the saved CMS source files it skips the checks that compare the reference values and the quoted sources with them, and prints each one as `SKIPPED`. To run every check, build the database with `python3 scripts/build_cms_db_2026q4.py` first.

Check the grader on the answer key:

```bash
python3 -m medbill_bench.v4.oracle --out /tmp/v4_oracle
python3 -m medbill_bench.v4.grader --strict /tmp/v4_oracle
python3 -m medbill_bench.v4.grader --strict --track lookup-optional /tmp/v4_oracle
python3 -m medbill_bench.v4.grader --strict /tmp/v4_oracle --only dataset_v4/lite.json
```

Run a model through OpenRouter with `scripts/run_v4_openrouter_eval.py`. It sends only the patient prompt from `medbill_bench/v4/prompt.py`, which is the patient's note, the date and the numbered documents. It never sends the answer key or the facts. Every run is from memory, with no tools. Any OpenRouter model id works. The key is read from `OPENROUTERKEY`. `--dry-run` builds the requests and sends nothing, and does not need a key.

```bash
python3 scripts/run_v4_openrouter_eval.py --set lite --models google/gemma-3-12b-it --dry-run
python3 scripts/run_v4_openrouter_eval.py --set lite --models anthropic/claude-opus-5.6 --workers 4 --out results/v4_1
python3 scripts/run_v4_openrouter_eval.py --models anthropic/claude-opus-5.6 --workers 4 --out results/v4_1

python3 -m medbill_bench.v4.grader results/v4_1/predictions/openrouter_claude-opus-5.6 --only dataset_v4/lite.json
python3 -m medbill_bench.v4.grader results/v4_1/predictions/openrouter_claude-opus-5.6
```

`--set lite` runs the 30 cases in `dataset_v4/lite.json`, and `--set public` (the default) runs all 100 public cases. Answers go to `predictions/openrouter_<model>/` under the `--out` folder. Without `--out` that is `results/v4`, which holds the published answers to the first version. A case that already has a saved answer is skipped, so run the same command again to resume, and move that folder away before a fresh run. The runner grades the chosen set at the end and writes the report to the same `--out` folder. The headline is the number of cases fully right, with every problem scored. This is the grader's default, `--track all-problems`. It counts a twin pair once, so the public set is out of 80 and lite is out of 23. With `--track lookup-optional` the 15 problems that need a Medicare price are optional and cases that hold only such problems are left out, so the counts are 79 and 22. The old names `with-tools` and `no-tools` still work for these two options.

Run models through OpenRouter (the key is read from the `OPENROUTERKEY` environment variable and is never written to disk):

```bash
python3 scripts/run_v3_openrouter_eval.py --dry-run
python3 scripts/run_v3_openrouter_eval.py --models anthropic/claude-opus-5.6 --modes naked,tools --workers 4

python3 scripts/run_dispute_openrouter_eval.py --dry-run
python3 scripts/run_dispute_openrouter_eval.py --models anthropic/claude-opus-5.6 --modes tools --workers 4

python3 site/scripts/sync_leaderboard.py   # refresh the landing page numbers
```

Preview the site locally with `python3 -m http.server 8000 --directory site`.

## Data licensing and AMA CPT text

The American Medical Association owns CPT descriptive text, and CMS distributes some files under an AMA clickwrap license. For that reason this repo does **not** include the CMS reference database or the raw CMS downloads. Instead it ships `scripts/build_cms_db.py` and `data/manifest.json`, which record the source URLs and SHA-256 checksums, so anyone can rebuild the database locally. The builder drops every description, descriptor and rationale column, and `scripts/verify_cms_db.py` checks that none remain.

The synthetic bills use procedure code numbers with our own plain-English descriptions, never AMA CPT descriptions.

## Not legal or medical advice

MedBill Bench is a research benchmark. Its bills are synthetic, and its outputs and sample letters are not legal, medical, billing or financial advice. Check important disputes with your insurer, a patient advocate, or a qualified professional.

## License

Code and synthetic data are released under the [MIT License](LICENSE). Third-party files in `site/vendor/` keep their own licenses (Three.js under MIT, fonts under SIL OFL 1.1).
