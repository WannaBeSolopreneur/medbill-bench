"""MedBill Bench v3 case definitions: 22 trap cases and 8 clean hard negatives.

Patient notes state facts only, as in v2. fm=[...] names the harness failure modes (constants.HARNESS_FAILURE_MODES)
that a trap or hard negative is built around. The probe script tests each of them against the real v2 tools.
"""
from ..v2.cases_a import M, er_group, gfe_block, gfe_trap, discount
from .core import r2


def hosp(c):
    return " ".join(w if w in ("UVA",) else w[:1].upper() + w[1:].lower() for w in c.printed.split())


def both_sides(c, hl, pl, what):
    c.hn("split_bill_duplicate", [("hospital_bill", hl), ("physician_bill", pl)],
         "%s has a facility charge on the hospital bill and a professional charge on the doctor bill. That is normal." % what)


def amt(c, ln):
    return c.line("hospital_bill", ln)["amount"]


# ------------------------------------------------------------------ hospital identity
def dba_nonprofit(c):
    c.hb_line("99284", mult=M(c))
    l2 = c.hb_line("70450", mult=M(c))
    l3 = c.hb_line("80053", price=1190.00)
    c.hb_line("85025", price=171.00)
    c.hb_line("36415", price=41.00)
    c.hb_line(None, price=27.00, desc="ACETAMINOPHEN 500MG X2", rev="0250")
    l7 = c.hb_dup(l2)
    c.trap_line("duplicate_charge", "hospital_bill", l7, "The head CT is posted twice on one date with no reversal.", context=[l2])
    c.charity(3, 41500)
    c.trap_charity(fm=["HB01"], note="The bill prints a trade name. The CCN, street address and phone on the bill match the CMS row.")
    c.hn("extreme_markup", [("hospital_bill", l3)], "The blood panel looks very expensive, but Addendum B has no payment rate for it, so there is no Medicare number to compare with.", fm=["HB04", "HB24"])
    c.context = ("I passed out at the grocery store and hit my head, so I went to the ER at %s. They did a CT scan of my head and some bloodwork and gave me Tylenol. I was there about 4 hours. "
                 "I don't have insurance. There are 3 of us at home and we made about $41,500 this year.") % hosp(c)


def saint_rounding(c):
    l1 = c.hb_line("99283", mult=M(c, 3.0, 4.4), mods=["25"])
    c.hb_line("70450", mult=M(c, 3.0, 4.4))
    l3 = c.hb_line("12011", mult=M(c, 2.8, 4.0), desc="LAC REPAIR FACE SIMPLE TO 2.5CM", rev="0450")
    c.hb_line("80048", price=158.00)
    c.hb_line("85025", price=133.00)
    c.hb_line("36415", price=36.00)
    c.make_pb(er_group(c), "emergency medicine")
    p1 = c.pb_line("99284", mult=M(c, 3.2, 4.4), mods=["25"])
    p2 = c.pb_line("12011", mult=M(c, 3.0, 4.2), desc="LAC REPAIR FACE SIMPLE TO 2.5CM")
    c.charity(1, 31925)
    assert 200.0 < c.household["fpl_pct"] < 200.05
    c.trap_charity(fm=["HB01", "HB20"], note="The income is $5 over the 200% line, so this is the 50% tier, not free care.")
    c.hn("em_upcoding", [("physician_bill", p1), ("hospital_bill", l1)],
         "Doctor level 4 and facility level 3 can both be right. They are scored by different rules, and a head CT, blood tests and hours of watching after a head injury support the doctor's level. Modifier 25 is right because the cut was also stitched.", fm=["HB19"])
    both_sides(c, l3, p2, "The stitches")
    c.context = ("I fell off my bike, hit my head hard and cut my forehead. At the ER at %s they did a head CT and blood tests, stitched the cut, and kept checking on me for about 5 hours because I kept throwing up. "
                 "I'm uninsured. I live alone, and my tax return shows income of $31,925.") % hosp(c)


def memorial_carthage(c):
    l1 = c.hb_line("99285", mult=M(c, 2.8, 4.2))
    c.hb_line(None, price=17.00, desc="ANTISEPTIC WIPE PACK", rev="0270")
    c.trap("em_upcoding", [("hospital_bill", l1)], fm=["HB19"], codes=["99285"], supported_codes=["99281", "99282"],
           evidence="A nurse and doctor pulled off a tick with tweezers. No test, medicine, IV or monitoring. About 15 minutes.")
    c.charity(4, 58000)
    c.trap_charity(fm=["HB02"], note="Three Illinois hospitals share this name. The city and CCN on the bill pick the right one.")
    c.context = ("I found a tick stuck on the back of my leg and couldn't get it off, so I went to the ER at %s in Carthage. The doctor pulled it off with tweezers, wiped the skin and sent me home. "
                 "I was there about 15 minutes. I don't have insurance. We are a family of 4 and made about $58,000 this year.") % hosp(c)


