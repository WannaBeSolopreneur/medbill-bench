"""Small twin cases for rules V11 to V24 and for problems that share dollars. Used by selftest.py only.

They are not benchmark cases. They show the documents and fields that each rule reads, and they go through the same build,
validator, twin check and grader as the dataset. All people, hospitals, plans, charges and plan terms are made up. Medicare
prices are worked out by hand here from data/v4_reference.json for Ohio (15202-00), and the rules must agree.
"""
from .cases import D, S, doc, m, total, usd

NAME, OHIO = "Perpetua Lindgren", "15202-00"
HOSPITAL, CLINIC, PLAN = "Ashgrove Test Hospital", "Ashgrove Test Clinic", "Fernhill Test Health Plan"
ANY = ["not_owed", "refund_due", "can_dispute"]
MEDICARE, SELF = ("Medicare Part B", None), ("None, self-pay", "Medicare (CMS)")


def share(allowed):
    return (round(allowed * 100) * 20 + 50) // 100 / 100


def bill(id, org, kind, cover, rows, *extra, acct="A-1", credits=(), balance=None):
    """rows: (date, code, service, units, charge) or, with the price and the patient's 20% share printed, (..., charge, allowed)."""
    head = [("Patient", NAME), ("Account", acct), ("Bill type", kind), ("Billed by", org), ("Insurance", cover[0])]
    head += ([("Coding rules", cover[1])] if cover[1] else []) + list(extra)
    if len(rows[0]) == 6:
        table = [[d, c, s, str(u), m(ch), m(al), m(share(al))] for d, c, s, u, ch, al in rows]
        due = round(sum(share(r[5]) for r in rows), 2)
        foot = [("Total charges", usd(sum(r[4] for r in rows))), ("Your coinsurance rate", "20%"), ("Your share", usd(due)), ("Your balance", usd(due))]
        return doc(id, org, "Billing 555-0100", "Statement", "office", ("kv", head), ("table", "lines", table), ("kv", foot))
    table = [[d, c, s, str(u), m(ch)] for d, c, s, u, ch in rows]
    foot = [("Total charges", usd(total(table)))] + [(k, usd(v)) for k, v in credits] + [("Your balance", usd(total(table) + sum(v for _, v in credits)))]
    return doc(id, org, "Billing 555-0100", "Statement", "hospital", ("kv", head), ("table", "items", table), ("kv", foot))


def record(id, *kv, table=None):
    return doc(id, CLINIC, "Office 555-0101", "Record of the visit", "form", ("kv", [("Patient", NAME), *kv]), *([("table", *table)] if table else []))


def eob(share_name, share_value, network, *extra, care="Outpatient care", acct="A-1", id="insurer_eob", day=20):
    """day: the day of November 2026 on which the plan processed the claim. acct: None for a statement that names no account."""
    return doc(id, PLAN, "Member help 555-0102", "Explanation of benefits - this is not a bill", "plan",
               ("kv", [("Patient", NAME), ("Date processed", D(2026, 11, day)), *([("Patient account", acct)] if acct else []), ("Network status", network), ("Type of care", care), *extra, (share_name, usd(share_value))]))


def problem(rule, amount, cite, at=("", 0), kinds=ANY, also=(), what="A problem with the bill."):
    return {"rule": rule, "at": list(at), "what": what, "amount": amount, "kinds": kinds, "also": list(also), "must_cite": cite, "math": "See the fixture."}


def case(docs, deciding, follows, findings, owes, **more):
    return dict({"title": "Test case", "today": "2027-01-15", "docs": docs, "note": "These are my papers.", "deciding": deciding, "follows": follows, "findings": findings, "owes": owes}, **more)


NOV3 = S(2026, 11, 3)
VISIT = ("Visit date", D(2026, 11, 3))
CAMPUS, OFFICE = "Hospital outpatient department, on campus", "Physician office"
SUM = ["hospital_bill.total_charges", "hospital_bill.your_balance"]


