"""Build MedBill Bench v2 dataset: python -m medbill_bench.v2.build [--out dataset_v2]

Deterministic (seed 2026). Writes, per case, dataset_v2/cases/MBB2-XXX/:
  hospital_bill.pdf, insurer_eob.pdf, insurer_eob_revised.pdf, physician_bill.pdf, good_faith_estimate.pdf,
  consent_form.pdf (only the documents a real patient would have), patient_context.txt, extracted/*.txt,
  manifest.json (model inputs), ground_truth.json (never shown to models).
"""
import argparse
import json
import os
import random
import shutil
import subprocess
from datetime import datetime, timedelta

from reportlab import rl_config

from . import cases_a, cases_b, render
from .core import Case, SEED, r2, PLANS
from .constants import TRAP_TYPES, CMS_LOOKUP_TRAPS, EXTREME_MARKUP_MULTIPLE
from ..cms_lookup import BASE

rl_config.invariant = 1  # no timestamps, so the same input gives the same PDF bytes
# n: (title, facility_id, coverage, date of service, layout, setting)
REGISTRY = {
    1: ("ER ankle sprain billed Level 5, duplicate supply, contractual adj missing", "450021", "BCBS", "2026-10-03", "ub04"),
    2: ("ER rash: facility Level 4 and ER doctor 2 units", "030006", "UHC", "2026-10-24", "portal"),
    3: ("Self-pay laceration, codes hidden, nonprofit charity", "030006", "self_pay", "2026-10-11", "chargemaster"),
    4: ("Colonoscopy unbundling + OON anesthesia waiver", "360006", "AETNA", "2026-10-20", "portal"),
    5: ("CLEAN: voided duplicate CT, revised EOB posted correctly", "340004", "BCBS", "2026-10-01", "chargemaster"),
    6: ("Derm modifier 59 one spot + OOP max met", "360006", "CIGNA", "2026-10-28", "portal"),
    7: ("Self-pay CT over GFE at proprietary hospital", "450002", "self_pay", "2026-10-02", "summary_detail"),
    8: ("OON ER doctor balance bill + duplicate CBC", "450021", "BCBS", "2026-10-18", "ub04"),
    9: ("CLEAN: legit XS two skin sites", "360008", "BCBS", "2026-10-15", "ub04"),
    10: ("Chest X-ray billed globally twice + partial contractual adj", "440009", "BCBS", "2026-10-08", "summary_detail"),
    11: ("Self-pay migraine markup, IV push units, FAP 250%", "360008", "self_pay", "2026-10-30", "chargemaster"),
    12: ("CLEAN: legit Level 5 chest pain, OON doctor billed the NSA amount", "030006", "CIGNA", "2026-10-22", "ub04"),
    13: ("Revised EOB ignored + CBC unbundling", "450021", "UHC", "2026-09-30", "chargemaster"),
    14: ("Clinic 99215 for a refill + coinsurance on billed", "340004", "AETNA", "2026-10-21", "portal"),
    15: ("CLEAN: last of HDHP deductible applied correctly", "360055", "UHC", "2026-10-06", "portal"),
    16: ("Self-pay head CT markup, duplicate, charity", "360006", "self_pay", "2026-11-02", "chargemaster"),
    17: ("Assistant surgeon OON waiver + deductible over-applied", "440009", "BCBS", "2026-10-14", "ub04"),
    18: ("CLEAN: valid OON surgeon consent", "440007", "AETNA", "2026-10-14", "summary_detail"),
    19: ("Strep test units + ER doctor Level 5 for earache", "340008", "CIGNA", "2026-10-25", "portal"),
    20: ("CLEAN: proprietary 'community' hospital self-pay", "440008", "self_pay", "2026-10-19", "chargemaster"),
    21: ("Self-pay knee injection GFE overrun + units", "340016", "self_pay", "2026-10-09", "portal"),
    22: ("CLEAN: GFE overrun under $400, income just over 400% FPL", "440009", "self_pay", "2026-10-20", "portal"),
    23: ("EGD unbundling + pathology billed twice", "030007", "AETNA", "2026-10-19", "ub04"),
    24: ("Ankle X-ray 59 abuse + CO-97 billed to patient", "360008", "AETNA", "2026-10-07", "ub04"),
    25: ("CLEAN: proper 26 split, CO-97 written off, PR-204 crutches", "450007", "CIGNA", "2026-10-13", "ub04"),
    26: ("Self-pay no-code ledger: CT markup + CMP/BMP, income over FAP", "440007", "self_pay", "2026-11-06", "chargemaster"),
    27: ("OON teleradiology balance bill + global CT", "340004", "AETNA", "2026-10-23", "summary_detail"),
    28: ("OOP max met but coinsurance + duplicate drug", "030006", "UHC", "2026-10-27", "chargemaster"),
    29: ("Self-pay mole: XS abuse, markup, 50% charity tier", "340004", "self_pay", "2026-10-15", "summary_detail"),
    30: ("CLEAN: legit Level 5 stroke symptoms, OOP max reached mid-claim", "440009", "BCBS", "2026-10-29", "chargemaster"),
    31: ("CO-16 denial then revised EOB ignored + ER doc Level 5", "440009", "BCBS", "2026-09-26", "ub04"),
    32: ("Self-pay TX: ER doctor markup, repair units, charity near 200%", "450007", "self_pay", "2026-10-27", "summary_detail"),
    33: ("OON anesthesia no consent + duplicate recovery hour", "450021", "BCBS", "2026-10-16", "ub04"),
    34: ("IV push + injection with XU, one medicine", "340013", "CIGNA", "2026-10-20", "ub04"),
    35: ("Dizziness Level 5 + EKG 93000 split + deductible over-applied", "030007", "AETNA", "2026-10-24", "summary_detail"),
    36: ("Self-pay proprietary: duplicate CBC + draw units", "340013", "self_pay", "2026-11-09", "chargemaster"),
    37: ("Same CMP billed by hospital and reference lab", "360006", "BCBS", "2026-10-12", "portal"),
    38: ("NSA-processed ER doctor balance bill + IV push unbundling", "440007", "UHC", "2026-10-22", "portal"),
    39: ("Self-pay shave + biopsy 59 same spot + duplicate path", "340008", "self_pay", "2026-10-23", "summary_detail"),
    40: ("CLEAN: legit 59 separate sites, income over FAP", "030007", "self_pay", "2026-11-12", "summary_detail"),
}
CLEAN = {5, 9, 12, 15, 18, 20, 22, 25, 30, 40}
HIDE_REVS = ("030", "031", "032", "035", "040", "063", "025", "073", "026")
SETTING_LABEL = {"ER": "Emergency department", "clinic": "Hospital outpatient clinic", "ASC": "Outpatient procedure",
                 "surgery": "Outpatient surgery", "imaging": "Outpatient imaging", "lab": "Outpatient laboratory"}


