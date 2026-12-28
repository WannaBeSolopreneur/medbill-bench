"""Works out the findings from an exported facts file. Whole-number math only.

All 24 rules run on every case, in the order of ORDER, on one ledger (see ledger.py for the interaction math). Nothing here
reads the answer key or the generator, so agreement between the two is a real check. Rounding: half up to the cent, once.

V01 to V10 are the pilot rules. They read fixed documents and return None, or (amount in mills, kind). V11 to V24 find
their documents by the fields that are printed on them, and take their findings off the ledger themselves. docs/v4_rules.md
lists every rule with its fields and source. A rule that meets something it was not written for raises OutOfScope.
"""
import re
from datetime import date, timedelta
from itertools import combinations

from . import sources as S
from . import reference as R
from .holidays import business_days_before
from .ledger import Ledger
from .reference import OutOfScope, cents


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


def estimate_overruns(f):
    """{bill: mills over its estimate}, for bills at least $400 over."""
    if "good_faith_estimate.total_expected_charges" not in f:
        return {}
    est = {r["care_team_role"]: r for r in f.rows("good_faith_estimate.estimate")}
    out = {}
    for d in ("hospital_bill", "surgeon_bill", "anesthesia_bill"):
        e = est[f[d + ".care_team_role"]]
        base = e["expected_charge"]
        new = "anesthesia_notice.good_faith_estimate_from_the_new_group_"
        if f[d + ".billed_by"] != e["provider"] and f[d + ".billed_by"] == f["anesthesia_notice.new_anesthesia_group"] and f[new + "date_given"] != "None":
            if business_days_before(f[new + "date_given"], f[d + ".date_of_service"]) >= 1:
                base = f[new + "expected_charge"]
        over = f[d + ".total_charges"] - base
        if over >= S.GFE_DISPUTE_MILLS:
            out[d] = over
    return out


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


def valid_consent(f):
    """Did the patient get the surprise billing notice in time, and sign it? 45 CFR 149.420(c) and (e)."""
    surgery, got, signed = f["consent_form.date_and_time_of_surgery"], f["consent_form.notice_received_by_patient"], f["consent_form.signed_by_patient"]
    booked_ahead = surgery // 1440 - (f["consent_form.appointment_made_on"]) >= S.CONSENT_HOURS // 24
    if not booked_ahead:
        raise OutOfScope("booked within 72 hours, where a different notice rule applies")
    return got <= signed < surgery and surgery - got >= S.CONSENT_HOURS * 60


def consent_timing(f):
    if "consent_form.notice_received_by_patient" not in f or valid_consent(f):
        return None
    over = f["surgeon_bill.your_balance"] - f["insurer_eob.your_in_network_share"]
    return (over, "not_owed") if over > 0 else None


def charity_tier(f):
    income = f.get("assistance_application.household_income_for_the_last_12_months")
    if income is None:
        return None
    if f["assistance_application.people_in_household"] != 3:
        raise OutOfScope("V08 reads households of three only. V24 covers other sizes")
    share = lambda pct: S.FPL_2026_THREE * pct // 100
    tiers = f.rows("assistance_policy.tiers")
    right = tiers[0] if income <= share(250) else tiers[1] if income <= share(300) else tiers[2]
    gross = f["hospital_bill.total_charges"]
    should = gross - cents(gross * right["discount_on_your_balance"], 100_000)
    over = f["hospital_bill.your_balance"] - should
    return (over, "not_owed") if over > 0 else None


def drug_units_given(f):
    """(CMS row of the drug on the first line of the doctor's bill, billing units in the packages used). J0897 is the pilot's drug."""
    code = f["doctor_bill.items.1.code"].split("-")[0]
    drug = R.DATA["drugs"].get(code)
    if drug is None:
        raise OutOfScope("no Part B payment limit for %s in data/v4_reference.json" % code)
    return drug, sum(known(r["ndc_on_package"], drug["packages"], "package of " + code) * r["packages_used"] for r in f.rows("drug_log.drugs"))


def drug_units(f):
    if "drug_log.drugs.1.ndc_on_package" not in f:
        return None
    drug, given = drug_units_given(f)
    extra = f["doctor_bill.items.1.units"] - given
    return (cents(extra * drug["limit"] * drug["coinsurance"], 100_000), "not_owed") if extra > 0 else None


