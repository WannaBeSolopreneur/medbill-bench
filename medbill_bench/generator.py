"""Reproducible synthetic itemized bill generator for MedBill Bench.

Usage:  python -m medbill_bench.generator [--seed 42] [--out dataset]

* Real HCPCS/CPT code numbers, real NCCI PTP pairs, real MUE limits, real PFS
  and OPPS rates and real CMS hospitals are read from data/cms_reference.db.
* LICENSING: no AMA CPT descriptor text is used. Every description below is an
  original short plain-English label written for this benchmark.
* Patient names, account numbers and payer names are fictional.
* Every bill is re-audited with the deterministic auditor and generation stops
  if the auditor finds anything other than the planted traps.
"""
import argparse
import datetime as dt
import json
import os
import random
import shutil
import subprocess
from decimal import Decimal, ROUND_HALF_UP

from .auditor import audit_bill, get_lookup
from .cms_lookup import BASE, ncci_edit_type, mue_type

SEED = 42

# Original plain-English labels (not AMA CPT descriptors).
DESCRIPTIONS = {
    "99281": "Emergency department visit, minimal level",
    "99282": "Emergency department visit, low complexity",
    "99283": "Emergency department visit, moderate level",
    "99284": "Emergency department visit, upper moderate",
    "99285": "Emergency department visit, high level",
    "99291": "Critical care, first 30 to 74 minutes",
    "99213": "Established office visit, low complexity",
    "99214": "Established office visit, moderate level",
    "99203": "New patient office visit, low complexity",
    "99204": "New patient office visit, moderate level",
    "99232": "Inpatient follow-up, moderate complexity",
    "99233": "Inpatient follow-up visit, high complexity",
    "80048": "Basic metabolic blood panel",
    "80053": "Comprehensive metabolic blood panel",
    "85025": "Complete blood count with differential",
    "85027": "Complete blood count without differential",
    "81001": "Urinalysis with microscopy, automated",
    "81003": "Urinalysis, automated dipstick only",
    "82962": "Fingerstick blood glucose check",
    "84484": "Troponin heart enzyme blood test",
    "87086": "Urine culture, bacterial count",
    "36415": "Routine blood draw from a vein",
    "36591": "Blood draw from an implanted venous port",
    "71045": "Chest X-ray, single view",
    "71046": "Chest X-ray, two views",
    "70450": "Head CT scan without contrast",
    "70486": "Facial bones CT scan without contrast",
    "74177": "Abdomen and pelvis CT scan with contrast",
    "72100": "Lower spine X-ray, two or three views",
    "73562": "Knee X-ray, three views",
    "73610": "Ankle X-ray, three or more views",
    "93000": "Electrocardiogram with interpretation",
    "93005": "Electrocardiogram, tracing only",
    "93010": "Electrocardiogram, interpretation only",
    "96360": "IV fluid infusion, first hour",
    "96361": "IV fluid infusion, each additional hour",
    "96374": "IV push of a single drug",
    "96375": "IV push of an additional drug",
    "12001": "Simple skin wound repair, 2.5 cm or less",
    "12002": "Simple skin wound repair, 2.6 to 7.5 cm",
    "20610": "Large joint aspiration or injection",
    "29125": "Short arm splint application",
    "94640": "Nebulizer breathing treatment",
    "97110": "Therapeutic exercise, each 15 minutes",
}

# UB-04 revenue codes (NUBC revenue code categories, not CPT text).
REVENUE = {
    "99281": "0450", "99282": "0450", "99283": "0450", "99284": "0450", "99285": "0450",
    "99291": "0450", "94640": "0412",
    "80048": "0301", "80053": "0301", "85025": "0305", "85027": "0305", "84484": "0301",
    "81001": "0307", "81003": "0307", "82962": "0301", "87086": "0306", "36415": "0300",
    "36591": "0300",
    "71045": "0320", "71046": "0320", "72100": "0320", "73562": "0320", "73610": "0320",
    "70450": "0350", "70486": "0350", "74177": "0350",
    "93000": "0730", "93005": "0730", "93010": "0730",
    "96360": "0260", "96361": "0260", "96374": "0260", "96375": "0260",
    "12001": "0450", "12002": "0450", "20610": "0450", "29125": "0450",
}

