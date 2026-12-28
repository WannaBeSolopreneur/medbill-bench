"""Every rate, limit and rule number used by the v4 answer key, with the file it came from. verify() re-reads the files.

Files under data/raw/ and the Q4 database are local downloads and are not in git. When one is missing, verify() says so
and the check is listed as skipped, not passed.
"""
import glob
import html
import os
import re
import sqlite3
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DB = os.path.join(BASE, "data", "cms_reference_2026q4.db")
CFR = "data/raw_v3fix/"
PACK = "data/raw/knowledge_packs/"
CH12 = PACK + "01_claims_manuals/clm104c12.txt"
NCCI = "data/raw/cms_reports/reports/2026-ncci-medicare-policy-manual-all-chapters.pdf"
REF = "data/v4_reference.json"      # extract of data/cms_reference_2026q4.db

FPL_2026_THREE = 27320_000        # mills
GFE_DISPUTE_MILLS = 400_000
CREDIT_WAIT_DAYS, CREDIT_NOTICE_DAYS = 120, 30
CONSENT_HOURS = 72
WINDOW_DAYS = 3
GLOBAL_DAYS = 90
APPLICATION_DAYS = 240
ONE_PER_EPISODE = {"36415"}     # NCCI manual, chapter V, G.6: one unit for a visit, from arrival until the patient leaves
NEEDS_FEE_SCHEDULE = ("V12", "V13", "V22")      # the amount depends on a fee schedule rate that the papers do not print
MARKUP_TIMES = 5     # this benchmark's own line, the same as in v1 to v3. No law sets it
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
    "V11": [("Major surgery includes related visits from the day before to 90 days after. The day of surgery is day 0", "Medicare Claims Processing Manual, chapter 12, section 40.1.E", CH12, "count 1 day immediately before the day of surgery, the day of surgery, and the 90 days immediately following the day of surgery"),
            ("Follow-up visits about recovery are in the package", "Medicare Claims Processing Manual, chapter 12, section 40.1.A", CH12, "Follow-up visits during the postoperative period of the surgery that are related to recovery from the surgery"),
            ("Unrelated visits are not in the package", "Medicare Claims Processing Manual, chapter 12, section 40.1.B", CH12, "Visits unrelated to the diagnosis for which the surgical procedure is performed"),
            ("Included visits may not be billed", "Medicare Claims Processing Manual, chapter 12, section 40.2.A.1", CH12, "Billing is not allowed for visits or other services that are included in the global package"),
            ("Global days of the procedure", "Q4 2026 fee schedule, pfs_rvu.global_days", REF, None)],
    "V12": [("Hospital outpatients are paid at the facility rate", "Medicare Claims Processing Manual, chapter 12, section 20.4.2", CH12, "an outpatient of a hospital (POS codes 19 or 22), the facility rate is paid, regardless of where the face-to-face encounter with the beneficiary occurred"),
            ("Place codes 19 and 22 are the minimum for hospital outpatients", "Medicare Claims Processing Manual, chapter 26, section 10.5", PACK + "01_claims_manuals/clm104c26.txt", "When a physician/practitioner furnishes services to an outpatient of a hospital, payment is made under the PFS at the facility rate"),
            ("Both amounts: RVUs x GPCIs x conversion factor", "Q4 2026 fee schedule, pfs_rvu, gpci and conversion_factors", REF, None)],
    "V13": [("Full value of the highest scope plus the next highest less the base scope", "Medicare Claims Processing Manual, chapter 12, section 40.6.C.13", CH12, "Pay the full value of the highest valued endoscopy, plus the difference between the next highest and the base endoscopy"),
            ("Base scope and rates", "Q4 2026 fee schedule, pfs_rvu.endo_base and mult_proc", REF, None)],
    "V14": [("Modifiers 59 and XS need a separate site or encounter", "2026 NCCI Medicare Policy Manual, chapter I, pages I-17 and I-18", NCCI, "The provider/supplier cannot use modifier 59 for such an edit based on the 2 codes being different procedures/surgeries"),
            ("Indicator 0 pairs cannot be separated by a modifier", "2026 NCCI Medicare Policy Manual, chapter I, page I-14", NCCI, "indicates that NCCI PTP-associated modifiers cannot be used to bypass the edit"),
            ("Edit active in Q4 2026", "NCCI PTP v32.3, ncci_ptp", REF, None)],
    "V15": [("One time unit is 15 minutes, to one decimal place", "Medicare Claims Processing Manual, chapter 12, section 50.G", CH12, "computes time units by dividing reported anesthesia time by 15 minutes. Round the time unit to one decimal place"),
            ("Directing two to four cases is paid at half", "Medicare Claims Processing Manual, chapter 12, section 50.C", CH12, "50 percent of the allowance for the service performed by the physician alone")],
    "V16": [("The plan's statement sets the share for in-network care", "Paper trail in the case, no outside rate", None, None)],
    "V17": [("The yearly limit is the most a patient pays for covered care", "CMS sample Summary of Benefits and Coverage. The amount is a plan term in the case", PACK + "06_sbc_and_msn_samples/cms_english_sample_completed_sbc_accessible_012825.pdf", "The out-of-pocket limit is the most you could pay in a year for covered services"),
            ("Emergency cost sharing counts toward the in-network limit", "45 CFR 149.110(b)(3)(v)", CFR + "ecfr_45_149.110/section-149.110.xml", "toward any in-network deductible or in-network out-of-pocket maximums"),
            ("So does cost sharing for an out-of-network provider at an in-network facility", "45 CFR 149.120(c)(5)", CFR + "ecfr_45_149.120/section-149.120.xml", "Must count any cost-sharing payments made by the participant, beneficiary, or enrollee toward any in-network deductible and in-network out-of-pocket maximums"),
            ("But not care that the patient validly consented to", "45 CFR 149.120(b)", CFR + "ecfr_45_149.120/section-149.120.xml", "unless the provider has satisfied the notice and consent criteria of § 149.420(c) through (i)")],
    "V18": [("The reading may be billed by the person who gave it. The manual says so for hearing tests, the case report names the reader", "Medicare Claims Processing Manual, chapter 12, section 30.3", CH12, "The PC of a PC/TC split code may be billed by the audiologist, physician, or NPP who personally furnishes the service"),
            ("Codes that are a reading only", "Q4 2026 fee schedule, pfs_rvu.pctc_ind", REF, None)],
    "V19": [("The column 2 code is denied unless an allowed modifier fits", "2026 NCCI Medicare Policy Manual, introduction, page Intro-3", NCCI, "the Column One code is eligible for payment, but the Column Two code is denied unless a clinically appropriate NCCI PTP-associated modifier is allowed and reported"),
            ("The patient may not be billed for it", "2026 NCCI Medicare Policy Manual, introduction, page Intro-5", NCCI, "CPT codes representing services denied based on NCCI PTP edits may not be billed to Medicare beneficiaries"),
            ("Edit active in Q4 2026", "NCCI PTP v32.3, ncci_ptp", REF, None)],
    "V20": [("The patient may not be billed for units above the limit", "2026 NCCI Medicare Policy Manual, chapter I, page I-32", NCCI, "cannot bill the beneficiary for UOS denied based on an MUE"),
            ("Indicator 1 counts each line, 2 and 3 count the day", "2026 NCCI Medicare Policy Manual, chapter I, page I-28", NCCI, "indicates that the edit is a claim line MUE"),
            ("All blood draws of one visit are one unit", "2026 NCCI Medicare Policy Manual, chapter V, section G.6", NCCI, "Two or more collections of venous blood by venipuncture during the same episode of care are not reportable as additional UOS"),
            ("Unit limits for Q4 2026", "NCCI MUE effective October 1, 2026, ncci_mue", REF, None)],
    "V21": [("A repeated service is listed again with modifier 76 or 77", "Medicare Claims Processing Manual, chapter 4, section 20.6.5", CFR + "cms_manual_ch4/clm104c04.pdf", "It is listed once and then listed again with the appropriate modifier")],
    "V22": [("Medicare rate of the line. The five-times line is this benchmark's own, not a law", "OPPS Addendum B October 2026 for hospitals, Q4 2026 fee schedule for doctors", REF, None)],
    "V23": [("An out-of-network emergency facility or provider may not bill more than the cost sharing", "45 CFR 149.410(a)(1)-(2)", CFR + "ecfr_45_149.410/section-149.410.xml", "A nonparticipating emergency facility must not bill, and must not hold liable, the participant, beneficiary, or enrollee for a payment amount for such emergency services")],
    "V24": [("The hospital's own written policy, printed in the case, sets the discount, the charge limit and the 240 days, whatever its tax status", "Paper trail in the case, no outside rate", None, None),
            ("At a 501(c)(3) hospital the law says so too: an eligible patient is not charged more than the amounts generally billed", "26 CFR 1.501(r)-5(a)(1)", CFR + "ecfr_26_1.501r-5/section-1.501r-5.xml", "not more than the amounts generally billed to individuals who have insurance covering such care (AGB)"),
            ("An application counts up to day 240 after the first bill", "26 CFR 1.501(r)-1(b)(3)", CFR + "ecfr_26_1.501r-1/section-1.501r-1.xml", "ends on the later of the 240th day after the date that the first post-discharge billing statement for the care is provided"),
            ("A complete application must be decided", "26 CFR 1.501(r)-6(c)(3)(iii)", CFR + "ecfr_26_1.501r-6/section-1.501r-6.xml", "In the case of an individual who submits a complete FAP application during the application period, determines whether the individual is FAP-eligible for the care"),
            ("2026 poverty guidelines", "Federal Register document 2026-00755", CFR + "fpl_fr_2026_00755/2026-00755.htm", "4........................................................... 33,000")],
}
# Rules about what the papers may show and about findings that are neither right nor wrong. verify() checks the quotes too.
PAPERS = [("For hospital outpatients the hospital bills the technical part of a test, so a doctor bills only the reading", "42 CFR 410.42(a)", CFR + "ecfr_42_410.42/section-410.42.xml", "Medicare Part B does not pay for any item or service that is furnished to a hospital outpatient"),
          ("The plan pays the provider directly for protected care, so with valid consent the papers must say who was paid", "45 CFR 149.120(c)(4)", CFR + "ecfr_45_149.120/section-149.120.xml", "Must pay a total plan or coverage payment directly to the nonparticipating provider"),
          ("Billing statements of a 501(c)(3) hospital need a notice with a phone number and a website address", "26 CFR 1.501(r)-4(b)(5)(i)(D)(2)", CFR + "ecfr_26_1.501r-4/section-1.501r-4.xml", "Including a conspicuous written notice on billing statements that notifies and informs recipients about the availability of financial assistance")]
