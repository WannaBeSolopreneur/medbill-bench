"""Naive deterministic-only baseline + oracle check for MedBill Bench v2.

The naive baseline is a v1-style auditor: regex-parse the hospital and physician bill TEXT, then apply
table lookups (NCCI PTP, MUE, OPPS/PFS markup on self-pay bills, nonprofit + balance charity rule,
GFE total comparison). It never reads the EOB or the patient's note, never infers missing codes,
and never reasons across documents. It is deliberately a reasonable rule engine, not a straw man:
it nets out credit/reversal lines and honors NCCI bypass modifiers like v1.

Usage: python scripts/run_v2_naive_harness_baseline.py [--dataset dataset_v2] [--outdir results/v2]
"""
import argparse
import glob
import json
import os
import re
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from medbill_bench.v2.cms import CMSv2  # noqa: E402
from medbill_bench.v2.grader import grade  # noqa: E402
from medbill_bench.cms_lookup import BASE, split_modifiers  # noqa: E402

CODE_RE = re.compile(r"^(?:[0-9]{4}[0-9T]|[A-Z][0-9]{4})(?:-[0-9A-Z]{2})*$")
MONEY_RE = re.compile(r"^\(?-?\$?[0-9][0-9,]*\.[0-9]{2}-?\)?$")
DATE_RE = re.compile(r"^[0-9]{2}/[0-9]{2}/[0-9]{4}$")
BYPASS = {"59", "XE", "XS", "XP", "XU", "25"}


def money_val(tok):
    neg = tok.startswith("-") or tok.endswith("-") or tok.startswith("(") or tok.startswith("-$")
    v = float(tok.strip("()$-").replace("$", "").replace(",", ""))
    return -v if neg else v


def parse_bill(text):
    lines = []
    for raw in text.splitlines():
        toks = raw.split()
        if len(toks) < 4 or not toks[0].isdigit() or len(toks[0]) > 3:
            continue
        if not any(DATE_RE.match(t) for t in toks):
            continue
        monies = [t for t in toks if MONEY_RE.match(t)]
        if not monies:
            continue
        vals = [money_val(t) for t in monies]
        amt = max(vals, key=abs)
        code, mods = None, []
        for t in toks[1:]:
            if CODE_RE.match(t) and not DATE_RE.match(t):
                parts = t.split("-")
                code, mods = parts[0], parts[1:]
                break
        first_money = toks.index(monies[0])
        units = 1
        for t in reversed(toks[:first_money]):
            if re.match(r"^-?[0-9]{1,3}$", t):
                units = int(t)
                break
        date = next(t for t in toks if DATE_RE.match(t))
        desc_toks = [t for t in toks[1:first_money] if not DATE_RE.match(t) and t != (code or "") and not t.startswith((code or "~") + "-")]
        lines.append(dict(ln=int(toks[0]), date=date, code=code, mods=mods, units=units, amount=amt, desc=" ".join(desc_toks)))
    return lines


def balance_of(text):
    m = re.findall(r"(?:PATIENT BALANCE DUE|AMOUNT YOU OWE)\s+\(?-?\$([0-9,]+\.[0-9]{2})", text)
    return float(m[-1].replace(",", "")) if m else None


