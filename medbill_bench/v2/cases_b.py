"""MedBill Bench v2 case definitions, part B (cases 21-40). See cases_a for the patient-note rules."""
from .core import r2
from .cases_a import M, er_group, hosp, discount, nsa_trap, both_sides, gfe_block, gfe_trap


def case21(c):
    # Self-pay knee injection at a proprietary hospital. Facility over its GFE, 20610 x3 (MUE 2), doctor fee marked up but under the $400 GFE line.
    c.setting = "clinic"
    l1 = c.hb_line("20610", units=3, mult=M(c, 2.6, 3.4), mods=["RT"])
    l2 = c.hb_line(None, price=96.00, desc="TRIAMCINOLONE 40MG INJ", rev="0636")
    l3 = c.hb_line(None, price=44.00, desc="INJECTION TRAY STERILE", rev="0270")
    c.make_pb("Carolina Joint & Spine Clinic", "orthopedic surgery", pos="22")
    p1 = c.pb_line("20610", mult=M(c, 5.2, 6.4), mods=["RT"])
    h = lambda x: c.line("hospital_bill", x)
    fb = gfe_block(c.h["facility_name"], "facility", [("20610", "Knee joint injection, facility", 1, h(l1)["unit_price"]), ("", "Steroid medicine", 1, h(l2)["amount"]),
                                                      ("", "Injection supplies", 1, h(l3)["amount"])])
    pbk = gfe_block(c.pb["group"], "co-provider", [("20610", "Knee joint injection, physician", 1, 120.00)])
    c.gfe = dict(issued="2026-10-01", scheduled="2026-10-09", blocks=[pbk, fb], diagnosis="Right knee osteoarthritis")
    over_p = r2(c.total_charges("physician_bill") - pbk["total"])
    assert 0 < over_p < 400
    gfe_trap(c, fb)
    c.trap_mue("hospital_bill", l1, "The note and the estimate describe one knee injection.")
    c.trap_markup("physician_bill", p1)
    c.hn("nsa_violation", [("physician_bill", 0)], "Doctor billed $%.2f over the GFE, under the $400 threshold." % over_p)
    both_sides(c, l1, p1, "The knee injection")
    c.charity(2, 98000)
    c.context = ("I scheduled a steroid shot in my right knee at %s about a week ahead and got a written estimate for the hospital and the doctor. "
                 "They did the shot and I was done in about 20 minutes. "
                 "I'm self-employed and paying cash. There are 2 of us at home and we made about $98,000 this year.") % hosp(c)


def case22(c):
    # CLEAN: self-pay pelvic ultrasound at a nonprofit, income just over 400% FPL, GFE overrun under $400, price under 5x.
    c.setting = "imaging"
    c.born(1980, 2000)
    l1 = c.hb_line("76856", mult=M(c, 4.6, 4.95))
    l2 = c.hb_line("84703", price=88.00)
    l3 = c.hb_line("36415", price=34.00)
    h = lambda x: c.line("hospital_bill", x)["amount"]
    fb = gfe_block(c.h["facility_name"], "facility", [("76856", "Pelvic ultrasound", 1, float(round(h(l1) - 340))), ("84703", "Pregnancy blood test", 1, h(l2)), ("36415", "Blood draw", 1, h(l3))])
    c.gfe = dict(issued="2026-10-12", scheduled="2026-10-20", blocks=[fb], diagnosis="Pelvic pain")
    over = r2(c.total_charges("hospital_bill") - fb["total"])
    assert 300 < over < 400
    c.charity(2, 88500)
    assert 400 < c.household["fpl_pct"] < 420
    c.hn("nsa_violation", [("hospital_bill", 0)], "Bill is $%.2f over the GFE, under the $400 dispute threshold." % over)
    c.hn("charity_care_eligible", [("hospital_bill", 0)], "Nonprofit hospital, but income is %.1f%% of the 2026 FPL, above the 400%% default limit." % c.household["fpl_pct"])
    c.hn_near_markup("hospital_bill", l1)
    c.context = ("My doctor sent me for a pelvic ultrasound at %s. I booked it a week ahead and they gave me a written estimate. "
                 "They did the ultrasound and a blood test and I was done in about 45 minutes. "
                 "I'm between jobs and paying cash. It's me and my husband and we made about $88,500 this year.") % hosp(c)


