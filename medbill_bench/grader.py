"""Deterministic benchmark grader for MedBill Bench.

A predicted finding matches a ground-truth trap when:
  * trap_type is the same, AND
  * for line-level traps (duplicate_charge, ncci_unbundling, mue_violation,
    extreme_markup, line math_error): the set of line_numbers is identical,
  * for bill-level traps (charity_care_eligible, nsa_gfe_violation, bill total
    math_error): one match per bill.
Matching is one-to-one and greedy in prediction order.

Usage: python -m medbill_bench.grader PREDICTIONS_DIR [--dataset dataset] [--out report.json]
PREDICTIONS_DIR holds <bill_id>.json files, each either {"findings": [...]} or a list of findings.
"""
import argparse
import glob
import json
import os
from collections import defaultdict

from .cms_lookup import BASE

TRAP_TYPES = [
    "duplicate_charge", "ncci_unbundling", "mue_violation", "extreme_markup",
    "math_error", "charity_care_eligible", "nsa_gfe_violation",
]
BILL_LEVEL = {"charity_care_eligible", "nsa_gfe_violation"}

ALIASES = {
    "duplicate": "duplicate_charge", "duplicates": "duplicate_charge", "duplicate_charges": "duplicate_charge",
    "unbundling": "ncci_unbundling", "ncci": "ncci_unbundling", "ncci_ptp": "ncci_unbundling",
    "mue": "mue_violation", "unit_limit": "mue_violation", "mue_limit": "mue_violation",
    "markup": "extreme_markup", "extreme_markup_vs_medicare": "extreme_markup",
    "math": "math_error", "arithmetic_error": "math_error", "calculation_error": "math_error",
    "charity_care": "charity_care_eligible", "financial_assistance": "charity_care_eligible", "501r": "charity_care_eligible",
    "nsa": "nsa_gfe_violation", "no_surprises_act": "nsa_gfe_violation", "gfe_violation": "nsa_gfe_violation",
    "balance_billing": "nsa_gfe_violation",
}


def norm_type(t):
    if t is None:
        return None
    s = str(t).strip().lower().replace(" ", "_").replace("-", "_")
    return ALIASES.get(s, s)


def _lines(f):
    ln = f.get("line_numbers", f.get("lines", []))
    if ln is None:
        ln = []
    if isinstance(ln, (int, str)):
        ln = [ln]
    out = set()
    for x in ln:
        try:
            out.add(int(x))
        except (TypeError, ValueError):
            pass
    return tuple(sorted(out))


def finding_key(f):
    t = norm_type(f.get("trap_type", f.get("type")))
    lines = _lines(f)
    if t in BILL_LEVEL or (t == "math_error" and not lines):
        return (t, ())
    return (t, lines)


def extract_findings(pred):
    if pred is None:
        return []
    if isinstance(pred, list):
        return [p for p in pred if isinstance(p, dict)]
    if isinstance(pred, dict):
        for k in ("findings", "traps", "issues", "predictions"):
            if isinstance(pred.get(k), list):
                return [p for p in pred[k] if isinstance(p, dict)]
    return []


def _num(x):
    try:
        return float(str(x).replace("$", "").replace(",", ""))
    except (TypeError, ValueError):
        return None


def match_bill(gt_traps, pred_findings):
    """Return list of (gt, pred) matches, unmatched gt, unmatched preds."""
    gt_keys = [finding_key(g) for g in gt_traps]
    used = set()
    matches, fps = [], []
    for p in pred_findings:
        k = finding_key(p)
        hit = None
        for i, gk in enumerate(gt_keys):
            if i not in used and gk == k:
                hit = i
                break
        if hit is None:
            fps.append(p)
        else:
            used.add(hit)
            matches.append((gt_traps[hit], p))
    fns = [g for i, g in enumerate(gt_traps) if i not in used]
    return matches, fns, fps


def prf(tp, fp, fn):
    p = tp / (tp + fp) if tp + fp else (1.0 if fn == 0 else 0.0)
    r = tp / (tp + fn) if tp + fn else 1.0
    f1 = 2 * p * r / (p + r) if p + r else 0.0
    return round(p, 4), round(r, 4), round(f1, 4)


def load_predictions(pred_dir):
    preds = {}
    for p in glob.glob(os.path.join(pred_dir, "*.json")):
        bid = os.path.basename(p)[:-5]
        for suffix in (".findings", ".pred", ".prediction"):
            if bid.endswith(suffix):
                bid = bid[: -len(suffix)]
        try:
            preds[bid] = json.load(open(p))
        except json.JSONDecodeError:
            preds[bid] = None
    return preds


