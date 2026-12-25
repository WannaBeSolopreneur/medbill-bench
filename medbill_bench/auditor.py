"""Deterministic medical bill auditing engine for MedBill Bench.

audit_bill(bill) returns structured findings for the 7 benchmark trap types:
duplicate_charge, ncci_unbundling, mue_violation, extreme_markup, math_error,
charity_care_eligible, nsa_gfe_violation.

Every rule reads only the bill JSON, data/cms_reference.db and
data/nsa_501r_rules.json. No model inference is involved.

Bill-level optional fields used in addition to the required schema:
  pfs_setting             "facility" (default) or "nonfacility" for CMS-1500 rates
  patient_responsibility  amount the patient owes after insurance (float or null)
  out_of_network_balance_billed  true when an out-of-network ER provider billed
                          the patient above in-network cost sharing
Line-level optional field: service_date (defaults to the bill service_date).
"""
import json
import os
from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP

from .cms_lookup import (CMSLookup, DEFAULT_DB, DEFAULT_RULES, NCCI_MODIFIERS,
                         REPEAT_MODIFIERS, ncci_edit_type, mue_type, split_modifiers)

TRAP_TYPES = [
    "duplicate_charge", "ncci_unbundling", "mue_violation", "extreme_markup",
    "math_error", "charity_care_eligible", "nsa_gfe_violation",
]

EXTREME_MARKUP_MULTIPLE = 5.0
CHARITY_BALANCE_THRESHOLD = 1000.00
MATH_TOLERANCE = 0.01

SEVERITY = {
    "duplicate_charge": "high",
    "ncci_unbundling": "high",
    "mue_violation": "high",
    "extreme_markup": "medium",
    "math_error": "medium",
    "charity_care_eligible": "medium",
    "nsa_gfe_violation": "high",
}

_LOOKUP = None


def get_lookup(db_path=DEFAULT_DB, rules_path=DEFAULT_RULES):
    global _LOOKUP
    if _LOOKUP is None:
        _LOOKUP = CMSLookup(db_path, rules_path)
    return _LOOKUP


