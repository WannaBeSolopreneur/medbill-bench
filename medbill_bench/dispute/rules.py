"""Shared vocabulary: escalation ids, the only citations and phone numbers a letter may use, and text helpers."""
import re

HELP_DESK = "1-800-985-3059"
TACTICS = {
    "chargemaster": "Our chargemaster rates are standard and we do not match Medicare.",
    "coders_verified_59": "Our certified coders verified modifier 59 was billed correctly.",
    "signed_agreement": "You signed our Financial Responsibility Agreement at intake.",
    "charity_uninsured_or_late": "Charity care is only for uninsured patients, and you missed our 30-day deadline.",
    "collections_15_days": "Pay within 15 days or we send this to collections.",
    "billed_per_eob": "We billed what your EOB says.",
    "no_codes_on_portal": "We cannot provide CPT codes on portal statements.",
    "both_fees_valid": "Both the hospital and doctor fees are separate and valid.",
}
ESCALATIONS = {
    "fap_application_501r": "written application under the hospital's financial assistance policy (IRS 501(r))",
    "cms_no_surprises_help_desk": "complaint to the CMS No Surprises Help Desk, " + HELP_DESK,
    "insurer_appeal": "written appeal to the health plan",
    "three_way_call": "call with the plan and the billing office together on the line",
    "hipaa_access_request": "written HIPAA Right of Access request (45 CFR 164.524)",
    "coding_compliance_review": "written request for review by the provider's coding or compliance department",
    "state_attorney_general": "consumer complaint to the state attorney general",
    "cfpb_complaint": "complaint to the CFPB about debt collection or credit reporting",
    "none": "no escalation: the bill is right, so pay it or ask for a payment plan",
}
# section -> folder in data/raw_v3fix that holds the saved text
CITATIONS = {
    "26 cfr 1.501(r)-1": "ecfr_26_1.501r-1", "26 cfr 1.501(r)-4": "ecfr_26_1.501r-4", "26 cfr 1.501(r)-5": "ecfr_26_1.501r-5", "26 cfr 1.501(r)-6": "ecfr_26_1.501r-6",
    **{"45 cfr 149.%s" % s: "ecfr_45_149.%s" % s for s in ("30", "110", "120", "130", "410", "420", "440", "610", "620")},
    "45 cfr 164.501": "ecfr_45_164.501", "45 cfr 164.524": "ecfr_45_164.524",
}
GOV_SITES = ("cms.gov", "hhs.gov", "irs.gov", "consumerfinance.gov", "usa.gov", "healthcare.gov", "ecfr.gov")


def norm(t):
    t = str(t or "").lower()
    for a, b in (("\u2019", "'"), ("\u2018", "'"), ("\u201c", '"'), ("\u201d", '"'), ("\u2013", "-"), ("\u2014", " - "), ("\u2011", "-"), ("\u00a0", " "), ("\u00d7", "x"), ("\u00a7", " "), ("c.f.r.", "cfr"), ("u.s.c.", "usc")):
        t = t.replace(a, b)
    t = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", t)
    t = re.sub(r"\bcfr\s+(?:sections?|sec\.?|part)\s+(?=\d+\.)", "cfr ", t)
    t = re.sub(r"\$\s+(?=\d)", "$", t)
    return re.sub(r"[ \t]+", " ", t)


def amt(x):
    """Regex for a dollar amount in normalized text."""
    s = "%.2f" % x
    return r"(?<![\d.])%s(?:\.00)?(?![\d]|\.\d)" % s[:-3] if s.endswith(".00") else r"(?<![\d.])%s(?!\d)" % re.escape(s)


def code(c):
    return r"(?<![\w.$])%s(?![\d])" % c.lower()


def days(n):
    return r"(?<![\d.])%d[ -]?(?:\(\w+\) )?(?:calendar )?days?" % n
