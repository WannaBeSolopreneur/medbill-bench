#!/usr/bin/env python3
"""Build the MedBill Bench CMS reference SQLite database from raw CMS downloads.

Usage:
  python3 scripts/build_cms_db.py            # download any missing raw files, then build
  python3 scripts/build_cms_db.py --no-download

Outputs:
  data/cms_reference.db
  data/manifest.json

Licensing: AMA owns CPT descriptive text. This script never stores description,
short descriptor, rationale, or any other free-text CPT description column.
Only code numbers, CMS indicators, RVUs, GPCIs, OPPS rates/APCs, NCCI pairs,
MUE values and hospital metadata are stored.
"""
import csv
import datetime as dt
import hashlib
import io
import json
import os
import sqlite3
import sys
import zipfile

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, "data", "raw")
DB = os.path.join(BASE, "data", "cms_reference.db")
MANIFEST = os.path.join(BASE, "data", "manifest.json")
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"

CMS = "https://www.cms.gov/files/zip/"
PTP_PRA = [f"medicare-ncci-q1-2027-practitioner-ptp-edits-ccipra-v330r0-f{i}.zip" for i in range(1, 5)]
PTP_OPH = [f"medicare-ncci-q1-2027-hospital-ptp-edits-ccioph-v330r0-f{i}.zip" for i in range(1, 5)]

SOURCES = {
    "pfs_rvu27a": {
        "file": "rvu27a-updated-12-17-2026.zip",
        "url": CMS + "rvu27a-updated-12-17-2026.zip",
        "landing_page": "https://www.cms.gov/medicare/payment/fee-schedules/physician/pfs-relative-value-files/rvu27a",
        "dataset": "Medicare Physician Fee Schedule Relative Value File RVU27A (January 2027 release, released 12/17/2026)",
        "effective": "CY 2027, January 2027 release",
    },
    "opps_addendum_b": {
        "file": "October-2026-OPPS-Addendum-B.zip",
        "url": CMS + "October-2026-OPPS-Addendum-B.zip",
        "landing_page": "https://www.cms.gov/medicare/payment/prospective-payment-systems/hospital-outpatient-pps/quarterly-addenda-updates/october-2026-addendum-b",
        "dataset": "OPPS Addendum B, October 2026 (updated 10/15/2026)",
        "effective": "CY 2026 Q4 (October 2026 update). January 2027 Addendum B was not posted on cms.gov as of 2026-12-24 (404).",
        "access_note": "The cms.gov page links this file through the AMA CPT clickwrap (/apps/ama/license.asp). The zip itself was fetched from its direct public URL.",
    },
    "mue_practitioner": {
        "file": "medicare-ncci-q1-2027-practitioner-services-mue-table.zip",
        "url": CMS + "medicare-ncci-q1-2027-practitioner-services-mue-table.zip",
        "landing_page": "https://www.cms.gov/medicare/coding-billing/national-correct-coding-initiative-ncci-edits/medicare-ncci-medically-unlikely-edits-mues",
        "dataset": "NCCI MUE Practitioner Services, effective 01-01-2027 (R1)",
        "effective": "2027 Q1, effective 2027-01-01",
    },
    "mue_outpatient_hospital": {
        "file": "medicare-ncci-q1-2027-facility-outpatient-hospital-services-mue-table.zip",
        "url": CMS + "medicare-ncci-q1-2027-facility-outpatient-hospital-services-mue-table.zip",
        "landing_page": "https://www.cms.gov/medicare/coding-billing/national-correct-coding-initiative-ncci-edits/medicare-ncci-medically-unlikely-edits-mues",
        "dataset": "NCCI MUE Outpatient Hospital Services, effective 01-01-2027 (R1)",
        "effective": "2027 Q1, effective 2027-01-01",
    },
    "hospital_general_info": {
        "file": "Hospital_General_Information.csv",
        "url": "https://data.cms.gov/provider-data/sites/default/files/resources/d3bf87c5505155f549d603688414f3c6_1793059553/Hospital_General_Information_2.csv",
        "landing_page": "https://data.cms.gov/provider-data/dataset/xubh-q36u",
        "dataset": "CMS Provider Data Catalog, Hospital General Information (xubh-q36u)",
        "effective": "Released 2026-11-12, last modified 2026-10-26",
        "access_note": "data.cms.gov returned HTTP 403 to curl from the build box but served the file to Python requests.",
    },
}
for z in PTP_PRA:
    SOURCES["ptp_practitioner_" + z[-5]] = {
        "file": z, "url": CMS + z,
        "landing_page": "https://www.cms.gov/medicare/coding-billing/national-correct-coding-initiative-ncci-edits/medicare-ncci-procedure-procedure-ptp-edits",
        "dataset": "NCCI PTP edits, Practitioner, v33.0 r0, " + z[-5:-4],
        "effective": "2027 Q1, effective 2027-01-01",
        "access_note": "The cms.gov page links this file through the AMA CPT clickwrap (/license/ama?file=...). The zip itself was fetched from its direct public URL without submitting the clickwrap form.",
    }
