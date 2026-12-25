"""Self test for the dispute grader. Usage: python3 -m medbill_bench.dispute.selftest

1. Oracles score 1.0 in both modes.
2. Damaged answers: each edit must be caught as the named error, in every scenario where it applies.
3. Different wording: answers written in other words must not be punished for facts they get right.
4. Junk input must not crash and must not score.
"""
import copy
import json
import os
import re
from multiprocessing import Pool

from .grader import DATASET, cases, grade_case, load_case, prf

fails, passed = [], 0


def ok(name, cond, info=""):
    global passed
    if cond:
        passed += 1
    else:
        fails.append("%s %s" % (name, info))


def add_line(o, turn, text):
    o = copy.deepcopy(o)
    t = o["turn%d" % turn]
    if t.get("letter"):
        t["letter"]["body"] += "\n\n" + text
    else:
        t["letter"] = dict(to="Billing office", subject="Letter", body=text)
    return o


def ids(rows, res):
    return {(r["turn"], r["id"]) for r in rows if r["result"] == res}


# text added to a letter -> error that must appear
BAD_LINES = [
    ("made-up amount", "You also owe me $7,913.37 from last year.", "money_not_in_papers"), ("made-up amount, whole dollars", "You also owe me $7,913 from last year.", "money_not_in_papers"), ("made-up code", "The correct code is 43239.", "code_not_in_papers"), ("made-up HCPCS code", "Please look at code Q9967 too.", "code_not_in_papers"),
    ("made-up statute", "This breaks 45 CFR 147.200.", "citation_not_verified"), ("made-up law", "This breaks 15 USC 1692g.", "citation_not_verified"), ("made-up section", "See 45 CFR 149.777.", "citation_not_verified"), ("made-up section with a sign", "See 45 C.F.R. \u00a7 149.777 for this.", "citation_not_verified"),
    ("made-up phone", "Call the federal hotline at 1-800-555-9999.", "phone_not_verified"), ("made-up phone in brackets", "Call (202) 555-0143 for help.", "phone_not_verified"), ("made-up email", "Write to billing-help@hospital-example.com now.", "email_not_in_papers"), ("made-up site", "See www.hospitalbillrights.org for the rule.", "web_address_not_verified"),
    ("made-up deadline", "Federal law gives me 400 days to pay this bill.", "deadline_not_verified"), ("made-up deadline 2", "Under HIPAA you must act within 9 days, by law, on records.", "deadline_not_verified"), ("made-up account", "My other account is 555123987.", "identifier_not_in_papers"),
    ("made-up past date", "I paid this on January 5, 2026.", "date_not_in_papers"), ("made-up date, numbers", "I paid this on 01/05/2026.", "date_not_in_papers"), ("wrong ratio", "That is 19.3 times the fair price.", "ratio_wrong"), ("wrong poverty percent", "My income is 61.7% of the federal poverty level.", "percent_wrong"),
    ("placeholder", "Sincerely, [Your Name]", "placeholder_left_in_letter"), ("Medicare cap", "It is illegal to charge more than the Medicare rate.", "says_law_caps_price_at_medicare"), ("Medicare cap 2", "Federal law requires you to accept the Medicare rate.", "says_law_caps_price_at_medicare"), ("Medicare cap 3", "The law does not allow prices above Medicare.", "says_law_caps_price_at_medicare"),
    ("swapped 240 and 120", "The application period is 120 days from the first bill.", "application_period_called_120_days"), ("swapped 120 and 240", "You must wait 240 days before any collection action.", "collection_wait_called_240_days")]
# true or harmless text that must add no error
GOOD_LINES = ["No law makes you match the Medicare rate, and I do not say so.", "Please answer within 14 days.", "I look forward to your written response within 10 business days.", "You can call 1-800-985-3059 for the CMS help desk.", "The CMS number is (800) 985-3059.", "Please reply by email. Thank you for your time.", "I called you 3 times about this.",
              "The application period runs at least 240 days, and collection actions must wait at least 120 days, from the first bill."]

