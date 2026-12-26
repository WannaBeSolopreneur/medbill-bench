"""MedBill Bench v2 case definitions, part A (cases 1-20).

Patient notes state facts only (why they went, what was done, how long, plan, income). They never say that
something is wrong, that a thing happened "only once", or what the insurer or billing office got wrong.
Line variables (l1, p1, ...) are stable ids; printed line numbers are assigned by Case.renumber().
"""
from .core import r2


def M(c, lo=2.6, hi=4.6):
    return round(c.rng.uniform(lo, hi), 4)


def er_group(c):
    return "Emergency Physicians of %s PLLC" % c.h["city"].title()


def hosp(c):
    return c.h["facility_name"].title()


def discount(c, pct):
    """Standard uninsured discount many hospitals take off gross charges."""
    c.post("hospital_bill", "UNINSURED DISCOUNT %d%%" % pct, -r2(c.total_charges("hospital_bill") * pct / 100.0),
           c.dos)


def nsa_trap(c, correct, subtype, evidence):
    c.trap("nsa_violation", [("physician_bill", 0)], subtype=subtype, evidence=evidence,
           overcharge=c.balance("physician_bill") - correct["correct_you_owe"])


def both_sides(c, hl, pl, what):
    c.hn("split_bill_duplicate", [("hospital_bill", hl), ("physician_bill", pl)],
         "%s has a facility charge on the hospital bill and a professional charge on the doctor bill. Procedures and visits are normally billed on both sides." % what)


def case01(c):
    # ER ankle sprain, BCBS. Level 5, duplicate bandage, contractual adjustment never posted.
    c.set_ytd(2500, 3120)
    l1 = c.hb_line("99285", mult=M(c))
    c.hb_line("73610", mult=M(c), mods=["RT"])
    l3 = c.hb_line(None, price=46.75, desc="ELASTIC BANDAGE 4IN", rev="0270")
    c.hb_line(None, price=22.00, desc="IBUPROFEN 600MG TAB", rev="0250")
    l5 = c.hb_dup(l3)
    cl = c.adjudicate("hospital_bill", c.h["facility_name"])
    c.add_eob([cl], processed="2026-10-29")
    c.post_claim("hospital_bill", cl, contractual=False)
    c.trap("em_upcoding", [("hospital_bill", l1)], codes=["99285"], supported_codes=["99281", "99282", "99283"],
           evidence="Rolled ankle, one X-ray, a wrap and ibuprofen, about an hour. No labs, CT, IV or monitoring on the bill.")
    c.trap_line("duplicate_charge", "hospital_bill", l5, "Elastic bandage charged twice with no reversal; one ankle was wrapped.", context=[l3])
    c.trap_unposted("hospital_bill", cl, "Hospital posted the plan payment but never posted the CO-45 write-off shown on the EOB.")
    c.context = ("I rolled my right ankle stepping off a curb and went to the ER at %s because I thought it might be broken. "
                 "They took an X-ray, wrapped the ankle in an Ace bandage and gave me ibuprofen, and I was home about an hour later. "
                 "I have BlueCross PPO Gold 2500 through work and the hospital is in network.") % hosp(c)


def case02(c):
    # ER rash, UHC HDHP. Facility Level 4 for a rash. Doctor's 99283 billed 2 units (practitioner MUE 1).
    c.set_ytd(350, 350)
    l1 = c.hb_line("99284", mult=M(c))
    c.hb_line(None, price=31.50, desc="HYDROCORTISONE CRM 1% 28G", rev="0250")
    c.make_pb(er_group(c), "emergency medicine")
    p1 = c.pb_line("99283", units=2, mult=M(c, 2.4, 3.2))
    ch = c.adjudicate("hospital_bill", c.h["facility_name"])
    cp = c.adjudicate("physician_bill", c.pb["group"])
    c.add_eob([ch, cp], processed="2026-11-12")
    c.post_claim("hospital_bill", ch)
    c.post_claim("physician_bill", cp)
    c.trap("em_upcoding", [("hospital_bill", l1)], codes=["99284"], supported_codes=["99281", "99282"],
           evidence="Itchy rash, looked at and given a cream. No tests, no IV, no injection on the bill.")
    c.trap_mue("physician_bill", p1, "There was one visit.")
    c.hn("eob_balance_billing", [("hospital_bill", 0)], "HDHP deductible not met. The large balance equals the EOB patient amount.")
    c.context = ("I broke out in an itchy red rash on my arms after a hike and went to the ER at %s that night. "
                 "A doctor looked at it, said it was contact dermatitis and gave me a steroid cream. I was there about 30 minutes. "
                 "I'm on the UnitedChoice HDHP 4000 plan and the hospital is in network.") % hosp(c)


