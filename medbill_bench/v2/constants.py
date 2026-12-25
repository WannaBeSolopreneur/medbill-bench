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

# Official X12 code text, verified on x12.org 2026-12-24.
GROUP_CODES = {
    "CO": "Contractual Obligation",
    "OA": "Other Adjustment",
    "PI": "Payor Initiated Reduction",
    "PR": "Patient Responsibility",
}
CARC = {
    "1": "Deductible Amount",
    "2": "Coinsurance Amount",
    "3": "Co-payment Amount",
    "16": "Claim/service lacks information or has submission/billing error(s).",
    "18": "Exact duplicate claim/service (Use only with Group Code OA except where state workers' compensation regulations requires CO)",
    "45": "Charge exceeds fee schedule/maximum allowable or contracted/legislated fee arrangement.",
    "96": "Non-covered charge(s).",
    "97": "The benefit for this service is included in the payment/allowance for another service/procedure that has already been adjudicated.",
    "204": "This service/equipment/drug is not covered under the patient's current benefit plan",
    "236": "This procedure or procedure/modifier combination is not compatible with another procedure or procedure/modifier combination provided on the same day according to the National Correct Coding Initiative or workers compensation state regulations/ fee schedule requirements.",
    "242": "Services not provided by network/primary care providers.",
}
RARC = {
    "M15": "Separately billed services/tests have been bundled as they are considered components of the same procedure. Separate payment is not allowed.",
    "N20": "Service not payable with other service rendered on the same date.",
    "M86": "Service denied because payment already made for same/similar procedure within set time frame.",
    "N130": "Consult plan benefit documents/guidelines for information about restrictions for this service.",
    "MA01": "Alert: If you do not agree with what we approved for these services, you may appeal our decision.",
}
CODE_SOURCES = {
    "group": "https://x12.org/codes/claim-adjustment-group-codes",
    "carc": "https://x12.org/codes/claim-adjustment-reason-codes",
    "rarc": "https://x12.org/codes/remittance-advice-remark-codes",
}
