"""Every rate, limit and rule number used by the v4 answer key, with the file it came from. verify() re-reads the files.

Files under data/raw/ and the Q4 database are local downloads and are not in git. When one is missing, verify() says so
and the check is listed as skipped, not passed.
"""
import glob
import html
import os
import re
import sqlite3

BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DB = os.path.join(BASE, "data", "cms_reference_2026q4.db")
CFR = "data/raw_v3fix/"
PACK = "data/raw/knowledge_packs/"

FPL_2026_THREE = 27320_000        # mills
GFE_DISPUTE_MILLS = 400_000
CREDIT_WAIT_DAYS, CREDIT_NOTICE_DAYS = 120, 30
CONSENT_HOURS = 72
WINDOW_DAYS = 3
# hospitals.hospital_ownership values with is_nonprofit = 1 in the Q4 2026 database (CMS Hospital General Information)
NONPROFIT_OWNERSHIP = {"Voluntary non-profit - Church", "Voluntary non-profit - Other", "Voluntary non-profit - Private"}
TAX_EXEMPT, PILOT_NONPROFIT = "501(c)(3) tax-exempt", "Nonprofit, tax-exempt"
SCREENING_CODES, SCREENING_AGES = {"77067"}, (40, 74)
UNITS_PER_PACKAGE = {"55513-0710-01": 60, "55513-0730-01": 120}
J0897_LIMIT_MILLS, J0897_COINS, J0897_MUE = 29856, 17885, 120   # limit in thousandths of a dollar, coinsurance in thousandths of a percent
CT_RATE_MILLS, CT_COPAY_MILLS = 356430, 71290

# pair: [(what it supports, citation, file, wording that must be in the file)]
RULES = {
    "V01": [("Emergency cost sharing counts toward the in-network deductible", "45 CFR 149.110(b)(3)(v)", CFR + "ecfr_45_149.110/section-149.110.xml", "with respect to the emergency services toward any in-network deductible or in-network out-of-pocket maximums")],
    "V02": [("$400 threshold", "45 CFR 149.620(a)(2)(ii)", CFR + "ecfr_45_149.620/section-149.620.xml", "at least $400 more than the total amount of expected charges listed on the good faith estimate for the provider or facility"),
            ("A replacement provider is measured against the original estimate unless it gave its own", "45 CFR 149.620(b)(2)", CFR + "ecfr_45_149.620/section-149.620.xml", "in the good faith estimate for the original co-provider or co-facility. If the replacement provider or facility provides the uninsured (or self-pay) individual with a new good faith estimate"),
            ("A new estimate is due 1 business day before the service", "45 CFR 149.610(b)(1)(vii), (b)(2)", CFR + "ecfr_45_149.610/section-149.610.xml", "no later than 1 business day before the items or services are scheduled to be furnished"),
            ("Business days leave out weekends and federal holidays", "5 U.S.C. 6103(a)-(b), dates worked out in medbill_bench/v4/holidays.py", None, None)],
    "V03": [("The limit applies to the patient's own share after insurance", "26 CFR 1.501(r)-5(b)(2)", CFR + "ecfr_26_1.501r-5/section-1.501r-5.xml", "even if the total amount paid by the FAP-eligible individual and his or her health insurer together exceeds AGB")],
    "V04": [("The rule binds 501(c)(3) organizations that operate a hospital", "26 CFR 1.501(r)-1(b)(18)", CFR + "ecfr_26_1.501r-1/section-1.501r-1.xml", "Hospital organization means an organization recognized (or seeking to be recognized) as described in section 501(c)(3) that operates one or more hospital facilities"),
            ("Reporting to credit agencies is an extraordinary collection action", "26 CFR 1.501(r)-6(b)(1)(ii)", CFR + "ecfr_26_1.501r-6/section-1.501r-6.xml", "Reporting adverse information about the individual to consumer credit reporting agencies"),
            ("120 days from the first bill", "26 CFR 1.501(r)-6(c)(3)(i)", CFR + "ecfr_26_1.501r-6/section-1.501r-6.xml", "for at least 120 days from the date the hospital facility provides the first post-discharge billing statement for the care"),
            ("30 days of written notice", "26 CFR 1.501(r)-6(c)(4)(i)", CFR + "ecfr_26_1.501r-6/section-1.501r-6.xml", "at least 30 days before first initiating one or more ECA(s)"),
            ("Combined bills use the newest bill", "26 CFR 1.501(r)-6(c)(4)(ii)", CFR + "ecfr_26_1.501r-6/section-1.501r-6.xml", "until 120 days after it provided the first post-discharge billing statement for the most rec")],
    "V05": [("No cost sharing for listed preventive care; out-of-network care is exempt when the network has a provider", "45 CFR 147.130(a)(1), (a)(3)(i)-(ii)", PACK + "02_aca_preventive/ecfr_45_147.130.xml", "does not have in its network a provider who can provide an item or service described in paragraph (a)(1)"),
            ("Screening at least every two years, starting between 40 and 50", "HRSA women's preventive services guidelines", PACK + "02_aca_preventive/hrsa_womens_preventive_services_guidelines.html", "Screening mammography should occur at least biennially and as frequently as annually"),
            ("Breast cancer screening every two years, ages 40 to 74, grade B", "USPSTF A and B list (April 2024)", PACK + "02_aca_preventive/uspstf_a_and_b_recommendations.csv", "biennial screening mammography for women aged 40 to 74 years")],
    "V06": [("The plan's corrected claim sets the share. The refund follows from the payment record", "Paper trail in the case, no outside rate", None, None)],
    "V07": [("Notice at least 72 hours ahead when booked at least 72 hours ahead", "45 CFR 149.420(c)(1)(iii)(A)", CFR + "ecfr_45_149.420/section-149.420.xml", "Not later than 72 hours prior to the date on which the individual is furnished such items or services"),
            ("The form records when the notice was received", "45 CFR 149.420(e)(3)", CFR + "ecfr_45_149.420/section-149.420.xml", "Documents the time and date on which the participant, beneficiary, or enrollee received the written notice")],
    "V08": [("2026 poverty guideline for three people, $27,320", "Federal Register document 2026-00755", CFR + "fpl_fr_2026_00755/2026-00755.htm", "3........................................................... 27,320")],
    "V09": [("Payment limit $29.856 and coinsurance 17.885% per unit; 60 and 120 units per package; unit limit 120", "CMS October 2026 Part B limits, NDC crosswalk and Q4 unit limits", "data/cms_reference_2026q4.db", None)],
    "V10": [("Only the admitting hospital, or an entity it wholly owns or operates", "Medicare Claims Processing Manual, chapter 3, section 40.3.B", PACK + "01_claims_manuals/clm104c03.txt", "by the admitting hospital, or by an entity wholly owned or wholly operated by the admitting hospital (or by another entity under arrangements with the admitting hospital), within 3 days prior to and including the date of the beneficiary's admission"),
            ("Tests within 3 days before admission are part of the inpatient stay", "Medicare Claims Processing Manual, chapter 3, section 40.3.B", PACK + "01_claims_manuals/clm104c03.txt", "if a patient is admitted on a Wednesday, outpatient services provided by the hospital on Sunday, Monday, Tuesday, or Wednesday are included in the inpatient Part A payment"),
            ("74177 rate $356.43 and copay $71.29", "CMS October 2026 OPPS Addendum B", "data/cms_reference_2026q4.db", None)],
}
# National amount before local adjustment, also used on the V09 notice: 0.46 x 33.4009 = 15.36
SHOT_RVU, SHOT_CF = 0.46, 33.4009


