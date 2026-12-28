"""Self-test of the v4 grader, rules and fact reader: python -m medbill_bench.v4.selftest     No network, no model.

--dataset dataset_v4_private runs the tests of a whole dataset on another folder. The tests of the rules and of the 20 pilot
cases always use dataset_v4 and the fixtures, so they run only for the public set.
"""
import argparse
import copy
import json
import os
import random
import shutil
import sys
import tempfile
from datetime import date

from ..cms_lookup import BASE
from . import fixtures, reference, rules, twin_diff
from .build import build
from .holidays import business_days_before, federal_holidays, is_business_day, observed
from .facts import Facts, read_document, typed
from .grader import MAX_LINES, grade, grade_case, key_findings, load_dataset, parse_reply
from .oracle import answer_for
from .prompt import build_prompt
from .reference import OutOfScope
from .render import TABLES
from .roster import is_private, private_specs, read_seed
from .validate import LEAK, check_case

results = []


def ck(name, ok):
    results.append((name, bool(ok)))
    if not ok:
        print("FAIL", name)


def facts_of(docs):
    """Facts of unrendered documents, through the same reader."""
    out = []
    for d in docs:
        lines = []
        for b in d["blocks"]:
            if b[0] in ("kv", "kv2"):
                lines += ["%s: %s" % x for x in b[1]]
            elif b[0] == "table":
                lines += ["   ".join(c[0] for c in TABLES[b[1]])] + ["   ".join(r) for r in b[2]]
        out += read_document(d["id"], lines)
    return Facts({"facts": out})


def found(f):
    return {(x.rule, x.doc, x.row): x.mills for x in rules.run(f).found}


