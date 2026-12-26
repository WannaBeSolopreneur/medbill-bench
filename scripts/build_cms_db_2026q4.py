#!/usr/bin/env python3
"""Build data/cms_reference_2026q4.db, the CMS tables in force from October 1 to December 31, 2026.

This is a separate database for v4. It never touches data/cms_reference.db, which v3 uses and which holds 2027 fees.
Everything is read from files already saved under data/raw/ (no network). Each file is checked against the SHA-256 in the
download manifest before it is used.

Usage: python3 scripts/build_cms_db_2026q4.py      (about 1 minute, writes the database and data/manifest_2026q4.json)

Licensing: only code numbers, dates, CMS indicators and CMS numbers are stored. Every column with a CPT or HCPCS
description, an edit rationale or a drug name is dropped at ingest.
"""
import csv
import io
import json
import os
import sqlite3
import sys
import zipfile
from decimal import Decimal

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_cms_db as v3db  # noqa: E402  (schema and parsing helpers only)
from build_cms_db import iso, num, sha256, zip_member_text  # noqa: E402

BASE = os.path.dirname(HERE)
REPORTS = os.path.join(BASE, "data", "raw", "cms_reports")
PACKS = os.path.join(BASE, "data", "raw", "knowledge_packs")
DB = os.path.join(BASE, "data", "cms_reference_2026q4.db")
MANIFEST = os.path.join(BASE, "data", "manifest_2026q4.json")
QUARTER = ("2026-10-01", "2026-12-31")

T, D5 = "cms_reports/tables/", "knowledge_packs/05_drug_and_anesthesia/"
FILES = {
    "rvu26d": (T + "rvu26d-updated-08-26-2026.zip", "Medicare Physician Fee Schedule Relative Value File RVU26D, October 2026 release (released 08/26/2026)"),
    "opps_addendum_b": ("cms_reports/already_on_disk/October-2026-OPPS-Addendum-B.zip", "OPPS Addendum B, October 2026 (updated 10/15/2026)"),
    "mue_practitioner": (T + "medicare-ncci-2026-q4-practitioner-services-mue-table.zip", "NCCI MUE Practitioner Services, effective 10-01-2026"),
    "mue_outpatient_hospital": (T + "medicare-ncci-2026-q4-facility-outpatient-hospital-services-mue-table.zip", "NCCI MUE Outpatient Hospital Services, effective 10-01-2026"),
    "mue_dme_supplier": (T + "medicare-ncci-2026-q4-dme-supplier-services-mue-table.zip", "NCCI MUE DME Supplier Services, effective 10-01-2026"),
    "asp_payment_limit": (D5 + "october-2026-medicare-part-b-payment-limit-files-final.zip", "Medicare Part B Payment Limit File, effective October 1 to December 31, 2026"),
    "ndc_hcpcs": (D5 + "october-2026-ndc-hcpcs-crosswalk-final.zip", "NDC to HCPCS crosswalks (ASP, AWP, OPPS, PrEP), effective October 1 to December 31, 2026"),
    "hospital_general_info": ("cms_reports/already_on_disk/Hospital_General_Information.csv", "CMS Provider Data Catalog, Hospital General Information (xubh-q36u)"),
}
for i in range(1, 5):
    FILES["ptp_hospital_outpatient_f%d" % i] = (T + "medicare-ncci-%s-hospital-ptp-edits-ccioph-v323r0-f%d.zip" % ("2026-q4" if i == 1 else "2026q4", i), "NCCI PTP edits, Hospital Outpatient, v32.3 r0, f%d" % i)
    FILES["ptp_practitioner_f%d" % i] = (T + "medicare-ncci-2026q4-practitioner-ptp-edits-ccipra-v323r0-f%d.zip" % i, "NCCI PTP edits, Practitioner, v32.3 r0, f%d" % i)

SCHEMA = v3db.SCHEMA.replace("active_2027q1 INTEGER                -- 1 if effective on or before 2027-01-01 and not deleted before 2027-01-01",
                             "active_2026q4 INTEGER                -- 1 if in effect on 2026-10-01")