def grade(dataset_dir, predictions, system_name="unknown", bill_ids=None):
    index = json.load(open(os.path.join(dataset_dir, "index.json")))
    per_type = {t: {"tp": 0, "fp": 0, "fn": 0} for t in TRAP_TYPES}
    clean_fp_bills, clean_bills, clean_fp_findings = 0, 0, 0
    rate_total = rate_ok = 0
    bill_exact = 0
    missing = []
    details = []
    unknown_types = defaultdict(int)
    entries = index["bills"]
    if bill_ids is not None:
        want = set(bill_ids)
        entries = [e for e in entries if e["bill_id"] in want]
    for entry in entries:
        bid = entry["bill_id"]
        gt = json.load(open(os.path.join(dataset_dir, entry["files"]["ground_truth"])))
        if bid not in predictions:
            missing.append(bid)
        pf = extract_findings(predictions.get(bid))
        for p in pf:
            t = norm_type(p.get("trap_type", p.get("type")))
            if t not in TRAP_TYPES:
                unknown_types[str(t)] += 1
        matches, fns, fps = match_bill(gt["traps"], pf)
        for g, p in matches:
            per_type[g["trap_type"]]["tp"] += 1
            if g["trap_type"] == "extreme_markup" and g.get("expected_medicare_rate") is not None:
                rate_total += 1
                exp = float(g["expected_medicare_rate"])
                got = _num(p.get("expected_medicare_rate", p.get("medicare_rate")))
                if got is not None and abs(got - exp) <= max(1.0, 0.02 * exp) + 1e-9:
                    rate_ok += 1
        for g in fns:
            per_type[g["trap_type"]]["fn"] += 1
            if g["trap_type"] == "extreme_markup" and g.get("expected_medicare_rate") is not None:
                rate_total += 1
        for p in fps:
            t = norm_type(p.get("trap_type", p.get("type")))
            if t in per_type:
                per_type[t]["fp"] += 1
        if not fns and not fps:
            bill_exact += 1
        if gt["is_clean_control"]:
            clean_bills += 1
            if pf:
                clean_fp_bills += 1
                clean_fp_findings += len(pf)
        details.append({
            "bill_id": bid,
            "is_clean_control": gt["is_clean_control"],
            "ground_truth": [list(finding_key(g)) for g in gt["traps"]],
            "predicted": [list(finding_key(p)) for p in pf],
            "matched": len(matches),
            "missed": [list(finding_key(g)) for g in fns],
            "false_positives": [list(finding_key(p)) for p in fps],
            "exact_match": not fns and not fps,
        })
    per_type_out = {}
    f1s, ps, rs = [], [], []
    TP = FP = FN = 0
    for t in TRAP_TYPES:
        c = per_type[t]
        p, r, f1 = prf(c["tp"], c["fp"], c["fn"])
        per_type_out[t] = dict(c, precision=p, recall=r, f1=f1)
        f1s.append(f1); ps.append(p); rs.append(r)
        TP += c["tp"]; FP += c["fp"]; FN += c["fn"]
    mp, mr, mf = prf(TP, FP, FN)
    return {
        "system": system_name,
        "dataset": os.path.relpath(dataset_dir, BASE),
        "bills_graded": len(details),
        "subset": sorted(bill_ids) if bill_ids is not None else None,
        "missing_predictions": missing,
        "overall": {
            "tp": TP, "fp": FP, "fn": FN,
            "micro_precision": mp, "micro_recall": mr, "micro_f1": mf,
            "macro_precision": round(sum(ps) / len(ps), 4),
            "macro_recall": round(sum(rs) / len(rs), 4),
            "macro_f1": round(sum(f1s) / len(f1s), 4),
            "bills_exact_match": bill_exact,
            "bill_exact_match_rate": round(bill_exact / len(details), 4) if details else None,
        },
        "per_trap_type": per_type_out,
        "clean_controls": {
            "clean_bills": clean_bills,
            "clean_bills_with_false_positive": clean_fp_bills,
            "false_positive_findings_on_clean_bills": clean_fp_findings,
            "false_positive_rate_bills": round(clean_fp_bills / clean_bills, 4) if clean_bills else None,
        },
        "medicare_rate_lookup": {
            "rule": "predicted expected_medicare_rate within $1.00 or 2% of ground truth, over all ground-truth extreme_markup traps",
            "checked": rate_total,
            "correct": rate_ok,
            "accuracy": round(rate_ok / rate_total, 4) if rate_total else None,
        },
        "unknown_predicted_trap_types": dict(unknown_types),
        "per_bill": details,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("predictions_dir")
    ap.add_argument("--dataset", default=os.path.join(BASE, "dataset"))
    ap.add_argument("--out")
    ap.add_argument("--system", default="unknown")
    ap.add_argument("--bill-ids", help="comma separated bill ids to grade a subset, e.g. MBB-005,MBB-006")
    ap.add_argument("--photos", action="store_true", help="grade only the bills that have phone-photo JPEGs")
    a = ap.parse_args()
    ids = None
    if a.bill_ids:
        ids = [x.strip() for x in a.bill_ids.split(",") if x.strip()]
    elif a.photos:
        ids = sorted(os.path.basename(p)[:-4] for p in glob.glob(os.path.join(a.dataset, "photos", "*.jpg")))
    rep = grade(a.dataset, load_predictions(a.predictions_dir), a.system, ids)
    if a.out:
        json.dump(rep, open(a.out, "w"), indent=2)
    print(json.dumps({k: rep[k] for k in ("overall", "per_trap_type", "clean_controls", "medicare_rate_lookup")}, indent=2))


if __name__ == "__main__":
    main()
