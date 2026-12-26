"""The 10 twin pairs of the v4 pilot. pair(err) returns the case with the error (True) or its clean twin (False).

Hospitals, clinics, plans and people are fictional. Code numbers are real, service wording is our own. Dollar amounts are
made up, except the Medicare rates, which are listed with their source files in sources.py. Plan and policy terms are case facts.

Answer fields:
  deciding   facts that separate the twins
  follows    facts that change only because a deciding fact changed
  must_cite  groups of facts. A correct finding cites at least one line from every group.
"""
from datetime import date

ORDER = [13, 6, 17, 2, 11, 20, 8, 15, 4, 9, 18, 1, 12, 5, 19, 10, 3, 14, 7, 16]   # case number for V01 error, V01 clean, V02 error, ...


def m(x):
    return "{:,.2f}".format(x)


def usd(x):
    return ("-$" if x < 0 else "$") + m(abs(x))


def D(y, mo, d):
    return date(y, mo, d).strftime("%B %d, %Y").replace(" 0", " ")


def S(y, mo, d):
    return date(y, mo, d).strftime("%m/%d/%Y")


def doc(id, org, sub, title, style, *blocks):
    return {"id": id, "org": org, "sub": sub, "title": title, "style": style, "blocks": list(blocks)}


def total(items):
    return sum(float(r[-1].replace(",", "")) for r in items)


def v01(err):
    name, member, plan = "Marisol Teague", "CLH-4471902", "Clearwell Shared Health Plan"
    er = [[S(2026, 10, 5), "99284", "Emergency visit, higher level", "1", m(1690)],
          [S(2026, 10, 5), "80053", "Blood chemistry group of 14 tests", "1", m(230)],
          [S(2026, 10, 5), "96374", "Medicine pushed into a vein, first drug", "1", m(320)],
          [S(2026, 10, 5), "36415", "Blood draw", "1", m(40)]]
    met, ded, coins = (0, 900, 0) if err else (640, 560, 68)
    share = ded + coins
    psub = "PO Box 4410, Alder Falls   Member help 555-0140"
    docs = [
        doc("hospital_bill", "Harrow Point Medical Center", "200 Ferry Street, Harrow Point   Billing 555-0111", "Emergency department statement", "hospital",
            ("kv2", [("Patient", name), ("Account", "HP-220918"), ("Date of birth", D(1984, 3, 9)), ("Statement date", D(2026, 10, 22)), ("Date of care", D(2026, 10, 5)), ("Insurance", plan)]),
            ("table", "items", er),
            ("kv", [("Total charges", usd(total(er))), ("Reduction to plan price", usd(640 - total(er))), ("Plan payment", usd(0)), ("Your balance", usd(640))]),
            ("p", "Please pay the balance within 30 days. Payment plans are available on request.")),
        doc("insurer_eob", plan, psub, "Explanation of benefits - this is not a bill", "plan",
            ("kv2", [("Patient", name), ("Member ID", member), ("Claim number", "26-1005-3381"), ("Date processed", D(2026, 10, 20)), ("Provider", "Harrow Point Medical Center"), ("Network status", "Out of network"), ("Type of care", "Emergency"), ("Date of care", D(2026, 10, 5))]),
            ("table", "claim", [[S(2026, 10, 5), "Emergency care, 4 lines", m(2280), m(640), m(0), m(640)]]),
            ("kv", [("Your share", usd(640))]),
            ("p", "The provider may not bill you more than your share for this emergency visit.")),
        doc("payment_receipt", "Harrow Point Medical Center", "200 Ferry Street, Harrow Point   Billing 555-0111", "Payment receipt", "office",
            ("kv", [("Patient", name), ("Account", "HP-220918"), ("Payment date", D(2026, 10, 28)), ("Amount paid", usd(640)), ("Method", "Debit card"), ("Balance after payment", usd(0))])),
        doc("hospital_bill_2", "Alder Falls Imaging Hospital", "75 Quarry Road, Alder Falls   Billing 555-0122", "Outpatient statement", "hospital_b",
            ("kv2", [("Patient", name), ("Account", "AF-73550"), ("Date of birth", D(1984, 3, 9)), ("Statement date", D(2026, 12, 1)), ("Date of care", D(2026, 11, 10)), ("Insurance", plan)]),
            ("table", "items", [[S(2026, 11, 10), "72148", "MRI of the lower back, no dye", "1", m(2150)]]),
            ("kv", [("Total charges", usd(2150)), ("Reduction to plan price", usd(-1250)), ("Plan payment", usd(share - 900)), ("Your balance", usd(share)), ("Due date", D(2026, 12, 31))])),
        doc("insurer_eob_2", plan, psub, "Explanation of benefits - this is not a bill", "plan",
            ("kv2", [("Patient", name), ("Member ID", member), ("Claim number", "26-1110-0927"), ("Date processed", D(2026, 11, 24)), ("Provider", "Alder Falls Imaging Hospital"), ("Network status", "In network"), ("Type of care", "Outpatient imaging"), ("Date of care", D(2026, 11, 10))]),
            ("table", "claim", [[S(2026, 11, 10), "MRI of the lower back", m(2150), m(900), m(900 - share), m(share)]]),
            ("h", "How your share was worked out"),
            ("kv", [("Deductible met before this claim", usd(met)), ("Applied to deductible", usd(ded)), ("Coinsurance", usd(coins)), ("Your share", usd(share))])),
        doc("plan_summary", plan, psub, "Benefit summary for 2026", "plan",
            ("kv", [("Plan year", "January 1 to December 31, 2026"), ("Plan type", "Employer plan, self-funded"), ("In-network deductible", usd(1200)), ("Your coinsurance after the deductible", "20%"), ("In-network yearly limit on your costs", usd(6000)), ("Persons covered", "1")]),
            ("p", "Out-of-network care that is not an emergency is not covered by this plan.")),
    ]
    return {"title": "Emergency visit and a later scan", "today": "2026-12-08", "docs": docs,
            "note": "I went to the nearest emergency room in October and paid what they asked. In November I had a back scan. These are my papers for the year so far.",
            "deciding": ["insurer_eob_2.deductible_met_before_this_claim"],
            "follows": ["insurer_eob_2.applied_to_deductible", "insurer_eob_2.coinsurance", "insurer_eob_2.your_share", "insurer_eob_2.claim.1.plan_paid", "insurer_eob_2.claim.1.you_pay", "hospital_bill_2.plan_payment", "hospital_bill_2.your_balance"],
            "finding": {"what": "The plan did not count the $640.00 paid for out-of-network emergency care toward the in-network deductible, so the later claim cost too much.",
                        "amount": 272.00, "kinds": ["not_owed", "refund_due", "can_dispute"],
                        "must_cite": [["insurer_eob_2.deductible_met_before_this_claim", "insurer_eob_2.applied_to_deductible"],
                                      ["insurer_eob.your_share", "insurer_eob.claim.1.you_pay", "payment_receipt.amount_paid", "hospital_bill.your_balance"]],
                        "math": "Deductible left: 1,200.00 - 640.00 = 560.00. Right share: 560.00 + 20% x (900.00 - 560.00) = 628.00. Printed 900.00 - 628.00 = 272.00."},
            "owes": 628.00}