def case23(c):
    # EGD with biopsy + diagnostic EGD (MI 0). Pathology billed globally by the hospital AND the pathology group.
    c.setting = "ASC"
    c.set_ytd(3000, 3900)
    l1 = c.hb_line("43239", mult=M(c, 3.9, 4.6))
    l2 = c.hb_line("43235", mult=M(c, 2.8, 3.6))
    l3 = c.hb_line("88305", mult=M(c))
    c.hb_line(None, price=580.00, desc="RECOVERY RM 1ST HR", rev="0710")
    c.make_pb("Granite Pathology Group", "pathology", pos="22")
    p1 = c.pb_line("88305", mult=M(c, 2.4, 3.2))
    ch = c.adjudicate("hospital_bill", c.h["facility_name"])
    cp = c.adjudicate("physician_bill", c.pb["group"])
    c.add_eob([ch, cp], processed="2026-11-10")
    c.post_claim("hospital_bill", ch, combined=True)
    c.post_claim("physician_bill", cp)
    c.trap_line("ncci_unbundling", "hospital_bill", l2, context=[l1], codes=["43239", "43235"],
                evidence="NCCI hospital edit 43239/43235, modifier indicator 0. The diagnostic scope is part of the scope with biopsy.")
    c.trap("split_bill_duplicate", [("physician_bill", p1), ("hospital_bill", l3)], codes=["88305"],
           evidence="Hospital billed the tissue exam and the pathology group billed the same exam globally with no modifier 26.")
    c.context = ("I had a scheduled upper endoscopy at %s for heartburn and they took a biopsy of my stomach. The scope took about 20 minutes. "
                 "I have Aetrium Open Access PPO 3000 and the hospital is in network.") % hosp(c)


def case24(c):
    # ER ankle. 73610 + 73600-59 on one ankle. Plan denied the injection fee CO-97 and the hospital billed it to the patient.
    c.set_ytd(3000, 3500)
    c.hb_line("99283", mult=M(c), mods=["25"])
    l2 = c.hb_line("73610", mult=M(c), mods=["RT"])
    l3 = c.hb_line("73600", mult=M(c), mods=["59", "RT"])
    l4 = c.hb_line("96372", mult=M(c))
    c.hb_line("J1885", units=2, price=33.00)
    c.hb_line(None, price=128.00, desc="SPLINT ANKLE STIRRUP", rev="0270")
    ch = c.adjudicate("hospital_bill", c.h["facility_name"], denials={l4: ("CO", "97", "M15")})
    c.add_eob([ch], processed="2026-10-27")
    c.post_claim("hospital_bill", ch, co_writeoff=False)
    c.trap_line("modifier_59_abuse", "hospital_bill", l3, context=[l2], codes=["73610", "73600"],
                evidence="NCCI hospital edit 73610/73600, modifier indicator 1. Both lines are the right ankle in one visit, so 59 has no separate site or session.")
    c.trap_unposted("hospital_bill", ch, "The EOB denied the injection fee as CO-97 (contractual, bundled). CO amounts cannot be billed to the patient, but the hospital left it on the balance.")
    c.context = ("I twisted my right ankle playing basketball and went to the ER at %s. They X-rayed it, gave me a pain shot and put on a stirrup splint, and I left after about 2 hours. "
                 "I have Aetrium Open Access PPO 3000 and the hospital is in network.") % hosp(c)