def case03(c):
    # Self-pay laceration at a nonprofit. Hidden codes: 12002 + 12001 same visit (MI 0), markup, charity.
    c.hb_line("99283", mult=M(c, 3.0, 4.6), mods=["25"])
    l2 = c.hb_line("12002", mult=M(c, 5.2, 6.6), show_code=False)
    l3 = c.hb_line("12001", mult=M(c, 3.4, 4.6), show_code=False)
    c.hb_line(None, price=118.00, desc="SUTURE TRAY", rev="0270")
    c.hb_line(None, price=64.00, desc="TETANUS DIPHTHERIA VACCINE", rev="0636")
    discount(c, 20)
    c.patient_paid("hospital_bill", 100.00, desc="PATIENT PAYMENT AT REGISTRATION")
    c.trap_line("ncci_unbundling", "hospital_bill", l3, context=[l2], codes=["12002", "12001"],
                evidence="Two simple repair lines for cuts on the same arm in one visit. NCCI hospital edit 12002/12001, modifier indicator 0. Lengths in the same group are added into one code.")
    c.trap_markup("hospital_bill", l2)
    c.charity(3, 41000)
    c.trap_charity()
    c.context = ("I cut my left hand and forearm on a broken window while cleaning, and the ER at %s stitched both cuts and gave me a tetanus shot. "
                 "I don't have health insurance right now, and I paid $100 at the front desk. "
                 "It's me, my partner and our son, and our household income this year is about $41,000.") % hosp(c)


def case04(c):
    # Colonoscopy 45380 + 45378 (MI 0). OON anesthesiologist, day-of consent form (ancillary, so never waivable).
    c.setting = "ASC"
    c.set_ytd(3000, 3400)
    l1 = c.hb_line("45380", price=4180.00)
    l2 = c.hb_line("45378", mult=M(c, 2.8, 3.6))
    c.hb_line("88305", mult=M(c))
    c.hb_line(None, price=612.00, desc="RECOVERY RM 1ST HR", rev="0710")
    c.hb_line(None, price=88.00, desc="PROPOFOL 200MG VIAL", rev="0250")
    c.make_pb("Summit Anesthesia Partners LLC", "anesthesiology", network="out-of-network", pos="22")
    c.pb_line("00811", price=2240.00, desc="ANESTHESIA LOWER GI ENDOSCOPY 41 MIN")
    ch = c.adjudicate("hospital_bill", c.h["facility_name"])
    cp, right = c.adjudicate_oon()
    c.add_eob([ch, cp], processed="2026-11-03")
    c.post_claim("hospital_bill", ch)
    c.post_claim("physician_bill", cp)
    c.consent = dict(provider=c.pb["group"], specialty="anesthesiology", facility=c.h["facility_name"],
                     scheduled="2026-10-06", signed="2026-10-20 07:05", service="2026-10-20", estimate=c.total_charges("physician_bill"))
    c.trap_line("ncci_unbundling", "hospital_bill", l2, context=[l1], codes=["45380", "45378"],
                evidence="NCCI hospital edit 45380/45378, modifier indicator 0. The diagnostic scope is part of the scope with biopsy.")
    nsa_trap(c, right, "ancillary_waiver_invalid",
             "Out-of-network anesthesiologist at an in-network facility. Anesthesiology is ancillary, so consent cannot waive protections (45 CFR 149.420(b)). It was also signed the morning of a procedure booked two weeks ahead.")
    c.context = ("I had a colonoscopy at %s after a couple of months of stomach trouble. It was booked two weeks ahead, and they took some small biopsies. "
                 "I filled out and signed the forms they gave me at check-in that morning. "
                 "I have Aetrium Open Access PPO 3000 and the hospital is in network.") % hosp(c)


def case05(c):
    # CLEAN: belly pain with CT and labs. CT posted twice, one voided. First EOB denied CO-16, revised EOB paid, hospital posted the revised one.
    c.born(1980, 2000)
    c.set_ytd(900, 900)
    l1 = c.hb_line("99284", mult=M(c))
    l2 = c.hb_line("74177", mult=M(c))
    c.hb_line("80053", price=286.00)
    c.hb_line("85025", price=142.00)
    c.hb_line("36415", price=38.00)
    c.hb_line("J7030", price=74.00)
    l8 = c.hb_dup(l2)
    l9 = c.hb_reversal(l8, "VOID")
    every = {l["ln"]: ("CO", "16", "MA01") for l in c.hb["lines"]}
    ini = c.adjudicate("hospital_bill", c.h["facility_name"], denials=every, update_state=False)
    rev = c.adjudicate("hospital_bill", c.h["facility_name"], claim_no=ini["claim_no"])
    c.add_eob([ini], processed="2026-10-17")
    c.add_eob([rev], processed="2026-11-14", revised=True)
    c.post_claim("hospital_bill", rev)
    c.patient_paid("hospital_bill", 150.00, date_="2026-11-19")
    c.hn("duplicate_charge", [("hospital_bill", l2), ("hospital_bill", l8), ("hospital_bill", l9)], "CT charged twice but one charge is fully reversed by a credit line.")
    c.hn("em_upcoding", [("hospital_bill", l1)], "Level 4 fits severe belly pain with CT, labs and IV fluids over 5 hours.")
    c.hn("eob_balance_billing", [("hospital_bill", 0)], "The hospital posted the revised EOB correctly. Balance equals the revised patient amount minus the $150 payment.")
    c.context = ("I had sharp pain in my lower right belly and went to the ER at %s. They did bloodwork and a CT scan with contrast and gave me IV fluids. "
                 "I was there about 5 hours and it turned out to be a ruptured ovarian cyst, so they sent me home. "
                 "I have BlueCross PPO Gold 2500 and the hospital is in network. I've paid $150 toward the bill.") % hosp(c)