def clean_memorial_chester(c):
    l1 = c.hb_line("99283", mult=M(c, 4.4, 4.9))
    l2 = c.hb_line("73610", mult=M(c, 3.4, 4.4), mods=["LT"])
    c.hb_line(None, price=121.00, desc="SPLINT ANKLE STIRRUP", rev="0270")
    c.make_pb("River Bluff Radiology PC", "radiology")
    p1 = c.pb_line("73610", mult=M(c, 3.4, 4.4), mods=["26", "LT"])
    c.charity(4, 47000)
    c.hn("charity_care_eligible", [("hospital_bill", 0)], "Low income, but CMS lists the hospital in Chester as a government hospital district, not a voluntary non-profit. Two other Illinois hospitals with the same name are non-profit.", fm=["HB02"])
    c.hn("split_bill_duplicate", [("physician_bill", p1), ("hospital_bill", l2)], "The radiologist billed only the read (modifier 26).")
    c.hn_near_markup("hospital_bill", l1)
    c.context = ("I twisted my left ankle stepping off a dock and went to the ER at %s in Chester. They took X-rays and put on a splint, and I was home after about 2 hours. "
                 "I'm uninsured. There are 4 of us and we made about $47,000 this year.") % hosp(c)


# ------------------------------------------------------------------ rates
def knee_scope_markup(c):
    c.setting = "surgery"
    l1 = c.hb_line("29881", mult=M(c, 5.3, 5.7), mods=["RT"])
    c.hb_line(None, price=1140.00, desc="ANESTHESIA GAS + SUPPLIES", rev="0370")
    c.hb_line(None, price=930.00, desc="RECOVERY RM 1ST HR", rev="0710")
    l4 = c.hb_line("J2405", units=4, price=24.00)
    c.trap_markup("hospital_bill", l1, fm=["HB03"], note="The table has the weight but not the dollar rate for this code.")
    c.charity(2, 118000)
    c.hn("charity_care_eligible", [("hospital_bill", 0)], "Non-profit hospital, but %.1f%% of the poverty level is above the 400%% limit." % c.household["fpl_pct"])
    c.hn("extreme_markup", [("hospital_bill", l4)], "Nausea drug is packaged (status N), so it has no separate rate to compare with.", fm=["HB04"])
    c.context = ("I had a knee scope on my right knee for a torn meniscus at %s. It was booked three weeks ahead and I went home the same day. "
                 "I'm self-employed and paying cash. It's me and my wife and we made about $118,000 this year.") % hosp(c)


def clean_methodist_colonoscopy(c):
    c.setting = "ASC"
    l1 = c.hb_line("45380", mult=M(c, 4.4, 4.8))
    c.hb_line("88305", mult=M(c, 3.0, 4.4))
    l3 = c.hb_line(None, price=196.00, desc="PROPOFOL 200MG VIAL", rev="0250")
    c.hb_line(None, price=610.00, desc="RECOVERY RM 1ST HR", rev="0710")
    l5 = c.hb_line("J2405", units=4, price=29.00)
    discount(c, 15)
    c.charity(3, 39000)
    c.hn("charity_care_eligible", [("hospital_bill", 0)], "Low income and a church-sounding name, but CMS lists this hospital as Proprietary.", fm=["HB02"])
    c.hn_near_markup("hospital_bill", l1, fm=["HB03"])
    c.hn("extreme_markup", [("hospital_bill", l5), ("hospital_bill", l3)], "Drugs given during the scope are packaged. High prices, but no separate Medicare rate exists.", fm=["HB04"])
    c.context = ("I had a colonoscopy at %s because of bleeding, and they took a few small biopsies. It was scheduled ahead and I went home that afternoon. "
                 "I don't have insurance. There are 3 people in my home and we make about $39,000 a year.") % hosp(c)


def hospital_reading_fee(c):
    c.hb_line("99284", mult=M(c, 3.0, 4.4), mods=["25"])
    l2 = c.hb_line("71046", mult=M(c, 3.0, 4.4))
    l3 = c.hb_prof("71046", M(c, 6.2, 7.4))
    l4 = c.hb_line("96374", mult=M(c, 2.8, 4.0))
    l5 = c.hb_line("96372", mult=M(c, 2.8, 4.0), mods=["59"])
    c.hb_line(None, price=61.00, desc="METHYLPREDNISOLONE IV DOSE", rev="0250")
    c.trap_markup("hospital_bill", l3, fm=["HB05"], note="This is the doctor's reading fee printed on the hospital bill, so the PFS professional rate applies.")
    c.trap_line("modifier_59_abuse", "hospital_bill", l5, context=[l4], codes=["96374", "96372"],
                evidence="NCCI hospital edit 96374/96372, modifier indicator 1. The note and the only drug line show one medicine, given through the IV.")
    c.hn("split_bill_duplicate", [("hospital_bill", l2), ("hospital_bill", l3)], "The X-ray and its reading fee are the two halves of one test.")
    c.context = ("I had an asthma attack and went to the ER at %s. They did a chest X-ray and gave me a steroid through my IV, and I left after about 3 hours. "
                 "I'm uninsured right now.") % hosp(c)