def plain(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        s = f.read()
    if not path.endswith((".txt", ".csv")):
        s = html.unescape(re.sub(r"<[^>]+>", " ", s))
    return re.sub(r"\s+", " ", s)


def sources_for(pair):
    return [{"supports": a, "citation": b, "file": c} for a, b, c, _ in RULES[pair]]


def verify():
    """[(name, "ok" | "FAIL" | "skipped", detail)]"""
    out, cache = [], {}
    for pair, rows in RULES.items():
        for what, cite, path, words in rows:
            if not words:
                continue
            full = os.path.join(BASE, path)
            if not os.path.exists(full):
                out.append(("%s %s" % (pair, cite), "skipped", path + " is not on this machine"))
                continue
            text = cache.setdefault(full, plain(full))
            out.append(("%s %s" % (pair, cite), "ok" if words in text else "FAIL", path))
    if not os.path.exists(DB):
        out.append(("V09, V10 rates", "skipped", "run scripts/build_cms_db_2026q4.py first"))
        return out
    con = sqlite3.connect("file:%s?mode=ro" % DB, uri=True)
    one = lambda q: con.execute(q).fetchone()
    pk = {n: int(u) for n, u in con.execute("SELECT ndc, billunits_per_pkg FROM ndc_hcpcs WHERE hcpcs='J0897'")}
    checks = [
        ("V04 nonprofit ownership values", {o for (o,) in con.execute("SELECT DISTINCT hospital_ownership FROM hospitals WHERE is_nonprofit=1")}, NONPROFIT_OWNERSHIP),
        ("V09 J0897 limit and coinsurance", one("SELECT CAST(ROUND(payment_limit*1000) AS INT), coinsurance_pct_thousandths FROM asp_payment_limit WHERE hcpcs='J0897'"), (J0897_LIMIT_MILLS, J0897_COINS)),
        ("V09 units per package", {n: pk.get(n) for n in UNITS_PER_PACKAGE}, UNITS_PER_PACKAGE),
        ("V09 J0897 unit limit, practitioner", one("SELECT mue_value FROM ncci_mue WHERE hcpcs='J0897' AND mue_type LIKE 'practitioner%'")[0], J0897_MUE),
        ("V09 96372 value and factor", one("SELECT nonfac_total_rvu, conversion_factor FROM pfs_rvu WHERE hcpcs='96372' AND modifier=''"), (SHOT_RVU, SHOT_CF)),
        ("V10 74177 rate and copay", one("SELECT CAST(ROUND(payment_rate*1000) AS INT), CAST(ROUND(min_unadjusted_copayment*1000) AS INT) FROM opps_addendum_b WHERE hcpcs='74177'"), (CT_RATE_MILLS, CT_COPAY_MILLS)),
    ]
    for name, got, want in checks:
        out.append((name, "ok" if got == want else "FAIL", "%s, database %s" % (want, got)))
    return out


def real_hospital_names():
    if not os.path.exists(DB):
        return None
    con = sqlite3.connect("file:%s?mode=ro" % DB, uri=True)
    return {re.sub(r"[^a-z0-9]+", " ", n.lower()).strip() for (n,) in con.execute("SELECT facility_name FROM hospitals")}