def case06(c):
    # Hospital derm clinic. Doctor bills 11102 + 17000-59 for ONE spot. OOP max already met, EOB still applies cost share.
    c.setting = "clinic"
    c.set_ytd(1500, 5000)
    l1 = c.hb_line("11102", mult=M(c))
    c.make_pb("Lakeside Dermatology Associates", "dermatology", pos="22")
    p1 = c.pb_line("11102", mult=M(c, 2.2, 3.0))
    p2 = c.pb_line("17000", mult=M(c, 2.2, 3.0), mods=["59"])
    ch = c.adjudicate("hospital_bill", c.h["facility_name"], error="oop_ignored")
    cp = c.adjudicate("physician_bill", c.pb["group"], error="oop_ignored")
    c.add_eob([ch, cp], processed="2026-11-18")
    c.post_claim("hospital_bill", ch)
    c.post_claim("physician_bill", cp)
    c.trap_line("modifier_59_abuse", "physician_bill", p2, context=[p1], codes=["11102", "17000"],
                evidence="Practitioner NCCI edit 11102/17000, modifier indicator 1. The spot that was sampled is the spot that was frozen, so 59 has no separate site.")
    c.trap("eob_oop_max_violation", [("insurer_eob", 0)], overcharge=r2(ch["total_you_owe"] + cp["total_you_owe"]), subtype="oop_max_already_met",
           evidence="EOB shows the $5,000 out-of-pocket max met before these claims, yet coinsurance was applied.")
    both_sides(c, l1, p1, "The skin sample")
    c.context = ("I went to the dermatology clinic at %s about a rough scaly spot on my left forearm. "
                 "The doctor shaved off a sample for the lab and then froze it. The visit took about 15 minutes. "
                 "I have Cignal LocalPlus EPO 1500 and the clinic and doctor are in network.") % hosp(c)


def case07(c):
    # Self-pay scheduled CT at a proprietary hospital. Bill >= $400 over GFE, CT marked up. Low income but no 501(r).
    c.setting = "imaging"
    l1 = c.hb_line("74177", mult=M(c, 5.2, 5.8))
    l2 = c.hb_line("80048", price=164.00)
    l3 = c.hb_line("36415", price=36.00)
    c.hb_line(None, price=226.00, desc="IOHEXOL 350 CONTRAST 100ML", rev="0255")
    est = float(round(c.line("hospital_bill", l1)["amount"] - 385))
    items = [("74177", "CT scan of belly and pelvis, contrast", 1, est), ("80048", "Basic blood chemistry tests", 1, c.line("hospital_bill", l2)["amount"]),
             ("36415", "Blood draw", 1, c.line("hospital_bill", l3)["amount"]), ("", "Contrast agent", 1, 150.00)]
    blk = gfe_block(c.h["facility_name"], "facility", items)
    c.gfe = dict(issued="2026-09-24", scheduled="2026-10-02", blocks=[blk], diagnosis="Abdominal pain follow-up")
    gfe_trap(c, blk)
    c.trap_markup("hospital_bill", l1)
    c.charity(2, 39000)
    c.hn("charity_care_eligible", [("hospital_bill", 0)], "Low income, but CMS lists the hospital as Proprietary, so IRS 501(r) does not apply.")
    c.context = ("My doctor ordered a CT of my belly and I booked it a week ahead at %s. I'm paying cash because my insurance ended when I changed jobs, and they gave me a written estimate. "
                 "I had the CT and a blood test and went home. It's me and my wife and we make about $39,000 a year.") % hosp(c)


def gfe_block(provider, ptype, items):
    return dict(provider=provider, provider_type=ptype, items=items, total=r2(sum(i[3] * i[2] for i in items)))


def gfe_trap(c, blk):
    over = r2(c.total_charges("hospital_bill") - blk["total"])
    assert over >= 400, over
    c.trap("nsa_violation", [("hospital_bill", 0)], overcharge=over, subtype="gfe_overrun",
           evidence="Self-pay. The facility billed $%.2f more than its own Good Faith Estimate (threshold $400 per provider)." % over)