def rule_tests():
    """V11 to V24 at their edges, by changing facts of a fixture. want: {rule: mills}, or None if the rules must stop."""
    def edge(name, p, changes, want, err=True, drop=()):
        f = facts_of(fixtures.PAIRS[p](err)["docs"])
        unknown = [k for k in list(drop) if k not in f]
        f.update(changes)
        for k in drop:
            f.pop(k, None)
        try:
            got = {r: a for r, (a, _) in rules.findings(f).items()}
        except OutOfScope:
            got = None
        ck("%s: %s" % (p, name), got == want and not unknown)

    day, op = lambda s: typed(s)[1], typed("10/01/2026")[1]
    line, seen = "doctor_bill.lines.1.", "visit_record.visit_date"
    ck("the manual's example: surgery January 5, last day April 5", date(2026, 1, 5).toordinal() + 90 == date(2026, 4, 5).toordinal())
    for n, want in ((-2, {}), (-1, {"V11": 18190}), (0, {"V11": 18190}), (1, {"V11": 18190}), (89, {"V11": 18190}), (90, {"V11": 18190}), (91, {})):
        edge("visit on day %d" % n, "T11", {line + "date": op + n, seen: op + n}, want)
    edge("a new problem", "T11", {"visit_record.reason_for_visit": "New problem, not related to the surgery"}, {})
    edge("the visit that decided on surgery, the day before", "T11", {line + "date": op - 1, seen: op - 1, "visit_record.reason_for_visit": "Visit to decide on the surgery"}, {})
    edge("a reason the rule does not know", "T11", {"visit_record.reason_for_visit": "Other"}, None)
    edge("another practice", "T11", {"surgery_record.practice": "Another Clinic"}, {})
    edge("aftercare handed to another practice", "T11", {"surgery_record.aftercare_given_to_another_practice": True}, {})
    edge("a 10-day procedure is out of scope", "T11", {"surgery_record.procedure_code": "10060"}, None)
    edge("not a Medicare bill", "T11", {"doctor_bill.insurance": "Fernhill Test Health Plan"}, {})

    for code, want in ((11, {"V12": 14030}), (22, {"V12": 14030}), (19, {"V12": 14030})):
        edge("hospital patient, place code %d" % code, "T12", {"doctor_bill.place_of_service_code": code}, want)
    edge("off campus department", "T12", {"visit_record.place_of_care": "Hospital outpatient department, off campus"}, {"V12": 14030})
    edge("no visit record, the bill says 22", "T12", {"doctor_bill.place_of_service_code": 22}, {"V12": 14030}, drop=["visit_record.place_of_care"])
    edge("no visit record, the bill says 19", "T12", {"doctor_bill.place_of_service_code": 19}, {"V12": 14030}, drop=["visit_record.place_of_care"])
    edge("no visit record, the bill says 11", "T12", {}, {}, drop=["visit_record.place_of_care"])
    edge("already at the hospital price", "T12", {line + "allowed": 54190, line + "your_share": 10840}, {})
    edge("unknown locality", "T12", {"doctor_bill.medicare_payment_locality": "00000-00"}, None)

    edge("scopes of two families", "T13", {"doctor_bill.lines.2.code": "52204", "visit_record.procedures.2.procedure_code": "52204"}, {})
    edge("same site, so the second scope is not separate at all", "T13", {"visit_record.procedures.2.body_site": "Stomach, upper part"}, {"V14": 24090})
    edge("scopes on two days", "T13", {"doctor_bill.lines.2.date": op}, {})

    edge("same site, separate session", "T14", {"visit_record.procedures.2.session": 2}, {})
    edge("XS with only a separate session", "T14", {"visit_record.procedures.2.session": 2, "doctor_bill.lines.2.code": "97597-XS"}, {"V14": 19010})
    edge("XS with a separate site", "T14", {"doctor_bill.lines.2.code": "97597-XS"}, {}, err=False)
    edge("XE with only a separate site", "T14", {"doctor_bill.lines.2.code": "97597-XE"}, {"V14": 19010}, err=False)
    edge("no modifier at all", "T14", {"doctor_bill.lines.2.code": "97597"}, {"V19": 19010})
    edge("no record of the sites", "T14", {}, None, drop=["visit_record.procedures.2." + c for c in ("date", "procedure_code", "body_site", "session")])
    record = {"visit_record.procedures.%d.%s" % (i, c): v for i, code in ((1, "80053"), (2, "80048")) for c, v in (("date", typed("11/03/2026")[1]), ("procedure_code", code), ("body_site", "Arm %d" % i), ("session", i))}
    edge("indicator 0 stays bundled with a separate site and session", "T14b", record, {"V14": 160000})
    edge("indicator 0 without a modifier", "T14b", {"hospital_bill.items.2.code": "80048"}, {"V19": 160000})

    start = typed("November 3, 2026 at 8:00 AM")[1]
    edge("96 minutes are 6.4 units, 97 are 6.5", "T15", {"anesthesia_record.anesthesia_end": start + 97}, {"V15": 90000})
    edge("half price is right for a directed case", "T15b", {}, {}, err=False)
    for n, want in ((0, {}), (1, None), (2, {"V15": 312000}), (4, {"V15": 312000}), (5, None)):
        edge("%d directed cases" % n, "T15b", {"anesthesia_record.cases_directed_at_the_same_time": n}, want)

    edge("one cent above the plan's statement", "T16", {"hospital_bill.your_balance": 140010}, {"V16": 10})
    edge("out of network, not an emergency", "T16", {"insurer_eob.network_status": "Out of network"}, {})
    edge("the statement names no known account", "T16", {"insurer_eob.patient_account": "Z-9"}, None)
    edge("limit already met", "T17", {"insurer_eob.counted_toward_the_yearly_limit_before_this_claim": 6000000}, {"V17": 480000})
    edge("out of network, not an emergency", "T17", {"insurer_eob.network_status": "Out of network"}, {})

    edge("the hospital's own reader", "T18", {"reading_report.read_by": "Ashgrove Test Hospital"}, {"V18": 150000})
    edge("no report says who read it", "T18", {}, None, drop=["reading_report.read_by"])
    edge("two tests on two days", "T18", {"doctor_bill.items.1.date": op}, {})
    edge("no Medicare coding rules on the bill", "T19", {}, {}, drop=["hospital_bill.coding_rules"])
    edge("modifier 59 without a record", "T19", {"hospital_bill.items.2.code": "85027-59"}, None)
    edge("modifier 91 separates the pair", "T19", {"hospital_bill.items.2.code": "85027-91"}, {})
    edge("on two days", "T19", {"hospital_bill.items.2.date": op}, {})
    edge("a code that is not in the reference file", "T19", {"hospital_bill.items.2.code": "99999"}, None)

    edge("the record shows 8 units, indicator 3", "T20", {"visit_record.units_record.1.units_documented": 8}, {})
    edge("7 units", "T20", {"doctor_bill.items.1.units": 7, "doctor_bill.items.1.charge": 315000, "doctor_bill.your_balance": 315000}, {"V20": 45000})
    edge("over the limit at two unit prices: which units come off is not known", "T20", {"doctor_bill.items.2.date": typed("11/03/2026")[1], "doctor_bill.items.2.code": facts_of(fixtures.PAIRS["T20"](True)["docs"])["doctor_bill.items.1.code"], "doctor_bill.items.2.service": "Second line", "doctor_bill.items.2.units": 1, "doctor_bill.items.2.charge": 10000}, None)
    edge("the hospital limit is 8", "T20", {"doctor_bill.bill_type": "Hospital outpatient"}, {})
    for mod in ("77", "RT", "59", "91"):
        edge("second line with modifier " + mod, "T21", {"hospital_bill.items.2.code": "73110-" + mod}, {})
    edge("the record shows two", "T21", {"r.units_record.1.date": typed("11/03/2026")[1], "r.units_record.1.code": "73110", "r.units_record.1.units_documented": 2}, {})
    edge("another day", "T21", {"hospital_bill.items.2.date": op}, {})
    c = "hospital_bill.items.1.charge"
    edge("exactly five times", "T22", {c: 534050, "hospital_bill.your_balance": 534050}, {"V22": 427240})
    edge("one cent below five times", "T22", {c: 534040, "hospital_bill.your_balance": 534040}, {})
    edge("a patient with insurance", "T22", {"hospital_bill.insurance": "Fernhill Test Health Plan"}, {})

    edge("in network", "T23", {"insurer_eob.network_status": "In network", "insurer_eob.your_share": 150000}, {"V16": 750000})
    near = {"insurer_eob.counted_toward_the_yearly_limit_before_this_claim": 5900000, "plan_summary.in_network_yearly_limit_on_your_costs": 6000000}
    edge("emergency care near the yearly limit", "T23", near, {"V23": 750000, "V17": 50000})
    f = dict_facts(facts_of(fixtures.PAIRS["T23"](True)["docs"]), near)
    ck("T23: balance billing does not count toward the yearly limit, so V17 is worth 50 in any order", {x.rule: also for x, also in rules.settle(f)["findings"]} == {"V23": [], "V17": []})
    edge("planned care out of network", "T23", {"insurer_eob.type_of_care": "Planned care"}, {})
    edge("ground ambulance is out of scope", "T23", {"doctor_bill.bill_type": "Ground ambulance"}, None)
    inc, own, tax = fixtures.INCOME, "hospital_bill.hospital_ownership", "hospital_bill.tax_status"
    edge("income exactly 300%", "T24", {inc: 99000000}, {"V24": 1080000})
    edge("income one cent above 300%", "T24", {inc: 99000010}, {})
    edge("income exactly 200%", "T24", {inc: 66000000}, {"V24": 1800000})
    edge("40% of charges would be right, but the limit is 25%", "T24", {"aid_policy.amounts_generally_billed_percentage": 25000}, {"V24": 1350000})
    edge("household of five", "T24", {inc: 99100000, "aid_application.people_in_household": 5}, {"V24": 1080000})
    edge("household of ten: 55,720 + 2 x 5,680", "T24", {inc: 134160000, "aid_application.people_in_household": 10}, {"V24": 1800000})
    edge("Alaska", "T24", {inc: 99100000, "aid_application.where_the_household_lives": "Alaska"}, {"V24": 1080000})
    edge("the written policy binds a for-profit hospital too", "T24", {own: "Proprietary", tax: "For-profit corporation"}, {"V24": 1080000})
    edge("no stated tax status", "T24", {}, {"V24": 1080000}, drop=[tax])
    edge("incomplete application", "T24", {"aid_application.application_complete": False}, {})
    first = typed("11/20/2026")[1]
    edge("application on day 240", "T24", {"aid_application.application_date": first + 240}, {"V24": 1080000})
    edge("application on day 241", "T24", {"aid_application.application_date": first + 241}, {})
    used, on = "insurer_eob_2.counted_toward_the_yearly_limit_before_this_claim", "insurer_eob_3.date_processed"
    late = {"V07": 3400000}
    edge("yearly limit over three claims, 1 dollar left over", "M06", {used: 5129000}, late)
    edge("yearly limit over three claims, exactly used up", "M06", {used: 5130000}, late)
    edge("yearly limit over three claims, one cent too much", "M06", {used: 5130010}, dict(late, V17=10))
    edge("a claim processed before the counter is already in it", "M06", {on: typed("11/19/2026")[1]}, dict(late, V17=80000))
    edge("a claim processed on the day of the counter: the order is not known", "M06", {on: typed("11/20/2026")[1]}, None)
    edge("the same, but it cannot change the answer", "M06", {on: typed("11/20/2026")[1], used: 5000000}, late)
    no_eob = ["insurer_eob_3." + k for k in ("patient", "date_processed", "patient_account", "network_status", "type_of_care", "your_share")]
    edge("a bill with no plan statement could change the answer", "M06", {}, None, drop=no_eob)
    edge("a bill with no plan statement cannot change the answer", "M06", {used: 5000000}, late, drop=no_eob)
    edge("valid consent: the surgeon's bill does not count", "M06", {}, {}, err=False)
    edge("valid consent, less room: hospital and anesthesia only", "M06", {used: 5400000}, {"V17": 90000}, err=False)
    edge("care at a place outside the network is not protected", "M06", {"insurer_eob.place_of_care_network_status": "Out of network", used: 5400000}, {"V17": 90000}, err=False)
    edge("an earlier claim that a rule corrected makes the counter unsafe", "M06", {"insurer_eob_3.your_share": 80000, on: typed("11/19/2026")[1]}, None)

    draw = "hospital_bill.items.2."
    edge("one blood draw", "T20b", {draw + "units": 1, draw + "charge": 40000, "hospital_bill.your_balance": 930000, "hospital_bill.total_charges": 930000}, {})
    edge("two blood draws in one visit, exactly the daily limit", "T20b", {draw + "units": 2, draw + "charge": 80000, "hospital_bill.your_balance": 970000, "hospital_bill.total_charges": 970000}, {"V20": 40000})
    edge("a record of three draws does not show three visits", "T20b", {"visit_record.units_record.1.units_documented": 3}, {"V20": 80000})
    line = "surgeon_bill.items.1."
    copy_line = {line.replace(".1.", ".2.") + c: v for c, v in facts_of(fixtures.PAIRS["M06"](True)["docs"]).rows("surgeon_bill.items")[0].items()}
    twice = dict(copy_line, **{"surgeon_bill.your_balance": 7580000, "surgeon_bill.total_charges": 8000000})
    edge("a wrong line on an out-of-network bill comes off at its full charge", "M06", twice, {"V21": 4000000, "V07": 3400000, "V17": 170000})
    edge("the same on an in-network bill stops the rules", "M06", dict(twice, **{"insurer_eob.network_status": "In network"}), None)
    ck("every CMS ownership value is nonprofit or not as in the table", {o for o, n in reference.DATA["ownership"].items() if n} == rules.S.NONPROFIT_OWNERSHIP)