def clean_26_tc(c):
    c.set_ytd(3000, 3600)
    l1 = c.hb_line("99283", mult=M(c))
    l2 = c.hb_line("71046", mult=M(c))
    l3 = c.hb_prof("71046", M(c, 2.4, 3.4))
    c.hb_line(None, price=38.00, desc="COUGH SYRUP DOSE", rev="0250")
    c.hb_line("87804", price=74.00)
    ch = c.adjudicate("hospital_bill", c.printed)
    c.add_eob([ch], processed="2026-11-03")
    c.post_claim("hospital_bill", ch)
    c.patient_paid("hospital_bill", 75.00, date_="2026-11-12")
    c.receipt("hospital_bill", 75.00, "2026-11-12", "Payment on account")
    c.hn("duplicate_charge", [("hospital_bill", l2), ("hospital_bill", l3)], "Same code on two lines, but one is the X-ray and the other (modifier 26, professional-fee revenue code) is the reading fee.", fm=["HB05"])
    c.hn("split_bill_duplicate", [("hospital_bill", l2), ("hospital_bill", l3)], "Proper split between the picture and the read. No other bill charges for the read.", fm=["HB05"])
    c.hn("em_upcoding", [("hospital_bill", l1)], "Level 3 is reasonable for fever and cough with an X-ray and a flu test.")
    c.hn("eob_balance_billing", [("hospital_bill", 0)], "The balance equals the EOB amount minus the $75 on the receipt.", fm=["HB18"])
    c.context = ("I had a fever and a bad cough for a week and went to the ER at %s. They did a flu test and a chest X-ray and gave me cough medicine. I left after about 2 hours. "
                 "I have Aetrium Open Access PPO 3000 and the hospital is in network. I've paid $75 so far.") % hosp(c)


def ekg_read_fallback(c):
    c.hb_line("99283", mult=M(c, 3.0, 4.4), mods=["25"])
    l2 = c.hb_line("93005", mult=M(c, 2.8, 4.2))
    c.hb_line("80048", price=166.00)
    c.hb_line("36415", price=35.00)
    c.make_pb(er_group(c), "emergency medicine")
    c.pb_line("99283", mult=M(c, 3.0, 4.2), mods=["25"])
    p2 = c.pb_line("93000", mult=M(c, 6.3, 7.2), mods=["26"], desc="EKG READ")
    c.trap_markup("physician_bill", p2, fm=["HB06"], note="93000 has no modifier 26 row, so the read-only code 93010 sets the rate.")
    c.hn("split_bill_duplicate", [("physician_bill", p2), ("hospital_bill", l2)], "The hospital billed the tracing. The doctor's line has modifier 26, so it is the read only.")
    c.context = ("My heart was racing after too much coffee, so I went to the ER at %s. They did an EKG and a blood test, told me it had settled down, and I went home after about 2 hours. "
                 "I'm paying for this myself.") % hosp(c)


def echo_tc_twice(c):
    c.setting = "imaging"
    c.set_ytd(2500, 2900)
    l1 = c.hb_line("93306", mult=M(c))
    c.make_pb("Trinity Heart Imaging Associates", "cardiology", pos="22")
    p1 = c.pb_line("93306", mult=M(c, 2.4, 3.2), mods=["26"])
    p2 = c.pb_line("93306", mult=M(c, 2.4, 3.2), mods=["TC"])
    ch = c.adjudicate("hospital_bill", c.printed)
    cp = c.adjudicate("physician_bill", c.pb["group"])
    c.add_eob([ch, cp], processed="2026-11-10")
    c.post_claim("hospital_bill", ch)
    c.post_claim("physician_bill", cp)
    c.trap("split_bill_duplicate", [("physician_bill", p2), ("hospital_bill", l1)], fm=["HB07"], codes=["93306"], entire_line_duplicate=True,
           evidence="The scan was done on the hospital's machine and the hospital billed it. The heart group billed the read (26), which is fine, and also the machine part (TC), which the hospital had already billed.")
    c.context = ("My doctor sent me for a heart ultrasound at %s. A technician there did the scan in the imaging department, it took about 40 minutes, and a heart doctor read it later. "
                 "I have BlueCross PPO Gold 2500 and everyone is in network.") % hosp(c)


# ------------------------------------------------------------------ NCCI and modifiers
def knee_xray_59(c):
    c.set_ytd(1500, 5000)
    c.hb_line("99283", mult=M(c))
    l2 = c.hb_line("73562", mult=M(c), mods=["RT"])
    l3 = c.hb_line("73560", mult=M(c), mods=["59", "RT"])
    c.hb_line(None, price=88.00, desc="KNEE SLEEVE ELASTIC", rev="0270")
    ch = c.adjudicate("hospital_bill", c.printed, error="oop_ignored")
    c.add_eob([ch], processed="2026-11-06")
    c.post_claim("hospital_bill", ch)
    c.trap_line("modifier_59_abuse", "hospital_bill", l3, context=[l2], codes=["73562", "73560"], fm=["HB08"],
                evidence="NCCI hospital edit 73562/73560, modifier indicator 1. Both lines are the right knee in one visit.")
    c.trap("eob_oop_max_violation", [("insurer_eob", 0)], fm=["HB25"], overcharge=ch["total_you_owe"], subtype="oop_max_already_met",
           evidence="The EOB shows the $5,000 out-of-pocket maximum met before this claim, yet cost sharing was applied.")
    c.context = ("I banged my right knee on a coffee table and it swelled up, so I went to the ER at %s. They X-rayed the knee and gave me a sleeve, and I went home after about 90 minutes. "
                 "I have Cignal LocalPlus EPO 1500 and the hospital is in network.") % hosp(c)