# The wording for the 150-case set, where V09 and V10 use more drugs and tests than the pilot. Each answer file also lists
# every CMS value it uses under "reference_values", and the validator looks each one up in the database again.
WIDER = {
    "V09": [("Payment limit, coinsurance and billing units per package of the drug", "CMS October 2026 Part B limits and NDC crosswalk", REF, None)],
    "V10": RULES["V10"][:2] + [("Rate and copay of the test", "CMS October 2026 OPPS Addendum B", REF, None)],
}
# National amount before local adjustment, also used on the V09 notice: 0.46 x 33.4009 = 15.36
SHOT_RVU, SHOT_CF = 0.46, 33.4009


def plain(path):
    if path.endswith(".pdf"):
        s = subprocess.run(["pdftotext", "-layout", path, "-"], capture_output=True, text=True, check=True).stdout
        return re.sub(r"\s+", " ", s)
    with open(path, encoding="utf-8", errors="replace") as f:
        s = f.read()
    if not path.endswith((".txt", ".csv")):
        s = html.unescape(re.sub(r"<[^>]+>", " ", s))
    return re.sub(r"\s+", " ", s)


def sources_for(*rules):
    return [{"supports": a, "citation": b, "file": c} for r in rules for a, b, c, _ in RULES[r]]


def sources_many(*rules):
    """The sources of a case in the newer answer format."""
    return [{"supports": a, "citation": b, "file": c} for r in rules for a, b, c, _ in WIDER.get(r, RULES[r])]


