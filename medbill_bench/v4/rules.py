"""Works out the findings from an exported facts file. Whole-number math only.

All ten rules run on every case. A rule returns None, or (amount in mills, kind). Nothing here reads the answer key or
the generator, so agreement between the two is a real check. Rounding: half up to the cent, once, on the final share.
"""
from datetime import date, timedelta

from . import sources as S
from .holidays import business_days_before


def cents(num, den):
    """num/den mills, rounded half up to a whole cent, in mills."""
    return (2 * num + den * 10) // (2 * den * 10) * 10


def covered_501r(f, doc):
    """Is the hospital on this bill a nonprofit that 26 CFR 1.501(r) covers?

    The bill states the ownership in the words of the CMS Hospital General Information table. That column does not prove
    tax status, so the bill must also state 501(c)(3). The pilot bills say both in one phrase, "Nonprofit, tax-exempt".
    For-profit, physician-owned and government hospitals without a stated 501(c)(3) status are not covered.
    """
    owner = f[doc + ".hospital_ownership"]
    return owner == S.PILOT_NONPROFIT or (owner in S.NONPROFIT_OWNERSHIP and f.get(doc + ".tax_status") == S.TAX_EXEMPT)


def same_hospital(f):
    """Did the admitting hospital, or an entity it wholly owns or operates, provide the outpatient service?

    CMS certification numbers decide when both bills print one. Otherwise the facility names on the two Medicare notices do.
    """
    if f.get("hospital_bill.wholly_owned_or_operated_by_the_admitting_hospital") is True:
        return True
    a, b = (f.get(d + ".cms_certification_number") for d in ("hospital_bill", "hospital_bill_2"))
    if a is not None and b is not None:
        return a == b
    return f["medicare_notice.facility"] == f["medicare_notice_2.facility"]


def deductible_credit(f):
    if f.get("insurer_eob.type_of_care") != "Emergency" or f.get("insurer_eob.network_status") != "Out of network" or f.get("insurer_eob_2.network_status") != "In network":
        return None
    if f["insurer_eob.date_processed"] >= f["insurer_eob_2.date_processed"]:
        return None
    limit = f["plan_summary.in_network_deductible"]
    must = min(limit, f["insurer_eob.your_share"])
    if f["insurer_eob_2.deductible_met_before_this_claim"] >= must:
        return None
    allowed = f["insurer_eob_2.claim.1.allowed"]
    ded = min(allowed, limit - must)
    right = ded + cents((allowed - ded) * f["plan_summary.your_coinsurance_after_the_deductible"], 100_000)
    # the share the plan would print for a patient with nothing credited
    ded0 = min(allowed, limit - f["insurer_eob_2.deductible_met_before_this_claim"])
    printed = ded0 + cents((allowed - ded0) * f["plan_summary.your_coinsurance_after_the_deductible"], 100_000)
    return (printed - right, "not_owed") if printed > right else None


def estimate_overrun(f):
    if "good_faith_estimate.total_expected_charges" not in f:
        return None
    est = {r["care_team_role"]: r for r in f.rows("good_faith_estimate.estimate")}
    total = 0
    for d in ("hospital_bill", "surgeon_bill", "anesthesia_bill"):
        e = est[f[d + ".care_team_role"]]
        base = e["expected_charge"]
        new = "anesthesia_notice.good_faith_estimate_from_the_new_group_"
        if f[d + ".billed_by"] != e["provider"] and f[d + ".billed_by"] == f["anesthesia_notice.new_anesthesia_group"] and f[new + "date_given"] != "None":
            if business_days_before(f[new + "date_given"], f[d + ".date_of_service"]) >= 1:
                base = f[new + "expected_charge"]
        over = f[d + ".total_charges"] - base
        total += over if over >= S.GFE_DISPUTE_MILLS else 0
    return (total, "can_dispute") if total else None


def charity_cap(f):
    pct = f.get("assistance_policy.amounts_generally_billed_percentage")
    if pct is None or f.get("assistance_letter.decision") != "Approved" or not f["hospital_bill.hospital_ownership"].startswith("Nonprofit"):
        return None
    over = f["hospital_bill.your_balance"] - cents(f["hospital_bill.total_charges"] * pct, 100_000)
    return (over, "not_owed") if over > 0 else None


def early_credit_report(f):
    if "credit_report_letter.date_reported" not in f or not all(covered_501r(f, d) for d in ("hospital_bill", "hospital_bill_2")):
        return None
    first = {f[d + ".account"]: f[d + ".first_bill_date"] for d in ("hospital_bill", "hospital_bill_2")}
    noticed = {r["account"] for r in f.rows("collection_notice.accounts") if r["included"] is True}
    reported = [r["account"] for r in f.rows("credit_report_letter.accounts") if r["included"] is True]
    day = f["credit_report_letter.date_reported"]
    late_enough = day - max(first[a] for a in reported) >= S.CREDIT_WAIT_DAYS
    told = set(reported) <= noticed and day - f["collection_notice.notice_date"] >= S.CREDIT_NOTICE_DAYS
    return None if late_enough and told else (0, "none")


