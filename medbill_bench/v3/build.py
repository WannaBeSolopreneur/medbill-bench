"""Build MedBill Bench v3: python -m medbill_bench.v3.build [--out dataset_v3]

Deterministic (seed 2027). Same per-case layout as dataset_v2, with two extra document types:
payment_receipt and insurer_eob_secondary.
"""
import argparse
import json
import os
import random
import shutil
import subprocess

from reportlab import rl_config

from ..cms_lookup import BASE
from ..v2.build import HIDE_REVS, SETTING_LABEL, plus_days
from . import cases as K
from . import render
from .constants import TRAP_TYPES, CMS_LOOKUP_TRAPS, HARNESS_FAILURE_MODES
from .core import Case3, r2

SEED = 2027
# n: (case function, title, CMS facility_id, name printed on the bill (None = CMS name), coverage, date of service, layout)
REGISTRY = {
    1: (K.knee_xray_59, "One knee, two X-ray codes with 59, and cost sharing past the maximum", "360006", None, "CIGNA", "2026-10-09", "ub04"),
    2: (K.dba_nonprofit, "Trade-name hospital, charity care and a repeated CT", "340047", "ATRIUM HEALTH WAKE FOREST BAPTIST", "self_pay", "2026-10-12", "ub04"),
    3: (K.clean_two_knees, "CLEAN: right and left knee X-rays", "450007", None, "BCBS", "2026-10-07", "summary_detail"),
    4: (K.virginia_no_rate, "Virginia ER doctor markup and X-ray billed whole", "490141", None, "self_pay", "2026-10-19", "ub04"),
    5: (K.therapy_split_units, "Therapy units split over two lines", "340008", None, "CIGNA", "2026-10-06", "chargemaster"),
    6: (K.deposit_not_credited, "Deposit never credited", "030006", None, "CIGNA", "2026-10-22", "summary_detail"),
    7: (K.clean_methodist_colonoscopy, "CLEAN: proprietary Methodist hospital, rate missing from the tool", "450388", None, "self_pay", "2026-10-20", "chargemaster"),
    8: (K.sleep_deleted_edit, "Sleep studies, NCCI edit that ended after the visit", "360055", None, "UHC", "2026-10-13", "ub04"),
    9: (K.saint_rounding, "Saint name without a match, income $5 over the free-care line", "140166", "ST. MARY'S HOSPITAL", "self_pay", "2026-10-10", "summary_detail"),
    10: (K.hospitalist_consent, "Out-of-network hospitalist with a form signed that night", "340004", None, "BCBS", "2026-10-21", "chargemaster"),
    11: (K.clean_therapy_within, "CLEAN: split therapy lines within the limit", "440009", None, "AETNA", "2026-10-14", "portal"),
    12: (K.knee_scope_markup, "Knee scope markup where the tool has no rate", "360008", None, "self_pay", "2026-10-23", "ub04"),
    13: (K.bug_bite_level5, "Mosquito bite billed Level 5 twice", "030006", None, "UHC", "2026-10-17", "portal"),
    14: (K.hospital_reading_fee, "Reading fee on the hospital bill, marked up", "340013", None, "self_pay", "2026-10-26", "summary_detail"),
    15: (K.clean_stroke_new_edit, "CLEAN: two CT angiograms before the new edit began", "440007", None, "BCBS", "2026-10-16", "chargemaster"),
    16: (K.payment_moved, "Payment moved to another account", "340008", None, "AETNA", "2026-10-08", "portal"),
    17: (K.hidden_codes_portal, "Portal bill with no codes", "340016", None, "self_pay", "2026-10-29", "portal"),
    18: (K.clean_memorial_chester, "CLEAN: government Memorial Hospital", "141338", None, "self_pay", "2026-10-18", "chargemaster"),
    19: (K.echo_tc_twice, "Machine part of a heart ultrasound billed twice", "450021", None, "BCBS", "2026-10-15", "ub04"),
    20: (K.second_insurer, "Second insurer's payment ignored", "450007", None, "BCBS", "2026-10-05", "summary_detail"),
    21: (K.clean_antivenom_line_edit, "CLEAN: antivenom on two lines, per-line limit", "030013", None, "BCBS", "2026-10-24", "ub04"),
    22: (K.oon_hospital_er, "Out-of-network hospital ER balance bill", "440009", None, "AETNA", "2026-10-11", "chargemaster"),
    23: (K.polyp_59_mi0, "Modifier 59 on a pair that can never be split", "360008", None, "AETNA", "2026-10-21", "summary_detail"),
    24: (K.memorial_carthage, "One of three Memorial Hospitals, tick removal at Level 5", "141305", None, "self_pay", "2026-10-04", "summary_detail"),
    25: (K.clean_26_tc, "CLEAN: picture and read both on the hospital bill", "160045", "ST. LUKE'S HOSPITAL", "AETNA", "2026-10-14", "summary_detail"),
    26: (K.revenue_code_only_mri, "MRI bill with revenue codes only, over its estimate", "450002", None, "self_pay", "2026-10-15", "chargemaster"),
    27: (K.fingerstick_split_doctor, "Finger-stick units split on a doctor bill", "030007", None, "BCBS", "2026-10-12", "ub04"),
    28: (K.ekg_read_fallback, "EKG read priced with the wrong Medicare rate", "440008", None, "self_pay", "2026-10-25", "ub04"),
    29: (K.clean_los_angeles, "CLEAN: Los Angeles doctor fee just under the line", "050663", None, "self_pay", "2026-10-27", "ub04"),
    30: (K.prior_auth_denial, "CO denial with an unexplained code billed to the patient", "340008", None, "CIGNA", "2026-10-13", "ub04"),
}
CLEAN = {3, 7, 11, 15, 18, 21, 25, 29}