def payment_window(f):
    if "hospital_bill_2.admission_date" not in f or f["hospital_bill_2.hospital_type"] != "Acute care, inpatient payment system" or not same_hospital(f):
        return None
    before = f["hospital_bill_2.admission_date"] - f["hospital_bill.items.1.date"]
    if 0 <= before <= S.WINDOW_DAYS and f["medicare_notice_2.claim_approved"] is True and f["medicare_notice_2.part_a_deductible_for_this_benefit_period"].startswith("Met"):
        return f["hospital_bill.your_balance"], "not_owed"
    return None



# ---- V11 to V24 -----------------------------------------------------------------------------------------------------

DISTINCT = {"59", "XE", "XS", "XP", "XU"}
ANATOMIC = {"LT", "RT", "LC", "LD", "RC", "LM", "RI", "TA", "FA"} | {"E%d" % i for i in range(1, 5)} | {"%s%d" % (a, i) for a in "FT" for i in range(1, 10)}
OTHER_BYPASS = {"24", "25", "57", "58", "78", "79", "27", "91"}
REPEAT = {"76", "77", "91"}
FACILITY_POS = {2, 19, 21, 22, 23, 24, 26, 31, 34, 41, 42, 51, 52, 53, 56, 61}
OFFICE_POS = {1, 3, 4, 9, 10, 11, 12, 13, 14, 15, 16, 17, 20, 25, 27, 32, 33, 49, 50, 54, 55, 57, 58, 60, 62, 65, 71, 72, 81, 99}
PLACES = {"Hospital outpatient department, on campus": True, "Hospital outpatient department, off campus": True, "Emergency department": True, "Physician office": False}
VISIT_CODES = {"99202", "99203", "99204", "99205", "99211", "99212", "99213", "99214", "99215"}
RECOVERY = {"Recovery check after the surgery", "Problem after the surgery, treated in the office"}
NOT_RECOVERY = {"New problem, not related to the surgery", "Visit to decide on the surgery"}
REGIONS = {"48 states or DC": "48_states_dc", "Alaska": "AK", "Hawaii": "HI"}


def cms_rules(st, doc):
    """Do Medicare's claim rules bind this bill? Medicare Part B, or a bill that says it follows them."""
    if st.is_facility(doc) is None:
        return False
    return str(st.get(doc + ".insurance", "")).startswith("Medicare Part") or st.get(doc + ".coding_rules") == "Medicare (CMS)"


def known(value, table, what):
    if value not in table:
        raise OutOfScope("unknown %s: %r" % (what, value))
    return table[value]


def printed_rows(st, table):
    """[(fact name prefix, row)] of a table over all documents."""
    return [("%s.%s.%d." % (d, table, i), r) for d in st.docs for i, r in enumerate(st.rows("%s.%s" % (d, table)), 1)]


def documented_units(st, x):
    rows = [(n, r) for n, r in printed_rows(st, "units_record") if (r["date"], r["code"]) == (x.date, x.code)]
    return sum(r["units_documented"] for _, r in rows), [n + "units_documented" for n, _ in rows]


def in_facility(st, x):
    """(was the patient at a hospital?, facts). The visit record decides. Without one, the place code on the bill does."""
    recs = [d for d in st.having("place_of_care") if st.get(d + ".visit_date") == x.date]
    if len({st[d + ".place_of_care"] for d in recs}) > 1:
        raise OutOfScope("two places of care on one day")
    if recs:
        return known(st[recs[0] + ".place_of_care"], PLACES, "place of care"), [recs[0] + ".place_of_care"]
    pos = st.get(x.doc + ".place_of_service_code")
    if pos not in FACILITY_POS | OFFICE_POS:
        raise OutOfScope("%s: no place of care and no known place of service code" % x.doc)
    return pos in FACILITY_POS, [x.doc + ".place_of_service_code"]


def fee(st, x, facility):
    """Medicare physician fee of a line for all its units, or None."""
    part = "26" if "26" in x.mods else "TC" if "TC" in x.mods else ""
    one = R.pfs_amount(x.code, st[x.doc + ".medicare_payment_locality"], facility, part)
    return one * x.units if one else None