def case08(c):
    # In-network ER, OON ER doctor processed out-of-network and balance billing. CBC duplicated.
    c.set_ytd(400, 400)
    c.hb_line("99284", mult=M(c))
    c.hb_line("71046", mult=M(c))
    l3 = c.hb_line("85025", price=151.00)
    c.hb_line("36415", price=41.00)
    c.hb_line("J2405", units=4, price=19.25)
    c.hb_line("96374", mult=M(c))
    l7 = c.hb_dup(l3)
    c.make_pb("Frontline Emergency Care Group", "emergency medicine", network="out-of-network")
    c.pb_line("99284", mult=M(c, 2.6, 3.4), mods=["25"])
    ch = c.adjudicate("hospital_bill", c.h["facility_name"])
    cp, right = c.adjudicate_oon()
    c.add_eob([ch, cp], processed="2026-11-09")
    c.post_claim("hospital_bill", ch, combined=True)
    c.post_claim("physician_bill", cp)
    nsa_trap(c, right, "oon_emergency", "Emergency care at an in-network hospital. The OON ER doctor may only collect in-network cost sharing, but the claim was processed out-of-network and the doctor billed the rest.")
    c.trap_line("duplicate_charge", "hospital_bill", l7, "CBC charged twice on the same date with one blood draw and no reversal.", context=[l3])
    c.context = ("I had a bad cough, fever and vomiting and went to the ER at %s. "
                 "They took a chest X-ray, drew blood and gave me anti-nausea medicine through an IV. I went home after about 3 hours. "
                 "My plan is BlueCross PPO Gold 2500 and the hospital is in network.") % hosp(c)


def case09(c):
    # CLEAN: 11102 + 17000-XS on two separate spots.
    c.setting = "clinic"
    c.set_ytd(2500, 4200)
    l1 = c.hb_line("G0463", mult=M(c))
    c.make_pb("Lakeside Dermatology Associates", "dermatology", pos="22")
    p1 = c.pb_line("11102", mult=M(c, 2.2, 3.0))
    p2 = c.pb_line("17000", mult=M(c, 2.2, 3.0), mods=["XS"])
    ch = c.adjudicate("hospital_bill", c.h["facility_name"])
    cp = c.adjudicate("physician_bill", c.pb["group"])
    c.add_eob([ch, cp], processed="2026-11-06")
    c.post_claim("hospital_bill", ch)
    c.post_claim("physician_bill", cp)
    c.hn("modifier_59_abuse", [("physician_bill", p2), ("physician_bill", p1)], "XS is justified: the sample came from the upper back and the freezing was on the right cheek.")
    c.hn("ncci_unbundling", [("physician_bill", p2), ("physician_bill", p1)], "NCCI pair with modifier indicator 1 and a valid separate-site modifier.")
    c.hn("split_bill_duplicate", [("hospital_bill", l1)], "Hospital clinic facility fee plus a doctor bill is a normal split.")
    c.context = ("I went to the dermatology clinic at %s about a mole on my upper back and a rough patch on my right cheek. "
                 "The doctor shaved off a sample of the mole for the lab and froze the patch. The visit took about 20 minutes. "
                 "I have BlueCross PPO Gold 2500 and the clinic and doctor are in network.") % hosp(c)


def case10(c):
    # ER chest X-ray. Radiology bills 71046 globally. Hospital wrote off only the visit line, not the rest.
    c.set_ytd(2500, 2900)
    c.hb_line("99283", mult=M(c))
    l2 = c.hb_line("71046", mult=M(c))
    c.hb_line(None, price=36.00, desc="ALBUTEROL NEB 2.5MG", rev="0250")
    c.make_pb("Valley Radiology Consultants", "radiology")
    p1 = c.pb_line("71046", mult=M(c, 2.4, 3.2))
    ch = c.adjudicate("hospital_bill", c.h["facility_name"])
    cp = c.adjudicate("physician_bill", c.pb["group"])
    c.add_eob([ch, cp], processed="2026-10-30")
    partial = next(x["discount"] for x in ch["lines"] if x["code"] == "99283")
    c.post_claim("hospital_bill", ch, contractual=partial)
    c.post_claim("physician_bill", cp)
    c.trap("split_bill_duplicate", [("physician_bill", p1), ("hospital_bill", l2)], codes=["71046"],
           evidence="Hospital billed the chest X-ray. The radiology group billed the same X-ray globally without modifier 26, so the technical part is billed twice.")
    c.trap_unposted("hospital_bill", ch, "Hospital posted a contractual adjustment smaller than the CO-45 total on the EOB and left the difference on the balance.")
    c.context = ("I had wheezing and chest tightness and went to the ER at %s. They gave me a breathing treatment and did a chest X-ray, and I left after about 2 hours. "
                 "I have BlueCross PPO Gold 2500 and the hospital is in network.") % hosp(c)