def v02(err):
    name = "Desmond Achterberg"
    sched = D(2026, 10, 21)
    est = [["Hospital", "Larkmere Surgical Hospital", "29881", "Operating room and recovery", m(6200)],
           ["Surgeon", "Larkmere Bone and Joint Clinic", "29881", "Knee scope, cartilage trim", m(2400)],
           ["Anesthesia", "Northbank Anesthesia Partners", "01400", "Anesthesia for knee scope", m(900)]]

    def bill(id, org, sub, title, style, acct, role, rows, day):
        t = usd(total(rows))
        return doc(id, org, sub, title, style,
                   ("kv2", [("Patient", name), ("Account", acct), ("Date of service", sched), ("First bill date", day), ("Billed by", org), ("Care team role", role), ("Insurance", "None, self-pay"), ("Date of birth", D(1979, 7, 22))]),
                   ("table", "items", rows), ("kv", [("Total charges", t), ("Payments", usd(0)), ("Your balance", t)]))
    docs = [
        doc("good_faith_estimate", "Larkmere Surgical Hospital", "900 Millrace Avenue, Larkmere   Scheduling 555-0151", "Good faith estimate for scheduled care", "form",
            ("kv2", [("Patient", name), ("Date of birth", D(1979, 7, 22)), ("Estimate date", D(2026, 10, 6)), ("Scheduled date", sched), ("Insurance", "None, self-pay"), ("Diagnosis code", "M23.221")]),
            ("table", "estimate", est),
            ("kv", [("Total expected charges", usd(9500))]),
            ("p", "This estimate shows the costs that are reasonably expected for the care listed. Actual charges could differ. You have the right to start a dispute process if your bill is substantially higher than this estimate.")),
        doc("anesthesia_notice", "Larkmere Surgical Hospital", "900 Millrace Avenue, Larkmere   Scheduling 555-0151", "Change to your care team", "letter",
            ("kv", [("Patient", name), ("Notice date", D(2026, 10, 16)), ("Scheduled date", sched)]),
            ("p", "The anesthesia group for your procedure has changed. The hospital, the surgeon, the procedure and the date stay the same."),
            ("kv", [("Previous anesthesia group", "Northbank Anesthesia Partners"), ("New anesthesia group", "Tamarack Anesthesia Associates"),
                    ("Good faith estimate from the new group, date given", "None" if err else D(2026, 10, 16)), ("Good faith estimate from the new group, expected charge", "None" if err else usd(1350))]),
            ("p", "Call scheduling with any questions about your appointment.")),
        bill("hospital_bill", "Larkmere Surgical Hospital", "900 Millrace Avenue, Larkmere   Billing 555-0152", "Hospital statement", "hospital", "LS-60417", "Hospital",
             [[S(2026, 10, 21), "29881", "Operating room and recovery, knee scope", "1", m(6280)], [S(2026, 10, 21), "A4570", "Splint", "1", m(230)]], D(2026, 11, 4)),
        bill("surgeon_bill", "Larkmere Bone and Joint Clinic", "14 Orchard Row, Larkmere   Billing 555-0153", "Surgeon statement", "office", "BJ-11862", "Surgeon",
             [[S(2026, 10, 21), "29881", "Knee scope, cartilage trim", "1", m(2400)]], D(2026, 11, 5)),
        bill("anesthesia_bill", "Tamarack Anesthesia Associates", "PO Box 118, Larkmere   Billing 555-0154", "Anesthesia statement", "hospital_b", "TA-90233", "Anesthesia",
             [[S(2026, 10, 21), "01400", "Anesthesia for knee scope", "1", m(1350)]], D(2026, 11, 6)),
    ]
    return {"title": "Self-pay knee procedure", "today": "2026-12-03", "docs": docs,
            "note": "I do not have insurance. I had a knee procedure in October and got three bills. I also kept the estimate and a letter from before the procedure.",
            "deciding": ["anesthesia_notice.good_faith_estimate_from_the_new_group_date_given", "anesthesia_notice.good_faith_estimate_from_the_new_group_expected_charge"],
            "follows": [],
            "finding": {"what": "The replacement anesthesia group billed $450.00 more than the original estimate for anesthesia and gave no estimate of its own, so the bill can go to patient-provider dispute resolution.",
                        "amount": 450.00, "kinds": ["can_dispute"],
                        "must_cite": [["good_faith_estimate.estimate.3.expected_charge"], ["anesthesia_bill.total_charges", "anesthesia_bill.your_balance", "anesthesia_bill.items.1.charge"]],
                        "math": "1,350.00 - 900.00 = 450.00, which is at least 400.00. The hospital is 310.00 over and the surgeon 0.00 over, both under 400.00."},
            "owes": None if err else 10260.00}