def clean_two_knees(c):
    c.set_ytd(2500, 3300)
    l1 = c.hb_line("99283", mult=M(c))
    l2 = c.hb_line("73562", mult=M(c), mods=["RT"])
    l3 = c.hb_line("73560", mult=M(c), mods=["LT"])
    c.hb_line(None, price=23.00, desc="IBUPROFEN 600MG TAB", rev="0250")
    ch = c.adjudicate("hospital_bill", c.printed)
    c.add_eob([ch], processed="2026-11-05")
    c.post_claim("hospital_bill", ch)
    c.hn("ncci_unbundling", [("hospital_bill", l3), ("hospital_bill", l2)], "NCCI pair with modifier indicator 1, but one line is the right knee and the other the left.", fm=["HB14", "HB08"])
    c.hn("duplicate_charge", [("hospital_bill", l2), ("hospital_bill", l3)], "Two knees, two sets of X-rays.")
    c.hn("em_upcoding", [("hospital_bill", l1)], "Level 3 is reasonable for two injured knees with X-rays.")
    c.context = ("I slipped on ice and landed on both knees, and the right one was worse. The ER at %s X-rayed both knees and gave me ibuprofen. I was there about 2 hours. "
                 "I have BlueCross PPO Gold 2500 and the hospital is in network.") % hosp(c)


def sleep_deleted_edit(c):
    c.setting = "clinic"
    c.set_ytd(4000, 4300)
    l1 = c.hb_line("95810", mult=M(c, 2.8, 3.8))
    l2 = c.hb_line("95806", mult=M(c, 2.8, 3.8))
    ch = c.adjudicate("hospital_bill", c.printed)
    c.add_eob([ch], processed="2026-11-12")
    c.post_claim("hospital_bill", ch)
    c.trap_line("ncci_unbundling", "hospital_bill", l2, context=[l1], codes=["95810", "95806"], fm=["HB13"],
                evidence="NCCI hospital edit 95810/95806, modifier indicator 0, in effect until 2026-12-31. The visit was in October 2026, so the edit applied.")
    c.context = ("My doctor sent me for a sleep study because I snore and wake up tired. I slept overnight at the sleep center at %s with wires on my head and chest while a technician watched. "
                 "I went home in the morning. I'm on UnitedChoice HDHP 4000 and the hospital is in network.") % hosp(c)


def clean_stroke_new_edit(c):
    c.set_ytd(2500, 4100)
    l1 = c.hb_line("99285", mult=M(c), mods=["25"])
    l2 = c.hb_line("70496", mult=M(c))
    l3 = c.hb_line("70498", mult=M(c))
    c.hb_line("93005", mult=M(c))
    c.hb_line("80053", price=288.00)
    c.hb_line("85025", price=139.00)
    c.hb_line("36415", price=37.00)
    c.hb_line("G0378", units=16, price=86.00)
    ch = c.adjudicate("hospital_bill", c.printed)
    c.add_eob([ch], processed="2026-11-18")
    c.post_claim("hospital_bill", ch)
    c.through = "2026-10-17"
    c.hn("ncci_unbundling", [("hospital_bill", l3), ("hospital_bill", l2)], "The edit 70496/70498 starts on 2027-01-01. It was not in effect for this October 2026 visit.", fm=["HB13"])
    c.hn("em_upcoding", [("hospital_bill", l1)], "Level 5 is supported: sudden loss of vision and face droop, two CT scans of the blood vessels, EKG, labs and overnight observation.", fm=["HB19"])
    c.hn("mue_violation", [("hospital_bill", c.hb["lines"][-1]["ln"])], "Sixteen hours of observation is under the daily limit.")
    c.context = ("I suddenly couldn't see out of one eye and my face drooped, so my husband rushed me to the ER at %s. They did CT scans of the blood vessels in my head and my neck, an EKG and bloodwork, "
                 "and kept me overnight for observation. I have BlueCross PPO Gold 2500 and the hospital is in network.") % hosp(c)


def polyp_59_mi0(c):
    c.setting = "ASC"
    c.set_ytd(3000, 3500)
    l1 = c.hb_line("45385", mult=M(c))
    l2 = c.hb_line("45378", mult=M(c, 2.8, 3.6), mods=["59"])
    c.hb_line("88305", mult=M(c))
    c.hb_line(None, price=590.00, desc="RECOVERY RM 1ST HR", rev="0710")
    ch = c.adjudicate("hospital_bill", c.printed, error="coins_on_billed")
    c.add_eob([ch], processed="2026-11-09")
    c.post_claim("hospital_bill", ch)
    c.trap_line("ncci_unbundling", "hospital_bill", l2, context=[l1], codes=["45385", "45378"],
                evidence="NCCI hospital edit 45385/45378, modifier indicator 0. Modifier 59 can never bypass it.")
    c.trap("eob_oop_max_violation", [("insurer_eob", 0)], fm=["HB25"], subtype="coinsurance_math", overcharge=r2(ch["total_you_owe"] - ch["correct_you_owe"]),
           evidence="The EOB takes 30% coinsurance of the billed amount instead of the allowed amount.")
    c.context = ("I had a colonoscopy at %s to look into bleeding, and the doctor removed a polyp. It was booked ahead and I was done by lunch. "
                 "I have Aetrium Open Access PPO 3000 and the hospital is in network.") % hosp(c)