def t11(err):
    day = (2026, 12, 30) if err else (2026, 12, 31)
    docs = [bill("doctor_bill", CLINIC, "Professional", MEDICARE, [(S(*day), "99213", "Office visit, low complexity", 1, 180, 90.97)]),
            record("surgery_record", ("Procedure code", "29827"), ("Date of surgery", D(2026, 10, 1)), ("Practice", CLINIC)),
            record("visit_record", ("Visit date", D(*day)), ("Reason for visit", "Recovery check after the surgery"))]
    return case(docs, ["doctor_bill.lines.1.date", "visit_record.visit_date"], [],
                [problem("V11", 18.19, [["surgery_record.date_of_surgery"], ["doctor_bill.lines.1.date", "doctor_bill.lines.1.charge"]], ("doctor_bill", 1))], 0.0 if err else 18.19)


def t12(err):
    docs = [bill("doctor_bill", CLINIC, "Professional", MEDICARE, [(NOV3, "11042", "Wound cleaning, deeper layer", 1, 400, 124.33)], ("Place of service code", "11"), ("Medicare payment locality", OHIO)),
            record("visit_record", VISIT, ("Place of care", CAMPUS if err else OFFICE))]
    return case(docs, ["visit_record.place_of_care"], [], [problem("V12", 14.03, [["visit_record.place_of_care"], ["doctor_bill.lines.1.allowed"]], ("doctor_bill", 0))], 10.84 if err else 24.87)


def t13(err):
    docs = [bill("doctor_bill", CLINIC, "Professional", MEDICARE, [(NOV3, "43251", "Upper scope, growth removed with a loop", 1, 900, 169.02), (NOV3, "43239-59", "Upper scope, tissue sample", 1, 700, 120.46 if err else 12.83)],
                 ("Place of service code", "22"), ("Medicare payment locality", OHIO)),
            record("visit_record", VISIT, table=("procedures", [[NOV3, "43251", "Stomach, upper part", "1"], [NOV3, "43239", "First part of the small bowel", "1"]]))]
    return case(docs, ["doctor_bill.lines.2.allowed", "doctor_bill.lines.2.your_share"], ["doctor_bill.your_share", "doctor_bill.your_balance"],
                [problem("V13", 21.52, [["doctor_bill.lines.1.code"], ["doctor_bill.lines.2.allowed"]], ("doctor_bill", 0))], 36.37)


def t14(err):
    docs = [bill("doctor_bill", CLINIC, "Professional", MEDICARE, [(NOV3, "11042", "Wound cleaning, deeper layer", 1, 400, 124.33), (NOV3, "97597-59", "Wound cleaning, surface", 1, 260, 95.04)]),
            record("visit_record", VISIT, table=("procedures", [[NOV3, "11042", "Left heel", "1"], [NOV3, "97597", "Left heel" if err else "Right shin", "1"]]))]
    return case(docs, ["visit_record.procedures.2.body_site"], [], [problem("V14", 19.01, [["doctor_bill.lines.2.code"], ["visit_record.procedures.1.body_site", "visit_record.procedures.2.body_site"]], ("doctor_bill", 2))], 24.87 if err else 43.88)


def t14b(err):
    second = ("80048-59", "Blood chemistry group of 8 tests") if err else ("85027-59", "Blood cell count")
    docs = [bill("hospital_bill", HOSPITAL, "Hospital outpatient", SELF, [(NOV3, "80053", "Blood chemistry group of 14 tests", 1, 230), (NOV3, *second, 1, 160)])]
    return case(docs, ["hospital_bill.items.2.code"], ["hospital_bill.items.2.service"], [problem("V14", 160.0, [["hospital_bill.items.2.code"], ["hospital_bill.items.1.code"]], ("hospital_bill", 2))], 230.0 if err else 390.0)