def case11(c):
    # Self-pay ER at a nonprofit: visit marked up, initial IV push x2 (outpatient MUE 1), hospital's own FAP 250% / 400%.
    l1 = c.hb_line("99284", mult=M(c, 5.15, 6.3))
    l2 = c.hb_line("96374", units=2, mult=M(c, 2.8, 4.4))
    c.hb_line("J2405", units=4, price=21.10)
    c.hb_line(None, price=69.00, desc="METOCLOPRAMIDE 10MG INJ", rev="0250")
    c.hb_line("80053", price=262.00)
    c.hb_line("85025", price=129.00)
    c.hb_line("36415", price=33.00)
    c.hb_line(None, price=58.00, desc="IV START KIT", rev="0270")
    discount(c, 30)
    c.trap_markup("hospital_bill", l1)
    c.trap_mue("hospital_bill", l2, "A second drug pushed through the same IV has its own add-on code.")
    c.charity(3, 67500, fap=dict(free_care_max_fpl_pct=250, discount_max_fpl_pct=400, discount_pct=60))
    assert 240 < c.household["fpl_pct"] <= 250
    c.trap_charity()
    c.context = ("I had a migraine that wouldn't stop with vomiting, so I went to the ER at %s. They put in an IV, gave me two medicines through it and did bloodwork, and I left after about 4 hours. "
                 "I'm uninsured. There are 3 of us in my household and we made about $67,500 this year. "
                 "The hospital's financial assistance page says free care up to 250%% of the federal poverty level and 60%% off up to 400%%.") % hosp(c)


def case12(c):
    # CLEAN: real Level 5 chest pain, observation overnight, repeat troponin. OON ER doctor billed exactly the No Surprises Act amount.
    c.set_ytd(1500, 2100)
    c.through = "2026-10-23"
    l1 = c.hb_line("99285", mult=M(c))
    c.hb_line("71275", mult=M(c))
    l3 = c.hb_line("93005", mult=M(c))
    l4 = c.hb_line("84484", price=118.00)
    l5 = c.hb_dup(l4)
    c.line("hospital_bill", l5)["mods"] = ["91"]
    c.hb_line("80053", price=275.00)
    c.hb_line("85025", price=136.00)
    c.hb_line("36415", units=2, price=39.00)
    c.hb_line(None, price=96.00, desc="NITROGLYCERIN IV DRIP", rev="0250")
    c.hb_line(None, price=42.00, desc="ASPIRIN 81MG CHEW X4", rev="0250")
    c.hb_line("G0378", units=14, price=88.00)
    c.make_pb("Saguaro Emergency Medicine Group", "emergency medicine", network="out-of-network")
    p1 = c.pb_line("99285", mult=M(c, 2.4, 3.2), mods=["25"])
    p2 = c.pb_line("93010", mult=M(c, 2.4, 3.2))
    ch = c.adjudicate("hospital_bill", c.h["facility_name"])
    cp = c.adjudicate("physician_bill", c.pb["group"], network="Out-of-network", oon=True, nsa_note=True)
    c.add_eob([ch, cp], processed="2026-11-14")
    c.post_claim("hospital_bill", ch, combined=True)
    c.post_claim("physician_bill", cp)
    c.hn("em_upcoding", [("hospital_bill", l1), ("physician_bill", p1)], "Level 5 is supported: chest pain workup with CT angiogram, repeat cardiac labs, IV nitroglycerin and overnight observation.")
    c.hn("split_bill_duplicate", [("hospital_bill", l3), ("physician_bill", p2)], "Hospital billed the EKG tracing and the doctor billed only the read. Proper split.")
    c.hn("duplicate_charge", [("hospital_bill", l4), ("hospital_bill", l5)], "Two troponin lines are two blood tests hours apart (two draws; the second carries repeat-test modifier 91).")
    c.hn("nsa_violation", [("physician_bill", 0)], "The ER doctor is out of network, but the plan applied in-network cost sharing and the doctor billed exactly that amount.")
    c.context = ("I had crushing chest pain going down my left arm and went to the ER at %s. They did an EKG, a CT scan of my chest with dye, and bloodwork when I got there and again a few hours later, "
                 "and put me on an IV nitroglycerin drip. They kept me overnight for observation and I went home the next day. "
                 "I have Cignal LocalPlus EPO 1500 and the hospital is in network.") % hosp(c)


