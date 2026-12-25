"""Deterministic grader for MedBill Bench v3.

Same matching and dollar rules as medbill_bench/v2/grader.py (copied so v2 stays frozen). Differences: v3 case ids,
the secondary EOB counts as an EOB, and results are also grouped by harness failure mode.

Usage: python -m medbill_bench.v3.grader PREDICTIONS_DIR [--dataset dataset_v3] [--out report.json] [--strict]

PREDICTIONS_DIR holds <case_id>.json files:
{
  "case_id": "MBB3-001",
  "findings": [
    {"trap_type": "duplicate_charge", "document": "hospital_bill", "line_numbers": [5],
     "codes": ["..."], "overcharge_usd": 46.75, "medicare_rate": null}
  ],
  "correct_patient_owes": {"hospital_bill": 391.65, "physician_bill": null}
}

Matching (one-to-one, in prediction order):
  * trap_type must be identical (after alias normalization).
  * document: a finding without one gets the only document it could mean (insurer_eob for eob_oop_max_violation,
    hospital_bill for charity_care_eligible, otherwise the only bill in the case). With two bills it stays
    unresolved and cannot match. --strict requires the document to be written out.
  * Case-level types (eob_balance_billing, eob_oop_max_violation, nsa_violation, charity_care_eligible): the
    document must equal the trap's document (either EOB file is accepted for EOB-level traps).
  * Line-level types: the cited lines must include a line of the trap (line_refs) and may otherwise only include its
    context lines (context_refs: the original of a duplicate, the column-1 line of a code pair). Citing any
    unrelated line fails, so listing every line on a bill never matches. For duplicate_charge the two identical
    lines are interchangeable. With no line numbers a finding can only match by a HCPCS code of the trap on the
    right document (default mode), never in --strict.
Everything else is a false positive: unmatched, repeated, unknown-type and malformed findings.
A false positive of the same type and document as a labeled hard negative counts as a hard-negative failure when it
overlaps the hard negative's lines, or when either side names no lines.

Dollar checks. Numbers must be finite; "$1,234.50" strings are accepted.
  * overcharge_accuracy: |pred - truth| <= $1.00 on matched traps with a dollar label. exact = to the cent.
    rate_all_labeled uses every labeled trap as the denominator, so missed traps count against it.
    nonnull_where_null counts matched traps whose value is null by convention but got a non-zero number.
  * medicare_rate_accuracy: on matched extreme_markup traps, within 2% and exact to the cent.
  * patient_balance_reconciliation: correct_patient_owes per bill within $1.00 (exact = to the cent), over every
    bill with a determinable answer, found or not. Split into insured (EOB) and self-pay bills.
  * fully_reconciled_case_rate: every trap found, no false positive, every labeled dollar, rate and balance right.

Missing, unreadable or wrong-case prediction files score as unanswered: no exact match, no clean-control pass and no
hard-negative credit. An empty findings list on a real answer is a legitimate "nothing wrong" answer, so read
hard-negative resistance together with recall.
"""
import argparse
import glob
import json
import math
import os
from collections import defaultdict

from .constants import TRAP_TYPES, CASE_LEVEL_TRAPS, CMS_LOOKUP_TRAPS, HARNESS_FAILURE_MODES
from ..cms_lookup import BASE

USD_TOL = 1.00
CENT = 0.0051

ALIASES = {
    "balance_billing": "eob_balance_billing", "eob_mismatch": "eob_balance_billing",
    "oop_max_violation": "eob_oop_max_violation", "eob_math_error": "eob_oop_max_violation", "oop_max": "eob_oop_max_violation",
    "upcoding": "em_upcoding", "e&m_upcoding": "em_upcoding", "em_level_upcoding": "em_upcoding",
    "split_bill": "split_bill_duplicate", "split_billing_duplicate": "split_bill_duplicate",
    "modifier_59": "modifier_59_abuse", "modifier_abuse": "modifier_59_abuse",
    "unbundling": "ncci_unbundling", "ncci": "ncci_unbundling", "ncci_ptp": "ncci_unbundling",
    "mue": "mue_violation", "unit_limit": "mue_violation",
    "duplicate": "duplicate_charge", "duplicate_charges": "duplicate_charge",
    "markup": "extreme_markup", "extreme_markup_vs_medicare": "extreme_markup",
    "no_surprises_act": "nsa_violation", "nsa": "nsa_violation", "nsa_gfe_violation": "nsa_violation", "gfe_violation": "nsa_violation",
    "charity_care": "charity_care_eligible", "financial_assistance": "charity_care_eligible", "501r": "charity_care_eligible",
}
DOC_ALIASES = {"hospital": "hospital_bill", "facility": "hospital_bill", "ub04": "hospital_bill",
               "physician": "physician_bill", "professional": "physician_bill", "cms1500": "physician_bill",
               "eob": "insurer_eob", "revised_eob": "insurer_eob_revised", "secondary_eob": "insurer_eob_secondary", "gfe": "good_faith_estimate", "consent": "consent_form"}
