#!/usr/bin/env python3
"""Build data/v4_reference.json, the small extract of CMS values that the v4 rules use.

Every number is copied from data/cms_reference_2026q4.db (tables named below) or data/v3fix_reference.json (poverty
guidelines). Only code numbers and amounts are kept, no code descriptions. To use another code in a case, add it to CODES
and run this again. A rule that meets a code outside CODES stops with an error, so it can never pass silently.

Usage: python3 scripts/build_v4_reference.py [--check]     no network, --check only compares the file with the database
"""
import argparse
import json
import os
import sqlite3
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(BASE, "data", "cms_reference_2026q4.db")
OUT = os.path.join(BASE, "data", "v4_reference.json")
CODES = """
99202 99203 99204 99205 99211 99212 99213 99214 99215 99281 99282 99283 99284 99285
27447 29827 29870 29880 29881 47562 49505 29805
10060 11042 11055 11102 11720 11721 12001 17000 17110 20610 29515 29580 97597
43235 43239 43248 43249 43251 45378 45380 45385 52000 52005 52204 52332 31622 31623 31624 31625
70450 71046 72148 73110 73610 74177 76700 76705 77067 93000 93005 93010
80048 80053 85025 85027 36415 96360 96361 96365 96372 96374 97110 97140 97530
G0378 J0897 J1100 J1885 J2405 01400
23412 28285 28296 64721 66984 73030 73100 73560 73562 73600 73620 73630 70551 71045 71250 72100 72110 73221 73721 74176 76770 76775 93306 93308 93970 93971 94010 94060
43255 43270 45381 45384 31628 80061 80076 81001 81003 82465 83036 84443 84478 84484 85610 85730 87086 96413 96415 17003 00142 00790 00811 00830 01480 01630 01810
J0129 J1439 J1745 J2350 J3380 J9035 J9271 J9299 J9312
""".split()
DRUGS = "J0129 J0897 J1439 J1745 J2350 J3380 J9035 J9271 J9299 J9312".split()      # rule V09
BASE_UNITS = os.path.join("data", "raw", "knowledge_packs", "05_drug_and_anesthesia", "2022-anesthesia-base-units-cpt-code", "Section 508 compliant version of CY_2022_Anesthesia_Base_Units_110921.txt")
TABLES = {"pfs": "pfs_rvu", "conversion_factor": "conversion_factors (standard_non_qp)", "gpci": "gpci", "opps": "opps_addendum_b", "mue": "ncci_mue",
          "ptp": "ncci_ptp, rows with active_2026q4 = 1", "ownership": "hospitals (hospital_ownership, is_nonprofit)", "opps_copay": "opps_addendum_b.min_unadjusted_copayment", "drugs": "asp_payment_limit, ndc_hcpcs (source_list ASP)", "gpci_state": "gpci.state", "ownership_by_state": "hospitals (state, hospital_ownership), acute care and other hospitals",
          "anesthesia_base_units": BASE_UNITS.replace(os.sep, "/") + ". The 2022 file is the latest one saved. Bills print the base units as a case fact",
          "poverty": "data/v3fix_reference.json, fpl_2026 (Federal Register 2026-00755)"}


def whole(x, scale):
    """x * scale as a whole number. Stops if the database holds more digits than expected."""
    if x is None:
        return None
    n = round(x * scale)
    if abs(n - x * scale) > 1e-6:
        raise ValueError("%r has more digits than 1/%d" % (x, scale))
    return n