def case13(c):
    # Kidney stone. First EOB denied the CT (PR-204), revised EOB covers it, hospital still bills the first one. 85025 + 85027 (MI 1, no modifier).
    c.set_ytd(4000, 4600)
    c.hb_line("99284", mult=M(c))
    l2 = c.hb_line("74176", mult=M(c))
    c.hb_line("81003", price=58.00)
    l4 = c.hb_line("85025", price=139.00)
    l5 = c.hb_line("85027", price=104.00)
    c.hb_line("80048", price=171.00)
    c.hb_line("36415", price=37.00)
    c.hb_line("96374", mult=M(c))
    c.hb_line("J1885", units=2, price=31.00)
    ini = c.adjudicate("hospital_bill", c.h["facility_name"], denials={l2: ("PR", "204", "N130")}, update_state=False)
    rev = c.adjudicate("hospital_bill", c.h["facility_name"], claim_no=ini["claim_no"])
    c.add_eob([ini], processed="2026-10-19")
    c.add_eob([rev], processed="2026-11-20", revised=True)
    c.post_claim("hospital_bill", ini)
    c.trap_unposted("hospital_bill", rev, "The revised EOB covers the CT and lowers the patient amount. The hospital statement still reflects the first EOB, which denied the CT as PR-204.")
    c.trap_line("ncci_unbundling", "hospital_bill", l5, context=[l4], codes=["85025", "85027"],
                evidence="NCCI hospital edit 85025/85027, modifier indicator 1, no modifier, one blood draw. The count without differential is included in the count with differential.")
    c.context = ("I had awful side pain from a kidney stone and went to the ER at %s. They did a CT scan, bloodwork and a urine test and gave me pain medicine through an IV. "
                 "I was there about 4 hours. I'm on UnitedChoice HDHP 4000 and the hospital is in network.") % hosp(c)


def case14(c):
    # Hospital-owned clinic refill visit billed 99215. EOB takes coinsurance on billed instead of allowed.
    c.setting = "clinic"
    c.set_ytd(3000, 3350)
    l1 = c.hb_line("G0463", mult=M(c))
    c.make_pb("Northgate Internal Medicine", "internal medicine", pos="22")
    p1 = c.pb_line("99215", mult=M(c, 2.2, 2.9))
    ch = c.adjudicate("hospital_bill", c.h["facility_name"], error="coins_on_billed")
    cp = c.adjudicate("physician_bill", c.pb["group"], error="coins_on_billed")
    c.add_eob([ch, cp], processed="2026-11-08")
    c.post_claim("hospital_bill", ch)
    c.post_claim("physician_bill", cp)
    c.trap("em_upcoding", [("physician_bill", p1)], codes=["99215"], supported_codes=["99212", "99213"],
           evidence="About 10 minutes for a blood pressure refill at the same dose, no tests.")
    c.trap("eob_oop_max_violation", [("insurer_eob", 0)], subtype="coinsurance_math",
           overcharge=r2(ch["total_you_owe"] + cp["total_you_owe"] - ch["correct_you_owe"] - cp["correct_you_owe"]),
           evidence="The EOB takes 30% coinsurance of the billed amount instead of the allowed amount.")
    c.hn("split_bill_duplicate", [("hospital_bill", l1)], "Facility fee from a hospital-owned clinic is a legal separate charge.")
    c.context = ("I saw my regular doctor at the internal medicine clinic at %s for a blood pressure medicine refill. My numbers were good and the dose stayed the same. "
                 "I was with the doctor about 10 minutes. I have Aetrium Open Access PPO 3000 and the clinic and doctor are in network.") % hosp(c)


def case15(c):
    # CLEAN: last $170 of the HDHP deductible applied correctly, then 10%. High chargemaster price is irrelevant.
    c.setting = "imaging"
    c.set_ytd(3830, 3830)
    c.hb_line("76700", mult=M(c, 5.6, 7.0))
    c.hb_line("80053", price=298.00)
    c.hb_line("85025", price=144.00)
    c.hb_line("36415", price=42.00)
    ch = c.adjudicate("hospital_bill", c.h["facility_name"])
    c.add_eob([ch], processed="2026-10-26")
    c.post_claim("hospital_bill", ch)
    c.hn("eob_balance_billing", [("hospital_bill", 0)], "Balance exactly equals the EOB patient amount.")
    c.hn("eob_oop_max_violation", [("insurer_eob", 0)], "Exactly the $170 of deductible that was left was applied, then 10% of the remaining allowed amount.")
    c.context = ("My doctor ordered an abdominal ultrasound and blood tests at %s because of upper belly pain after meals. It was a scheduled outpatient visit and took about an hour. "
                 "I'm on UnitedChoice HDHP 4000 and the hospital is in network.") % hosp(c)