def many_problem_tests():
    """The fixtures through the real build, validator, twin check and grader, then answers that split or repeat dollars."""
    specs = fixtures.all_fixtures()
    with tempfile.TemporaryDirectory() as tmp:
        build(tmp, specs)
        for c in specs:
            bad = check_case(tmp, *c)[0]
            ck("fixture %s %s is valid %s" % (c[1], "error" if c[2] else "clean", bad), not bad)
        for p in twin_diff.load(os.path.join(tmp, "pairs.json")):
            bad = twin_diff.compare(tmp, p)[0]
            ck("fixture %s twins differ only where declared %s" % (p["pair"], bad), not bad)
        data = load_dataset(tmp)
        answer_path = os.path.join(tmp, "answers", next(c[0] for c in specs if c[1] == "M03" and c[2]) + ".json")
        with open(answer_path, encoding="utf-8") as f:
            saved = json.load(f)
        for name, change in (("a wrong amount", lambda t: t["findings"][1].update(amount_usd=31.0)), ("a missing finding", lambda t: t["findings"].pop()), ("a wrong accepted amount", lambda t: t["findings"][1].update(also_accepted_usd=[])),
                             ("a wrong balance", lambda t: t.update(accepted_balances_usd=[151.0], patient_should_owe=151.0)), ("a wrong line", lambda t: t["findings"][0].update(at=["hospital_bill", 1])),
                             ("an invented absorbed problem", lambda t: t.update(absorbed=[dict(t["findings"][0], amount_alone_usd=5.0)]))):
            t = copy.deepcopy(saved)
            change(t)
            with open(answer_path, "w", encoding="utf-8") as f:
                json.dump(t, f)
            ck("validator notices " + name, check_case(tmp, *next(c for c in specs if c[1] == "M03" and c[2]))[0])
    key = {c: answer_for(t) for c, (t, _) in data.items()}
    err = {t["pair"]: c for c, (t, _) in data.items() if t["variant"] == "error"}
    clean = {t["pair"]: c for c, (t, _) in data.items() if t["variant"] == "clean"}
    r = grade(key, data)
    ck("fixture key scores 100%", r["score"] == 1 and r["problems_caught"] == r["problems"] and r["pairs_solved_with_balances"] == r["pairs"] and not r["extra_findings_on_error_cases"])
    ck("every rule from V11 to V24 has a fixture", set(r["by_rule"]) >= {"V%d" % i for i in range(11, 25)})
    silent = grade({c: {"findings": [], "patient_should_owe": 0} for c in data}, data)
    ck("silence catches nothing", silent["score"] == 0 and silent["problems_caught"] == 0)

    def one(p, change, variant=err):
        a = copy.deepcopy(key[variant[p]])
        change(a)
        return next(c for c in grade(dict(key, **{variant[p]: a}), data)["case_rows"] if c["case_id"] == variant[p])

    def caught(row):
        return [(x["rule"], x["caught"]) for x in row["problems"]]
    for p in ("M01", "M02", "M03", "M04", "M05", "M06"):
        n = len(key[err[p]]["findings"])
        for i in range(n):
            row = one(p, lambda a: a["findings"].pop(i))
            ck("%s: problem %d missed costs that one only" % (p, i + 1), [x for _, x in caught(row)] == [j != i for j in range(n)] and not row["caught"] and row["owes_right"])
            row = one(p, lambda a: a["findings"][i].update(amount_usd=a["findings"][i]["amount_usd"] + 1.02))
            ck("%s: problem %d with a wrong amount" % (p, i + 1), [x for _, x in caught(row)] == [j != i for j in range(n)] and row["extra_findings"] == 1)
            row = one(p, lambda a: a["findings"].append(copy.deepcopy(a["findings"][i])))
            # M02 problem 2: the repeat reads the same as the absorbed unit limit problem (same lines, same 220), so it is neutral
            ck("%s: problem %d reported twice counts once" % (p, i + 1), row["caught"] and row["extra_findings"] == (0 if (p, i) == ("M02", 1) else 1))
        ck(p + ": order of the findings does not matter", one(p, lambda a: a["findings"].reverse())["caught"])
        double = sum(f["amount_usd"] for f in key[err[p]]["findings"])
        ck(p + ": a wrong balance is scored apart", one(p, lambda a: a.update(patient_should_owe=a["patient_should_owe"] + double))["owes_right"] is False)
        false = one(p, lambda a: a.update(findings=copy.deepcopy(key[err[p]]["findings"][:2])), clean)
        ck(p + ": findings on the clean twin are false alarms", false["extra_findings"] == 2 and not false["clean"])

    # shared dollars: 420 billed, 200 of it a duplicate, plan statement 190, yearly limit leaves 150
    amounts = lambda *xs: (lambda a: [f.update(amount_usd=x) for f, x in zip(a["findings"], xs)])
    ck("M03: each problem alone is accepted, the balance shows the shared dollars", one("M03", amounts(200, 230, 270))["caught"])
    ck("M03: in the documented order", one("M03", amounts(200, 30, 40))["caught"])
    ck("M03: an amount that fits no way of counting", caught(one("M03", amounts(200, 130, 40))) == [("V21", True), ("V16", False), ("V17", True)])
    ck("M03: subtracting the shared dollars twice gives a wrong balance", one("M03", lambda a: a.update(patient_should_owe=0))["owes_right"] is False)
    ck("M04: the discount taken first", one("M04", amounts(152, 1056))["caught"])
    ck("M02: an absorbed problem is neither right nor wrong", one("M02", lambda a: a["findings"].append({"what_is_wrong": "Two units, limit one", "evidence": [{"document": "hospital_bill", "field": "unused"}], "amount_usd": 220, "amount_kind": "not_owed"}))["extra_findings"] == 1)
    gone = data[err["M02"]][0]["absorbed"]
    as_finding = lambda k: {"what_is_wrong": "x", "evidence": [{"document": g["lines"][0][0], "line": g["lines"][0][1]} for g in k["evidence_groups"]], "amount_usd": k["amount_alone_usd"], "amount_kind": "not_owed"}
    for k in gone:
        row = one("M02", lambda a: a["findings"].append(as_finding(k)))
        ck("M02: reporting absorbed %s adds no false alarm" % k["rule"], row["caught"] and row["extra_findings"] == 0)
        ck("M02: absorbed %s alone does not replace the duplicate it hides behind" % k["rule"], not one("M02", lambda a: a.update(findings=[as_finding(k)]))["caught"])
    hard = data[err["M01"]][0]["hard_negatives"][0]["lines"][0]
    flag = {"what_is_wrong": "Price too high", "evidence": [{"document": hard[0], "line": hard[1]}], "amount_usd": 611.11, "amount_kind": "can_dispute"}
    row = one("M01", lambda a: a["findings"].append(flag))
    ck("M01: flagging the hard negative line is a false alarm", row["hard_negatives_flagged"] == 1 and row["extra_findings"] == 1 and row["caught"])
    for x, ok in ((2010.0, True), (1416.81, True), (1700.0, False)):
        ck("M01: balance %.2f %s" % (x, "fits: a price dispute is open" if ok else "fits neither outcome"), one("M01", lambda a: a.update(patient_should_owe=x))["owes_right"] is ok)
    ck("a single clean case with no twin can be graded", grade({clean["M01"]: key[clean["M01"]]}, {clean["M01"]: data[clean["M01"]]})["score"] == 1)
    ck("rule numbers in a document are noticed", LEAK.search("see V17") and LEAK.search("V03") and not LEAK.search("V25"))

    # a pilot rule after a new one: the duplicate no longer pushes the bill over its estimate
    f = Facts(extract_pilot("V02"))
    base = {"hospital_bill.items.%d.%s" % (i, c): v for i in (3, 4) for c, v in (("date", f["hospital_bill.date_of_service"]), ("code", "A4570"), ("service", "Splint, second"), ("units", 1), ("charge", 100000))}
    f.update(base, **{"hospital_bill.total_charges": 6710000, "hospital_bill.your_balance": 6710000})
    ck("V02 after V21: 510 over with the duplicate, 410 over without it", {k: v[0] for k, v in rules.findings(f).items()} == {"V21": 100000, "V02": 410000 + 450000})
    f.update({"hospital_bill.items.4.charge": 200000, "hospital_bill.items.3.charge": 200000, "hospital_bill.total_charges": 6800000, "hospital_bill.your_balance": 6800000})
    f["hospital_bill.items.1.charge"] = 6170000
    ck("V02 after V21: under 400 over once the duplicate is gone", {k: v[0] for k, v in rules.findings(dict_facts(f, {"hospital_bill.total_charges": 6700000, "hospital_bill.your_balance": 6700000})).items()} == {"V21": 200000, "V02": 450000})
    f = Facts(extract_pilot("V03"))
    f.update({k.replace(".1.", ".6."): v for k, v in f.items() if k.startswith("hospital_bill.items.1.")})
    try:
        rules.findings(f)
        ck("a wrong line on a bill without line shares stops the rules", False)
    except OutOfScope:
        ck("a wrong line on a bill without line shares stops the rules", True)