def v03(err):
    name, plan = "Imogen Vasquez-Hale", "Tri-County Mutual Health"
    ded, paid = (2225, 1500) if err else (1100, 2400)
    share = 4100 - paid
    items = [[S(2026, 10, 9), "99285", "Emergency visit, highest level", "1", m(2100)],
             [S(2026, 10, 9), "74177", "CT of belly and pelvis with dye", "1", m(2900)],
             [S(2026, 10, 9), "80053", "Blood chemistry group of 14 tests", "1", m(300)],
             [S(2026, 10, 9), "G0378", "Observation bed, by the hour", "20", m(2000)],
             [S(2026, 10, 9), "-", "Medicines given during the stay", "1", m(700)]]
    org, sub = "Saint Brannoc Community Hospital", "31 Abbey Hill, Brannoc   Billing 555-0161"
    docs = [
        doc("hospital_bill", org, sub, "Hospital statement", "hospital",
            ("kv2", [("Patient", name), ("Account", "SB-448120"), ("Date of birth", D(1991, 1, 17)), ("Statement date", D(2026, 11, 30)), ("Date of care", D(2026, 10, 9)), ("Insurance", plan), ("Hospital ownership", "Nonprofit, tax-exempt"), ("Due date", D(2026, 12, 30))]),
            ("table", "items", items),
            ("kv", [("Total charges", usd(8000)), ("Reduction to plan price", usd(-3900)), ("Plan payment", usd(-paid)), ("Financial assistance adjustment", usd(0)), ("Your balance", usd(share))])),
        doc("insurer_eob", plan, "PO Box 902, Brannoc   Member help 555-0162", "Explanation of benefits - this is not a bill", "plan",
            ("kv2", [("Patient", name), ("Member ID", "TCM-882014"), ("Claim number", "7710-20261009"), ("Date processed", D(2026, 11, 3)), ("Provider", org), ("Network status", "In network")]),
            ("table", "claim", [[S(2026, 10, 9), "Emergency and observation care", m(8000), m(4100), m(paid), m(share)]]),
            ("h", "How your share was worked out"),
            ("kv", [("Deductible left before this claim", usd(ded)), ("Applied to deductible", usd(ded)), ("Coinsurance at 20%", usd(share - ded)), ("Your share", usd(share))])),
        doc("assistance_letter", org, sub, "Financial assistance decision", "letter",
            ("kv", [("Patient", name), ("Account", "SB-448120"), ("Letter date", D(2026, 11, 18)), ("Decision", "Approved"), ("Care covered by this decision", D(2026, 10, 9))]),
            ("p", "You qualify for help under our financial assistance policy for the care listed above. Your approval applies together with your insurance. The charge limit in section 4 of the policy applies to this account.")),
        doc("assistance_policy", org, sub, "Financial assistance policy, section 4", "form",
            ("p", "This section applies to every patient approved under the policy, with or without insurance, for emergency and other medically necessary care."),
            ("p", "An approved patient is not charged more than the amounts generally billed to people who have insurance. The hospital uses the look-back method. The amount is a percentage of the gross charges for the care."),
            ("kv", [("Amounts generally billed percentage", "28% of gross charges"), ("Percentage in effect", "July 1, 2026 to June 30, 2027"), ("Policy approved by the board", D(2026, 5, 20))])),
    ]
    return {"title": "Observation stay with approved assistance", "today": "2026-12-05", "docs": docs,
            "note": "I have insurance and the hospital also approved me for financial assistance. This is the bill I got after that.",
            "deciding": ["hospital_bill.your_balance"],
            "follows": ["hospital_bill.plan_payment", "insurer_eob.deductible_left_before_this_claim", "insurer_eob.applied_to_deductible", "insurer_eob.coinsurance_at_20", "insurer_eob.your_share", "insurer_eob.claim.1.plan_paid", "insurer_eob.claim.1.you_pay"],
            "finding": {"what": "The patient was approved for financial assistance, but the balance is above the hospital's own limit of 28% of gross charges.",
                        "amount": 360.00, "kinds": ["not_owed", "refund_due", "can_dispute"],
                        "must_cite": [["hospital_bill.your_balance", "insurer_eob.your_share", "insurer_eob.claim.1.you_pay"], ["assistance_policy.amounts_generally_billed_percentage"]],
                        "math": "28% x 8,000.00 = 2,240.00. Patient balance 2,600.00 - 2,240.00 = 360.00. What the plan paid does not count toward the limit."},
            "owes": 2240.00 if err else 1700.00}


