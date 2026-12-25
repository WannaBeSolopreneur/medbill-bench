"""Naive rule baseline and oracle check for MedBill Bench v3.

The rules are the v2 naive auditor, imported unchanged from scripts/run_v2_naive_harness_baseline.py. It reads the bill
text, calls the unpatched v2 lookups and applies simple rules. So it is a fair stand-in for "v2 harness plus simple rules".

Usage: python3 scripts/run_v3_naive_harness_baseline.py [--dataset dataset_v3] [--outdir results/v3]
"""
import argparse
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), HERE]
from run_v2_naive_harness_baseline import audit_case, oracle  # noqa: E402
from medbill_bench.cms_lookup import BASE  # noqa: E402
from medbill_bench.v2.cms import CMSv2  # noqa: E402
from medbill_bench.v3.grader import grade  # noqa: E402


def dump(obj, path):
    with open(path, "w") as f:
        json.dump(obj, f, indent=1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default=os.path.join(BASE, "dataset_v3"))
    ap.add_argument("--outdir", default=os.path.join(BASE, "results", "v3"))
    a = ap.parse_args()
    cms = CMSv2()
    dirs = {n: os.path.join(a.outdir, "predictions", n) for n in ("oracle", "naive_deterministic")}
    for d in dirs.values():
        os.makedirs(d, exist_ok=True)
    for cdir in sorted(glob.glob(os.path.join(a.dataset, "cases", "MBB3-*"))):
        cid = os.path.basename(cdir)
        dump(dict(case_id=cid, findings=audit_case(cdir, cms)), os.path.join(dirs["naive_deterministic"], cid + ".json"))
        with open(os.path.join(cdir, "ground_truth.json")) as f:
            dump(oracle(json.load(f)), os.path.join(dirs["oracle"], cid + ".json"))
    out = {}
    for name, d in dirs.items():
        for strict in (False, True):
            key = name + ("_strict" if strict else "")
            out[key] = grade(d, a.dataset, strict)
            dump(out[key], os.path.join(a.outdir, "eval_v3_%s.json" % key))
    cols = [("microF1", lambda r: r["micro"]["f1"]), ("macroF1", lambda r: r["macro"]["f1"]), ("P", lambda r: r["micro"]["precision"]), ("R", lambda r: r["micro"]["recall"]),
            ("exact", lambda r: r["exact_case_match_rate"]), ("cleanFP", lambda r: r["clean_control_false_positive_rate"]), ("HNres", lambda r: r["hard_negative_resistance_rate"])]
    print("%-28s" % "run" + "".join("%9s" % c for c, _ in cols))
    for k, r in out.items():
        print("%-28s" % k + "".join("%9.4f" % f(r) for _, f in cols))
    print("naive strict recall by failure mode:", {k: v["recall"] for k, v in out["naive_deterministic_strict"]["by_failure_mode"].items() if v["recall"] is not None})
    if out["oracle_strict"]["micro"]["f1"] != 1.0 or out["oracle_strict"]["exact_case_match_rate"] != 1.0:
        raise SystemExit("ORACLE CHECK FAILED")
    print("ORACLE CHECK PASSED (micro F1 1.0000, strict)")


if __name__ == "__main__":
    main()