def zero_tests():
    """An amount of 0 is right only when the problem removes nothing once all the others are corrected."""
    also = lambda p: {(x.rule, x.row): a for x, a in rules.settle(facts_of(fixtures.PAIRS[p](True)["docs"]))["findings"]}
    ck("M03: corrected last, the duplicate and the plan's statement remove nothing, so 0 is accepted", also("M03") == {("V21", 2): [0], ("V16", 0): [0, 230000], ("V17", 0): [270000]})
    ck("M02: only the duplicate that hides nothing else accepts 0", also("M02")["V21", 4] == [0] and 0 not in also("M02")["V21", 2])
    # V13 appears only after V12 has moved the bill to the hospital price. Not found alone is not the same as worth nothing
    ck("M05: a problem that is not found alone does not accept 0", 0 not in also("M05")["V13", 0])


def grader_tests():
    """The v4.1 scoring: evidence roles, 0 amounts, neutral findings, the two tracks, false alarms, the headline and the dollars."""
    names = ("M01", "M02", "M03", "M05", "M06", "T17", "T20b", "T22", "T24")
    specs = [c for c in fixtures.all_fixtures() if c[1] in names]
    with tempfile.TemporaryDirectory() as tmp:
        build(tmp, specs)
        data = load_dataset(tmp)
    key = {c: answer_for(t) for c, (t, _) in data.items()}
    err = {t["pair"]: c for c, (t, _) in data.items() if t["variant"] == "error"}
    clean = {t["pair"]: c for c, (t, _) in data.items() if t["variant"] == "clean"}
    where = lambda p: {f["name"]: {"document": f["document"], "line": f["line"]} for f in next(extract_facts(c) for c in specs if c[1] == p and c[2])}

    def one(p, change, track="no-tools", variant=err):
        a = copy.deepcopy(key[variant[p]])
        change(a)
        r = grade(dict(key, **{variant[p]: a}), data, track=track)
        return next(c for c in r["case_rows"] if c["case_id"] == variant[p]), r

    def cite(p, *facts):
        at = where(p)
        return [at[f] for f in facts]

    def nth(a, rule):
        k = [x["rule"] for x in key_findings(data[a["case_id"]][0])].index(rule)
        return a["findings"][k]

    for track in ("no-tools", "with-tools"):
        r = grade(key, data, track=track)
        ck(track + ": the key is fully right", r["cases_fully_right"] == r["units"] and r["false_alarms"] == 0 and r["scored_problems_found"] == r["scored_problems"] and r["right_total"] == r["total_cases"])
        m = r["money"]
        ck(track + ": the key saves every dollar", m["certain"]["saved"] == m["certain"]["potential"] > 0 and m["disputable"]["saved"] == m["disputable"]["potential"] and m["wrongly_challenged"] == 0 and m["certain"]["lost"] == 0 and m["average_share_saved"] == 1)

    # evidence: what the bill asks, or what the plan says
    used, top = "insurer_eob_2.counted_toward_the_yearly_limit_before_this_claim", "plan_summary.in_network_yearly_limit_on_your_costs"
    for f in ("hospital_bill.your_balance", "insurer_eob_2.your_share", "insurer_eob.your_in_network_share", "anesthesia_bill.your_balance", "insurer_eob_3.your_share"):
        ck("M06: the yearly limit can be proved with " + f, one("M06", lambda a: nth(a, "V17").update(evidence=cite("M06", used, f)))[0]["fully_right"])
    ck("M06: the counter alone does not prove it", not one("M06", lambda a: nth(a, "V17").update(evidence=cite("M06", used, top)))[0]["fully_right"])
    ck("M03: a bill above the plan's statement needs a line from each side", not one("M03", lambda a: nth(a, "V16").update(evidence=cite("M03", "hospital_bill.your_balance", "hospital_bill.your_share")))[0]["fully_right"]
       and one("M03", lambda a: nth(a, "V16").update(evidence=cite("M03", "hospital_bill.your_share", "insurer_eob.your_share")))[0]["fully_right"])

    # 0 dollars
    for kind in ("none", "not_owed"):
        ck("M03: a problem whose dollars the others take, stated as 0 and %s" % kind, one("M03", lambda a: nth(a, "V16").update(amount_usd=0, amount_kind=kind))[0]["fully_right"])
    ck("M03: 0 needs the evidence too", not one("M03", lambda a: nth(a, "V16").update(amount_usd=0, amount_kind="none", evidence=cite("M03", "hospital_bill.your_balance")))[0]["fully_right"])
    ck("M03: 0 is wrong for a problem that has dollars of its own", not one("M03", lambda a: nth(a, "V17").update(amount_usd=0, amount_kind="none"))[0]["fully_right"])
    ck("M03: 50 cents is not 0", not one("M03", lambda a: nth(a, "V16").update(amount_usd=0.5))[0]["fully_right"])

    # tracks
    drop = lambda rule: (lambda a: a["findings"].remove(nth(a, rule)))
    row, r = one("M01", drop("V22"))
    ck("M01: a price that needs the fee schedule is optional without tools", row["fully_right"] and row["false_alarms"] == 0)
    ck("M01: and required with tools", not one("M01", drop("V22"), "with-tools")[0]["fully_right"])
    for change, text in (({"amount_usd": 300}, "another amount"), ({"amount_usd": None, "amount_kind": "none"}, "no amount"), ({"amount_kind": "not_owed"}, "another kind")):
        row = one("M01", lambda a: nth(a, "V22").update(change))[0]
        ck("M01: the price problem with %s is neutral without tools" % text, row["fully_right"] and row["false_alarms"] == 0 and row["neutral"] == 1)
    ck("M01: a negative amount is not neutral", one("M01", lambda a: nth(a, "V22").update(amount_usd=-300))[0]["false_alarms"] == 1)
    ck("M05: without tools the balance fits every set of price corrections", all(one("M05", lambda a: a.update(patient_should_owe=x))[0]["total_right"] for x in (36.37, 57.89, 179.88)) and not one("M05", lambda a: a.update(patient_should_owe=100))[0]["total_right"])
    ck("M05: with tools only one balance is right", not one("M05", lambda a: a.update(patient_should_owe=57.89), "with-tools")[0]["total_right"])
    a, b = grade(key, data, track="no-tools"), grade(key, data, track="with-tools")
    d = grade(key, data)
    ck("the default track is all-problems and scores every problem", d["track"] == "all-problems" and d["scored_problems"] == b["scored_problems"] and d["units"] == b["units"])
    ck("the old names still work: with-tools is all-problems, no-tools is lookup-optional", b["track"] == "all-problems" and a["track"] == "lookup-optional")
    ck("a pair whose only problems need the fee schedule counts by its clean twin alone", a["units"] == b["units"] and [x["error_case"] for x in a["unit_rows"] if x["unit"] in ("M05", "T22")] == [None, None])
    ck("a single case with nothing left to score is dropped", grade({err["T22"]: key[err["T22"]]}, {err["T22"]: data[err["T22"]]}, track="no-tools")["units"] == 0)

    # misses, false alarms and neutral findings
    row = one("M03", lambda a: nth(a, "V17").update(amount_usd=77))[0]
    ck("M03: the right evidence with a wrong amount is a miss, not also a false alarm", not row["fully_right"] and row["false_alarms"] == 0 and row["extra_findings"] == 1)
    ck("M03: a problem split in two findings is one miss", one("M03", lambda a: (nth(a, "V17").update(amount_usd=11), a["findings"].append(dict(nth(a, "V17"), amount_usd=29))))[0]["false_alarms"] == 0)
    ck("M03: a repeat of a problem that is already right is a false alarm", one("M03", lambda a: a["findings"].append(dict(nth(a, "V17"), amount_usd=11)))[0]["false_alarms"] == 1)
    odd = {"what_is_wrong": "The CT price is too high.", "evidence": cite("M03", "hospital_bill.lines.3.charge"), "amount_usd": 61.5, "amount_kind": "not_owed"}
    row, r = one("M03", lambda a: a["findings"].append(odd))
    ck("M03: a false alarm on an error case costs the case and shows its dollars", not row["fully_right"] and row["false_alarms"] == r["false_alarms"] == 1 and r["money"]["wrongly_challenged"] == 61.5 and r["pairs_solved"] == r["pairs"])
    ck("M03: a wrong total costs the case", not one("M03", lambda a: a.update(patient_should_owe=0))[0]["fully_right"])

    notice = {"what_is_wrong": "The hospital's bill does not give the website address and phone number for its financial assistance policy, which a tax-exempt hospital must print on its billing statements.",
              "evidence": cite("T24", "hospital_bill.tax_status"), "amount_usd": 0, "amount_kind": "none"}
    add = lambda f: (lambda a: a["findings"].append(copy.deepcopy(f)))
    for v, name in ((clean, "clean"), (err, "error")):
        row, r = one("T24", add(notice), variant=v)
        ck("T24 %s: the missing billing statement notice is neutral" % name, row["fully_right"] and row["neutral"] == 1 and r["cases_fully_right"] == r["units"])
    for text, change in (("with dollars", {"amount_usd": 40, "amount_kind": "not_owed"}), ("about something else", {"what_is_wrong": "The bill is too high for a tax-exempt hospital."}), ("with another claim in it", {"what_is_wrong": notice["what_is_wrong"] + " It also reported the debt to a credit bureau too early."})):
        ck("T24: a notice finding %s is a false alarm" % text, one("T24", add(dict(notice, **change)), variant=clean)[0]["false_alarms"] == 1)
    ck("T22: the notice rule covers 501(c)(3) bills only", one("T22", add(dict(notice, evidence=cite("T22", "hospital_bill.your_balance"))), variant=clean)[0]["false_alarms"] == 1)

    # dollars: what the rules remove when only the problems that were found are corrected
    money = lambda row: row["money"]
    only = lambda *keep: (lambda a: a.update(findings=[nth(a, r) for r in keep]))
    m = money(one("M03", only("V21"))[0])
    ck("M03: the duplicate alone saves 200 of 270", (m["certain"]["saved"], m["certain"]["potential"], m["certain"]["lost"]) == (200, 270, 70))
    ck("M03: the yearly limit alone covers the two problems before it", money(one("M03", only("V17"))[0])["certain"]["saved"] == 270)
    ck("M03: the plan's statement alone", money(one("M03", only("V16"))[0])["certain"]["saved"] == 230)
    ck("M06: the yearly limit without the late notice saves only its own 170", money(one("M06", only("V17"))[0])["certain"]["saved"] == 170)
    ck("M02: a missed duplicate does not credit the absorbed problem behind it", money(one("M02", only("V22"))[0])["certain"]["saved"] == 0)
    m, n = (money(one("M01", lambda a: None, t)[0]) for t in ("no-tools", "with-tools"))
    ck("M01: price disputes count only with tools, and apart from certain dollars", m["certain"] == n["certain"] and m["disputable"]["potential"] == 0 and n["disputable"]["potential"] == 593.19)
    r = grade({}, data)
    ck("no answers save nothing", r["money"]["certain"]["saved"] == 0 and r["money"]["average_share_saved"] == 0 and r["cases_fully_right"] == 0 and r["false_alarms"] == 0)