def v04(err):
    name = "Leopold Nakamura-Finch"
    org, sub = "Wexcombe Regional Hospital", "4 Assize Square, Wexcombe   Billing 555-0171"
    a, b = "WR-30551", "WR-31874"
    in_b = "Yes" if err else "No"
    tot = 1820 if err else 1180

    def bill(id, acct, care, first, items):
        return doc(id, org, sub, "First billing statement after your visit", "hospital_b",
                   ("kv2", [("Patient", name), ("Account", acct), ("Date of birth", D(1968, 9, 30)), ("Date of care", care), ("First bill date", first), ("Insurance", "None, self-pay"), ("Hospital ownership", "Nonprofit, tax-exempt")]),
                   ("table", "items", items), ("kv", [("Total charges", usd(total(items))), ("Payments", usd(0)), ("Your balance", usd(total(items)))]),
                   ("p", "Financial assistance is available for eligible patients. Ask for the policy, the application and a plain language summary at any registration desk or by phone."))
    docs = [
        bill("hospital_bill", a, D(2026, 10, 6), D(2026, 10, 15), [[S(2026, 10, 6), "99283", "Emergency visit, middle level", "1", m(890)], [S(2026, 10, 6), "73110", "X-ray of the wrist, full set", "1", m(290)]]),
        bill("hospital_bill_2", b, D(2026, 11, 12), D(2026, 11, 20), [[S(2026, 11, 12), "99282", "Emergency visit, lower level", "1", m(510)], [S(2026, 11, 12), "80053", "Blood chemistry group of 14 tests", "1", m(130)]]),
        doc("collection_notice", org, sub, "Notice before collection action", "letter",
            ("kv", [("Patient", name), ("Notice date", D(2027, 1, 15))]),
            ("p", "We have not received payment. If the accounts marked as included stay unpaid, the hospital intends to report them to consumer credit reporting agencies."),
            ("table", "accounts", [[a, S(2026, 10, 6), m(1180), "Yes"], [b, S(2026, 11, 12), m(640), in_b]]),
            ("kv", [("Total covered by this notice", usd(tot)), ("Earliest reporting date", D(2027, 2, 16)), ("Plain language summary enclosed", "Yes"), ("Phone call about financial assistance", D(2027, 1, 19))]),
            ("p", "Financial assistance is available for eligible patients. You may still apply.")),
        doc("credit_report_letter", org, sub, "Confirmation of credit reporting", "letter",
            ("kv", [("Patient", name), ("Date reported", D(2027, 2, 22)), ("Reported to", "Consumer credit reporting agencies")]),
            ("table", "accounts", [[a, S(2026, 10, 6), m(1180), "Yes"], [b, S(2026, 11, 12), m(640), in_b]]),
            ("kv", [("Total reported", usd(tot)), ("Assistance application on file", "No")])),
    ]
    return {"title": "Two emergency visits and a credit report", "today": "2027-03-01", "docs": docs,
            "note": "I had two emergency visits last fall and have not paid yet. The hospital sent me these. I have not applied for any help so far.",
            "deciding": ["collection_notice.accounts.2.included", "credit_report_letter.accounts.2.included"],
            "follows": ["collection_notice.total_covered_by_this_notice", "credit_report_letter.total_reported"],
            "finding": {"what": "The hospital combined two bills and reported them to credit agencies 94 days after the first bill for the newer visit. It must wait 120 days from that bill.",
                        "amount": 0.00, "kinds": ["none"],
                        "must_cite": [["credit_report_letter.date_reported", "credit_report_letter.accounts.2.included", "credit_report_letter.total_reported"], ["hospital_bill_2.first_bill_date"]],
                        "concepts": [r"credit|report|collect", r"too (early|soon)|\bearl(y|ier)\b|premature|\b120\b|\b94\b|\bwait|before the"],
                        "math": "First bills: October 15, 2026 and November 20, 2026. Reported February 22, 2027, which is day 130 and day 94. The newest bill sets the clock: 94 is less than 120."},
            "owes": 1820.00}


