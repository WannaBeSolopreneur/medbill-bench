"""Rule checkers and calculators for the fixed v3 harness. Pure functions, no database access except the MUE table passed in.

The No Surprises Act rules follow 45 CFR 149.110, 149.120, 149.130, 149.410, 149.420, 149.440, 149.610 and 149.620 (text saved in
data/raw_v3fix) and data/nsa_501r_rules.json.
"""
import json
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from .cms import LookupErr, norm, parse_date

HELP_DESK = "CMS No Surprises Help Desk 1-800-985-3059"


def money(x, field="amount"):
    """'$1,234.50' -> Decimal('1234.50'). Raises on anything that is not a finite number."""
    if x is None or isinstance(x, bool):
        raise LookupErr("%s must be a dollar amount, got %r" % (field, x))
    try:
        v = Decimal(str(x).replace("$", "").replace(",", "").strip())
    except InvalidOperation:
        v = Decimal("NaN")
    if not v.is_finite():
        raise LookupErr("%s must be a dollar amount, got %r" % (field, x))
    return v


def opt(x, field):
    return None if x is None or x == "" else money(x, field)


def usd(d):
    return None if d is None else float(d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def whole(x, field, low=None):
    try:
        v = Decimal(str(x).replace(",", "").strip())
    except InvalidOperation:
        v = Decimal("NaN")
    if isinstance(x, bool) or not v.is_finite() or v != v.to_integral_value() or (low is not None and v < low):
        raise LookupErr("%s must be a whole number%s, got %r" % (field, "" if low is None else " of at least %d" % low, x))
    return int(v)


def as_list(x, field):
    if isinstance(x, str):
        try:
            x = json.loads(x)
        except ValueError:
            raise LookupErr("%s must be a list of objects" % field)
    if isinstance(x, dict):
        x = [x]
    if not isinstance(x, (list, tuple)) or not all(isinstance(i, dict) for i in x):
        raise LookupErr("%s must be a list of objects" % field)
    return list(x)


def flag(x, field):
    if x is None or isinstance(x, bool):
        return x
    s = str(x).strip().lower()
    if s in ("true", "yes", "y", "1"):
        return True
    if s in ("false", "no", "n", "0"):
        return False
    raise LookupErr("%s must be true or false, got %r" % (field, x))


# ---------------------------------------------------------------- No Surprises Act
ANCILLARY = {"emergency medicine": "(i)", "anesthesiology": "(i)", "pathology": "(i)", "radiology": "(i)", "neonatology": "(i)", "assistant surgeon": "(ii)", "hospitalist": "(ii)",
             "intensivist": "(ii)", "laboratory": "(iii)", "diagnostic": "(iii)"}
SPECIALTY_WORDS = [("ASSISTANT SURG", "assistant surgeon"), ("SURGICAL ASSIST", "assistant surgeon"), ("ANESTH", "anesthesiology"), ("CRNA", "anesthesiology"), ("RADIOL", "radiology"), ("IMAGING", "radiology"),
                   ("PATHOL", "pathology"), ("NEONAT", "neonatology"), ("HOSPITALIST", "hospitalist"), ("INTENSIVIST", "intensivist"), ("CRITICAL CARE", "intensivist"), ("LABORATORY", "laboratory"),
                   ("EMERGENCY", "emergency medicine"), ("DIAGNOSTIC", "diagnostic")]


def ancillary_kind(specialty):
    s = norm(specialty)
    if s in ("LAB", "ER DOCTOR", "ER PHYSICIAN"):
        return "laboratory" if s == "LAB" else "emergency medicine"
    return next((v for k, v in SPECIALTY_WORDS if k in s), None)


def network(x, field):
    s = norm(x)
    if s in ("IN", "IN NETWORK", "PARTICIPATING", "INNETWORK"):
        return "in"
    if s in ("OUT", "OUT OF NETWORK", "OON", "NONPARTICIPATING", "NON PARTICIPATING", "OUTOFNETWORK"):
        return "out"
    if not s or s == "UNKNOWN":
        return None
    raise LookupErr("%s must be in-network, out-of-network or unknown, got %r" % (field, x))


def stamp(x, field):
    s = str(x).strip()
    for f in ("%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%m/%d/%Y %I:%M %p", "%m/%d/%Y %H:%M"):
        try:
            return datetime.strptime(s, f), True
        except ValueError:
            pass
    return datetime.strptime(parse_date(s, field), "%Y-%m-%d"), False


def consent_check(kind, urgent, no_in_network, notice_at, signed_at, scheduled, service):
    """(can a signed form waive the protection, reasons). None means more facts are needed.

    Two separate tests. The NOTICE must be given early enough (45 CFR 149.420(c)(1)(iii)). The CONSENT must be signed after
    getting the notice and before the care (149.420(e)). The 72 hours never run from the signature. The form records the time the
    notice was received and the time it was signed (149.420(e)(3)). If only the signature is known, it shows the latest
    moment the notice can have been given, so an early signature settles the timing and a late one does not.
    """
    if kind:
        return False, ["%s is an ancillary service. Notice and consent can never waive the protection (45 CFR 149.420(b)(1)%s)." % (kind.capitalize(), ANCILLARY[kind])]
    if no_in_network:
        return False, ["No in-network provider at this facility could do it, so it counts as ancillary and cannot be waived (45 CFR 149.420(b)(1)(iv))."]
    if urgent:
        return False, ["It was an unforeseen, urgent need that came up during care, so a form cannot waive the protection (45 CFR 149.420(b)(2))."]
    if signed_at is None:
        return False, ["No signed notice and consent form was given, so nothing was waived (45 CFR 149.420(c))."]
    if service is None:
        return None, ["The service date is needed to test the timing of the form (45 CFR 149.420(c)(1)(iii))."]
    signed, signed_has_time = stamp(signed_at, "consent_signed_at")
    given, given_has_time = stamp(notice_at, "notice_given_at") if notice_at not in (None, "") else (None, False)
    day, h72 = datetime.strptime(service, "%Y-%m-%d"), timedelta(hours=72)
    late = lambda why: (False, [why + " The form does not waive the protection."])
    if signed.date() > day.date():
        return late("The form was signed after the service date, but consent must come before the service (45 CFR 149.420(e)).")
    if given and (given > signed if given_has_time and signed_has_time else given.date() > signed.date()):
        return late("The form was signed before the notice was given, so the patient could not consent to it (45 CFR 149.420(c)(2) and (e)).")
    notice = given or signed        # the notice cannot be later than the signature
    ask = "Only the signature time is known. The 72 hours run from when the notice was given, not from the signature. Pass notice_given_at (45 CFR 149.420(c)(1)(iii) and (e)(3))."
    in_time = "The notice was given at least 72 hours before the date of service (45 CFR 149.420(c)(1)(iii)(A))."
    sch = datetime.strptime(parse_date(scheduled, "appointment_scheduled_date"), "%Y-%m-%d") if scheduled is not None else None
    if sch is None:
        if day - notice >= h72:
            return True, [in_time]
        return None, [ask if given is None else "The notice was given less than 72 hours before the date of service. That is only allowed when the visit was booked within 72 hours. Pass appointment_scheduled_date."]
    if day - sch >= h72:
        if day - notice >= h72:
            return True, [in_time + " The other form rules still apply: separate document, estimate, free choice, copy to the patient."]
        if given is None:
            return None, [ask]
        return late("The visit was booked at least 72 hours ahead, but the notice was given less than 72 hours before the date of service (45 CFR 149.420(c)(1)(iii)(A)). A signature in time does not cure a late notice.")
    if given is None and signed.date() != sch.date():
        return None, [ask]
    if notice.date() != sch.date():
        return late("The visit was booked within 72 hours, so the notice had to be given on the day it was booked (45 CFR 149.420(c)(1)(iii)(B)).")
    if notice.date() == day.date():
        return None, ["Booked and given on the day of care. The notice must come at least 3 hours before the service (45 CFR 149.420(c)(1)(iii)(B)). The hour of the service is needed to decide."]
    return True, ["Booked within 72 hours and the notice was given on the booking day, which meets the timing rule (45 CFR 149.420(c)(1)(iii)(B))."]


def nsa(rules, coverage, service_type=None, provider_network=None, facility_network=None, provider_specialty=None, consent_signed_at=None, notice_given_at=None, appointment_scheduled_date=None, service_date=None,
        billed_to_patient=None, in_network_cost_share=None, urgent_unforeseen=None, no_in_network_provider_available=None, good_faith_estimate_total=None, total_billed_charges=None, initial_bill_date=None, today=None):
    cov = norm(coverage).replace(" ", "_").lower()
    if cov in ("uninsured", "self_pay", "selfpay", "self_pay_uninsured"):
        return _gfe(rules, good_faith_estimate_total, total_billed_charges, initial_bill_date, today)
    if cov in ("medicare", "medicaid", "tricare", "va", "tricare_va", "medicare_advantage"):
        return dict(protected=None, why=["The sections loaded here cover group health plans and individual health insurance only. They do not decide a %s bill." % coverage], citations=["45 CFR 149.410(a)", "45 CFR 149.420(a)"])
    if cov not in ("insured", "private", "commercial", "group", "marketplace", "employer"):
        raise LookupErr("coverage must be 'insured' (group or individual plan) or 'self_pay', got %r" % (coverage,))
    svc = norm(service_type).replace(" ", "_").lower()
    svc = {"er": "emergency", "nonemergency": "non_emergency", "scheduled": "non_emergency"}.get(svc, svc)
    if svc not in ("emergency", "post_stabilization", "non_emergency", "air_ambulance", "ground_ambulance"):
        raise LookupErr("service_type must be emergency, post_stabilization, non_emergency, air_ambulance or ground_ambulance, got %r" % (service_type,))
    pn, fn = network(provider_network, "provider_network"), network(facility_network, "facility_network")
    dos = parse_date(service_date) if service_date else None
    kind, urgent, none_avail = ancillary_kind(provider_specialty), flag(urgent_unforeseen, "urgent_unforeseen"), flag(no_in_network_provider_available, "no_in_network_provider_available")
    billed, share = opt(billed_to_patient, "billed_to_patient"), opt(in_network_cost_share, "in_network_cost_share")
    if dos and dos < "2022-01-01":
        return dict(protected=False, why=["The rules apply to plan years that begin on or after January 1, 2022."], citations=["45 CFR 149.410(f)", "45 CFR 149.420(j)"])
    protected, why, cites, waive = None, [], [], None
    if svc == "ground_ambulance":
        why = ["The rule text loaded here covers air ambulances only (45 CFR 149.440). State law may cover ground ambulances. Not checked here."]
    elif pn is None:
        why = ["Is the billing provider in the plan's network? The EOB says so. The rule only applies to out-of-network bills."]
    elif pn == "in":
        protected, why = False, ["The billing provider is in network, so the surprise billing ban is not the issue. The plan contract and the EOB set what the patient owes."]
    elif svc == "air_ambulance":
        protected, why, cites = True, ["An out-of-network air ambulance may only bill the in-network cost share."], ["45 CFR 149.440(a)", "45 CFR 149.130(b)"]
    elif svc == "emergency":
        protected, waive = True, False
        why = ["Emergency care. An out-of-network hospital or doctor may only bill the in-network cost share. No form can waive this for the emergency care itself."]
        cites = ["45 CFR 149.410(a)", "45 CFR 149.110(b)(3)"]
    elif svc == "post_stabilization" or fn == "in":
        waive, why = consent_check(kind, urgent, none_avail, notice_given_at, consent_signed_at, appointment_scheduled_date, dos)
        protected = None if waive is None else not waive
        cites = ["45 CFR 149.410(b)", "45 CFR 149.110(c)(2)(ii)"] if svc == "post_stabilization" else []
        cites += ["45 CFR 149.420(a)", "45 CFR 149.420(b)" if waive is False and (kind or urgent or none_avail) else "45 CFR 149.420(c)"]
        why.insert(0, "Follow-up care in the same emergency visit still counts as emergency care unless every consent rule is met." if svc == "post_stabilization" else "Out-of-network provider at an in-network facility.")
        if waive and svc == "post_stabilization":
            protected = None
            why.append("The timing is met, but 45 CFR 149.410(b) has more conditions, such as being well enough to travel and to consent. Check them.")
    elif fn == "out":
        protected, why, cites = False, ["Non-emergency care at an out-of-network facility is not covered by 45 CFR 149.420, which protects visits at in-network facilities."], ["45 CFR 149.420(a)"]
    else:
        why = ["Is the facility in the plan's network? Pass facility_network."]
    out = dict(protected=protected, ancillary_service=bool(kind), consent_can_waive=waive, why=why, citations=cites)
    if protected:
        out["most_the_patient_can_be_billed"] = "the in-network cost share"
        if share is not None:
            out["in_network_cost_share"] = usd(share)
        if share is not None and billed is not None:
            out.update(billed_to_patient=usd(billed), billed_above_limit=usd(max(billed - share, Decimal(0))), violation=billed > share)
        out["next_step"] = "Tell the biller the bill breaks the rule, ask the plan to reprocess the claim at in-network cost sharing, and call the %s." % HELP_DESK
        if share is None:
            out["note"] = "Pass in_network_cost_share (reprice the allowed amount with recompute_eob_cost_sharing) and billed_to_patient to get the dollar excess."
    return out


def _gfe(rules, gfe, billed, first_bill, today):
    r = rules["no_surprises_act_ppdr"]
    limit, window = Decimal(str(r["threshold_usd_over_good_faith_estimate"])), r["dispute_window_calendar_days_from_initial_bill"]
    cites = ["45 CFR 149.610", "45 CFR 149.620(a)(2)(ii)", "45 CFR 149.620(b)(1)"]
    if gfe is None or billed is None:
        return dict(protected=None, why=["Pass good_faith_estimate_total and total_billed_charges for one provider or facility. Each one is tested on its own."], citations=cites, threshold_usd=float(limit))
    over = money(billed, "total_billed_charges") - money(gfe, "good_faith_estimate_total")
    hit = over >= limit
    out = dict(protected=hit, violation=hit, over_estimate_usd=usd(over), threshold_usd=float(limit), citations=cites,
               why=["Total billed charges are $%.2f over the Good Faith Estimate of this provider. The line is $%d or more over." % (over, limit) if over > 0 else "The bill is not over the estimate."])
    if first_bill:
        last = datetime.strptime(parse_date(first_bill, "initial_bill_date"), "%Y-%m-%d") + timedelta(days=window)
        out["last_day_to_start_dispute"] = last.strftime("%Y-%m-%d")
        if today:
            out["still_in_time"] = parse_date(today, "today") <= out["last_day_to_start_dispute"]
    if hit:
        out["next_step"] = "Start the federal patient-provider dispute within %d calendar days of getting the first bill. The fee is $%d. Help: %s." % (window, r["administrative_fee_usd"], HELP_DESK)
    return out


# ---------------------------------------------------------------- balances
def reconcile(eob_patient_responsibility, billed_balance, payments=None, secondary_paid=None, secondary_patient_responsibility=None, denials=None):
    """What is still owed after the plan(s) and every payment the patient can prove."""
    primary, billed = money(eob_patient_responsibility, "eob_patient_responsibility"), money(billed_balance, "billed_balance")
    issues, zero = [], Decimal(0)
    s_paid, s_left = opt(secondary_paid, "secondary_paid"), opt(secondary_patient_responsibility, "secondary_patient_responsibility")
    if s_paid is not None and s_left is not None and abs(primary - s_paid - s_left) > Decimal("0.01"):
        raise LookupErr("the second insurer's figures do not add up: %s left by the first plan, %s paid, %s left for the patient" % (primary, s_paid, s_left))
    owed = s_left if s_left is not None else primary - s_paid if s_paid is not None else primary
    cob = primary - owed
    seen, paid, uncredited = set(), zero, zero
    for i, p in enumerate(as_list(payments or [], "payments")):
        amt = abs(money(p.get("amount"), "payments[%d].amount" % i))
        ref = str(p.get("receipt_number") or "").strip().upper()
        if ref and ref in seen:
            continue
        seen.add(ref)
        credited, moved = flag(p.get("credited_on_bill"), "credited_on_bill"), flag(p.get("moved_to_other_account"), "moved_to_other_account")
        if credited is None and moved is None:
            raise LookupErr("payments[%d] needs credited_on_bill: true if the bill already subtracts it, false if not" % i)
        paid += amt
        if moved or credited is False:
            uncredited += amt
            kind = "misapplied_payment" if moved else "uncredited_deposit" if "DEPOSIT" in norm(p.get("kind")) else "uncredited_payment"
            issues.append(dict(issue=kind, amount=usd(amt), why="The patient paid $%.2f%s, but this balance does not subtract it%s." % (
                amt, " (receipt %s)" % ref if ref else "", ". It was moved to another account" if moved else "")))
    co = zero
    for i, x in enumerate(as_list(denials or [], "denials")):
        amt, group = abs(money(x.get("amount"), "denials[%d].amount" % i)), norm(x.get("code"))[:2]
        if group not in ("CO", "PR", "OA", "PI"):
            raise LookupErr("denials[%d].code needs its group, such as CO-197 or PR-204" % i)
        if group == "PR":
            issues.append(dict(issue="denial_is_patient_responsibility", amount=usd(amt), why="%s puts this amount on the patient. It should already be inside the EOB amount." % x["code"]))
        else:
            co += amt
    correct = owed - paid
    over = billed - max(correct, zero)
    rest = over - uncredited
    if cob > 0 and rest > Decimal("0.01"):
        a = min(cob, rest)
        issues.append(dict(issue="secondary_insurer_ignored", amount=usd(a), why="The second insurer paid $%.2f. The balance still shows the amount before that." % cob))
        rest -= a
    if co > 0 and rest > Decimal("0.01"):
        a = min(co, rest)
        issues.append(dict(issue="provider_fault_denial_billed", amount=usd(a), why="The plan denied $%.2f with a CO group code. CO means the provider absorbs it. It cannot be put on the patient." % co))
        rest -= a
    if rest > Decimal("0.01"):
        issues.append(dict(issue="billed_above_eob", amount=usd(rest), why="The balance is above what the EOB says the patient owes. Usual cause: the contractual write-off (CO-45) was not posted in full."))
    ok = abs(billed - max(correct, zero)) <= Decimal("0.01") and correct >= 0
    return dict(correct_balance=usd(max(correct, zero)), billed_balance=usd(billed), overbilled=usd(max(over, zero)), refund_due=usd(max(-correct, zero)), balance_is_correct=ok,
                steps=dict(eob_patient_responsibility=usd(primary), minus_second_insurer=usd(cob), minus_patient_payments=usd(paid)), issues=issues,
                note="Trusts the EOB amount you passed. Use the newest EOB, and check its math with recompute_eob_cost_sharing.")


def recompute(lines, deductible, deductible_met_before, oop_max, oop_met_before, coinsurance_percent, er_copay=None):
    """Redo the cost sharing of one claim, in EOB line order, from the allowed amounts."""
    D0, cent = Decimal(0), Decimal("0.01")
    ded, dmet, omax, omet = (money(v, n) for v, n in ((deductible, "deductible"), (deductible_met_before, "deductible_met_before"), (oop_max, "oop_max"), (oop_met_before, "oop_met_before")))
    pct = money(str(coinsurance_percent).replace("%", ""), "coinsurance_percent")
    if not 0 <= pct <= 100:
        raise LookupErr("coinsurance_percent must be the patient's share from 0 to 100, for example 20")
    if 0 < pct < 1:
        raise LookupErr("coinsurance_percent is a percent, not a fraction. Write 20 for 20 percent.")
    copay = opt(er_copay, "er_copay")
    dleft, oleft = max(ded - dmet, D0), max(omax - omet, D0)
    start = (dleft, oleft)
    rows, total, printed, have = [], D0, D0, True
    sums = {"deductible": [D0, D0], "copay": [D0, D0], "coinsurance": [D0, D0]}
    on_billed = False
    for i, l in enumerate(as_list(lines, "lines")):
        allowed = money(l.get("allowed"), "lines[%d].allowed" % i)
        denied = str(l.get("denial_code") or "").strip().upper()
        cp = dd = co = extra = D0
        if denied:
            allowed = D0
            extra = money(l.get("not_covered", l.get("billed")), "lines[%d].not_covered" % i) if denied.startswith("PR") else D0
        elif flag(l.get("er_copay_applies"), "er_copay_applies"):
            if copay is None:
                raise LookupErr("er_copay is needed because line %d uses the ER copay" % (i + 1))
            cp = min(copay, allowed, oleft)
        else:
            dd = min(allowed, dleft, oleft)
            co = min(((allowed - dd) * pct / 100).quantize(cent, rounding=ROUND_HALF_UP), oleft - dd)
        dleft, oleft = dleft - dd, oleft - cp - dd - co
        owe = cp + dd + co + extra
        total += owe
        row = dict(line=l.get("line", i + 1), allowed=usd(allowed), deductible=usd(dd), copay=usd(cp), coinsurance=usd(co), patient_owes=usd(owe))
        for k, v in (("deductible", dd), ("copay", cp), ("coinsurance", co)):
            sums[k][0] += v
            sums[k][1] += opt(l.get("printed_" + k), "printed_" + k) or D0
        pr = opt(l.get("printed_you_owe"), "printed_you_owe")
        if pr is None:
            have = False
        else:
            printed += pr
            row["printed_you_owe"], row["difference"] = usd(pr), usd(pr - owe)
        b, pc = opt(l.get("billed"), "billed"), opt(l.get("printed_coinsurance"), "printed_coinsurance")
        if b is not None and pc and b > allowed and not denied and abs(pc - (b - dd - cp) * pct / 100) <= Decimal("0.02") and pc - co > cent:
            on_billed = True
        rows.append(row)
    out = dict(correct_patient_responsibility=usd(total), lines=rows, deductible_left_before=usd(start[0]), oop_left_before=usd(start[1]))
    if have and rows:
        over, why = printed - total, []
        if over > cent:
            if start[1] <= 0:
                why.append("oop_max_already_met: the out-of-pocket maximum was met before this claim, so the patient owes nothing on covered care")
            elif printed > start[1] + cent and total >= start[1] - cent:
                why.append("oop_max_exceeded: cost sharing went past the out-of-pocket maximum")
            if sums["deductible"][1] > start[0] + cent:
                why.append("deductible_over_applied: $%.2f was taken but only $%.2f was left" % (sums["deductible"][1], start[0]))
            if on_billed:
                why.append("coinsurance_on_billed: the percentage was taken from the billed amount, not the allowed amount")
        out.update(printed_patient_responsibility=usd(printed), eob_overcharge=usd(max(over, D0)), eob_math_ok=abs(over) <= Decimal("0.03"), reasons=why)
    return out