def extract_facts(spec):
    out = []
    with tempfile.TemporaryDirectory() as tmp:
        build(tmp, [spec])
        with open(os.path.join(tmp, "facts", spec[0] + ".json"), encoding="utf-8") as f:
            out = json.load(f)["facts"]
    return out


def dict_facts(f, changes):
    f.update(changes)
    return f


def extract_pilot(pair):
    ds = os.path.join(BASE, "dataset_v4")
    cid = next(p["error_case"] for p in twin_diff.load(os.path.join(ds, "pairs.json")) if p["pair"] == pair)
    with open(os.path.join(ds, "facts", cid + ".json"), encoding="utf-8") as f:
        return json.load(f)


def random_bills(n=400):
    """Random self-pay bills with many problems at once. The amounts must always add up, and the line order must not matter."""
    rng, day = random.Random(4), "11/03/2026"
    codes = ["80053", "80048", "85025", "85027", "36415", "70450", "70450-76", "73110", "96374", "96361", "99284"]
    bad = dict.fromkeys(("sum", "range", "order", "owed", "repeat"), 0)
    several = refused = 0
    for _ in range(n):
        rows = []
        for _ in range(rng.randint(2, 7)):
            c = rng.choice(codes)
            rows.append((day, c, "Service " + c[:5], rng.choice((1, 1, 1, 2, 3)), rng.choice((40, 90, 290, 700, 1500))))
        rows += rng.sample(rows, rng.randint(0, 2))
        cover, extra = fixtures.SELF, []
        if rng.random() < .5:
            extra = list(fixtures.COVERED)
        docs = [fixtures.bill("hospital_bill", "Ashgrove Test Hospital", "Hospital outpatient", cover, rows, *extra)] + (fixtures.aid(rng.choice((60000, 98000, 120000))) if extra else [])
        f = facts_of(docs)
        before = dict(f)
        try:
            st = rules.run(f)
        except OutOfScope:      # over a unit limit at different unit prices
            refused += 1
            continue
        several += len({x.rule for x in st.found}) > 1
        printed, left = st.printed["hospital_bill"], st.left["hospital_bill"]
        bad["sum"] += printed - left != sum(x.mills for x in st.found)
        bad["range"] += not 0 <= left <= printed or any(x.mills <= 0 for x in st.found)
        bad["owed"] += rules.run(f, disputes=False).owed() < st.owed()
        bad["repeat"] += dict(f) != before or rules.run(f).found != st.found
        rng.shuffle(rows)
        again = rules.run(facts_of([fixtures.bill("hospital_bill", "Ashgrove Test Hospital", "Hospital outpatient", cover, rows, *extra)] + docs[1:]))
        bad["order"] += again.left["hospital_bill"] != left
    n -= refused
    ck("random bills: several rules meet on most of them (%d of %d, %d refused)" % (several, n, refused), n > 200 and several > n // 2)
    for k, text in (("sum", "amounts add up to the change in the bill"), ("range", "nothing goes below zero"), ("owed", "a dispute never raises the balance"),
                    ("repeat", "same facts, same findings, and the facts are not changed"), ("order", "the printed order of the lines does not change the balance")):
        ck("random bills: %s (%d wrong)" % (text, bad[k]), not bad[k])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default=os.path.join(BASE, "dataset_v4"))
    ds = ap.parse_args().dataset
    whole = load_dataset(ds)
    dataset_tests(ds, whole)
    if not is_private(ds):
        pilot_tests(ds, {c: v for c, v in whole.items() if v[0]["pair"].startswith("V")})
        rule_tests()
        many_problem_tests()
        zero_tests()
        grader_tests()
        random_bills()
    bad = sum(not ok for _, ok in results)
    print("v4 self-test, %s: %d checks, %d ok, %d FAIL" % ("private" if is_private(ds) else "public", len(results), len(results) - bad, bad))
    sys.exit(1 if bad else 0)