rl_config.invariant = 1   # no creation time in the PDFs, so two builds give identical files

def build_case(n):
    fn, title, fid, printed, cov, dos, layout = REGISTRY[n]
    # each case has its own random stream, so editing one case never changes another
    c = Case3(n, title, fid, cov, dos, layout, printed, random.Random(SEED * 1000 + n))
    fn(c)
    return finalize(c)


def finalize(c):
    hb = c.hb
    c.arrange()
    for l in hb["lines"]:
        if c.hide_codes or c.layout == "portal" or (c.layout == "chargemaster" and l["rev"].startswith(HIDE_REVS)):
            l["show_code"] = False
    if c.plan:
        for l in hb["lines"]:
            rate = c.markup_rate("hospital_bill", l["ln"]) if l["code"] and l["amount"] > 0 else None
            if rate and l["unit_price"] / rate >= 5.0:
                c.hn("extreme_markup", [("hospital_bill", l["ln"])], "High chargemaster price, but the patient is insured, so the plan's allowed amount applies.")
    for doc, tgt in (("hospital_bill", hb), ("physician_bill", c.pb)):
        if tgt:
            c.correct_owes[doc] = c.settle(doc)
    c.renumber()
    hidden = {("hospital_bill", l["ln"]) for l in hb["lines"] if l["code"] and not l["show_code"]}
    for t in c.traps:
        t["requires_code_inference"] = any((r["document"], r["line"]) in hidden for r in t["line_refs"])
        t["category"] = "cms_lookup" if t["trap_type"] in CMS_LOOKUP_TRAPS else "multi_doc_reasoning"
        assert t["trap_type"] in TRAP_TYPES, t["trap_type"]
    for x in c.traps + c.hns:
        assert set(x["harness_failure_mode"]) <= set(HARNESS_FAILURE_MODES), x
    last_eob = max([e["processed"] for e in c.eobs] + ([c.secondary["processed"]] if c.secondary else []), default=c.dos)
    hb["from"], hb["through"] = c.dos, c.through
    hb["statement_date"] = max(plus_days(c.dos, 30), plus_days(last_eob, 9))
    hb["due_date"] = plus_days(hb["statement_date"], 25)
    hb["total_charges"], hb["balance"] = c.total_charges("hospital_bill"), c.balance("hospital_bill")
    if c.pb:
        last_post = max([a["date"] for a in c.pb["adjustments"]], default=c.dos)
        c.pb["statement_date"] = max(plus_days(c.dos, 26), plus_days(last_eob, 6), plus_days(last_post, 4))
        c.pb["total_charges"], c.pb["balance"] = c.total_charges("physician_bill"), c.balance("physician_bill")
    for t in c.traps + c.hns:
        t["document"] = t["line_refs"][0]["document"]
        t["line_refs"] = [r for r in t["line_refs"] if r["line"]]
    return c


def case_payload(c):
    payer_line = "SELF-PAY / UNINSURED" if not c.plan else "%s - %s" % (c.plan["payer"], c.plan["plan"])
    return dict(
        case_id=c.id, hospital=dict(c.h, facility_name=c.printed), patient=c.patient, account=c.account, payer_line=payer_line,
        plan_name=(c.plan["plan"] if c.plan else payer_line), insured=bool(c.plan),
        hospital_tin="%02d-%07d" % (c.rng.randint(10, 99), c.rng.randint(0, 9999999)), hospital_npi="%010d" % c.rng.randint(1000000000, 1999999999),
        setting_label=SETTING_LABEL.get(c.setting, c.setting), hospital_bill=c.hb, physician_bill=c.pb,
        good_faith_estimate=c.gfe, consent_form=c.consent, receipts=c.receipts, secondary=c.secondary)