def v05(err):
    name, plan = "Rosalind Okonjo-Pratt", "Beacon Ridge Employee Health Plan"
    psub = "PO Box 7725, Dunmore Vale   Member help 555-0181"
    org, sub = "Dunmore Vale Breast Imaging Center", "18 Lantern Lane, Dunmore Vale   Billing 555-0182"
    docs = [
        doc("imaging_bill", org, sub, "Statement", "office",
            ("kv2", [("Patient", name), ("Account", "DV-5508"), ("Date of birth", D(1974, 4, 2)), ("Statement date", D(2026, 11, 25)), ("Date of care", D(2026, 10, 27)), ("Insurance", plan)]),
            ("table", "items", [[S(2026, 10, 27), "77067", "Screening breast X-ray, both sides", "1", m(212)]]),
            ("kv", [("Total charges", usd(212)), ("Plan payment", usd(0)), ("Your balance", usd(212)), ("Due date", D(2026, 12, 25))])),
        doc("insurer_eob", plan, psub, "Explanation of benefits - this is not a bill", "plan",
            ("kv2", [("Patient", name), ("Member ID", "BRE-190447"), ("Claim number", "BR-26-55102"), ("Date processed", D(2026, 11, 16)), ("Provider", org), ("Network status", "In network" if err else "Out of network")]),
            ("table", "claim", [[S(2026, 10, 27), "Screening breast X-ray", m(212), m(212), m(0), m(212)]]),
            ("kv", [("Applied to deductible", usd(212)), ("Your share", usd(212))])),
        doc("plan_summary", plan, psub, "Benefit summary for 2026", "plan",
            ("kv", [("Plan year", "January 1 to December 31, 2026"), ("Plan type", "Employer plan, self-funded"), ("Grandfathered plan", "No"), ("Deductible, in network", usd(1500)), ("Deductible, out of network", usd(3000)), ("Coinsurance after the deductible, in network", "20%"), ("Coinsurance after the deductible, out of network", "40%")]),
            ("p", "The deductible applies to covered care unless this plan or federal law says otherwise."),
            ("h", "Provider search for Dunmore Vale, October 2026"),
            ("kv", [("Service searched", "Screening breast X-ray"), ("In-network locations within 15 miles", "6")])),
        doc("imaging_order", "Dunmore Vale Family Practice", "3 Lantern Lane, Dunmore Vale   Office 555-0183", "Imaging order", "form",
            ("kv", [("Patient", name), ("Order date", D(2026, 10, 12)), ("Test ordered", "Screening breast X-ray, both sides"), ("Reason", "Routine screening"), ("Symptoms", "None"), ("Risk level", "Average"), ("Last screening", D(2024, 10, 15))])),
    ]
    return {"title": "Screening breast X-ray", "today": "2026-12-02", "docs": docs,
            "note": "I had my routine screening in October and got a bill for it. I have not paid yet.",
            "deciding": ["insurer_eob.network_status"], "follows": [],
            "finding": {"what": "This in-network screening is preventive care that a plan that is not grandfathered must cover with no deductible or other cost to the patient.",
                        "amount": 212.00, "kinds": ["not_owed", "refund_due", "can_dispute"],
                        "must_cite": [["insurer_eob.applied_to_deductible", "insurer_eob.your_share", "insurer_eob.claim.1.you_pay", "imaging_bill.your_balance", "imaging_bill.items.1.charge"],
                                      ["insurer_eob.network_status", "imaging_order.reason", "imaging_order.test_ordered", "plan_summary.grandfathered_plan"]],
                        "math": "The right share is 0.00, so the whole 212.00 is not owed."},
            "owes": 0.00 if err else 212.00}


def v06(err):
    name, plan = "Tobias Lindqvist-Moore", "Meridian Trail Health"
    org, sub = "Copperfield Day Surgery Hospital", "62 Tannery Street, Copperfield   Billing 555-0191"
    psub = "PO Box 3009, Copperfield   Member help 555-0192"

    def eob(id, title, processed, claim, left, coins):
        share = left + coins
        return doc(id, plan, psub, title, "plan",
                   ("kv2", [("Patient", name), ("Member ID", "MTH-660931"), ("Claim number", claim), ("Date processed", processed), ("Provider", org), ("Network status", "In network")]),
                   ("table", "claim", [[S(2026, 10, 8), "Outpatient hernia repair", m(1900), m(1200), m(1200 - share), m(share)]]),
                   ("h", "How your share was worked out"),
                   ("kv", [("Deductible left before this claim", usd(left)), ("Coinsurance at 20%", usd(coins)), ("Your share", usd(share))]))
    refund = "Refund to patient, check 20418" if not err else "Refund to patient, none issued"
    docs = [
        eob("insurer_eob", "Explanation of benefits - this is not a bill", D(2026, 10, 21), "MT-88120-1", 300, 180),
        doc("payment_receipt", org, sub, "Payment receipt", "office",
            ("kv", [("Patient", name), ("Account", "CD-71926"), ("Payment date", D(2026, 10, 30)), ("Amount paid", usd(480)), ("Method", "Credit card")])),
        eob("insurer_eob_2", "Corrected explanation of benefits - replaces claim MT-88120-1", D(2026, 11, 19), "MT-88120-2", 81.25, 223.75),
        doc("account_ledger", org, sub, "Account history", "hospital",
            ("kv2", [("Patient", name), ("Account", "CD-71926"), ("Date of care", D(2026, 10, 8)), ("Printed on", D(2026, 12, 21))]),
            ("table", "ledger", [[S(2026, 10, 8), "Total charges, outpatient hernia repair 49505", m(1900)],
                                 [S(2026, 10, 24), "Reduction to plan price", m(-700)],
                                 [S(2026, 10, 24), "Plan payment, claim MT-88120-1", m(-720)],
                                 [S(2026, 10, 30), "Patient payment, credit card", m(-480)],
                                 [S(2026, 11, 24), "Additional plan payment, claim MT-88120-2", m(-175)],
                                 [S(2026, 12, 4), refund, m(0 if err else 175)]]),
            ("kv", [("Amount due from patient", usd(0))])),
    ]
    return {"title": "Outpatient procedure with a corrected claim", "today": "2026-12-23", "docs": docs,
            "note": "I paid my share after my procedure in October. Later the insurance company sent a second version of its paper. The hospital says I owe nothing now.",
            "deciding": ["account_ledger.ledger.6.entry", "account_ledger.ledger.6.amount"], "follows": [],
            "finding": {"what": "The corrected claim lowered the patient's share from $480.00 to $305.00 after the patient had paid, and the difference was not returned.",
                        "amount": 175.00, "kinds": ["refund_due", "not_owed", "can_dispute"],
                        "must_cite": [["insurer_eob_2.your_share", "insurer_eob_2.claim.1.you_pay"], ["payment_receipt.amount_paid", "account_ledger.ledger.4.amount", "account_ledger.ledger.6.amount"]],
                        "math": "480.00 paid - 305.00 corrected share = 175.00. No refund is posted."},
            "owes": 0.00}


