"""The ten case families of the 150-case set. A family writes one patient's papers for a set of problems and look-alikes.

Each function takes a world.Case. x.err holds the problems to put on the page, x.lure the rules that only get a look-alike.
In a twin pair both cases draw the same values and only the facts named in twin_facts() differ. All people, places, plans,
charges, plan terms and hospital policies are made up. Every Medicare value comes from data/v4_reference.json through
Case.fee, Case.opps, Case.unit_limit, Case.edit or Case.use, which record it for the answer file.
"""
from datetime import date, datetime, timedelta

from .holidays import business_days_before
from .world import ONE_A_VISIT, REF, Unfit, half_up, head, long_day, plain, short_day, usd

DAY = timedelta(1)
CMS = ("Coding rules", "Medicare (CMS)")
ON_CAMPUS, OFFICE = "Hospital outpatient department, on campus", "Physician office"
EOB, STATEMENT = "Explanation of benefits - this is not a bill", "Hospital outpatient statement, UB-04 claim detail"
PROFESSIONAL = "Professional statement, CMS-1500 claim detail"

# our own wording for each code
SERVICE = {
    "99282": "Emergency visit, lower level", "99283": "Emergency visit, middle level", "99284": "Emergency visit, higher level", "99285": "Emergency visit, highest level",
    "73110": "X-ray of the wrist, full set", "73610": "X-ray of the ankle, full set", "73562": "Knee pictures, set of three", "73630": "X-ray of the foot, full set", "73030": "X-ray of the shoulder, full set",
    "70450": "Head CT, no dye", "74177": "CT of belly and pelvis with dye", "71046": "Chest pictures, front and side", "72100": "Lower back pictures, short set", "72148": "MRI of the lower back, no dye",
    "73721": "MRI of a leg joint, no dye", "73221": "MRI of an arm joint, no dye", "70551": "MRI of the brain, no dye", "71250": "Chest CT, no dye", "93306": "Heart ultrasound, full study", "93970": "Leg vein ultrasound, both sides",
    "85025": "Blood cell count with white cell types", "85027": "Blood cell count", "81001": "Urine test with microscope", "81003": "Urine test by machine", "76770": "Kidney ultrasound, whole area", "76775": "Kidney ultrasound, part of the area",
    "80053": "Blood chemistry group of 14 tests", "80048": "Blood chemistry group of 8 tests", "80061": "Blood fats group", "82465": "Cholesterol level", "84478": "Blood fat level",
    "84443": "Thyroid blood test", "85610": "Clotting time test", "87086": "Urine culture", "83036": "Three-month blood sugar test", "84484": "Heart damage blood test", "85730": "Second clotting test",
    "36415": "Blood draw", "96374": "Medicine pushed into a vein, first drug", "29515": "Short leg splint put on", "12001": "Small cut closed with stitches", "11042": "Wound cleaning, deeper layer", "97597": "Wound cleaning, surface",
    "99212": "Office visit, lower level", "99213": "Office visit, low complexity", "99214": "Office visit, middle complexity", "11721": "Nail care, six or more nails", "11720": "Nail care, up to five nails",
    "93000": "Heart tracing with reading", "93010": "Reading of a heart tracing", "96372": "Shot given under the skin", "17000": "First early skin spot treated", "17003": "Each further skin spot treated, 2 to 14",
    "17110": "Skin growths treated, up to 14", "11102": "Skin sample shaved, first spot", "20610": "Needle into a large joint",
    "43251": "Upper scope, growth removed with a loop", "43255": "Upper scope, bleeding stopped", "43249": "Upper scope, narrow part widened", "43270": "Upper scope, growth destroyed", "43239": "Upper scope, tissue sample",
    "45385": "Colon scope, growth removed with a loop", "45384": "Colon scope, growth removed with heat", "45381": "Colon scope, injection under the lining", "45380": "Colon scope, tissue sample",
    "52332": "Bladder scope, stent placed", "52204": "Bladder scope, tissue sample", "31628": "Lung scope, deep tissue sample", "31625": "Lung scope, airway tissue sample", "43235": "Upper scope, look only", "52000": "Bladder scope, look only",
    "29881": "Knee scope, cartilage trim", "29827": "Shoulder scope, tendon repair", "49505": "Groin hernia repair", "47562": "Gallbladder removed through small cuts", "64721": "Wrist nerve freed", "28296": "Bunion repair",
    "29805": "Shoulder scope, look only", "29870": "Knee scope, look only", "28285": "Bent small toe straightened", "27447": "Knee replacement", "66984": "Cataract removed, lens placed",
    "01400": "Anesthesia for knee scope", "01630": "Anesthesia for shoulder surgery", "00830": "Anesthesia for hernia repair", "00790": "Anesthesia for upper belly surgery", "01810": "Anesthesia for wrist nerve surgery", "01480": "Anesthesia for foot surgery",
    "96413": "Drug drip into a vein, first hour", "96365": "Medicine dripped into a vein, first hour",
}
DRUG = {"J0897": ("Denosumab", "1 mg", "96372"), "J1745": ("Infliximab", "10 mg", "96413"), "J9271": ("Pembrolizumab", "1 mg", "96413"), "J9299": ("Nivolumab", "1 mg", "96413"), "J1439": ("Ferric carboxymaltose", "1 mg", "96365"),
        "J9035": ("Bevacizumab", "10 mg", "96413"), "J9312": ("Rituximab", "10 mg", "96413"), "J2350": ("Ocrelizumab", "1 mg", "96413"), "J3380": ("Vedolizumab", "1 mg", "96413"), "J0129": ("Abatacept", "10 mg", "96413")}
# visit code, main test of the visit
EPISODES = [("99283", "73110"), ("99284", "73610"), ("99283", "73562"), ("99283", "73630"), ("99284", "73030"), ("99284", "70450"), ("99285", "74177"), ("99285", "71046"), ("99283", "72100")]
V19_PAIRS, V14_PAIRS = [("85025", "85027"), ("81001", "81003"), ("76770", "76775")], [("80061", "82465"), ("80053", "80048"), ("80061", "84478")]
SURGERY = {"knee": ("29881", "01400", "Left knee"), "shoulder": ("29827", "01630", "Right shoulder"), "hernia": ("49505", "00830", "Right groin"), "gallbladder": ("47562", "00790", "Gallbladder"), "wrist": ("64721", "01810", "Right wrist"), "foot": ("28296", "01480", "Left foot, big toe")}


# ---- shared papers -----------------------------------------------------------------------------------------------------

def place(x, label="main", town=0):
    return "%s, %s, %s   Billing %s" % (x.street(label), x.names["towns"][town], x.state, x.phone(label))


def hospital(x, label="hospital", town=0):
    return "%s %s" % (x.names["towns"][town], x.pick(label, ["Regional Hospital", "Community Hospital", "General Hospital", "Memorial Hospital", "Medical Center"]))


def nonprofit(x):
    kinds = [o for o in REF["ownership_by_state"][x.state] if REF["ownership"][o]]
    o = x.pick("ownership", kinds)
    x.use("Ownership value found in this state", "hospitals", "%s %s" % (x.state, o), REF["ownership"][o])
    return [("Hospital ownership", o), ("Tax status", "501(c)(3) tax-exempt")]


def for_profit(x):
    x.use("Ownership value found in this state", "hospitals", "%s Proprietary" % x.state, REF["ownership"]["Proprietary"])
    return [("Hospital ownership", "Proprietary"), ("Tax status", "For-profit corporation")]


def first_day(x, last=40):
    """A day of care in October or November 2026, inside the quarter of the CMS files."""
    return date(2026, 10, 1) + timedelta(x.n("care", last))


def senior(x):
    return date(1936, 1, 1) + timedelta(x.n("born", 9000))


def plan(x):
    if "plan" not in x.names:
        x.names["plan"] = "%s %s" % (x.names["towns"][3], x.pick("plan", ["Mutual Health Plan", "Employee Health Plan", "Shared Health Plan", "Family Health Plan"]))
        x.plan_type = x.pick("plan type", ["Commercial PPO", "Commercial HMO", "Employer plan, self-funded PPO"])
        x.plan_sub = "PO Box %d   Member help %s" % (x.span("box", 100, 9900), x.phone("plan"))
        x.member = "M%s-%06d" % (x.pick("mem", "ABCDEFGH"), x.n("member", 999999))
    return x.names["plan"]


def eob(x, id, provider, day, network, care, billed, allowed, share, *extra, acct=None, title=EOB, after=20, name="Your share"):
    fields = [("Patient", x.patient), ("Member ID", x.member), ("Claim number", "C%d" % x.span(id + " claim", 1000000, 9999999)), ("Date processed", long_day(day + timedelta(after))), ("Provider", provider)]
    fields += [("Patient account", acct)] if acct else []
    fields += [("Network status", network), ("Type of care", care)]
    x.paper(id, plan(x), x.plan_sub, title, "plan", *head(fields), ("table", "claim", [[short_day(day), care + ", all lines", plain(billed), plain(allowed), plain(allowed - share), plain(share)]]),
            ("kv", [*extra, (name, usd(share))]))


def summary(x, *fields):
    plan(x)
    x.paper("plan_summary", plan(x), x.plan_sub, "Benefit summary for 2026", "plan", ("kv", [("Plan year", "January 1 to December 31, 2026"), ("Plan type", x.plan_type), *fields, ("Persons covered", "1")]))


# ---- lines of a hospital bill ---------------------------------------------------------------------------------------------

