"""Self-test of the v4 grader, rules and fact reader: python -m medbill_bench.v4.selftest     No network, no model."""
import argparse
import copy
import json
import os
import shutil
import sys
import tempfile
from datetime import date

from ..cms_lookup import BASE
from . import rules, twin_diff
from .holidays import business_days_before, federal_holidays, is_business_day, observed
from .facts import Facts, typed
from .grader import MAX_LINES, grade, load_dataset, parse_reply
from .oracle import answer_for
from .prompt import build_prompt

results = []


def ck(name, ok):
    results.append((name, bool(ok)))
    if not ok:
        print("FAIL", name)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default=os.path.join(BASE, "dataset_v4"))
    ds = ap.parse_args().dataset
    data = load_dataset(ds)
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

    # the prompt
    for cid, (t, docs) in data.items():
        system, user = build_prompt(os.path.join(ds, "cases", cid))
        ck(cid + ": prompt holds every numbered line and no answer", all("%3d  %s" % (i, s) in user for x in docs.values() for i, s in enumerate(x, 1))
           and t["pair"] not in user and cid not in user and (not t["finding"] or t["finding"]["what_is_wrong"] not in user))
    hints = ("deductible", "estimate", "charity", "assistance", "credit", "screening", "preventive", "consent", "72", "window", "units", "duplicate", "unbundl", "network", "emergency", "medicare", "120")
    ck("prompt names no kind of error", not [h for h in hints if h in system.lower()])

    bad = sum(not ok for _, ok in results)
    print("v4 self-test: %d checks, %d ok, %d FAIL" % (len(results), len(results) - bad, bad))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