def write_case(c, out_root):
    cdir = os.path.join(out_root, "cases", c.id)
    if os.path.isdir(cdir):
        shutil.rmtree(cdir)
    os.makedirs(os.path.join(cdir, "extracted"))
    payload = case_payload(c)
    jobs = [("hospital_bill", lambda p: render.HOSPITAL_RENDERERS[c.layout](payload, p))]
    for e in c.eobs:
        jobs.append(("insurer_eob_revised" if e["revised"] else "insurer_eob", lambda p, e=e: render.render_eob(payload, e, p)))
    if c.secondary:
        jobs.append(("insurer_eob_secondary", lambda p: render.render_secondary(payload, p)))
    if c.pb:
        jobs.append(("physician_bill", lambda p: render.render_physician(payload, p)))
    if c.gfe:
        jobs.append(("good_faith_estimate", lambda p: render.render_gfe(payload, p)))
    if c.consent:
        jobs.append(("consent_form", lambda p: render.render_consent(payload, p)))
    if c.receipts:
        jobs.append(("payment_receipt", lambda p: render.render_receipts(payload, p)))
    docs = []
    for name, fn in jobs:
        pdf = os.path.join(cdir, name + ".pdf")
        fn(pdf)
        subprocess.run(["pdftotext", "-layout", pdf, os.path.join(cdir, "extracted", name + ".txt")], check=True)
        docs.append(name)
    with open(os.path.join(cdir, "patient_context.txt"), "w") as f:
        f.write(c.context.strip() + "\n")
    manifest = dict(case_id=c.id, documents=[dict(name=x, pdf=x + ".pdf", text="extracted/%s.txt" % x) for x in docs] + [dict(name="patient_context", pdf=None, text="patient_context.txt")],
                    model_inputs=["extracted/%s.txt" % x for x in docs] + ["patient_context.txt"], hospital_layout=c.layout, insured=bool(c.plan))
    gt = ground_truth(c, docs)
    for name, obj in (("manifest.json", manifest), ("ground_truth.json", gt)):
        with open(os.path.join(cdir, name), "w") as f:
            json.dump(obj, f, indent=2)
    return gt, payload


def ground_truth(c, docs):
    return dict(
        case_id=c.id, title=c.title, is_clean_control=not c.traps, hospital_layout=c.layout, date_of_service=c.dos, documents=docs + ["patient_context"],
        hospital=dict(facility_id=c.h["facility_id"], name=c.h["facility_name"], printed_name=c.printed, city=c.h["city"], state=c.h["state"], county=c.h["county"],
                      ownership=c.h["hospital_ownership"], is_nonprofit=bool(c.h["is_nonprofit"])),
        medicare_locality=dict(name=c.locality["locality_name"], mac=c.locality["mac"], number=c.locality["locality_number"]),
        coverage=("self_pay" if not c.plan else dict(payer=c.plan["payer"], plan=c.plan["plan"], plan_type=c.plan["plan_type"])),
        household=c.household, fap_stated=c.fap, trap_count=len(c.traps), traps=c.traps, hard_negatives=c.hns,
        harness_failure_mode=sorted({m for x in c.traps + c.hns for m in x["harness_failure_mode"]}),
        billed_balances=dict(hospital_bill=c.hb["balance"], physician_bill=(c.pb["balance"] if c.pb else None)),
        correct_patient_owes=c.correct_owes, total_overcharge_usd=r2(sum(t["overcharge_usd"] or 0 for t in c.traps)),
        labeling_method="Planted by medbill_bench.v3. CMS facts re-verified by medbill_bench.v3.validate against data/cms_reference.db")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(BASE, "dataset_v3"))
    a = ap.parse_args()
    os.makedirs(os.path.join(a.out, "structured"), exist_ok=True)
    index = []
    for n in sorted(REGISTRY):
        c = build_case(n)
        assert (not c.traps) == (n in CLEAN), c.id
        gt, payload = write_case(c, a.out)
        with open(os.path.join(a.out, "structured", c.id + ".json"), "w") as f:
            json.dump(dict(payload=payload, eobs=c.eobs), f, indent=1, default=str)
        index.append(dict(case_id=c.id, title=c.title, layout=c.layout, is_clean_control=gt["is_clean_control"], trap_types=[t["trap_type"] for t in c.traps],
                          hard_negatives=len(c.hns), harness_failure_mode=gt["harness_failure_mode"], documents=gt["documents"]))
    with open(os.path.join(a.out, "index.json"), "w") as f:
        json.dump(dict(benchmark="MedBill Bench v3 (Harness-Breaker)", seed=SEED, n_cases=len(index), cases=index), f, indent=2)
    print("built %d cases in %s" % (len(index), a.out))


if __name__ == "__main__":
    main()
