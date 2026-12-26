"""Shared constants for MedBill Bench v2.

Every regulatory number here is copied from an official source listed next to it.
Medicare rates, NCCI edits, MUE limits and hospital ownership are NOT stored here.
They always come from data/cms_reference.db through medbill_bench.v2.cms.
"""

TRAP_TYPES = [
    "eob_balance_billing",
    "eob_oop_max_violation",
    "em_upcoding",
    "split_bill_duplicate",
    "modifier_59_abuse",
    "ncci_unbundling",
    "mue_violation",
    "duplicate_charge",
    "extreme_markup",
    "nsa_violation",
    "charity_care_eligible",
]

# Traps whose core fact comes from a CMS / HHS table lookup.
CMS_LOOKUP_TRAPS = {"ncci_unbundling", "mue_violation", "extreme_markup", "charity_care_eligible"}
# Traps that need cross-document reasoning (EOB, second bill, GFE, consent form, patient intake).
MULTI_DOC_TRAPS = {"eob_balance_billing", "eob_oop_max_violation", "em_upcoding", "split_bill_duplicate",
                   "modifier_59_abuse", "duplicate_charge", "nsa_violation"}
# Traps matched once per case (no line numbers needed).
CASE_LEVEL_TRAPS = {"eob_balance_billing", "eob_oop_max_violation", "nsa_violation", "charity_care_eligible"}

DOCUMENTS = ["hospital_bill", "physician_bill", "insurer_eob", "insurer_eob_revised",
             "good_faith_estimate", "consent_form", "patient_context"]

# 2026 HHS Poverty Guidelines, 48 contiguous states and DC.
# Sources: Federal Register 2026-00755 (Jan 15, 2026) https://www.govinfo.gov/content/pkg/FR-2026-01-15/html/2026-00755.htm
#          HHS ASPE https://aspe.hhs.gov/topics/poverty-economic-mobility/poverty-guidelines
FPL_2026_48 = {1: 15960, 2: 21640, 3: 27320, 4: 33000, 5: 38680, 6: 44360, 7: 50040, 8: 55720}
FPL_2026_48_ADDITIONAL = 5680


def fpl_2026(household_size):
    n = int(household_size)
    if n < 1:
        raise ValueError("household size must be >= 1")
    if n <= 8:
        return FPL_2026_48[n]
    return FPL_2026_48[8] + (n - 8) * FPL_2026_48_ADDITIONAL


def fpl_percent(annual_income, household_size):
    return round(100.0 * float(annual_income) / fpl_2026(household_size), 1)


# Benchmark default financial assistance policy, used ONLY when the patient's documents do not state
# the nonprofit hospital's own FAP limits. Each real hospital sets its own limits (IRS 501(r)(4)).
DEFAULT_FAP = {"free_care_max_fpl_pct": 200, "discount_max_fpl_pct": 400, "discount_pct": 50}

# Extreme markup rule (same multiple as v1): billed per unit >= 5x the Medicare rate.
EXTREME_MARKUP_MULTIPLE = 5.0
# No Surprises Act PPDR threshold (data/nsa_501r_rules.json, cms.gov dispute-bill page, 45 CFR 149.620).
GFE_THRESHOLD_USD = 400.0
# 45 CFR 149.420(c)(1)(iii)(A): notice and consent given at least 72 hours before the service.
NSA_CONSENT_MIN_HOURS = 72
# 45 CFR 149.420(b)(1): ancillary services where notice and consent can never waive protections.
NSA_ANCILLARY_SPECIALTIES = {"emergency medicine", "anesthesiology", "pathology", "radiology", "neonatology",
                             "assistant surgeon", "hospitalist", "intensivist", "laboratory"}

# Adjustment codes. The numbers are the public ones. The wording is our own plain English, because the X12
# wording is copyrighted. Same texts as data/adjustment_codes_plain.json.
GROUP_CODES = {
    "CO": "Provider write-off",
    "OA": "Other change, not put on the patient",
    "PI": "Cut made by the plan",
    "PR": "Your share",
}
CARC = {
    "1": "Counts toward your plan deductible",
    "2": "Your percentage share of the plan's price",
    "3": "Your flat copay for this service",
    "16": "The plan needs missing or corrected details before it can pay",
    "18": "The plan has already received this same charge",
    "45": "Part of the charge above the plan's price",
    "96": "The plan does not pay for this item",
    "97": "The plan counts this as part of another service it paid",
    "204": "Your plan does not include this benefit",
    "236": "Conflicts with another code billed that day under the coding pair rules",
    "242": "The provider is outside the plan's network",
}
RARC = {
    "M15": "The plan combined this with a related service and pays once",
    "N20": "Cannot be paid together with another service from that day",
    "M86": "The plan already paid for a like service not long ago",
    "N130": "See your plan booklet for limits on this service",
    "MA01": "You may ask the plan to review this decision",
}
# where the code numbers are published
CODE_SOURCES = {
    "group": "https://x12.org/codes/claim-adjustment-group-codes",
    "carc": "https://x12.org/codes/claim-adjustment-reason-codes",
    "rarc": "https://x12.org/codes/remittance-advice-remark-codes",
}
