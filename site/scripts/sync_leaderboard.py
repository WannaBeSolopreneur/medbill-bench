#!/usr/bin/env python3
"""Collect verified benchmark numbers for the landing page. Standard library only.

Reads   results/, docs/, dataset_*/ and data/manifest.json (never changes them)
Writes  site/data/leaderboard.json
        site/js/leaderboard.fallback.js   the same data as a script, for file:// and failed loads

A model row is written only for a finished run: all 30 cases graded. An invalid answer counts as a miss.
If a needed source file is missing, the script stops and the old output stays as it was.

Every finished single v3 run (all 30 cases graded) is written, so one sync drops the
finished v3 model bars into the page. Partial runs are never written.

Usage: python3 site/scripts/sync_leaderboard.py
"""
import datetime as dt
import glob
import json
import os
import re
import sys

SITE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(SITE)
V3_CASES = 30
DISPUTE_CASES = 20
V3_LEADERBOARDS = ("v3_leaderboard.json", "frontier_leaderboard.json", "leaderboard.json")
NAMES = {
    "claude-opus-5.6": "Claude Opus 5.6", "gpt-6.3-astra": "GPT-6.3 Astra", "gemini-4-argon": "Gemini 4 Argon", "grok-4.7": "Grok 4.7",
    "gemma-3-4b-it": "Gemma 3 4B", "gemma-3-12b-it": "Gemma 3 12B", "gemma-4-26b-a4b-it": "Gemma 4 26B A4B", "ministral-3b-2512": "Ministral 3B",
}
MODES = {"naked": "No tools", "tools": "CMS tools", "tools_v3": "Fixed CMS tools", "tools_v2": "Old CMS tools"}


def src(*parts):
    return os.path.join(ROOT, *parts)


def load(*parts):
    with open(src(*parts), encoding="utf-8") as f:
        return json.load(f)


def clean_split(dataset):
    """(all cases, clean controls), counted from the answer keys."""
    keys = [json.load(open(p, encoding="utf-8")) for p in sorted(glob.glob(src(dataset, "cases", "*", "ground_truth.json")))]
    return len(keys), sum(1 for k in keys if k["is_clean_control"])


def score(rep, n_clean):
    m = rep["micro"]
    return {
        "f1": m["f1"], "precision": m["precision"], "recall": m["recall"], "tp": m["tp"], "fp": m["fp"], "fn": m["fn"],
        "exact": rep["exact_case_match_rate"],
        "clean_fp": round(rep["clean_control_false_positive_rate"] * n_clean), "clean_total": n_clean,
        "per_type": {k: v["f1"] for k, v in rep.get("per_type", {}).items()},
    }


def full_v3(rep):
    """A finished run has all 30 cases graded. An invalid answer is scored as a miss, as in v3_leaderboard.md."""
    return rep.get("n_cases") == V3_CASES and len(rep.get("cases", [])) == V3_CASES


def headline(name):
    return "grok" not in name.lower()


def v3_models(n_clean):
    """Rows from a finished leaderboard file, else from every full single run. Partial runs are always dropped."""
    for fn in V3_LEADERBOARDS:
        if not os.path.exists(src("results", "v3", fn)):
            continue
        rows = []
        for r in load("results", "v3", fn).get("rows", []):
            rep = r.get("strict") or {}
            if r.get("mode") in MODES and full_v3(rep):
                rows.append(dict(model=r["model"], mode=r["mode"], mode_label=MODES[r["mode"]], headline=headline(r["model"]), **score(rep, n_clean)))
        if rows:
            return {"status": "finished", "source": "results/v3/" + fn, "rows": rows}
    rows = []
    for path in sorted(glob.glob(src("results", "v3", "eval_v3_openrouter_*.json"))):
        hit = re.fullmatch(r"eval_v3_openrouter_(.+)_(naked|tools_v2|tools_v3|tools)_strict\.json", os.path.basename(path))
        if not hit:
            continue
        try:
            with open(path, encoding="utf-8") as f:
                rep = json.load(f)
        except ValueError:
            print("skip, not readable yet:", os.path.basename(path))
            continue
        if not full_v3(rep) or not rep.get("strict"):
            print("skip, partial run:", os.path.basename(path))
            continue
        slug, mode = hit.groups()
        rows.append(dict(model=NAMES.get(slug, slug), mode=mode, mode_label=MODES[mode], headline=headline(slug), **score(rep, n_clean)))
    return {"status": "finished" if len(rows) >= 10 else ("some_runs_done" if rows else "in_progress"), "source": "results/v3/eval_v3_openrouter_*.json", "rows": rows}


def dispute_models():
    rows = []
    for path in sorted(glob.glob(src("results", "dispute", "eval_dispute_openrouter_*.json"))):
        hit = re.fullmatch(r"eval_dispute_openrouter_(.+)_(naked|tools)\.json", os.path.basename(path))
        if not hit:
            continue
        try:
            with open(path, encoding="utf-8") as f:
                rep = json.load(f)
        except ValueError:
            continue
        if rep.get("scenarios") != DISPUTE_CASES or rep.get("unanswered") != [] or not rep.get("strict"):
            print("skip, partial run:", os.path.basename(path))
            continue
        slug, mode = hit.groups()
        rows.append({"model": NAMES.get(slug, slug), "mode": mode, "mode_label": MODES[mode], "headline": headline(slug),
                     "f1": rep["micro"]["f1"], "f1_without_basics": rep["micro_without_basics"]["f1"], "clean_restraint": rep["clean_bill_restraint_rate"]})
    return rows


