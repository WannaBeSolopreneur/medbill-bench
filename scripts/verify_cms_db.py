#!/usr/bin/env python3
"""Verify real lookups against data/cms_reference.db.

Checks PFS Medicare allowed amounts (national and Dallas TX locality) for 99285 and 99283,
OPPS Addendum B ER facility rates, sample NCCI PTP pairs, sample MUE limits,
hospital and nonprofit counts, and confirms no AMA CPT description text is stored.
Exit code is non-zero if any check fails.
"""
import json
import os
import sqlite3
import sys
from decimal import Decimal, ROUND_HALF_UP

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(BASE, "data", "cms_reference.db")
MANIFEST = os.path.join(BASE, "data", "manifest.json")

failures = []


def check(cond, msg):
    if not cond:
        failures.append(msg)


def cents(x):
    return Decimal(x).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def D(x):
    return Decimal(str(x))


def pfs_amount(con, code, locality=None, setting="facility"):
    """Medicare PFS allowed amount per the RVU27A documentation formula:
    [(Work RVU * Work GPCI) + (PE RVU * PE GPCI) + (MP RVU * MP GPCI)] * CF
    ER physician services are furnished in a facility setting, so facility PE RVUs are used.
    locality = (state, locality_number) or None for national (all GPCIs 1.0).
    """
    row = con.execute(
        "SELECT status_code, work_rvu, nonfac_pe_rvu, facility_pe_rvu, mp_rvu, nonfac_total_rvu, facility_total_rvu "
        "FROM pfs_rvu WHERE hcpcs=? AND modifier=''", (code,)).fetchone()
    if not row:
        raise LookupError(code)
    status, work, nf_pe, fac_pe, mp, nf_tot, fac_tot = row
    pe = fac_pe if setting == "facility" else nf_pe
    cf = con.execute("SELECT conversion_factor FROM conversion_factors WHERE year=2027 AND cf_type='standard_non_qp'").fetchone()[0]
    if locality is None:
        loc_name, w_nf, w_f, pe_g, mp_g = "NATIONAL", 1.0, 1.0, 1.0, 1.0
    else:
        loc_name, w_nf, w_f, pe_g, mp_g = con.execute(
            "SELECT locality_name, pw_gpci_no_floor, pw_gpci_with_floor, pe_gpci, mp_gpci FROM gpci WHERE state=? AND locality_number=?",
            locality).fetchone()
    amt_no_floor = (D(work) * D(w_nf) + D(pe) * D(pe_g) + D(mp) * D(mp_g)) * D(cf)
    amt_floor = (D(work) * D(w_f) + D(pe) * D(pe_g) + D(mp) * D(mp_g)) * D(cf)
    return {
        "code": code, "status": status, "locality": loc_name,
        "work_rvu": work, "pe_rvu": pe, "mp_rvu": mp,
        "total_rvu": fac_tot if setting == "facility" else nf_tot,
        "cf": cf, "w_nf": w_nf, "w_f": w_f, "pe_g": pe_g, "mp_g": mp_g,
        "amt": cents(amt_no_floor), "amt_floor": cents(amt_floor),
    }