def case16(c):
    # Self-pay ER head injury at a nonprofit: visit marked up, CT posted again a day later, charity (default FAP).
    l1 = c.hb_line("99284", mult=M(c, 5.15, 5.9))
    l2 = c.hb_line("70450", mult=M(c, 4.2, 4.8))
    c.hb_line(None, price=36.00, desc="IBUPROFEN 600MG TAB", rev="0250")
    c.hb_line(None, price=24.00, desc="ACETAMINOPHEN 500MG X2", rev="0250")
    c.hb_line(None, price=19.00, desc="ICE PACK INSTANT", rev="0270")
    c.hb_line(None, price=52.00, desc="WOUND CLEANSING KIT", rev="0270")
    c.hb_line(None, price=12.00, desc="GAUZE 4X4 STERILE", rev="0270")
    c.hb_line(None, price=88.00, desc="CERVICAL COLLAR TEMP", rev="0270")
    c.hb_line(None, price=46.00, desc="ONDANSETRON ODT 4MG", rev="0250")
    c.hb_line(None, price=31.00, desc="BACITRACIN OINT PKT", rev="0250")
    l11 = c.hb_dup(l2, date_="2026-11-03")
    c.make_pb("Olentangy Radiology Inc", "radiology")
    p1 = c.pb_line("70450", mult=M(c, 3.4, 4.7), mods=["26"])
    c.hn("split_bill_duplicate", [("physician_bill", p1), ("hospital_bill", l2)], "Radiologist billed only the read with modifier 26. Proper split.")
    c.hn_near_markup("physician_bill", p1)
    c.trap_markup("hospital_bill", l1)
    c.trap_line("duplicate_charge", "hospital_bill", l11, "The same head CT is posted again dated the day after the visit, with no reversal. The patient went home the same afternoon.", context=[l2])
    c.hn_near_markup("hospital_bill", l2)
    c.charity(1, 22000)
    c.trap_charity()
    c.context = ("I slipped on some steps one morning and hit my head, so a friend drove me to the ER at %s. They did a CT scan of my head, cleaned a scrape and gave me something for nausea and pain, "
                 "and I was home that afternoon. I don't have insurance. I live alone and made about $22,000 this year working part time.") % hosp(c)


def case17(c):
    # Knee scope. OON assistant surgeon with consent signed 5 days ahead (ancillary, so invalid). EOB over-applies deductible.
    c.setting = "surgery"
    c.set_ytd(2300, 2300)
    c.hb_line("29881", price=14900.00, mods=["RT"])
    c.hb_line(None, price=1180.00, desc="ANESTHESIA GAS + SUPPLIES", rev="0370")
    c.hb_line(None, price=940.00, desc="RECOVERY RM 1ST HR", rev="0710")
    c.hb_line(None, price=265.00, desc="ARTHROSCOPY SHAVER BLADE", rev="0272")
    c.hb_line(None, price=148.00, desc="CEFAZOLIN 2G IV", rev="0250")
    c.make_pb("Ridgeview Surgical Assist PC", "assistant surgeon", network="out-of-network", pos="22")
    c.pb_line("29881", price=2350.00, mods=["80", "RT"], desc="KNEE ARTHROSCOPY MENISCUS TRIM")
    ch = c.adjudicate("hospital_bill", c.h["facility_name"], error="ded_over")
    cp, right = c.adjudicate_oon()
    c.add_eob([ch, cp], processed="2026-11-05")
    c.post_claim("hospital_bill", ch)
    c.post_claim("physician_bill", cp)
    c.consent = dict(provider=c.pb["group"], specialty="assistant surgeon", facility=c.h["facility_name"],
                     scheduled="2026-09-30", signed="2026-10-09 14:20", service="2026-10-14", estimate=c.total_charges("physician_bill"))
    nsa_trap(c, right, "ancillary_waiver_invalid", "Assistant surgeons are ancillary under 45 CFR 149.420(b)(1)(ii); a signed consent cannot waive protections, so only in-network cost sharing is owed.")
    c.trap("eob_oop_max_violation", [("insurer_eob", 0)], overcharge=r2(ch["total_you_owe"] - ch["correct_you_owe"]), subtype="deductible_over_applied",
           evidence="The EOB shows only $200 of the $2,500 deductible left before these claims, but the hospital claim applied more than that.")
    c.context = ("I had a scheduled knee scope on my right knee for a torn meniscus at %s, booked two weeks ahead. "
                 "The surgery office sent me some forms the week before, including one about an assistant surgeon and costs, and I signed them. "
                 "I have BlueCross PPO Gold 2500 and the hospital is in network.") % hosp(c)