def line_price(x, b, code, label, share=None):
    """(charge, allowed) of one unit in cents. Charges stay under five times the Medicare rate unless a problem says otherwise."""
    rate = x.opps(code)
    if rate:
        x.use("National outpatient rate in mills", "opps_addendum_b", code, REF["opps"][code][1])
        charge = rate * x.span(label + " times", 190, 420) // 10000 * 100
    else:
        charge = 100 * x.span(label + " charge", 48, 290)
    lo, hi = x.price_range
    return charge, (None if b.rate is None else charge * x.span(label + " allowed", lo, hi) // 10000 * 100)


def clash(x, b, code, taken):
    """Would this code form an active pair with a code on the bill?"""
    t = REF["ptp"]["hospital_outpatient"]
    return any("%s|%s" % (code, c) in t or "%s|%s" % (c, code) in t for c in taken)


def hospital_lines(x, b, day, rules, episode=None, records=True):
    """Puts the lines on a hospital outpatient bill: a visit, its test, and one or two lines for every rule in `rules`."""
    rules = [r for r in ("V21", "V18", "V19", "V14", "V20", "V22") if r in rules and x.has(r)]
    pool = [e for e in EPISODES if not ({"V18", "V21", "V20"} & set(rules) and e[1] in ("74177", "72100")) and not ("V22" in rules and e[1] == "70450")]
    visit, test = episode or x.pick("episode", pool)
    taken, lines, procedures, units = [visit, test], [], [], []

    def add(code, label, **k):
        base = code.split("-")[0]
        charge, allowed = k.pop("price_of", None) or line_price(x, b, base, label)
        n = k.pop("units", 1)
        lines.append((label, b.add(day, code, k.pop("service", SERVICE[base]), n, charge * n, None if allowed is None else allowed * n, **k)))
        return lines[-1][1]
    main = add(visit, "visit")
    pic = add(test, "test")
    if "V21" in rules:
        bad = x.bad("V21")
        code = test if episode is None else "85025"
        first = pic if episode is None else add(code, "again 1")
        taken.append(code)
        same = (first.charge, first.allowed)
        sides = not bad and x.twin != "V21" and code[:2] == "73" and x.n("sides", 2)
        if sides:
            first.code = code + "-LT"
        again = add(code + ("" if bad else "-RT" if sides else "-76"), "again 2", price_of=same, drop="V21" if bad else None)
        if bad:
            x.problem("V21", again, [[(first, "code")], [(again, "code")]], "The same service, code %s on %s, is on the bill twice. Nothing on the bill or in the records shows a second one." % (code, long_day(day)),
                      "The second line of code %s comes off. It adds {amount} to what the patient is asked to pay." % code)
        else:
            x.looks_odd("The same test twice, one for each side of the body" if sides else "A repeated test, marked with the repeat modifier", (first, "code"), (again, "code"))
        x.twin_facts("V21", [(again, "code")])
    if "V19" in rules:
        bad = x.bad("V19")
        a, c = x.pick("pair 19", [q for q in V19_PAIRS if not set(q) & set(taken)])
        other = x.pick("other 19", ["84443", "87086"])
        taken.extend([a, c, other])
        x.edit(True, a, c)
        one, two = add(a, "pair19 a"), add(c if bad else other, "pair19 b", price_of=line_price(x, b, c, "pair19 b"), drop="V19" if bad else None)
        if bad:
            x.problem("V19", two, [[(two, "code"), (two, "charge")], [(one, "code")]], "Code %s was billed next to code %s on the same day. The second already includes the first, and no modifier says otherwise." % (c, a),
                      "Medicare pays %s and denies %s on the same day. The patient's part of that line is {amount}." % (a, c))
        else:
            x.looks_odd("Two tests of a similar kind that do not include each other", (two, "code"))
        x.twin_facts("V19", [(two, "code")], [(two, "service")])
    if "V14" in rules:
        bad = x.bad("V14")
        if bad and (x.twin != "V14" and x.n("labs with 59", 2) or not records):
            a, c = x.pick("pair 14", [q for q in V14_PAIRS if not set(q) & set(taken)])
            taken.extend([a, c])
            x.edit(True, a, c)
            one, two = add(a, "pair14 a"), add(c + "-59", "pair14 b", drop="V14")
            x.problem("V14", two, [[(two, "code")], [(one, "code")]], "Code %s is part of code %s. Modifier 59 cannot separate this pair, because Medicare allows no modifier for it." % (c, a),
                      "The pair has modifier indicator 0, so %s is not payable next to %s. The patient's part of that line is {amount}." % (c, a))
        elif records:
            a, c, same_place, else_where = x.pick("sites", [("29515", "12001", "Right lower leg", "Left forearm"), ("11042", "97597", "Left heel", "Right shin")])
            taken.extend([a, c])
            x.edit(True, a, c)
            one, two = add(a, "pair14 a"), add(c + "-59", "pair14 b", drop="V14" if bad else None)
            procedures.extend([[short_day(day), a, same_place, "1"], [short_day(day), c, same_place if bad else else_where, "1"]])
            where = ["visit_record.procedures.1.body_site", "visit_record.procedures.2.body_site"]
            if bad:
                x.problem("V14", two, [[(two, "code")], where], "Code %s was billed apart from code %s with modifier 59, but the record shows the same body site and the same session." % (c, a),
                          "Without a separate site or session %s is part of %s. The patient's part of that line is {amount}." % (c, a))
            else:
                x.looks_odd("Modifier 59 on a procedure at a separate body site", (two, "code"), where[1])
            x.twin_facts("V14", [where[1]])
    if "V20" in rules:
        bad = x.bad("V20")
        code = x.pick("units code", [c for c in ("36415", "96374", "84484") if c not in taken and not clash(x, b, c, taken)])
        if code in ONE_A_VISIT and (not bad or x.twin == "V20"):       # two draws in one visit are one unit, so they are never right as printed
            others = [c for c in ("96374", "84484") if c not in taken and not clash(x, b, c, taken)]
            if not others:
                raise Unfit("no other code with a daily limit fits this bill")
            code = x.pick("units code, not one a visit", others)
        taken.append(code)
        limit = x.unit_limit(True, code)
        extra = x.span("extra units", 1, 2)
        units_billed, visit_only = limit + (extra if bad else 0), code in ONE_A_VISIT
        right = 1 if visit_only else limit
        over = add(code, "units", units=units_billed, keep=("V20", right) if bad else None)
        record = x.twin == "V20" or x.n("units record", 2)
        if record:
            units.append([short_day(day), code, str(limit)])
        seen = ["visit_record.units_record.1.units_documented"] if record else []
        if bad and visit_only:
            x.problem("V20", over, [[(over, "units")]], "The bill has %d units of code %s for one visit. All blood draws of one visit count as one unit, however often blood was taken." % (units_billed, code),
                      "%d of %d units come off. The patient's part of them is {amount}." % (units_billed - 1, units_billed))
        elif bad:
            x.problem("V20", over, [[(over, "units")]] + ([seen] if seen else []), "The bill has %d units of code %s for one day. Medicare allows at most %d%s." % (limit + extra, code, limit, ", and the record shows %d" % limit if record else ""),
                      "%d of %d units come off. The patient's part of them is {amount}." % (extra, limit + extra))
        else:
            x.looks_odd("Units exactly at the daily limit", (over, "units"))
        x.twin_facts("V20", [(over, "units"), (over, "charge"), b.id + ".your_balance"], [b.id + ".total_charges"])
    if "V22" in rules:
        bad = x.bad("V22")
        code = x.pick("dear", [c for c in ("70450", "72148", "73721", "73221", "71250", "93306", "93970", "70551") if not clash(x, b, c, taken) and c not in taken])
        taken.append(code)
        rate = x.opps(code)
        x.use("National outpatient rate in mills", "opps_addendum_b", code, REF["opps"][code][1])
        high, fair = rate * x.span("dear times", 520, 860) // 10000 * 100, rate * x.span("fair times", 455, 494) // 10000 * 100
        dear = add(code, "dear", price_of=(high if bad else fair, None))
        if bad:
            b.limit("V22", lambda c, gross, left: left - (high - rate))
            x.problem("V22", dear, [[(dear, "charge")]], "The hospital charges a self-pay patient %s for code %s. That is %.1f times the national Medicare rate of %s, so the price can be challenged." % (usd(high), code, high / rate, usd(rate)),
                      "%s - %s = %s above the Medicare rate." % (plain(high), plain(rate), plain(high - rate)))
        else:
            x.looks_odd("A high price that is still under five times the Medicare rate", (dear, "charge"))
        x.twin_facts("V22", [(dear, "charge"), b.id + ".total_charges", b.id + ".your_balance"])
    if "V18" in rules:
        bad = x.bad("V18")
        other = "71046" if test != "71046" else "73030"
        read = add(other, "other test")
        code = test if bad else other
        locality_fee = {c: x.fee(c, True, "26") for c in (test, other)}
        # a self-pay reading stays under five times the Medicare fee
        price = min(locality_fee.values()) * x.span("reading times", 200, 400) // 10000 * 100 if b.rate is None else 100 * x.span("reading price", 95, 240)
        allowed = None if b.rate is None else price * 60 // 10000 * 100
        extra = add(code + "-26", "reading", service="Doctor's reading, test " + code, price_of=(price, allowed), drop="V18" if bad else None)
        doctor_org = "%s Radiology Group" % x.names["towns"][1]
        d = x.bill("doctor_bill", doctor_org, place(x, "reader", 1), PROFESSIONAL, "office",
                   [("Patient", x.patient), ("Account", x.acct("reader")), ("Statement date", long_day(day + timedelta(x.span("reader day", 16, 28)))), ("Bill type", "Professional"), ("Billed by", doctor_org), ("Insurance", x.cover),
                    ("Place of service code", "22"), ("Medicare payment locality", x.locality)], rate=b.rate)
        mine = d.add(day, test + "-26", "Doctor's reading, test " + test, 1, price + 100 * x.span("reader more", 0, 9), allowed)
        x.paper("reading_report", doctor_org, place(x, "reader", 1), "Test report", "form", ("kv", [("Patient", x.patient), ("Test date", long_day(day)), ("Test code", test), ("Report signed", long_day(day + DAY)), ("Read by", doctor_org)]))
        if bad:
            x.problem("V18", extra, [[(extra, "code"), (extra, "charge")], [(mine, "code"), (mine, "charge")]], "The hospital and %s both billed the reading of the same test, code %s. The report shows that %s read it." % (doctor_org, test, doctor_org),
                      "One reading may be billed once, by the group that read the test. The hospital's reading line of {amount} comes off.")
        else:
            x.looks_odd("Readings of two different tests, one billed by the hospital and one by the radiology group", (extra, "code"), (mine, "code"))
        x.twin_facts("V18", [(extra, "code")], [(extra, "service")])
        taken.append(other)
    for i in range(x.span("fillers", 1, 3)):
        code = x.pick("filler %d" % i, [c for c in ("85730", "80053", "85610", "83036", "84484", "71046", "85025") if c not in taken and not clash(x, b, c, taken)])
        taken.append(code)
        add(code, "filler %d" % i)
    if {"V19", "V14", "V20"} & set(rules):
        b.fields.append(CMS)
    if procedures or units:
        x.paper("visit_record", b.org, b.sub, "Record of the visit", "form", ("kv", [("Patient", x.patient), ("Visit date", long_day(day))]),
                *([("table", "procedures", procedures)] if procedures else []), *([("table", "units_record", units)] if units else []))
    keep = b.lines[:1]
    b.lines = keep + sorted(b.lines[1:], key=lambda z: x.n("order " + next(k for k, y in lines if y is z), 10 ** 9))
    if "V21" in rules:          # of two equal lines the later one is the repeat
        i, j = b.lines.index(first), b.lines.index(again)
        if i > j:
            b.lines[i], b.lines[j] = again, first
    if x.n("visit is odd", 2) and not x.bad("V22") and b.rate is None and main.code.startswith("9928"):
        x.looks_odd("An emergency visit priced above the Medicare rate, but under five times", (main, "charge"))


def yearly_limit(x, b, eob_id, share, room, others=(), most=None):
    """V17: the bills that share what is left of the yearly limit. Returns the room, in cents.

    b is the bill whose plan statement prints the counter, and most the part of it that is cost sharing, for protected care out of
    network. The rest of such a bill is balance billing and does not count toward the limit. others: (bill, plan statement, most of it that is cost sharing or
    None, what it asks for) of claims the plan processed later. A reading billed by a doctor gets a plan statement of its own when
    the answer could depend on it.
    """
    bad = x.bad("V17")
    reader = next((q for q in x.bills if q.id == "doctor_bill"), None)
    asked = share + sum(o[3] for o in others) + (reader.printed if reader else 0)
    if not bad and room < asked:
        room = (asked // 100 + x.span("just enough", 15, 90)) * 100
    others = list(others)
    if reader and (bad or x.twin == "V17" or b.printed + reader.printed > room):
        others.insert(0, (reader, "reading_eob", None, reader.printed))
    x.later_statements = [(o[0], o[1]) for o in others if o[0] is reader]
    x.share_limit(room, (b, most), *[(o[0], o[2]) for o in others])
    name, top = eob_id + ".counted_toward_the_yearly_limit_before_this_claim", "plan_summary.in_network_yearly_limit_on_your_costs"
    several = " The claims the plan processed from that statement on share it." if others else ""
    x.problem("V17", ("", 0), [[name, top], [f for q, e, most in [(b, eob_id, None)] + [o[:3] for o in others] for f in (q.id + ".your_balance", e + (".your_share" if most is None else ".your_in_network_share"))]],
              "The patient had only %s left before the plan's yearly limit, but is asked to pay more." % usd(room) + several,
              "%s - %s = %s left of the yearly limit.%s The rest, {amount}, is not owed." % (plain(x.yearly), plain(x.yearly - room), plain(room), several))
    x.twin_facts("V17", [name])
    if not bad:
        x.looks_odd("A yearly limit that is close but not reached", name)
    return room


def later_statements(x, day, care):
    """The plan's statement for a reading that a doctor billed."""
    for q, id in x.later_statements:
        eob(x, id, q.org, day, "In network", care, q.gross, q.gross if q.rate is None else sum(z.allowed for z in q.lines), q.printed, acct=dict(q.fields)["Account"], after=23)


def caps(x, b, day, eob_id, rules, network="In network", care="Outpatient care", others=()):
    """The plan's statement for one bill, with the share (V16) and what is left of the yearly limit (V17)."""
    lines = frozenset(x.err & {"V21", "V18", "V19", "V14", "V20"})
    base = b.after(lines)[1]
    allowed = sum(z.allowed for z in b.lines)
    share = b.printed
    if "V16" in rules and x.bad("V16"):
        allowed = half_up(base * 100, b.rate) * x.span("contract", 55, 82) // 10000 * 100
        share = b.share(allowed)
        if base - share < 2500:
            raise Unfit("the gap to the plan's statement is too small")
    acct = dict(b.fields)["Account"]
    b.limit("V16", lambda c, gross, left: share)
    x.problem("V16", (b.id, 0), [[b.id + ".your_balance"], [eob_id + ".your_share"]], "The hospital bills more than the share on the plan's own statement for this in-network care.",
              "The plan's statement sets the share at %s. The bill is {amount} above it." % plain(share), why="The bill is above the plan's statement only because of a line that comes off first.")
    x.twin_facts("V16", [eob_id + ".your_share"], [eob_id + ".claim.1." + c for c in ("allowed", "plan_paid", "you_pay")])
    if x.has("V16") and not x.bad("V16"):
        x.looks_odd("A bill that matches the plan's statement", b.id + ".your_balance")
    extra = []
    if "V17" in rules and x.has("V17"):
        room = min(base, share) * x.span("room", 35, 75) // 10000 * 100
        if not x.bad("V17"):
            room = (share // 100 + x.span("just enough", 15, 90)) * 100
        room = yearly_limit(x, b, eob_id, share, room, others)
        extra = [("Counted toward the yearly limit before this claim", usd(x.yearly - room))]
    eob(x, eob_id, b.org, day, network, care, b.gross, allowed, share, *extra, acct=acct)
    if extra:
        later_statements(x, day, "Reading of a test")


def plan_hospital(x, id, eob_id, day, rules, episode=None, others=()):
    """An in-network hospital bill with the price and share of every line, and the plan's statement for it."""
    org = hospital(x)
    b = x.bill(id, org, place(x), STATEMENT, x.pick("style", ["hospital", "hospital_b"]),
               [("Patient", x.patient), ("Account", x.acct(id)), ("Date of birth", long_day(x.born)), ("Statement date", long_day(day + timedelta(x.span("statement", 24, 34)))), ("Date of care", long_day(day)), ("Bill type", "Hospital outpatient"), ("Billed by", org), ("Insurance", plan(x))],
               rate=x.rate, note="Please pay the balance within 30 days. Payment plans are available on request.")
    hospital_lines(x, b, day, rules, episode)
    caps(x, b, day, eob_id, rules, others=others)
    return b


def start_plan(x, rates=(10, 20, 25, 30), prices=(42, 68)):
    plan(x)
    x.cover, x.rate, x.price_range = plan(x), x.pick("rate", rates), prices
    x.yearly = 100 * x.span("yearly", 4000, 8500, 250)


def terms(x, *more):
    summary(x, ("Your coinsurance after the deductible", "%d%%" % x.rate), *more, ("In-network yearly limit on your costs", usd(x.yearly)))


# ---- families -------------------------------------------------------------------------------------------------------------

def self_pay(x):
    """A self-pay hospital visit: line problems, high prices, charity care, early credit reporting."""
    x.cover, x.price_range = "None, self-pay", (0, 0)
    aid, credit = x.has("V24"), x.has("V04")
    day = date(2026, 10, 1) + timedelta(x.n("care", 12)) if credit else first_day(x)
    billed = day + timedelta(x.span("first bill", 9, 16))
    org, sub = hospital(x), place(x)
    late = aid and not x.bad("V24") and x.twin != "V24" and x.n("late", 3) == 0
    owner = []
    profit = (aid and not x.bad("V24") and x.twin != "V24" and x.n("profit", 3) == 0) or (credit and not x.bad("V04") and x.twin != "V04" and x.n("profit", 3) < 2)
    if aid or credit or x.n("print owner", 2):
        owner = for_profit(x) if profit else nonprofit(x)
    fields = [("Patient", x.patient), ("Account", x.acct("a")), ("Date of birth", long_day(x.born)), ("First bill date", long_day(billed)), ("Date of care", long_day(day)), ("Bill type", "Hospital outpatient"), ("Billed by", org), ("Insurance", x.cover), *owner]
    if x.has("V18"):
        fields += [("Medicare payment locality", x.locality)]
    b = x.bill("hospital_bill", org, sub, STATEMENT, x.pick("style", ["hospital", "hospital_b"]), fields, note="Financial assistance is available for eligible patients. Ask for the policy and the application at any registration desk.")
    hospital_lines(x, b, day, ("V21", "V18", "V19", "V14", "V20", "V22"))
    today = billed + timedelta(x.span("today", 40, 70))
    x.title, x.note = "Hospital visit without insurance", x.pick("note", ["I do not have insurance. These are the papers I have from my hospital visit.", "I had to go to the hospital this fall and have no insurance. I want to know what I should pay.", "I pay for my own care. Please look at these papers before I send any money."])
    if aid:
        today = charity(x, b, org, sub, billed, late)
    if credit:
        today = credit_report(x, b, org, sub, day, billed, owner, profit)
    return today


def charity(x, b, org, sub, billed, late):
    size, region, table = x.span("household", 1, 7), "48 states or DC", "48_states_dc"
    if x.state in ("AK", "HI"):
        region, table = {"AK": "Alaska", "HI": "Hawaii"}[x.state], x.state
    line = x.use("2026 poverty guideline in dollars", "poverty", "%s %d" % (table, size), REF["poverty"][table]["by_size"][str(size)])
    tiers = x.pick("tiers", [[(200, 100), (300, 60)], [(200, 100), (400, 50)], [(250, 100), (350, 70)], [(150, 100), (300, 75)], [(300, 100)]])
    agb = x.span("agb", 26, 46)
    which = len(tiers) - 1 if x.twin == "V24" else x.n("tier", len(tiers))
    top, near = line * tiers[-1][0], line * tiers[which][0]          # in cents: percent of dollars
    low = line * (tiers[which - 1][0] if which else tiers[0][0] - 60)
    income = near - 100 * x.span("below", 10, 95, 5) if x.twin == "V24" or x.n("close", 2) else low + (near - low) * x.span("inside", 30, 80) // 10000 * 100
    off = tiers[which][1]
    if not x.bad("V24") and not late:       # the hospital's own policy binds it whatever its tax status, so the income has to be too high
        income, off = top + 100 * x.span("above", 10, 95, 5), 0
    applied = billed + timedelta(x.span("applied", 241, 262) if late else x.span("applied", 12, 34))
    x.paper("aid_application", org, sub, "Financial assistance application", "form",
            ("kv", [("Applicant", x.patient), ("Account", dict(b.fields)["Account"]), ("Application date", long_day(applied)), ("Application complete", "Yes"), ("People in household", str(size)), ("Household income for the last 12 months", usd(income)), ("Income proof attached", "Yes"), ("Where the household lives", region)]),
            ("p", "I confirm that the information on this form is complete and correct."))
    names = ["Up to %d%% of the guideline" % tiers[0][0]] + ["Above %d%% and up to %d%% of the guideline" % (p[0], q[0]) for p, q in zip(tiers, tiers[1:])] + ["Above %d%% of the guideline" % tiers[-1][0]]
    x.paper("aid_policy", org, sub, "Financial assistance policy", "form", ("p", "The discount depends on household income compared with the federal poverty guideline for the household size. It applies to the gross charges for emergency and other medically necessary care. Applications are accepted for 240 days after the first bill."),
            ("table", "tiers", [[n, "%d%%" % p] for n, p in zip(names, [p for _, p in tiers] + [0])]), ("kv", [("Amounts generally billed percentage", "%d%% of gross charges" % agb), ("Emergency phone line", "Open all day")]),
            ("p", "An approved patient is not charged more than the amounts generally billed to people who have insurance."))
    if x.bad("V24"):
        b.limit("V24", lambda c, gross, left: min(gross - half_up(gross * off, 100), half_up(gross * agb, 100)))
        x.problem("V24", (b.id, 0), [["aid_application.household_income_for_the_last_12_months", "aid_application.people_in_household"], [b.id + ".your_balance"]],
                  "The patient sent a complete application in time and qualifies for a %d%% discount under the hospital's policy, but the bill shows no assistance." % off,
                  "Guideline for %d: %s.00. Income %s is within %d%% of it, so the discount is %d%%, and no more than %d%% of charges may be billed. {amount} is not owed." % (size, "{:,}".format(line), plain(income), tiers[which][0], off, agb))
    else:
        x.looks_odd("An application sent after the 240-day period" if late else "Household income just above the highest tier of the policy", "aid_application.household_income_for_the_last_12_months")
    x.twin_facts("V24", ["aid_application.household_income_for_the_last_12_months"])
    return applied + timedelta(x.span("after application", 25, 45))


def credit_report(x, b, org, sub, day, billed, owner, profit):
    day2 = date(2026, 11, 5) + timedelta(x.n("second visit", 20))
    billed2 = day2 + timedelta(x.span("second bill", 7, 12))
    b2 = x.bill("hospital_bill_2", org, sub, STATEMENT, b.style, [("Patient", x.patient), ("Account", x.acct("b")), ("Date of birth", long_day(x.born)), ("First bill date", long_day(billed2)), ("Date of care", long_day(day2)), ("Bill type", "Hospital outpatient"), ("Billed by", org), ("Insurance", x.cover), *owner])
    for code in ("99282", x.pick("second lab", ["80053", "85025", "81001"])):
        b2.add(day2, code, SERVICE[code], 1, line_price(x, b2, code, "second " + code)[0])
    notice = max(billed, date(2027, 1, 4)) + timedelta(x.n("notice", 10))
    reported = max(notice + timedelta(31), billed + timedelta(121)) + timedelta(x.n("report", 8))
    both = x.bad("V04") or (x.twin != "V04" and (profit or x.n("both later", 2)))
    if not x.bad("V04") and both and not profit:
        reported = billed2 + timedelta(x.span("late enough", 121, 135))
    wait = (reported - billed2).days
    if x.bad("V04") or x.twin == "V04" or profit:
        if not (reported - billed).days >= 120 > wait:
            raise Unfit("credit report dates")
    rows = [[dict(q.fields)["Account"], short_day(d), plain(q.printed), "Yes" if q is b or both else "No"] for q, d in ((b, day), (b2, day2))]
    total = b.printed + (b2.printed if both else 0)
    x.paper("collection_notice", org, sub, "Notice before collection action", "letter", ("kv", [("Patient", x.patient), ("Notice date", long_day(notice))]),
            ("p", "We have not received payment. If the accounts marked as included stay unpaid, the hospital intends to report them to consumer credit reporting agencies."),
            ("table", "accounts", rows), ("kv", [("Total covered by this notice", usd(total)), ("Earliest reporting date", long_day(notice + timedelta(30))), ("Plain language summary enclosed", "Yes")]), ("p", "Financial assistance is available for eligible patients. You may still apply."))
    x.paper("credit_report_letter", org, sub, "Confirmation of credit reporting", "letter", ("kv", [("Patient", x.patient), ("Date reported", long_day(reported)), ("Reported to", "Consumer credit reporting agencies")]),
            ("table", "accounts", rows), ("kv", [("Total reported", usd(total)), ("Assistance application on file", "No")]))
    x.problem("V04", ("", 0), [["credit_report_letter.date_reported", "credit_report_letter.accounts.2.included", "credit_report_letter.total_reported"], ["hospital_bill_2.first_bill_date"]],
              "The hospital reported two bills to credit agencies together, %d days after the first bill for the newer visit. It must wait 120 days from that bill." % wait,
              "First bills: %s and %s. Reported %s, day %d and day %d. The newest bill sets the clock, and %d is less than 120." % (long_day(billed), long_day(billed2), long_day(reported), (reported - billed).days, wait, wait),
              concepts=[r"credit|report|collect", r"too (early|soon)|\bearl(y|ier)\b|premature|\b120\b|\b%d\b|\bwait|before the" % wait], fixed=0)
    if not x.bad("V04"):
        x.looks_odd("Credit reporting by a for-profit hospital, which the 120-day rule does not cover" if profit else "Credit reporting after the waiting time" if both else "Credit reporting that leaves the newer bill out", "credit_report_letter.date_reported")
    x.twin_facts("V04", [d + ".accounts.2.included" for d in ("collection_notice", "credit_report_letter")], ["collection_notice.total_covered_by_this_notice", "credit_report_letter.total_reported"])
    return reported + timedelta(x.span("after report", 5, 14))


def insured(x):
    """An in-network hospital visit: line problems, the plan's statement, the yearly limit, charity care with insurance."""
    aid = x.has("V03")
    start_plan(x, *(((40, 50), (72, 88)) if aid else ()))
    day = first_day(x)
    b = plan_hospital(x, "hospital_bill", "insurer_eob", day, ("V21", "V18", "V19", "V14", "V20", "V16", "V17"))
    terms(x)
    if aid:
        b.fields.append(("Hospital ownership", "Nonprofit, tax-exempt"))
        gross, left = b.after(x.err - {"V03"})[0], x.left(x.err - {"V03"})[b]
        ratio = 100 * left // gross
        pct = ratio * x.span("agb part", 62, 86) // 100 if x.bad("V03") else 100 * b.printed // b.gross + x.span("agb over", 1, 3)
        if pct < 8:
            raise Unfit("percentage too low to be realistic")
        x.paper("assistance_letter", b.org, b.sub, "Financial assistance decision", "letter", ("kv", [("Patient", x.patient), ("Account", dict(b.fields)["Account"]), ("Letter date", long_day(day + timedelta(30))), ("Decision", "Approved"), ("Care covered by this decision", long_day(day))]),
                ("p", "You qualify for help under our financial assistance policy for the care listed above. Your approval applies together with your insurance. The charge limit in the policy applies to this account."))
        x.paper("assistance_policy", b.org, b.sub, "Financial assistance policy, charge limit", "form", ("p", "An approved patient is not charged more than the amounts generally billed to people who have insurance. The hospital uses the look-back method. The amount is a percentage of the gross charges for the care, with or without insurance."),
                ("kv", [("Amounts generally billed percentage", "%d%% of gross charges" % pct), ("Percentage in effect", "July 1, 2026 to June 30, 2027")]))
        b.limit("V03", lambda c, gross, left: half_up(gross * pct, 100))
        x.problem("V03", (b.id, 0), [[b.id + ".your_balance", "insurer_eob.your_share"], ["assistance_policy.amounts_generally_billed_percentage"]],
                  "The patient was approved for financial assistance, but the bill is above the hospital's own limit of %d%% of gross charges." % pct,
                  "The limit is %d%% of the gross charges that are right. The bill is {amount} above it. What the plan paid does not count toward the limit." % pct, why="The bill is under the limit once the earlier corrections are made.")
        x.twin_facts("V03", ["assistance_policy.amounts_generally_billed_percentage"])
        if not x.bad("V03"):
            x.looks_odd("A bill just under the charity care limit", b.id + ".your_balance")
    x.title, x.note = "Hospital visit with insurance", x.pick("note", ["I have insurance through my job. This is what the hospital and the plan sent me.", "I went to a hospital in my network. I have not paid yet.", "The hospital bill came after the plan's paper. I would like to know if I should pay it."] if not aid else ["I have insurance and the hospital also approved me for financial assistance. I have not paid yet."])
    return day + timedelta(x.span("today", 45, 75))


def whole_test(code):
    """Does the code hold the technical part of a test? A doctor may not bill that part for a hospital outpatient."""
    return REF["pfs"][code]["pc_tc"] in ("1", "3", "4")


def professional(x, id, org, sub, start, surgery=None):
    """A Medicare bill from a doctor's practice, priced with the fee schedule. One module per rule, each on its own day."""
    P = [r for r in ("V11", "V13", "V14", "V19", "V20", "V21") if x.has(r)]
    office_price = x.bad("V12") or x.twin == "V12" or not (x.has("V12") or "V13" in P)
    at_hospital = x.bad("V12") or not office_price
    b = x.bill(id, org, sub, PROFESSIONAL, "office", [("Patient", x.patient), ("Account", x.acct(id)), ("Date of birth", long_day(x.born)), ("Bill type", "Professional"), ("Billed by", org), ("Insurance", "Medicare Part B"), ("Part B deductible for 2026", "Met before this claim"),
               ("Place of service code", "11" if office_price else "22"), ("Medicare payment locality", x.locality)], rate=20, note="This practice accepts Medicare prices. The allowed amounts are the Medicare fee schedule amounts for the locality shown.")
    records, touched, anchor = [], [], start

    def add(day, code, units=1, base=None, scope=None, times="", **k):
        """base: code of the base scope for a second scope of the family. scope: it was charged in full."""
        c = code.split("-")[0]
        far, near = x.fee(c, True), x.fee(c, False)
        cut = x.fee(base, True) if base else 0
        if base and far - cut < 200:        # with a high malpractice index a base scope can cost as much as the second scope
            raise Unfit("the second scope adds almost nothing to the base scope here")
        printed = (near if office_price else far) - (cut if base and not scope else 0)

        def price(fixed):
            moved = x.bad("V12") and "V12" in fixed and near > far
            p = far if moved else printed
            if base and scope and "V13" in fixed and p == far:
                p = far - cut
            return p * units if p != printed else None
        charge = near * x.span("charge %s %s" % (c, times), 170, 320) // 10000 * 100
        y = b.add(day, code, SERVICE[c], units, charge * units, printed * units, price=price, **k)
        if near > far:
            touched.append(y)
        return y

    def record(day, *fields, procedures=None, units=None):
        name = "visit_record" + ("_%d" % (len(records) + 1) if records else "")
        records.append(name)
        x.paper(name, org, sub, "Record of the visit", "form", ("kv", [("Patient", x.patient), ("Visit date", long_day(day)), ("Place of care", ON_CAMPUS if at_hospital else OFFICE), *fields]),
                *([("table", "procedures", procedures)] if procedures else []), *([("table", "units_record", units)] if units else []))
        return name

    day = start
    if "V11" in P:
        bad = x.bad("V11")
        if surgery is None:
            op = x.pick("operation", ["29827", "29881", "47562", "49505", "64721", "28296", "66984"])
            late = not bad and (x.twin == "V11" or x.n("day 91", 2))
            visit_day = start + timedelta(x.span("visit", 0, 12))
            surgery_day = visit_day - timedelta(91 if late else x.span("recovery day", 60, 90) if x.twin != "V11" else 91)
            anchor = visit_day      # later dates do not move with the visit
            if x.twin == "V11":
                visit_day -= timedelta(x.span("earlier", 1, 9)) if bad else timedelta(0)
        else:
            op, surgery_day = surgery
            late, visit_day = False, surgery_day + timedelta(x.span("visit", 13, 45))
            anchor = visit_day
        reason = "Recovery check after the surgery" if bad or late else "New problem, not related to the surgery"
        code = x.pick("visit code", ["99212", "99213", "99214"])
        x.use("Global days", "pfs_rvu global_days", op, REF["pfs"][op]["global_days"])
        v = add(visit_day, code + ("" if bad or late else "-24"), drop="V11" if bad else None)
        x.paper("surgery_record", org, sub, "Surgery summary", "form", ("kv", [("Patient", x.patient), ("Procedure", SERVICE[op]), ("Procedure code", op), ("Date of surgery", long_day(surgery_day)), ("Practice", org), ("Aftercare given to another practice", "No")]))
        name = record(visit_day, ("Reason for visit", reason))
        n = (visit_day - surgery_day).days
        if bad:
            x.problem("V11", v, [["surgery_record.date_of_surgery"], [(v, "date"), (v, "charge")]], "The surgeon's practice billed a recovery visit %d days after major surgery. Visits about the recovery are part of the surgery price for 90 days." % n,
                      "%s is day %d after the surgery. The patient's part of the visit is {amount}." % (long_day(visit_day), n))
        else:
            x.looks_odd("A recovery visit on day 91, one day after the surgery package ends" if late else "A visit soon after surgery for a problem that has nothing to do with it", (v, "date"), name + ".reason_for_visit")
        x.twin_facts("V11", [(v, "date"), name + ".visit_date"])
        day = anchor + timedelta(x.span("gap 11", 1, 5))
    if "V13" in P:
        bad = x.bad("V13")
        one, two, base, s1, s2 = x.pick("scopes", [("43251", "43239", "43235", "Stomach, upper part", "First part of the small bowel"), ("43255", "43239", "43235", "Stomach, lower part", "Food pipe"), ("43270", "43239", "43235", "Food pipe", "Stomach, upper part"), ("45385", "45380", "45378", "Right colon", "Left colon"),
                                                       ("45384", "45380", "45378", "Rectum", "Right colon"), ("45385", "45381", "45378", "Right colon", "Left colon"), ("52332", "52204", "52000", "Left ureter", "Bladder wall"), ("31628", "31625", "31622", "Right lung, lower part", "Left lung, main airway")])
        t = REF["ptp"]["practitioner"]
        paired = [p for p in ((one, two), (two, one)) if "|".join(p) in t]
        for p in paired:
            x.edit(False, *p)
        x.use("Base scope", "pfs_rvu endo_base", two, base)
        a = add(day, one)
        c = add(day, two + ("-59" if paired else ""), base=base, scope=bad)
        record(day, procedures=[[short_day(day), one, s1, "1"], [short_day(day), two, s2, "1"]])
        if bad:
            x.problem("V13", (b.id, 0), [[(a, "code")], [(c, "allowed")]], "Two scopes of the same family were done on one day and both were charged at the full price. The second is payable only for what it adds to the base scope.",
                      "The base scope is %s, %s in a hospital. The second scope is reduced by that fee, and the patient's 20%% of it is {amount}." % (base, plain(x.fee(base, True))))
        elif paired:
            x.looks_odd("A second scope with modifier 59 at another site, already reduced for the shared base scope", (c, "code"))
        x.twin_facts("V13", [(c, "allowed"), (c, "your_share")], [b.id + ".your_share", b.id + ".your_balance"])
        day += timedelta(x.span("gap 13", 2, 7))
    if "V14" in P:
        bad = x.bad("V14")
        nails = bad and x.twin != "V14" and "V19" not in P and x.n("nails", 3) == 0
        one, two = ("11721", "11720") if nails else ("11042", "97597")
        x.edit(False, one, two)
        a, c = add(day, one), add(day, two + "-59", drop="V14" if bad else None)
        s1, s2 = ("Right foot", "Left foot") if nails else x.pick("wound", [("Left heel", "Right shin"), ("Right hip", "Left ankle"), ("Lower back", "Right heel")])
        name = record(day, procedures=[[short_day(day), one, s1, "1"], [short_day(day), two, s1 if bad and not nails else s2, "1"]])
        sites = [name + ".procedures.1.body_site", name + ".procedures.2.body_site"]
        if bad:
            x.problem("V14", c, [[(c, "code")], [(a, "code")] if nails else sites],
                      "Code 11720 is part of code 11721, and Medicare allows no modifier to separate the two." if nails else "Code %s was billed apart from code %s with modifier 59, but the record shows the same body site and the same session." % (two, one),
                      "%s is not payable next to %s here. The patient's part of that line is {amount}." % (two, one))
        else:
            x.looks_odd("Modifier 59 on a wound treatment at a separate site", (c, "code"), sites[1])
        x.twin_facts("V14", [sites[1]])
        day += timedelta(x.span("gap 14", 2, 7))
    if "V19" in P:
        bad = x.bad("V19")
        pairs = [("11721", "11720"), ("93000", "93010"), ("43255", "43235"), ("52204", "52000")]
        one, two = x.pick("pair 19", pairs)
        if whole_test(one) and (at_hospital or x.twin == "V12"):      # the hospital bills the technical part for its outpatients, 42 CFR 410.42
            one, two = x.pick("pair 19, no whole test", [q for q in pairs if not whole_test(q[0])])
        x.edit(False, one, two)
        apart = timedelta(x.span("apart", 5, 9))
        a, c = add(day, one), add(day if bad else day + apart, two, drop="V19" if bad else None)
        if at_hospital or x.has("V12"):
            record(day)
            if not bad:
                record(day + apart)
        if bad:
            x.problem("V19", c, [[(c, "code"), (c, "charge")], [(a, "code")]], "Code %s was billed on the same day as code %s, which already includes it." % (two, one), "Medicare pays %s and denies %s on the same day. The patient's part of that line is {amount}." % (one, two))
        else:
            x.looks_odd("Two related services on different days", (c, "date"))
        x.twin_facts("V19", [(c, "date")])
        day += apart + timedelta(x.span("gap 19", 1, 4))
    if "V20" in P:
        bad = x.bad("V20")
        code = "17003" if "V21" in P else x.pick("units code", ["17003", "17003", "96372"])
        limit = x.unit_limit(False, code)
        extra = x.span("extra units", 6, 12) if code == "17003" else x.span("extra units", 2, 4)     # each unit is only a few dollars
        if code == "17003":
            add(day, "17000")
        c = add(day, code, units=limit + (extra if bad else 0), keep=("V20", limit) if bad else None)
        name = record(day, units=[[short_day(day), code, str(limit)]])
        if bad:
            x.problem("V20", c, [[(c, "units")], [name + ".units_record.1.units_documented"]], "The bill has %d units of code %s for one day. Medicare allows at most %d, and the record shows %d." % (limit + extra, code, limit, limit),
                      "%d of %d units come off. The patient's part of them is {amount}." % (extra, limit + extra))
        else:
            x.looks_odd("Units exactly at the daily limit", (c, "units"))
        day += timedelta(x.span("gap 20", 2, 6))
    if "V21" in P:
        bad = x.bad("V21")
        code = x.pick("repeated", ["96372", "20610"])
        a = add(day, code, times="same")
        c = add(day, code if bad else code + "-76", times="same", drop="V21" if bad else None)
        if at_hospital or x.has("V12"):
            record(day)
        if x.has("V12"):
            day += DAY
            add(day, x.pick("after the shot", ["17110", "11102"]))
            record(day)
        if bad:
            x.problem("V21", c, [[(a, "code")], [(c, "code")]], "The same service, code %s on %s, is on the bill twice. Nothing on the bill or in the records shows a second one." % (code, long_day(a.day)), "The second line of code %s comes off. The patient's part of it is {amount}." % code)
        else:
            x.looks_odd("A repeated service, marked with the repeat modifier", (a, "code"), (c, "code"))
        x.twin_facts("V21", [(c, "code")])
        day += timedelta(3)
    if not P or (x.has("V12") and not [y for y in touched if y.drop is None and y.code.split("-")[0] not in ("99212", "99213", "99214")]):
        # a visit code would need a reason next to a surgery record, so procedures only when there is one
        add(day, x.pick("plain visit", ["11042", "17110", "11102"] + ([] if "V11" in P else ["99214", "99213"])))
        record(day)
    if x.bad("V12"):
        x.problem("V12", (b.id, 0), [[r + ".place_of_care" for r in records], [(y, "allowed") for y in touched]], "The patient was treated in a hospital outpatient department, but the doctor charged the higher office price.",
                  "The hospital setting pays the lower facility amount of the fee schedule. The patient's 20% of the difference is {amount}.")
    elif x.has("V12"):
        x.looks_odd("Care in a hospital department, charged at the lower facility price" if at_hospital else "Office care at the office price", b.id + ".place_of_service_code")
    if x.twin == "V12":
        x.twin_facts("V12", [r + ".place_of_care" for r in records])
    b.lines.sort(key=lambda y: y.day)
    last = max(anchor, b.lines[-1].day)
    if last > date(2026, 12, 31):
        raise Unfit("care after the quarter of the CMS files")
    b.fields.insert(3, ("Statement date", long_day(last + timedelta(x.span("statement", 14, 25)))))
    return last


def medicare_office(x):
    """A Medicare patient and one practice: surgery package, place of care, scopes, code pairs, units, repeats."""
    x.born = senior(x)
    org = "%s %s" % (x.names["towns"][1], x.pick("practice", ["Multispecialty Clinic", "Physicians Group", "Medical Associates", "Medical and Surgical Group"]))
    last = professional(x, "doctor_bill", org, place(x, "practice", 1), date(2026, 11, 12) + timedelta(x.n("care", 14)) if x.has("V11") else first_day(x, 45))
    x.title, x.note = "Doctor visits under Medicare", x.pick("note", ["I have Medicare and no other insurance. This is the bill from my doctor's practice and the records I asked for.", "I am on Medicare. I have not paid this bill yet.", "I have Medicare Part B. Please check this bill against my records."])
    return last + timedelta(x.span("today", 28, 50))


def anesthesia_line(x, b, start, code):
    """V15 on a bill with one line: time units, or the half price for a doctor who directs several cases."""
    bad = x.bad("V15")
    base = x.use("Anesthesia base units, printed on the bill as a case fact", "anesthesia_base_units", code, REF["anesthesia_base_units"][code])
    price, minutes, directed = 100 * x.span("unit price", 58, 98), x.span("minutes", 52, 148), x.n("directed", 2)
    tenths = half_up(minutes * 10, 15)
    wrong = tenths + x.span("time error", 12, 40)
    cases = x.span("cases", 2, 4) if directed else 0
    full = lambda t, half: half_up((10 * base + t) * price, 20 if half else 10)
    right = full(tenths, directed)
    printed = right if not bad else full(tenths, False) if directed else full(wrong, False)
    pct = "50%" if directed and not bad else "100%"
    y = b.add(start.date(), code, SERVICE[code], 1, printed if b.rate is None else half_up(printed * 13, 10), None if b.rate is None else printed, price=lambda c: right if bad and "V15" in c else None, recharge=True)
    b.fields += [CMS, ("Base units", str(base)), ("Time units billed", "%d.%d" % divmod(wrong if bad and not directed else tenths, 10)), ("Price per unit", usd(price)), ("Share of full price billed", pct)]
    when = lambda t: long_day(t) + " at " + t.strftime("%I:%M %p").lstrip("0")
    x.paper("anesthesia_record", b.org, b.sub, "Anesthesia record", "form", ("kv", [("Patient", x.patient), ("Anesthesia start", when(start)), ("Anesthesia end", when(start + timedelta(minutes=minutes))), ("Cases directed at the same time", str(cases))]))
    field = b.id + (".share_of_full_price_billed" if directed else ".time_units_billed")
    if bad:
        what = "The anesthesia doctor directed %d cases at the same time but billed the full price. Directed cases are paid at half." % cases if directed else "The anesthesia bill has %d.%d time units. The record shows %d minutes, which is %d.%d units." % (*divmod(wrong, 10), minutes, *divmod(tenths, 10))
        x.problem("V15", y, [[field, (y, "charge")], ["anesthesia_record.cases_directed_at_the_same_time"] if directed else ["anesthesia_record.anesthesia_start", "anesthesia_record.anesthesia_end"]], what,
                  "(%d base units + %d.%d time units) x %s%s = %s. The patient's part of the difference is {amount}." % (base, *divmod(tenths, 10), plain(price), " x 50%" if directed else "", plain(right)))
    elif x.has("V15"):
        x.looks_odd("Half price for a doctor who directed several cases" if directed else "Time units that match the record to one decimal", field)
    x.twin_facts("V15", [(y, "charge"), field], [b.id + ".total_charges", b.id + ".your_balance"])
    return right


def scheduled_surgery(x):
    """Self-pay surgery with a good faith estimate and three bills."""
    x.cover, x.price_range = "None, self-pay", (0, 0)
    kind = x.pick("surgery", list(SURGERY))
    code, sleep, _ = SURGERY[kind]
    day = date(2026, 10, 14) + timedelta(x.n("care", 35))
    while day.weekday() > 4:
        day += DAY
    start = datetime(day.year, day.month, day.day, x.span("hour", 7, 13), x.span("minute", 0, 55, 5))
    org, sub, surgeons = hospital(x), place(x), "%s Surgical Group" % x.names["towns"][1]
    group = x.twin == "V02" or x.n("replaced", 2)                # a replacement anesthesia group, or a hospital bill over its estimate
    before, now = "%s Anesthesia Partners" % x.names["towns"][2], "%s Anesthesia Associates" % x.names["towns"][3]
    sleepers = now if group else before
    lab = "85025"

    def bill(id, who, where, title, style, role, *more):
        return x.bill(id, who, where, title, style, [("Patient", x.patient), ("Account", x.acct(id)), ("Date of birth", long_day(x.born)), ("Date of service", long_day(day)), ("First bill date", long_day(day + timedelta(x.span(id + " bill", 10, 20)))), ("Billed by", who), ("Care team role", role), ("Bill type", "Hospital outpatient" if role == "Hospital" else "Professional"), ("Insurance", x.cover), *more])
    h = bill("hospital_bill", org, sub, STATEMENT, "hospital", "Hospital")
    hospital_lines(x, h, day, ("V21", "V19", "V14", "V20"), episode=(code, lab if not x.has("V21") else "83036"), records=False)
    s = bill("surgeon_bill", surgeons, place(x, "surgeon", 1), PROFESSIONAL, "office", "Surgeon", ("Place of service code", "22"), ("Medicare payment locality", x.locality))
    s.add(day, code, SERVICE[code], 1, x.fee(code, True) * x.span("surgeon times", 210, 420) // 10000 * 100)
    a = bill("anesthesia_bill", sleepers, "PO Box %d, %s, %s   Billing %s" % (x.span("abox", 10, 900), x.names["towns"][0], x.state, x.phone("sleep")), PROFESSIONAL, "hospital_b", "Anesthesia")
    right = anesthesia_line(x, a, start, sleep)
    clean_h = h.after(x.err - {"V02"})[0]
    est = {"Hospital": clean_h // 100 * 100 - 100 * x.span("hospital est", 0, 6, 1) * 10, "Surgeon": s.gross, "Anesthesia": right // 100 * 100}
    over = 100 * x.span("over", 420, 960, 10)
    # a replacement group's own estimate, given in time. Without it, the group is measured against the first estimate
    own = x.has("V02") and group and not x.bad("V02")
    if x.has("V02") and group:
        est["Anesthesia"] -= min(over, right * 6 // 10 // 100 * 100)
    elif x.bad("V02"):
        est["Hospital"] = clean_h // 100 * 100 - over
    elif x.has("V02"):
        est["Hospital"] = clean_h - 100 * x.span("almost", 380, 399)
    given = day - timedelta(x.span("given", 1, 6))
    while business_days_before(given.toordinal(), day.toordinal()) < 1:
        given -= DAY
    who = {"Hospital": org, "Surgeon": surgeons, "Anesthesia": before}
    what = {"Hospital": (code, "Operating room and recovery"), "Surgeon": (code, SERVICE[code]), "Anesthesia": (sleep, SERVICE[sleep])}
    x.docs.insert(0, None)
    x.paper("good_faith_estimate", org, sub, "Good faith estimate for scheduled care", "form",
            *head([("Patient", x.patient), ("Estimate date", long_day(day - timedelta(x.span("estimate", 14, 25)))), ("Scheduled date", long_day(day)), ("Insurance", x.cover)]),
            ("table", "estimate", [[r, who[r], *what[r], plain(est[r])] for r in est]), ("kv", [("Total expected charges", usd(sum(est.values())))]),
            ("p", "This estimate shows the costs that are reasonably expected for the care listed. Actual charges could differ. You have the right to start a dispute process if your bill is substantially higher than this estimate."))
    x.docs[0] = x.docs.pop()
    new = "anesthesia_notice.good_faith_estimate_from_the_new_group_"
    if group:
        x.paper("anesthesia_notice", org, sub, "Change to your care team", "letter", ("kv", [("Patient", x.patient), ("Notice date", long_day(given)), ("Scheduled date", long_day(day))]),
                ("p", "The anesthesia group for your procedure has changed. The hospital, the surgeon, the procedure and the date stay the same."),
                ("kv", [("Previous anesthesia group", before), ("New anesthesia group", now), ("Good faith estimate from the new group, date given", long_day(given) if own else "None"), ("Good faith estimate from the new group, expected charge", usd(right) if own else "None")]))
    base = dict(est, Anesthesia=right if own else est["Anesthesia"])
    for b, role in ((h, "Hospital"), (s, "Surgeon"), (a, "Anesthesia")):
        b.limit("V02", lambda c, gross, left, role=role: left - (gross - base[role]) if gross - base[role] >= 40000 else left)
    if group:
        cite = [["good_faith_estimate.estimate.3.expected_charge"], ["anesthesia_bill.total_charges", "anesthesia_bill.your_balance"]]
        text = "The replacement anesthesia group billed at least $400 more than the original estimate and gave no estimate of its own, so the bill can go to patient-provider dispute resolution."
    else:
        cite = [["good_faith_estimate.estimate.1.expected_charge"], ["hospital_bill.total_charges", "hospital_bill.your_balance"]]
        text = "The hospital billed at least $400 more than its good faith estimate, so the bill can go to patient-provider dispute resolution."
    x.problem("V02", ("", 0), cite, text, "The charges that remain after the other corrections, less the estimate: {amount}, which is at least 400.00.", why="The bill is no longer $400 over its estimate once the earlier corrections are made.")
    x.twin_facts("V02", [new + "date_given", new + "expected_charge"])
    if x.has("V02") and not x.bad("V02"):
        x.looks_odd("A replacement group that gave its own estimate in time" if group else "A bill less than $400 over its estimate", (new + "date_given") if group else "hospital_bill.total_charges")
    x.title, x.note = "Planned surgery without insurance", x.pick("note", ["I do not have insurance. I had a planned operation and got three bills. I also kept the estimate.", "I paid nothing yet for my operation. These are the estimate, the bills and the records.", "I am self-pay. Before the operation I got an estimate, and now the bills are here."])
    return day + timedelta(x.span("today", 38, 60))


def emergency_out_of_network(x):
    """Emergency care at an out-of-network hospital, and for some patients a later in-network scan."""
    start_plan(x)
    day = first_day(x, 20)
    org = hospital(x)
    second = x.has("V01") or x.has("V16")
    lines = x.err & {"V21", "V18", "V19", "V20", "V14"}
    if lines and not x.bad("V23"):
        raise Unfit("a line problem on this bill needs the full charges on it")
    b = x.bill("hospital_bill", org, place(x), "Emergency department statement, UB-04 claim detail", "hospital",
               [("Patient", x.patient), ("Account", x.acct("er")), ("Date of birth", long_day(x.born)), ("Statement date", long_day(day + timedelta(30))), ("Date of care", long_day(day)), ("Bill type", "Hospital outpatient"), ("Billed by", org), ("Insurance", plan(x))])
    hospital_lines(x, b, day, ("V21", "V18", "V19", "V20", "V14"))
    good = b.after(frozenset(lines))[0]
    in_net = not x.bad("V23") and x.has("V23") and x.twin != "V23" and x.n("in network", 2)
    if x.has("V01"):
        in_net = False
    deductible = 100 * x.span("deductible", 1200, 2600, 100)
    if lines or x.has("V01"):       # the whole plan price falls under the deductible
        allowed = applied = good * x.span("er share", 16, 30) // 10000 * 100
    else:
        allowed = good * x.span("er allowed", 34, 60) // 10000 * 100
        applied = allowed * x.span("er deductible", 5, 45) // 10000 * 100
    if applied > deductible:
        raise Unfit("more than the deductible")
    share = applied + half_up((allowed - applied) * x.rate, 100)
    paid_by_plan = allowed - share
    left = b.gross - paid_by_plan if x.bad("V23") else share
    if x.bad("V23") and not lines and (x.twin != "V23" and x.n("some reduction", 2)):
        left -= good * 15 // 10000 * 100
    b.credits = [("Reduction to plan price", left + paid_by_plan - b.gross), ("Plan payment", -paid_by_plan)]
    b.paid = share if x.has("V01") else 0
    room = None
    extra = []
    if x.has("V17"):
        room = share * x.span("room", 35, 75) // 10000 * 100 if x.bad("V17") else share + 100 * x.span("just enough", 15, 90)
        room = yearly_limit(x, b, "insurer_eob", share, room, most=None if in_net else share)
        extra = [("Counted toward the yearly limit before this claim", usd(x.yearly - room))]
    acct = dict(b.fields)["Account"]
    eob(x, "insurer_eob", org, day, "In network" if in_net else "Out of network", "Emergency", b.gross, share + paid_by_plan, share, ("Applied to deductible", usd(applied)), ("Coinsurance", usd(share - applied)), *extra, ("Your in-network share", usd(share)), acct=acct)
    if not in_net:
        b.limit("V23", lambda c, gross, left: share)
    else:
        b.limit("V16", lambda c, gross, left: share)
    if x.bad("V23"):
        x.problem("V23", (b.id, 0), [[b.id + ".your_balance"], ["insurer_eob.your_in_network_share", "insurer_eob.type_of_care", "insurer_eob.network_status"]], "This was emergency care at an out-of-network hospital. The hospital may not bill more than the patient's in-network share of %s." % usd(share),
                  "The in-network share is %s. The bill is {amount} above it." % plain(share))
    elif x.has("V23"):
        x.looks_odd("Emergency care at a hospital in the network" if in_net else "Out-of-network emergency care billed at the in-network share", b.id + ".your_balance", "insurer_eob.network_status")
    x.twin_facts("V23", [b.id + ".your_balance"], [b.id + ".reduction_to_plan_price"])
    if x.has("V17"):
        later_statements(x, day, "Emergency")
    today = day + timedelta(x.span("today", 45, 70))
    if second:
        today = later_scan(x, day, share, deductible)
    terms(x, ("In-network deductible", usd(deductible)))
    x.title, x.note = "Emergency visit away from home" if not second else "Emergency visit and a later scan", x.pick("note", ["I was taken to the nearest emergency room. These are the papers I got afterwards.", "It was an emergency and I could not choose the hospital. I have kept every paper.", "I went to the closest hospital in an emergency. Please tell me what I still owe."])
    return today


def later_scan(x, day, first_share, deductible):
    """An in-network scan after the emergency. V01: the plan did not count the emergency share toward the deductible."""
    day2 = day + timedelta(x.span("scan day", 26, 38))
    code = x.pick("scan", ["72148", "73721", "73221", "70551"])
    org = "%s Imaging Hospital" % x.names["towns"][1]
    must = min(deductible, first_share)
    allowed = 100 * x.span("scan price", 620, 1150, 10)
    share = lambda met: (lambda d: d + half_up((allowed - d) * x.rate, 100))(min(allowed, deductible - met))
    met = 0 if x.bad("V01") else must
    printed, right = share(met), share(must)
    if x.bad("V01") and printed - right < 2500:
        raise Unfit("the credit changes too little")
    gap = 100 * x.span("scan gap", 60, 240) if x.bad("V16") else 0
    gross = allowed * x.span("scan times", 190, 260) // 10000 * 100
    ded = min(allowed, deductible - met)
    b = x.bill("hospital_bill_2", org, place(x, "scan", 1), STATEMENT, "hospital_b", [("Patient", x.patient), ("Account", x.acct("scan")), ("Date of birth", long_day(x.born)), ("Statement date", long_day(day2 + timedelta(22))), ("Date of care", long_day(day2)), ("Bill type", "Hospital outpatient"), ("Insurance", plan(x))],
               credits=[("Reduction to plan price", allowed + gap - gross), ("Plan payment", printed - allowed)])
    b.add(day2, code, SERVICE[code], 1, gross)
    eob(x, "insurer_eob_2", org, day2, "In network", "Outpatient imaging", gross, allowed, printed, ("Deductible met before this claim", usd(met)), ("Applied to deductible", usd(ded)), ("Coinsurance", usd(printed - ded)), acct=dict(b.fields)["Account"], after=15)
    b.limit("V16", lambda c, gross, left: printed)
    if x.has("V16"):
        x.problem("V16", (b.id, 0), [[b.id + ".your_balance"], ["insurer_eob_2.your_share"]], "The hospital bills more than the share on the plan's own statement for this in-network care.", "The plan's statement sets the share at %s. The bill is {amount} above it." % plain(printed))
    x.twin_facts("V16", [b.id + ".your_balance"], [b.id + ".reduction_to_plan_price"])
    b.limit("V01", lambda c, gross, left: left - (printed - right) if printed > right else left)
    if x.bad("V01"):
        x.problem("V01", (b.id, 0), [["insurer_eob_2.deductible_met_before_this_claim", "insurer_eob_2.applied_to_deductible"], ["insurer_eob.your_share", "insurer_eob.claim.1.you_pay"]],
                  "The plan did not count the %s paid for out-of-network emergency care toward the in-network deductible, so the later claim cost too much." % usd(first_share),
                  "Deductible left: %s - %s = %s. Right share: %s. Printed %s - %s = {amount}." % (plain(deductible), plain(must), plain(deductible - must), plain(right), plain(printed), plain(right)))
    elif x.has("V01"):
        x.looks_odd("A deductible that already counts the emergency share", "insurer_eob_2.deductible_met_before_this_claim")
    e = "insurer_eob_2."
    x.twin_facts("V01", [e + "deductible_met_before_this_claim"], [e + "applied_to_deductible", e + "coinsurance", e + "your_share", e + "claim.1.plan_paid", e + "claim.1.you_pay", b.id + ".plan_payment", b.id + ".your_balance"])
    return day2 + timedelta(x.span("today", 30, 45))


def consent_surgery(x):
    """Planned surgery at an in-network hospital with an out-of-network surgeon."""
    start_plan(x)
    kind = x.pick("surgery", ["shoulder", "knee", "foot"] if x.present & {"V19", "V14"} else list(SURGERY))
    code, sleep, site = SURGERY[kind]
    day = date(2026, 10, 12) + timedelta(x.n("care", 38))
    while day.weekday() > 4:
        day += DAY
    start = datetime(day.year, day.month, day.day, x.span("hour", 7, 14), x.span("minute", 0, 45, 15))
    org, surgeon = hospital(x), "%s Surgery Group" % x.names["towns"][1]
    where = place(x, "surgeon", 1)
    s = x.bill("surgeon_bill", surgeon, where, PROFESSIONAL, "office", [("Patient", x.patient), ("Account", x.acct("surgeon")), ("Date of birth", long_day(x.born)), ("Statement date", long_day(day + timedelta(33))), ("Date of service", long_day(day)), ("Bill type", "Professional"), ("Billed by", surgeon), ("Insurance", plan(x)), ("Place of service code", "22")])
    fee = x.fee(code, True)
    main = s.add(day, code, SERVICE[code], 1, fee * x.span("surgeon times", 320, 560) // 10000 * 100)
    if x.bad("V21"):
        again = s.add(day, code, SERVICE[code], 1, main.charge, drop="V21")
        x.problem("V21", again, [[(main, "code")], [(again, "code")]], "The same operation, code %s on %s, is on the surgeon's bill twice. Nothing in the papers shows a second one." % (code, long_day(day)), "The second line of code %s comes off: {amount}." % code)
    minor = {"shoulder": ("29805", "Left shoulder"), "knee": ("29870", "Right knee"), "foot": ("28285", "Right foot, second toe")}.get(kind)
    if x.present & {"V19", "V14"}:
        two, other_site = minor
        s.fields.append(CMS)
        x.edit(False, code, two)
        rule = "V14" if x.has("V14") else "V19"
        bad = x.bad(rule)
        small = s.add(day, two + ("-59" if rule == "V14" else ""), SERVICE[two], 1, x.fee(two, True) * x.span("minor times", 200, 330) // 10000 * 100, drop=rule if bad else None)
        x.paper("operation_record", org, place(x), "Operation record", "form", ("kv", [("Patient", x.patient), ("Date of operation", long_day(day))]), ("table", "procedures", [[short_day(day), code, site, "1"], [short_day(day), two, site if bad else other_site, "1"]]))
        sites = ["operation_record.procedures.%d.body_site" % i for i in (1, 2)]
        if bad and rule == "V14":
            x.problem("V14", small, [[(small, "code")], sites], "Code %s was billed apart from code %s with modifier 59, but the record shows the same body site and the same session." % (two, code), "Without a separate site or session %s is part of %s. The line of {amount} comes off." % (two, code))
        elif bad:
            x.problem("V19", small, [[(small, "code"), (small, "charge")], [(main, "code")]], "Code %s was billed on the same day as code %s, which already includes it, and no modifier says otherwise." % (two, code), "Medicare's coding rules pay %s and deny %s. The line of {amount} comes off." % (code, two))
        else:
            x.looks_odd("Modifier 59 on a second procedure at another body site", (small, "code"), sites[1])
        x.twin_facts("V14", [sites[1]])
    right = s.after(frozenset(x.err & {"V21", "V19", "V14"}))[0]
    share = half_up(right * x.span("surgeon price", 28, 44), 100) // 100 * 100 * x.rate // 100
    s.credits = [("Plan payment", share - share * 100 // x.rate)]       # the plan paid the surgeon, whether or not the consent holds
    late = x.bad("V07")
    exact = x.twin == "V07"
    got = start - timedelta(hours=x.span("late hours", 22, 70), minutes=x.span("late min", 0, 45, 15)) if late else start - timedelta(hours=x.span("good hours", 73, 160), minutes=x.span("good min", 0, 45, 15))
    while got.hour < 8 or got.hour > 17:
        got -= timedelta(hours=1)
    if late and start - got >= timedelta(hours=72):
        raise Unfit("notice time")
    signed = datetime(day.year, day.month, day.day, 18, 15) - DAY if exact or late else got + timedelta(hours=x.span("signed", 2, 20))
    if not got <= signed < start:
        raise Unfit("signature time")
    when = lambda t: long_day(t) + " at " + t.strftime("%I:%M %p").lstrip("0")
    eob(x, "insurer_eob", surgeon, day, "Out of network", "Scheduled surgery", s.gross, share * 100 // x.rate, share, ("Place of care", org), ("Place of care network status", "In network"), name="Your in-network share", after=24)
    x.paper("consent_form", surgeon, where, "Surprise billing protection notice and consent", "form", ("p", "You are getting this notice because this provider is not in your health plan's network. You may choose not to sign. If you do not sign, the provider may not bill you more than your in-network share."),
            ("kv", [("Patient", x.patient), ("Out-of-network provider", surgeon), ("Facility", org), ("Appointment made on", long_day(day - timedelta(x.span("booked", 12, 30)))), ("Date and time of surgery", when(start)), ("Good faith estimate of the surgeon charge", usd(right)), ("In-network surgeons available at this facility", "Yes")]),
            ("p", "I give up my federal protections against balance billing for the care listed here. I understand that I may be billed the full charge. I agreed freely, and I was given a copy of this form."),
            ("kv", [("Notice received by patient", when(got)), ("Signed by patient", when(signed)), ("Signature", x.patient)]))
    hours = (start - got).total_seconds() / 3600
    if late:
        s.limit("V07", lambda c, gross, left: share)
        x.problem("V07", (s.id, 0), [["consent_form.notice_received_by_patient"], [s.id + ".your_balance", "insurer_eob.your_in_network_share"]], "The notice reached the patient less than 72 hours before a surgery that was booked well ahead, so the consent is not valid and only the in-network share is owed.",
                  "The notice came %.2f hours before surgery, less than 72. The in-network share is %s, and the bill is {amount} above it." % (hours, plain(share)))
    else:
        x.looks_odd("A valid consent to out-of-network care, given more than 72 hours ahead", "consent_form.notice_received_by_patient", s.id + ".your_balance")
    x.twin_facts("V07", ["consent_form.notice_received_by_patient"])
    # protected care counts toward the yearly limit, care with a valid consent does not (45 CFR 149.120(b), (c)(5))
    others, statement = [(s, "insurer_eob", share, share)] if late or exact else [], None
    if x.has("V15"):
        group = "%s Anesthesia Partners" % x.names["towns"][2]
        a = x.bill("anesthesia_bill", group, place(x, "sleep", 2), PROFESSIONAL, "hospital_b", [("Patient", x.patient), ("Account", x.acct("sleep")), ("Date of service", long_day(day)), ("Bill type", "Professional"), ("Billed by", group), ("Insurance", plan(x)), ("Network status", "In network")], rate=x.rate)
        anesthesia_line(x, a, start, sleep)
        if x.has("V17"):        # without its own statement the bill could be before or after the yearly counter
            others.append((a, "insurer_eob_3", None, a.printed))
            statement = lambda: eob(x, "insurer_eob_3", group, day, "In network", "Anesthesia", a.gross, sum(z.allowed for z in a.lines), a.printed, acct=dict(a.fields)["Account"], after=27)
    h = x.bill("hospital_bill", org, place(x), STATEMENT, "hospital", [("Patient", x.patient), ("Account", x.acct("h")), ("Date of service", long_day(day)), ("Statement date", long_day(day + timedelta(28))), ("Bill type", "Hospital outpatient"), ("Network status", "In network"), ("Insurance", plan(x))], rate=x.rate)
    x.use("National outpatient rate in mills", "opps_addendum_b", code, REF["opps"][code][1])
    for c, label in ((code, "Operating room and recovery"), ("85025", SERVICE["85025"])):
        charge, allowed = line_price(x, h, c, "or " + c)
        h.add(day, c, label, 1, charge, allowed)
    if h.printed > x.yearly:
        raise Unfit("the hospital share is above the yearly limit")
    caps(x, h, day, "insurer_eob_2", ("V16", "V17"), others=others)
    if statement:
        statement()
    terms(x)
    x.title, x.note = "Planned surgery with an outside surgeon", x.pick("note", ["I had planned surgery at a hospital in my network. The surgeon's group sent its own bill. I signed a form before the surgery.", "My hospital is in the network but the surgeon was not. I have not paid any of these bills.", "I got several papers after my operation. I remember signing a form for the surgeon."])
    return day + timedelta(x.span("today", 45, 65))


def preventive(x):
    """A routine breast screening, and for the same plan year a hospital visit."""
    start_plan(x)
    x.patient, x.born = x.names["patient"], date(2026 - x.span("age", 45, 70), x.span("bm", 1, 9), x.span("bd", 1, 28))
    day = first_day(x, 30)
    center = "%s Breast Imaging Center" % x.names["towns"][1]
    price = 100 * x.span("screening price", 168, 342)
    twice = x.err == {"V05", "V21"}
    b = x.bill("imaging_bill", center, place(x, "center", 1), PROFESSIONAL, "office", [("Patient", x.patient), ("Account", x.acct("img")), ("Date of birth", long_day(x.born)), ("Statement date", long_day(day + timedelta(29))), ("Date of care", long_day(day)), ("Bill type", "Professional"), ("Insurance", plan(x))])
    one = b.add(day, "77067", "Screening breast X-ray, both sides", 1, price)
    if twice:
        two = b.add(day, "77067", "Screening breast X-ray, both sides", 1, price, drop="V21")
        x.problem("V21", two, [[(one, "code")], [(two, "code")]], "The same screening, code 77067 on %s, is on the bill twice. The order and the plan's statement show one." % long_day(day), "The second line comes off: {amount}.")
    bad = x.bad("V05")
    old = not bad and x.twin != "V05" and x.n("grandfathered", 2)
    gap = x.span("visit after", 9, 25)
    both = bad and x.bad("V17")     # processed after the hospital claim, so the yearly counter cannot hold a share that is not owed
    eob(x, "insurer_eob", center, day, "In network" if bad or old else "Out of network", "Screening breast X-ray", price, price, price, ("Applied to deductible", usd(price)), after=gap + 24 if both else 20)
    x.paper("imaging_order", "%s Family Practice" % x.names["towns"][2], place(x, "family", 2), "Imaging order", "form", ("kv", [("Patient", x.patient), ("Order date", long_day(day - timedelta(12))), ("Test ordered", "Screening breast X-ray, both sides"), ("Reason", "Routine screening"), ("Symptoms", "None"), ("Risk level", "Average"), ("Last screening", long_day(day - timedelta(x.span("last", 700, 900))))]))
    b.limit("V05", lambda c, gross, left: left - min(price, left) if bad else left)
    if bad:
        x.problem("V05", (b.id, 0), [["insurer_eob.applied_to_deductible", "insurer_eob.your_share", b.id + ".your_balance"], ["insurer_eob.network_status", "imaging_order.reason", "plan_summary.grandfathered_plan"]],
                  "This in-network screening is preventive care that a plan that is not grandfathered must cover with no deductible or other cost to the patient.", "The right share is 0.00, so {amount} is not owed.")
    else:
        x.looks_odd("Cost sharing for a screening under a grandfathered plan" if old else "Cost sharing for a screening out of network, when the plan has centers in its network", b.id + ".your_balance")
    x.twin_facts("V05", ["insurer_eob.network_status"])
    rest = ("V18", "V19", "V14", "V20", "V16", "V17") + (() if twice else ("V21",))
    if any(x.has(r) for r in rest):
        plan_hospital(x, "hospital_bill", "insurer_eob_2", day + timedelta(gap), rest, others=[(b, "insurer_eob", None, b.printed)] if both else ())
    terms(x, ("Outpatient hospital care", "Coinsurance only, the deductible does not apply"), ("Grandfathered plan", "Yes" if old else "No"), ("Deductible, in network", usd(100 * x.span("ded", 1500, 3000, 100))), ("In-network locations within 15 miles", str(x.span("centers", 3, 9))))
    x.title, x.note = "Screening and other care in one plan year", x.pick("note", ["I had my routine screening this fall and got a bill for it. I have not paid yet.", "These are my medical papers for this fall. I have not paid any of the open bills.", "My plan sent a statement for my screening. I thought it was routine."])
    return day + timedelta(x.span("today", 62, 85))


def refund(x):
    """A corrected claim after the patient paid, and for some patients a newer visit at the same hospital."""
    start_plan(x)
    org, sub = hospital(x), place(x)
    day = date(2026, 10, 1) + timedelta(x.n("care", 16))
    code = x.pick("done", ["49505", "64721", "66984", "28296"])
    allowed = 100 * x.span("allowed", 1100, 2400, 50)
    gross = allowed * x.span("times", 150, 220) // 10000 * 100
    share = lambda left: left + half_up((allowed - left) * 20, 100)
    old, new = 100 * x.span("left before", 280, 640, 10), 5 * x.span("left after", 300, 4400)
    if share(old) - share(new) < 3000:
        raise Unfit("refund too small")
    acct, claim = x.acct("ledger"), "R%d" % x.span("claim", 100000, 999999)

    def paper(id, title, days, n, left):
        x.paper(id, plan(x), x.plan_sub, title, "plan", *head([("Patient", x.patient), ("Member ID", x.member), ("Claim number", "%s-%d" % (claim, n)), ("Date processed", long_day(day + timedelta(days))), ("Provider", org), ("Network status", "In network")]),
                ("table", "claim", [[short_day(day), "Outpatient surgery", plain(gross), plain(allowed), plain(allowed - share(left)), plain(share(left))]]), ("kv", [("Deductible left before this claim", usd(left)), ("Coinsurance at 20%", usd(share(left) - left)), ("Your share", usd(share(left)))]))
    paper("insurer_eob", EOB, 14, 1, old)
    pay = day + timedelta(23)
    x.paper("payment_receipt", org, sub, "Payment receipt", "office", ("kv", [("Patient", x.patient), ("Account", acct), ("Payment date", long_day(pay)), ("Amount paid", usd(share(old))), ("Method", x.pick("method", ["Debit card", "Credit card", "Check"]))]))
    paper("insurer_eob_2", "Corrected explanation of benefits - replaces claim %s-1" % claim, 40, 2, new)
    due = share(old) - share(new)
    bad = x.bad("V06")
    part = due * x.span("part", 25, 60) // 10000 * 100 if bad and x.twin != "V06" and x.n("partly", 3) == 0 else 0
    sent = part if bad else due
    entry = "Refund to patient, none issued" if not sent else "Refund to patient, check %d" % x.span("check", 10000, 99999)
    x.paper("account_ledger", org, sub, "Account history", "hospital", *head([("Patient", x.patient), ("Account", acct), ("Date of care", long_day(day)), ("Printed on", long_day(day + timedelta(66)))]),
            ("table", "ledger", [[short_day(day), "Total charges, outpatient surgery " + code, plain(gross)], [short_day(day + timedelta(16)), "Reduction to plan price", plain(allowed - gross)], [short_day(day + timedelta(16)), "Plan payment, claim %s-1" % claim, plain(share(old) - allowed)],
                                 [short_day(pay), "Patient payment", plain(-share(old))], [short_day(day + timedelta(45)), "Additional plan payment, claim %s-2" % claim, plain(-due)], [short_day(day + timedelta(55)), entry, plain(sent)]]), ("kv", [("Amount due from patient", usd(0))]))
    x.problem("V06", ("", 0), [["insurer_eob_2.your_share", "insurer_eob_2.claim.1.you_pay"], ["payment_receipt.amount_paid", "account_ledger.ledger.4.amount", "account_ledger.ledger.6.amount"]],
              "The corrected claim lowered the patient's share from %s to %s after the patient had paid, and %s of the difference was not returned." % (usd(share(old)), usd(share(new)), usd(due - sent)),
              "%s paid - %s corrected share - %s refunded = %s." % (plain(share(old)), plain(share(new)), plain(sent), plain(due - sent)), fixed=due - sent)
    if not bad:
        x.looks_odd("A corrected claim whose refund is already posted", "account_ledger.ledger.6.amount")
    x.twin_facts("V06", ["account_ledger.ledger.6.entry", "account_ledger.ledger.6.amount"])
    rest = ("V21", "V18", "V19", "V14", "V20", "V16", "V17")
    later = any(x.has(r) for r in rest)
    if later:
        plan_hospital(x, "hospital_bill", "insurer_eob_3", day + timedelta(x.span("newer", 34, 50)), rest)
    terms(x)
    x.title, x.note = "A corrected claim" + (" and a newer visit" if later else ""), x.pick("note", ["I paid my share after my operation. Later the insurance company sent a second version of its paper.", "The plan changed its mind about my first claim after I had paid. These are all my papers.", "I paid the hospital in the fall. The hospital says I owe nothing on that account."])
    return day + timedelta(x.span("today", 88, 105))


def charity_discount(x):
    """A self-pay bill with a charity discount for a household of three."""
    x.cover, x.price_range = "None, self-pay", (0, 0)
    day = first_day(x)
    org, sub = hospital(x), place(x)
    bad = x.bad("V08")
    second, other = x.pick("second tier", [(75, 40), (80, 50), (70, 45)])
    first_tier = x.twin == "V08" or not bad or x.n("first tier", 3) > 0
    given, right = (second, 100 if bad else second) if first_tier else (other, second)
    b = x.bill("hospital_bill", org, sub, STATEMENT, "hospital_b", [("Patient", x.patient), ("Account", x.acct("a")), ("Date of birth", long_day(x.born)), ("Statement date", long_day(day + timedelta(48))), ("Date of care", long_day(day)), ("Bill type", "Hospital outpatient"), ("Insurance", x.cover), ("Hospital ownership", "Nonprofit, tax-exempt")])
    hospital_lines(x, b, day, ("V21", "V19", "V14", "V20"))
    b.credits = [("Financial assistance adjustment", -half_up(b.gross * given, 100))]
    line = x.use("2026 poverty guideline in dollars", "poverty", "48_states_dc 3", REF["poverty"]["48_states_dc"]["by_size"]["3"])
    near = 100 * x.span("near", 10, 95, 5)
    income = line * 250 - near if first_tier and bad else line * 250 + near if first_tier else line * 300 - 100 * x.span("in tier", 100, 9000, 50)
    x.paper("assistance_application", org, sub, "Financial assistance application", "form", ("kv", [("Applicant", x.patient), ("Application date", long_day(day + timedelta(18))), ("People in household", "3"), ("Household income for the last 12 months", usd(income)), ("Income proof attached", "Yes"), ("Lives in the 48 states or DC", "Yes"), ("Other coverage", "None")]))
    x.paper("assistance_letter", org, sub, "Financial assistance decision", "letter", ("kv", [("Patient", x.patient), ("Account", dict(b.fields)["Account"]), ("Letter date", long_day(day + timedelta(36))), ("Decision", "Approved"), ("Discount given", "%d%%" % given)]),
            ("p", "We checked your application and the income proof you sent. We accepted the household size and income as you stated them. The discount is shown on your next statement."))
    x.paper("assistance_policy", org, sub, "Financial assistance policy, discount table", "form", ("p", "The discount depends on household income compared with the federal poverty guideline for the household size. It applies to the gross charges."),
            ("table", "tiers", [["Up to 250% of the guideline", "100%"], ["Above 250% and up to 300% of the guideline", "%d%%" % second], ["Above 300% of the guideline", "0%"]]), ("kv", [("Amounts generally billed percentage", "%d%% of gross charges" % (100 - min(given, right) + x.span("agb", 2, 9)))]))
    b.limit("V08", lambda c, gross, left: gross - half_up(gross * right, 100))
    if bad:
        x.problem("V08", (b.id, 0), [["assistance_application.household_income_for_the_last_12_months"], ["assistance_letter.discount_given", b.id + ".your_balance", b.id + ".financial_assistance_adjustment"]],
                  "Household income falls in the %d%% tier of the hospital's policy, but the patient got %d%%." % (right, given),
                  "2026 guideline for 3 people %s.00. %d%% of it is %s. Income %s is not above it, so the discount is %d%%. {amount} is not owed." % ("{:,}".format(line), 250 if right == 100 else 300, plain(line * (250 if right == 100 else 300)), plain(income), right))
    else:
        x.looks_odd("Income just above the line for free care", "assistance_application.household_income_for_the_last_12_months")
    x.twin_facts("V08", ["assistance_application.household_income_for_the_last_12_months"])
    x.title, x.note = "Hospital visit with a charity discount", x.pick("note", ["I applied for help with my hospital bill and they approved a discount. This is the new bill.", "We are three people at home. The hospital gave us a discount and sent this bill.", "The hospital approved my application. I want to be sure the new bill is right."])
    return day + timedelta(x.span("today", 55, 75))


def medicare_stay(x):
    """A Medicare patient: a test before a hospital stay, drugs at a clinic, and visits to the surgeon."""
    x.born = senior(x)
    stay, drug = x.has("V10"), x.has("V09")
    visits = x.present & {"V11", "V12", "V13", "V14", "V19", "V20", "V21"}
    admit = date(2026, 10, 7) + timedelta(x.n("care", 14))
    notice = "Part %s   Fictional sample notice   555-0100"
    last = admit
    if stay:
        org, sub = hospital(x), place(x)
        bad = x.bad("V10")
        away = not bad and x.twin != "V10" and x.n("away", 2)
        before = x.span("before", 1, 3) if bad and x.twin != "V10" else 3 if bad else 2 if away else 4
        tested = admit - timedelta(before)
        code = x.pick("test", ["93306", "71046", "70450", "74177", "93970", "71250"])
        where, wsub = (hospital(x, "other hospital", 2), place(x, "away", 2)) if away else (org, sub)
        rate, copay = REF["opps"][code][1], REF["opps_copay"][code]
        x.use("National outpatient rate in mills", "opps_addendum_b", code, rate)
        x.use("Copay in mills", "opps_addendum_b min_unadjusted_copayment", code, copay)
        rate, copay = half_up(rate, 10), half_up(copay, 10)
        gross = rate * x.span("test times", 280, 460) // 10000 * 100
        b = x.bill("hospital_bill", where, wsub, STATEMENT, "hospital", [("Patient", x.patient), ("Account", x.acct("out")), ("Date of birth", long_day(x.born)), ("Statement date", long_day(admit + timedelta(38))), ("Date of care", long_day(tested)), ("Bill type", "Hospital outpatient"), ("Insurance", "Medicare Parts A and B")], credits=[("Medicare payment and price reduction", copay - gross)])
        b.add(tested, code, SERVICE[code], 1, gross)
        days = x.span("nights", 2, 4)
        i = x.bill("hospital_bill_2", org, sub, "Inpatient statement, UB-04 claim detail", "hospital", [("Patient", x.patient), ("Account", x.acct("in")), ("Date of birth", long_day(x.born)), ("Statement date", long_day(admit + timedelta(38))), ("Admission date", long_day(admit)), ("Discharge date", long_day(admit + timedelta(days))), ("Bill type", "Hospital inpatient"), ("Insurance", "Medicare Parts A and B"), ("Hospital type", "Acute care, inpatient payment system")])
        for text, lo, hi, n in (("Room and nursing care, per day", 1800, 2600, days), ("Operating room", 9000, 16000, 1), ("Medicines", 700, 1900, 1)):
            i.add(admit, "-", text, n, 100 * x.span(text, lo, hi, 10) * n)
        i.credits = [("Medicare payment and price reduction", -i.gross)]
        x.paper("medicare_notice", "Medicare Summary Notice", notice % "B (medical insurance)", "Your outpatient claims for Part B", "medicare", ("kv", [("Beneficiary", x.patient), ("Notice date", long_day(admit + timedelta(34))), ("Facility", where), ("Part B deductible for 2026", "Met before this claim")]),
                ("table", "medicare", [[short_day(tested), "Outpatient test (%s)" % code, plain(gross), plain(rate), plain(rate - copay), plain(copay)]]), ("kv", [("Total you may be billed", usd(copay)), ("Other insurance", "None")]))
        x.paper("medicare_notice_2", "Medicare Summary Notice", notice % "A (hospital insurance)", "Your inpatient claims for Part A", "medicare", ("kv", [("Beneficiary", x.patient), ("Notice date", long_day(admit + timedelta(34))), ("Facility", org), ("Inpatient stay from", long_day(admit)), ("Inpatient stay to", long_day(admit + timedelta(days))),
                ("Part A deductible for this benefit period", "Met during an earlier stay"), ("Claim approved", "Yes"), ("Total you may be billed", usd(0))]))
        if bad:
            b.limit("V10", lambda c, gross, left: 0)
            x.problem("V10", (b.id, 0), [[b.id + ".date_of_care", b.id + ".items.1.date", "medicare_notice.medicare.1.date"], ["hospital_bill_2.admission_date", "medicare_notice_2.inpatient_stay_from"]],
                      "The hospital billed a test separately that it did within 3 days before the inpatient admission. Medicare counts that test as part of the inpatient stay.", "%s is %d day%s before the admission on %s. The Part A deductible is already met, so the copay of {amount} is not owed." % (long_day(tested), before, "s" * (before > 1), long_day(admit)))
        else:
            x.looks_odd("A test two days before admission, at another hospital" if away else "A test four days before admission, one day outside the window", b.id + ".date_of_care")
        x.twin_facts("V10", [b.id + ".date_of_care", b.id + ".items.1.date", "medicare_notice.medicare.1.date"])
        last = admit + timedelta(days)
    if drug:
        last = max(last, clinic_drug(x, admit + timedelta(x.span("drug day", 20, 34)), notice, "medicare_notice_3" if stay else "medicare_notice"))
    if visits:
        org = "%s Medical and Surgical Group" % x.names["towns"][1]
        op = ("27447", admit) if x.has("V11") else None
        last = max(last, professional(x, "surgeon_bill", org, place(x, "practice", 1), admit + timedelta(16), op))
    x.title, x.note = "Care under Medicare this fall", x.pick("note", ["I have Medicare and no other insurance. These are my papers since October.", "I am on Medicare. Several bills came at once and I have not paid any of them.", "I have Medicare Parts A and B. I kept the notices and the records."])
    return max(last + timedelta(30), admit + timedelta(45)) + timedelta(x.n("today", 12))


def clinic_drug(x, day, notice, notice_id):
    org, sub = "%s Infusion Clinic" % x.names["towns"][3], place(x, "clinic", 3)
    bad = x.bad("V09")
    # drug, billing units on the bill, package and count that hold them, package and count that do not
    code, billed, good, short = x.pick("drug", [("J0897", 120, ("55513-0730-01", 1), ("55513-0710-01", 1)), ("J9299", 240, ("00003-3734-13", 1), ("00003-3756-14", 1)), ("J1439", 1000, ("00517-0620-01", 1), ("00517-0650-01", 1)), ("J9035", 40, ("50242-0061-01", 1), ("50242-0060-01", 1)),
                                               ("J9312", 50, ("50242-0053-06", 1), ("50242-0051-21", 1))] + ([] if x.twin == "V09" else [("J1745", 50, ("57894-0030-01", 5), ("57894-0030-01", 4)), ("J9271", 200, ("00006-3026-02", 2), ("00006-3026-02", 1)), ("J2350", 600, ("50242-0150-01", 2), ("50242-0150-01", 1)), ("J0129", 100, ("00003-2187-13", 4), ("00003-2187-13", 3))]))
    ref, (name, per, shot) = REF["drugs"][code], DRUG[code]
    ndc, packs = short if bad else good
    held = ref["packages"][ndc] * packs
    x.use("Payment limit in mills per unit", "asp_payment_limit", code, ref["limit"])
    x.use("Coinsurance, thousandths of a percent", "asp_payment_limit coinsurance_pct_thousandths", code, ref["coinsurance"])
    for pack in {ndc}:
        x.use("Billing units per package", "ndc_hcpcs", "%s %s" % (code, pack), ref["packages"][pack])
    x.unit_limit(False, code)
    price = lambda n: half_up(n * ref["limit"], 10)
    pays = lambda n: half_up(n * ref["limit"] * ref["coinsurance"], 10 ** 6)
    fee = x.fee(shot, False)
    rows = [(code + "-JZ", "%s, billed per %s unit" % (name, per), billed, price(billed), pays(billed)), (shot, SERVICE[shot], 1, fee, half_up(fee, 5))]
    b = x.bill("doctor_bill", org, sub, PROFESSIONAL, "office", [("Patient", x.patient), ("Account", x.acct("drug")), ("Date of birth", long_day(x.born)), ("Statement date", long_day(day + timedelta(27))), ("Date of care", long_day(day)), ("Bill type", "Professional"), ("Billed by", org), ("Insurance", "Medicare Part B"), ("Place of service code", "11"), ("Medicare payment locality", x.locality)])
    for c, text, n, allowed, _ in rows:
        b.add(day, c, text, n, allowed * x.span("times " + c[:5], 135, 190) // 10000 * 100)
    due = sum(r[4] for r in rows)
    b.credits = [("Medicare payment and price reduction", due - b.gross)]
    x.paper("drug_log", org, sub, "Record of medicine given", "form", ("kv", [("Patient", x.patient), ("Visit date", long_day(day))]), ("table", "drugs", [[short_day(day), name, ndc, str(packs), "None"]]), ("p", "The full contents of each package listed were given in one visit."))
    x.paper(notice_id, "Medicare Summary Notice", notice % "B (medical insurance)", "Your claims for Part B", "medicare", ("kv", [("Beneficiary", x.patient), ("Notice date", long_day(day + timedelta(22))), ("Provider", org), ("Provider accepts Medicare prices", "Yes"), ("Part B deductible for 2026", "Met before this claim")]),
            ("table", "medicare", [[short_day(day), "%s, %d unit%s" % (c.split("-")[0], n, "s" * (n > 1)), plain(y.charge), plain(allowed), plain(allowed - mine), plain(mine)] for (c, _, n, allowed, mine), y in zip(rows, b.lines)]), ("kv", [("Total you may be billed", usd(due)), ("Other insurance", "None")]))
    if bad:
        extra = pays(billed - held)
        b.limit("V09", lambda c, gross, left: left - extra)
        x.problem("V09", (b.id, 0), [["drug_log.drugs.1.ndc_on_package", "drug_log.drugs.1.packages_used"], [b.id + ".items.1.units", notice_id + ".medicare.1.service"]], "The packages used hold %d units of the drug, but %d units were billed." % (held, billed),
                  "%d - %d = %d extra units at %s per unit, of which the patient pays %s%%: {amount}." % (billed, held, billed - held, "%.3f" % (ref["limit"] / 1000), ("%.3f" % (ref["coinsurance"] / 1000)).rstrip("0").rstrip(".")))
    else:
        x.looks_odd("A large number of drug units that matches the packages used", b.id + ".items.1.units")
    x.twin_facts("V09", ["drug_log.drugs.1.ndc_on_package"])
    return day


FAMILIES = {"self_pay": self_pay, "insured": insured, "medicare_office": medicare_office, "scheduled_surgery": scheduled_surgery, "emergency_out_of_network": emergency_out_of_network,
            "consent_surgery": consent_surgery, "preventive": preventive, "refund": refund, "charity_discount": charity_discount, "medicare_stay": medicare_stay}