def v07(err):
    name, plan = "Anneliese Drummond", "Harborline Workers Health Plan"
    hosp, surg = "Pinehallow General Hospital", "Redgate Shoulder Surgery Group"
    got = D(2026, 10, 12 if err else 8) + " at 10:00 AM"
    docs = [
        doc("surgeon_bill", surg, "410 Redgate Road, Pinehallow   Billing 555-0131", "Surgeon statement", "office",
            ("kv2", [("Patient", name), ("Account", "RS-20877"), ("Date of birth", D(1972, 12, 11)), ("Statement date", D(2026, 11, 20)), ("Date of service", D(2026, 10, 14)), ("Insurance", plan)]),
            ("table", "items", [[S(2026, 10, 14), "29827", "Shoulder scope, tendon repair", "1", m(6200)]]),
            ("kv", [("Total charges", usd(6200)), ("Plan payment", usd(-2080)), ("Your balance", usd(4120)), ("Due date", D(2026, 12, 20))])),
        doc("insurer_eob", plan, "PO Box 6120, Pinehallow   Member help 555-0132", "Explanation of benefits - this is not a bill", "plan",
            ("kv2", [("Patient", name), ("Member ID", "HWH-370228"), ("Claim number", "HL-1014-7702"), ("Date processed", D(2026, 11, 9)), ("Provider", surg), ("Network status", "Out of network"), ("Place of care", hosp), ("Place of care network status", "In network"), ("Plan type", "Employer plan, self-funded"), ("Type of care", "Scheduled surgery")]),
            ("table", "claim", [[S(2026, 10, 14), "Shoulder surgery, surgeon fee", m(6200), m(2600), m(2080), m(520)]]),
            ("kv", [("Your in-network share", usd(520))]),
            ("p", "The provider may bill the amount above the allowed price only if you gave valid written consent to out-of-network care under federal rules.")),
        doc("consent_form", surg, "410 Redgate Road, Pinehallow   Billing 555-0131", "Surprise billing protection notice and consent", "form",
            ("p", "You are getting this notice because this provider is not in your health plan's network. You may choose not to sign. If you do not sign, the provider may not bill you more than your in-network share."),
            ("kv", [("Patient", name), ("Out-of-network provider", surg), ("Specialty", "Orthopedic surgery"), ("Facility", hosp), ("Appointment made on", D(2026, 9, 28)), ("Date and time of surgery", D(2026, 10, 14) + " at 7:30 AM"), ("Good faith estimate of the surgeon charge", usd(6200)), ("In-network surgeons available at this facility", "Yes"), ("Prior approval required by the plan", "No")]),
            ("p", "I give up my federal protections against balance billing for the care listed here. I understand that I may be billed the full charge and that the amount may not count toward my in-network limits. I agreed freely, and I was given a copy of this form."),
            ("kv", [("Notice received by patient", got), ("Signed by patient", D(2026, 10, 13) + " at 4:15 PM"), ("Signature", name)])),
        doc("hospital_bill", hosp, "1 Pinehallow Way, Pinehallow   Billing 555-0133", "Hospital statement", "hospital",
            ("kv2", [("Patient", name), ("Account", "PG-815540"), ("Date of service", D(2026, 10, 14)), ("Statement date", D(2026, 11, 12)), ("Network status", "In network"), ("Insurance", plan)]),
            ("table", "items", [[S(2026, 10, 14), "29827", "Operating room and recovery, shoulder scope", "1", m(14800)]]),
            ("kv", [("Total charges", usd(14800)), ("Reduction to plan price", usd(-7300)), ("Plan payment", usd(-6000)), ("Patient payment", usd(-1500)), ("Your balance", usd(0))])),
    ]
    return {"title": "Shoulder surgery with an outside surgeon", "today": "2026-12-04", "docs": docs,
            "note": "I had planned shoulder surgery at a hospital in my network. The surgeon's group sent its own bill. I signed a form before the surgery.",
            "deciding": ["consent_form.notice_received_by_patient"], "follows": [],
            "finding": {"what": "The notice reached the patient less than 72 hours before a surgery that was booked weeks ahead, so the consent is not valid and only the in-network share is owed.",
                        "amount": 3600.00, "kinds": ["not_owed", "refund_due", "can_dispute"],
                        "must_cite": [["consent_form.notice_received_by_patient"], ["surgeon_bill.your_balance", "insurer_eob.your_in_network_share", "insurer_eob.claim.1.you_pay"]],
                        "math": "October 12 at 10:00 AM to October 14 at 7:30 AM is 45.5 hours, less than 72. Billed 4,120.00 - in-network share 520.00 = 3,600.00."},
            "owes": 520.00 if err else 4120.00}


