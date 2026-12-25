#!/usr/bin/env python3
"""Run the deterministic auditor (oracle) over all dataset bills and grade it.

Usage: python scripts/run_oracle_eval.py [--dataset dataset] [--out results/oracle_eval.json]
"""
import argparse
import json
import os
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

from medbill_bench.auditor import audit_bill  # noqa: E402
from medbill_bench.grader import grade  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default=os.path.join(BASE, "dataset"))
    ap.add_argument("--out", default=os.path.join(BASE, "results", "oracle_eval.json"))
    ap.add_argument("--pred-dir", default=os.path.join(BASE, "results", "oracle_predictions"))
    a = ap.parse_args()
    os.makedirs(a.pred_dir, exist_ok=True)
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    index = json.load(open(os.path.join(a.dataset, "index.json")))
    preds = {}
    for e in index["bills"]:
        bill = json.load(open(os.path.join(a.dataset, e["files"]["bill_json"])))
        res = audit_bill(bill)
        preds[e["bill_id"]] = res
        json.dump(res, open(os.path.join(a.pred_dir, e["bill_id"] + ".json"), "w"), indent=2)
    rep = grade(a.dataset, preds, system_name="oracle: medbill_bench.auditor (deterministic)")
    json.dump(rep, open(a.out, "w"), indent=2)
    o = rep["overall"]
    print("Bills graded: %d   missing predictions: %d" % (rep["bills_graded"], len(rep["missing_predictions"])))
    print("Micro  P %.4f  R %.4f  F1 %.4f   (TP %d FP %d FN %d)" % (
        o["micro_precision"], o["micro_recall"], o["micro_f1"], o["tp"], o["fp"], o["fn"]))
    print("Macro  P %.4f  R %.4f  F1 %.4f" % (o["macro_precision"], o["macro_recall"], o["macro_f1"]))
    print("Bills exact match: %d/%d" % (o["bills_exact_match"], rep["bills_graded"]))
    for t, c in rep["per_trap_type"].items():
        print("  %-22s TP %2d FP %2d FN %2d  P %.4f R %.4f F1 %.4f" % (t, c["tp"], c["fp"], c["fn"], c["precision"], c["recall"], c["f1"]))
    cc = rep["clean_controls"]
    print("Clean controls: %d bills, %d with false positives, FPR %.4f" % (
        cc["clean_bills"], cc["clean_bills_with_false_positive"], cc["false_positive_rate_bills"]))
    mr = rep["medicare_rate_lookup"]
    print("Medicare rate lookup accuracy: %s/%s = %s" % (mr["correct"], mr["checked"], mr["accuracy"]))
    print("Report written to", a.out)
    ok = o["micro_f1"] == 1.0 and cc["false_positive_rate_bills"] == 0.0
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