def audit_case(cdir, cms):
    ex = lambda n: open(os.path.join(cdir, "extracted", n + ".txt")).read() if os.path.exists(os.path.join(cdir, "extracted", n + ".txt")) else None
    hb_text = ex("hospital_bill")
    pb_text = ex("physician_bill")
    gfe_text = ex("good_faith_estimate")
    findings = []
    first_line = hb_text.strip().splitlines()[0].strip()
    st = re.search(r",\s+([A-Z]{2})\s+[0-9]{5}", hb_text)
    state = st.group(1) if st else None
    hosp = cms.search_hospitals(first_line, state, limit=2)
    hosp = hosp[0] if len(hosp) == 1 else None
    self_pay = "SELF-PAY" in hb_text
    for doc, text in (("hospital_bill", hb_text), ("physician_bill", pb_text)):
        if not text:
            continue
        lines = parse_bill(text)
        et = "practitioner" if doc == "physician_bill" else "hospital_outpatient"
        mt = "practitioner" if doc == "physician_bill" else "outpatient_hospital"
        # net out reversals
        net = defaultdict(float)
        for l in lines:
            net[(l["code"] or l["desc"].replace("CREDIT/REVERSAL ", ""), l["date"])] += l["units"]
        seen = defaultdict(list)
        for l in lines:
            if l["amount"] > 0:
                seen[(l["code"] or l["desc"], l["date"], round(l["amount"], 2))].append(l)
        for k, ls in seen.items():
            if len(ls) > 1 and net[(k[0], k[1])] > ls[0]["units"]:
                for extra in ls[1:]:
                    findings.append(dict(trap_type="duplicate_charge", document=doc, line_numbers=[extra["ln"]],
                                         codes=[extra["code"]] if extra["code"] else [], overcharge_usd=extra["amount"]))
        live = [l for l in lines if l["amount"] > 0 and l["code"]]
        for i, a in enumerate(live):
            for b in live[i + 1:]:
                if a["date"] != b["date"] or a["code"] == b["code"]:
                    continue
                for e in cms.ptp(et, a["code"], b["code"]):
                    col2 = a if e["column2"] == a["code"] else b
                    if e["modifier_indicator"] == 1 and set(col2["mods"]) & BYPASS:
                        continue
                    findings.append(dict(trap_type="ncci_unbundling", document=doc, line_numbers=[col2["ln"]],
                                         codes=[e["column1"], e["column2"]], overcharge_usd=col2["amount"]))
        units = defaultdict(lambda: [0, None])
        for l in live:
            u = units[(l["code"], l["date"])]
            u[0] += l["units"]
            u[1] = u[1] or l
        for (code, dt), (u, l) in units.items():
            m = cms.mue(mt, code)
            if m and u > m["mue_value"]:
                findings.append(dict(trap_type="mue_violation", document=doc, line_numbers=[l["ln"]], codes=[code],
                                     overcharge_usd=round((u - m["mue_value"]) * l["amount"] / max(l["units"], 1), 2)))
        if self_pay and hosp:
            for l in live:
                if doc == "hospital_bill":
                    r = cms.opps_rate(l["code"])
                else:
                    try:
                        r = cms.pfs_rate_at(l["code"], l["mods"], hosp["state"], hosp["county"], "facility")
                    except LookupError:
                        r = None
                if r and (l["amount"] / max(l["units"], 1)) / r["rate"] >= 5.0:
                    findings.append(dict(trap_type="extreme_markup", document=doc, line_numbers=[l["ln"]], codes=[l["code"]],
                                         medicare_rate=r["rate"], overcharge_usd=None))
    # charity: v1 rule (nonprofit + self-pay + balance >= $1,000), no income reasoning
    bal = balance_of(hb_text)
    if hosp and hosp["is_nonprofit"] and self_pay and bal and bal >= 1000:
        findings.append(dict(trap_type="charity_care_eligible", document="hospital_bill", overcharge_usd=bal))
    # GFE: facility total vs hospital total charges
    if gfe_text:
        tot = re.findall(r"Total estimated cost for this provider\s+\$([0-9,]+\.[0-9]{2})", gfe_text)
        hb_total = re.findall(r"TOTAL CHARGES\s+\(?\$?([0-9,]+\.[0-9]{2})", hb_text)
        if tot and hb_total:
            over = float(hb_total[-1].replace(",", "")) - float(tot[0].replace(",", ""))
            if over >= 400:
                findings.append(dict(trap_type="nsa_violation", document="hospital_bill", overcharge_usd=round(over, 2)))
    return findings


def oracle(gt):
    f = []
    for t in gt["traps"]:
        refs = t["line_refs"]
        doc = refs[0]["document"] if refs else t.get("document")
        f.append(dict(trap_type=t["trap_type"], document=doc, line_numbers=[r["line"] for r in refs if r["document"] == doc],
                      codes=t["codes"], overcharge_usd=t["overcharge_usd"], medicare_rate=t.get("medicare_rate")))
    return dict(case_id=gt["case_id"], findings=f, correct_patient_owes=gt["correct_patient_owes"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default=os.path.join(BASE, "dataset_v2"))
    ap.add_argument("--outdir", default=os.path.join(BASE, "results", "v2"))
    a = ap.parse_args()
    cms = CMSv2()
    od = os.path.join(a.outdir, "predictions", "naive_deterministic")
    oo = os.path.join(a.outdir, "predictions", "oracle")
    os.makedirs(od, exist_ok=True)
    os.makedirs(oo, exist_ok=True)
    for cdir in sorted(glob.glob(os.path.join(a.dataset, "cases", "MBB2-*"))):
        cid = os.path.basename(cdir)
        json.dump(dict(case_id=cid, findings=audit_case(cdir, cms)), open(os.path.join(od, cid + ".json"), "w"), indent=1)
        gt = json.load(open(os.path.join(cdir, "ground_truth.json")))
        json.dump(oracle(gt), open(os.path.join(oo, cid + ".json"), "w"), indent=1)
    out = {}
    for name, d in (("oracle", oo), ("naive_deterministic", od)):
        for strict in (False, True):
            rep = grade(d, a.dataset, strict)
            key = name + ("_strict" if strict else "")
            out[key] = rep
            json.dump(rep, open(os.path.join(a.outdir, "eval_v2_%s.json" % key), "w"), indent=2)
    print("%-26s %7s %7s %7s %7s %7s %7s %7s %7s" % ("run", "microF1", "macroF1", "P", "R", "exact", "cleanFP", "HNres", "$acc"))
    for k, rep in out.items():
        print("%-26s %7.4f %7.4f %7.4f %7.4f %7.4f %7.4f %7.4f %7s" % (
            k, rep["micro"]["f1"], rep["macro"]["f1"], rep["micro"]["precision"], rep["micro"]["recall"],
            rep["exact_case_match_rate"], rep["clean_control_false_positive_rate"], rep["hard_negative_resistance_rate"],
            rep["overcharge_accuracy"]["rate"]))
    nv = out["naive_deterministic"]
    print("naive per-type F1:", {t: v["f1"] for t, v in nv["per_type"].items()})
    print("naive category recall:", {k: v["recall"] for k, v in nv["category_recall"].items()})
    assert out["oracle_strict"]["micro"]["f1"] == 1.0, "oracle check failed"
    print("ORACLE CHECK PASSED (micro F1 1.0000, strict)")


if __name__ == "__main__":
    main()