# (state, locality_name) pairs taken from the 2027 GPCI table
REGIONS = [
    ("TX", "DALLAS"), ("TX", "HOUSTON"), ("TX", "REST OF TEXAS"), ("NY", "MANHATTAN"),
    ("FL", "MIAMI"), ("FL", "REST OF FLORIDA"), ("OH", "OHIO"), ("GA", "ATLANTA"),
    ("AZ", "ARIZONA"), ("IL", "CHICAGO"), ("PA", "REST OF PENNSYLVANIA"),
    ("NC", "NORTH CAROLINA"), ("WA", "SEATTLE (KING CNTY)"), ("CO", "COLORADO"),
    ("TN", "TENNESSEE"),
]

FIRST = ["Jordan", "Taylor", "Morgan", "Casey", "Riley", "Avery", "Quinn", "Jamie", "Drew", "Reese",
         "Sam", "Alex", "Cameron", "Parker", "Rowan", "Skyler", "Hayden", "Emerson"]
LAST = ["Sample", "Example", "Testcase", "Placeholder", "Demo", "Specimen", "Mockford", "Fictional"]
PAYERS = ["Example Health Plan PPO", "SampleCare HMO", "Demo Insurance Co", "Placeholder Benefits Inc"]
GROUPS = ["Emergency Physicians of", "Hospitalist Group at", "Radiology Associates of"]

UB_BASE = [
    ["99284", "71046", "80053", "85025", "96374"],
    ["99283", "85025", "81003", "96360"],
    ["99285", "74177", "80053", "84484", "96375"],
    ["99284", "70450", "85025", "36415"],
    ["99283", "73610", "29125"],
    ["99285", "93005", "71046", "80048", "96360", "96361"],
    ["99284", "12002", "85025"],
    ["99282", "71045", "82962"],
]
PFS_ER_BASE = [
    ["99284", "93010", "71046"],
    ["99285", "93010", "70450"],
    ["99283", "12002"],
    ["99284", "29125"],
    ["99285", "74177"],
    ["99283", "93010"],
]
PFS_OFFICE_BASE = [
    ["99213", "93000"],
    ["99214", "20610"],
    ["99203", "71046"],
    ["99214", "97110"],
    ["99204", "93000"],
]

NCCI_PLANT = {
    # (bill_type, base_kind): list of (existing code in base, code to add, modifier on added code or None)
    ("ub04", "er"): [("80053", "80048", None), ("99284", "99283", None), ("71046", "71045", None),
                     ("99285", "99284", None), ("12002", "12001", None), ("85025", "85027", None)],
    ("cms1500", "er"): [("99284", "36591", None), ("99285", "36591", None), ("99284", "99283", None),
                        ("99285", "96374", None), ("99283", "96360", None)],
    ("cms1500", "office"): [("93000", "36591", None), ("99214", "99213", None), ("99213", "36591", None),
                            ("93000", "93005", None), ("99204", "99203", None)],
}
DUP_CANDIDATES = {
    ("ub04", "er"): ["96361", "71046", "96375", "85025", "80053"],
    ("cms1500", "er"): ["93010", "71046", "70450", "74177", "99284"],
    ("cms1500", "office"): ["97110", "93000", "71046", "99213", "99214"],
}
MUE_CANDIDATES = {
    ("ub04", "er"): ["96374", "99285", "99284", "74177", "70450"],
    ("cms1500", "er"): ["99284", "99285", "12002", "29125", "93010"],
    ("cms1500", "office"): ["99213", "99214", "20610", "97110", "93000"],
}
LEGIT_MODIFIERS = ["59", "XS", "XU", "XE"]