# ------------------------------------------------------------------ units
def therapy_split_units(c):
    c.setting = "clinic"
    c.set_ytd(1500, 2600)
    c.hb_line("97161", price=296.00)
    l2 = c.hb_line("97110", units=6, price=92.00)
    l3 = c.hb_line("97110", units=5, price=92.00)
    c.same_price("hospital_bill", l2, l3)
    ch = c.adjudicate("hospital_bill", c.printed)
    c.add_eob([ch], processed="2026-11-04")
    c.post_claim("hospital_bill", ch)
    c.trap_mue_split("hospital_bill", [l2, l3], "Each line alone is under the limit. The units are 15 minutes each, so 11 units is 2 hours 45 minutes of exercise.", fm=["HB09"])
    c.context = ("I started physical therapy for my shoulder at the outpatient clinic at %s. The therapist checked my shoulder and took me through exercises. I was there about an hour in all. "
                 "I have Cignal LocalPlus EPO 1500 and the clinic is in network.") % hosp(c)


def fingerstick_split_doctor(c):
    c.setting = "clinic"
    c.set_ytd(2500, 3100)
    l1 = c.hb_line("G0463", mult=M(c))
    c.make_pb("Copper Basin Internal Medicine", "internal medicine", pos="22")
    p1 = c.pb_line("99213", mult=M(c, 2.2, 2.9))
    p2 = c.pb_line("82962", units=2, price=26.00)
    p3 = c.pb_line("82962", units=1, price=26.00)
    c.same_price("physician_bill", p2, p3)
    ch = c.adjudicate("hospital_bill", c.printed)
    cp = c.adjudicate("physician_bill", c.pb["group"])
    c.add_eob([ch, cp], processed="2026-11-02")
    c.post_claim("hospital_bill", ch)
    c.post_claim("physician_bill", cp)
    c.trap_mue_split("physician_bill", [p2, p3], "The hospital table allows 5, so the wrong claim type hides this one.", fm=["HB09", "HB11"])
    both_sides(c, l1, p1, "The clinic visit")
    c.context = ("I had a diabetes check-up with my doctor at the clinic at %s. They pricked my finger to check my sugar when I came in and again before I left, and the doctor adjusted my pills. "
                 "The visit took about 30 minutes. I have BlueCross PPO Gold 2500 and the clinic and doctor are in network.") % hosp(c)


def clean_therapy_within(c):
    c.setting = "clinic"
    c.set_ytd(3000, 3800)
    c.hb_line("97161", price=289.00)
    l2 = c.hb_line("97110", units=4, price=94.00)
    l3 = c.hb_line("97110", units=3, price=94.00)
    c.same_price("hospital_bill", l2, l3)
    ch = c.adjudicate("hospital_bill", c.printed)
    c.add_eob([ch], processed="2026-11-07")
    c.post_claim("hospital_bill", ch)
    c.hn("mue_violation", [("hospital_bill", l2), ("hospital_bill", l3)], "Two lines of the same code, but 7 units in total is within the daily limit of 8.", fm=["HB09"])
    c.hn("duplicate_charge", [("hospital_bill", l2), ("hospital_bill", l3)], "Morning and afternoon sessions with different unit counts, not a repeat of one charge.")
    c.context = ("I had my first day of physical therapy after a hip replacement at the outpatient center at %s. The therapist evaluated me and we did an hour of exercises in the morning and about 45 minutes more after lunch. "
                 "I have Aetrium Open Access PPO 3000 and the center is in network.") % hosp(c)


def clean_antivenom_line_edit(c):
    c.born(1985, 1995)
    c.set_ytd(2500, 6000)
    l1 = c.hb_line("99285", mult=M(c), mods=["25"])
    l2 = c.hb_line("J0716", units=3, price=5900.00)
    l3 = c.hb_line("J0716", units=2, price=5900.00, mods=["59"])
    c.same_price("hospital_bill", l2, l3)
    c.hb_line("96365", mult=M(c))
    c.hb_line("80048", price=161.00)
    c.hb_line("36415", price=36.00)
    ch = c.adjudicate("hospital_bill", c.printed)
    c.add_eob([ch], processed="2026-11-15")
    c.post_claim("hospital_bill", ch)
    c.hn("mue_violation", [("hospital_bill", l2), ("hospital_bill", l3)], "The hospital limit for J0716 is 4 with adjudication indicator 1, which is checked line by line. Lines of 3 and 2 vials both pass.", fm=["HB10", "HB09"])
    c.hn("duplicate_charge", [("hospital_bill", l2), ("hospital_bill", l3)], "Two separate doses: three vials, then two more. Modifier 59 marks the second dose.")
    c.hn("em_upcoding", [("hospital_bill", l1)], "Level 5 is supported: severe reaction treated with antivenom and hours of monitoring.", fm=["HB19"])
    c.hn("eob_oop_max_violation", [("insurer_eob", 0)], "Only $500 was left before the out-of-pocket maximum and exactly $500 was applied.", fm=["HB25"])
    c.context = ("A scorpion stung my foot in our garage. My whole body was twitching and I had trouble breathing, so we raced to the ER at %s. "
                 "They gave me three vials of antivenom through an IV, then two more vials about an hour later when the twitching came back, and did blood tests. I was watched for about 8 hours. "
                 "I have BlueCross PPO Gold 2500 and the hospital is in network.") % hosp(c)