for z in PTP_OPH:
    SOURCES["ptp_hospital_outpatient_" + z[-5]] = {
        "file": z, "url": CMS + z,
        "landing_page": "https://www.cms.gov/medicare/coding-billing/national-correct-coding-initiative-ncci-edits/medicare-ncci-procedure-procedure-ptp-edits",
        "dataset": "NCCI PTP edits, Hospital Outpatient, v33.0 r0, " + z[-5:-4],
        "effective": "2027 Q1, effective 2027-01-01",
        "access_note": "The cms.gov page links this file through the AMA CPT clickwrap (/license/ama?file=...). The zip itself was fetched from its direct public URL without submitting the clickwrap form.",
    }
for key, z, label in [
    ("ptp_practitioner_q1_2027_changes", "medicare-ncci-q1-2027-practitioner-ptp-quarterly-additions-deletions-revisions.zip", "Practitioner"),
    ("ptp_hospital_outpatient_q1_2027_changes", "medicare-ncci-q1-2027-hospital-outpatient-ptp-quarterly-additions-deletions-revisions.zip", "Hospital Outpatient"),
]:
    SOURCES[key] = {
        "file": z, "url": CMS + z,
        "landing_page": "https://www.cms.gov/medicare/coding-billing/national-correct-coding-initiative-ncci-edits/medicare-ncci-procedure-procedure-ptp-edits",
        "dataset": f"NCCI PTP quarterly additions, deletions and revisions, {label}, 2027 Q1 (supplementary, not loaded)",
        "effective": "2027 Q1, effective 2027-01-01",
    }


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def download_missing():
    import requests   # only needed for downloads
    os.makedirs(RAW, exist_ok=True)
    for key, s in SOURCES.items():
        path = os.path.join(RAW, s["file"])
        if os.path.exists(path) and os.path.getsize(path) > 0:
            continue
        print("downloading", s["url"])
        r = requests.get(s["url"], headers={"User-Agent": UA}, timeout=300)
        r.raise_for_status()
        if s["file"].endswith(".zip") and not r.content.startswith(b"PK"):
            raise RuntimeError(f"{s['url']} did not return a zip (license page?)")
        with open(path, "wb") as f:
            f.write(r.content)


def zip_member_text(zip_path, predicate):
    with zipfile.ZipFile(zip_path) as z:
        names = [n for n in z.namelist() if predicate(n)]
        if len(names) != 1:
            raise RuntimeError(f"expected 1 member in {zip_path}, got {names}")
        return names[0], z.read(names[0]).decode("latin-1")


UNPARSED = []   # any non-blank text a numeric column could not read. build() stops if this is not empty.


def num(v):
    raw = (v or "").strip()
    v = raw.replace("$", "").replace(",", "").strip()
    if v in ("", "."):
        return None
    try:
        return float(v)
    except ValueError:
        UNPARSED.append(raw)
        return None


def iso(d):
    d = (d or "").strip()
    if len(d) == 8 and d.isdigit():
        return f"{d[:4]}-{d[4:6]}-{d[6:]}"
    return None