def t15(err, directed=False):
    units, pct = ("6.4", "100%" if err else "50%") if directed else ("8.0" if err else "6.4", "100%")
    price = round((4 + float(units)) * 60 * int(pct[:-1]) / 100, 2)
    docs = [bill("anesthesia_bill", CLINIC, "Professional", SELF, [(NOV3, "01400", "Anesthesia for knee scope", 1, price)], ("Date of service", D(2026, 11, 3)), ("Base units", "4"), ("Time units billed", units), ("Price per unit", usd(60)), ("Share of full price billed", pct)),
            record("anesthesia_record", ("Anesthesia start", D(2026, 11, 3) + " at 8:00 AM"), ("Anesthesia end", D(2026, 11, 3) + " at 9:36 AM"), ("Cases directed at the same time", "3" if directed else "0"))]
    changed = "share_of_full_price_billed" if directed else "time_units_billed"
    return case(docs, ["anesthesia_bill.items.1.charge", "anesthesia_bill." + changed], ["anesthesia_bill.total_charges", "anesthesia_bill.your_balance"],
                [problem("V15", 312.0 if directed else 96.0, [["anesthesia_bill." + changed, "anesthesia_bill.items.1.charge"], ["anesthesia_record.cases_directed_at_the_same_time"] if directed else ["anesthesia_record.anesthesia_start", "anesthesia_record.anesthesia_end"]], ("anesthesia_bill", 1))],
                312.0 if directed else 624.0)


def t15b(err):
    return t15(err, True)


def t16(err):
    docs = [bill("hospital_bill", HOSPITAL, "Hospital outpatient", (PLAN, None), [(NOV3, "74177", "CT of belly and pelvis with dye", 1, 900)], credits=[("Reduction to plan price", -100 if err else -340), ("Plan payment", -420)]), eob("Your share", 140, "In network")]
    return case(docs, ["hospital_bill.your_balance"], ["hospital_bill.reduction_to_plan_price"], [problem("V16", 240.0, [["hospital_bill.your_balance"], ["insurer_eob.your_share"]], ("hospital_bill", 0))], 140.0)


def plan_summary():
    return doc("plan_summary", PLAN, "Member help 555-0102", "Benefit summary for 2026", "plan", ("kv", [("In-network yearly limit on your costs", usd(6000))]))


def t17(err):
    docs = [bill("hospital_bill", HOSPITAL, "Hospital outpatient", (PLAN, None), [(NOV3, "74177", "CT of belly and pelvis with dye", 1, 480)]),
            eob("Your share", 480, "In network", ("Counted toward the yearly limit before this claim", usd(5900 if err else 5200))), plan_summary()]
    return case(docs, ["insurer_eob.counted_toward_the_yearly_limit_before_this_claim"], [],
                [problem("V17", 380.0, [["insurer_eob.counted_toward_the_yearly_limit_before_this_claim", "plan_summary.in_network_yearly_limit_on_your_costs"], ["hospital_bill.your_balance"]])], 100.0 if err else 480.0)


def t18(err):
    second = ("70450-26", "Reading of the head CT") if err else ("71046-26", "Reading of the chest X-ray")
    docs = [bill("hospital_bill", HOSPITAL, "Hospital outpatient", (PLAN, None), [(NOV3, "70450", "Head CT, no dye", 1, 480), (NOV3, *second, 1, 150)]),
            bill("doctor_bill", CLINIC, "Professional", (PLAN, None), [(NOV3, "70450-26", "Reading of the head CT", 1, 150)], acct="B-1"),
            record("reading_report", ("Test date", D(2026, 11, 3)), ("Test code", "70450"), ("Read by", CLINIC))]
    return case(docs, ["hospital_bill.items.2.code"], ["hospital_bill.items.2.service"], [problem("V18", 150.0, [["hospital_bill.items.2.code", "hospital_bill.items.2.charge"], ["doctor_bill.items.1.code", "doctor_bill.items.1.charge"]], ("hospital_bill", 2))], 630.0 if err else 780.0)