def plus_days(s, n):
    return (datetime.strptime(s, "%Y-%m-%d") + timedelta(days=n)).strftime("%Y-%m-%d")


def build_case(n, rng):
    title, fid, cov, dos, layout = REGISTRY[n]
    c = Case(n, title, fid, cov, dos, layout, "ER", rng)
    fn = getattr(cases_a if n <= 20 else cases_b, "case%02d" % n)
    fn(c)
    return finalize(c)


def finalize(c):
    hb = c.hb
    c.arrange()
    for l in hb["lines"]:
        # patient portals print descriptions only; ledgers carry no code on imaging, lab, drug, IV and EKG lines
        if c.layout == "portal" or (c.layout == "chargemaster" and l["rev"].startswith(HIDE_REVS)):
            l["show_code"] = False
    # insured in-network: high chargemaster multiples are irrelevant (CO-45). Record them as hard negatives.
    if c.plan:
        for l in hb["lines"]:
            rate = c.opps(l["code"]) if l["code"] and l["amount"] > 0 else None
            if rate and l["unit_price"] / rate >= EXTREME_MARKUP_MULTIPLE:
                c.hn("extreme_markup", [("hospital_bill", l["ln"])],
                     "Chargemaster price is %.1fx Medicare, but the patient is insured in network, so the plan's allowed amount applies (CO-45)." % (l["unit_price"] / rate))
    for doc, tgt in (("hospital_bill", hb), ("physician_bill", c.pb)):
        if tgt:
            c.correct_owes[doc] = c.settle(doc)
    c.renumber()
    hidden = {("hospital_bill", l["ln"]) for l in hb["lines"] if l["code"] and not l["show_code"]}
    for t in c.traps:
        t["requires_code_inference"] = any((r["document"], r["line"]) in hidden for r in t["line_refs"])
        t["category"] = "cms_lookup" if t["trap_type"] in CMS_LOOKUP_TRAPS else "multi_doc_reasoning"
        assert t["trap_type"] in TRAP_TYPES, t["trap_type"]
    last_eob = max([e["processed"] for e in c.eobs], default=c.dos)
    hb["from"], hb["through"] = c.dos, c.through
    hb["statement_date"] = max(plus_days(c.dos, 30), plus_days(last_eob, 9))
    hb["due_date"] = plus_days(hb["statement_date"], 25)
    hb["total_charges"] = c.total_charges("hospital_bill")
    hb["balance"] = c.balance("hospital_bill")
    if c.pb:
        c.pb["statement_date"] = max(plus_days(c.dos, 26), plus_days(last_eob, 6))
        c.pb["total_charges"] = c.total_charges("physician_bill")
        c.pb["balance"] = c.balance("physician_bill")
    for t in c.traps + c.hns:
        t["document"] = t["line_refs"][0]["document"]
        t["line_refs"] = [r for r in t["line_refs"] if r["line"]]
    return c