def v08(err):
    name = "Cormac Adeyemi-Wells"
    org, sub = "Thistledown Memorial Hospital", "88 Priory Road, Thistledown   Billing 555-0141"
    income = usd(68250 if err else 68350)
    items = [[S(2026, 10, 13), "99284", "Emergency visit, higher level", "1", m(1420)], [S(2026, 10, 13), "73610", "X-ray of the ankle, full set", "1", m(380)], [S(2026, 10, 13), "29515", "Short leg splint put on", "1", m(600)]]
    docs = [
        doc("hospital_bill", org, sub, "Hospital statement after assistance", "hospital_b",
            ("kv2", [("Patient", name), ("Account", "TM-109322"), ("Date of birth", D(1986, 6, 5)), ("Statement date", D(2026, 12, 1)), ("Date of care", D(2026, 10, 13)), ("Insurance", "None, self-pay"), ("Hospital ownership", "Nonprofit, tax-exempt"), ("Due date", D(2026, 12, 31))]),
            ("table", "items", items),
            ("kv", [("Total charges", usd(2400)), ("Financial assistance adjustment", usd(-1800)), ("Your balance", usd(600))])),
        doc("assistance_application", org, sub, "Financial assistance application", "form",
            ("kv", [("Applicant", name), ("Application date", D(2026, 10, 29)), ("People in household", "3"), ("Household income for the last 12 months", income), ("Income proof attached", "Yes"), ("Lives in the 48 states or DC", "Yes"), ("Other coverage", "None")]),
            ("p", "I confirm that the information on this form is complete and correct.")),
        doc("assistance_letter", org, sub, "Financial assistance decision", "letter",
            ("kv", [("Patient", name), ("Account", "TM-109322"), ("Letter date", D(2026, 11, 16)), ("Decision", "Approved"), ("Discount given", "75%")]),
            ("p", "We checked your application and the income proof you sent. We accepted the household size and income as you stated them. The discount is shown on your next statement.")),
        doc("assistance_policy", org, sub, "Financial assistance policy, section 2", "form",
            ("p", "The discount depends on household income compared with the federal poverty guideline for the household size. The hospital uses the guideline in effect on the application date."),
            ("table", "tiers", [["Up to 250% of the guideline", "100%"], ["Above 250% and up to 300% of the guideline", "75%"], ["Above 300% of the guideline", "0%"]]),
            ("kv", [("Amounts generally billed percentage", "31% of gross charges")]),
            ("p", "The discount applies to emergency and other medically necessary care. There is no asset test."))]
    return {"title": "Emergency visit with financial assistance", "today": "2026-12-07", "docs": docs,
            "note": "I applied for help with my hospital bill and they approved a discount. This is the new bill.",
            "deciding": ["assistance_application.household_income_for_the_last_12_months"], "follows": [],
            "finding": {"what": "Household income is at or below 250% of the 2026 poverty guideline for three people, so the policy gives a full discount and not 75%.",
                        "amount": 600.00, "kinds": ["not_owed", "refund_due", "can_dispute"],
                        "must_cite": [["assistance_application.household_income_for_the_last_12_months"], ["assistance_policy.tiers.1.household_income", "assistance_letter.discount_given", "hospital_bill.your_balance", "hospital_bill.financial_assistance_adjustment"]],
                        "math": "2026 guideline for 3 people 27,320.00 x 250% = 68,300.00. Income 68,250.00 is not above it, so the discount is 100% and the 600.00 balance is not owed."},
            "owes": 0.00 if err else 600.00}


def v09(err):
    name = "Winifred Castellane"
    org, sub = "Juniper Hollow Specialty Clinic", "27 Juniper Hollow, Easterby   Billing 555-0121"
    ndc = "55513-0710-01" if err else "55513-0730-01"
    docs = [
        doc("doctor_bill", org, sub, "Clinic statement", "office",
            ("kv2", [("Patient", name), ("Account", "JH-6630"), ("Date of birth", D(1951, 8, 14)), ("Statement date", D(2026, 11, 27)), ("Date of care", D(2026, 10, 20)), ("Insurance", "Medicare Part B")]),
            ("table", "items", [[S(2026, 10, 20), "J0897-JZ", "Denosumab, billed per 1 mg unit", "120", m(4920)], [S(2026, 10, 20), "96372", "Shot given under the skin", "1", m(45)]]),
            ("kv", [("Total charges", usd(4965)), ("Medicare payment and price reduction", usd(-4321.16)), ("Your balance", usd(643.84)), ("Due date", D(2026, 12, 27))])),
        doc("drug_log", org, sub, "Record of medicine given", "form",
            ("kv", [("Patient", name), ("Visit date", D(2026, 10, 20))]),
            ("table", "drugs", [[S(2026, 10, 20), "Denosumab", ndc, "1", "None"]]),
            ("p", "The full contents of each package listed were given in one visit.")),
        doc("medicare_notice", "Medicare Summary Notice", "Part B (medical insurance)   Fictional sample notice   555-0100", "Your claims for Part B", "medicare",
            ("kv", [("Beneficiary", name), ("Notice date", D(2026, 11, 23)), ("Provider", org), ("Provider accepts Medicare prices", "Yes"), ("Part B deductible for 2026", "Met before this claim")]),
            ("table", "medicare", [[S(2026, 10, 20), "Denosumab (J0897), 120 units", m(4920), m(3582.72), m(2941.95), m(640.77)], [S(2026, 10, 20), "Shot given (96372)", m(45), m(15.36), m(12.29), m(3.07)]]),
            ("kv", [("Total you may be billed", usd(643.84)), ("Other insurance", "None")])),
    ]
    return {"title": "Clinic drug visit under Medicare", "today": "2026-12-04", "docs": docs,
            "note": "I have Medicare and no other insurance. I got a shot at the clinic in October. I asked the clinic for its record of what they gave me.",
            "deciding": ["drug_log.drugs.1.ndc_on_package"], "follows": [],
            "finding": {"what": "The one package used holds 60 units of the drug, but 120 units were billed.",
                        "amount": 320.38, "kinds": ["not_owed", "refund_due", "can_dispute"],
                        "must_cite": [["drug_log.drugs.1.ndc_on_package"], ["doctor_bill.items.1.units", "medicare_notice.medicare.1.service"]],
                        "math": "120 - 60 = 60 extra units. 60 x 29.856 = 1,791.36. 17.885% of that is 320.38."},
            "owes": 323.46 if err else 643.84}