def r2(x):
    return float(Decimal(str(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def money(x):
    return "${:,.2f}".format(x)


def _finding(trap_type, line_numbers, codes, explanation, rule_reference, **kw):
    f = {
        "trap_type": trap_type,
        "severity": kw.pop("severity", SEVERITY[trap_type]),
        "line_numbers": sorted(line_numbers),
        "codes": sorted(codes),
        "expected_medicare_rate": kw.pop("expected_medicare_rate", None),
        "billed_amount": kw.pop("billed_amount", None),
        "estimated_overcharge": kw.pop("estimated_overcharge", None),
        "explanation": explanation,
        "rule_reference": rule_reference,
    }
    f.update(kw)
    return f


def _lines(bill):
    out = []
    for li in bill.get("line_items", []):
        d = dict(li)
        d["hcpcs"] = str(d.get("hcpcs") or "").strip().upper()
        d["modifiers"] = split_modifiers(d.get("modifier"))
        d["units"] = float(d.get("units") or 0)
        d["unit_price"] = float(d.get("unit_price") or 0)
        d["line_total"] = float(d.get("line_total") or 0)
        d["dos"] = d.get("service_date") or bill.get("service_date")
        out.append(d)
    return out


def _units_str(u):
    return str(int(u)) if float(u).is_integer() else str(u)


# ---------------------------------------------------------------- checks
def check_duplicates(bill, lines):
    findings = []
    groups = defaultdict(list)
    for li in lines:
        if li["hcpcs"]:
            groups[(li["hcpcs"], li["dos"])].append(li)
    for (code, dos), grp in sorted(groups.items()):
        if len(grp) < 2:
            continue
        if any(m in REPEAT_MODIFIERS for li in grp for m in li["modifiers"]):
            continue
        grp = sorted(grp, key=lambda x: x["line_number"])
        billed = r2(sum(li["line_total"] for li in grp))
        over = r2(billed - max(li["line_total"] for li in grp))
        findings.append(_finding(
            "duplicate_charge", [li["line_number"] for li in grp], [code],
            "Code %s appears on %d lines (%s) for the same date of service %s with no repeat-procedure "
            "modifier (76, 77, 59, XE, XS, XP or XU). The repeated charge of about %s looks like a duplicate."
            % (code, len(grp), ", ".join(str(li["line_number"]) for li in grp), dos, money(over)),
            "Duplicate billing check: same HCPCS on multiple lines, same date of service, no repeat modifier",
            billed_amount=billed, estimated_overcharge=over, service_date=dos,
        ))
    return findings


def check_ncci(bill, lines, lk):
    findings = []
    et = ncci_edit_type(bill.get("bill_type"))
    by_dos = defaultdict(list)
    for li in lines:
        if li["hcpcs"]:
            by_dos[li["dos"]].append(li)
    for dos, grp in sorted(by_dos.items()):
        codes = sorted({li["hcpcs"] for li in grp})
        for i, a in enumerate(codes):
            for b in codes[i + 1:]:
                if a == b:
                    continue
                for edit in lk.ptp(et, a, b):
                    c1, c2, mi = edit["column1"], edit["column2"], edit["modifier_indicator"]
                    l1 = [li for li in grp if li["hcpcs"] == c1]
                    l2 = [li for li in grp if li["hcpcs"] == c2]
                    has_mod = any(m in NCCI_MODIFIERS for li in l1 + l2 for m in li["modifiers"])
                    if mi == 0:
                        reason = "modifier indicator 0, so the codes are never payable together"
                    elif mi == 1 and not has_mod:
                        reason = ("modifier indicator 1, and neither code carries an NCCI-associated modifier "
                                  "that would allow separate payment")
                    else:
                        continue
                    comp_total = r2(sum(li["line_total"] for li in l2))
                    findings.append(_finding(
                        "ncci_unbundling", [li["line_number"] for li in l1 + l2], [c1, c2],
                        "Codes %s (Column 1) and %s (Column 2) are an active 2027 Q1 NCCI PTP edit (%s) with %s. "
                        "The Column 2 service %s is normally bundled into %s."
                        % (c1, c2, et.replace("_", " "), reason, c2, c1),
                        "NCCI Procedure-to-Procedure edits, 2027 Q1 v33.0, %s table" % et,
                        billed_amount=comp_total, estimated_overcharge=comp_total,
                        column1=c1, column2=c2, modifier_indicator=mi, service_date=dos,
                    ))
    return findings


def check_mue(bill, lines, lk):
    findings = []
    mt = mue_type(bill.get("bill_type"))
    groups = defaultdict(list)
    for li in lines:
        if li["hcpcs"]:
            groups[(li["hcpcs"], li["dos"])].append(li)
    for (code, dos), grp in sorted(groups.items()):
        m = lk.mue(mt, code)
        if m is None or m["mue_value"] is None:
            continue
        total_units = sum(li["units"] for li in grp)
        if total_units > m["mue_value"]:
            grp = sorted(grp, key=lambda x: x["line_number"])
            billed = r2(sum(li["line_total"] for li in grp))
            excess = total_units - m["mue_value"]
            unit_price = grp[0]["unit_price"]
            findings.append(_finding(
                "mue_violation", [li["line_number"] for li in grp], [code],
                "Code %s is billed for %s units on %s, above the 2027 Q1 NCCI MUE limit of %s units (%s table, %s)."
                % (code, _units_str(total_units), dos, m["mue_value"], mt.replace("_", " "), m["mai_text"]),
                "NCCI Medically Unlikely Edits, 2027 Q1, %s table" % mt,
                billed_amount=billed, estimated_overcharge=r2(excess * unit_price),
                total_units=total_units, mue_limit=m["mue_value"], service_date=dos,
            ))
    return findings


def check_markup(bill, lines, lk):
    findings = []
    for li in sorted(lines, key=lambda x: x["line_number"]):
        if not li["hcpcs"] or li["units"] <= 0:
            continue
        rate = lk.medicare_rate(bill, li["hcpcs"], li["modifier"])
        if rate is None:
            continue
        per_unit = li["line_total"] / li["units"]
        multiple = per_unit / rate["rate"]
        if multiple >= EXTREME_MARKUP_MULTIPLE - 1e-9:
            medicare_total = r2(rate["rate"] * li["units"])
            findings.append(_finding(
                "extreme_markup", [li["line_number"]], [li["hcpcs"]],
                "Line %d bills %s for %s unit(s) of %s, which is %s per unit. The Medicare allowed amount is %s "
                "per unit (%s), so the charge is %.2fx Medicare."
                % (li["line_number"], money(li["line_total"]), _units_str(li["units"]), li["hcpcs"],
                   money(per_unit), money(rate["rate"]), rate["source"], multiple),
                rate["source"] + ", " + rate["detail"],
                expected_medicare_rate=rate["rate"], billed_amount=r2(li["line_total"]),
                estimated_overcharge=r2(li["line_total"] - medicare_total),
                billed_per_unit=r2(per_unit), markup_multiple=round(multiple, 2),
                medicare_rate_source=rate["source"],
                severity="high" if multiple >= 10 else "medium",
            ))
    return findings


def check_math(bill, lines):
    findings = []
    for li in sorted(lines, key=lambda x: x["line_number"]):
        expected = r2(Decimal(str(li["units"])) * Decimal(str(li["unit_price"])))
        if abs(li["line_total"] - expected) > MATH_TOLERANCE + 1e-9:
            diff = r2(li["line_total"] - expected)
            findings.append(_finding(
                "math_error", [li["line_number"]], [li["hcpcs"]] if li["hcpcs"] else [],
                "Line %d shows a total of %s, but %s units x %s = %s, a difference of %s."
                % (li["line_number"], money(li["line_total"]), _units_str(li["units"]),
                   money(li["unit_price"]), money(expected), money(diff)),
                "Arithmetic check: line_total must equal units x unit_price",
                billed_amount=r2(li["line_total"]), estimated_overcharge=diff if diff > 0 else 0.0,
                math_scope="line", expected_amount=expected,
            ))
    stated = bill.get("stated_total")
    if stated is not None:
        s = r2(sum(Decimal(str(li["line_total"])) for li in lines))
        if abs(float(stated) - s) > MATH_TOLERANCE + 1e-9:
            diff = r2(float(stated) - s)
            findings.append(_finding(
                "math_error", [], [],
                "The bill states a total of %s, but the line totals add up to %s, a difference of %s."
                % (money(float(stated)), money(s), money(diff)),
                "Arithmetic check: stated_total must equal the sum of line totals",
                billed_amount=r2(float(stated)), estimated_overcharge=diff if diff > 0 else 0.0,
                math_scope="bill_total", expected_amount=s,
            ))
    return findings


def patient_balance(bill):
    pr = bill.get("patient_responsibility")
    if pr is not None:
        return float(pr)
    if bill.get("patient_insurance_status") == "uninsured_self_pay":
        return float(bill.get("stated_total") or 0)
    return None


def check_charity(bill, lk):
    h = lk.hospital(bill.get("hospital_facility_id"), bill.get("hospital_name"), bill.get("state"))
    if not h or h.get("is_nonprofit") != 1:
        return []
    status = bill.get("patient_insurance_status")
    bal = patient_balance(bill)
    uninsured = status == "uninsured_self_pay"
    high = bal is not None and bal >= CHARITY_BALANCE_THRESHOLD
    if not (uninsured or high):
        return []
    why = []
    if uninsured:
        why.append("the patient is uninsured or self-pay")
    if high:
        why.append("the patient balance is %s, at or above %s" % (money(bal), money(CHARITY_BALANCE_THRESHOLD)))
    return [_finding(
        "charity_care_eligible", [], [],
        "%s (CMS facility %s) is listed by CMS as %s, and %s. Ask the hospital for its Financial Assistance "
        "Policy application, because IRS 501(r) requires nonprofit hospitals to have one and limits charges "
        "to eligible patients."
        % (h["facility_name"], h["facility_id"], h["hospital_ownership"], " and ".join(why)),
        "IRS 501(r)(4) Financial Assistance Policy and 501(r)(5) limitation on charges. "
        "Nonprofit status proxied by CMS Hospital General Information ownership.",
        billed_amount=r2(float(bill.get("stated_total") or 0)), estimated_overcharge=None,
        hospital_facility_id=h["facility_id"], patient_balance=bal,
    )]


def check_nsa(bill, lk):
    findings = []
    status = bill.get("patient_insurance_status")
    stated = float(bill.get("stated_total") or 0)
    gfe = bill.get("good_faith_estimate")
    thr = lk.gfe_threshold
    if status == "uninsured_self_pay" and gfe is not None:
        diff = r2(stated - float(gfe))
        if diff >= thr - 1e-9:
            findings.append(_finding(
                "nsa_gfe_violation", [], [],
                "The uninsured or self-pay patient received a Good Faith Estimate of %s but was billed %s, "
                "which is %s more. A bill at least %s above the Good Faith Estimate can be disputed through "
                "the No Surprises Act patient-provider dispute resolution process."
                % (money(float(gfe)), money(stated), money(diff), money(thr)),
                "No Surprises Act PPDR, 45 CFR 149.620. Threshold from data/nsa_501r_rules.json",
                billed_amount=r2(stated), estimated_overcharge=diff, nsa_basis="gfe_exceeded",
                good_faith_estimate=float(gfe),
            ))
    if status == "insured_out_of_network_er" and bill.get("out_of_network_balance_billed", True):
        bal = bill.get("patient_responsibility")
        findings.append(_finding(
            "nsa_gfe_violation", [], [],
            "This is an out-of-network emergency bill that balance bills the patient. The No Surprises Act "
            "bars out-of-network emergency providers and facilities from billing more than the in-network "
            "cost sharing amount.",
            "No Surprises Act emergency services protections, 45 CFR 149.110",
            billed_amount=r2(stated), estimated_overcharge=r2(float(bal)) if bal is not None else None,
            nsa_basis="oon_emergency_balance_billing",
        ))
    return findings


def audit_bill(bill, db_path=DEFAULT_DB, rules_path=DEFAULT_RULES):
    lk = get_lookup(db_path, rules_path)
    lines = _lines(bill)
    findings = []
    findings += check_duplicates(bill, lines)
    findings += check_ncci(bill, lines, lk)
    findings += check_mue(bill, lines, lk)
    findings += check_markup(bill, lines, lk)
    findings += check_math(bill, lines)
    findings += check_charity(bill, lk)
    findings += check_nsa(bill, lk)
    order = {t: i for i, t in enumerate(TRAP_TYPES)}
    findings.sort(key=lambda f: (order[f["trap_type"]], f["line_numbers"], f["codes"]))
    for i, f in enumerate(findings, 1):
        f["finding_id"] = "F%02d" % i
    return {
        "bill_id": bill.get("bill_id"),
        "auditor": "medbill_bench.auditor (deterministic CMS/NCCI rules)",
        "findings": findings,
        "trap_types_found": sorted({f["trap_type"] for f in findings}),
        "total_estimated_overcharge": r2(sum(f["estimated_overcharge"] or 0 for f in findings)),
    }


def main():
    import argparse
    ap = argparse.ArgumentParser(description="Audit structured bill JSON files deterministically.")
    ap.add_argument("bills", nargs="+")
    ap.add_argument("--out", help="directory to write <bill_id>.findings.json")
    a = ap.parse_args()
    for p in a.bills:
        bill = json.load(open(p))
        res = audit_bill(bill)
        if a.out:
            os.makedirs(a.out, exist_ok=True)
            json.dump(res, open(os.path.join(a.out, "%s.findings.json" % bill["bill_id"]), "w"), indent=2)
        else:
            print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