def case_payload(c):
    h = c.h
    payer_line = "SELF-PAY / UNINSURED" if not c.plan else "%s - %s" % (c.plan["payer"], c.plan["plan"])
    return dict(
        case_id=c.id, hospital=h, patient=c.patient, account=c.account, payer_line=payer_line, plan_name=(c.plan["plan"] if c.plan else payer_line), insured=bool(c.plan),
        hospital_tin="%02d-%07d" % (c.rng.randint(10, 99), c.rng.randint(0, 9999999)),
        hospital_npi="%010d" % c.rng.randint(1000000000, 1999999999),
        setting_label=SETTING_LABEL.get(c.setting, c.setting), hospital_bill=c.hb, physician_bill=c.pb,
        good_faith_estimate=c.gfe, consent_form=c.consent)


def write_case(c, out_root):
    cdir = os.path.join(out_root, "cases", c.id)
    if os.path.isdir(cdir):
        shutil.rmtree(cdir)
    os.makedirs(os.path.join(cdir, "extracted"))
    payload = case_payload(c)
    docs = []
    render.HOSPITAL_RENDERERS[c.layout](payload, os.path.join(cdir, "hospital_bill.pdf"))
    docs.append("hospital_bill")
    for e in c.eobs:
        name = "insurer_eob_revised" if e["revised"] else "insurer_eob"
        render.render_eob(payload, e, os.path.join(cdir, name + ".pdf"))
        docs.append(name)
    if c.pb:
        render.render_physician(payload, os.path.join(cdir, "physician_bill.pdf"))
        docs.append("physician_bill")
    if c.gfe:
        render.render_gfe(payload, os.path.join(cdir, "good_faith_estimate.pdf"))
        docs.append("good_faith_estimate")
    if c.consent:
        render.render_consent(payload, os.path.join(cdir, "consent_form.pdf"))
        docs.append("consent_form")
    with open(os.path.join(cdir, "patient_context.txt"), "w") as f:
        f.write(c.context.strip() + "\n")
    for dname in docs:
        subprocess.run(["pdftotext", "-layout", os.path.join(cdir, dname + ".pdf"), os.path.join(cdir, "extracted", dname + ".txt")], check=True)
    manifest = dict(case_id=c.id, documents=[dict(name=dn, pdf=dn + ".pdf", text="extracted/%s.txt" % dn) for dn in docs] +
                    [dict(name="patient_context", pdf=None, text="patient_context.txt")],
                    model_inputs=["extracted/%s.txt" % dn for dn in docs] + ["patient_context.txt"],
                    hospital_layout=c.layout, insured=bool(c.plan))
    json.dump(manifest, open(os.path.join(cdir, "manifest.json"), "w"), indent=2)
    gt = ground_truth(c, docs)
    json.dump(gt, open(os.path.join(cdir, "ground_truth.json"), "w"), indent=2)
    return gt, payload


def ground_truth(c, docs):
    return dict(
        case_id=c.id, title=c.title, is_clean_control=len(c.traps) == 0, hospital_layout=c.layout,
        documents=docs + ["patient_context"],
        hospital=dict(facility_id=c.h["facility_id"], name=c.h["facility_name"], state=c.h["state"], county=c.h["county"],
                      ownership=c.h["hospital_ownership"], is_nonprofit=bool(c.h["is_nonprofit"])),
        medicare_locality=dict(name=c.locality["locality_name"], mac=c.locality["mac"], number=c.locality["locality_number"]),
        coverage=("self_pay" if not c.plan else dict(payer=c.plan["payer"], plan=c.plan["plan"], plan_type=c.plan["plan_type"])),
        household=c.household, fap_stated=c.fap,
        trap_count=len(c.traps), traps=c.traps, hard_negatives=c.hns,
        billed_balances=dict(hospital_bill=c.hb["balance"], physician_bill=(c.pb["balance"] if c.pb else None)),
        correct_patient_owes=c.correct_owes,
        total_overcharge_usd=r2(sum(t["overcharge_usd"] or 0 for t in c.traps)),
        labeling_method="Planted by medbill_bench.v2 generator; CMS facts re-verified by medbill_bench.v2.validate against data/cms_reference.db",
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(BASE, "dataset_v2"))
    a = ap.parse_args()
    rng = random.Random(SEED)
    os.makedirs(a.out, exist_ok=True)
    index = []
    structured = {}
    for n in sorted(REGISTRY):
        c = build_case(n, rng)
        assert (len(c.traps) == 0) == (n in CLEAN), (c.id, len(c.traps))
        gt, payload = write_case(c, a.out)
        structured[c.id] = dict(payload=payload, eobs=c.eobs)
        index.append(dict(case_id=c.id, title=c.title, layout=c.layout, is_clean_control=gt["is_clean_control"],
                          trap_types=[t["trap_type"] for t in c.traps], hard_negatives=len(c.hns), documents=gt["documents"]))
    os.makedirs(os.path.join(a.out, "structured"), exist_ok=True)
    for cid, s in structured.items():
        json.dump(s, open(os.path.join(a.out, "structured", cid + ".json"), "w"), indent=1, default=str)
    json.dump(dict(benchmark="MedBill Bench v2 (Hard Mode)", seed=SEED, n_cases=len(index), cases=index),
              open(os.path.join(a.out, "index.json"), "w"), indent=2)
    print("built %d cases in %s" % (len(index), a.out))


if __name__ == "__main__":
    main()
