#!/usr/bin/env python3
"""Check data/cms_reference_2026q4.db against the raw CMS files. Exit code 1 if anything fails.

Row counts are recounted straight from the raw text, not taken from the builder. Spot checks compare with values read by
hand from the CMS files. The last check makes sure no CMS short descriptor was stored.
Usage: python3 scripts/verify_cms_db_2026q4.py
"""
import csv
import io
import os
import re
import sqlite3
import sys
import zipfile
from decimal import Decimal, ROUND_HALF_UP

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, "data", "raw")
T, D5 = os.path.join(RAW, "cms_reports", "tables"), os.path.join(RAW, "knowledge_packs", "05_drug_and_anesthesia")
con = sqlite3.connect("file:%s?mode=ro" % os.path.join(BASE, "data", "cms_reference_2026q4.db"), uri=True)
one = lambda q, *a: con.execute(q, a).fetchone()
fails = []


def check(name, got, want):
    ok = got == want
    print("%-4s %-66s %s%s" % ("ok" if ok else "FAIL", name, got, "" if ok else "   expected %s" % (want,)))
    if not ok:
        fails.append(name)


def raw(zip_path, pattern):
    with zipfile.ZipFile(zip_path) as z:
        return z.read(next(n for n in z.namelist() if re.search(pattern, n))).decode("latin-1")


def coded(text):
    """Lines that start with a 5-character code. The word HCPCS in a header has the same shape. Addendum B pads some codes with spaces."""
    return len(re.findall(r"^(?!HCPCS)[0-9A-Z]{5}[ \xa0]*[,\t]", text, re.M))


def counts():
    rvu, n = os.path.join(T, "rvu26d-updated-08-26-2026.zip"), lambda t, w="1=1": one("SELECT COUNT(*) FROM %s WHERE %s" % (t, w))[0]
    check("rows pfs_rvu", n("pfs_rvu"), coded(raw(rvu, r"nonQPP\.csv")))
    check("rows opps_cap", n("opps_cap"), coded(raw(rvu, r"OPPSCAP_Oct\.csv")))
    check("rows gpci", n("gpci"), len(re.findall(r"^\d{5},[A-Z]{2},", raw(rvu, r"GPCI2026\.csv"), re.M)))
    check("rows opps_addendum_b", n("opps_addendum_b"), coded(raw(os.path.join(RAW, "October-2026-OPPS-Addendum-B.zip"), r"\.txt$")))
    for kind, f in (("practitioner", "practitioner-services"), ("outpatient_hospital", "facility-outpatient-hospital-services"), ("dme_supplier", "dme-supplier-services")):
        check("rows ncci_mue " + kind, n("ncci_mue", "mue_type='%s'" % kind), coded(raw(os.path.join(T, "medicare-ncci-2026-q4-%s-mue-table.zip" % f), r"\.csv$")))
    for kind, f in (("practitioner", "ccipra"), ("hospital_outpatient", "ccioph")):
        zs = [os.path.join(T, x) for x in sorted(os.listdir(T)) if f in x and x.endswith(".zip")]
        check("rows ncci_ptp " + kind, n("ncci_ptp", "edit_type='%s'" % kind), sum(coded(raw(z, r"(?i)\.txt$")) for z in zs))
    check("rows asp_payment_limit", n("asp_payment_limit"), coded(raw(os.path.join(D5, "october-2026-medicare-part-b-payment-limit-files-final.zip"), r"Payment Limit File.*\.csv$")))
    x = os.path.join(D5, "october-2026-ndc-hcpcs-crosswalk-final.zip")
    for lst in ("ASP", "AWP", "OPPS", "PrEP"):
        check("rows ndc_hcpcs " + lst, n("ndc_hcpcs", "source_list='%s'" % lst), coded(raw(x, r" %s NDC-HCPCS.*\.csv$" % lst)))
    with open(os.path.join(RAW, "Hospital_General_Information.csv"), encoding="utf-8-sig", newline="") as f:
        check("rows hospitals", n("hospitals"), sum(1 for _ in csv.DictReader(f)))