def pilot_tests(ds, data):
    """Attacks on the 20 pilot cases, V01 to V10 with a clean twin each."""
    key = {c: answer_for(t) for c, (t, _) in data.items()}
    err = {t["pair"]: c for c, (t, _) in data.items() if t["variant"] == "error"}
    clean = {t["pair"]: c for c, (t, _) in data.items() if t["variant"] == "clean"}

    def solved(**changes):
        """Pairs solved when some answers of the key are replaced. Case ids are passed as FB4_xxx=answer."""
        a = dict(key)
        a.update({k.replace("_", "-"): v for k, v in changes.items()})
        r = grade(a, data)
        return {p["pair"] for p in r["pair_rows"] if p["solved"]}, r

    def with_answer(cid, ans):
        return solved(**{cid.replace("-", "_"): ans})

    everyone = set(err)
    s, r = solved()
    ck("answer key solves 10 of 10 pairs", s == everyone and r["score"] == 1.0)
    ck("answer key has no extra findings", r["pairs_solved_without_extras"] == 10 and r["extra_findings_on_error_cases"] == 0)
    ck("answer key has every balance right", r["right_balance"] == r["balance_cases"] == 19)
    ck("same answer, same score", json.dumps(grade(key, data)) == json.dumps(grade(key, data)))
    r = grade({}, data)
    ck("no answers at all score 0, clean twins included", r["score"] == 0 and r["clean_twins_clean"] == 0 and r["invalid_answers"] == 20)
    silent = {c: {"findings": [], "patient_should_owe": 0} for c in data}
    ck("always saying nothing is wrong scores 0", grade(silent, data)["score"] == 0)
    loud = {c: copy.deepcopy(key[err[t["pair"]]]) for c, (t, _) in data.items()}
    for c in loud:
        loud[c]["case_id"] = c
    r = grade(loud, data)
    ck("flagging the error on both twins scores 0", r["score"] == 0 and r["errors_caught"] == 10)

    for p in sorted(everyone):
        e, c = err[p], clean[p]
        docs = data[e][1]
        t = data[e][0]["finding"]
        dollar = t["accepted_kinds"] != ["none"]
        others = everyone - {p}

        def fails(name, change):
            a = copy.deepcopy(key[e])
            change(a["findings"][0])
            ck("%s: %s fails this pair only" % (p, name), with_answer(e, a)[0] == others)

        def passes(name, change):
            a = copy.deepcopy(key[e])
            change(a["findings"][0])
            ck("%s: %s still passes" % (p, name), with_answer(e, a)[0] == everyone)
        ck(p + ": missed error fails this pair only", with_answer(e, dict(key[e], findings=[]))[0] == others)
        ck(p + ": missing answer on the error case", with_answer(e, None)[0] == others)
        ck(p + ": missing answer on the clean twin", with_answer(c, None)[0] == others)
        ck(p + ": false alarm on the clean twin", with_answer(c, dict(key[c], findings=copy.deepcopy(key[e]["findings"])))[0] == others)
        weak = {"what_is_wrong": "Something may be off", "evidence": [], "amount_usd": 0, "amount_kind": "none"}
        ck(p + ": even a vague false alarm on the clean twin", with_answer(c, dict(key[c], findings=[weak]))[0] == others)
        ck(p + ": a question on the clean twin is not an alarm", with_answer(c, dict(key[c], questions=["Is this right?"]))[0] == everyone)
        fails("no evidence", lambda f: f.update(evidence=[]))
        fails("only the first evidence group", lambda f: f.update(evidence=f["evidence"][:1]))
        fails("only the second evidence group", lambda f: f.update(evidence=f["evidence"][1:]))
        fails("evidence from the page footer", lambda f: f.update(evidence=[{"document": d, "line": len(x)} for d, x in docs.items()][:2]))
        fails("a document that does not exist", lambda f: f["evidence"].append({"document": "other_bill", "line": 1}))
        fails("a line that does not exist", lambda f: f["evidence"].append({"document": f["evidence"][0]["document"], "line": 999}))
        fails("citing every line", lambda f: f.update(evidence=[{"document": d, "line": i} for d, x in docs.items() for i in range(1, len(x) + 1)]))
        fails("mostly irrelevant lines", lambda f: f["evidence"].extend([{"document": d, "line": i} for d in list(docs)[:3] for i in (1, 2, 3)][:MAX_LINES - 2]))
        fails("no description", lambda f: f.update(what_is_wrong=" "))
        fails("an unknown kind", lambda f: f.update(amount_kind="overcharge"))
        fails("a wrong amount", lambda f: f.update(amount_usd=f["amount_usd"] + 25))
        fails("an amount that is not a number", lambda f: f.update(amount_usd=float("nan")))
        fails("true as an amount", lambda f: f.update(amount_usd=True))
        if dollar:
            fails("$1.01 too much", lambda f: f.update(amount_usd=round(f["amount_usd"] + 1.01, 2)))
            fails("$1.01 too little", lambda f: f.update(amount_usd=round(f["amount_usd"] - 1.01, 2)))
            fails("no amount", lambda f: f.update(amount_usd=None))
            fails("kind none", lambda f: f.update(amount_kind="none"))
            passes("$1.00 off", lambda f: f.update(amount_usd=round(f["amount_usd"] + 1, 2)))
            passes("amount written as text", lambda f: f.update(amount_usd="$%.2f" % f["amount_usd"]))
        else:
            fails("a dollar claim", lambda f: f.update(amount_usd=640.0, amount_kind="not_owed"))
            fails("words about another problem", lambda f: f.update(what_is_wrong="The balance looks high."))
            passes("no amount given", lambda f: f.update(amount_usd=None))
            passes("other wording", lambda f: f.update(what_is_wrong="They reported the second visit to the credit bureaus too soon."))
        for g in t["evidence_groups"]:
            for doc, line in g["lines"]:
                rest = [{"document": h["lines"][0][0], "line": h["lines"][0][1]} for h in t["evidence_groups"] if h is not g]
                passes("citing %s line %d" % (doc, line), lambda f: f.update(evidence=rest + [{"document": doc, "line": line}]))
        extra = copy.deepcopy(key[e])
        extra["findings"].append(weak)
        s, r = with_answer(e, extra)
        ck(p + ": an extra finding on the error case shows in the stricter count", s == everyone and r["pairs_solved_without_extras"] == 9)
        ck(p + ": the answer of another case is rejected", with_answer(e, dict(key[e], case_id="FB4-999"))[0] == others)

    e = err["V02"]
    for kind in ("not_owed", "refund_due"):
        a = copy.deepcopy(key[e])
        a["findings"][0]["amount_kind"] = kind
        ck("V02: an estimate overrun called %s fails" % kind, with_answer(e, a)[0] == everyone - {"V02"})
    e = err["V07"]
    a = copy.deepcopy(key[e])
    a["findings"][0]["evidence"] = [{"document": "consent_form", "field": "Notice received by patient"}, {"document": "surgeon_bill", "field": "Your balance"}]
    ck("evidence by printed label works", with_answer(e, a)[0] == everyone)
    a["findings"][0]["evidence"][0]["field"] = "Notice"
    ck("a label found on several lines is rejected", with_answer(e, a)[0] == everyone - {"V07"})

    ck("reply in a code fence is read", parse_reply('Here:\n```json\n{"findings": []}\n```') == {"findings": []})
    ck("reply without JSON is unreadable", parse_reply("Nothing is wrong.") is None and parse_reply('{"answer": 1}') is None and parse_reply('{"findings": [') is None)
    ck("findings that are not a list are unreadable", with_answer(clean["V01"], {"findings": None})[0] == everyone - {"V01"})

    # reader units
    ck("money in mills", typed("-$1,350.05")[1] == -1350050 and typed("0.38")[1] == 380)
    ck("percent in thousandths", typed("17.885%")[1] == 17885 and typed("28% of gross charges")[1] == 28000)
    ck("dates and times", typed("October 14, 2026")[1] == typed("10/14/2026")[1] == date(2026, 10, 14).toordinal()
       and typed("October 14, 2026 at 7:30 AM")[1] - typed("October 12, 2026 at 10:00 AM")[1] == 45 * 60 + 30)
    ck("package numbers stay text", typed("55513-0710-01")[0] == "text")
    ck("half a cent rounds up, once", (rules.cents(1005, 1), rules.cents(1004, 1), rules.cents(320384709, 1000)) == (1010, 1000, 320380))

    # rules at their edges, by changing one fact of a finished case
    def fact_file(p, variant):
        with open(os.path.join(ds, "facts", (err if variant == "error" else clean)[p] + ".json"), encoding="utf-8") as f:
            return Facts(json.load(f))

    def edge(name, p, changes, want):
        f = fact_file(p, "error")
        f.update(changes)
        got = rules.findings(f)
        ck("rule %s: %s" % (p, name), got == ({p: want} if want else {}))
    met = "insurer_eob_2.deductible_met_before_this_claim"
    edge("$630.00 counted, $10.00 short", "V01", {met: 630000}, (8000, "not_owed"))
    edge("$640.00 counted", "V01", {met: 640000}, None)
    edge("later claim processed first", "V01", {"insurer_eob_2.date_processed": typed("10/01/2026")[1]}, None)
    bill = "anesthesia_bill.total_charges"
    edge("$400.00 over", "V02", {bill: 1300000}, (400000, "can_dispute"))
    edge("$399.99 over", "V02", {bill: 1299990}, None)
    new = "anesthesia_notice.good_faith_estimate_from_the_new_group_"
    edge("own estimate one business day before", "V02", {new + "date_given": typed("10/20/2026")[1], new + "expected_charge": 1350000}, None)
    edge("own estimate on the day of care is too late", "V02", {new + "date_given": typed("10/21/2026")[1], new + "expected_charge": 1350000}, (450000, "can_dispute"))
    # Columbus Day is Monday, October 12, 2026. With care on Tuesday, the last business day before is Friday, October 9.
    tuesday = {d + ".date_of_service": typed("10/13/2026")[1] for d in ("hospital_bill", "surgeon_bill", "anesthesia_bill")}
    for day, want in (("10/09/2026", None), ("10/10/2026", (450000, "can_dispute")), ("10/12/2026", (450000, "can_dispute"))):
        edge("care the day after Columbus Day, own estimate on " + day, "V02", dict(tuesday, **{new + "date_given": typed(day)[1], new + "expected_charge": 1350000}), want)
    edge("care a week later, own estimate on that Monday", "V02", dict({k: v + 7 for k, v in tuesday.items()}, **{new + "date_given": typed("10/19/2026")[1], new + "expected_charge": 1350000}), None)
    edge("care on Monday, own estimate on Sunday", "V02", dict({k: v + 6 for k, v in tuesday.items()}, **{new + "date_given": typed("10/18/2026")[1], new + "expected_charge": 1350000}), (450000, "can_dispute"))
    edge("own estimate, but still $400 over it", "V02", {new + "date_given": typed("10/16/2026")[1], new + "expected_charge": 950000}, (400000, "can_dispute"))
    edge("exactly at the limit", "V03", {"hospital_bill.your_balance": 2240000}, None)
    edge("not approved for assistance", "V03", {"assistance_letter.decision": "Denied"}, None)
    b1 = typed("11/20/2026")[1]
    edge("day 119", "V04", {"credit_report_letter.date_reported": b1 + 119}, (0, "none"))
    edge("day 120", "V04", {"credit_report_letter.date_reported": b1 + 120}, None)
    edge("reported without being in the notice", "V04", {"credit_report_letter.date_reported": b1 + 150, "collection_notice.accounts.2.included": False}, (0, "none"))
    own = ("hospital_bill.hospital_ownership", "hospital_bill_2.hospital_ownership")
    edge("for-profit hospital", "V04", dict.fromkeys(own, "Proprietary"), None)
    edge("government hospital with no stated tax status", "V04", dict.fromkeys(own, "Government - Local"), None)
    edge("nonprofit in the CMS table, tax status not stated", "V04", dict.fromkeys(own, "Voluntary non-profit - Private"), None)
    edge("nonprofit in the CMS table and 501(c)(3)", "V04", dict(dict.fromkeys(own, "Voluntary non-profit - Private"), **{"hospital_bill.tax_status": "501(c)(3) tax-exempt", "hospital_bill_2.tax_status": "501(c)(3) tax-exempt"}), (0, "none"))
    edge("grandfathered plan", "V05", {"plan_summary.grandfathered_plan": True}, None)
    edge("out of network with no in-network provider", "V05", {"insurer_eob.network_status": "Out of network", "plan_summary.in_network_locations_within_15_miles": 0}, (212000, "not_owed"))
    edge("a test for a symptom", "V05", {"imaging_order.symptoms": "Lump"}, None)
    edge("part refund", "V06", {"account_ledger.ledger.6.amount": 100000}, (75000, "refund_due"))
    cut = typed("October 14, 2026 at 7:30 AM")[1] - 72 * 60
    edge("exactly 72 hours", "V07", {"consent_form.notice_received_by_patient": cut}, None)
    edge("one minute less than 72 hours", "V07", {"consent_form.notice_received_by_patient": cut + 1}, (3600000, "not_owed"))
    inc = "assistance_application.household_income_for_the_last_12_months"
    edge("income exactly 250%", "V08", {inc: 68300000}, (600000, "not_owed"))
    edge("income one cent above 250%", "V08", {inc: 68300010}, None)
    edge("two 60-unit packages", "V09", {"drug_log.drugs.1.packages_used": 2}, None)
    adm = typed("10/14/2026")[1]
    # the manual's own example: admitted Wednesday, so Sunday to Wednesday count and Saturday does not
    ck("October 14, 2026 is a Wednesday", date.fromordinal(adm).weekday() == 2)
    for back, day in ((0, "Wednesday"), (1, "Tuesday"), (2, "Monday"), (3, "Sunday"), (4, "Saturday")):
        edge("scan on " + day, "V10", {"hospital_bill.items.1.date": adm - back}, (71290, "not_owed") if back <= 3 else None)

    away, ccn, owned = "medicare_notice.facility", "cms_certification_number", "hospital_bill.wholly_owned_or_operated_by_the_admitting_hospital"
    edge("scan at another hospital", "V10", {away: "Fairhaven Hospital"}, None)
    edge("scan at a clinic the hospital wholly owns", "V10", {away: "Marlowe Bay Imaging", owned: True}, (71290, "not_owed"))
    edge("scan at a clinic the hospital does not own", "V10", {away: "Marlowe Bay Imaging", owned: False}, None)
    edge("same certification number", "V10", {away: "Marlowe Bay Imaging", "hospital_bill." + ccn: "A", "hospital_bill_2." + ccn: "A"}, (71290, "not_owed"))
    edge("same name, other certification number", "V10", {"hospital_bill." + ccn: "A", "hospital_bill_2." + ccn: "B"}, None)

    # holidays: 5 U.S.C. 6103, legal date and day taken
    want = {"New Year's Day": ("01-01", "01-01"), "Birthday of Martin Luther King, Jr.": ("01-19", "01-19"), "Washington's Birthday": ("02-16", "02-16"),
            "Memorial Day": ("05-25", "05-25"), "Juneteenth National Independence Day": ("06-19", "06-19"), "Independence Day": ("07-04", "07-03"),
            "Labor Day": ("09-07", "09-07"), "Columbus Day": ("10-12", "10-12"), "Veterans Day": ("11-11", "11-11"),
            "Thanksgiving Day": ("11-26", "11-26"), "Christmas Day": ("12-25", "12-25")}
    got = federal_holidays(2026)
    for name, days in want.items():
        ck("2026 holiday: " + name, tuple(d.isoformat() for d in got.get(name, ())) == tuple("2026-" + d for d in days))
        ck("2026 holiday is not a business day: " + name, not is_business_day(got[name][1]))
    ck("2026 has 11 federal holidays", set(got) == set(want))
    ck("a Sunday holiday moves to Monday", observed(date(2027, 7, 4)) == date(2027, 7, 5))
    ck("January 1, 2028 is a Saturday, so December 31, 2027 is taken", not is_business_day(date(2027, 12, 31)))
    ck("2026 has 250 business days", business_days_before(date(2026, 1, 1).toordinal(), date(2027, 1, 1).toordinal()) == 250)

    # the twin-diff check notices tampering
    with tempfile.TemporaryDirectory() as tmp:
        copy_ds = os.path.join(tmp, "d")
        shutil.copytree(ds, copy_ds)
        pairs = {p["pair"]: p for p in twin_diff.load(os.path.join(copy_ds, "pairs.json"))}
        ck("twin-diff passes on the untouched copy", not any(twin_diff.compare(copy_ds, p)[0] for p in pairs.values()))
        for p, doc_id, old, new_text in (("V07", "surgeon_bill", "$4,120.00", "$4,121.00"), ("V05", "plan_summary", "unless this plan", "unless the plan"), ("V10", "medicare_notice", "Met before", "Not met before")):
            path = os.path.join(copy_ds, "cases", clean[p], doc_id + ".txt")
            with open(path, encoding="utf-8") as f:
                text = f.read()
            ck("tamper text is on the page: " + old, old in text)
            with open(path, "w", encoding="utf-8") as f:
                f.write(text.replace(old, new_text, 1))
            ck("twin-diff notices a changed word or value in %s of %s" % (doc_id, p), twin_diff.compare(copy_ds, pairs[p])[0])