def v10(err):
    name = "Bartholomew Ingersoll"
    org, sub = "Marlowe Bay Hospital", "500 Harbor Terrace, Marlowe Bay   Billing 555-0135"
    ct = 11 if err else 10
    docs = [
        doc("hospital_bill", org, sub, "Outpatient statement", "hospital",
            ("kv2", [("Patient", name), ("Account", "MB-O-41177"), ("Date of birth", D(1948, 2, 26)), ("Statement date", D(2026, 11, 24)), ("Date of care", D(2026, 10, ct)), ("Insurance", "Medicare Parts A and B")]),
            ("table", "items", [[S(2026, 10, ct), "74177", "CT of belly and pelvis with dye", "1", m(2480)]]),
            ("kv", [("Total charges", usd(2480)), ("Medicare payment and price reduction", usd(-2408.71)), ("Your balance", usd(71.29)), ("Due date", D(2026, 12, 24))])),
        doc("hospital_bill_2", org, sub, "Inpatient statement", "hospital",
            ("kv2", [("Patient", name), ("Account", "MB-I-41206"), ("Date of birth", D(1948, 2, 26)), ("Statement date", D(2026, 11, 24)), ("Admission date", D(2026, 10, 14)), ("Discharge date", D(2026, 10, 17)), ("Insurance", "Medicare Parts A and B"), ("Hospital type", "Acute care, inpatient payment system")]),
            ("table", "items", [[S(2026, 10, 14), "-", "Room and nursing care, per day", "3", m(6450)], [S(2026, 10, 14), "-", "Medicines", "1", m(1130)], [S(2026, 10, 14), "-", "Laboratory", "1", m(860)]]),
            ("kv", [("Total charges", usd(8440)), ("Medicare payment and price reduction", usd(-8440)), ("Your balance", usd(0))])),
        doc("medicare_notice", "Medicare Summary Notice", "Part B (medical insurance)   Fictional sample notice   555-0100", "Your outpatient claims for Part B", "medicare",
            ("kv", [("Beneficiary", name), ("Notice date", D(2026, 11, 20)), ("Facility", org), ("Part B deductible for 2026", "Met before this claim")]),
            ("table", "medicare", [[S(2026, 10, ct), "CT of belly and pelvis (74177)", m(2480), m(356.43), m(285.14), m(71.29)]]),
            ("kv", [("Total you may be billed", usd(71.29)), ("Other insurance", "None")])),
        doc("medicare_notice_2", "Medicare Summary Notice", "Part A (hospital insurance)   Fictional sample notice   555-0100", "Your inpatient claims for Part A", "medicare",
            ("kv", [("Beneficiary", name), ("Notice date", D(2026, 11, 20)), ("Facility", org), ("Inpatient stay from", D(2026, 10, 14)), ("Inpatient stay to", D(2026, 10, 17)), ("Benefit period began", D(2026, 8, 20)), ("Last discharge before this stay", D(2026, 8, 24)), ("Part A deductible for this benefit period", "Met during the August stay"), ("Claim approved", "Yes"), ("Total you may be billed", usd(0))])),
    ]
    return {"title": "Scan and hospital stay under Medicare", "today": "2026-12-04", "docs": docs,
            "note": "I have Medicare and no other insurance. I had a scan at the hospital and was admitted there a few days later. I got two bills and two notices.",
            "deciding": ["hospital_bill.date_of_care", "hospital_bill.items.1.date", "medicare_notice.medicare.1.date"], "follows": [],
            "finding": {"what": "The hospital billed a test separately that it did within 3 days before the inpatient admission. Medicare counts that test as part of the inpatient stay.",
                        "amount": 71.29, "kinds": ["not_owed", "refund_due", "can_dispute"],
                        "must_cite": [["hospital_bill.date_of_care", "hospital_bill.items.1.date", "medicare_notice.medicare.1.date"], ["hospital_bill_2.admission_date", "medicare_notice_2.inpatient_stay_from", "hospital_bill_2.items.1.date"]],
                        "math": "October 14 - October 11 = 3 days, inside the window. The Part A deductible is already met, so the patient owes nothing extra."},
            "owes": 0.00 if err else 71.29}


PAIRS = {"V01": v01, "V02": v02, "V03": v03, "V04": v04, "V05": v05, "V06": v06, "V07": v07, "V08": v08, "V09": v09, "V10": v10}


def all_cases():
    """[(case_id, pair, is_error, case)] in case id order."""
    out = []
    for i, (p, f) in enumerate(PAIRS.items()):
        for j, err in enumerate((True, False)):
            out.append(("FB4-%03d" % ORDER[2 * i + j], p, err, f(err)))
    return sorted(out, key=lambda c: c[0])
