"""Counts the v4 cases and checks them against the plan: python -m medbill_bench.v4.composition [--write]

Prints the exact composition of the public, lite and private sets and stops with an error if a target is missed. --write also
saves splits.json, lite.json and composition.json in dataset_v4/. The private set appears there as numbers only.
"""
import argparse
import json
import os
import subprocess
import sys
from collections import Counter

from ..cms_lookup import BASE
from .build import dump
from .grader import key_findings, load_dataset
from .roster import BUCKETS, LITE, PRIVATE, PUBLIC, RULES, TARGET, shuffled
from .validate import bucket

OVERALL = dict(zip(BUCKETS, (50, 30, 40, 30)))


def rules_of(t):
    return [k["rule"] for k in key_findings(t)]


def lite(data):
    """30 public cases: 7 twin pairs, one more clean case, 8 with two problems and 7 with three to five. Every rule comes up."""
    size = {c: bucket(t) for c, t in data.items()}
    chosen, seen = [], Counter()

    def take(options, n, weight=lambda c: 0):
        for _ in range(n):
            c = min((c for c in options if c not in chosen), key=lambda c: (-sum(1 / (1 + seen[r]) ** 3 for r in rules_of(data[c])) / max(1, len(rules_of(data[c]))) ** .5 + weight(c), rank[c]))
            chosen.append(c)
            seen.update(rules_of(data[c]))
    rank = {c: i for i, c in enumerate(shuffled("fairbill-v4-lite-1", "lite", data))}
    pick = lambda b: [c for c in data if size[c] == b]
    take(pick("3-5"), LITE["3-5"])
    take(pick("2"), LITE["2"])
    take(pick("1"), LITE["1"])
    twins = {t["pair"]: c for c, t in data.items() if t["variant"] == "clean"}
    chosen += [twins[data[c]["pair"]] for c in chosen if size[c] == "1"]
    alone = [c for c in pick("clean") if data[c]["pair"] == c]
    chosen += sorted(alone, key=lambda c: (-len(data[c]["documents"]), rank[c]))[:LITE["clean"] - LITE["1"]]
    return sorted(chosen)


def count(data):
    size = Counter(bucket(t) for t in data.values())
    rules = Counter(r for t in data.values() for r in rules_of(t))
    looks = Counter(r for t in data.values() for r in t.get("rules_tested", [t["pair"]]) if r not in rules_of(t))
    kinds = Counter(p["title"] for t in data.values() for p in t["_docs"])
    return {"cases": len(data), "by_number_of_problems": {b: size[b] for b in BUCKETS}, "problems": sum(rules.values()), "problems_by_rule": {r: rules[r] for r in RULES},
            "cases_with_a_look_alike_by_rule": {r: looks[r] for r in RULES}, "twin_pairs": sum(t["variant"] == "error" and t["pair"] != c for c, t in data.items()),
            "clean_cases_without_a_twin": sum(t["variant"] == "clean" and t["pair"] == c for c, t in data.items()), "documents": sum(len(t["documents"]) for t in data.values()),
            "cases_where_problems_share_dollars": sum(any(k.get("also_accepted_usd") for k in key_findings(t)) for t in data.values()), "document_titles": dict(kinds.most_common())}


def load(ds):
    out = {}
    for c, (t, _) in load_dataset(ds).items():
        with open(os.path.join(ds, "cases", c, "case.json"), encoding="utf-8") as f:
            out[c] = dict(t, _docs=json.load(f)["documents"])
    return out


def add(a, b):
    return {k: add(v, b[k]) if isinstance(v, dict) else v + b[k] for k, v in a.items()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    write = ap.parse_args().write
    public = load(PUBLIC)
    small = lite(public)
    sets = {"public": count(public), "lite": count({c: public[c] for c in small})}
    if os.path.isdir(os.path.join(PRIVATE, "answers")):
        sets["private"] = count(load(PRIVATE))
    bad = []

    def ck(ok, text):
        print("%-4s %s" % ("ok" if ok else "FAIL", text))
        if not ok:
            bad.append(text)
    for name, want in (("public", TARGET["public"]), ("private", TARGET["private"]), ("lite", LITE)):
        if name not in sets:
            print("SKIPPED %s: the folder is not on this machine" % name)
            continue
        got = sets[name]
        ck(got["by_number_of_problems"] == want and got["cases"] == sum(want.values()), "%s: %d cases, %s" % (name, got["cases"], got["by_number_of_problems"]))
        least = 1 if name == "lite" else 2
        ck(min(got["problems_by_rule"].values()) >= least, "%s: every rule is broken at least %d time(s), least used %s" % (name, least, min(got["problems_by_rule"].items(), key=lambda x: x[1])))
    files = {"public": PUBLIC, "private": PRIVATE}
    for name, ds in files.items():
        if name in sets:
            many = [t for t in (public if name == "public" else load(ds)).values() if bucket(t) == "3-5" or (t["variant"] == "clean" and t["pair"] == t["case_id"])]
            ck(all(len(t["documents"]) >= 2 for t in many), "%s: every case with 3 to 5 problems and every clean case without a twin has several documents" % name)
    if "private" in sets:
        both = {k: add(sets["public"][k], sets["private"][k]) if isinstance(v, dict) else v + sets["private"][k] for k, v in sets["public"].items() if k != "document_titles"}
        ck(both["by_number_of_problems"] == OVERALL and both["cases"] == 150, "all: %d cases, %s" % (both["cases"], both["by_number_of_problems"]))
        ids = set(public) & set(load(PRIVATE))
        ck(not ids, "no case id is in both sets")
        tracked = subprocess.run(["git", "ls-files", "dataset_v4_private"], cwd=BASE, capture_output=True, text=True).stdout.strip()
        ignored = subprocess.run(["git", "check-ignore", "-q", "dataset_v4_private/SEED"], cwd=BASE).returncode == 0
        ck(ignored and not tracked, "dataset_v4_private/ is ignored by git and nothing in it is tracked")
        del sets["private"]["document_titles"]
        sets["all"] = both
    print("\n%-6s" % "Rule" + "".join("%9s" % n for n in sets))
    for r in RULES:
        print("%-6s" % r + "".join("%9d" % s["problems_by_rule"][r] for s in sets.values()))
    print("%-6s" % "Total" + "".join("%9d" % s["problems"] for s in sets.values()))
    for k in ("documents", "twin_pairs", "clean_cases_without_a_twin", "cases_where_problems_share_dollars"):
        print("%s: %s" % (k.replace("_", " "), ", ".join("%s %d" % (n, s[k]) for n, s in sets.items())))
    if write and not bad and "private" in sets:
        split = {"public": sorted(public), "lite": small, "private": {"cases": sets["private"]["cases"], "note": "Held out. The cases are not in this repository."}}
        dump(os.path.join(PUBLIC, "splits.json"), split)
        dump(os.path.join(PUBLIC, "lite.json"), {"cases": small, "by_number_of_problems": sets["lite"]["by_number_of_problems"]})
        dump(os.path.join(PUBLIC, "composition.json"), sets)
        print("wrote splits.json, lite.json and composition.json")
    elif write:
        print("nothing written")
    print("RESULT: %s" % ("FAIL, %d problems" % len(bad) if bad else "ok"))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