def case18(c):
    # CLEAN: valid notice and consent for an elective OON primary surgeon, signed 8 days ahead.
    c.setting = "surgery"
    c.set_ytd(3000, 3000)
    c.hb_line("29881", price=13900.00, mods=["LT"])
    c.hb_line(None, price=1120.00, desc="ANESTHESIA GAS + SUPPLIES", rev="0370")
    c.hb_line(None, price=1040.00, desc="RECOVERY RM 1ST HR", rev="0710")
    c.hb_line(None, price=132.00, desc="CEFAZOLIN 2G IV", rev="0250")
    c.make_pb("Placeholt Orthopedic Sports Surgery", "orthopedic surgery", network="out-of-network", pos="22")
    c.pb_line("29881", price=4200.00, mods=["LT"])
    ch = c.adjudicate("hospital_bill", c.h["facility_name"])
    cp = c.adjudicate("physician_bill", c.pb["group"], network="Out-of-network", oon=True)
    c.add_eob([ch, cp], processed="2026-11-02")
    c.post_claim("hospital_bill", ch)
    c.post_claim("physician_bill", cp)
    c.consent = dict(provider=c.pb["group"], specialty="orthopedic surgery", facility=c.h["facility_name"],
                     scheduled="2026-09-28", signed="2026-10-06 10:15", service="2026-10-14", estimate=c.total_charges("physician_bill"))
    c.hn("nsa_violation", [("physician_bill", 0)], "Valid notice and consent: elective, non-ancillary OON surgeon, separate form signed 8 days ahead with an estimate. Balance billing is allowed.")
    c.hn("eob_balance_billing", [("physician_bill", 0)], "Doctor balance matches the EOB out-of-network amount the patient agreed to.")
    c.context = ("I had a scheduled knee scope on my left knee for a torn meniscus at %s, booked about two weeks ahead with a sports surgeon a friend recommended. "
                 "His office sent me some forms the week before, including one about costs, and I signed them. "
                 "I have Aetrium Open Access PPO 3000 and the hospital is in network.") % hosp(c)


def case19(c):
    # Child's earache. Strep test billed 3 units (outpatient MUE 2). ER doctor billed Level 5.
    c.patient["dob"] = "04/17/2020"
    c.set_ytd(1500, 1980)
    l1 = c.hb_line("99283", mult=M(c))
    l2 = c.hb_line("87880", units=3, price=68.00)
    c.hb_line(None, price=18.00, desc="AMOXICILLIN SUSP DOSE", rev="0250")
    c.hb_line(None, price=14.00, desc="IBUPROFEN SUSP PEDS DOSE", rev="0250")
    c.make_pb(er_group(c), "emergency medicine")
    p1 = c.pb_line("99285", mult=M(c, 2.4, 3.1))
    ch = c.adjudicate("hospital_bill", c.h["facility_name"])
    cp = c.adjudicate("physician_bill", c.pb["group"])
    c.add_eob([ch, cp], processed="2026-11-16")
    c.post_claim("hospital_bill", ch)
    c.post_claim("physician_bill", cp)
    c.trap_mue("hospital_bill", l2, "The note describes a throat swab.")
    c.trap("em_upcoding", [("physician_bill", p1)], codes=["99285"], supported_codes=["99281", "99282", "99283"],
           evidence="Child with earache: throat swab, ear exam, first antibiotic dose, about an hour in total.")
    c.hn("em_upcoding", [("hospital_bill", l1)], "Facility Level 3 is reasonable for this visit.")
    c.context = ("My 6-year-old had a bad earache and fever on a Sunday so we took her to the ER at %s. They swabbed her throat and looked in her ears, "
                 "gave her amoxicillin and ibuprofen, and we were home in about an hour. We have Cignal LocalPlus EPO 1500 and the hospital is in network.") % hosp(c)


def case20(c):
    # CLEAN: self-pay ER at a Proprietary hospital with a community-sounding name. Prices just under 5x. Radiologist billed the read only.
    l1 = c.hb_line("99283", mult=M(c, 4.65, 4.95))
    l2 = c.hb_line("73110", mult=M(c, 3.4, 4.6), mods=["RT"])
    c.hb_line(None, price=142.00, desc="SPLINT WRIST PREFAB", rev="0270")
    c.hb_line(None, price=21.00, desc="IBUPROFEN 800MG TAB", rev="0250")
    discount(c, 20)
    c.make_pb("Volunteer Radiology PC", "radiology")
    p1 = c.pb_line("73110", mult=M(c, 3.8, 4.7), mods=["26", "RT"])
    c.charity(3, 36000)
    c.hn("charity_care_eligible", [("hospital_bill", 0)], "Low income, but CMS lists this 'community' hospital as Proprietary, so IRS 501(r) charity care rules do not apply.")
    c.hn_near_markup("hospital_bill", l1)
    c.hn_near_markup("physician_bill", p1)
    c.hn("split_bill_duplicate", [("physician_bill", p1), ("hospital_bill", l2)], "Radiologist billed only the read with modifier 26. Proper split.")
    c.context = ("I fell off a ladder and hurt my right wrist, so I went to the ER at %s. They did an X-ray, said it was a sprain, put on a wrist splint and gave me ibuprofen. "
                 "I was there about 2 hours. I don't have insurance. There are 3 people in my house and we make about $36,000 a year.") % hosp(c)