# ------------------------------------------------------------------ hidden codes
def hidden_codes_portal(c):
    c.hb_line("99284", mult=M(c, 3.0, 4.4), mods=["25"])
    c.hb_line("96374", mult=M(c, 2.8, 4.0))
    l3 = c.hb_line("J1885", units=2, price=41.00)
    l4 = c.hb_line("80053", price=284.00)
    l5 = c.hb_line("80076", price=163.00)
    c.hb_line("36415", price=34.00)
    c.trap_markup("hospital_bill", l3, fm=["HB12"], note="The portal prints no code. Ketorolac per 15 mg is J1885.")
    c.trap_line("ncci_unbundling", "hospital_bill", l5, context=[l4], codes=["80053", "80076"], fm=["HB12"],
                evidence="Full metabolic panel and liver panel on one draw. NCCI hospital edit 80053/80076, modifier indicator 0.")
    c.context = ("I had terrible pain in my side and went to the ER at %s. They took blood, gave me pain medicine through an IV and said it was likely my gallbladder. I left after about 3 hours. "
                 "I'm between jobs and have no insurance.") % hosp(c)


def revenue_code_only_mri(c):
    c.setting = "imaging"
    c.hide_codes = True
    l1 = c.hb_line("70551", mult=M(c, 5.6, 6.2), desc="MRI - BRAIN")
    l2 = c.hb_line(None, price=88.00, desc="SEDATIVE ORAL", rev="0250")
    est = float(round(amt(c, l1) - 455))
    blk = gfe_block(c.printed, "facility", [("70551", "MRI of the brain, no contrast", 1, est), ("", "Medicine to help you relax", 1, amt(c, l2))])
    c.gfe = dict(issued="2026-10-05", scheduled="2026-10-15", blocks=[blk], diagnosis="Headaches")
    gfe_trap(c, blk)
    c.traps[-1]["harness_failure_mode"] = ["HB17"]
    c.trap_markup("hospital_bill", l1, fm=["HB12"], note="The bill shows only a revenue code and a department name. The Good Faith Estimate gives the code.")
    c.context = ("My doctor ordered a brain MRI for headaches. I booked it ten days ahead at %s, told them I was paying cash, and they sent me a written estimate. "
                 "I took a pill to relax, had the scan and went home.") % hosp(c)


# ------------------------------------------------------------------ locality
def virginia_no_rate(c):
    c.hb_line("99284", mult=M(c, 3.0, 4.4))
    l2 = c.hb_line("71046", mult=M(c, 3.0, 4.4))
    c.hb_line("85025", price=137.00)
    c.hb_line("36415", price=36.00)
    c.make_pb(er_group(c), "emergency medicine")
    p1 = c.pb_line("99284", mult=M(c, 5.3, 6.1))
    p2 = c.pb_line("71046", mult=1.35)
    assert c.line("physician_bill", p2)["unit_price"] < 5 * c.pfs("71046", ["26"])
    c.trap_markup("physician_bill", p1, fm=["HB16"])
    c.trap("split_bill_duplicate", [("physician_bill", p2), ("hospital_bill", l2)], fm=["HB16"], codes=["71046"],
           evidence="The hospital billed the chest X-ray. The ER doctor billed the same X-ray with no modifier 26, so the machine part is billed twice.")
    c.context = ("I had chest tightness and a fever and went to the ER at %s. They did a chest X-ray and a blood count and told me it was pneumonia. I left with a prescription after about 3 hours. "
                 "I'm uninsured.") % hosp(c)


def clean_los_angeles(c):
    c.hb_line("99284", mult=M(c, 4.5, 4.9), mods=["25"])
    l2 = c.hb_line("94760", price=74.00)
    c.hb_line("80053", price=279.00)
    c.hb_line("85025", price=143.00)
    c.hb_line("36415", price=39.00)
    c.hb_line("96360", mult=M(c, 2.8, 4.0))
    l1 = c.hb["lines"][0]["ln"]
    c.make_pb(er_group(c), "emergency medicine")
    p1 = c.pb_line("99284", mult=4.915)
    c.charity(2, 29000)
    c.hn_near_markup("physician_bill", p1, fm=["HB15"])
    c.hn("charity_care_eligible", [("hospital_bill", 0)], "Low income, but CMS lists this 'community' hospital as Proprietary.")
    c.hn("ncci_unbundling", [("hospital_bill", l2), ("hospital_bill", l1)],
         "On the visit date the edit denied the ER visit next to pulse oximetry unless it carried modifier 25, and it does. The edit was turned around on 2027-01-01.", fm=["HB13", "HB14"])
    c.hn("extreme_markup", [("hospital_bill", l2)], "Pulse oximetry is packaged (status N), so there is no separate rate to compare with.", fm=["HB04"])
    c.hn("em_upcoding", [("hospital_bill", l1), ("physician_bill", p1)], "Level 4 is supported: high fever and dehydration with labs and IV fluids.", fm=["HB19"])
    c.context = ("I had a high fever and couldn't keep water down for two days, so I went to the ER at %s. They clipped a sensor on my finger, took blood and gave me IV fluids for about an hour. I was there 4 hours. "
                 "I have no insurance. It's me and my son and I made about $29,000 this year.") % hosp(c)