def t19(err):
    second = ("85027", "Blood cell count") if err else ("80048", "Blood chemistry group of 8 tests")
    docs = [bill("hospital_bill", HOSPITAL, "Hospital outpatient", SELF, [(NOV3, "85025", "Blood cell count with white cell types", 1, 90), (NOV3, *second, 1, 70)])]
    return case(docs, ["hospital_bill.items.2.code"], ["hospital_bill.items.2.service"], [problem("V19", 70.0, [["hospital_bill.items.2.code", "hospital_bill.items.2.charge"], ["hospital_bill.items.1.code"]], ("hospital_bill", 2))], 90.0 if err else 160.0)


def t20(err):
    n = 8 if err else 6
    docs = [bill("doctor_bill", CLINIC, "Professional", SELF, [(NOV3, "97110", "Exercise therapy, per 15 minutes", n, 45 * n)], ("Place of service code", "11"), ("Medicare payment locality", OHIO)),
            record("visit_record", VISIT, table=("units_record", [[NOV3, "97110", "6"]]))]
    return case(docs, ["doctor_bill.items.1.units", "doctor_bill.items.1.charge", "doctor_bill.your_balance"], ["doctor_bill.total_charges"], [problem("V20", 90.0, [["doctor_bill.items.1.units"], ["visit_record.units_record.1.units_documented"]], ("doctor_bill", 1))], 270.0)


def t20b(err):
    """Blood draws: three units for one visit, and a record that shows two. All draws of one visit are one unit."""
    n = 3 if err else 1
    docs = [bill("hospital_bill", HOSPITAL, "Hospital outpatient", SELF, [(NOV3, "99283", "Emergency visit, middle level", 1, 890), (NOV3, "36415", "Blood draw", n, 40 * n)]),
            record("visit_record", VISIT, table=("units_record", [[NOV3, "36415", "2"]]))]
    return case(docs, ["hospital_bill.items.2.units", "hospital_bill.items.2.charge", "hospital_bill.your_balance"], ["hospital_bill.total_charges"], [problem("V20", 80.0, [["hospital_bill.items.2.units"]], ("hospital_bill", 2))], 930.0)


def t21(err):
    docs = [bill("hospital_bill", HOSPITAL, "Hospital outpatient", SELF, [(NOV3, "73110", "X-ray of the wrist, full set", 1, 290), (NOV3, "73110" if err else "73110-76", "X-ray of the wrist, full set", 1, 290)])]
    return case(docs, ["hospital_bill.items.2.code"], [], [problem("V21", 290.0, [["hospital_bill.items.1.code"], ["hospital_bill.items.2.code"]], ("hospital_bill", 2))], 290.0 if err else 580.0)


def t22(err):
    price = 640 if err else 530
    docs = [bill("hospital_bill", HOSPITAL, "Hospital outpatient", SELF, [(NOV3, "70450", "Head CT, no dye", 1, price)])]
    return case(docs, ["hospital_bill.items.1.charge", *SUM], [], [problem("V22", 533.19, [["hospital_bill.items.1.charge"]], ("hospital_bill", 1), ["can_dispute"])], 640.0 if err else 530.0,
                owes_any=[640.0, 106.81] if err else [530.0])


def t23(err):
    docs = [bill("doctor_bill", CLINIC, "Professional", (PLAN, None), [(NOV3, "99285", "Emergency visit, highest level", 1, 1400)], credits=[("Reduction to plan price", 0 if err else -750), ("Plan payment", -500)]),
            eob("Your in-network share", 150, "Out of network", care="Emergency")]
    return case(docs, ["doctor_bill.your_balance"], ["doctor_bill.reduction_to_plan_price"], [problem("V23", 750.0, [["doctor_bill.your_balance"], ["insurer_eob.your_in_network_share", "insurer_eob.type_of_care", "insurer_eob.network_status"]], ("doctor_bill", 0))], 150.0)