def main():
    con = sqlite3.connect(DB)
    print("Database: %s (%s bytes)" % (DB, format(os.path.getsize(DB), ",")))

    print("\n== 1. PFS 2027 Medicare allowed amounts (facility setting, standard non-QP conversion factor) ==")
    for code in ("99285", "99283"):
        for loc in (None, ("TX", "11")):
            r = pfs_amount(con, code, loc)
            line = ("%s %-8s status %s  work %.2f  facility PE %.2f  MP %.2f  total %.2f  CF %s" % (
                code, r["locality"], r["status"], r["work_rvu"], r["pe_rvu"], r["mp_rvu"], r["total_rvu"], r["cf"]))
            if loc:
                line += "  GPCI work %s (no floor) / %s (with floor), PE %s, MP %s" % (r["w_nf"], r["w_f"], r["pe_g"], r["mp_g"])
            line += "  => allowed $%s" % r["amt"]
            if r["amt_floor"] != r["amt"]:
                line += " (with 1.0 work GPCI floor $%s)" % r["amt_floor"]
            print(line)
            check(r["status"] == "A", code + " status not A")
            if loc is None:
                check(cents(D(r["total_rvu"]) * D(r["cf"])) == r["amt"], code + " national amount does not equal total RVU x CF")
        nf = pfs_amount(con, code, None, setting="nonfacility")
        print("%s NATIONAL non-facility PE %.2f => allowed $%s" % (code, nf["pe_rvu"], nf["amt"]))
    for t, cf in con.execute("SELECT cf_type, conversion_factor FROM conversion_factors ORDER BY cf_type"):
        print("conversion factor 2027 %s: %s" % (t, cf))

    print("\n== 2. OPPS Addendum B (October 2026) ER facility rates ==")
    for code in ("99285", "99283"):
        r = con.execute("SELECT status_indicator, apc, relative_weight, payment_rate, min_unadjusted_copayment "
                        "FROM opps_addendum_b WHERE hcpcs=?", (code,)).fetchone()
        print("%s  SI %s  APC %s  relative weight %s  payment rate $%.2f  minimum unadjusted copayment $%.2f" % (code, r[0], r[1], r[2], r[3], r[4]))
        check(r[3] is not None and r[3] > 0, "OPPS rate missing for " + code)

    # Rates of $1,000 or more are quoted in the CMS file and were once stored as NULL (audit HB03).
    for code, want in (("29881", 3342.87), ("45380", 1222.56)):
        got = con.execute("SELECT payment_rate FROM opps_addendum_b WHERE hcpcs=?", (code,)).fetchone()[0]
        print("%s  payment rate %s (raw CMS file %s)" % (code, got, want))
        check(got == want, "OPPS rate for %s is %s, expected %s" % (code, got, want))
    big = con.execute("SELECT COUNT(*) FROM opps_addendum_b WHERE payment_rate >= 1000").fetchone()[0]
    blank = con.execute("SELECT COUNT(*) FROM opps_addendum_b WHERE payment_rate IS NULL AND relative_weight > 0").fetchone()[0]
    print("OPPS rates of $1,000 or more: %s  rows with a weight but no rate: %s" % (format(big, ","), blank))
    check(big > 3000, "only %d OPPS rates of $1,000 or more" % big)
    check(blank == 0, "%d OPPS rows have a relative weight but no payment rate" % blank)

    print("\n== 3. NCCI PTP bundling pairs active in 2027 Q1 ==")
    samples = [
        ("practitioner", "99285", "36591"),
        ("practitioner", "80047", "80048"),
        ("hospital_outpatient", "99285", "99284"),
    ]
    mi_names = {0: "0 (modifier not allowed)", 1: "1 (modifier allowed)", 9: "9 (not applicable)"}
    for edit_type, c1, c2 in samples:
        rows = con.execute("SELECT column1, column2, modifier_indicator, effective_date, deletion_date FROM ncci_ptp "
                           "WHERE edit_type=? AND column1=? AND column2=? AND active_2027q1=1", (edit_type, c1, c2)).fetchall()
        check(len(rows) == 1, "expected 1 active PTP row for %s %s/%s, got %d" % (edit_type, c1, c2, len(rows)))
        for r in rows:
            print("%-20s Column 1 %s  Column 2 %s  Modifier Indicator %s  effective %s  deletion %s" % (
                edit_type, r[0], r[1], mi_names.get(r[2], str(r[2])), r[3], r[4] or "none"))
    for edit_type in ("practitioner", "hospital_outpatient"):
        n, a = con.execute("SELECT COUNT(*), SUM(active_2027q1) FROM ncci_ptp WHERE edit_type=?", (edit_type,)).fetchone()
        print("%-20s total PTP rows %s  active 2027 Q1 %s" % (edit_type, format(n, ","), format(a, ",")))

    print("\n== 4. NCCI MUE unit limits (2027 Q1) ==")
    for mue_type, code in (("practitioner", "99285"), ("practitioner", "97110"), ("outpatient_hospital", "97110")):
        r = con.execute("SELECT mue_value, mai_code, mai_text FROM ncci_mue WHERE mue_type=? AND hcpcs=?", (mue_type, code)).fetchone()
        check(r is not None, "MUE missing for %s %s" % (mue_type, code))
        if r:
            print("%-20s %s  MUE %s  MAI %s (%s)" % (mue_type, code, r[0], r[1], r[2]))
    for mue_type in ("practitioner", "outpatient_hospital"):
        n = con.execute("SELECT COUNT(*) FROM ncci_mue WHERE mue_type=?", (mue_type,)).fetchone()[0]
        print("%-20s MUE rows %s" % (mue_type, format(n, ",")))

    print("\n== 5. CMS Hospital General Information ==")
    total = con.execute("SELECT COUNT(*) FROM hospitals").fetchone()[0]
    nonprof = con.execute("SELECT COUNT(*) FROM hospitals WHERE is_nonprofit=1").fetchone()[0]
    print("Total hospitals %s  nonprofit (Voluntary non-profit ownership) %s" % (format(total, ","), format(nonprof, ",")))
    for own, n in con.execute("SELECT hospital_ownership, COUNT(*) FROM hospitals GROUP BY 1 ORDER BY 2 DESC"):
        print("   %5d  %s" % (n, own))
    for r in con.execute("SELECT facility_id, facility_name, address, city, state, zip_code, hospital_ownership FROM hospitals "
                         "WHERE is_nonprofit=1 AND state='TX' ORDER BY facility_id LIMIT 2"):
        print("   sample nonprofit: %s  %s, %s, %s, %s %s  [%s]" % r)
    check(total > 5000 and nonprof > 0, "hospital counts look wrong")

    print("\n== 6. Licensing check: no AMA CPT description text ==")
    cols = []
    for (t,) in con.execute("SELECT name FROM sqlite_master WHERE type='table'"):
        for c in con.execute("PRAGMA table_info(%s)" % t):
            cols.append(t + "." + c[1])
    bad = [c for c in cols if any(k in c.lower() for k in ("desc", "rationale"))]
    print("columns:", ", ".join(cols))
    check(not bad, "description-like columns present: %s" % bad)
    con.close()
    blob = open(DB, "rb").read()
    for needle in (b"Emergency dept", b"Office o/p", b"Heart failure composite", b"Misuse of Column", b"Code Descriptor / CPT"):
        check(needle not in blob, "found description text %r in DB" % needle)
    print("description/rationale scan done")

    if os.path.exists(MANIFEST):
        m = json.load(open(MANIFEST))
        print("\nManifest built_at %s  db sha256 %s..." % (m["built_at"], m["db_sha256"][:16]))

    print("\nRESULT:", "PASS" if not failures else "FAIL")
    for f in failures:
        print("  -", f)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