def spots():
    check("99213 work, office total, facility total RVUs", one("SELECT work_rvu, nonfac_total_rvu, facility_total_rvu FROM pfs_rvu WHERE hcpcs='99213' AND modifier=''"), (1.3, 2.85, 1.72))
    cf = one("SELECT conversion_factor FROM conversion_factors WHERE cf_type='standard_non_qp'")[0]
    check("2026 conversion factors", tuple(x[0] for x in con.execute("SELECT conversion_factor FROM conversion_factors ORDER BY 1")), (33.4009, 33.5675))
    check("99213 national price, office and facility", tuple(str((Decimal(str(v)) * Decimal(str(cf))).quantize(Decimal("0.01"), ROUND_HALF_UP)) for v in (2.85, 1.72)), ("95.19", "57.45"))
    check("J0897 limit, coinsurance percent, dosage", one("SELECT payment_limit, coinsurance_pct, dosage FROM asp_payment_limit WHERE hcpcs='J0897'"), (29.856, 17.885, "1 MG"))
    check("J0897 as exact integers", one("SELECT payment_limit_mills, coinsurance_pct_thousandths FROM asp_payment_limit WHERE hcpcs='J0897'"), (29856, 17885))
    check("codes with a coinsurance other than 0 or 20 percent", one("SELECT COUNT(*) FROM asp_payment_limit WHERE coinsurance_pct NOT IN (0, 20)")[0], 84)
    check("J0897 unit limits", con.execute("SELECT mue_type, mue_value, mai_code FROM ncci_mue WHERE hcpcs='J0897' ORDER BY 1").fetchall(), [("dme_supplier", 0, 3), ("outpatient_hospital", 120, 3), ("practitioner", 120, 3)])
    check("J0897 packages", con.execute("SELECT ndc, billunits_per_pkg FROM ndc_hcpcs WHERE hcpcs='J0897' ORDER BY 1").fetchall(), [("55513-0710-01", 60.0), ("55513-0710-21", 60.0), ("55513-0730-01", 120.0), ("55513-0730-21", 120.0)])
    check("74177 status, APC, rate, minimum copay", one("SELECT status_indicator, apc, payment_rate, min_unadjusted_copayment FROM opps_addendum_b WHERE hcpcs='74177'"), ("Q3", "5572", 356.43, 71.29))
    check("rates of $1,000 or more are present", one("SELECT COUNT(*)>0 FROM opps_addendum_b WHERE payment_rate>=1000")[0], 1)
    check("no pair is active before it starts or after it ends", one("SELECT COUNT(*) FROM ncci_ptp WHERE active_2026q4 != (effective_date<='2026-10-01' AND (deletion_date IS NULL OR deletion_date>='2026-10-01'))")[0], 0)


def no_descriptors():
    short = set()
    for r in csv.reader(io.StringIO(raw(os.path.join(T, "rvu26d-updated-08-26-2026.zip"), r"nonQPP\.csv"))):
        if len(r) > 5 and re.fullmatch("[0-9A-Z]{5}", r[0]):
            short.add(r[2].strip().lower())
    for r in csv.reader(io.StringIO(raw(os.path.join(RAW, "October-2026-OPPS-Addendum-B.zip"), r"\.txt$"), newline=""), delimiter="\t"):
        if len(r) > 5 and re.fullmatch("[0-9A-Z]{5}", r[0].strip()):
            short.add(r[1].strip().lower())
    short = {s for s in short if len(s) > 4}
    hits = []
    for (t,) in con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT IN ('hospitals','sources','build_info','gpci','locality_counties')").fetchall():
        for c in con.execute("PRAGMA table_info(%s)" % t).fetchall():
            if c[2] == "TEXT":
                hits += [(t, c[1], v) for (v,) in con.execute("SELECT DISTINCT %s FROM %s" % (c[1], t)) if str(v).strip().lower() in short]
    check("CMS short descriptors stored (%d compared)" % len(short), hits, [])


for f in (counts, spots, no_descriptors):
    f()
print("RESULT:", "FAIL " + str(fails) if fails else "PASS")
sys.exit(bool(fails))