SCHEMA = SCHEMA.replace("pw_gpci_no_floor REAL, pw_gpci_with_floor REAL", "pw_gpci_with_floor REAL").replace("effective TEXT, file_name TEXT", "file_name TEXT")
SCHEMA = SCHEMA.replace("source_key TEXT PRIMARY KEY, dataset TEXT, url TEXT, landing_page TEXT,", "source_key TEXT PRIMARY KEY, dataset TEXT,")
SCHEMA = SCHEMA.replace("conversion_factor REAL, qpp_conversion_factor REAL,", "endo_base TEXT, conversion_factor REAL,")
SCHEMA = SCHEMA.replace("adjusted_beneficiary_copayment REAL, note TEXT", "ira_coinsurance_pct REAL, adjusted_beneficiary_copayment REAL")
SCHEMA += """
CREATE TABLE opps_cap (              -- facility and nonfacility price caps for the technical part of imaging, by locality
  hcpcs TEXT, modifier TEXT, status_code TEXT, mac TEXT, locality_number TEXT, facility_price REAL, nonfacility_price REAL,
  PRIMARY KEY (hcpcs, modifier, mac, locality_number)
);
CREATE TABLE asp_payment_limit (     -- exact integers: 29.856 dollars is 29856, 17.885 percent is 17885
  hcpcs TEXT PRIMARY KEY, dosage TEXT, payment_limit REAL, payment_limit_mills INTEGER,
  coinsurance_pct REAL, coinsurance_pct_thousandths INTEGER,
  vaccine_awp_pct REAL, vaccine_limit REAL, blood_awp_pct REAL, blood_limit REAL
);
CREATE TABLE ndc_hcpcs (
  source_list TEXT, hcpcs TEXT, ndc TEXT, dosage TEXT, pkg_size REAL, pkg_qty REAL,
  billunits REAL, billunits_per_pkg REAL
);
"""
INDEXES = v3db.INDEXES.replace("active_2027q1", "active_2026q4") + "CREATE INDEX idx_ndc ON ndc_hcpcs(ndc);\nCREATE INDEX idx_ndc_hcpcs ON ndc_hcpcs(hcpcs);\n"


def path(key):
    return os.path.join(BASE, "data", "raw", FILES[key][0])


def known_hashes():
    out = {}
    with open(os.path.join(REPORTS, "MANIFEST.json")) as f:
        for x in json.load(f)["files"]:
            out[x["path"].split("data/raw/", 1)[1]] = (x["sha256"], None)
    with open(os.path.join(PACKS, "MANIFEST.json")) as f:
        for x in json.load(f)["files"]:
            out["knowledge_packs/" + x["path"]] = (x["sha256"], x.get("source_url"))
    return out


def scaled(v):
    """'29.856' -> (29.856, 29856). Fails if CMS ever prints more than three decimals."""
    v = v.replace("$", "").replace(",", "").strip()
    if v in ("", "N/A"):   # A9606 is printed as N/A
        return None, None
    m = Decimal(v) * 1000
    if m != m.to_integral_value():
        raise RuntimeError("more than three decimals: %r" % v)
    return float(v), int(m)


def table(text, first):
    rows = list(csv.reader(io.StringIO(text, newline="")))
    i = next(i for i, r in enumerate(rows) if r and r[0].strip().startswith(first))
    return [r for r in rows[i + 1:] if r and r[0].strip()]


def insert(con, name, rows):
    rows = list(rows)
    con.executemany("INSERT INTO %s VALUES (%s)" % (name, ",".join("?" * len(rows[0]))), rows)
    return len(rows)