def extract():
    con = sqlite3.connect("file:%s?mode=ro" % DB, uri=True)
    marks = ",".join("?" * len(CODES))
    cf = con.execute("SELECT conversion_factor FROM conversion_factors WHERE cf_type='standard_non_qp'").fetchall()
    out = {"built_by": "scripts/build_v4_reference.py", "database": "data/cms_reference_2026q4.db", "valid": dict(con.execute("SELECT key, value FROM build_info WHERE key LIKE 'valid_%'")),
           "units": {"pfs work, nonfacility_pe, facility_pe, malpractice": "hundredths of an RVU", "gpci": "thousandths", "conversion_factor": "ten-thousandths of a dollar", "opps rate": "mills", "opps_copay": "mills", "drugs": "limit in mills per billing unit, coinsurance in thousandths of a percent, billing units per package", "poverty": "dollars"},
           "tables": TABLES, "codes": sorted(CODES), "conversion_factor": whole(cf[0][0], 10000), "pfs": {}, "gpci": {}, "gpci_state": {}, "opps": {}, "opps_copay": {}, "drugs": {}, "anesthesia_base_units": {}, "ownership_by_state": {}, "mue": {}, "ptp": {}, "ownership": {}}
    for h, mod, st, w, n, f, mp, pctc, days, mult, base, row_cf in con.execute(
            "SELECT hcpcs, modifier, status_code, work_rvu, nonfac_pe_rvu, facility_pe_rvu, mp_rvu, pctc_ind, global_days, mult_proc, endo_base, conversion_factor FROM pfs_rvu WHERE hcpcs IN (%s) ORDER BY 1, 2" % marks, CODES):
        out["pfs"][h + ("-" + mod if mod else "")] = {"status": st, "work": whole(w, 100), "nonfacility_pe": whole(n, 100), "facility_pe": whole(f, 100), "malpractice": whole(mp, 100),
                                                      "pc_tc": pctc, "global_days": days, "multiple_procedure": mult, "endoscopy_base": base or None}
        assert whole(row_cf, 10000) == out["conversion_factor"], h
    for mac, loc, name, w, p, m in con.execute("SELECT mac, locality_number, locality_name, pw_gpci_with_floor, pe_gpci, mp_gpci FROM gpci ORDER BY 1, 2"):
        out["gpci"]["%s-%s" % (mac.strip(), loc.strip())] = [name.strip(), whole(w, 1000), whole(p, 1000), whole(m, 1000)]
    for mac, loc, state in con.execute("SELECT mac, locality_number, state FROM gpci"):
        out["gpci_state"]["%s-%s" % (mac.strip(), loc.strip())] = state.strip()
    for h, pay in con.execute("SELECT hcpcs, min_unadjusted_copayment FROM opps_addendum_b WHERE min_unadjusted_copayment IS NOT NULL AND hcpcs IN (%s) ORDER BY 1" % marks, CODES):
        out["opps_copay"][h] = whole(pay, 1000)
    for h in DRUGS:
        limit, share = con.execute("SELECT payment_limit_mills, coinsurance_pct_thousandths FROM asp_payment_limit WHERE hcpcs=?", [h]).fetchone()
        packs = con.execute("SELECT ndc, billunits_per_pkg FROM ndc_hcpcs WHERE hcpcs=? AND source_list='ASP' ORDER BY 1", [h]).fetchall()
        out["drugs"][h] = {"limit": limit, "coinsurance": share, "packages": {n: int(u) for n, u in packs if u == int(u)}}
    with open(os.path.join(BASE, BASE_UNITS), encoding="latin-1") as f:
        units = dict(x.split()[:2] for x in f if len(x.split()) == 2 and x.split()[0].isdigit())
    out["anesthesia_base_units"] = {h: int(units[h]) for h in CODES if h.startswith("0") and h in units}
    for st, o in con.execute("SELECT DISTINCT state, hospital_ownership FROM hospitals ORDER BY 1, 2"):
        out["ownership_by_state"].setdefault(st, []).append(o)
    for h, si, rate in con.execute("SELECT hcpcs, status_indicator, payment_rate FROM opps_addendum_b WHERE hcpcs IN (%s) ORDER BY 1" % marks, CODES):
        out["opps"][h] = [si, whole(rate, 1000)]
    for t in ("practitioner", "outpatient_hospital"):
        out["mue"][t] = {h: [v, mai] for h, v, mai in con.execute("SELECT hcpcs, mue_value, mai_code FROM ncci_mue WHERE mue_type=? AND hcpcs IN (%s) ORDER BY 1" % marks, [t] + CODES)}
    for t in ("practitioner", "hospital_outpatient"):
        out["ptp"][t] = {"%s|%s" % (a, b): i for a, b, i in con.execute(
            "SELECT column1, column2, modifier_indicator FROM ncci_ptp WHERE edit_type=? AND active_2026q4=1 AND column1 IN (%s) AND column2 IN (%s) ORDER BY 1, 2" % (marks, marks), [t] + CODES + CODES)}
    out["ownership"] = {o: bool(n) for o, n in con.execute("SELECT DISTINCT hospital_ownership, is_nonprofit FROM hospitals ORDER BY 1")}
    with open(os.path.join(BASE, "data", "v3fix_reference.json"), encoding="utf-8") as f:
        out["poverty"] = json.load(f)["fpl_2026"]
    missing = [c for c in CODES if c not in out["pfs"] and c not in out["opps"]]
    if missing:
        raise SystemExit("not in the database: %s" % missing)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    text = json.dumps(extract(), indent=1, sort_keys=True) + "\n"
    if ap.parse_args().check:
        with open(OUT, encoding="utf-8") as f:
            same = f.read() == text
        print("data/v4_reference.json %s the database" % ("matches" if same else "DIFFERS from"))
        sys.exit(0 if same else 1)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(text)
    print("wrote data/v4_reference.json, %d codes, %d bytes" % (len(CODES), len(text)))


if __name__ == "__main__":
    main()