def duplicates(st):
    """V21. The same line twice on one bill, with nothing that explains a repeat."""
    for d in st.left:
        seen = []
        for x in st.live(d):
            same = [y for y in seen if (y.date, y.code, y.mods, y.units, y.charge, y.service) == (x.date, x.code, x.mods, x.units, x.charge, x.service)]
            if not same or x.mods & (REPEAT | DISTINCT | ANATOMIC):
                seen.append(x)
            elif documented_units(st, x)[0] < sum(y.units for y in seen if (y.date, y.code) == (x.date, x.code)) + x.units:
                st.remove("V21", x, x.facts("code", "charge") + same[0].facts("code", "charge"))
            else:
                seen.append(x)


def split_bill(st):
    """V18. One reading of one test, billed by the hospital and by the doctor. The group that read the test may bill it."""
    def readings(facility):
        return [x for d in st.left if st.is_facility(d) is facility for x in st.live(d) if "26" in x.mods or R.pfs(x.code)["pc_tc"] == "2"]
    for x in readings(True):
        for y in readings(False):
            if x.live and y.live and (x.date, x.code) == (y.date, y.code):
                recs = [d for d in st.having("read_by") if (st[d + ".test_date"], str(st[d + ".test_code"])) == (x.date, x.code)]
                if len(recs) != 1:
                    raise OutOfScope("%s is read on two bills and one report must say who read it" % x.code)
                reader = st[recs[0] + ".read_by"]
                if reader not in (st[x.doc + ".billed_by"], st[y.doc + ".billed_by"]):
                    raise OutOfScope("neither bill is from the reader of %s" % x.code)
                extra = x if reader == st[y.doc + ".billed_by"] else y
                st.remove("V18", extra, x.facts("code", "charge") + y.facts("code", "charge") + [recs[0] + ".read_by"])


def separate(st, a, b):
    """(did the two procedures have their own site or session?, facts), for a line with modifier 59 or an X modifier."""
    mods = (a.mods | b.mods) & DISTINCT
    if mods & {"XP", "XU"}:
        raise OutOfScope("modifiers XP and XU are not covered")
    rows = [[(n, r) for n, r in printed_rows(st, "procedures") if (r["date"], str(r["procedure_code"])) == (x.date, x.code)] for x in (a, b)]
    if [len(r) for r in rows] != [1, 1]:
        raise OutOfScope("modifier on %s and %s, but no record shows one site and session for each" % (a.code, b.code))
    (n, r), (m, q) = rows[0][0], rows[1][0]
    site, session = r["body_site"] != q["body_site"], r["session"] != q["session"]
    ok = site if mods == {"XS"} else session if mods == {"XE"} else site or session
    return ok, [k + c for k in (n, m) for c in ("body_site", "session")]


def code_pairs(st, with_modifier):
    """Pairs of codes under an active edit. Without a modifier that could separate them: V19. With 59, XS or XE: V14."""
    rule = "V14" if with_modifier else "V19"
    for d in st.left:
        if not cms_rules(st, d):
            continue
        lines = st.live(d)      # every pair is checked on the same lines, so the printed order does not matter
        for a in lines:
            for b in lines:
                if not b.live or a.date != b.date or a.code == b.code:
                    continue
                edit = R.ptp(st.is_facility(d), a.code, b.code)
                if not edit or edit[0] != a.code:
                    continue
                mods = a.mods | b.mods
                if bool(mods & DISTINCT) is not with_modifier:
                    continue
                facts = b.facts("code", "charge") + a.facts("code")
                if edit[2] == 0:
                    st.remove(rule, b, facts)
                elif with_modifier:
                    ok, seen = separate(st, a, b)
                    if not ok:
                        st.remove(rule, b, facts + seen)
                elif not mods & OTHER_BYPASS and (a.mods & ANATOMIC) == (b.mods & ANATOMIC):
                    st.remove(rule, b, facts)


def global_period(st):
    """V11. A visit about the recovery, from the day before major surgery to day 90 after it, by the surgeon's practice."""
    for d in st.left:
        if not cms_rules(st, d) or st.is_facility(d):
            continue
        for x in [x for x in st.live(d) if x.code in VISIT_CODES]:
            for op in st.having("date_of_surgery"):
                day = x.date - st[op + ".date_of_surgery"]
                if st[op + ".practice"] != st[d + ".billed_by"] or st.get(op + ".aftercare_given_to_another_practice") is True or not x.live:
                    continue
                days = R.pfs(R.need(str(st[op + ".procedure_code"])))["global_days"]
                if days != "090":
                    raise OutOfScope("V11 covers 90-day procedures only, this one has %s" % days)
                if not -1 <= day <= S.GLOBAL_DAYS:
                    continue
                recs = [r for r in st.having("reason_for_visit") if st.get(r + ".visit_date") == x.date]
                if len(recs) != 1:
                    raise OutOfScope("a visit in the global period needs one record with its reason")
                reason = st[recs[0] + ".reason_for_visit"]
                if reason in RECOVERY:
                    st.remove("V11", x, x.facts("date", "charge") + [op + ".date_of_surgery", op + ".procedure_code", recs[0] + ".reason_for_visit"])
                elif reason not in NOT_RECOVERY:
                    raise OutOfScope("unknown reason for visit: %r" % reason)