def preventive_care(f):
    if f.get("imaging_bill.items.1.code") not in S.SCREENING_CODES or f["plan_summary.grandfathered_plan"] is not False:
        return None
    born, seen = date.fromordinal(f["imaging_bill.date_of_birth"]), date.fromordinal(f["imaging_bill.date_of_care"])
    age = seen.year - born.year - ((seen.month, seen.day) < (born.month, born.day))
    routine = f["imaging_order.reason"] == "Routine screening" and f["imaging_order.symptoms"] == "None"
    since = seen - date.fromordinal(f["imaging_order.last_screening"])
    covered = f["insurer_eob.network_status"] == "In network" or f["plan_summary.in_network_locations_within_15_miles"] == 0
    if routine and covered and S.SCREENING_AGES[0] <= age <= S.SCREENING_AGES[1] and since >= timedelta(days=365) and f["insurer_eob.your_share"] > 0:
        return f["insurer_eob.your_share"], "not_owed"
    return None


def missing_refund(f):
    if "account_ledger.amount_due_from_patient" not in f:
        return None
    refunds = sum(r["amount"] for r in f.rows("account_ledger.ledger") if r["entry"].startswith("Refund to patient"))
    left = f["payment_receipt.amount_paid"] - refunds - f["insurer_eob_2.your_share"]
    return (left, "refund_due") if left > 0 else None


def consent_timing(f):
    if "consent_form.notice_received_by_patient" not in f:
        return None
    surgery, got, signed = f["consent_form.date_and_time_of_surgery"], f["consent_form.notice_received_by_patient"], f["consent_form.signed_by_patient"]
    booked_ahead = surgery // 1440 - (f["consent_form.appointment_made_on"]) >= S.CONSENT_HOURS // 24
    if not booked_ahead:
        raise ValueError("this pilot has no case booked within 72 hours")
    if got <= signed < surgery and surgery - got >= S.CONSENT_HOURS * 60:
        return None
    over = f["surgeon_bill.your_balance"] - f["insurer_eob.your_in_network_share"]
    return (over, "not_owed") if over > 0 else None


def charity_tier(f):
    income = f.get("assistance_application.household_income_for_the_last_12_months")
    if income is None:
        return None
    if f["assistance_application.people_in_household"] != 3:
        raise ValueError("only the guideline for three people is loaded")
    share = lambda pct: S.FPL_2026_THREE * pct // 100
    tiers = f.rows("assistance_policy.tiers")
    right = tiers[0] if income <= share(250) else tiers[1] if income <= share(300) else tiers[2]
    gross = f["hospital_bill.total_charges"]
    should = gross - cents(gross * right["discount_on_your_balance"], 100_000)
    over = f["hospital_bill.your_balance"] - should
    return (over, "not_owed") if over > 0 else None


def drug_units(f):
    if "drug_log.drugs.1.ndc_on_package" not in f:
        return None
    given = sum(S.UNITS_PER_PACKAGE[r["ndc_on_package"]] * r["packages_used"] for r in f.rows("drug_log.drugs"))
    extra = f["doctor_bill.items.1.units"] - given
    return (cents(extra * S.J0897_LIMIT_MILLS * S.J0897_COINS, 100_000), "not_owed") if extra > 0 else None


def payment_window(f):
    if "hospital_bill_2.admission_date" not in f or f["hospital_bill_2.hospital_type"] != "Acute care, inpatient payment system" or not same_hospital(f):
        return None
    before = f["hospital_bill_2.admission_date"] - f["hospital_bill.items.1.date"]
    if 0 <= before <= S.WINDOW_DAYS and f["medicare_notice_2.claim_approved"] is True and f["medicare_notice_2.part_a_deductible_for_this_benefit_period"].startswith("Met"):
        return f["hospital_bill.your_balance"], "not_owed"
    return None


RULES = {"V01": deductible_credit, "V02": estimate_overrun, "V03": charity_cap, "V04": early_credit_report, "V05": preventive_care,
         "V06": missing_refund, "V07": consent_timing, "V08": charity_tier, "V09": drug_units, "V10": payment_window}


def findings(f):
    """{rule: (amount in mills, kind)} for every rule that fires."""
    out = {}
    for name, rule in RULES.items():
        r = rule(f)
        if r:
            out[name] = r
    return out