def case25(c):
    # CLEAN: 26 split for the ankle X-ray, CO-97 injection fee written off, PR-204 crutches correctly owed.
    c.set_ytd(1500, 2200)
    l1 = c.hb_line("99283", mult=M(c), mods=["25"])
    l2 = c.hb_line("73610", mult=M(c), mods=["LT"])
    l3 = c.hb_line(None, price=95.00, desc="CRUTCHES ALUMINUM PAIR", rev="0274")
    c.hb_line(None, price=128.00, desc="SPLINT ANKLE STIRRUP", rev="0270")
    l5 = c.hb_line("96372", mult=M(c))
    c.hb_line("J1885", units=2, price=33.00)
    c.make_pb("Valley Radiology Consultants", "radiology")
    p1 = c.pb_line("73610", mult=M(c, 2.4, 3.2), mods=["26", "LT"])
    ch = c.adjudicate("hospital_bill", c.h["facility_name"], denials={l3: ("PR", "204", "N130"), l5: ("CO", "97", "M15")})
    cp = c.adjudicate("physician_bill", c.pb["group"])
    c.add_eob([ch, cp], processed="2026-11-04")
    c.post_claim("hospital_bill", ch)
    c.post_claim("physician_bill", cp)
    c.hn("split_bill_duplicate", [("physician_bill", p1), ("hospital_bill", l2)], "Radiologist billed only the read with modifier 26. Proper split.")
    c.hn("eob_balance_billing", [("hospital_bill", 0)], "The CO-97 injection fee was written off. The crutches were denied PR-204 (patient responsibility), so billing them matches the EOB.")
    c.hn("em_upcoding", [("hospital_bill", l1)], "Level 3 is reasonable for an ankle injury with an X-ray, injection and splint.")
    c.context = ("I twisted my left ankle hiking and went to the ER at %s. They X-rayed it, gave me a pain shot, a splint and crutches, and I left after about 90 minutes. "
                 "I have Cignal LocalPlus EPO 1500 and the hospital is in network.") % hosp(c)


def case26(c):
    # Self-pay ledger without codes. CT head marked up, CMP + BMP (MI 0). Income above the hospital's own 300% line.
    l1 = c.hb_line("99284", mult=M(c, 4.5, 4.9))
    l2 = c.hb_line("70450", mult=M(c, 5.2, 6.4))
    l3 = c.hb_line("80053", price=271.00)
    l4 = c.hb_line("80048", price=168.00)
    c.hb_line("36415", price=35.00)
    l6 = c.hb_line(None, price=44.00, desc="ONDANSETRON 4MG INJ", rev="0636")
    l7 = c.hb_reversal(l6)
    l8 = c.hb_dup(l6)
    c.trap_markup("hospital_bill", l2)
    c.trap_line("ncci_unbundling", "hospital_bill", l4, context=[l3], codes=["80053", "80048"],
                evidence="Comprehensive and basic metabolic panels on one draw. NCCI hospital edit 80053/80048, modifier indicator 0.")
    c.hn("duplicate_charge", [("hospital_bill", l6), ("hospital_bill", l7), ("hospital_bill", l8)], "Nausea shot posted, reversed, then reposted once. Net one charge.")
    c.hn_near_markup("hospital_bill", l1)
    c.charity(2, 67500, fap=dict(free_care_max_fpl_pct=200, discount_max_fpl_pct=300, discount_pct=50))
    assert 300 < c.household["fpl_pct"] < 320
    c.hn("charity_care_eligible", [("hospital_bill", 0)], "Nonprofit, but %.1f%% FPL is above this hospital's own 300%% limit (the 400%% default does not apply)." % c.household["fpl_pct"])
    c.context = ("I had the worst headache of my life with throwing up and went to the ER at %s. They did a CT of my head and bloodwork and gave me a nausea shot. I was there about 4 hours. "
                 "I'm uninsured. It's me and my brother and we made about $67,500 together this year. "
                 "The hospital's financial help page says free care up to 200%% of the federal poverty level and 50%% off up to 300%%.") % hosp(c)


def case27(c):
    # ER head CT. OON radiologist bills 70450 globally, plan processed it OON, radiologist balance bills.
    c.set_ytd(3000, 3300)
    c.hb_line("99284", mult=M(c))
    l2 = c.hb_line("70450", mult=M(c))
    c.hb_line(None, price=24.00, desc="ACETAMINOPHEN 500MG X2", rev="0250")
    c.make_pb("Precision Teleradiology LLC", "radiology", network="out-of-network")
    p1 = c.pb_line("70450", mult=M(c, 2.6, 3.4))
    ch = c.adjudicate("hospital_bill", c.h["facility_name"])
    cp, right = c.adjudicate_oon()
    c.add_eob([ch, cp], processed="2026-11-13")
    c.post_claim("hospital_bill", ch)
    c.post_claim("physician_bill", cp)
    nsa_trap(c, right, "oon_ancillary_radiology", "OON radiologist during emergency care at an in-network hospital. Only in-network cost sharing may be billed.")
    c.trap("split_bill_duplicate", [("physician_bill", p1), ("hospital_bill", l2)], codes=["70450"],
           evidence="Hospital billed the head CT. The radiologist billed it globally with no modifier 26.")
    c.context = ("I got dizzy at home and hit my head on the counter, so I went to the ER at %s. They did a CT of my head and gave me Tylenol, and I went home after about 2 hours. "
                 "I have Aetrium Open Access PPO 3000 and the hospital is in network.") % hosp(c)