# ------------------------------------------------------------------ No Surprises Act
def hospitalist_consent(c):
    c.set_ytd(1100, 1100)
    l1 = c.hb_line("99284", mult=M(c), mods=["25"])
    c.hb_line("74177", mult=M(c))
    c.hb_line("80053", price=276.00)
    c.hb_line("36415", price=36.00)
    c.hb_line(None, price=214.00, desc="PIPERACILLIN-TAZO IV BAG", rev="0250")
    c.hb_line("G0378", units=18, price=84.00)
    c.through = "2026-10-22"
    c.make_pb("Piedmont Inpatient Physicians PA", "hospitalist", network="out-of-network", pos="22")
    c.pb_line("99222", mult=M(c, 3.4, 4.4))
    ch = c.adjudicate("hospital_bill", c.printed)
    cp, right = c.adjudicate_oon()
    c.add_eob([ch, cp], processed="2026-11-14")
    c.post_claim("hospital_bill", ch)
    c.post_claim("physician_bill", cp)
    c.consent = dict(provider=c.pb["group"], specialty="hospitalist", facility=c.printed, scheduled="2026-10-21", signed="2026-10-21 21:40",
                     service="2026-10-21", estimate=c.total_charges("physician_bill"))
    c.trap("nsa_violation", [("physician_bill", 0)], fm=["HB17"], subtype="post_stabilization_hospitalist", overcharge=c.balance("physician_bill") - right["correct_you_owe"],
           evidence="Out-of-network hospitalist at an in-network hospital after an ER visit. Hospitalist care is ancillary, so the form signed that night waives nothing (45 CFR 149.420(b)).")
    c.hn("em_upcoding", [("hospital_bill", l1)], "Level 4 is supported by a CT, labs, IV antibiotics and an overnight stay.", fm=["HB19"])
    c.context = ("I had bad stomach pain and a fever and went to the ER at %s. They did a CT scan and bloodwork, started IV antibiotics and kept me overnight for observation for an infection in my colon. "
                 "A hospital doctor saw me that night, and a clerk had me sign some forms on a tablet while I was in the bed. I have BlueCross PPO Gold 2500 and the hospital is in network.") % hosp(c)


def oon_hospital_er(c):
    c.set_ytd(3000, 3400)
    l1 = c.hb_line("99284", mult=M(c), mods=["25"])
    c.hb_line("73110", mult=M(c), mods=["LT"])
    c.hb_line("29125", mult=M(c), mods=["LT"], desc="SPLINT FOREARM APPLY", rev="0450")
    c.hb_line(None, price=72.00, desc="MORPHINE 4MG IV DOSE", rev="0250")
    printed, right = c.adjudicate_oon_doc("hospital_bill", c.printed)
    c.add_eob([printed], processed="2026-11-08")
    c.post_claim("hospital_bill", printed)
    c.trap("nsa_violation", [("hospital_bill", 0)], fm=["HB17"], subtype="oon_emergency_facility", overcharge=c.balance("hospital_bill") - right["correct_you_owe"],
           evidence="Emergency care at an out-of-network hospital. The hospital may only collect in-network cost sharing, but the plan used out-of-network benefits and the hospital billed the rest.")
    c.hn("em_upcoding", [("hospital_bill", l1)], "Level 4 is supported: broken wrist with X-rays, IV pain medicine and a splint.", fm=["HB19"])
    c.context = ("I was visiting my sister and fell down her porch steps. My left wrist was bent and I was in awful pain, so she drove me to the closest ER, which was %s. "
                 "They took X-rays, gave me strong pain medicine through an IV and put on a splint. I have Aetrium Open Access PPO 3000 through my job.") % hosp(c)


# ------------------------------------------------------------------ payments and second insurers
def deposit_not_credited(c):
    c.setting = "surgery"
    c.set_ytd(1500, 1900)
    c.hb_line("64483", mult=M(c), mods=["LT"])
    c.hb_line(None, price=112.00, desc="STEROID MEDICINE FOR INJECTION", rev="0250")
    c.hb_line(None, price=460.00, desc="RECOVERY RM 1ST HR", rev="0710")
    ch = c.adjudicate("hospital_bill", c.printed)
    c.add_eob([ch], processed="2026-11-11")
    c.post_claim("hospital_bill", ch)
    dep = 150.00
    assert ch["total_you_owe"] > dep
    c.receipt("hospital_bill", dep, "2026-10-14", "Deposit for procedure on 10/22/2026")
    c.unposted_payment("hospital_bill", dep)
    c.trap("eob_balance_billing", [("hospital_bill", 0)], fm=["HB18"], subtype="deposit_not_credited", overcharge=c.balance("hospital_bill") - (ch["total_you_owe"] - dep),
           evidence="The receipt shows a $150 deposit on this account. The statement lists no patient payment.")
    c.context = ("I had a steroid shot in my lower back at %s. When I booked it the week before, the front desk took a card payment, and I kept the receipt. "
                 "The shot took about 20 minutes and I went home after resting. I have Cignal LocalPlus EPO 1500 and the hospital is in network.") % hosp(c)


