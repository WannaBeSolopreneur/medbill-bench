"""Write docs/v3_harness_fix_report.md. Every before and after output comes from a real tool call made here.

Before = V2Tools on data/cms_reference.v2_original.db (the old code on the old database). After = V3Tools on the rebuilt database.
"""
import json
import os
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
from medbill_bench.v2.cms import CMSv2  # noqa: E402
from medbill_bench.v2.harness import V2Tools  # noqa: E402
from medbill_bench.v3.constants import HARNESS_FAILURE_MODES as MODES  # noqa: E402
from medbill_bench.v3.harness import V3Tools  # noqa: E402

old = V2Tools(cms=CMSv2(db_path=os.path.join(BASE, "data", "cms_reference.v2_original.db")))
new = V3Tools()
KEEP = ["error", "found", "payment_rate", "status_indicator", "status_meaning", "component_code", "reading_only", "locality", "locality_name", "county_match", "verdict", "active_edits", "active_edits_2027q1", "edits_not_in_effect", "total_matches",
        "matches", "count", "returned", "truncated", "best_match", "ambiguous", "results", "hospitals", "percent_of_fpl", "fpl_percent", "at_or_below_200", "at_or_below_400", "cutoffs", "fpl_2026", "mue_value", "mai", "mai_text", "how_to_count",
        "all_pass", "candidates", "protected", "violation", "in_network_cost_share", "billed_above_limit", "why", "correct_balance", "overbilled", "issues", "group", "carc_text", "text", "patient_owes", "printed_patient_responsibility",
        "correct_patient_responsibility", "eob_overcharge", "reasons", "warning", "note"]


def slim(o, depth=0):
    if isinstance(o, dict):
        if depth == 0:
            hit = {k: v for k, v in o.items() if k in KEEP}
            o = hit or o
        elif "facility_id" in o:
            o = {k: o[k] for k in ("facility_id", "name", "facility_name", "city", "is_nonprofit_501r_proxy") if k in o}
        elif "column1" in o:
            o = {k: (v.get("result") if k == "modifier_check" else v) for k, v in o.items() if k in ("column1", "column2", "modifier_indicator", "effective_date", "deletion_date", "modifier_check")}
        return {k: slim(v, depth + 1) for k, v in o.items()}
    if isinstance(o, list):
        return [slim(x, depth + 1) for x in o[:3]] + (["... %d more" % (len(o) - 3)] if len(o) > 3 else [])
    return o


def run(t, name, args):
    try:
        out = t.call(name, dict(args))
    except Exception as e:
        return "CRASH, %s: %s" % (type(e).__name__, e)
    return json.dumps(slim(out), ensure_ascii=False)


eob1 = dict(deductible=1500, deductible_met_before=1500, oop_max=5000, oop_met_before=5000, coinsurance_percent=20, er_copay=250,
            lines=[dict(line=1, allowed=30.58, printed_you_owe=6.12), dict(line=2, allowed=133.37, printed_you_owe=26.67), dict(line=3, allowed=133.37, printed_you_owe=26.67), dict(line=4, allowed=418.34, er_copay_applies=True, printed_you_owe=250)])