def aid(income):
    form = doc("aid_application", HOSPITAL, "Billing 555-0100", "Financial assistance application", "form",
               ("kv", [("Applicant", NAME), ("Account", "A-1"), ("Application date", D(2026, 12, 1)), ("Application complete", "Yes"), ("People in household", "4"), ("Household income for the last 12 months", usd(income)), ("Where the household lives", "48 states or DC")]))
    policy = doc("aid_policy", HOSPITAL, "Billing 555-0100", "Financial assistance policy", "form",
                 ("table", "tiers", [["Up to 200% of the guideline", "100%"], ["Above 200% and up to 300% of the guideline", "60%"], ["Above 300% of the guideline", "0%"]]), ("kv", [("Amounts generally billed percentage", "45% of gross charges")]))
    return [form, policy]


COVERED = (("First bill date", D(2026, 11, 20)), ("Hospital ownership", "Voluntary non-profit - Private"), ("Tax status", "501(c)(3) tax-exempt"))
INCOME = "aid_application.household_income_for_the_last_12_months"


def t24(err):
    docs = [bill("hospital_bill", HOSPITAL, "Hospital outpatient", SELF, [(NOV3, "99284", "Emergency visit, higher level", 1, 1420), (NOV3, "73610", "X-ray of the ankle, full set", 1, 380)], *COVERED)] + aid(98900 if err else 99100)
    return case(docs, [INCOME], [], [problem("V24", 1080.0, [[INCOME, "aid_application.people_in_household"], ["hospital_bill.your_balance"]], ("hospital_bill", 0))], 720.0 if err else 1800.0)


# ---- several problems at once --------------------------------------------------------------------------------------

def b(row, col):
    return "hospital_bill.items.%d.%s" % (row, col)


def m01(err):
    """Five problems of five kinds on one self-pay bill, on different lines. The twin has the look-alikes."""
    rows = [("85025", "Blood cell count with white cell types", 1, 90), ("85027", "Blood cell count", 1, 70) if err else ("80048", "Blood chemistry group of 8 tests", 1, 70),
            ("73110", "X-ray of the wrist, full set", 1, 290), ("73110" if err else "73110-76", "X-ray of the wrist, full set", 1, 290),
            ("36415", "Blood draw", 3 if err else 1, 120 if err else 40), ("70450", "Head CT, no dye", 1, 700 if err else 520), ("99283", "Emergency visit, middle level", 1, 890)]
    docs = [bill("hospital_bill", HOSPITAL, "Hospital outpatient", SELF, [(NOV3, *r) for r in rows])]
    found = [problem("V19", 70.0, [[b(2, "code")], [b(1, "code")]], ("hospital_bill", 2)), problem("V21", 290.0, [[b(3, "code")], [b(4, "code")]], ("hospital_bill", 4)),
             problem("V20", 80.0, [[b(5, "units")]], ("hospital_bill", 5)), problem("V22", 593.19, [[b(6, "charge")]], ("hospital_bill", 6), ["can_dispute"])]
    return case(docs, [b(2, "code"), b(4, "code"), b(5, "units"), b(5, "charge"), b(6, "charge"), *SUM], [b(2, "service")], found, 2010.0 if err else 2190.0,
                owes_any=[2010.0, 1416.81] if err else [2190.0], hard_negatives=[{"about": "Under five times the Medicare rate", "facts": [b(7, "charge")]}])


def m02(err):
    """Problems that vanish with a duplicate: the copy is also marked up, and the copy pushes the units over the limit."""
    rows = [("70450", "Head CT, no dye", 1, 700 if err else 520), ("70450" if err else "70450-76", "Head CT, no dye", 1, 700 if err else 520),
            ("96374", "Medicine pushed into a vein, first drug", 1, 220), ("96374", "Medicine pushed into a vein, first drug", 1, 220) if err else ("99283", "Emergency visit, middle level", 1, 220)]
    docs = [bill("hospital_bill", HOSPITAL, "Hospital outpatient", SELF, [(NOV3, *r) for r in rows])]
    found = [problem("V21", 700.0, [[b(1, "code")], [b(2, "code")]], ("hospital_bill", 2), also=[106.81]), problem("V21", 220.0, [[b(3, "code")], [b(4, "code")]], ("hospital_bill", 4), also=[0.0]),
             problem("V22", 593.19, [[b(1, "charge")]], ("hospital_bill", 1), ["can_dispute"])]
    gone = [dict(problem("V22", 593.19, [[b(2, "charge")]], ("hospital_bill", 2)), why="The whole line is a duplicate."), dict(problem("V20", 220.0, [[b(3, "units")], [b(4, "units")]], ("hospital_bill", 4)), why="One unit is left when the duplicate is gone.")]
    return case(docs, [b(1, "charge"), b(2, "code"), b(2, "charge"), b(4, "code"), b(4, "service"), *SUM], [], found, 920.0 if err else 1480.0, owes_any=[920.0, 326.81] if err else [1480.0], absorbed=gone)