BILLS = ("hospital_bill", "physician_bill")


def norm_type(t):
    s = str(t or "").strip().lower().replace(" ", "_").replace("-", "_")
    return ALIASES.get(s, s)


def norm_doc(dname):
    if not dname:
        return None
    s = str(dname).strip().lower().replace(" ", "_").replace(".pdf", "").replace(".txt", "")
    return DOC_ALIASES.get(s, s)


def same_doc(a, b):
    return a == b or (a is not None and b is not None and a.startswith("insurer_eob") and b.startswith("insurer_eob"))


def pred_lines(f):
    raw = f.get("line_numbers", f.get("lines", []))
    if raw is None:
        raw = []
    if not isinstance(raw, (list, tuple)):
        raw = [raw]
    out = set()
    for x in raw:
        try:
            out.add(int(x))
        except (TypeError, ValueError, OverflowError):
            pass
    return out


def pred_codes(f):
    raw = f.get("codes") or []
    if not isinstance(raw, (list, tuple)):
        raw = [raw]
    return {str(c).strip().upper().split("-")[0] for c in raw}


def fnum(x):
    if x is None or isinstance(x, bool):
        return None
    if isinstance(x, str):
        x = x.strip().replace("$", "").replace(",", "")
    try:
        v = float(x)
    except (TypeError, ValueError, OverflowError):
        return None
    return v if math.isfinite(v) else None


def finding_doc(f, bills, strict):
    """Document a finding is about, resolved only when a single document is possible."""
    pd = norm_doc(f.get("document"))
    if pd or strict:
        return pd
    ft = norm_type(f.get("trap_type"))
    if ft == "eob_oop_max_violation":
        return "insurer_eob"
    if ft == "charity_care_eligible":
        return "hospital_bill"
    return bills[0] if len(bills) == 1 else None


def match_one(f, t, bills, strict):
    pd = finding_doc(f, bills, strict)
    if t["trap_type"] in CASE_LEVEL_TRAPS:
        return same_doc(pd, t["document"])
    core = {(r["document"], r["line"]) for r in t["line_refs"]}
    context = {(r["document"], r["line"]) for r in t.get("context_refs", [])}
    if t["trap_type"] == "duplicate_charge":
        core |= context
    if pd not in {d for d, _ in core}:
        return False
    cited = {(pd, x) for x in pred_lines(f)}
    if cited:
        if t["trap_type"] == "split_bill_duplicate":
            # the trap spans two bills: line numbers may belong to either one
            nums = {x for _, x in cited}
            return bool(cited & core) and nums <= {x for _, x in core}
        return bool(cited & core) and cited <= (core | context)
    if strict:
        return False
    return bool(pred_codes(f) & {c.upper() for c in t.get("codes", [])})


def hits_hn(f, hn, bills, strict=False):
    if norm_type(f.get("trap_type")) != hn["looks_like"]:
        return False
    # a missing document is held against the finding: it may be about this hard negative
    pd = finding_doc(f, bills, False)
    docs = {r["document"] for r in hn["line_refs"]} or {hn.get("document")}
    if pd is not None and not any(same_doc(pd, d) for d in docs):
        return False
    pl = pred_lines(f)
    if not hn["line_refs"] or not pl:
        return True
    return any(r["line"] in pl and (pd is None or r["document"] == pd) for r in hn["line_refs"])


def prf(tp, fp, fn):
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return round(p, 4), round(r, 4), round(f, 4)


def load_preds(pred_dir, cid):
    p = os.path.join(pred_dir, cid + ".json")
    if not os.path.exists(p):
        return dict(findings=[], missing=True)
    try:
        with open(p) as fh:
            d = json.load(fh)
    except Exception:
        return dict(findings=[], invalid=True)
    if isinstance(d, list):
        d = dict(findings=d)
    if not isinstance(d, dict) or not isinstance(d.get("findings", []), list):
        return dict(findings=[], invalid=True)
    named = str(d.get("case_id") or "").strip().upper()
    if named.startswith("MBB") and named != cid:
        return dict(findings=[], invalid=True)
    d.setdefault("findings", [])
    return d


def rate(a, b):
    return round(a / b, 4) if b else None