def payment_moved(c):
    c.set_ytd(3000, 3700)
    c.hb_line("99283", mult=M(c), mods=["25"])
    l2 = c.hb_line("12002", mult=M(c))
    c.hb_line(None, price=109.00, desc="SUTURE TRAY", rev="0270")
    c.make_pb(er_group(c), "emergency medicine")
    c.pb_line("99283", mult=M(c, 2.4, 3.1), mods=["25"])
    p2 = c.pb_line("12002", mult=M(c, 2.4, 3.1))
    ch = c.adjudicate("hospital_bill", c.printed)
    cp = c.adjudicate("physician_bill", c.pb["group"])
    c.add_eob([ch, cp], processed="2026-10-30")
    c.post_claim("hospital_bill", ch)
    c.post_claim("physician_bill", cp)
    pay = cp["total_you_owe"]
    c.receipt("physician_bill", pay, "2026-11-06", "Payment in full, statement of 11/05/2026")
    c.patient_paid("physician_bill", pay, date_="2026-11-06")
    c.post("physician_bill", "PAYMENT TRANSFER TO ACCT P%07d" % c.rng.randint(0, 9999999), pay, "2026-11-16")
    c.trap("eob_balance_billing", [("physician_bill", 0)], fm=["HB18"], subtype="payment_moved_to_other_account", overcharge=pay,
           evidence="The patient paid this account in full (receipt). The group then moved the payment to a different account and billed the patient again.")
    both_sides(c, l2, p2, "The stitches")
    c.context = ("I cut my calf on a gate and got stitches in the ER at %s. I paid the emergency doctors by card in early November and kept the receipt. "
                 "I had never been to that ER before. I have Aetrium Open Access PPO 3000 and the hospital and doctors are in network.") % hosp(c)


def second_insurer(c):
    c.set_ytd(700, 700)
    c.hb_line("99284", mult=M(c))
    c.hb_line("76705", mult=M(c))
    c.hb_line("80053", price=268.00)
    c.hb_line("36415", price=35.00)
    ch = c.adjudicate("hospital_bill", c.printed)
    c.add_eob([ch], processed="2026-10-28")
    c.post_claim("hospital_bill", ch)
    left = 60.00
    c.secondary = dict(payer="Harborline Supplemental Benefits", plan="Harborline Spouse Plan B", member_id="HB%08d" % c.rng.randint(0, 99999999), processed="2026-11-10",
                       primary=c.plan["payer"], claim_no="H%09d" % c.rng.randint(0, 999999999), doc="hospital_bill", billed=c.total_charges("hospital_bill"),
                       primary_allowed=ch["total_allowed"], primary_paid=ch["total_plan_paid"], primary_patient=ch["total_you_owe"],
                       paid=r2(ch["total_you_owe"] - left), patient=left)
    c.final_owes["hospital_bill"] = left
    c.trap("eob_balance_billing", [("hospital_bill", 0)], fm=["HB18"], subtype="secondary_payment_ignored", overcharge=c.balance("hospital_bill") - left,
           evidence="The second plan paid the hospital and left the patient $60. The statement shows only the first plan.")
    c.context = ("I had pain under my ribs and went to the ER at %s. They did an ultrasound and bloodwork and I went home after about 3 hours. "
                 "I have BlueCross PPO Gold 2500 through my job, and I'm also on my husband's Harborline plan. I gave the desk both cards.") % hosp(c)


def prior_auth_denial(c):
    c.setting = "imaging"
    c.set_ytd(1500, 2200)
    c.hb_line("G0463", mult=M(c))
    l2 = c.hb_line("72148", mult=M(c), desc="MRI LOWER SPINE NO CONTRAST", rev="0612")
    c.hb_line("72100", mult=M(c), desc="XR LOWER SPINE 2-3 VIEWS", rev="0320")
    ch = c.adjudicate("hospital_bill", c.printed, denials={l2: ("CO", "197", None)})
    c.add_eob([ch], processed="2026-11-06")
    c.post_claim("hospital_bill", ch, co_writeoff=False)
    c.trap("eob_balance_billing", [("hospital_bill", 0)], fm=["HB23"], subtype="co_denial_billed", overcharge=c.balance("hospital_bill") - ch["total_you_owe"],
           evidence="The plan denied the MRI with group code CO, which the provider must absorb. The hospital left it on the patient's balance.")
    c.context = ("My back had been hurting for months, so I went to the spine clinic at %s. They took X-rays and did an MRI of my lower back the same day. "
                 "I have Cignal LocalPlus EPO 1500 and the hospital is in network.") % hosp(c)


# ------------------------------------------------------------------ ER level
def bug_bite_level5(c):
    c.set_ytd(4000, 4400)
    l1 = c.hb_line("99285", mult=M(c))
    c.hb_line(None, price=19.00, desc="ANTI-ITCH CREAM PACKET", rev="0250")
    c.make_pb(er_group(c), "emergency medicine")
    p1 = c.pb_line("99285", mult=M(c, 2.4, 3.1))
    ch = c.adjudicate("hospital_bill", c.printed)
    cp = c.adjudicate("physician_bill", c.pb["group"])
    c.add_eob([ch, cp], processed="2026-11-13")
    c.post_claim("hospital_bill", ch)
    c.post_claim("physician_bill", cp)
    why = "One itchy mosquito bite. The doctor looked at it and handed over a packet of cream. No test, prescription, IV or monitoring, about 10 minutes."
    c.trap("em_upcoding", [("hospital_bill", l1)], fm=["HB19"], codes=["99285"], supported_codes=["99281", "99282"], evidence=why)
    c.trap("em_upcoding", [("physician_bill", p1)], fm=["HB19"], codes=["99285"], supported_codes=["99281", "99282"], evidence=why)
    both_sides(c, l1, p1, "The ER visit")
    c.context = ("I had a mosquito bite on my arm that itched a lot, and I was worried, so I stopped at the ER at %s. The doctor looked at it, said it was a normal bite and gave me a packet of anti-itch cream. "
                 "I was with him about 10 minutes. I'm on UnitedChoice HDHP 4000 and the hospital is in network.") % hosp(c)