def verify():
    """[(name, "ok" | "FAIL" | "skipped", detail)]"""
    out = []
    paths = sorted({os.path.join(BASE, path) for rows in [*RULES.values(), PAPERS] for _, _, path, words in rows if words})
    with ThreadPoolExecutor(4) as ex:
        cache = dict(zip(paths, ex.map(lambda p: plain(p) if os.path.exists(p) else None, paths)))
    for pair, rows in [*RULES.items(), ("papers", PAPERS)]:
        for what, cite, path, words in rows:
            if not words:
                continue
            full = os.path.join(BASE, path)
            if cache[full] is None:
                out.append(("%s %s" % (pair, cite), "skipped", path + " is not on this machine"))
                continue
            out.append(("%s %s" % (pair, cite), "ok" if words in cache[full] else "FAIL", path))
    if not os.path.exists(DB):
        out.append(("V09, V10 rates", "skipped", "run scripts/build_cms_db_2026q4.py first"))
        out.append(("data/v4_reference.json", "skipped", "run scripts/build_cms_db_2026q4.py first"))
        return out
    same = subprocess.run([sys.executable, os.path.join(BASE, "scripts", "build_v4_reference.py"), "--check"], capture_output=True, text=True)
    out.append(("data/v4_reference.json", "FAIL" if same.returncode else "ok", (same.stdout or same.stderr).strip()))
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