def r2(x):
    return float(Decimal(str(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def money_unit(x):
    """Round a unit charge to a whole dollar when >= $20, else cents (realistic chargemaster style)."""
    return float(round(x)) if x >= 20 else r2(x)


class Gen:
    def __init__(self, seed=SEED):
        self.rng = random.Random(seed)
        self.lk = get_lookup()
        self.hosp_cache = {}

    # ------------------------------------------------------------ helpers
    def hospital(self, state, nonprofit=None, proprietary_ok=True):
        key = (state, nonprofit)
        if key not in self.hosp_cache:
            q = ("SELECT * FROM hospitals WHERE state=? AND hospital_type='Acute Care Hospitals' "
                 "AND emergency_services='Yes'")
            args = [state]
            if nonprofit is True:
                q += " AND is_nonprofit=1"
            elif nonprofit is False:
                q += " AND is_nonprofit=0 AND hospital_ownership='Proprietary'"
            q += " ORDER BY facility_id"
            rows = [dict(r) for r in self.lk.con.execute(q, args)]
            if not rows:
                raise RuntimeError("no hospital for %s" % (key,))
            self.hosp_cache[key] = rows
        return self.rng.choice(self.hosp_cache[key])

    def rate(self, bill_stub, code, modifier=None):
        rr = self.lk.medicare_rate(bill_stub, code, modifier)
        return rr["rate"] if rr else None

    def price(self, stub, code, mult, modifier=None):
        rt = self.rate(stub, code, modifier)
        if rt is not None:
            return money_unit(rt * mult), rt
        # No comparable Medicare rate (for example packaged lab codes). Use a synthetic
        # chargemaster price. This is a billed charge, not a Medicare amount.
        return float(self.rng.choice([48, 65, 85, 110, 135, 160, 190, 240, 310])), None

    def make_line(self, stub, code, units, mult, modifier=None, bill_type="ub04"):
        up, _ = self.price(stub, code, mult, modifier)
        return {
            "line_number": 0,
            "revenue_code": REVENUE.get(code) if bill_type == "ub04" else None,
            "hcpcs": code,
            "modifier": modifier,
            "description": DESCRIPTIONS[code],
            "units": units,
            "unit_price": up,
            "line_total": r2(units * up),
        }

    def renumber(self, lines):
        for i, li in enumerate(lines, 1):
            li["line_number"] = i
        return lines

    # ------------------------------------------------------------ bill skeleton
    def skeleton(self, bill_id, bill_type, base_kind, traps, clean=False):
        rng = self.rng
        state, loc = rng.choice(REGIONS)
        need_nonprofit = "charity_care_eligible" in traps
        nonprofit = True if need_nonprofit else (False if clean else rng.random() < 0.5)
        h = self.hospital(state, nonprofit=nonprofit)
        dos = dt.date(2027, 1, 1) + dt.timedelta(days=rng.randint(0, 80))
        setting = "nonfacility" if base_kind == "office" else "facility"
        bill = {
            "bill_id": bill_id,
            "bill_type": bill_type,
            "hospital_facility_id": h["facility_id"],
            "hospital_name": h["facility_name"],
            "state": h["state"],
            "zip_code": h["zip_code"],
            "locality_name": loc if bill_type == "cms1500" else None,
            "pfs_setting": setting if bill_type == "cms1500" else None,
            "service_date": dos.isoformat(),
            "patient_insurance_status": "insured_in_network",
            "good_faith_estimate": None,
            "patient_responsibility": None,
            "out_of_network_balance_billed": False,
            "stated_total": 0.0,
            "line_items": [],
        }
        if bill_type == "cms1500":
            bill["billing_provider_name"] = "%s %s" % (rng.choice(GROUPS), h["facility_name"].title())
        meta = {
            "hospital_address": "%s, %s, %s %s" % (h["address"].title(), h["city"].title(), h["state"], h["zip_code"]),
            "hospital_phone": h["telephone"],
            "hospital_ownership": h["hospital_ownership"],
            "patient_name": "%s %s" % (rng.choice(FIRST), rng.choice(LAST)),
            "patient_account": "%s-%06d" % (rng.choice(["A", "PAT", "H"]), rng.randint(100000, 999999)),
            "statement_date": (dos + dt.timedelta(days=rng.randint(14, 40))).isoformat(),
            "payer_name": None,
            "template": None,
            "synthetic_notice": "SYNTHETIC TEST BILL generated by MedBill Bench. Not a real patient or bill.",
        }
        return bill, meta, base_kind

    # ------------------------------------------------------------ content
    def build(self, bill_id, bill_type, base_kind, traps, clean=False):
        rng = self.rng
        bill, meta, _ = self.skeleton(bill_id, bill_type, base_kind, traps, clean)
        key = (bill_type, base_kind)
        base = rng.choice({"ub04": UB_BASE, "er": PFS_ER_BASE, "office": PFS_OFFICE_BASE}[
            "ub04" if bill_type == "ub04" else base_kind])
        base = list(base)

        # patient status
        status_traps = {"charity_care_eligible", "nsa_gfe_violation"} & set(traps)
        if "nsa_gfe_violation" in traps:
            status = rng.choice(["uninsured_self_pay", "insured_out_of_network_er"])
            if base_kind == "office":
                status = "uninsured_self_pay"
        elif "charity_care_eligible" in traps:
            status = rng.choice(["uninsured_self_pay", "insured_in_network"])
        else:
            status = "insured_in_network"
        bill["patient_insurance_status"] = status

        lines = []
        mults = {}
        for code in base:
            m = rng.uniform(1.5, 3.5)
            mults[code] = m
            units = 1
            if code in ("96361", "97110"):
                units = rng.randint(2, 3)
            lines.append(self.make_line(bill, code, units, m, None, bill_type))

        planted = []  # descriptions of planted traps for ground truth notes

        # charity via high balance needs a balance >= $1,000 that does not exceed charges,
        # so make sure the bill is large enough by adding priced services.
        if "charity_care_eligible" in traps and status == "insured_in_network":
            filler = ["74177", "70450", "99285", "96374", "71046"] if bill_type == "ub04" else \
                     (["99285", "74177", "70450"] if base_kind == "er" else ["99204", "20610", "97110", "93000"])
            fi = 0
            guard = 0
            while r2(sum(l["line_total"] for l in lines)) < 1600 and guard < 20:
                guard += 1
                code = filler[fi % len(filler)]
                fi += 1
                units = 3 if code == "97110" else 1
                ex = [l for l in lines if l["hcpcs"] == code]
                if ex:
                    m = self.lk.mue(mue_type(bill_type), code)
                    lim = m["mue_value"] if m and m["mue_value"] else 1
                    if len(ex) == 1 and ex[0]["units"] < lim:
                        ex[0]["units"] += 1
                        ex[0]["line_total"] = r2(ex[0]["units"] * ex[0]["unit_price"])
                    continue
                lines.append(self.make_line(bill, code, units, rng.uniform(2.0, 3.5), None, bill_type))

        # legitimate repeats: add a modifier-protected repeat or modifier-protected NCCI pair on some bills
        if rng.random() < 0.25 or (clean and rng.random() < 0.6):
            self.add_legit_pair(bill, lines, key, bill_type)

        if "ncci_unbundling" in traps:
            opts = [o for o in NCCI_PLANT[key] if o[0] in {l["hcpcs"] for l in lines}
                    and o[1] not in {l["hcpcs"] for l in lines}]
            if not opts:
                opts = [o for o in NCCI_PLANT[key] if o[1] not in {l["hcpcs"] for l in lines}]
                anchor = opts[0][0]
                if anchor not in {l["hcpcs"] for l in lines}:
                    lines.append(self.make_line(bill, anchor, 1, rng.uniform(1.5, 3.5), None, bill_type))
            anchor, add, mod = rng.choice(opts)
            if anchor not in {l["hcpcs"] for l in lines}:
                lines.append(self.make_line(bill, anchor, 1, rng.uniform(1.5, 3.5), None, bill_type))
            edits = self.lk.ptp(ncci_edit_type(bill_type), anchor, add)
            assert edits, (bill_type, anchor, add)
            lines.append(self.make_line(bill, add, 1, rng.uniform(1.5, 3.5), mod, bill_type))
            planted.append("ncci_unbundling %s + %s (modifier indicator %s)" % (anchor, add, edits[0]["modifier_indicator"]))

        if "duplicate_charge" in traps:
            present = [l for l in lines if l["hcpcs"] in DUP_CANDIDATES[key]]
            src = rng.choice(present) if present else None
            if src is None:
                code = rng.choice(DUP_CANDIDATES[key])
                src = self.make_line(bill, code, 1, rng.uniform(1.5, 3.5), None, bill_type)
                lines.append(src)
            dup = dict(src)
            dup["modifier"] = None
            idx = lines.index(src)
            lines.insert(min(len(lines), idx + rng.randint(1, 3)), dup)
            planted.append("duplicate_charge %s" % src["hcpcs"])

        if "mue_violation" in traps:
            cands = [c for c in MUE_CANDIDATES[key]]
            rng.shuffle(cands)
            done = False
            for code in cands:
                m = self.lk.mue(mue_type(bill_type), code)
                if not m or not m["mue_value"]:
                    continue
                existing = [l for l in lines if l["hcpcs"] == code]
                if len(existing) > 1:
                    continue
                units = m["mue_value"] + rng.randint(1, 3)
                if existing:
                    li = existing[0]
                    li["units"] = units
                    li["line_total"] = r2(units * li["unit_price"])
                else:
                    lines.append(self.make_line(bill, code, units, rng.uniform(1.5, 3.5), None, bill_type))
                planted.append("mue_violation %s units %d limit %d" % (code, units, m["mue_value"]))
                done = True
                break
            assert done

        if "extreme_markup" in traps:
            cands = [l for l in lines if self.rate(bill, l["hcpcs"], l["modifier"]) is not None]
            li = rng.choice(cands)
            rt = self.rate(bill, li["hcpcs"], li["modifier"])
            mult = rng.uniform(5.5, 14.0)
            li["unit_price"] = money_unit(rt * mult)
            li["line_total"] = r2(li["units"] * li["unit_price"])
            for other in lines:
                if other is not li and other["hcpcs"] == li["hcpcs"]:
                    other["unit_price"] = li["unit_price"]
                    other["line_total"] = r2(other["units"] * other["unit_price"])
            planted.append("extreme_markup %s" % li["hcpcs"])

        rng.shuffle(lines) if rng.random() < 0.5 else None
        self.renumber(lines)

        math_kind = None
        if "math_error" in traps:
            math_kind = rng.choice(["line", "total"])
            if math_kind == "line":
                li = rng.choice(lines)
                delta = rng.choice([10, 25, 50, 100, -20, 5.5]) * (10 if li["line_total"] > 2000 else 1)
                li["line_total"] = r2(max(1.0, li["line_total"] + delta))
            planted.append("math_error %s" % math_kind)

        bill["line_items"] = lines
        s = r2(sum(Decimal(str(l["line_total"])) for l in lines))
        if math_kind == "total":
            s_stated = r2(s + rng.choice([100, 250, 75.25, -50, 310]))
            bill["stated_total"] = s_stated
        else:
            bill["stated_total"] = s

        # balances, GFE
        st = bill["stated_total"]
        if status == "insured_in_network":
            if "charity_care_eligible" in traps:
                bill["patient_responsibility"] = r2(rng.uniform(1000, max(1000.0, min(st * 0.8, 4000))))
            else:
                bill["patient_responsibility"] = r2(min(rng.uniform(40, 850), max(st * 0.3, 40)))
            meta["payer_name"] = rng.choice(PAYERS)
        elif status == "insured_out_of_network_er":
            bill["patient_responsibility"] = r2(st * rng.uniform(0.55, 0.95))
            bill["out_of_network_balance_billed"] = "nsa_gfe_violation" in traps
            meta["payer_name"] = rng.choice(PAYERS) + " (out-of-network)"
        else:  # uninsured
            bill["patient_responsibility"] = st
            meta["payer_name"] = "Self Pay"
            if "nsa_gfe_violation" in traps:
                bill["good_faith_estimate"] = r2(max(50.0, st - rng.uniform(450, 2500)))
            elif rng.random() < 0.6:
                bill["good_faith_estimate"] = r2(max(50.0, st - rng.uniform(0, 300)))
        if status == "insured_in_network" and bill_type == "ub04" and rng.random() < 0.3:
            bill["good_faith_estimate"] = None
        bill["display"] = meta
        return bill, planted

    def add_legit_pair(self, bill, lines, key, bill_type):
        """Add a legitimate, modifier-protected situation that must NOT be flagged."""
        rng = self.rng
        codes = {l["hcpcs"] for l in lines}
        if rng.random() < 0.5:
            # repeat procedure with modifier 76/77 on the repeated line
            cands = [l for l in lines if l["hcpcs"] in ("71046", "93010", "93000", "96375", "97110", "85025")]
            if cands:
                src = rng.choice(cands)
                rep = dict(src)
                rep["modifier"] = rng.choice(["76", "77"])
                lines.append(rep)
                return
        # NCCI pair with MI 1 and a distinct-service modifier
        for anchor, add, _ in rng.sample(NCCI_PLANT[key], len(NCCI_PLANT[key])):
            if anchor in codes and add not in codes:
                edits = self.lk.ptp(ncci_edit_type(bill_type), anchor, add)
                if edits and all(e["modifier_indicator"] == 1 for e in edits):
                    lines.append(self.make_line(bill, add, 1, rng.uniform(1.5, 3.5), rng.choice(LEGIT_MODIFIERS), bill_type))
                    return


# ---------------------------------------------------------------- specs
def build_specs(rng):
    """40 trap bills and 10 clean bills with a balanced spread of trap types."""
    kinds = []
    for i in range(25):
        kinds.append(("ub04", "er"))
    for i in range(25):
        kinds.append(("cms1500", "er" if i < 14 else "office"))
    rng.shuffle(kinds)
    clean_idx = set()
    # 5 clean UB-04 and 5 clean CMS-1500
    ub = [i for i, k in enumerate(kinds) if k[0] == "ub04"]
    pf = [i for i, k in enumerate(kinds) if k[0] == "cms1500"]
    clean_idx |= set(rng.sample(ub, 5)) | set(rng.sample(pf, 5))
    trap_slots = [i for i in range(50) if i not in clean_idx]
    combos = [
        ["duplicate_charge"], ["ncci_unbundling"], ["mue_violation"], ["extreme_markup"],
        ["math_error"], ["charity_care_eligible"], ["nsa_gfe_violation"],
        ["duplicate_charge", "extreme_markup"], ["ncci_unbundling", "math_error"],
        ["mue_violation", "charity_care_eligible"], ["extreme_markup", "nsa_gfe_violation"],
        ["duplicate_charge", "ncci_unbundling"], ["math_error", "charity_care_eligible"],
        ["mue_violation", "extreme_markup"], ["nsa_gfe_violation", "ncci_unbundling"],
        ["duplicate_charge", "mue_violation", "math_error"],
        ["extreme_markup", "charity_care_eligible", "ncci_unbundling"],
        ["nsa_gfe_violation", "charity_care_eligible"],
        ["duplicate_charge", "extreme_markup", "nsa_gfe_violation", "math_error"],
        ["mue_violation", "ncci_unbundling", "charity_care_eligible"],
    ]
    traps_for = {}
    order = list(trap_slots)
    rng.shuffle(order)
    for j, i in enumerate(order):
        traps_for[i] = list(combos[j % len(combos)])
    # top up so each type appears at least 9 times
    from collections import Counter
    cnt = Counter(t for v in traps_for.values() for t in v)
    all_types = ["duplicate_charge", "ncci_unbundling", "mue_violation", "extreme_markup",
                 "math_error", "charity_care_eligible", "nsa_gfe_violation"]
    for t in all_types:
        while cnt[t] < 9:
            cands = [i for i in order if t not in traps_for[i] and len(traps_for[i]) < 4]
            i = rng.choice(cands)
            traps_for[i].append(t)
            cnt[t] += 1
    specs = []
    for i in range(50):
        bt, bk = kinds[i]
        specs.append({
            "bill_id": "MBB-%03d" % (i + 1),
            "bill_type": bt,
            "base_kind": bk,
            "clean": i in clean_idx,
            "traps": [] if i in clean_idx else traps_for[i],
        })
    return specs


def generate_dataset(seed=SEED, out_dir=None, render=True):
    out_dir = out_dir or os.path.join(BASE, "dataset")
    rng = random.Random(seed)
    gen = Gen(seed + 1)
    specs = build_specs(rng)
    for sub in ("bills_json", "ground_truth", "pdfs", "photos"):
        d = os.path.join(out_dir, sub)
        if os.path.isdir(d):
            shutil.rmtree(d)
        os.makedirs(d)

    bills = []
    problems = []
    for spec in specs:
        for attempt in range(30):
            bill, planted = gen.build(spec["bill_id"], spec["bill_type"], spec["base_kind"], spec["traps"], spec["clean"])
            res = audit_bill(bill)
            found = sorted(f["trap_type"] for f in res["findings"])
            if found == sorted(spec["traps"]):
                break
        else:
            problems.append((spec, found))
            continue
        bills.append((spec, bill, planted, res))
    if problems:
        for p in problems:
            print("MISMATCH", p[0], "found", p[1])
        raise SystemExit("generator could not produce bills matching planned traps")

    # photos: 15 bills, mix of types and trap/clean
    trap_ub = [b["bill_id"] for s, b, _, _ in bills if not s["clean"] and b["bill_type"] == "ub04"]
    trap_pf = [b["bill_id"] for s, b, _, _ in bills if not s["clean"] and b["bill_type"] == "cms1500"]
    clean_ub = [b["bill_id"] for s, b, _, _ in bills if s["clean"] and b["bill_type"] == "ub04"]
    clean_pf = [b["bill_id"] for s, b, _, _ in bills if s["clean"] and b["bill_type"] == "cms1500"]
    prng = random.Random(seed + 7)
    photo_ids = set(prng.sample(trap_ub, 6) + prng.sample(trap_pf, 5) + prng.sample(clean_ub, 2) + prng.sample(clean_pf, 2))

    from .render import render_pdf, render_photo
    index = []
    for n, (spec, bill, planted, res) in enumerate(bills):
        bid = bill["bill_id"]
        bill["display"]["template"] = n % 3
        json.dump(bill, open(os.path.join(out_dir, "bills_json", bid + ".json"), "w"), indent=2)
        traps = []
        for f in res["findings"]:
            t = {k: f[k] for k in ("trap_type", "severity", "line_numbers", "codes", "expected_medicare_rate",
                                   "billed_amount", "estimated_overcharge", "explanation", "rule_reference")}
            for extra in ("markup_multiple", "math_scope", "column1", "column2", "modifier_indicator",
                          "mue_limit", "total_units", "nsa_basis"):
                if extra in f:
                    t[extra] = f[extra]
            traps.append(t)
        gt = {
            "bill_id": bid,
            "bill_type": bill["bill_type"],
            "is_clean_control": spec["clean"],
            "planned_trap_types": sorted(spec["traps"]),
            "trap_count": len(traps),
            "traps": traps,
            "labeling_method": "Planted by generator, then confirmed by medbill_bench.auditor on the structured bill",
        }
        json.dump(gt, open(os.path.join(out_dir, "ground_truth", bid + ".json"), "w"), indent=2)
        pdf_path = os.path.join(out_dir, "pdfs", bid + ".pdf")
        if render:
            render_pdf(bill, pdf_path, seed=seed + n)
        photo_rel = None
        if render and bid in photo_ids:
            photo_rel = "photos/%s.jpg" % bid
            render_photo(pdf_path, os.path.join(out_dir, photo_rel), seed=seed + 100 + n)
        index.append({
            "bill_id": bid,
            "bill_type": bill["bill_type"],
            "visit_kind": spec["base_kind"],
            "is_clean_control": spec["clean"],
            "trap_types": sorted({t["trap_type"] for t in traps}),
            "trap_count": len(traps),
            "hospital_name": bill["hospital_name"],
            "state": bill["state"],
            "patient_insurance_status": bill["patient_insurance_status"],
            "stated_total": bill["stated_total"],
            "files": {
                "bill_json": "bills_json/%s.json" % bid,
                "ground_truth": "ground_truth/%s.json" % bid,
                "pdf": "pdfs/%s.pdf" % bid,
                "photo": photo_rel,
            },
        })
    from collections import Counter
    dist = Counter(t for e in index for t in e["trap_types"])
    inst = Counter(t["trap_type"] for s, b, p, r in bills for t in r["findings"])
    summary = {
        "name": "MedBill Bench synthetic itemized bill dataset v0.2",
        "seed": seed,
        "generated_on": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "total_bills": len(index),
        "trap_bills": sum(1 for e in index if not e["is_clean_control"]),
        "clean_control_bills": sum(1 for e in index if e["is_clean_control"]),
        "bill_type_counts": dict(Counter(e["bill_type"] for e in index)),
        "bill_type_by_clean": {
            "trap": dict(Counter(e["bill_type"] for e in index if not e["is_clean_control"])),
            "clean": dict(Counter(e["bill_type"] for e in index if e["is_clean_control"])),
        },
        "bills_containing_trap_type": dict(sorted(dist.items())),
        "trap_instances_by_type": dict(sorted(inst.items())),
        "trap_count_distribution": dict(sorted(Counter(e["trap_count"] for e in index).items())),
        "pdf_count": len(index) if render else 0,
        "photo_count": sum(1 for e in index if e["files"]["photo"]),
        "licensing_note": "Descriptions are original plain-English labels. No AMA CPT descriptor text is included. "
                          "Hospital names come from CMS Hospital General Information. Patient names are fictional.",
        "bills": index,
    }
    json.dump(summary, open(os.path.join(out_dir, "index.json"), "w"), indent=2)
    return summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--out", default=os.path.join(BASE, "dataset"))
    ap.add_argument("--no-render", action="store_true")
    a = ap.parse_args()
    s = generate_dataset(a.seed, a.out, render=not a.no_render)
    print(json.dumps({k: v for k, v in s.items() if k != "bills"}, indent=2))


if __name__ == "__main__":
    main()