def anesthesia_units(st):
    """V15. Time units are minutes / 15 to one decimal. A doctor who directs two to four cases at once is paid half.
    Base units and the unit price are the ones printed on the bill. No CMS base unit is used."""
    for d in st.having("base_units"):
        if not cms_rules(st, d):
            continue
        rec = [r for r in st.having("anesthesia_start") if st[r + ".anesthesia_start"] // 1440 == st[d + ".date_of_service"]]
        if len(rec) != 1 or len(st.live(d)) != 1:
            raise OutOfScope("an anesthesia bill needs one line and one record")
        r, x = rec[0], st.live(d)[0]
        minutes, cases = st[r + ".anesthesia_end"] - st[r + ".anesthesia_start"], st[r + ".cases_directed_at_the_same_time"]
        if minutes <= 0 or cases == 1 or cases > 4:
            raise OutOfScope("anesthesia time or number of directed cases")
        tenths = (2 * minutes * 10 + 15) // 30
        right = cents((10 * st[d + ".base_units"] + tenths) * st[d + ".price_per_unit"] * (1 if cases else 2), 20)
        st.reprice("V15", x, right, x.facts("charge") + [d + ".time_units_billed", d + ".share_of_full_price_billed", r + ".anesthesia_start", r + ".anesthesia_end", r + ".cases_directed_at_the_same_time"],
                   charge=right if st.table[d] == "items" else None)      # without a plan price, the charge itself was too high


def one_visit(st, doc, x):
    """A code that is one unit for a whole visit, on a hospital outpatient bill. A count of units in the record says how often
    it was done, not that the patient left and came back, so it does not raise the limit."""
    return st.is_facility(doc) and x.code in S.ONE_PER_EPISODE


def unit_limit(st):
    """V20. Units above the Medicare limit for one day. The units above the limit come off, last line first."""
    for d in st.left:
        if not cms_rules(st, d):
            continue
        groups = {}
        for x in st.live(d):
            limit = R.mue(st.is_facility(d), x.code)
            if limit and one_visit(st, d, x):
                limit = (1, limit[1])
            if limit:
                groups.setdefault((x.date, x.code, x.row if limit[1] == 1 else 0), (limit, []))[1].append(x)
        for (limit, mai), xs in groups.values():
            extra = sum(x.units for x in xs) - limit
            if extra <= 0 or st.blocked("V20", d, xs[-1].row, "not_owed"):
                continue
            if limit == 0:
                raise OutOfScope("%s has a unit limit of 0, which means not payable rather than too many" % xs[0].code)
            done, seen = (0, []) if one_visit(st, d, xs[0]) else documented_units(st, xs[0])
            if mai == 3 and done > limit:
                continue        # indicator 3: units above the limit can be allowed when the record shows them
            if any(x.charge * xs[0].units != xs[0].charge * x.units or x.amount * xs[0].units != xs[0].amount * x.units for x in xs):
                raise OutOfScope("%s is over its unit limit at different unit prices, so the papers do not say which units come off" % xs[0].code)
            for x in reversed(xs):
                off = min(extra, x.units)
                if off:
                    keep = x.units - off
                    st.line_to("V20", x, cents(x.amount * keep, x.units), [n for y in xs for n in y.facts("units")] + seen, charge=cents(x.charge * keep, x.units), units=keep, price=cents(x.price * keep, x.units), at=xs[-1].row)
                    x.live, extra = keep > 0, extra - off


def site_of_service(st):
    """V12. The office price was charged although the patient was in a hospital outpatient department."""
    for d in st.having("medicare_payment_locality"):
        if d not in st.left or not cms_rules(st, d) or st.is_facility(d):
            continue
        for x in st.live(d):
            hospital, seen = in_facility(st, x)
            low, high = fee(st, x, True), fee(st, x, False)
            if hospital and low and x.price == high > low:
                st.reprice("V12", x, low, x.facts("allowed" if st.table[d] == "lines" else "charge") + seen + ([d + ".place_of_service_code"] if d + ".place_of_service_code" in st else []), at=0)


def endoscopy_family(st):
    """V13. Scopes of one family: the highest at full price, each other one only for what it adds to the base scope."""
    for d in st.having("medicare_payment_locality"):
        if d not in st.left or not cms_rules(st, d) or st.is_facility(d):
            continue
        families = {}
        for x in st.live(d):
            row = R.pfs(x.code)
            if row["multiple_procedure"] == "3" and row["endoscopy_base"]:
                families.setdefault((x.date, row["endoscopy_base"]), []).append(x)
        for (_, base), xs in families.items():
            if len(xs) < 2:
                continue
            if any(x.units != 1 for x in xs):
                raise OutOfScope("a scope with more than one unit")
            facility = in_facility(st, xs[0])[0]
            base_fee = R.pfs_amount(base, st[d + ".medicare_payment_locality"], facility)
            ranked = sorted(xs, key=lambda x: (-fee(st, x, facility), x.row))
            for x in ranked[1:]:
                full = fee(st, x, facility)
                if x.price == full:
                    st.reprice("V13", x, max(0, full - base_fee), x.facts("code", "allowed" if st.table[d] == "lines" else "charge") + ranked[0].facts("code"), at=0)


def markup(st):
    """V22. Self-pay lines at five times the Medicare rate or more. A price like that can be challenged, it is not void."""
    for d in st.left:
        facility = st.is_facility(d)
        if facility is None or not str(st.get(d + ".insurance", "")).startswith("None"):
            continue
        gaps = []
        for x in st.live(d):
            reading = "26" in x.mods or R.pfs(x.code)["pc_tc"] == "2"
            if facility and not reading:
                one = R.opps_rate(x.code)
                rate = one * x.units if one else None
            elif R.pfs(x.code)["status"] in "ART":
                rate = fee(st, x, True if facility else in_facility(st, x)[0])
            else:
                rate = None
            if rate and x.charge >= S.MARKUP_TIMES * rate and x.amount > rate:
                gaps.append((x, x.amount - rate))
        floor = sum(x.amount for x in st.lines[d] if x.live) - sum(g for _, g in gaps)
        for x, gap in gaps:
            # dollars that an estimate overrun already took are not taken again
            if not st.blocked("V22", d, x.row, "can_dispute"):
                st.take("V22", d, x.row, min(gap, st.left[d] - floor), "can_dispute", x.facts("code", "charge"))


def linked_claims(st):
    """[(EOB document, bill document)] by account number."""
    return [(e, d) for e, d in st.statements() if e + ".patient_account" in st]


def protected_emergency(st, e, d):
    if st.get(e + ".network_status") != "Out of network" or st.get(e + ".type_of_care") != "Emergency":
        return False
    if st.get(d + ".bill_type") not in ("Hospital outpatient", "Professional"):
        raise OutOfScope("V23 covers emergency hospitals and doctors, not %r" % st.get(d + ".bill_type"))
    return True


def emergency_balance(st):
    """V23. Out-of-network emergency care costs the patient no more than the in-network share."""
    for e, d in linked_claims(st):
        if protected_emergency(st, e, d):
            st.cap("V23", d, st[e + ".your_in_network_share"], [d + ".your_balance", e + ".your_in_network_share", e + ".network_status", e + ".type_of_care"])


def eob_balance(st):
    """V16. An in-network bill above the share on the plan's own statement."""
    for e, d in linked_claims(st):
        if st[e + ".network_status"] == "In network":
            st.cap("V16", d, st[e + ".your_share"], [d + ".your_balance", e + ".your_share"])


def counted(st, e, d, asked):
    """How much of `asked` on this bill counts toward the yearly limit, or None if nothing on it does.

    In network, all of it. For protected care out of network, at most the in-network share on the plan's statement: the rest is
    balance billing, not cost sharing. Protected is emergency care (45 CFR 149.110(b)(3)(v)) and care at an in-network facility
    without valid consent (45 CFR 149.120(b), (c)(5)).
    """
    if st[e + ".network_status"] == "In network":
        return asked
    facility = st.get(e + ".place_of_care_network_status") == "In network"
    if protected_emergency(st, e, d) or (facility and not ("consent_form.notice_received_by_patient" in st and valid_consent(st))):
        return min(asked, st[e + ".your_in_network_share"])
    return None


def yearly_limit(st):
    """V17. All claims together cost the patient more than what was left of the plan's yearly limit. One finding for the case.

    The counter on a plan statement holds what came before that claim. So the claim of the first counter and every claim
    processed after it share the room that was left, in the order of processing.
    """
    field, limit = ".counted_toward_the_yearly_limit_before_this_claim", "plan_summary.in_network_yearly_limit_on_your_costs"
    counters = st.having(field[1:])
    if not counters or st.blocked("V17", "", 0, "not_owed"):
        return
    claims, day = st.statements(), lambda e: st[e + ".date_processed"]
    first = min(counters, key=day)
    if first not in [e for e, _ in claims]:
        raise OutOfScope("%s prints a counter but names no bill" % first)
    known_eobs = {e for e, _ in claims}
    if any(e not in known_eobs and day(e) >= day(first) for e in st.having("date_processed")):
        raise OutOfScope("a plan statement after the counter names no bill")
    after, before, unclear = [], [], sum(st.left[d] for d in st.left if d not in [b for _, b in claims])
    for e, d in claims:
        share = counted(st, e, d, st.left[d])
        if share is None:
            continue
        if e == first or day(e) > day(first):
            after.append((day(e), e != first, e, d, share))
        elif day(e) == day(first):
            unclear += share
        else:
            before.append((share, counted(st, e, d, st.printed[d])))
    room = max(0, st[limit] - st[first + field])
    over = sum(x[-1] for x in after) - room
    if unclear and over + unclear > 0:
        raise OutOfScope("a bill without its own place in the order of claims could change what is left of the yearly limit")
    if over <= 0:
        return
    if not st.skip and any(now < printed for now, printed in before):
        raise OutOfScope("the counter may hold dollars of an earlier claim that are not owed")
    cuts, facts = [], [first + field, limit]
    for _, _, e, d, share in sorted(after):
        cuts.append((d, share - min(share, room)))
        room -= min(share, room)
        facts += [d + ".your_balance"] + [e + c for c in (".your_share", ".your_in_network_share") if e + c in st]
    st.pool("V17", cuts, "not_owed", facts)


def charity_care(st):
    """V24. A complete application in time, and the bill is above what the hospital's own printed policy allows.

    The policy is the hospital's promise to its patients, so its discount, its limit of amounts generally billed and its 240 days
    apply at any hospital that prints them. At a 501(c)(3) hospital 26 CFR 1.501(r) requires the same."""
    for a in st.having("application_complete"):
        bills = [d for d in st.left if st.get(d + ".account") == st[a + ".account"]]
        if len(bills) != 1:
            raise OutOfScope("the application names an account with %d bills" % len(bills))
        d = bills[0]
        if st[a + ".application_complete"] is not True:
            continue
        if st[a + ".application_date"] - st[d + ".first_bill_date"] > S.APPLICATION_DAYS:
            continue
        if not str(st[d + ".insurance"]).startswith("None"):
            raise OutOfScope("V24 covers self-pay bills. V03 covers a patient with insurance")
        line = R.poverty_guideline(st[a + ".people_in_household"], known(st[a + ".where_the_household_lives"], REGIONS, "region"))
        income = st[a + ".household_income_for_the_last_12_months"]
        for r in st.rows("aid_policy.tiers"):
            m = re.fullmatch(r"(?:Up to|Above \d+% and up to) (\d+)% of the guideline|Above \d+% of the guideline", r["household_income"])
            if not m:
                raise OutOfScope("unknown income tier: %r" % r["household_income"])
            if m[1] is None or income * 100 <= line * int(m[1]):
                off = r["discount_on_your_balance"]
                break
        gross = st[d + ".total_charges"]
        right = gross - cents(gross * off, 100_000)
        agb = st.get("aid_policy.amounts_generally_billed_percentage")
        if off and agb is not None:
            right = min(right, cents(gross * agb, 100_000))
        st.cap("V24", d, right, [d + ".your_balance", a + ".household_income_for_the_last_12_months", a + ".people_in_household"])


# ---- running the rules ------------------------------------------------------------------------------------------------

def pilot(rule, function, bill):
    """A pilot rule on the ledger. Its amount comes off this bill, and is never more than what is left on it."""
    def run(st):
        r = function(st)
        if r and bill in st.left and r[1] != "none":
            st.cut(rule, bill, r[0], kind=r[1])
        elif r:
            st.note(rule, *r)
    return run


def pilot_estimate(st):
    if st.blocked("V02", "", 0, "can_dispute"):
        return
    taken = 0
    for d, over in estimate_overruns(st).items():
        got = min(over, st.left[d])
        st.left[d] -= got
        st[d + ".your_balance"] -= got
        taken += got
    if taken:
        st.note("V02", taken, "can_dispute")


def pilot_drug_units(st):
    before = len(st.found)
    pilot("V09", drug_units, "doctor_bill")(st)
    if len(st.found) > before:
        x = st.lines["doctor_bill"][0]
        x.units = st[x.name + "units"] = drug_units_given(st)[1]


ORDER = [
    ("take off lines", [("V10", pilot("V10", payment_window, "hospital_bill")), ("V21", duplicates), ("V18", split_bill), ("V19", lambda st: code_pairs(st, False)),
                        ("V14", lambda st: code_pairs(st, True)), ("V11", global_period)]),
    ("cut units", [("V09", pilot_drug_units), ("V15", anesthesia_units), ("V20", unit_limit)]),
    ("correct prices", [("V12", site_of_service), ("V13", endoscopy_family), ("V02", pilot_estimate), ("V22", markup)]),
    ("cap the patient's share", [("V05", pilot("V05", preventive_care, "imaging_bill")), ("V07", pilot("V07", consent_timing, "surgeon_bill")), ("V23", emergency_balance),
                                 ("V16", eob_balance), ("V01", pilot("V01", deductible_credit, "hospital_bill_2")), ("V17", yearly_limit),
                                 ("V24", charity_care), ("V08", pilot("V08", charity_tier, "hospital_bill")), ("V03", pilot("V03", charity_cap, "hospital_bill"))]),
    ("refunds and rights", [("V06", pilot("V06", missing_refund, None)), ("V04", pilot("V04", early_credit_report, None))]),
]
RULES = sorted(r for _, step in ORDER for r, _ in step)


def run(f, only=None, skip=(), disputes=True):
    """The ledger after the rules. only: a set of rule ids. skip: {(rule, document, row)} findings to leave uncorrected."""
    st = Ledger(f, skip, disputes)
    for _, step in ORDER:
        for name, rule in step:
            if only is None or name in only:
                rule(st)
    return st


def settle(f):
    """Everything the answer key needs, in mills.

    findings  [(Finding, other amounts that are also right)]. The other amounts are the effect of the problem alone, and
              its effect when every other problem is corrected first. They differ only when problems share dollars.
              0 is among them only when the problem removes nothing once every other problem is corrected. A problem that is
              not found alone is not worth 0.
    absorbed  [Finding] problems that are real alone, but whose dollars another finding already removed
    owed      (still to pay if a disputed amount is not taken off, still to pay if all of it is)
    """
    full = run(f)
    alone = {(x.rule, x.doc, x.row): x for rule in RULES for x in run(f, {rule}).found}
    out, everything = [], sum(x.mills for x in full.found)
    for x in full.found:
        at = (x.rule, x.doc, x.row)
        last = everything - sum(y.mills for y in run(f, skip={at}).found)
        other = {last} | ({alone[at].mills} if at in alone else set())
        out.append((x, sorted(m for m in other - {x.mills} if m > 0 or m == last == 0)))
    hit = {(x.rule, x.doc, x.row) for x in full.found}
    return {"findings": out, "absorbed": [x for at, x in alone.items() if at not in hit], "owed": (run(f, disputes=False).owed(), full.owed())}


def balances_without_lookups(f):
    """Every total to pay, in mills, when any set of the problems that need a fee schedule is left uncorrected."""
    look = sorted((x.rule, x.doc, x.row) for x in run(f).found if x.rule in S.NEEDS_FEE_SCHEDULE)
    sets = [c for n in range(len(look) + 1) for c in combinations(look, n)]
    return sorted({run(f, skip=c, disputes=d).owed() for c in sets for d in (False, True)})


def findings(f):
    """{rule: (amount in mills, kind)}, the amounts of one rule added up."""
    out = {}
    for x in run(f).found:
        out[x.rule] = (out.get(x.rule, (0,))[0] + x.mills, x.kind)
    return out