def m03(err):
    """Three problems on the same dollars: a duplicate, a bill above the plan's statement, and a yearly limit nearly used up."""
    ct = "CT of belly and pelvis with dye"
    docs = [bill("hospital_bill", HOSPITAL, "Hospital outpatient", (PLAN, None), [(NOV3, "74177", ct, 1, 2900, 1000), (NOV3, "74177" if err else "74177-76", ct, 1, 2900, 1000), (NOV3, "80053", "Blood chemistry group of 14 tests", 1, 300, 100)]),
            eob("Your share", 190 if err else 420, "In network", ("Counted toward the yearly limit before this claim", usd(5850 if err else 5500))), plan_summary()]
    h, used = "hospital_bill.lines.%d.%s", "insurer_eob.counted_toward_the_yearly_limit_before_this_claim"
    found = [problem("V21", 200.0, [[h % (1, "code")], [h % (2, "code")]], ("hospital_bill", 2), also=[0.0]), problem("V16", 30.0, [["hospital_bill.your_balance"], ["insurer_eob.your_share"]], ("hospital_bill", 0), also=[0.0, 230.0]),
             problem("V17", 40.0, [["hospital_bill.your_balance"], [used, "plan_summary.in_network_yearly_limit_on_your_costs"]], also=[270.0])]
    return case(docs, [h % (2, "code"), "insurer_eob.your_share", used], [], found, 150.0 if err else 420.0)


def m04(err):
    """Charity care on a bill with a duplicate. The discount applies to what is left without the duplicate."""
    docs = [bill("hospital_bill", HOSPITAL, "Hospital outpatient", SELF, [(NOV3, "99284", "Emergency visit, higher level", 1, 1000), (NOV3, "73610", "X-ray of the ankle, full set", 1, 380), (NOV3, "73610" if err else "73610-76", "X-ray of the ankle, full set", 1, 380)], *COVERED)] + aid(98900 if err else 99100)
    found = [problem("V21", 380.0, [[b(2, "code")], [b(3, "code")]], ("hospital_bill", 3), also=[152.0]), problem("V24", 828.0, [[INCOME, "aid_application.people_in_household"], ["hospital_bill.your_balance"]], ("hospital_bill", 0), also=[1056.0])]
    return case(docs, [b(3, "code"), INCOME], [], found, 552.0 if err else 1760.0)


def m05(err):
    """Office prices for scopes done at the hospital, and the second scope at full price. The place is corrected first."""
    pay = (509.35, 390.04) if err else (169.02, 12.83)
    docs = [bill("doctor_bill", CLINIC, "Professional", MEDICARE, [(NOV3, "43251", "Upper scope, growth removed with a loop", 1, 900, pay[0]), (NOV3, "43239-59", "Upper scope, tissue sample", 1, 700, pay[1])], ("Place of service code", "11" if err else "22"), ("Medicare payment locality", OHIO)),
            record("visit_record", VISIT, ("Place of care", CAMPUS), table=("procedures", [[NOV3, "43251", "Stomach, upper part", "1"], [NOV3, "43239", "First part of the small bowel", "1"]]))]
    x = "doctor_bill.lines.%d.%s"
    found = [problem("V12", 121.99, [["visit_record.place_of_care"], [x % (1, "allowed"), x % (2, "allowed")]], ("doctor_bill", 0), also=[143.51]), problem("V13", 21.52, [[x % (1, "code")], [x % (2, "allowed")]], ("doctor_bill", 0))]
    return case(docs, [x % (1, "allowed"), x % (2, "allowed"), "doctor_bill.place_of_service_code", x % (1, "your_share"), x % (2, "your_share"), "doctor_bill.your_balance"], ["doctor_bill.your_share"], found, 36.37)