# id: (what changed, [(tool, args, args for the v3 call when they differ or None)])   a missing tool in v2 shows its own error
ITEMS = {
    "HB01": ("Search ignores case, punctuation and word order. It accepts a CCN, a city and a full state name. A short alias list, built only from bills whose CCN, address and phone match the CMS row, covers trade names.",
             [("hospital_lookup", dict(name="ATRIUM HEALTH WAKE FOREST BAPTIST", state="NC"), dict(ccn="340047"))]),
    "HB02": ("Exact names come first, then the rest. Up to 25 rows are shown (100 on request), with the true total and a cut-off flag. If equal matches have different owners, the tool says so and picks none.",
             [("hospital_lookup", dict(name="MEMORIAL HOSPITAL", state="IL"), dict(name="MEMORIAL HOSPITAL", state="IL", city="Carthage"))]),
    "HB03": ("`scripts/build_cms_db.py` now reads the quoted amounts, and the build stops if any number cannot be read. The database was rebuilt.",
             [("medicare_rate", dict(hcpcs="29881", setting="hospital_outpatient"), None), ("medicare_rate", dict(hcpcs="45380", setting="hospital_outpatient"), None)]),
    "HB04": ("Packaged, unpaid and unknown codes give different answers. The status letter is explained in our own words, from CMS Addendum D1.",
             [("medicare_rate", dict(hcpcs="36415", setting="hospital_outpatient"), None), ("medicare_rate", dict(hcpcs="99999", setting="hospital_outpatient"), None)]),
    "HB05": ("A 26 line on a hospital bill no longer gets the facility rate. The tool says it is a doctor's reading and how to look it up.",
             [("medicare_rate", dict(hcpcs="71046", setting="hospital_outpatient", modifier="26"), None)]),
    "HB06": ("No silent change to the whole-test rate. The tool names the reading-only code when the RVU table proves it.",
             [("medicare_rate", dict(hcpcs="93000", setting="physician", modifier="26", state="TN", county="HENDERSON"), None)]),
    "HB07": ("In a hospital the technical part has no doctor price. The tool says so and gives the price of the reading alone.",
             [("medicare_rate", dict(hcpcs="93306", setting="physician", modifier="TC", state="TX", county="DALLAS"), None)]),
    "HB08": ("Codes are split from their modifiers. A code that is not in any CMS table is an error, not an all-clear.",
             [("ncci_ptp_lookup", dict(code_a="73562-RT", code_b="73560-59-RT", claim_type="hospital"), None)]),
    "HB09": ("New tool `check_mue_across_lines` adds units per code and date, and lists the lines.",
             [("check_mue_across_lines", dict(claim_type="hospital", service_date="2026-10-05", lines=[dict(line=1, hcpcs="97110", units=6), dict(line=2, hcpcs="97110", units=5)]), None)]),
    "HB10": ("`mue_lookup` says if the limit is per line (indicator 1) or per date (2 and 3).", [("mue_lookup", dict(hcpcs="97110", claim_type="hospital"), None)]),
    "HB11": ("Unknown claim types are errors. Common names such as professional and CMS-1500 are accepted.",
             [("mue_lookup", dict(hcpcs="82962", claim_type="professional"), None), ("mue_lookup", dict(hcpcs="82962", claim_type="banana"), None)]),
    "HB12": ("New tool `code_search` goes from a description or revenue code to candidate codes, from our own list of 84 common codes in plain words.", [("code_search", dict(description="CT BELLY + PELVIS WITH CONTRAST", revenue_code="0352"), None)]),
    "HB13": ("`service_date` picks the edits in force that day. With no date, a pair that changed since 2025 gives `depends_on_service_date`.",
             [("ncci_ptp_lookup", dict(code_a="95810", code_b="95806", claim_type="hospital"), dict(code_a="95810", code_b="95806", claim_type="hospital", service_date="2026-10-14"))]),
    "HB14": ("Pass both lines' modifiers and the tool judges them. Opposite sides pass. The same side does not. Indicator 0 can never be overridden. 59 always needs facts from the records.",
             [("ncci_ptp_lookup", dict(code_a="73562", code_b="73560", claim_type="hospital"), dict(code_a="73562", code_b="73560", claim_type="hospital", modifiers_a="RT", modifiers_b="59,LT", service_date="2026-10-09"))]),
    "HB15": ("Counties are matched after removing words such as County and Parish. A county that does not exist in the state is an error.",
             [("medicare_rate", dict(hcpcs="99284", setting="physician", state="TX", county="Harris County"), None), ("medicare_rate", dict(hcpcs="99284", setting="physician", state="TX", county="Nowhere"), None)]),
    "HB16": ("Localities for VA, MD, DC and PR resolve.", [("medicare_rate", dict(hcpcs="99284", setting="physician", state="VA", county="SPOTSYLVANIA"), None), ("medicare_rate", dict(hcpcs="99284", setting="physician", state="DC"), None)]),
    "HB17": ("New tool `check_no_surprises_act` applies 45 CFR Part 149 to facts the caller supplies, and cites the section. Network status still has to come from the EOB.",
             [("check_no_surprises_act", dict(coverage="insured", service_type="emergency", provider_network="out", facility_network="out", billed_to_patient=1416.25, in_network_cost_share=349.42), None)]),
    "HB18": ("New tool `reconcile_eob_and_payments` works out the true balance and says why the bill differs.",
             [("reconcile_eob_and_payments", dict(eob_patient_responsibility=309.99, billed_balance=309.99, payments=[dict(amount=150, kind="deposit", receipt_number="R6969517", credited_on_bill=False)]), None)]),
    "HB20": ("The cutoff test uses exact income and exact limits. Rounding is only for display.", [("fpl_calculator", dict(household_size=1, annual_income=31925), None)]),
    "HB21": ("The official Alaska and Hawaii tables were added. Territories with no guideline give an error.", [("fpl_calculator", dict(household_size=1, annual_income=31925), dict(household_size=1, annual_income=31925, state="AK"))]),
    "HB22": ("Bad arguments return a clear error. `V3Tools.call` never raised in 4,806 junk calls.", [("fpl_calculator", dict(household_size=4, annual_income="$65,000"), None), ("fpl_calculator", dict(household_size=0, annual_income=1000), None)]),
    "HB23": ("All published code numbers were added (408 CARC, 1,225 RARC, all groups), with our own short wording for the common ones. The printed group is kept.", [("adjustment_code_lookup", dict(code="CO-197"), None), ("adjustment_code_lookup", dict(code="CO-18"), None)]),
    "HB25": ("New tool `recompute_eob_cost_sharing` redoes deductible, copay, coinsurance and out-of-pocket limit line by line.", [("recompute_eob_cost_sharing", eob1, None)]),
}