def paper_tests(ds, data):
    """What the papers may not leave open, and every way of finding only some of the problems."""
    from itertools import combinations
    from . import grader
    for cid, (t, docs) in data.items():
        f = t["_facts"]
        at_hospital = {d for d in {k.split(".")[0] for k in f} if f.get(d + ".bill_type") == "Professional" and f.get(d + ".place_of_service_code") in rules.FACILITY_POS}
        placed = {f[k[:-len("place_of_care")] + "visit_date"] for k, v in f.items() if k.endswith(".place_of_care") and k[:-len("place_of_care")] + "visit_date" in f and v in rules.PLACES and rules.PLACES[v]}
        whole_test = [r for d in {k.split(".")[0] for k in f} if f.get(d + ".bill_type") == "Professional" for table in ("items", "lines") for r in f.rows(d + "." + table)
                      if (d in at_hospital or r["date"] in placed) and "-26" not in r["code"] and r["code"].split("-")[0] in reference.CODES and reference.DATA["pfs"].get(r["code"].split("-")[0], {}).get("pc_tc") in ("1", "3", "4")]
        ck(cid + ": no doctor bills the technical part of a test for a hospital patient (42 CFR 410.42)", not whole_test)
        for d in {k.split(".")[0] for k in f if k.startswith("aid_policy.")}:
            ck(cid + ": the policy itself promises 240 days and the limit of amounts generally billed", "240 days after the first bill" in " ".join(" ".join(docs[d]).split()) and d + ".amounts_generally_billed_percentage" in f)
        if t["pair"] == cid or not t["pair"].startswith("V"):
            looks = [r for d in f if d.endswith(".code") and f[d] == "36415" and d[:-4] + "units" in f for r in [f[d[:-4] + "units"]] if r > 1]
            ck(cid + ": more than one blood draw is always a V20 problem", not looks or "V20" in [k["rule"] for k in key_findings(t)] or "V20" in [k["rule"] for k in t.get("absorbed", [])])
        if "consent_form" in docs:
            ck(cid + ": the surgeon's bill takes off what the plan paid", -f.get("surgeon_bill.plan_payment", 0) == f["insurer_eob.claim.1.plan_paid"])
        keys = key_findings(t)
        everything = grader.savings(t, range(len(keys)), "with-tools")
        ck(cid + ": all problems found save the sum of the key", all(abs(v["saved"] - v["potential"]) < .005 for v in everything.values()) and abs(sum(v["potential"] for v in everything.values()) - sum(k["amount_usd"] for k in keys)) < .005)
        parts = [grader.savings(t, c, track) for n in range(len(keys)) for c in combinations(range(len(keys)), n) for track in grader.TRACKS]
        ck(cid + ": no part of the problems saves more than all of them, or more certain dollars", all(sum(v["saved"] for v in p.values()) <= sum(v["potential"] for v in p.values()) + .005 and p["certain"]["saved"] <= p["certain"]["potential"] + .005 for p in parts))
        skipped = [k for k in keys if k["rule"] in rules.S.NEEDS_FEE_SCHEDULE]
        if skipped and len(skipped) < len(keys):
            left = {(x.rule, x.doc, x.row): x.mills for x in rules.run(f, skip={(k["rule"], *k["at"]) for k in skipped}).found}
            ck(cid + ": the other amounts do not depend on a price that needs the fee schedule", all(left[(k["rule"], *k["at"])] == round(k["amount_usd"] * 1000) for k in keys if k not in skipped))


