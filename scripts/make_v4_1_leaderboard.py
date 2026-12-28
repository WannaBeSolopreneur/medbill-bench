"""Builds results/v4_1/v4_1_leaderboard.md and .json from the grade reports in results/v4_1/grades."""
import json, os

G = "results/v4_1/grades"
NAMES = {"claude-opus-5.6": "Claude Opus 5.6", "gpt-6.3-astra": "GPT-6.3 Astra", "gemini-4-argon": "Gemini 4 Argon"}


def load(name):
    return json.load(open(os.path.join(G, name + ".json")))


def row(j):
    c = j["money"]["certain"]
    d = j["money"]["disputable"]
    return dict(cases_fully_right=j["cases_fully_right"], units=j["units"], problems_found=j["scored_problems_found"], problems=j["scored_problems"],
                right_total=j["right_total"], total_cases=j["total_cases"], false_alarms=j["false_alarms"], cases_with_a_false_alarm=j["cases_with_a_false_alarm"],
                certain_potential=c["potential"], certain_saved=c["saved"], certain_lost=c["lost"], average_share_saved=j["money"]["average_share_saved"],
                disputable_potential=d["potential"], disputable_saved=d["saved"], wrongly_challenged=j["money"]["wrongly_challenged"],
                original_metric=j["pairs_solved"], original_pairs=j["pairs"])


def usd(x):
    return "$" + format(x, ",.2f")


def pct(a, b):
    return "%.1f%%" % (100.0 * a / b) if b else "n/a"


full = {"claude-opus-5.6": row(load("opus_all100_no-tools"))}
full_tools = {"claude-opus-5.6": row(load("opus_all100_with-tools"))}
partial = {m: row(load(m + "_unchanged84_PARTIAL_no-tools")) for m in NAMES}

lines = ["# FairBill Bench v4.1 leaderboard (local, not published)", "",
         "Version 4.1 fixes the answer key, the rules and the papers of 16 public cases. The original v4 results are kept unchanged in results/v4.", "",
         "## Full score, no tools track (the headline)", "",
         "Only Claude Opus 5.6 has a full v4.1 score. It answered the 16 changed cases again on December 27, 2026. Its other 84 answers are the original v4 answers, graded with the v4.1 key.", "",
         "| Model | Cases fully right | Problems found | Right total owed | False alarms, all cases | Certain dollars saved | Dollars lost to misses | Dollars wrongly challenged |",
         "|---|---|---|---|---|---|---|---|"]
for m, r in full.items():
    lines.append("| %s | %d of %d (%s) | %d of %d | %d of %d | %d | %s of %s (%s) | %s | %s |" % (NAMES[m], r["cases_fully_right"], r["units"], pct(r["cases_fully_right"], r["units"]),
                 r["problems_found"], r["problems"], r["right_total"], r["total_cases"], r["false_alarms"], usd(r["certain_saved"]), usd(r["certain_potential"]),
                 pct(r["certain_saved"], r["certain_potential"]), usd(r["certain_lost"]), usd(r["wrongly_challenged"])))
lines += ["", "## Partial scores: the 84 cases whose papers did not change", "",
          "GPT-6.3 Astra and Gemini 4 Argon were not run again, to save money. These rows grade their original answers on the 84 cases whose papers and prompt did not change. They are partial results and are not full scores. Claude Opus 5.6 is graded on the same 84 cases so the rows can be compared.", "",
          "| Model | Cases fully right | Problems found | Right total owed | False alarms | Certain dollars saved | Dollars lost to misses | Dollars wrongly challenged |",
          "|---|---|---|---|---|---|---|---|"]
for m, r in partial.items():
    lines.append("| %s (partial) | %d of %d (%s) | %d of %d | %d of %d | %d in %d case%s | %s of %s (%s) | %s | %s |" % (NAMES[m], r["cases_fully_right"], r["units"], pct(r["cases_fully_right"], r["units"]),
                 r["problems_found"], r["problems"], r["right_total"], r["total_cases"], r["false_alarms"], r["cases_with_a_false_alarm"], "" if r["cases_with_a_false_alarm"] == 1 else "s", usd(r["certain_saved"]), usd(r["certain_potential"]),
                 pct(r["certain_saved"], r["certain_potential"]), usd(r["certain_lost"]), usd(r["wrongly_challenged"])))
o = full["claude-opus-5.6"]
t = full_tools["claude-opus-5.6"]
lines += ["", "## How money saved is counted", "",
          "1. Potential is the sum of the answer key's amounts in the fixed order, so no dollar is counted twice.",
          "2. Saved is what the rules engine removes when only the problems the model got right are corrected. A problem counts only with the right rule, amount and cited lines.",
          "3. Certain dollars are amounts that are not owed or must be refunded. They are the headline. Disputable dollars, such as prices far above Medicare, are reported apart.",
          "4. False alarms are not subtracted from dollars saved. The dollars a model challenged without reason are reported apart as dollars wrongly challenged.",
          "5. Dollars lost to misses are potential minus saved.",
          "6. In the no tools track, problems that need a Medicare price lookup are left out of both saved and potential.", "",
          "Disputable dollars, Claude Opus 5.6, all 100 cases: %s saved against a potential of %s. Saved can be higher than potential here, because a disputable problem found on dollars that also carry a missed certain problem removes those dollars too." % (usd(o["disputable_saved"]), usd(o["disputable_potential"])), "",
          "## Other views", "",
          "With tools track, for reference only. The models answered without tools, so this view also requires the Medicare price problems. Claude Opus 5.6: %d of %d cases fully right, %d of %d problems found." % (t["cases_fully_right"], t["units"], t["problems_found"], t["problems"]), "",
          "Original v4 metric with the v4.1 key, Claude Opus 5.6: %d of %d. The published v4 scores were 53, 46 and 45 of 80 for Claude Opus 5.6, GPT-6.3 Astra and Gemini 4 Argon." % (o["original_metric"], o["original_pairs"]), "",
          "## Run settings", "",
          "1. One run per model per case, through OpenRouter.",
          "2. Temperature 0 was sent only to Gemini 4 Argon. The other two models used their defaults.",
          "3. Reasoning was left at each provider's default.",
          "4. The answer limit was 32,000 tokens.",
          "5. The original v4 runs were on December 27, 2026, from 9:04 PM to 9:42 PM CST. The Claude Opus 5.6 rerun of the 16 changed cases was on December 27, 2026, from 11:29 PM to 11:31 PM CST.", "",
          "## Open questions before publishing", "",
          "1. In FB4-076 all three models flagged a $26 doctor's reading line (71046-26) on the hospital's outpatient bill. The key scores it as a false alarm. Medicare usually has the doctor bill a reading on a CMS-1500, so a certified coder should check this design.",
          "2. When problems share dollars, the key accepts the fixed-order amount and one other amount. An answer that splits shared dollars in a third consistent way is marked wrong, as in FB4-088.", ""]
open("results/v4_1/v4_1_leaderboard.md", "w").write("\n".join(lines))
json.dump({"full_no_tools": full, "full_with_tools_reference": full_tools, "partial_84_unchanged_no_tools": partial}, open("results/v4_1/v4_1_leaderboard.json", "w"), indent=1)
print("\n".join(lines))