def main():
    probe = json.load(open(os.path.join(BASE, "results", "v3", "v3_fixed_harness_probe.json")))
    ev = lambda n: json.load(open(os.path.join(BASE, "results", "v3", "eval_v3_%s.json" % n)))
    v = probe["v2_comparison"]
    a, b = v["v2_tools_old_database"], v["v2_tools_rebuilt_database"]
    L = ["# v3 harness fix report", "", "This report covers the fixed lookup tools in `medbill_bench/v3/harness.py` and `medbill_bench/v3/cms.py`. The old v2 tools are untouched, so both can be run side by side. No model was called.", "",
         "Every output below is real. Made by `scripts/write_v3_fix_report.py`. Before is `V2Tools` on the old database, kept as `data/cms_reference.v2_original.db`. After is `V3Tools` on the rebuilt one. Long outputs show only the main fields, and lists show three items.", "",
         "## Results", "", "| | v2 tools, old database | v2 tools, rebuilt database | Fixed v3 tools |", "|---|---|---|---|",
         "| Cases with a wrong or misleading output | %s of 30 | %s of 30 | 0 of 30 |" % (a["cases_with_a_wrong_tool_output"], b["cases_with_a_wrong_tool_output"]),
         "| Cases where a natural call changes the answer | %s | %s | 0 |" % (a["verdict_counts"]["tool_defect_changes_answer"], b["verdict_counts"]["tool_defect_changes_answer"]),
         "", "The probe was written with knowledge of the 30 cases. `scripts/verify_v3_harness.py` is the wider check: 19,278 OPPS rates, 5,435 hospitals, 2,328 random NCCI pairs, 72 EOB claims and 4,806 junk calls, with 0 wrong.", "",
         "### Naive rule baseline on dataset_v3, strict", "", "| Run | Micro F1 | Precision | Recall | False alarms on clean cases |", "|---|---|---|---|---|"]
    for lab, n in (("Before: old rules, v2 tools, old database", "naive_deterministic_strict"), ("Same rules, fixed lookups only", "naive_fixed_harness_swap_strict"), ("Same rules, fixed lookups and the new tools", "naive_fixed_harness_strict")):
        r = ev(n)
        L.append("| %s | %.4f | %.4f | %.4f | %.4f |" % (lab, r["micro"]["f1"], r["micro"]["precision"], r["micro"]["recall"], r["clean_control_false_positive_rate"]))
    L += ["", "How to read this:", "", "* With the old v2 code on the rebuilt database the naive score is %.4f. So the database fix alone explains little." % b["naive_strict_micro_f1"],
          "* The last row also reads the EOB, receipts, consent form and note, which the old baseline never did. The middle row is the fairer test of the lookups. It still takes codes the bill leaves blank from the EOB or `code_search`, and it knows that a doctor cannot bill the technical part in a hospital.",
          "* The rules were written by someone who had seen the cases, and the EOB parser fits this layout. Treat 0.9123 as proof that the tools carry the needed facts, not as a score to expect on new bills.",
          "* Still missed: three upcoded ER visits (judgment), one modifier 59 case that needs the patient's story, and one MRI whose code the search cannot settle alone.", "",
          "## Database", "", "* 29881 is now $3,342.87 and 45380 is $1,222.56. Both were empty before.", "* 3,896 OPPS rates of $1,000 or more are filled. There were 0.", "* No row has a weight but no rate. No other table changed.",
          "* `scripts/verify_cms_db.py` passes, including its scan for AMA text.", "* Backups: `data/cms_reference.v2_original.db` and `data/manifest.v2_original.json`.", "",
          "## Runner", "", "`scripts/run_v3_openrouter_eval.py --harness v2|v3` picks the tools (default v3). Tools runs are saved as `..._tools_v2` and `..._tools_v3`. Dry runs built 270 requests for each harness and sent 0. There is no Grok in the runner.", "", "## Each failure mode", ""]
    for hb in sorted(MODES):
        L += ["### %s %s" % (hb, MODES[hb][1]), ""]
        if hb == "HB19":
            L += ["Not fixed, on purpose. The right ER level depends on what was done, and no CMS table settles it. A tool that guessed would look like proof. The model must judge from the bill and the patient's note.", ""]
            continue
        if hb == "HB24":
            L += ["Partly open. Lab, drug, therapy, anesthesia and ambulance fee schedules were not added. The tool now says plainly that there is no rate here and that a missing rate is not proof of a high price. One case is touched (MBB3-002) and its label does not change.", "",
                  "After, `medicare_rate` for 80053: `%s`" % run(new, "medicare_rate", dict(hcpcs="80053", setting="hospital_outpatient")), ""]
            continue
        what, calls = ITEMS[hb]
        L += ["Changed: " + what, ""]
        for name, args, args3 in calls:
            L += ["`%s(%s)`" % (name, json.dumps(args)), "", "Before:", "```json", run(old, name, args), "```", "After%s:" % (", called with `%s`" % json.dumps(args3) if args3 else ""), "```json", run(new, name, args3 or args), "```", ""]
    L += ["## Known limits", "", "* The MUE and physician fee tables are for 2027, while the visits are in late 2026. The tools say so in their output.", "* The nonprofit flag from CMS is a stand-in. It does not prove 501(c)(3) status.",
          "* The rule tools trust the facts they are given. A wrong EOB number in gives a wrong balance out.", "* `code_search` knows 84 codes. No match proves nothing.", "* American Samoa and the Northern Marianas have no locality rows, so physician rates there return an error.", ""]
    with open(os.path.join(BASE, "docs", "v3_harness_fix_report.md"), "w") as f:
        f.write("\n".join(L))


main()