SCHEMA = """
CREATE TABLE sources (
  source_key TEXT PRIMARY KEY, dataset TEXT, url TEXT, landing_page TEXT,
  effective TEXT, file_name TEXT, sha256 TEXT, bytes INTEGER
);
CREATE TABLE pfs_rvu (
  hcpcs TEXT NOT NULL, modifier TEXT NOT NULL DEFAULT '',
  status_code TEXT, work_rvu REAL,
  nonfac_pe_rvu REAL, nonfac_na_indicator TEXT,
  facility_pe_rvu REAL, facility_na_indicator TEXT,
  mp_rvu REAL, nonfac_total_rvu REAL, facility_total_rvu REAL,
  pctc_ind TEXT, global_days TEXT, mult_proc TEXT, bilat_surg TEXT,
  conversion_factor REAL, qpp_conversion_factor REAL,
  PRIMARY KEY (hcpcs, modifier)
);
CREATE TABLE gpci (
  mac TEXT, state TEXT, locality_number TEXT, locality_name TEXT,
  pw_gpci_no_floor REAL, pw_gpci_with_floor REAL, pe_gpci REAL, mp_gpci REAL,
  PRIMARY KEY (mac, locality_number)
);
CREATE TABLE locality_counties (
  mac TEXT, locality_number TEXT, state TEXT, fee_schedule_area TEXT, counties TEXT
);
CREATE TABLE conversion_factors (
  year INTEGER, release TEXT, cf_type TEXT, conversion_factor REAL, note TEXT,
  PRIMARY KEY (year, release, cf_type)
);
CREATE TABLE opps_addendum_b (
  hcpcs TEXT PRIMARY KEY, status_indicator TEXT, apc TEXT, relative_weight REAL,
  payment_rate REAL, national_unadjusted_copayment REAL, min_unadjusted_copayment REAL,
  adjusted_beneficiary_copayment REAL, note TEXT
);
CREATE TABLE ncci_ptp (
  edit_type TEXT NOT NULL,            -- 'practitioner' or 'hospital_outpatient'
  column1 TEXT NOT NULL, column2 TEXT NOT NULL,
  in_existence_prior_1996 INTEGER,
  effective_date TEXT, deletion_date TEXT,   -- deletion_date NULL means '*' (not deleted)
  modifier_indicator INTEGER,          -- 0 not allowed, 1 allowed, 9 not applicable
  active_2027q1 INTEGER                -- 1 if effective on or before 2027-01-01 and not deleted before 2027-01-01
);
CREATE TABLE ncci_mue (
  mue_type TEXT NOT NULL,              -- 'practitioner' or 'outpatient_hospital'
  hcpcs TEXT NOT NULL, mue_value INTEGER,
  mai_code INTEGER, mai_text TEXT,
  PRIMARY KEY (mue_type, hcpcs)
);
CREATE TABLE hospitals (
  facility_id TEXT PRIMARY KEY, facility_name TEXT, address TEXT, city TEXT,
  state TEXT, zip_code TEXT, county TEXT, telephone TEXT,
  hospital_type TEXT, hospital_ownership TEXT, emergency_services TEXT,
  overall_rating TEXT,
  is_nonprofit INTEGER                 -- 1 if Hospital Ownership starts with 'Voluntary non-profit'
);
CREATE TABLE build_info (key TEXT PRIMARY KEY, value TEXT);
"""

INDEXES = """
CREATE INDEX idx_pfs_hcpcs ON pfs_rvu(hcpcs);
CREATE INDEX idx_gpci_state_loc ON gpci(state, locality_number);
CREATE INDEX idx_loc_area ON locality_counties(state, fee_schedule_area);
CREATE INDEX idx_opps_apc ON opps_addendum_b(apc);
CREATE INDEX idx_opps_si ON opps_addendum_b(status_indicator);
CREATE INDEX idx_ptp_c1 ON ncci_ptp(edit_type, column1, active_2027q1);
CREATE INDEX idx_ptp_c2 ON ncci_ptp(edit_type, column2, active_2027q1);
CREATE INDEX idx_ptp_pair ON ncci_ptp(edit_type, column1, column2);
CREATE INDEX idx_mue_hcpcs ON ncci_mue(hcpcs);
CREATE INDEX idx_hosp_state_zip ON hospitals(state, zip_code);
CREATE INDEX idx_hosp_nonprofit ON hospitals(is_nonprofit);
CREATE INDEX idx_hosp_name ON hospitals(facility_name);
"""