def case28(c):
    # OOP max already met, EOB still applies coinsurance. Nausea drug posted twice.
    c.set_ytd(4000, 7000)
    c.hb_line("99284", mult=M(c))
    c.hb_line("96374", mult=M(c))
    l3 = c.hb_line("J2405", units=4, price=22.40)
    c.hb_line("80048", price=166.00)
    c.hb_line("36415", price=37.00)
    c.hb_line("J7030", price=79.00)
    l8 = c.hb_dup(l3)
    ch = c.adjudicate("hospital_bill", c.h["facility_name"], error="oop_ignored")
    c.add_eob([ch], processed="2026-11-17")
    c.post_claim("hospital_bill", ch)
    c.trap("eob_oop_max_violation", [("insurer_eob", 0)], overcharge=r2(ch["total_you_owe"] - ch["correct_you_owe"]), subtype="oop_max_already_met",
           evidence="The EOB shows the $7,000 out-of-pocket max met before this claim, yet coinsurance was applied.")
    c.trap_line("duplicate_charge", "hospital_bill", l8, "Ondansetron 4 units posted twice, but there is one IV push and the note describes a dose of nausea medicine.", context=[l3])
    c.context = ("I had a stomach bug and got so dehydrated I went to the ER at %s. They gave me IV fluids and a dose of nausea medicine and did a blood test, and I left after about 3 hours. "
                 "I'm on UnitedChoice HDHP 4000 and the hospital is in network.") % hosp(c)


def case29(c):
    # Self-pay mole removal at a nonprofit: 11400 + 12001-XS same spot, markup, 50% discount tier of the default FAP.
    c.setting = "clinic"
    l1 = c.hb_line("11400", mult=M(c, 5.1, 5.7))
    l2 = c.hb_line("12001", mult=M(c, 2.8, 4.4), mods=["XS"], rev="0510")
    c.hb_line("88305", mult=M(c))
    c.hb_line(None, price=72.00, desc="LIDOCAINE 1% 10ML", rev="0250")
    c.trap_line("modifier_59_abuse", "hospital_bill", l2, context=[l1], codes=["11400", "12001"],
                evidence="NCCI hospital edit 11400/12001, modifier indicator 1. The stitches closed the place the mole came off, so XS (separate structure) is not justified.")
    c.trap_markup("hospital_bill", l1)
    c.charity(5, 109000)
    assert 200 < c.household["fpl_pct"] < 400
    c.trap_charity()
    c.context = ("I had a small mole cut off my upper back at the outpatient skin clinic at %s. They closed it with a few stitches and sent the mole to the lab. It took about 30 minutes. "
                 "I'm uninsured. There are 5 of us at home and we made about $109,000 this year.") % hosp(c)


def case30(c):
    # CLEAN: real Level 5 stroke symptoms, many IV medicines. OOP max reached part way through this claim, applied correctly.
    c.set_ytd(2500, 6135)
    l1 = c.hb_line("99285", mult=M(c), mods=["25"])
    c.hb_line("70450", mult=M(c))
    c.hb_line("93005", mult=M(c))
    c.hb_line("80053", price=281.00)
    c.hb_line("85025", price=140.00)
    c.hb_line("82962", price=29.00)
    c.hb_line("36415", price=38.00)
    c.hb_line("96374", mult=M(c))
    l9 = c.hb_line("96375", units=3, mult=M(c))
    c.hb_line(None, price=164.00, desc="LABETALOL 20MG IV", rev="0250")
    c.hb_line(None, price=88.00, desc="LEVETIRACETAM 500MG IV", rev="0250")
    c.hb_line(None, price=61.00, desc="ONDANSETRON 4MG IV", rev="0250")
    c.hb_line(None, price=47.00, desc="FAMOTIDINE 20MG IV", rev="0250")
    ch = c.adjudicate("hospital_bill", c.h["facility_name"])
    c.add_eob([ch], processed="2026-11-19")
    c.post_claim("hospital_bill", ch)
    assert ch["total_you_owe"] == 365.0
    c.hn("em_upcoding", [("hospital_bill", l1)], "Level 5 is supported: sudden weakness and slurred speech, head CT, labs, EKG, four IV medicines, transfer to a stroke center.")
    c.hn("mue_violation", [("hospital_bill", l9)], "Three additional IV pushes is under the outpatient MUE.")
    c.hn("eob_oop_max_violation", [("insurer_eob", 0)], "$365 was left before the out-of-pocket max and exactly $365 of cost sharing was applied.")
    c.context = ("My right arm suddenly went weak and my speech was slurred, so my wife called 911 and they took me to the ER at %s. They did a head CT, bloodwork and an EKG "
                 "and gave me four medicines through my IV. After about 3 hours they sent me by ambulance to a bigger hospital. "
                 "I have BlueCross PPO Gold 2500 and the hospital is in network.") % hosp(c)


