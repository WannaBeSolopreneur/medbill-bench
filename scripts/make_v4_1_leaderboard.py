"""Builds results/v4_1/v4_1_leaderboard.md and .json from the grade reports in results/v4_1/grades.

Grade reports first, for each model:
  python3 -m medbill_bench.v4.grader results/v4_1/predictions/openrouter_MODEL --json > results/v4_1/grades/MODEL_all100_all-problems.json
  python3 -m medbill_bench.v4.grader results/v4_1/predictions/openrouter_MODEL --track lookup-optional --json > results/v4_1/grades/MODEL_all100_lookup-optional.json
"""
import json, os

G = "results/v4_1/grades"
NAMES = {"claude-opus-5.6": "Claude Opus 5.6", "gpt-6.3-astra": "GPT-6.3 Astra", "gemini-4-argon": "Gemini 4 Argon", "gemma-3-12b-it": "Gemma 3 12B"}
PUBLISHED_V4 = {"claude-opus-5.6": 53, "gpt-6.3-astra": 46, "gemini-4-argon": 45}


def load(name):
    return json.load(open(os.path.join(G, name + ".json")))


def row(j):
    c = j["money"]["certain"]
    d = j["money"]["disputable"]
    tp = j["scored_problems_found"]
    fn = j["scored_problems"] - tp
    fp = j["false_alarms"]
    return dict(cases_fully_right=j["cases_fully_right"], units=j["units"], problems_found=tp, problems=j["scored_problems"],
                right_total=j["right_total"], total_cases=j["total_cases"], false_alarms=fp, cases_with_a_false_alarm=j["cases_with_a_false_alarm"],
                f1=round(2 * tp / (2 * tp + fp + fn), 3),
                certain_potential=c["potential"], certain_saved=c["saved"], certain_lost=c["lost"], average_share_saved=j["money"]["average_share_saved"],
                disputable_potential=d["potential"], disputable_saved=d["saved"], wrongly_challenged=j["money"]["wrongly_challenged"],
                original_metric=j["pairs_solved"], original_pairs=j["pairs"])


def usd(x):
    return "$" + format(x, ",.2f")


def pct(a, b):
    return "%.1f%%" % (100.0 * a / b) if b else "n/a"


full = {m: row(load(m + "_all100_all-problems")) for m in NAMES}
lookup_optional = {m: row(load(m + "_all100_lookup-optional")) for m in NAMES}

lines = ["# FairBill Bench v4.1 leaderboard", "",
         "Version 4.1 fixes the answer key, the rules and the papers of 16 public cases. The original v4 results are kept unchanged in results/v4.", "",
         "## Full score, all 100 public cases and all 140 problems (the headline)", "",
         "Every model answered from memory, without tools. All 140 problems are scored, including the 15 whose amount depends on a Medicare price. This is the grader's default, the all-problems score. The owner chose it because it shows the full result of a model answering from memory. Claude Opus 5.6, GPT-6.3 Astra and Gemini 4 Argon answered the 16 changed cases again, and their other 84 answers are their original v4 answers, graded with the v4.1 key. Gemma 3 12B answered all 100 cases once on December 28, 2026.", "",
         "| Model | Cases fully right | Problems found | Right total owed | False alarms | F1 | Certain dollars saved | Dollars lost to misses | Dollars wrongly challenged |",
         "|---|---|---|---|---|---|---|---|---|"]
for m, r in full.items():
    lines.append("| %s | %d of %d (%s) | %d of %d | %d of %d | %d in %d case%s | %.3f | %s of %s (%s) | %s | %s |" % (NAMES[m], r["cases_fully_right"], r["units"], pct(r["cases_fully_right"], r["units"]),
                 r["problems_found"], r["problems"], r["right_total"], r["total_cases"], r["false_alarms"], r["cases_with_a_false_alarm"], "" if r["cases_with_a_false_alarm"] == 1 else "s",
                 r["f1"], usd(r["certain_saved"]), usd(r["certain_potential"]), pct(r["certain_saved"], r["certain_potential"]), usd(r["certain_lost"]), usd(r["wrongly_challenged"])))