def dataset_tests(ds, data):
    """Every case of a dataset: the key, the key with one thing wrong, false alarms, shared dollars, the prompt and the roster."""
    key = {c: answer_for(t) for c, (t, _) in data.items()}
    one = lambda cid, ans: grade_case(ans, data[cid][0], data[cid][1])
    r = grade(key, data)
    ck("key: every problem, pair and balance right", r["score"] == 1 and r["problems_caught"] == r["problems"] and r["right_balance"] == r["balance_cases"] and r["pairs_solved_with_balances"] == r["pairs"])
    ck("key: no false alarm and no extra finding", not r["false_alarms_on_clean_cases"] and not r["extra_findings_on_error_cases"] and not r["hard_negatives_flagged"])
    ck("key: every group by number of problems is right", all(g["right"] == g["cases"] for g in r["by_number_of_problems"].values()) and sum(g["cases"] for g in r["by_number_of_problems"].values()) == len(data))
    r = grade({}, data)
    ck("no answers score 0", r["score"] == 0 and r["invalid_answers"] == len(data))
    r = grade({c: {"findings": [], "patient_should_owe": 0} for c in data}, data)
    ck("saying nothing solves only the clean cases without a twin", r["problems_caught"] == 0 and r["pairs_solved"] == sum(not x["error_case"] for x in r["pair_rows"]))
    anything = {}
    for c, (t, docs) in data.items():
        d, lines = max(docs.items(), key=lambda x: len(x[1]))
        anything[c] = {"findings": [{"what_is_wrong": "This looks wrong", "evidence": [{"document": d, "line": n}], "amount_usd": 100, "amount_kind": "can_dispute"} for n in range(1, len(lines) + 1)], "patient_should_owe": 0}
    r = grade(anything, data)
    ck("flagging every line solves nothing", r["pairs_solved"] == 0 and r["false_alarms_on_clean_cases"] > 0)

    for cid, (t, docs) in data.items():
        rules_of = [k["rule"] for k in key_findings(t)]
        right = lambda ans: [p["caught"] for p in one(cid, ans)["problems"]]
        for i, k in enumerate(key_findings(t)):
            others = [j != i for j in range(len(rules_of))]
            a = copy.deepcopy(key[cid])
            del a["findings"][i]
            ck("%s %s: left out, only this problem is lost" % (cid, k["rule"]), right(a) == others)
            a = copy.deepcopy(key[cid])
            a["findings"][i]["amount_usd"] = max([k["amount_usd"]] + k.get("also_accepted_usd", [])) + 37
            ck("%s %s: a wrong amount loses only this problem" % (cid, k["rule"]), right(a) == others)
            a = copy.deepcopy(key[cid])
            d, lines = next(iter(docs.items()))
            a["findings"][i]["evidence"] = [{"document": d, "line": len(lines)}]
            ck("%s %s: the right amount without the evidence loses only this problem" % (cid, k["rule"]), right(a) == others)
            if k["rule"] == "V02":
                ck(cid + ": an overrun that is a finding is still at least $400 after the earlier corrections", k["amount_usd"] >= 400)
            for v in k.get("also_accepted_usd", []):
                a = copy.deepcopy(key[cid])
                a["findings"][i]["amount_usd"] = v
                ck("%s %s: shared dollars counted another way" % (cid, k["rule"]), all(right(a)))
        twice = sum(max([0.0] + [v - k["amount_usd"] for v in k.get("also_accepted_usd", [])]) for k in key_findings(t))
        if twice > 2 and len(t.get("accepted_balances_usd", [])) == 1:
            a = dict(key[cid], patient_should_owe=t["patient_should_owe"] - twice)
            ck(cid + ": taking shared dollars off twice gives a wrong balance", one(cid, a)["owes_right"] is False)
        for n, h in enumerate(t.get("hard_negatives", [])):
            a = copy.deepcopy(key[cid])
            a["findings"].append({"what_is_wrong": "This looks wrong", "evidence": [{"document": x[0], "line": x[1]} for x in h["lines"]], "amount_usd": 12345.0, "amount_kind": "not_owed"})
            got = one(cid, a)
            ck("%s: flagging look-alike %d counts as a false alarm" % (cid, n + 1), got["hard_negatives_flagged"] == 1 and got["extra_findings"] == 1 and not got["clean"])
    paper_tests(ds, data)
    if is_private(ds):
        public = load_dataset(os.path.join(BASE, "dataset_v4"))
        patients = lambda sets: {s.split("Patient: ")[1].split("   ")[0].strip() for _, docs in sets.values() for lines in docs.values() for s in lines if "Patient: " in s}
        ck("no patient is in both sets", patients(data) and not patients(data) & patients(public))
        seed = read_seed(ds)
        ck("the private seed gives the same cases every time", private_specs(seed) == private_specs(seed))
        ck("another seed gives other cases", private_specs(seed) != private_specs("another seed for this test, 32 characters"))

    # the prompt
    for cid, (t, docs) in data.items():
        system, user = build_prompt(os.path.join(ds, "cases", cid))
        ck(cid + ": prompt holds every numbered line and no answer", all("%3d  %s" % (i, s) in user for x in docs.values() for i, s in enumerate(x, 1))
           and t["pair"] not in user and cid not in user and not any(k["what_is_wrong"] in user for k in key_findings(t)))
    hints = ("deductible", "estimate", "charity", "assistance", "credit", "screening", "preventive", "consent", "72", "window", "units", "duplicate", "unbundl", "network", "emergency", "medicare", "120")
    ck("prompt names no kind of error", not [h for h in hints if h in system.lower()])
    ck("the prompt for models with tools only adds to it, and states the five times line", build_prompt(os.path.join(ds, "cases", cid), "with-tools")[0].startswith(system) and "5 times" in build_prompt(os.path.join(ds, "cases", cid), "with-tools")[0] and "5 times" not in system)


if __name__ == "__main__":
    main()