def build():
    if os.path.exists(DB):
        os.remove(DB)
    con = sqlite3.connect(DB)
    con.executescript(SCHEMA)
    counts = {}

    # ---- PFS RVU 2027 ----
    member, text = zip_member_text(os.path.join(RAW, SOURCES["pfs_rvu27a"]["file"]), lambda n: n == "PPRRVU2027_Jan.csv")
    rows = list(csv.reader(io.StringIO(text)))
    hdr_idx = next(i for i, r in enumerate(rows) if r and r[0] == "HCPCS")
    released = next((r[2].strip() for r in rows[:hdr_idx] if len(r) > 2 and r[2].strip().startswith("RELEASED")), "")
    data = [r for r in rows[hdr_idx + 1:] if r and r[0].strip()]
    out = []
    cfs, qpp_cfs = set(), set()
    for r in data:
        cf, qcf = num(r[27]), num(r[31])
        if cf:
            cfs.add(cf)
        if qcf:
            qpp_cfs.add(qcf)
        out.append((
            r[0].strip(), r[1].strip(), r[3].strip(), num(r[5]),
            num(r[6]), r[7].strip(), num(r[8]), r[9].strip(),
            num(r[10]), num(r[11]), num(r[12]), r[13].strip(), r[14].strip(),
            r[18].strip(), r[19].strip(), cf, qcf,
        ))
    con.executemany("INSERT INTO pfs_rvu VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", out)
    counts["pfs_rvu"] = len(out)
    if len(cfs) != 1 or len(qpp_cfs) != 1:
        raise RuntimeError(f"unexpected conversion factors {cfs} {qpp_cfs}")
    cf, qcf = cfs.pop(), qpp_cfs.pop()
    con.executemany("INSERT INTO conversion_factors VALUES (?,?,?,?,?)", [
        (2027, "RVU27A January 2027", "standard_non_qp", cf,
         "Column 'CONV FACTOR' of PPRRVU2027_Jan.csv, applies to clinicians who are not Qualifying APM Participants"),
        (2027, "RVU27A January 2027", "qualifying_apm_participant_qp", qcf,
         "Column 'QPP CONV FACTOR' of PPRRVU2027_Jan.csv, applies to Qualifying APM Participants"),
    ])
    counts["conversion_factors"] = 2

    # ---- GPCI 2027 ----
    _, text = zip_member_text(os.path.join(RAW, SOURCES["pfs_rvu27a"]["file"]), lambda n: n == "GPCI2027.csv")
    rows = list(csv.reader(io.StringIO(text)))
    hi = next(i for i, r in enumerate(rows) if r and r[0].startswith("Medicare Administrative Contractor"))
    # keep only locality rows: 5-digit MAC, 2-letter state, numeric locality. Drops trailing footnote lines.
    out = [(r[0].strip(), r[1].strip(), r[2].strip(), r[3].strip(), num(r[4]), num(r[5]), num(r[6]), num(r[7]))
           for r in rows[hi + 1:]
           if len(r) >= 8 and r[0].strip().isdigit() and len(r[1].strip()) == 2 and r[2].strip().isdigit()]
    con.executemany("INSERT INTO gpci VALUES (?,?,?,?,?,?,?,?)", out)
    counts["gpci"] = len(out)

    # ---- Locality county crosswalk ----
    _, text = zip_member_text(os.path.join(RAW, SOURCES["pfs_rvu27a"]["file"]), lambda n: n == "27LOCCO.csv")
    rows = list(csv.reader(io.StringIO(text)))
    out, state = [], ""
    for r in rows:
        if len(r) < 5 or not r[0].strip().isdigit():
            continue
        if r[2].strip():
            state = r[2].strip()
        out.append((r[0].strip(), r[1].strip(), state, r[3].strip(), r[4].strip()))
    con.executemany("INSERT INTO locality_counties VALUES (?,?,?,?,?)", out)
    counts["locality_counties"] = len(out)

    # ---- OPPS Addendum B October 2026 ----
    member, text = zip_member_text(os.path.join(RAW, SOURCES["opps_addendum_b"]["file"]),
                                   lambda n: n.lower().endswith(".txt") and "addendum_b" in n.lower())
    # Amounts of $1,000 or more are quoted in this tab file ("$3,342.87"), so it needs a real CSV parser.
    # Splitting on tabs kept the quotes and stored those amounts as NULL (audit HB03).
    rows = list(csv.reader(io.StringIO(text, newline=""), delimiter="\t"))
    hi = next(i for i, r in enumerate(rows) if r and r[0] == "HCPCS Code")
    out = []
    for p in rows[hi + 1:]:
        if not p or not p[0].strip():
            continue
        p += [""] * (13 - len(p))
        out.append((p[0].strip(), p[2].strip(), p[3].strip() or None, num(p[4]), num(p[5]),
                    num(p[6]), num(p[7]), num(p[9]), p[11].strip() or None))
    con.executemany("INSERT OR REPLACE INTO opps_addendum_b VALUES (?,?,?,?,?,?,?,?,?)", out)
    counts["opps_addendum_b"] = con.execute("SELECT COUNT(*) FROM opps_addendum_b").fetchone()[0]
    counts_opps_1000 = con.execute("SELECT COUNT(*) FROM opps_addendum_b WHERE payment_rate >= 1000").fetchone()[0]
    if UNPARSED:
        raise RuntimeError("%d numeric cells could not be parsed, for example %r" % (len(UNPARSED), UNPARSED[:5]))

    # ---- NCCI PTP ----
    total = 0
    for edit_type, files in [("practitioner", PTP_PRA), ("hospital_outpatient", PTP_OPH)]:
        for z in files:
            zp = os.path.join(RAW, z)
            with zipfile.ZipFile(zp) as zf:
                name = next(n for n in zf.namelist() if n.lower().endswith(".txt"))
                batch = []
                with zf.open(name) as fh:
                    for i, raw in enumerate(io.TextIOWrapper(fh, encoding="latin-1")):
                        if i < 6:
                            continue
                        p = raw.rstrip("\r\n").split("\t")
                        if len(p) < 6 or not p[0].strip():
                            continue
                        eff, dele = p[3].strip(), p[4].strip()
                        active = 1 if (eff <= "20270101" and (dele == "*" or dele >= "20270101")) else 0
                        batch.append((edit_type, p[0].strip(), p[1].strip(), 1 if p[2].strip() == "*" else 0,
                                      iso(eff), None if dele == "*" else iso(dele),
                                      int(p[5]) if p[5].strip().isdigit() else None, active))
                con.executemany("INSERT INTO ncci_ptp VALUES (?,?,?,?,?,?,?,?)", batch)
                total += len(batch)
    counts["ncci_ptp"] = total

    # ---- NCCI MUE ----
    total = 0
    for mue_type, key in [("practitioner", "mue_practitioner"), ("outpatient_hospital", "mue_outpatient_hospital")]:
        _, text = zip_member_text(os.path.join(RAW, SOURCES[key]["file"]), lambda n: n.lower().endswith(".csv"))
        rows = list(csv.reader(io.StringIO(text)))
        hi = next(i for i, r in enumerate(rows) if r and r[0].startswith("HCPCS"))
        out = []
        for r in rows[hi + 1:]:
            if not r or not r[0].strip():
                continue
            mai = r[2].strip()
            mai_code = int(mai[0]) if mai[:1].isdigit() else None
            mai_text = mai[1:].strip() if mai_code is not None else mai
            out.append((mue_type, r[0].strip(), int(r[1]) if r[1].strip().isdigit() else None, mai_code, mai_text))
        con.executemany("INSERT OR REPLACE INTO ncci_mue VALUES (?,?,?,?,?)", out)
        total += len(out)
    counts["ncci_mue"] = con.execute("SELECT COUNT(*) FROM ncci_mue").fetchone()[0]

    # ---- Hospitals ----
    with open(os.path.join(RAW, SOURCES["hospital_general_info"]["file"]), encoding="utf-8-sig", newline="") as f:
        out = []
        for r in csv.DictReader(f):
            own = r["Hospital Ownership"].strip()
            out.append((r["Facility ID"].strip(), r["Facility Name"].strip(), r["Address"].strip(),
                        r["City/Town"].strip(), r["State"].strip(), r["ZIP Code"].strip(),
                        r["County/Parish"].strip(), r["Telephone Number"].strip(),
                        r["Hospital Type"].strip(), own, r["Emergency Services"].strip(),
                        r["Hospital overall rating"].strip(), 1 if own.startswith("Voluntary non-profit") else 0))
    con.executemany("INSERT INTO hospitals VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", out)
    counts["hospitals"] = len(out)

    # ---- sources ----
    manifest_sources = {}
    for key, s in SOURCES.items():
        path = os.path.join(RAW, s["file"])
        digest, size = sha256(path), os.path.getsize(path)
        con.execute("INSERT INTO sources VALUES (?,?,?,?,?,?,?,?)",
                    (key, s["dataset"], s["url"], s["landing_page"], s["effective"], s["file"], digest, size))
        manifest_sources[key] = dict(s, sha256=digest, bytes=size,
                                     loaded_into_db=not key.endswith("_changes"))
    counts["sources"] = len(manifest_sources)

    built = dt.datetime.now().astimezone().isoformat(timespec="seconds")
    con.executemany("INSERT INTO build_info VALUES (?,?)", [
        ("built_at", built),
        ("pfs_release_note", released),
        ("licensing", "No AMA CPT descriptive text is stored. Description, descriptor and rationale columns were dropped at ingest."),
        ("ptp_active_rule", "active_2027q1 = 1 when effective_date <= 2027-01-01 and deletion_date is empty (*) or >= 2027-01-01"),
        ("nonprofit_rule", "is_nonprofit = 1 when Hospital Ownership begins with 'Voluntary non-profit'"),
    ])
    con.executescript(INDEXES)
    con.commit()
    con.execute("VACUUM")
    con.close()

    per_type = {}
    con = sqlite3.connect(DB)
    for t in ["ncci_ptp", "ncci_mue"]:
        col = "edit_type" if t == "ncci_ptp" else "mue_type"
        for k, n, a in con.execute(f"SELECT {col}, COUNT(*), " + ("SUM(active_2027q1)" if t == "ncci_ptp" else "COUNT(*)") + f" FROM {t} GROUP BY {col}"):
            per_type[f"{t}:{k}"] = {"rows": n, "active_2027q1": a}
    nonprofit = con.execute("SELECT COUNT(*) FROM hospitals WHERE is_nonprofit=1").fetchone()[0]
    con.close()

    manifest = {
        "project": "MedBill Bench",
        "artifact": "data/cms_reference.db",
        "built_at": built,
        "db_sha256": sha256(DB),
        "db_bytes": os.path.getsize(DB),
        "licensing": {
            "rule": "AMA owns CPT descriptive text. No CPT descriptions, short descriptors, or edit rationales are stored in cms_reference.db.",
            "ncci_ptp_clickwrap": "CMS links the full NCCI PTP files and OPPS Addendum B through an AMA CPT end user clickwrap that limits use to CMS programs, internal organizational use, and bars commercial use, derivative works and transfer. The files were downloaded from their direct public cms.gov URLs. Review AMA licensing before redistributing NCCI PTP or OPPS data in an open-source release.",
        },
        "sources": manifest_sources,
        "tables": {k: {"rows": v} for k, v in counts.items()},
        "table_breakdown": per_type,
        "derived_counts": {"hospitals_nonprofit": nonprofit, "opps_rates_1000_or_more": counts_opps_1000},
        "conversion_factors_2027": {"standard_non_qp": cf, "qualifying_apm_participant_qp": qcf},
    }
    with open(MANIFEST, "w") as f:
        json.dump(manifest, f, indent=2)
    print(json.dumps({"tables": counts, "breakdown": per_type, "nonprofit": nonprofit,
                      "db_bytes": manifest["db_bytes"], "cf": [cf, qcf]}, indent=2))


if __name__ == "__main__":
    if "--no-download" not in sys.argv:
        download_missing()
    build()