lines += ["", "## How the columns are counted", "",
          "1. A case is fully right when every scored problem is found with the right rule, amount and cited lines, the total owed is right, and no false alarm is raised. A twin pair counts once.",
          "2. A problem is found only with the right rule, the right amount and the right cited lines. A finding with the right lines and a wrong amount counts as a miss.",
          "3. False alarms are counted on every case, not only on clean ones. A finding that cites a missed problem's evidence counts as a miss, not as a false alarm.",
          "4. F1 is 2 x TP / (2 x TP + FP + FN). TP is the scored problems found. FP is the false alarms. FN is the scored problems that were not found.", "",
          "## How money saved is counted", "",
          "1. Potential is the sum of the answer key's amounts in the fixed order, so no dollar is counted twice.",
          "2. Saved is what the rules engine removes when only the problems the model got right are corrected.",
          "3. Certain dollars are amounts that are not owed or must be refunded. They are the headline. Disputable dollars, such as prices far above Medicare, are reported apart.",
          "4. False alarms are not subtracted from dollars saved. The dollars a model challenged without reason are reported apart as dollars wrongly challenged.",
          "5. Dollars lost to misses are potential minus saved.",
          "6. The full score counts every problem in both saved and potential. The lookup-optional score leaves the problems that need a Medicare price out of both.", "",
          "| Model | Disputable dollars saved | Disputable potential |", "|---|---|---|"]
for m, r in full.items():
    lines.append("| %s | %s | %s |" % (NAMES[m], usd(r["disputable_saved"]), usd(r["disputable_potential"])))
lines += ["", "Disputable dollars saved can be higher than their potential, because a disputable problem found on dollars that also carry a missed certain problem removes those dollars too.", "",
          "## Other views", "",
          "Original v4 metric with the v4.1 key, out of 80:", ""]
for m, r in full.items():
    lines.append("- %s: %d of %d. %s" % (NAMES[m], r["original_metric"], r["original_pairs"], "Published v4 score: %d of 80." % PUBLISHED_V4[m] if m in PUBLISHED_V4 else "Not run on the first v4."))
lines += ["", "Lookup-optional score (grader option --track lookup-optional). The 15 problems that need a Medicare price are optional, and four cases that hold only such problems are left out, so it is out of 79:", ""]
for m, r in lookup_optional.items():
    lines.append("- %s: %d of %d cases fully right, %d of %d problems found, %d false alarm%s, F1 %.3f, certain dollars saved %s of %s." % (NAMES[m], r["cases_fully_right"], r["units"], r["problems_found"], r["problems"], r["false_alarms"], "" if r["false_alarms"] == 1 else "s", r["f1"], usd(r["certain_saved"]), usd(r["certain_potential"])))
lines += ["", "## Run settings", "",
          "1. One run per model per case, through OpenRouter.",
          "2. Temperature 0 was sent to Gemini 4 Argon and Gemma 3 12B. Claude Opus 5.6 and GPT-6.3 Astra used their defaults.",
          "3. Reasoning was left at each provider's default.",
          "4. The answer limit was 32,000 tokens, except for Gemma 3 12B, whose limit was 16,384 tokens, its listed output limit.",
          "5. The original v4 runs were on December 27, 2026, from 9:04 PM to 9:42 PM CST. The 16 changed cases were answered again on December 27, 2026, from 11:29 PM to 11:31 PM CST for Claude Opus 5.6, and on December 28, 2026, from 12:24 AM to 12:31 AM CST for GPT-6.3 Astra and Gemini 4 Argon. Gemma 3 12B answered all 100 cases on December 28, 2026, from 12:50 AM to 12:58 AM CST. Its answer to FB4-088 could not be read twice and was read on the third try.", "",
          "## Known limits", "",
          "1. In FB4-076 Claude Opus 5.6, GPT-6.3 Astra and Gemini 4 Argon all flagged a $26 doctor's reading line (71046-26) on the hospital's outpatient bill. The key scores it as a false alarm. Medicare usually has the doctor bill a reading on a CMS-1500, so a certified coder should check this design.",
          "2. When problems share dollars, the key accepts the fixed-order amount and one other amount. An answer that splits shared dollars in a third consistent way is marked wrong, as in FB4-088.",
          "3. The rules have not been reviewed by a certified coder or a lawyer.", ""]
open("results/v4_1/v4_1_leaderboard.md", "w").write("\n".join(lines))
json.dump({"full_score_all_problems": full, "lookup_optional": lookup_optional,
           "f1_definition": "2*TP/(2*TP+FP+FN), TP = scored problems found, FP = false alarms, FN = scored problems not found. A finding with the right lines and a wrong amount counts as a miss."},
          open("results/v4_1/v4_1_leaderboard.json", "w"), indent=1)
print("\n".join(lines))