def build():
    if os.path.basename(DB) == "cms_reference.db":
        raise RuntimeError("refusing to overwrite the v3 database")
    known, sources = known_hashes(), {}
    for key, (rel, label) in FILES.items():
        digest = sha256(path(key))
        if known[rel][0] != digest:
            raise RuntimeError("%s does not match the download manifest" % rel)
        sources[key] = dict(dataset=label, file="data/raw/" + rel, sha256=digest, bytes=os.path.getsize(path(key)), **({"url": known[rel][1]} if known[rel][1] else {}))
    tmp = DB + ".building"
    if os.path.exists(tmp):
        os.remove(tmp)
    con = sqlite3.connect(tmp)
    con.executescript("PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF;")
    con.executescript(SCHEMA)
    n = {}

    # physician fee schedule
    rvu = path("rvu26d")
    _, text = zip_member_text(rvu, lambda x: x == "PPRRVU2026_Oct_nonQPP.csv")
    rows = table(text, "HCPCS")
    n["pfs_rvu"] = insert(con, "pfs_rvu", ((r[0].strip(), r[1].strip(), r[3].strip(), num(r[5]), num(r[6]), r[7].strip(), num(r[8]), r[9].strip(), num(r[10]), num(r[11]), num(r[12]),
                                            r[13].strip(), r[14].strip(), r[18].strip(), r[19].strip(), r[24].strip(), num(r[25])) for r in rows))
    cf = {num(r[25]) for r in rows}
    _, text = zip_member_text(rvu, lambda x: x == "PPRRVU2026_Oct_QPP.csv")
    qcf = {num(r[25]) for r in table(text, "HCPCS")}
    if len(cf) != 1 or len(qcf) != 1:
        raise RuntimeError("expected one conversion factor per file, got %s and %s" % (cf, qcf))
    cf, qcf = cf.pop(), qcf.pop()
    n["conversion_factors"] = insert(con, "conversion_factors", [(2026, "RVU26D October 2026", "standard_non_qp", cf, "CONV FACTOR column of PPRRVU2026_Oct_nonQPP.csv"),
                                                                 (2026, "RVU26D October 2026", "qualifying_apm_participant_qp", qcf, "CONV FACTOR column of PPRRVU2026_Oct_QPP.csv")])
    _, text = zip_member_text(rvu, lambda x: x == "GPCI2026.csv")
    n["gpci"] = insert(con, "gpci", ((r[0].strip(), r[1].strip(), r[2].strip(), r[3].strip(), num(r[4]), num(r[5]), num(r[6]))
                                     for r in table(text, "Medicare Administrative Contractor") if r[0].strip().isdigit() and len(r[1].strip()) == 2))
    _, text = zip_member_text(rvu, lambda x: x == "26LOCCO.csv")
    out, state = [], ""
    for r in csv.reader(io.StringIO(text)):
        if len(r) >= 5 and r[0].strip().isdigit():
            state = r[2].strip() or state
            out.append((r[0].strip(), r[1].strip(), state, r[3].strip(), r[4].strip()))
    n["locality_counties"] = insert(con, "locality_counties", out)
    _, text = zip_member_text(rvu, lambda x: x == "OPPSCAP_Oct.csv")
    n["opps_cap"] = insert(con, "opps_cap", ((r[0].strip(), r[1].strip(), r[2].strip(), r[3].strip(), r[4].strip(), num(r[5]), num(r[6])) for r in table(text, "HCPCS")))

    # hospital outpatient rates. Amounts of $1,000 or more are quoted, so this needs a CSV parser.
    _, text = zip_member_text(path("opps_addendum_b"), lambda x: x.lower().endswith(".txt"))
    rows = list(csv.reader(io.StringIO(text, newline=""), delimiter="\t"))
    hi = next(i for i, r in enumerate(rows) if r and r[0] == "HCPCS Code")
    if [rows[hi][i].strip() for i in (4, 5, 7, 8, 9)] != ["Relative Weight", "Payment Rate", "Minimum Unadjusted Copayment", "IRA Coinsurance Percentage", "Adjusted Beneficiary Copayment"]:
        raise RuntimeError("Addendum B columns moved: %s" % rows[hi])
    pct = lambda v: num(v.replace("%", ""))
    n["opps_addendum_b"] = insert(con, "opps_addendum_b", ((r[0].strip(), r[2].strip(), r[3].strip() or None, num(r[4]), num(r[5]), num(r[6]), num(r[7]), pct(r[8]), num(r[9]))
                                                           for r in rows[hi + 1:] if r and r[0].strip()))

    # NCCI pairs
    n["ncci_ptp"] = 0
    for kind in ("practitioner", "hospital_outpatient"):
        for i in range(1, 5):
            with zipfile.ZipFile(path("ptp_%s_f%d" % (kind, i))) as z:
                name = next(x for x in z.namelist() if x.lower().endswith(".txt"))
                batch = []
                for j, line in enumerate(z.read(name).decode("latin-1").splitlines()):
                    p = line.split("\t")
                    if j < 6 or len(p) < 6 or not p[0].strip():
                        continue
                    eff, dele = p[3].strip(), p[4].strip()
                    batch.append((kind, p[0].strip(), p[1].strip(), int(p[2].strip() == "*"), iso(eff), None if dele == "*" else iso(dele), int(p[5]), int(eff <= "20261001" and (dele == "*" or dele >= "20261001"))))
                n["ncci_ptp"] += insert(con, "ncci_ptp", batch)

    # unit limits
    n["ncci_mue"] = 0
    for kind in ("practitioner", "outpatient_hospital", "dme_supplier"):
        _, text = zip_member_text(path("mue_" + kind), lambda x: x.lower().endswith(".csv"))
        n["ncci_mue"] += insert(con, "ncci_mue", ((kind, r[0].strip(), int(r[1]), int(r[2].strip()[0]), r[2].strip()[1:].strip()) for r in table(text, "HCPCS")))

    # Part B drug payment limits and package sizes
    _, text = zip_member_text(path("asp_payment_limit"), lambda x: "Payment Limit File" in x and x.endswith(".csv"))
    out = []
    for r in table(text, "HCPCS Code"):
        (pl, plm), (co, com) = scaled(r[3]), scaled(r[4])
        out.append((r[0].strip(), r[2].strip(), pl, plm, co, com, num(r[5]), num(r[6]), num(r[7]), num(r[8])))
    n["asp_payment_limit"] = insert(con, "asp_payment_limit", out)
    n["ndc_hcpcs"] = 0
    for lst in ("ASP", "AWP", "OPPS", "PrEP"):
        _, text = zip_member_text(path("ndc_hcpcs"), lambda x: x.endswith(".csv") and " %s NDC-HCPCS" % lst in x)
        n["ndc_hcpcs"] += insert(con, "ndc_hcpcs", ((lst, r[0].strip(), r[3].strip(), r[5].strip(), num(r[6]), num(r[7]), num(r[8]), num(r[9])) for r in table(text, "HCPCS Code" if lst in ("AWP", "PrEP") else "_2026_CODE")))

    with open(path("hospital_general_info"), encoding="utf-8-sig", newline="") as f:
        cols = ["Facility ID", "Facility Name", "Address", "City/Town", "State", "ZIP Code", "County/Parish", "Telephone Number", "Hospital Type", "Hospital Ownership", "Emergency Services", "Hospital overall rating"]
        n["hospitals"] = insert(con, "hospitals", (tuple(r[c].strip() for c in cols) + (int(r["Hospital Ownership"].strip().startswith("Voluntary non-profit")),) for r in csv.DictReader(f)))
    if v3db.UNPARSED:
        raise RuntimeError("%d cells could not be read as numbers, for example %r" % (len(v3db.UNPARSED), v3db.UNPARSED[:5]))
    n["sources"] = insert(con, "sources", ((k, s["dataset"], s["file"], s["sha256"], s["bytes"]) for k, s in sources.items()))
    insert(con, "build_info", [("valid_from", QUARTER[0]), ("valid_to", QUARTER[1]), ("licensing", "No CPT or HCPCS description, edit rationale or drug name is stored."),
                               ("ptp_active_rule", "active_2026q4 = 1 when effective_date <= 2026-10-01 and deletion_date is empty or >= 2026-10-01"),
                               ("nonprofit_rule", "is_nonprofit = 1 when Hospital Ownership begins with 'Voluntary non-profit'")])
    con.executescript(INDEXES)
    con.commit()
    split = {t: dict(con.execute("SELECT %s, COUNT(*) FROM %s GROUP BY 1" % (c, t))) for t, c in (("ncci_ptp", "edit_type"), ("ncci_mue", "mue_type"), ("ndc_hcpcs", "source_list"))}
    split["ncci_ptp_active_2026q4"] = dict(con.execute("SELECT edit_type, SUM(active_2026q4) FROM ncci_ptp GROUP BY 1"))
    con.close()
    os.replace(tmp, DB)
    with open(MANIFEST, "w") as f:
        json.dump(dict(artifact="data/cms_reference_2026q4.db", built_by="scripts/build_cms_db_2026q4.py", valid_from=QUARTER[0], valid_to=QUARTER[1], licensing="Descriptions, edit rationales and drug names are dropped at ingest.",
                       tables=n, breakdown=split, conversion_factors_2026=dict(standard_non_qp=cf, qualifying_apm_participant_qp=qcf), sources=sources), f, indent=1)
        f.write("\n")
    print(json.dumps(dict(tables=n, breakdown=split, bytes=os.path.getsize(DB)), indent=1))


if __name__ == "__main__":
    build()