def m06(err):
    """The yearly limit across three claims: the hospital's (which prints the counter), then the protected surgeon's and the
    anesthesia group's. 700 is left of the limit. The notice came 45.5 hours ahead, so the surgeon's 180 counts too. In the twin
    the notice came in time, the surgeon may bill the balance, it does not count, and 700 is enough for 600 + 90."""
    late = D(2026, 11, 1) + " at 10:30 AM" if err else D(2026, 10, 28) + " at 10:30 AM"
    docs = [bill("surgeon_bill", CLINIC, "Professional", (PLAN, None), [(NOV3, "29881", "Knee scope, cartilage trim", 1, 4000)], acct="S-1", credits=[("Plan payment", -420)]),
            eob("Your in-network share", 180, "Out of network", ("Place of care", HOSPITAL), ("Place of care network status", "In network"), care="Scheduled surgery", acct=None, day=24),
            doc("consent_form", CLINIC, "Office 555-0101", "Surprise billing protection notice and consent", "form",
                ("kv", [("Patient", NAME), ("Appointment made on", D(2026, 10, 12)), ("Date and time of surgery", D(2026, 11, 3) + " at 8:00 AM"), ("Notice received by patient", late), ("Signed by patient", D(2026, 11, 2) + " at 6:15 PM")])),
            bill("hospital_bill", HOSPITAL, "Hospital outpatient", (PLAN, None), [(NOV3, "29881", "Operating room and recovery", 1, 600)], acct="H-1"),
            eob("Your share", 600, "In network", ("Counted toward the yearly limit before this claim", usd(5300)), acct="H-1", id="insurer_eob_2", day=20),
            bill("anesthesia_bill", CLINIC, "Professional", (PLAN, None), [(NOV3, "01400", "Anesthesia for knee scope", 1, 90)], acct="N-1"),
            eob("Your share", 90, "In network", acct="N-1", id="insurer_eob_3", day=26), plan_summary()]
    found = [problem("V07", 3400.0, [["consent_form.notice_received_by_patient"], ["surgeon_bill.your_balance", "insurer_eob.your_in_network_share"]], ("surgeon_bill", 0)),
             problem("V17", 170.0, [["insurer_eob_2.counted_toward_the_yearly_limit_before_this_claim", "plan_summary.in_network_yearly_limit_on_your_costs"], ["hospital_bill.your_balance", "insurer_eob_2.your_share", "surgeon_bill.your_balance", "insurer_eob.your_in_network_share", "anesthesia_bill.your_balance", "insurer_eob_3.your_share"]])]
    return case(docs, ["consent_form.notice_received_by_patient"], [], found, 700.0 if err else 4270.0)


PAIRS = {"T11": t11, "T12": t12, "T13": t13, "T14": t14, "T14b": t14b, "T15": t15, "T15b": t15b, "T16": t16, "T17": t17, "T18": t18, "T19": t19, "T20": t20, "T20b": t20b, "T21": t21, "T22": t22, "T23": t23, "T24": t24,
         "M01": m01, "M02": m02, "M03": m03, "M04": m04, "M05": m05, "M06": m06}


def all_fixtures():
    """[(case_id, pair, is_error, case)], the shape of cases.all_cases()."""
    out = []
    for i, (p, f) in enumerate(PAIRS.items()):
        for j, err in enumerate((True, False)):
            out.append(("FX4-%03d" % (2 * i + j + 1), p, err, f(err)))
    return out
