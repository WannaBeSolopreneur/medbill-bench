#!/usr/bin/env python3
"""Build data/v3fix_reference.json from the official pages saved in data/raw_v3fix/.

Holds what the fixed v3 tools need and data/cms_reference.db does not have:
  * 2026 HHS poverty guidelines for the 48 states + DC, Alaska and Hawaii (Federal Register 2026-00755)
  * the X12 claim adjustment group codes, reason codes (CARC) and remark codes (RARC)
  * the OPPS status letters that exist in CY 2026 (CMS Addendum D1). Only the letters are kept.
  * county names per state (Census 2020), used only to tell a real county from a typo
Also writes data/raw_v3fix/SOURCES.json with the URL, size and sha256 of every saved page.

Usage: python3 -I scripts/build_v3fix_reference.py     (no network access, reads saved files only)
"""
import csv
import hashlib
import html
import json
import os
import re

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, "data", "raw_v3fix")
OUT = os.path.join(BASE, "data", "v3fix_reference.json")
FETCHED = "2026-12-24"
ECFR = "https://www.ecfr.gov/api/versioner/v1/full/2026-12-01/title-%s.xml?part=%s&section=%s"

URLS = {
    "fpl_fr_2026_00755/2026-00755.htm": "https://www.govinfo.gov/content/pkg/FR-2026-01-15/html/2026-00755.htm",
    "fpl_aspe/poverty-guidelines.html": "https://aspe.hhs.gov/topics/poverty-economic-mobility/poverty-guidelines",
    "x12_carc/claim-adjustment-reason-codes.html": "https://x12.org/codes/claim-adjustment-reason-codes",
    "x12_rarc/remittance-advice-remark-codes.html": "https://x12.org/codes/remittance-advice-remark-codes",
    "x12_group/claim-adjustment-group-codes.html": "https://x12.org/codes/claim-adjustment-group-codes",
    "cms_nosurprises_help/help.html": "https://www.cms.gov/initiatives/your-patient-rights/medical-bill-rights",
    "cms_nosurprises_help2/dispute-bill.html": "https://www.cms.gov/initiatives/your-patient-rights/medical-bill-rights/get-help/submit-complaint",
    "cms_opps_addenda_2026/2026-NFRM-Addendum-D1.csv": "https://www.cms.gov/files/zip/2026-nfrm-opps-addenda.zip (member: Addendum D1 csv; the rest of the zip was not kept because it holds AMA descriptors)",
    "cms_manual_ch4/clm104c04.pdf": "https://www.cms.gov/regulations-and-guidance/guidance/manuals/downloads/clm104c04.pdf",
    "census_counties/national_county2020.txt": "https://www2.census.gov/geo/docs/reference/codes2020/national_county2020.txt",
}
for s in ("149.30", "149.110", "149.120", "149.130", "149.410", "149.420", "149.440", "149.610", "149.620"):
    URLS["ecfr_45_%s/section-%s.xml" % (s, s)] = ECFR % ("45", "149", s)
for s in ("164.501", "164.524"):
    URLS["ecfr_45_%s/section-%s.xml" % (s, s)] = ECFR % ("45", "164", s)
for s in "1456":
    URLS["ecfr_26_1.501r-%s/section-1.501r-%s.xml" % (s, s)] = ECFR % ("26", "1", "1.501(r)-" + s)


def read(rel, enc="utf-8"):
    with open(os.path.join(RAW, rel), encoding=enc, errors="replace") as f:
        return f.read()


def clean(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", s))).strip()


def fpl():
    text, out = clean(read("fpl_fr_2026_00755/2026-00755.htm").replace("\n", " \n ")), {}
    marks = [("48_states_dc", "2026 Poverty Guidelines for the 48 Contiguous"), ("AK", "2026 Poverty Guidelines for Alaska"), ("HI", "2026 Poverty Guidelines for Hawaii")]
    for key, mark in marks:
        part = text[text.index(mark):][:1400]
        rows = [(int(n), int(v.replace(",", ""))) for n, v in re.findall(r"\b([1-8])\.{5,}\s*\$?([0-9,]+)", part)][:8]
        add = int(re.search(r"add \$([0-9,]+) for each additional", part).group(1).replace(",", ""))
        assert [n for n, _ in rows] == list(range(1, 9)) and all(b[1] - a[1] == add for a, b in zip(rows, rows[1:])), key
        out[key] = dict(by_size={str(n): v for n, v in rows}, each_additional=add)
    return out


def x12(rel):
    out = {}
    for status, code, body in re.findall(r'<tr class="prod-set ([a-z]+)[^"]*"><td class="code">([^<]+)</td><td class="description">(.*?)</td></tr>', read(rel), re.S):
        text, _, dates = body.partition('<span class="dates">')
        stop = re.search(r"Stop: ([0-9/]+)", dates)
        out[code.strip()] = dict(text=clean(text), status=status, **({"stop": stop.group(1)} if stop else {}))
    return out


def status_letters():
    rows = csv.reader(read("cms_opps_addenda_2026/2026-NFRM-Addendum-D1.csv", "latin-1").splitlines())
    return [r[0].strip() for r in rows if r and re.fullmatch(r"[A-Z][0-9]?", r[0].strip())]


def counties():
    out = {}
    for r in csv.DictReader(read("census_counties/national_county2020.txt").splitlines(), delimiter="|"):
        out.setdefault(r["STATE"], []).append(r["COUNTYNAME"])
    return out


def main():
    ref = dict(fetched_on=FETCHED, fpl_2026=fpl(), group_codes=x12("x12_group/claim-adjustment-group-codes.html"),
               carc=x12("x12_carc/claim-adjustment-reason-codes.html"), rarc=x12("x12_rarc/remittance-advice-remark-codes.html"),
               opps_status_letters=status_letters(), counties=counties(),
               sources={k: URLS[v] for k, v in dict(fpl="fpl_fr_2026_00755/2026-00755.htm", group="x12_group/claim-adjustment-group-codes.html", carc="x12_carc/claim-adjustment-reason-codes.html",
                                                    rarc="x12_rarc/remittance-advice-remark-codes.html", opps_status="cms_opps_addenda_2026/2026-NFRM-Addendum-D1.csv",
                                                    counties="census_counties/national_county2020.txt").items()})
    with open(OUT, "w") as f:
        json.dump(ref, f, indent=1)
    src = {}
    for rel, url in sorted(URLS.items()):
        with open(os.path.join(RAW, rel), "rb") as f:
            b = f.read()
        src[rel] = dict(url=url, fetched_on=FETCHED, bytes=len(b), sha256=hashlib.sha256(b).hexdigest())
    saved = {os.path.relpath(os.path.join(d, f), RAW) for d, _, fs in os.walk(RAW) for f in fs} - {"SOURCES.json"}
    assert saved == set(src), saved ^ set(src)
    with open(os.path.join(RAW, "SOURCES.json"), "w") as f:
        json.dump(src, f, indent=1)
    print("groups %d, CARC %d, RARC %d, status letters %d, states with counties %d, sources %d" % (
        len(ref["group_codes"]), len(ref["carc"]), len(ref["rarc"]), len(ref["opps_status_letters"]), len(ref["counties"]), len(src)))
    print(json.dumps(ref["fpl_2026"]))


if __name__ == "__main__":
    main()