def build():
    # v2
    n2, clean2 = clean_split("dataset_v2")
    v2_rows, traps2, hn2 = [], None, None
    for r in load("results", "v2", "v2_leaderboard.json")["rows"]:
        rep = r["strict"]
        if r["model"].startswith("Oracle"):
            continue
        if rep["n_cases"] != n2:
            raise SystemExit("v2 row for %s covers %s of %s cases" % (r["model"], rep["n_cases"], n2))
        traps2, hn2 = rep["micro"]["tp"] + rep["micro"]["fn"], rep["hard_negatives"]["total"]
        base = r["model"].startswith("Naive")
        v2_rows.append(dict(model="Simple rules baseline" if base else r["model"], mode="baseline" if base else r["mode"], headline=headline(r["model"]), **score(rep, clean2)))

    # v3 probes
    old, new = load("results", "v3", "v2_harness_breakage_probe.json"), load("results", "v3", "v3_fixed_harness_probe.json")
    n3, clean3 = clean_split("dataset_v3")
    cases = [{"id": c["case_id"], "wrong": bool(c["defects"]), "changes_answer": c["verdict"] == "tool_defect_changes_answer"} for c in old["cases"]]
    before = new["v2_comparison"]["v2_tools_old_database"]
    if sum(c["wrong"] for c in cases) != before["cases_with_a_wrong_tool_output"]:
        raise SystemExit("the two v3 probe files disagree on the number of wrong cases")
    with open(src("docs", "v3_harness_breakage_audit.md"), encoding="utf-8") as f:
        classes = re.findall(r"^\| HB\d\d \|.*?\| (tool_defect|tool_gap_missing_capability|model_reasoning) \|", f.read(), re.M)
    naive = []
    for label, fn in (("Old tools", "eval_v3_naive_deterministic_strict.json"), ("Fixed lookups", "eval_v3_naive_fixed_harness_swap_strict.json"), ("Fixed lookups and new tools", "eval_v3_naive_fixed_harness_strict.json")):
        rep = load("results", "v3", fn)
        naive.append({"label": label, "f1": rep["micro"]["f1"], "precision": rep["micro"]["precision"], "recall": rep["micro"]["recall"]})

    # dispute
    oracle, form = load("results", "dispute", "eval_dispute_oracle_strict.json"), load("results", "dispute", "eval_dispute_template_strict.json")
    tactics = {}
    scenarios = load("dataset_dispute", "index.json")["scenarios"]
    for s in scenarios:
        t = tactics.setdefault(s["tactic"], {"id": s["tactic"], "scenarios": 0, "clean": 0})
        t["scenarios"] += 1
        t["clean"] += bool(s["is_control"])
    for t in tactics.values():
        t["form_letter_f1"] = form["by_tactic"][t["id"]]["f1"]
    n_clean = sum(t["clean"] for t in tactics.values())

    man = load("data", "manifest.json")
    rows = {k: v["rows"] for k, v in man["tables"].items()}
    return {
        "generated_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "grading": "strict",
        "v2": {"n_cases": n2, "clean_controls": clean2, "trap_cases": n2 - clean2, "traps": traps2, "hard_negatives": hn2, "rows": v2_rows},
        "v3": {
            "n_cases": n3, "clean_controls": clean3,
            "probe": {"cases": cases,
                      "before": {"wrong": before["cases_with_a_wrong_tool_output"], "changes_answer": before["verdict_counts"]["tool_defect_changes_answer"]},
                      "after": {"wrong": len(set(new["cases_wrong"]) | set(new["cases_misleading"])), "changes_answer": new["verdict_counts"].get("tool_defect_changes_answer", 0)}},
            "failure_modes": {"total": len(classes), "tool_defects": classes.count("tool_defect"), "missing_tools": classes.count("tool_gap_missing_capability"), "reasoning_gaps": classes.count("model_reasoning")},
            "naive": naive, "models": v3_models(clean3)},
        "dispute": {"scenarios": len(scenarios), "clean_controls": n_clean, "tactics": list(tactics.values()),
                    "answer_key_f1": oracle["micro"]["f1"], "form_letter_f1": form["micro"]["f1"], "form_letter_f1_without_basics": form["micro_without_basics"]["f1"],
                    "form_letter_clean_left_alone": round(form["clean_bill_restraint_rate"] * n_clean), "models": dispute_models()},
        "cms": {"ncci_ptp": rows["ncci_ptp"], "hospitals": rows["hospitals"], "hospitals_nonprofit": man["derived_counts"]["hospitals_nonprofit"], "opps": rows["opps_addendum_b"],
                "opps_restored": man["derived_counts"]["opps_rates_1000_or_more"], "mue": rows["ncci_mue"], "pfs_rvu": rows["pfs_rvu"], "gpci": rows["gpci"]},
    }


def write(path, text):
    path = os.path.realpath(path)
    if not path.startswith(os.path.realpath(SITE) + os.sep):
        raise SystemExit("refusing to write outside site/: " + path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(path + ".tmp", path)
    print("wrote", os.path.relpath(path, SITE))


def main():
    try:
        data = build()
    except (OSError, KeyError, ValueError) as e:
        sys.exit("sync stopped, nothing written: %s: %s" % (type(e).__name__, e))
    text = json.dumps(data, indent=1)
    write(os.path.join(SITE, "data", "leaderboard.json"), text + "\n")
    write(os.path.join(SITE, "js", "leaderboard.fallback.js"), "/* Made by scripts/sync_leaderboard.py. Do not edit by hand. */\nwindow.MBB_FALLBACK = " + text + ";\n")
    print("v3 model rows:", len(data["v3"]["models"]["rows"]), data["v3"]["models"]["status"], "| dispute model rows:", len(data["dispute"]["models"]))


if __name__ == "__main__":
    main()