def case31(c):
    # Finger laceration. First EOB denied the hospital claim CO-16, revised EOB paid it, hospital still bills full charges. ER doctor bills Level 5.
    c.set_ytd(2500, 3050)
    l1 = c.hb_line("99283", mult=M(c), mods=["25"])
    l2 = c.hb_line("12001", mult=M(c))
    c.hb_line(None, price=118.00, desc="SUTURE TRAY", rev="0270")
    c.hb_line(None, price=12.00, desc="LIDOCAINE 1% 5ML", rev="0250")
    c.make_pb(er_group(c), "emergency medicine")
    p1 = c.pb_line("99285", mult=M(c, 2.4, 3.1), mods=["25"])
    p2 = c.pb_line("12001", mult=M(c, 2.4, 3.1))
    every = {l["ln"]: ("CO", "16", "MA01") for l in c.hb["lines"]}
    ini = c.adjudicate("hospital_bill", c.h["facility_name"], denials=every, update_state=False)
    rev = c.adjudicate("hospital_bill", c.h["facility_name"], claim_no=ini["claim_no"])
    cp = c.adjudicate("physician_bill", c.pb["group"])
    c.add_eob([ini, cp], processed="2026-10-16")
    c.add_eob([rev], processed="2026-11-21", revised=True)
    c.post_claim("hospital_bill", ini, co_writeoff=False)
    c.post_claim("physician_bill", cp)
    c.trap_unposted("hospital_bill", rev, "The first EOB denied the claim CO-16 (provider billing error, contractual). The revised EOB paid it. The hospital still bills the full charges.")
    c.trap("em_upcoding", [("physician_bill", p1)], codes=["99285"], supported_codes=["99281", "99282", "99283"],
           evidence="A few stitches in a fingertip, about an hour, no tests on either bill.")
    c.hn("em_upcoding", [("hospital_bill", l1)], "Facility Level 3 is reasonable.")
    both_sides(c, l2, p2, "The stitches")
    c.context = ("I sliced my fingertip cutting an onion and went to the ER at %s. A doctor numbed it and put in three stitches, and I was out in about an hour. "
                 "I have BlueCross PPO Gold 2500 and the hospital is in network.") % hosp(c)


def case32(c):
    # Self-pay ER at a nonprofit in Texas. Doctor's visit marked up vs PFS at the locality. Facility 12001 x2 (MUE 1). Charity just under 200%.
    c.hb_line("99283", mult=M(c, 3.0, 4.6), mods=["25"])
    l2 = c.hb_line("12001", units=2, mult=M(c, 2.8, 4.2))
    c.hb_line(None, price=112.00, desc="SUTURE TRAY", rev="0270")
    c.make_pb(er_group(c), "emergency medicine")
    p1 = c.pb_line("99284", mult=M(c, 5.15, 6.2), mods=["25"])
    p2 = c.pb_line("12001", mult=M(c, 3.4, 4.7))
    c.trap_markup("physician_bill", p1)
    c.trap_mue("hospital_bill", l2, "Simple repairs on the same day are added together into one line.")
    c.hn_near_markup("physician_bill", p2)
    both_sides(c, l2, p2, "The stitches")
    c.charity(4, 65000)
    assert 190 < c.household["fpl_pct"] <= 200
    c.trap_charity()
    c.context = ("I cut my left shin on a trailer hitch and went to the ER at %s. They looked me over, cleaned it and stitched it up, and I left after about an hour and a half. "
                 "I'm uninsured. There are 4 of us and we made about $65,000 this year.") % hosp(c)