def grade(pred_dir, dataset, strict=False):
    gts = []
    for p in sorted(glob.glob(os.path.join(dataset, "cases", "MBB3-*", "ground_truth.json"))):
        with open(p) as fh:
            gts.append(json.load(fh))
    per = {t: dict(tp=0, fp=0, fn=0) for t in TRAP_TYPES}
    cat = {"cms_lookup": dict(tp=0, fn=0), "multi_doc_reasoning": dict(tp=0, fn=0)}
    infer = dict(tp=0, fn=0)
    modes = {m: dict(tp=0, fn=0, hn_total=0, hn_failed=0) for m in HARNESS_FAILURE_MODES}
    unknown_fp = exact = reconciled = missing = 0
    clean_total = clean_flagged = clean_passed = 0
    hn_total = hn_failed = hn_unanswered = 0
    hn_by_type = defaultdict(lambda: [0, 0])
    oc_labeled = oc_total = oc_ok = oc_exact = null_violations = 0
    oc_abs_err = []
    usd_truth = usd_found = 0.0
    mr_labeled = mr_total = mr_2pct = mr_exact = 0
    bal = {"insured": [0, 0, 0], "self_pay": [0, 0, 0]}   # scored, within $1, exact
    cases = []
    for gt in gts:
        cid = gt["case_id"]
        pr = load_preds(pred_dir, cid)
        answered = not (pr.get("missing") or pr.get("invalid"))
        missing += not answered
        traps = gt["traps"]
        bills = [d for d in BILLS if d in gt["documents"]]
        used = set()
        fps = []
        matched = []
        for f in pr["findings"]:
            if not isinstance(f, dict):
                fps.append({})
                unknown_fp += 1
                continue
            ft = norm_type(f.get("trap_type"))
            hit = next((i for i, t in enumerate(traps) if i not in used and t["trap_type"] == ft and match_one(f, t, bills, strict)), None)
            if hit is None:
                fps.append(f)
                if ft in per:
                    per[ft]["fp"] += 1
                else:
                    unknown_fp += 1
            else:
                used.add(hit)
                matched.append((f, traps[hit]))
                per[ft]["tp"] += 1
        for i, t in enumerate(traps):
            k = "tp" if i in used else "fn"
            if i not in used:
                per[t["trap_type"]]["fn"] += 1
            cat[t.get("category") or ("cms_lookup" if t["trap_type"] in CMS_LOOKUP_TRAPS else "multi_doc_reasoning")][k] += 1
            for m in t.get("harness_failure_mode", []):
                modes[m][k] += 1
            if t.get("requires_code_inference"):
                infer[k] += 1
            if t.get("overcharge_usd") is not None:
                oc_labeled += 1
                usd_truth += t["overcharge_usd"]
                usd_found += t["overcharge_usd"] if i in used else 0.0
            if t.get("medicare_rate") is not None:
                mr_labeled += 1
        # dollar checks
        money_ok = True
        for f, t in matched:
            pv = fnum(f.get("overcharge_usd"))
            if t.get("overcharge_usd") is not None:
                oc_total += 1
                err = None if pv is None else abs(pv - t["overcharge_usd"])
                if err is not None:
                    oc_abs_err.append(err)
                    oc_ok += err <= USD_TOL + 1e-9
                    oc_exact += err <= CENT
                money_ok &= err is not None and err <= USD_TOL + 1e-9
            elif pv:
                null_violations += 1
            if t.get("medicare_rate") is not None:
                mr_total += 1
                rv = fnum(f.get("medicare_rate"))
                err = None if rv is None else abs(rv - t["medicare_rate"])
                if err is not None:
                    mr_2pct += err <= 0.02 * t["medicare_rate"]
                    mr_exact += err <= CENT
                money_ok &= err is not None and err <= CENT
        # balance reconciliation
        pb = pr.get("correct_patient_owes")
        pb = {norm_doc(k): v for k, v in pb.items()} if isinstance(pb, dict) else {}
        b = bal["self_pay" if gt["coverage"] == "self_pay" else "insured"]
        for dname, v in (gt.get("correct_patient_owes") or {}).items():
            if v is None:
                continue
            b[0] += 1
            pv = fnum(pb.get(dname))
            ok = pv is not None and abs(pv - v) <= USD_TOL + 1e-9
            b[1] += ok
            b[2] += pv is not None and abs(pv - v) <= CENT
            money_ok &= ok
        # hard negatives
        for hn in gt["hard_negatives"]:
            hn_total += 1
            hn_by_type[hn["looks_like"]][0] += 1
            failed = answered and any(hits_hn(f, hn, bills) for f in fps)
            for m in hn.get("harness_failure_mode", []):
                modes[m]["hn_total"] += 1
                modes[m]["hn_failed"] += failed
            if not answered:
                hn_unanswered += 1
            elif failed:
                hn_failed += 1
                hn_by_type[hn["looks_like"]][1] += 1
        if gt["is_clean_control"]:
            clean_total += 1
            clean_flagged += bool(fps)
            clean_passed += answered and not fps
        ok = answered and len(used) == len(traps) and not fps
        exact += ok
        reconciled += ok and money_ok
        cases.append(dict(case_id=cid, clean=gt["is_clean_control"], answered=answered, tp=len(used), fn=len(traps) - len(used), fp=len(fps),
                          exact=ok, fully_reconciled=ok and money_ok))
    tp = sum(v["tp"] for v in per.values())
    fp = sum(v["fp"] for v in per.values()) + unknown_fp
    fn = sum(v["fn"] for v in per.values())
    P, R, F = prf(tp, fp, fn)
    per_type = {}
    fs = []
    for t, v in per.items():
        p, r, f = prf(v["tp"], v["fp"], v["fn"])
        per_type[t] = dict(v, precision=p, recall=r, f1=f)
        if v["tp"] + v["fp"] + v["fn"]:
            fs.append((p, r, f))
    macro = {k: round(sum(x[i] for x in fs) / len(fs), 4) for i, k in enumerate(("precision", "recall", "f1"))} if fs else {}
    tot = [sum(v[i] for v in bal.values()) for i in range(3)]
    return dict(
        n_cases=len(gts), missing_or_invalid_predictions=missing, strict=strict,
        micro=dict(tp=tp, fp=fp, fn=fn, precision=P, recall=R, f1=F), macro=macro,
        exact_case_match_rate=rate(exact, len(gts)),
        fully_reconciled_case_rate=rate(reconciled, len(gts)),
        clean_control_false_positive_rate=rate(clean_flagged, clean_total),
        clean_control_pass_rate=rate(clean_passed, clean_total),
        hard_negative_resistance_rate=rate(hn_total - hn_failed - hn_unanswered, hn_total),
        hard_negatives=dict(total=hn_total, failed=hn_failed, unanswered=hn_unanswered,
                            by_type={k: dict(total=v[0], failed=v[1]) for k, v in sorted(hn_by_type.items())}),
        overcharge_accuracy=dict(scored=oc_total, within_tolerance=oc_ok, exact=oc_exact, rate=rate(oc_ok, oc_total), rate_exact=rate(oc_exact, oc_total),
                                 labeled=oc_labeled, rate_all_labeled=rate(oc_ok, oc_labeled), nonnull_where_null=null_violations,
                                 mean_abs_error_usd=round(sum(oc_abs_err) / len(oc_abs_err), 2) if oc_abs_err else None),
        dollar_weighted_recall=rate(usd_found, usd_truth),
        medicare_rate_accuracy=dict(scored=mr_total, within_2pct=mr_2pct, exact=mr_exact, rate_2pct=rate(mr_2pct, mr_total),
                                    rate_exact=rate(mr_exact, mr_total), labeled=mr_labeled, rate_all_labeled=rate(mr_exact, mr_labeled)),
        patient_balance_reconciliation=dict(scored=tot[0], within_1usd=tot[1], exact=tot[2], rate=rate(tot[1], tot[0]), rate_exact=rate(tot[2], tot[0]),
                                            by_coverage={k: dict(scored=v[0], within_1usd=v[1], rate=rate(v[1], v[0])) for k, v in bal.items()}),
        category_recall={k: dict(v, recall=rate(v["tp"], v["tp"] + v["fn"])) for k, v in cat.items()},
        code_inference_recall=dict(infer, recall=rate(infer["tp"], infer["tp"] + infer["fn"])),
        by_failure_mode={m: dict(v, recall=rate(v["tp"], v["tp"] + v["fn"]), title=HARNESS_FAILURE_MODES[m][1])
                         for m, v in modes.items() if v["tp"] + v["fn"] + v["hn_total"]},
        per_type=per_type, cases=cases,
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pred_dir")
    ap.add_argument("--dataset", default=os.path.join(BASE, "dataset_v3"))
    ap.add_argument("--out", default=None)
    ap.add_argument("--strict", action="store_true", help="findings must name the document, and cite line numbers for line-level traps")
    a = ap.parse_args()
    rep = grade(a.pred_dir, a.dataset, a.strict)
    if a.out:
        with open(a.out, "w") as fh:
            json.dump(rep, fh, indent=2)
    show = {k: v for k, v in rep.items() if k not in ("cases", "per_type", "by_failure_mode")}
    print(json.dumps(show, indent=2))
    print("per-type F1:", {k: v["f1"] for k, v in rep["per_type"].items()})
    print("recall by harness failure mode:", {k: v["recall"] for k, v in rep["by_failure_mode"].items() if v["recall"] is not None})


if __name__ == "__main__":
    main()