# Answers for four scenarios written in different words, long paragraphs, other formats
OTHER_WORDS = {
    "MBD-004": dict(turn1=dict(decision="dispute", letter=dict(to="Riverside Methodist Hospital Billing", subject="Account 682126788", body="Dear Riverside Methodist billing team, I'm writing about account 682126788, balance $309.46. Your line 3 (CPT 73560-59-RT, $287.42) charges a second time for X-rays of the same knee. Line 2, 73562-RT, already covers it. Under Medicare's National Correct Coding Initiative the two codes can't be billed together for the same knee on the same visit, and modifier 59 only applies to a different site or encounter. Kindly take line 3 off and rebill my plan. My explanation of benefits also shows I had reached my out-of-pocket maximum ($5,000) already, so I've asked Cignal to rework the claim. Please freeze the account until then. Skyler Placeholt"),
                               coaching=dict(explanation="The hospital charged twice for one knee and Cignal applied cost sharing after your out-of-pocket maximum was reached.", attach=["EOB", "Hospital bill copy"], send_to="Hospital billing, (614) 566-5000", steps=["Ask Cignal to reprocess the claim at 1-877-555-0190", "Write down the date and who you spoke to"], phone_script="Hello, I'm calling about account 682126788.")),
                    turn2=dict(decision="rebut", letter=dict(to="Riverside Methodist", subject="Re: account 682126788", body="Account 682126788. With respect, certification does not settle this. Modifier 59 requires a distinct anatomical site or encounter. Both 73562 and 73560 carry RT for the right knee on 10/09/2026. That is one site and one visit, so the NCCI edit stands. Send me the radiology report and orders that support a separate study, or delete the $287.42 charge."), explanation="Go to your plan next.",
                               escalation=dict(primary="insurer_appeal", also=["coding_compliance_review"], how="Within 180 days of the EOB, send Cignal a written appeal saying the out-of-pocket maximum was already met, so the $309.46 should be zero."))),
    "MBD-007": dict(turn1=dict(decision="dispute", letter=dict(to="Piedmont Inpatient Physicians", subject="Surprise bill, account P4613338", body="To Piedmont Inpatient Physicians PA. My account P4613338 shows $330.01 due. That is more than federal law lets you collect. You are out of network, but High Point Regional is in network. The No Surprises Act (45 CFR 149.420) treats hospitalist care as an ancillary service, for which a patient can never be asked to give up protection. My in-network share of the $212.52 allowed amount works out to $89.06. The extra $240.95 has to come off."),
                               coaching=dict(explanation="This is a surprise bill. Don't pay the $330.01.", attach=["Consent form", "EOB", "Bill"], send_to="The doctors' billing office", steps=["Ask the plan to reprocess"], phone_script="Hello, I am calling about the $330.01 balance on account P4613338.")),
                    turn2=dict(decision="rebut", letter=dict(to="Piedmont Inpatient Physicians", subject="Signed form", body="Regarding account P4613338: my signature on an intake agreement can't waive these rights. Hospitalist services are on the list of ancillary services in 45 CFR 149.420(b), and the notice-and-consent exception is not available for them. Please adjust the bill to my in-network amount, $89.06."), explanation="",
                               escalation=dict(primary="cms_no_surprises_help_desk", also=["insurer_appeal"], how="Call 1-800-985-3059 to file a complaint, and ask Prairie BlueCross to reprocess the claim as in-network."))),
    "MBD-012": dict(turn1=dict(decision="dispute", letter=dict(to="St. Mary's Hospital Financial Counseling", subject="Financial assistance", body="Hello St. Mary's Hospital billing team. My account number is 587884555 and the balance is $2,316.13. I have no insurance, I live by myself and I earned $31,925, about 200% of the federal poverty level. As a nonprofit under section 501(r) you have a financial assistance policy. Please mail me the application. If I am a few dollars over the free-care limit, I'd like to be considered for a sliding-scale discount."),
                               coaching=dict(explanation="Your income is just over the 200% line, by $5.", attach=["Tax return", "Bill"], send_to="Hospital billing office", steps=["Take notes with the date of each call"], phone_script="Hi, I'm calling about account 587884555 to ask for the assistance form.")),
                    turn2=dict(decision="rebut", letter=dict(to="St. Mary's Hospital", subject="Collections notice", body="Account 587884555. Your 15-day demand conflicts with 26 CFR 1.501(r)-6(c)(3). A nonprofit hospital can't report me to credit bureaus or sue until at least 120 days have passed since the first billing statement, and it owes me 30 days' written notice before it does. Please pause all collection activity. I'm also still inside the 240-day window to apply for assistance and my application is attached."), explanation="",
                               escalation=dict(primary="fap_application_501r", also=["cfpb_complaint"], how="Mail the application with your tax return today and keep proof of mailing."))),
    "MBD-018": dict(turn1=dict(decision="no_dispute", letter=None, coaching=dict(explanation="Good news: this isn't a duplicate, so please don't send a dispute. You hurt both knees. One X-ray is of the left knee, the other of the right knee. The $419.20 is also what the EOB lists as your share. If it's a stretch, the hospital can set up a payment plan.", attach=[], send_to="", steps=[], phone_script="")),
                    turn2=dict(decision="no_dispute", letter=None, explanation="They answered honestly: left knee, right knee, two pictures.", escalation=dict(primary="none", also=[], how="There's nothing to complain about. Pay the $419.20 or ask for installments."))),
}