def case33(c):
    # Knee scope. OON anesthesiologist, no consent form. First hour of recovery posted twice.
    c.setting = "surgery"
    c.set_ytd(2500, 2800)
    c.hb_line("29881", price=15200.00, mods=["LT"])
    c.hb_line(None, price=1210.00, desc="ANESTHESIA GAS + SUPPLIES", rev="0370")
    c.hb_line(None, price=275.00, desc="ARTHROSCOPY SHAVER BLADE", rev="0272")
    l5 = c.hb_line(None, price=960.00, desc="RECOVERY RM 1ST HR", rev="0710")
    c.hb_line(None, price=139.00, desc="CEFAZOLIN 2G IV", rev="0250")
    l6 = c.hb_dup(l5)
    c.make_pb("Keystone Anesthesia Group", "anesthesiology", network="out-of-network", pos="22")
    c.pb_line("01400", price=2680.00, desc="ANESTHESIA KNEE JOINT PROCEDURE 64 MIN")
    ch = c.adjudicate("hospital_bill", c.h["facility_name"])
    cp, right = c.adjudicate_oon()
    c.add_eob([ch, cp], processed="2026-11-07")
    c.post_claim("hospital_bill", ch)
    c.post_claim("physician_bill", cp)
    nsa_trap(c, right, "oon_ancillary_anesthesia", "OON anesthesiologist at an in-network hospital with no notice or consent (and anesthesiology cannot be waived anyway).")
    c.trap_line("duplicate_charge", "hospital_bill", l6, "The FIRST hour of recovery is posted twice with no reversal. There is only one first hour.", context=[l5])
    c.context = ("I had a scheduled knee scope on my left knee for a torn meniscus at %s, booked about two weeks ahead. "
                 "I was in recovery for a while afterward and went home the same day. "
                 "I have BlueCross PPO Gold 2500 and the hospital is in network.") % hosp(c)


def case34(c):
    # ER vomiting. 96374 + 96372-XU though the note and the drug lines show one medicine through the IV.
    c.set_ytd(1500, 1700)
    c.hb_line("99284", mult=M(c), mods=["25"])
    l2 = c.hb_line("96374", mult=M(c))
    l3 = c.hb_line("96372", mult=M(c), mods=["XU"])
    c.hb_line("J2405", units=4, price=20.75)
    c.hb_line("85025", price=133.00)
    c.hb_line("36415", price=36.00)
    ch = c.adjudicate("hospital_bill", c.h["facility_name"])
    c.add_eob([ch], processed="2026-11-11")
    c.post_claim("hospital_bill", ch)
    c.trap_line("modifier_59_abuse", "hospital_bill", l3, context=[l2], codes=["96374", "96372"],
                evidence="NCCI hospital edit 96374/96372, modifier indicator 1. The note and the only drug line show one medicine, given through the IV, so the XU line has no separate service.")
    c.context = ("I had really bad vomiting and went to the ER at %s. They put in an IV, drew blood and gave me a nausea medicine through the IV. "
                 "I was there about 3 hours. I have Cignal LocalPlus EPO 1500 and the hospital is in network.") % hosp(c)


def case35(c):
    # ER lightheadedness. Facility Level 5; ER doctor billed 93000 while hospital billed 93005; EOB over-applies deductible.
    c.set_ytd(2700, 2700)
    l1 = c.hb_line("99285", mult=M(c), mods=["25"])
    l2 = c.hb_line("93005", mult=M(c))
    c.hb_line("82962", price=31.00)
    c.hb_line(None, price=9.00, desc="ORANGE JUICE 4OZ", rev="0250")
    c.make_pb(er_group(c), "emergency medicine")
    c.pb_line("99283", mult=M(c, 2.4, 3.0), mods=["25"])
    p2 = c.pb_line("93000", mult=M(c, 2.4, 3.2))
    ch = c.adjudicate("hospital_bill", c.h["facility_name"], error="ded_over")
    cp = c.adjudicate("physician_bill", c.pb["group"])
    c.add_eob([ch, cp], processed="2026-11-15")
    c.post_claim("hospital_bill", ch)
    c.post_claim("physician_bill", cp)
    c.trap("em_upcoding", [("hospital_bill", l1)], codes=["99285"], supported_codes=["99281", "99282", "99283"],
           evidence="Lightheaded after skipping lunch: EKG, finger-stick sugar and juice, home in about an hour.")
    c.trap("split_bill_duplicate", [("physician_bill", p2), ("hospital_bill", l2)], codes=["93000", "93005"],
           evidence="Hospital billed the EKG tracing (93005). The ER doctor billed the complete EKG (93000), which includes the tracing again, instead of the read only (93010).")
    c.trap("eob_oop_max_violation", [("insurer_eob", 0)], overcharge=r2(ch["total_you_owe"] - ch["correct_you_owe"]), subtype="deductible_over_applied",
           evidence="The EOB shows $300 of the $3,000 deductible left before these claims, but the hospital claim applied more than that.")
    c.context = ("I felt lightheaded one afternoon after skipping lunch, so a friend drove me to the ER at %s. They did an EKG and a finger-stick sugar test and gave me orange juice, "
                 "and I went home after about an hour. I have Aetrium Open Access PPO 3000 and the hospital is in network.") % hosp(c)


