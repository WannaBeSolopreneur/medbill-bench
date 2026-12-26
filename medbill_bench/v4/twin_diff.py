"""Checks that twins differ only on their deciding fact: python -m medbill_bench.v4.twin_diff [--dataset dataset_v4] [--show]

Compares every printed line and every exported fact of the two cases. A line may differ only if it prints a deciding fact
or a fact that follows from it by arithmetic (a new total, for example). Then the deciding fact alone is swapped between
the twins, and the rules must change their answer both ways.
"""
import argparse
import json
import os
import re
import sys

from ..cms_lookup import BASE
from . import rules
from .facts import Facts
from .render import doc_path, read_lines


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def compare(ds, p):
    """(problems, changes) for one pair. changes: [(document, line, error text, clean text)]"""
    bad, changes = [], []
    dirs = [os.path.join(ds, "cases", p[k]) for k in ("error_case", "clean_case")]
    meta = [{k: v for k, v in load(os.path.join(d, "case.json")).items() if k != "case_id"} for d in dirs]
    if meta[0] != meta[1]:
        bad.append("case.json differs in more than the case id")
    ex = [load(os.path.join(ds, "facts", p[k] + ".json")) for k in ("error_case", "clean_case")]
    by = [{f["name"]: f for f in e["facts"]} for e in ex]
    allowed = set(p["deciding_facts"]) | set(p["facts_that_follow"])
    if set(by[0]) != set(by[1]):
        bad.append("different sets of facts: %s" % sorted(set(by[0]) ^ set(by[1])))
        return bad, changes
    changed = {n for n in by[0] if (by[0][n]["value"], by[0][n]["printed"]) != (by[1][n]["value"], by[1][n]["printed"])}
    moved = [n for n in by[0] if by[0][n]["line"] != by[1][n]["line"]]
    if changed != allowed:
        bad.append("not declared: %s; declared but equal: %s" % (sorted(changed - allowed), sorted(allowed - changed)))
    if moved:
        bad.append("facts on different lines: %s" % moved)
    ok_lines = {(by[0][n]["document"], by[0][n]["line"]) for n in changed & allowed}
    for d in meta[0]["documents"]:
        a, b = (read_lines(doc_path(x, d["id"], "txt")) for x in dirs)
        if len(a) != len(b):
            bad.append("%s has a different number of lines" % d["id"])
            continue
        for n, (x, y) in enumerate(zip(a, b), 1):
            if x.split() == y.split():
                continue
            changes.append((d["id"], n, " ".join(x.split()), " ".join(y.split())))
            here = [f for f in by[0] if (by[0][f]["document"], by[0][f]["line"]) == (d["id"], n)]
            rest = [x, y]         # take every fact value out of the line (facts were compared above); the wording left must be equal
            for i in (0, 1):
                for v in sorted((by[i][f]["printed"] for f in here), key=len, reverse=True):
                    rest[i] = re.sub(r"(?<!\S)%s(?!\S)" % re.escape(v), "#", rest[i], count=1)
            if (d["id"], n) not in ok_lines or rest[0].split() != rest[1].split():
                bad.append("%s line %d differs outside the declared facts" % (d["id"], n))
    err, clean = Facts(ex[0]), Facts(ex[1])
    want, none = rules.findings(err), rules.findings(clean)
    fixed, broken = Facts(ex[0]), Facts(ex[1])
    for n in p["deciding_facts"]:
        fixed[n], broken[n] = clean[n], err[n]
    if set(want) != set(p.get("rules", [p["pair"]])) or none:
        bad.append("rules give %s and %s" % (want, none))
    if rules.findings(fixed):
        bad.append("the error remains when only the deciding fact is corrected")
    if rules.findings(broken) != want:
        bad.append("the error does not appear when only the deciding fact is changed: %s" % rules.findings(broken))
    return bad, changes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default=os.path.join(BASE, "dataset_v4"))
    ap.add_argument("--show", action="store_true", help="print every differing line")
    a = ap.parse_args()
    fails = 0
    for p in load(os.path.join(a.dataset, "pairs.json")):
        bad, changes = compare(a.dataset, p)
        fails += len(bad)
        print("%s %s / %s  %d deciding, %d that follow, %d lines differ  %s" % (p["pair"], p["error_case"], p["clean_case"], len(p["deciding_facts"]), len(p["facts_that_follow"]), len(changes), "FAIL" if bad else "ok"))
        for b in bad:
            print("   PROBLEM", b)
        if a.show:
            for d, n, x, y in changes:
                print("   %s:%d\n      error: %s\n      clean: %s" % (d, n, x, y))
    print("Twin-diff: %d problems" % fails)
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