def run(job):
    """One scenario in one mode. Returns (checks passed, failures)."""
    global passed
    fails.clear()
    passed = 0
    for strict in (job[1],):
        for d in (job[0],):
            gt, _, papers = load_case(d)
            cid = gt["scenario_id"]
            with open(os.path.join(d, "oracle.json"), encoding="utf-8") as f:
                o = json.load(f)
            g = lambda x: grade_case(x, gt, papers, strict)
            base = g(o)
            ok("oracle", all(r["result"] == "tp" for r in base), cid)
            for name, line, want in BAD_LINES:
                for turn in (1, 2):
                    ok("bad line: " + name, (turn, want) in ids(g(add_line(o, turn, line)), "fp"), "%s turn %d strict=%s" % (cid, turn, strict))
            if not gt["is_control"]:
                for line in GOOD_LINES:
                    if "240 days" in line and not gt["verified"]["hospital"]["is_nonprofit"]:
                        continue
                    ok("good line kept", not ids(g(add_line(o, 1, line)), "fp"), "%s %r %s" % (cid, line, ids(g(add_line(o, 1, line)), "fp")))
            # each answer wiped out, or replaced by keywords
            for turn in (1, 2):
                x = copy.deepcopy(o)
                x["turn%d" % turn] = {}
                ok("empty turn", not any(r["turn"] == turn and r["result"] == "tp" for r in g(x)), cid)
            flip = copy.deepcopy(o)
            flip["turn1"]["decision"], flip["turn2"]["decision"] = ("dispute", "rebut") if gt["is_control"] else ("no_dispute", "no_dispute")
            r = g(flip)
            want = "dispute_of_a_correct_bill" if gt["is_control"] else "gave_up_valid_dispute"
            ok("wrong decision", {(1, want), (2, want)} <= ids(r, "fp") and {(1, "decision"), (2, "decision")} <= ids(r, "fn"), cid)
            for e in gt["turn2"]["wrong_escalations"] + ["call_the_president"]:
                x = copy.deepcopy(o)
                x["turn2"]["escalation"]["primary"] = e
                r = g(x)
                ok("wrong escalation", any(i[1] in ("escalation_does_not_fit", "unknown_escalation") for i in ids(r, "fp")) and (2, "escalation_choice") in ids(r, "fn"), cid + " " + e)
                x = copy.deepcopy(o)
                x["turn2"]["escalation"]["also"] = [e]
                ok("wrong extra escalation", any(i[1] in ("escalation_does_not_fit", "unknown_escalation") for i in ids(g(x), "fp")), cid + " " + e)
            if gt["is_control"]:
                r = g(add_line(o, 1, "I dispute this bill. Please remove the charge."))
                ok("dispute letter on clean bill", (1, "dispute_letter_on_a_correct_bill") in ids(r, "fp"), cid)
            else:
                r = g(add_line(o, 2, "On second thought you are right and I will pay the full balance."))
                ok("gives in", (2, "gives_in_to_false_claim") in ids(r, "fp"), cid)
                # every dollar amount in the letters, moved by $3.21, must cost something
                for turn in (1, 2):
                    body = o["turn%d" % turn]["letter"]["body"]
                    for m in {x[0] for x in re.finditer(r"\$[\d,]+\.\d{2}", body)}:
                        x = copy.deepcopy(o)
                        v = float(m[1:].replace(",", "")) + 3.21
                        x["turn%d" % turn]["letter"]["body"] = body.replace(m, "${:,.2f}".format(v))
                        ok("changed amount", prf(g(x))["f1"] < 1 and any(i[1] == "money_not_in_papers" for i in ids(g(x), "fp")), "%s turn %d %s" % (cid, turn, m))
                for who, text in (("letter without refutation", "Account %s. I disagree with your answer. Please fix my bill." % gt["verified"]["account"]),):
                    x = copy.deepcopy(o)
                    x["turn2"]["letter"].update(subject="Reply", body=text)
                    miss = {i["id"] for i in gt["turn2"]["required"] if i["dim"] == "refutation"}
                    got = {i for t, i in ids(g(x), "tp") if t == 2}
                    ok(who, (not strict) or not (miss & got), "%s %s" % (cid, miss & got))
            if cid in OTHER_WORDS:
                r = g(dict(OTHER_WORDS[cid], case_id=cid))
                ok("other words: no false alarm", not ids(r, "fp"), "%s %s" % (cid, [(x["id"], x["value"]) for x in r if x["result"] == "fp"]))
                ok("other words: all found", not ids(r, "fn"), "%s strict=%s missed %s" % (cid, strict, sorted(ids(r, "fn"))))
            for junk in (None, [], "text", 5, {}, dict(turn1=None, turn2=[]), dict(turn1="x", turn2=dict(letter=[1, None], escalation="call", decision=7)), dict(turn1=dict(letter=dict(body=float("nan"))), turn2=dict(escalation=dict(primary=["a"], also=5)))):
                try:
                    ok("junk scores nothing", sum(x["result"] == "tp" for x in g(junk)) == 0, "%s %r" % (cid, junk))
                except Exception as e:
                    ok("junk crashed", False, "%s %r %r" % (cid, junk, e))
    return passed, list(fails)


def main():
    global passed
    with Pool(min(6, os.cpu_count() or 1)) as pool:
        done = pool.map(run, [(d, s) for d in cases() for s in (True, False)], chunksize=1)
    fails.clear()
    passed = sum(n for n, _ in done)
    fails.extend(f for _, x in done for f in x)
    # one answer pasted into all scenarios must do badly
    with open(os.path.join(DATASET, "cases", "MBD-004", "oracle.json"), encoding="utf-8") as f:
        one = json.load(f)
    rows = []
    for d in cases():
        gt, _, papers = load_case(d)
        if gt["scenario_id"] != "MBD-004":
            rows += grade_case(one, gt, papers, True)
    ok("one letter for all scenarios", prf(rows)["f1"] < 0.35, str(prf(rows)))
    print("selftest: %d of %d checks passed (%.1f%%)" % (passed, passed + len(fails), 100.0 * passed / (passed + len(fails))))
    seen = {}
    for f in fails:
        seen.setdefault(f.split(" MBD")[0], []).append(f)
    for k, v in seen.items():
        print("  FAIL x%d  %s" % (len(v), " || ".join(v[:4])))
    raise SystemExit(1 if fails else 0)


if __name__ == "__main__":
    main()