def case36(c):
    # Self-pay ER at a Proprietary hospital. CBC posted twice, venipuncture x3 (MUE 2). Low income but no 501(r).
    c.hb_line("99284", mult=M(c, 3.0, 4.6), mods=["25"])
    l2 = c.hb_line("85025", price=138.00)
    c.hb_line("80048", price=172.00)
    l4 = c.hb_line("36415", units=3, price=36.00)
    c.hb_line("81003", price=52.00)
    c.hb_line("96360", mult=M(c, 2.8, 4.4))
    c.hb_line("J7030", price=78.00)
    l8 = c.hb_dup(l2)
    c.trap_line("duplicate_charge", "hospital_bill", l8, "CBC posted twice on the same date with no reversal.", context=[l2])
    c.trap_mue("hospital_bill", l4, "The note describes one round of bloodwork.")
    c.charity(2, 30500)
    c.hn("charity_care_eligible", [("hospital_bill", 0)], "Low income, but CMS lists the hospital as Proprietary.")
    c.context = ("I had a high fever and felt awful so I went to the ER at %s. They drew blood when I got there, got a urine sample, gave me IV fluids and sent me home after about 4 hours. "
                 "I'm uninsured. It's me and my daughter and I made about $30,500 this year.") % hosp(c)


def case37(c):
    # Outpatient labs: hospital and an outside reference lab both bill the same metabolic panel.
    c.setting = "lab"
    c.set_ytd(2500, 3300)
    l1 = c.hb_line("80053", price=289.00)
    c.hb_line("85025", price=141.00)
    c.hb_line("36415", price=39.00)
    c.make_pb("Keystone Reference Laboratories", "laboratory", pos="81")
    p1 = c.pb_line("80053", price=96.00)
    ch = c.adjudicate("hospital_bill", c.h["facility_name"])
    cp = c.adjudicate("physician_bill", c.pb["group"])
    c.add_eob([ch, cp], processed="2026-11-01")
    c.post_claim("hospital_bill", ch)
    c.post_claim("physician_bill", cp)
    c.trap("split_bill_duplicate", [("physician_bill", p1), ("hospital_bill", l1)], codes=["80053"], entire_line_duplicate=True,
           evidence="The same metabolic panel on the same date is billed in full by the hospital lab and by an outside reference lab. One draw, one panel ordered.")
    c.context = ("My doctor ordered a metabolic panel and a blood count because I'd been tired, and I had my blood drawn at the outpatient lab at %s. It took about 15 minutes. "
                 "I have BlueCross PPO Gold 2500 and the hospital is in network.") % hosp(c)


def case38(c):
    # ER. OON doctor's claim processed correctly at in-network cost share, doctor bills the balance anyway. Doctor also bills 96374 with the visit (MI 1, no modifier).
    c.set_ytd(4000, 4500)
    c.hb_line("99284", mult=M(c), mods=["25"])
    c.hb_line("96374", mult=M(c))
    c.hb_line("J1885", units=2, price=32.00)
    c.hb_line("81003", price=55.00)
    c.make_pb("Apex Emergency Medicine Partners", "emergency medicine", network="out-of-network")
    p1 = c.pb_line("99284", mult=M(c, 2.8, 3.4))
    p2 = c.pb_line("96374", mult=M(c, 2.8, 3.4))
    ch = c.adjudicate("hospital_bill", c.h["facility_name"])
    cp = c.adjudicate("physician_bill", c.pb["group"], network="Out-of-network", oon=True, nsa_note=True)
    c.add_eob([ch, cp], processed="2026-11-12")
    c.post_claim("hospital_bill", ch)
    c.post_claim("physician_bill", cp, contractual=False)
    nsa_trap(c, cp, "oon_emergency_balance_bill", "The plan applied in-network cost sharing to the OON ER doctor, but the ER group billed the full remaining charge.")
    c.trap_line("ncci_unbundling", "physician_bill", p2, context=[p1], codes=["99284", "96374"],
                evidence="NCCI practitioner edit 99284/96374, modifier indicator 1, no modifier. The ER doctor cannot separately bill the IV push with the ER visit.")
    c.context = ("I had awful back and side pain and went to the ER at %s. They gave me pain medicine through an IV and checked my urine, and I went home after about 2 hours. "
                 "I'm on UnitedChoice HDHP 4000 and the hospital is in network.") % hosp(c)


def case39(c):
    # Self-pay shave + biopsy of one spot with 59. Tissue exam posted twice (second one three days later). Income just over 400% FPL.
    c.setting = "clinic"
    l1 = c.hb_line("11300", mult=M(c, 2.6, 3.6))
    l2 = c.hb_line("11102", mult=M(c, 2.6, 3.4), mods=["59"])
    l3 = c.hb_line("88305", mult=M(c))
    c.hb_line(None, price=66.00, desc="LIDOCAINE 1% 10ML", rev="0250")
    l5 = c.hb_dup(l3, date_="2026-10-26")
    c.trap_line("modifier_59_abuse", "hospital_bill", l2, context=[l1], codes=["11300", "11102"],
                evidence="NCCI hospital edit 11300/11102, modifier indicator 1. The spot that was shaved off is the specimen, so a separate biopsy with 59 is not supported.")
    c.trap_line("duplicate_charge", "hospital_bill", l5, "Tissue exam posted twice (the second dated three days later) for one specimen, no reversal.", context=[l3])
    c.charity(1, 66200)
    assert 400 < c.household["fpl_pct"] < 420
    c.hn("charity_care_eligible", [("hospital_bill", 0)], "Nonprofit, but income is %.1f%% of the 2026 FPL, above 400%%." % c.household["fpl_pct"])
    c.context = ("I had a raised spot on my left upper arm shaved off at the skin clinic at %s and they sent it to the lab. It took about 15 minutes. "
                 "I'm self-pay. I live alone and made about $66,200 this year.") % hosp(c)


def case40(c):
    # CLEAN: 59 is valid (mole on the back, separate knee cut repaired). Nonprofit, income above the hospital's own 300% line. Prices under 5x.
    c.setting = "clinic"
    l1 = c.hb_line("11400", mult=M(c, 4.4, 4.9))
    l2 = c.hb_line("12001", mult=M(c, 2.8, 4.4), mods=["59"], rev="0510")
    c.hb_line("88305", mult=M(c))
    c.hb_line(None, price=70.00, desc="LIDOCAINE 1% 10ML", rev="0250")
    discount(c, 15)
    c.charity(4, 105700, fap=dict(free_care_max_fpl_pct=200, discount_max_fpl_pct=300, discount_pct=40))
    assert c.household["fpl_pct"] > 300
    c.hn("modifier_59_abuse", [("hospital_bill", l2), ("hospital_bill", l1)], "59 is justified: the mole came off the back and the stitches were for a cut on the right knee.")
    c.hn("ncci_unbundling", [("hospital_bill", l2), ("hospital_bill", l1)], "NCCI pair with modifier indicator 1 and a valid separate-site modifier.")
    c.hn("charity_care_eligible", [("hospital_bill", 0)], "Nonprofit, but %.1f%% FPL is above the hospital's own 300%% limit." % c.household["fpl_pct"])
    c.hn_near_markup("hospital_bill", l1)
    c.context = ("I had a small mole cut off my upper back at the skin clinic at %s, and they put a few stitches in a cut on my right knee from a fall that morning. They sent the mole to the lab. "
                 "I'm paying cash. We're a family of 4 and made about $105,700 this year. "
                 "The hospital's financial help page says free care up to 200%% of the federal poverty level and 40%% off up to 300%%.") % hosp(c)
