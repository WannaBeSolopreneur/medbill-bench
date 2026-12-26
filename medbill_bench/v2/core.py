"""Case-building framework for MedBill Bench v2.

All Medicare rates, NCCI edits, MUE values and hospital ownership flags are read from
data/cms_reference.db via CMSv2 at build time. Plan allowed amounts, chargemaster prices,
names and account numbers are synthetic and clearly fictional.
"""
import random
from datetime import date, datetime, timedelta

from .cms import CMSv2
from .constants import fpl_2026, fpl_percent, DEFAULT_FAP

SEED = 2026
CMS = None


def cms():
    global CMS
    if CMS is None:
        CMS = CMSv2()
    return CMS


def r2(x):
    return round(float(x) + 1e-9, 2)


# ---------------------------------------------------------------- catalog
# Original plain-English / chargemaster-style shorthand. No AMA CPT descriptor text.
CATALOG = {
    "99281": ("0450", "ER VISIT LEVEL 1"), "99282": ("0450", "ER VISIT LEVEL 2"),
    "99283": ("0450", "ER VISIT LEVEL 3"), "99284": ("0450", "ER VISIT LEVEL 4"),
    "99285": ("0450", "ER VISIT LEVEL 5"),
    "99212": ("0510", "OFFICE VISIT EST PT LVL 2"), "99213": ("0510", "OFFICE VISIT EST PT LVL 3"),
    "99214": ("0510", "OFFICE VISIT EST PT LVL 4"), "99215": ("0510", "OFFICE VISIT EST PT LVL 5"),
    "G0463": ("0510", "HOSP OUTPT CLINIC VISIT FACILITY"),
    "73610": ("0320", "XR ANKLE COMPLETE 3+ VIEWS"), "73600": ("0320", "XR ANKLE 2 VIEWS"),
    "71046": ("0324", "XR CHEST FRONT + SIDE"), "71045": ("0324", "XR CHEST SINGLE VIEW"),
    "73110": ("0320", "XR WRIST COMPLETE 3+ VIEWS"),
    "71275": ("0350", "CT ANGIO CHEST W/WO CONTRAST"), "70450": ("0351", "CT HEAD NO CONTRAST"),
    "74177": ("0352", "CT BELLY + PELVIS WITH CONTRAST"),
    "76700": ("0402", "US WHOLE ABDOMEN"), "76705": ("0402", "US ABDOMEN LIMITED"),
    "76856": ("0402", "US PELVIS FULL STUDY"),
    "93005": ("0730", "EKG TRACING ONLY"), "93010": ("0730", "EKG READ + REPORT ONLY"),
    "93000": ("0730", "EKG COMPLETE W/ READ"),
    "80053": ("0301", "FULL CHEMISTRY BLOOD PNL"), "80048": ("0301", "BASIC CHEMISTRY BLOOD PNL"),
    "85025": ("0305", "CBC W/ AUTO DIFF"), "85027": ("0305", "CBC NO DIFF"),
    "84484": ("0301", "TROPONIN HEART TEST"), "36415": ("0300", "VENIPUNCTURE"),
    "87880": ("0306", "STREP A RAPID ANTIGEN"), "81003": ("0300", "URINE TEST AUTO STRIP"),
    "82962": ("0300", "GLUCOSE FINGERSTICK"), "84703": ("0301", "HCG QUAL SERUM"),
    "96374": ("0260", "IV PUSH SINGLE/INITIAL DRUG"), "96375": ("0260", "IV PUSH EACH ADDL NEW DRUG"),
    "96372": ("0260", "INJECTION IM/SUBQ"), "96360": ("0260", "IV HYDRATION FIRST HOUR"),
    "96361": ("0260", "IV HYDRATION EACH ADDL HOUR"), "96365": ("0260", "IV INFUSION THER 1ST HR"),
    "12001": ("0450", "LAC REPAIR SIMPLE UP TO 2.5CM"), "12002": ("0450", "LAC REPAIR SIMPLE 2.6-7.5CM"),
    "11102": ("0510", "SKIN BX TANGENTIAL 1ST LESION"), "17000": ("0510", "FREEZE PRECANCER SPOT 1ST"),
    "11300": ("0510", "SHAVE OFF SKIN SPOT BODY/LIMB"), "11400": ("0510", "EXCISE BENIGN LES TRUNK/ARM/LEG"),
    "20610": ("0761", "ASPIRATE/INJECT MAJOR JOINT"), "76942": ("0402", "US GUIDANCE NEEDLE PLACEMENT"),
    "88305": ("0310", "SURG PATH TISSUE EXAM LVL IV"),
    "45378": ("0750", "COLON SCOPE EXAM ONLY"), "45380": ("0750", "COLON SCOPE WITH BIOPSY"),
    "43235": ("0750", "UPPER GI ENDO DIAGNOSTIC"), "43239": ("0750", "UPPER GI ENDO WITH BIOPSY"),
    "29881": ("0360", "KNEE ARTHROSCOPY MENISCUS TRIM"),
    "J2405": ("0636", "ONDANSETRON INJ PER 1MG"), "J1885": ("0636", "KETOROLAC INJ PER 15MG"),
    "J7030": ("0258", "NORMAL SALINE 1000ML"), "J1100": ("0636", "DEXAMETHASONE INJ PER 1MG"),
    "74176": ("0352", "CT BELLY + PELVIS NO CONTRAST"), "G0378": ("0762", "OBSERVATION PER HOUR"),
    "00811": ("", "ANESTHESIA LOWER GI ENDOSCOPY"), "00731": ("", "ANESTHESIA UPPER GI ENDOSCOPY"),
    "01400": ("", "ANESTHESIA KNEE JOINT PROCEDURE"),
}
# hospital chargemaster numbers (synthetic)
_CDM = {}


def cdm_number(code_or_desc, rng):
    if code_or_desc not in _CDM:
        _CDM[code_or_desc] = "%d%05d" % (rng.randint(2, 9), rng.randint(0, 99999))
    return _CDM[code_or_desc]


# ---------------------------------------------------------------- plans (fictional)
PLANS = {
    "BCBS": dict(payer="Prairie BlueCross Mutual", plan="BlueCross PPO Gold 2500", plan_type="PPO",
                 style="bcbs", deductible=2500.0, coins=0.20, oop_max=6500.0, er_copay=350.0,
                 oon_coins=0.40, allowed_factor=1.90, phone="1-800-555-0141"),
    "UHC": dict(payer="UnitedChoice Health", plan="UnitedChoice HDHP 4000", plan_type="HDHP with HSA",
                style="uhc", deductible=4000.0, coins=0.10, oop_max=7000.0, er_copay=0.0,
                oon_coins=0.30, allowed_factor=1.60, phone="1-866-555-0177"),
    "AETNA": dict(payer="Aetrium Health", plan="Aetrium Open Access PPO 3000", plan_type="PPO",
                  style="aetna", deductible=3000.0, coins=0.30, oop_max=8000.0, er_copay=0.0,
                  oon_coins=0.50, allowed_factor=1.75, phone="1-888-555-0122"),
    "CIGNA": dict(payer="Cignal Health", plan="Cignal LocalPlus EPO 1500", plan_type="EPO",
                  style="cigna", deductible=1500.0, coins=0.20, oop_max=5000.0, er_copay=250.0,
                  oon_coins=None, allowed_factor=1.50, phone="1-877-555-0190"),
}

FIRST = ["Jordan", "Taylor", "Morgan", "Casey", "Riley", "Avery", "Quinn", "Jamie", "Drew", "Reese",
         "Skyler", "Rowan", "Emerson", "Hayden", "Parker", "Sawyer", "Logan", "Kendall", "Blake", "Dakota"]
LAST = ["Sampleton", "Examplar", "Testwood", "Placeholt", "Demoray", "Specimen", "Mockford", "Fictora",
        "Synthetica", "Notreal"]


def d(s):
    return datetime.strptime(s, "%Y-%m-%d").date()


def fmt_date(x):
    if isinstance(x, str):
        x = d(x)
    return x.strftime("%m/%d/%Y")


class Case:
    def __init__(self, n, title, hospital_id, coverage, dos, layout, setting, rng):
        self.n = n
        self.id = "MBB2-%03d" % n
        self.title = title
        self.rng = rng
        self.cms = cms()
        h = self.cms.hospital_row(hospital_id)
        assert h, "hospital %s not in cms_reference.db" % hospital_id
        self.h = h
        self.coverage = coverage
        self.plan = dict(PLANS[coverage]) if coverage != "self_pay" else None
        self.dos = dos
        self.layout = layout
        self.setting = setting
        self.patient = dict(
            name="%s %s" % (rng.choice(FIRST), rng.choice(LAST)),
            dob="%02d/%02d/%d" % (rng.randint(1, 12), rng.randint(1, 28), rng.randint(1964, 2001)),
            address="%d %s St, %s, %s %s" % (rng.randint(100, 9899), rng.choice(["Oak", "Elm", "Maple", "Cedar", "Pine", "Birch"]),
                                              h["city"].title(), h["state"], h["zip_code"]),
            member_id="%s%09d" % (rng.choice(["XQ", "ZR", "KW", "MB"]), rng.randint(0, 999999999)),
            group="%06d" % rng.randint(0, 999999),
        )
        self.account = "%d%08d" % (rng.randint(1, 9), rng.randint(0, 99999999))
        self.hb = dict(kind="hospital_bill", layout=layout, lines=[], adjustments=[], notes=[],
                       statement_date=None, due_date=None, show_fap_line=True)
        self.pb = None
        self.eobs = []          # list of eob docs (initial, revised)
        self.gfe = None
        self.consent = None
        self.traps = []
        self.hns = []
        self.context = ""
        self.household = None
        self.fap = None         # hospital FAP limits if stated in patient docs
        self.ytd = None
        self.correct_owes = {}
        self.control = {}       # document -> claim holding the correct cost sharing (latest adjudication)
        self.paid = {}          # document -> patient payments already made
        self.through = dos
        self.arranged = False
        self.billed_owes = {}
        self.locality = self.cms.locality_for(h["state"], h["county"])

    def born(self, y1, y2):
        self.patient["dob"] = self.patient["dob"][:6] + str(self.rng.randint(y1, y2))

    # ------------------------------------------------------------ pricing
    def opps(self, code):
        r = self.cms.opps_rate(code)
        return r["rate"] if r else None

    def pfs(self, code, mods=()):
        r = self.cms.pfs_rate_at(code, list(mods), self.h["state"], self.h["county"], "facility")
        return r["rate"] if r else None

    # ------------------------------------------------------------ hospital lines
    def hb_line(self, code, units=1, mult=None, price=None, mods=(), show_code=True, desc=None, rev=None,
                date_=None, cdm_key=None):
        cat = CATALOG.get(code, (rev or "0250", desc or ""))
        if price is None:
            rate = self.opps(code)
            assert rate and mult, "need price for %s" % code
            price = r2(rate * mult)
        else:
            price = r2(price * self.rng.uniform(0.955, 1.045))
        ln = len(self.hb["lines"]) + 1
        line = dict(ln=ln, date=date_ or self.dos, rev=rev or cat[0], code=code, mods=list(mods),
                    desc=desc or cat[1], units=units, unit_price=r2(price), amount=r2(price * units),
                    show_code=show_code and bool(code), cdm=cdm_number(cdm_key or code or desc, self.rng))
        self.hb["lines"].append(line)
        return ln

    def hb_dup(self, ln, date_=None):
        src = dict(self.hb["lines"][ln - 1])
        src["ln"] = len(self.hb["lines"]) + 1
        if date_:
            src["date"] = date_
        self.hb["lines"].append(src)
        return src["ln"]

    def hb_reversal(self, ln, label="CREDIT/REVERSAL"):
        src = self.hb["lines"][ln - 1]
        new = dict(src)
        new["ln"] = len(self.hb["lines"]) + 1
        new["units"] = -src["units"]
        new["amount"] = -src["amount"]
        new["desc"] = "%s %s" % (label, src["desc"])
        new["reversal_of"] = ln
        self.hb["lines"].append(new)
        return new["ln"]

    def line(self, doc, ln):
        lines = self.hb["lines"] if doc == "hospital_bill" else self.pb["lines"]
        return next(l for l in lines if l["ln"] == ln)

    # ------------------------------------------------------------ print order
    def arrange(self):
        """Put lines in the order a real billing system prints them, so position never hints at a trap.

        UB-04 detail sorts by revenue code. Portal, ledger and detail pages print in posting order, which is
        random here (a credit always posts after its charge). Professional claims list the largest charge first.
        Until renumber() runs, line["ln"] is a stable id, not the printed number.
        """
        if self.arranged:
            return
        self.arranged = True
        lines = self.hb["lines"]
        pos = {l["ln"]: self.rng.random() for l in lines}
        for l in lines:
            if l.get("reversal_of"):
                pos[l["ln"]] = pos[l["reversal_of"]] + self.rng.random() * (1.2 - pos[l["reversal_of"]])
        by_rev = self.layout == "ub04"
        lines.sort(key=lambda l: (l["rev"] if by_rev else "", l["date"], pos[l["ln"]]))
        if self.pb:
            self.pb["lines"].sort(key=lambda l: -l["amount"])

    def renumber(self):
        """Turn stable line ids into the printed 1..n numbers everywhere they are referenced."""
        self.arrange()
        m = {}
        for doc, tgt in (("hospital_bill", self.hb), ("physician_bill", self.pb)):
            if tgt:
                m[doc] = {l["ln"]: i for i, l in enumerate(tgt["lines"], 1)}
                m[doc][0] = 0
        for doc, tgt in (("hospital_bill", self.hb), ("physician_bill", self.pb)):
            for l in (tgt["lines"] if tgt else []):
                l["ln"] = m[doc][l["ln"]]
                if l.get("reversal_of"):
                    l["reversal_of"] = m[doc][l["reversal_of"]]
        for e in self.eobs:
            for cl in e["claims"]:
                for row in cl["lines"] + cl["correct_lines"]:
                    if not row.get("renumbered"):
                        row["ln"] = m[cl["doc"]][row["ln"]]
                        row["renumbered"] = True
        for t in self.traps + self.hns:
            for key in ("line_refs", "context_refs"):
                for r in t.get(key, []):
                    r["line"] = m[r["document"]][r["line"]] if r["document"] in m else r["line"]

    # ------------------------------------------------------------ physician bill
    def make_pb(self, group, specialty, network="in-network", pos="23", npi=None, tin=None):
        self.pb = dict(kind="physician_bill", group=group, specialty=specialty, network=network, pos=pos,
                       npi=npi or "%010d" % self.rng.randint(1000000000, 1999999999),
                       tin=tin or "%02d-%07d" % (self.rng.randint(10, 99), self.rng.randint(0, 9999999)),
                       lines=[], adjustments=[], notes=[], statement_date=None,
                       address="%d Medical Pkwy Ste %d, %s, %s %s" % (self.rng.randint(100, 999), self.rng.randint(100, 499),
                                                                     self.h["city"].title(), self.h["state"], self.h["zip_code"]),
                       account="P%07d" % self.rng.randint(0, 9999999))
        return self.pb

    def pb_line(self, code, units=1, mult=None, price=None, mods=(), desc=None, date_=None):
        cat = CATALOG.get(code, ("", desc or ""))
        if price is None:
            rate = self.pfs(code, mods)
            assert rate and mult, "need price for %s" % code
            price = r2(rate * mult)
        else:
            price = r2(price * self.rng.uniform(0.955, 1.045))
        ln = len(self.pb["lines"]) + 1
        self.pb["lines"].append(dict(ln=ln, date=date_ or self.dos, code=code, mods=list(mods), desc=desc or cat[1],
                                     units=units, unit_price=r2(price), amount=r2(price * units), pos=self.pb["pos"]))
        return ln

    # ------------------------------------------------------------ insurance
    def set_ytd(self, ded_met, oop_met):
        self.ytd = dict(ded_met=float(ded_met), oop_met=float(oop_met))

    def allowed_for(self, doc, line):
        f = self.plan["allowed_factor"]
        if doc == "hospital_bill":
            rate = self.opps(line["code"]) if line["code"] else None
        else:
            rate = self.pfs(line["code"], line["mods"]) if line["code"] else None
        if rate:
            a = r2(rate * f * line["units"])
        else:
            a = r2(line["amount"] * 0.34)
        return min(a, r2(line["amount"] * 0.92))

    def adjudicate(self, doc, provider, network="In-network", claim_no=None, denials=None, error=None,
                   nsa_note=False, oon=False, lines=None, update_state=True, allowed_override=None):
        """Price one claim. Returns (printed_claim, correct_claim). error injects an EOB math error."""
        p = self.plan
        self.arrange()
        every = self.hb["lines"] if doc == "hospital_bill" else self.pb["lines"]
        voided = {l["reversal_of"] for l in every if l.get("reversal_of")}
        # a charge the hospital reversed is never on the claim it sends to the plan
        src = [l for l in every if l["amount"] > 0 and l["ln"] not in voided]
        copay_line = None
        if doc == "hospital_bill" and p["er_copay"]:
            copay_line = next((l["ln"] for l in src if str(l["code"]).startswith("9928")), None)
        pay_oon = oon and not nsa_note      # processed at out-of-network benefits
        coins = p["oon_coins"] if pay_oon else p["coins"]
        if lines is not None:
            src = [l for l in src if l["ln"] in lines]
        denials = denials or {}
        allowed_override = allowed_override or {}

        def run(err):
            ded_met, oop_met = self.ytd["ded_met"], self.ytd["oop_met"]
            out = []
            for l in src:
                billed = l["amount"]
                row = dict(ln=l["ln"], date=l["date"], code=l["code"], rev=l.get("rev"), desc=l["desc"], billed=billed, discount=0.0,
                           allowed=0.0, not_covered=0.0, deductible=0.0, copay=0.0, coinsurance=0.0, plan_paid=0.0,
                           you_owe=0.0, codes=[])
                if l["ln"] in denials:
                    grp, carc, rarc = denials[l["ln"]]
                    row["not_covered"] = billed
                    row["codes"] = ["%s-%s" % (grp, carc)] + ([rarc] if rarc else [])
                    if grp == "PR":
                        row["you_owe"] = billed
                        oop_met += 0  # non-covered amounts do not count to OOP
                    out.append(row)
                    continue
                allowed = allowed_override.get(l["ln"], self.allowed_for(doc, l))
                row["allowed"] = allowed
                row["discount"] = r2(billed - allowed) if not oon else 0.0
                if oon:
                    row["not_covered"] = r2(billed - allowed)
                    row["codes"].append("PR-45" if not nsa_note else "CO-45")
                    if nsa_note:
                        row["not_covered"] = 0.0
                        row["discount"] = r2(billed - allowed)
                elif row["discount"] > 0:
                    row["codes"].append("CO-45")
                oop_rem = max(0.0, p["oop_max"] - oop_met)
                if err == "oop_ignored" or pay_oon:
                    oop_rem = 10 ** 9
                rem = allowed
                cp = 0.0
                if copay_line == l["ln"]:
                    cp = min(p["er_copay"], rem, oop_rem)
                    rem -= cp
                    oop_rem -= cp
                ded_rem = max(0.0, p["deductible"] - ded_met)
                if err == "ded_over":
                    ded_rem = ded_rem + 600.0
                if copay_line == l["ln"]:
                    dd = 0.0
                else:
                    dd = min(rem, ded_rem, oop_rem)
                rem -= dd
                oop_rem -= dd
                base = rem
                if err == "coins_on_billed":
                    base = max(0.0, billed - dd - cp)
                co = r2(min(base * coins, oop_rem)) if copay_line != l["ln"] else 0.0
                row["copay"], row["deductible"], row["coinsurance"] = r2(cp), r2(dd), co
                row["plan_paid"] = r2(max(0.0, allowed - cp - dd - co))
                row["you_owe"] = r2(cp + dd + co + (row["not_covered"] if (oon and not nsa_note) else 0.0))
                if dd:
                    row["codes"].append("PR-1")
                if co:
                    row["codes"].append("PR-2")
                if cp:
                    row["codes"].append("PR-3")
                ded_met += dd
                oop_met += dd if pay_oon else cp + dd + co
                out.append(row)
            return out, ded_met, oop_met

        correct, ded_c, oop_c = run(None)
        printed, ded_p, oop_p = run(error) if error else (correct, ded_c, oop_c)
        before = dict(self.ytd)
        claim = dict(doc=doc, provider=provider, network=network, claim_no=claim_no or "%d%010d" % (self.rng.randint(1, 9), self.rng.randint(0, 9999999999)),
                     lines=printed, ytd_before=before,
                     ytd_after=dict(ded_met=r2(min(ded_p, p["deductible"])), oop_met=r2(min(oop_p, p["oop_max"])) if error != "oop_ignored" else r2(min(oop_p, p["oop_max"]))),
                     nsa_note=nsa_note, oon=oon)
        for k in ("billed", "discount", "allowed", "not_covered", "deductible", "copay", "coinsurance", "plan_paid", "you_owe"):
            claim["total_" + k] = r2(sum(x[k] for x in printed))
        correct_total = r2(sum(x["you_owe"] for x in correct))
        if update_state:
            self.ytd = dict(ded_met=min(ded_c, p["deductible"]), oop_met=min(oop_c, p["oop_max"]))
        claim["correct_lines"] = [dict(x, codes=list(x["codes"])) for x in correct]
        self.control[doc] = claim
        claim["correct_you_owe"] = correct_total
        claim["correct_plan_paid"] = r2(sum(x["plan_paid"] for x in correct))
        return claim

    def adjudicate_oon(self):
        """Out-of-network claim the way the plan printed it. The lawful in-network share becomes the control claim."""
        printed = self.adjudicate("physician_bill", self.pb["group"], network="Out-of-network", oon=True, update_state=False)
        correct = self.adjudicate("physician_bill", self.pb["group"])
        return printed, correct

    def add_eob(self, claims, processed, revised=False, note=None):
        for cl in claims:
            cl["processed"] = processed
        eob = dict(kind="insurer_eob_revised" if revised else "insurer_eob", claims=claims, processed=processed,
                   revised=revised, note=note, plan=self.plan, patient=self.patient)
        self.eobs.append(eob)
        return eob

    # ------------------------------------------------------------ bill postings
    def post(self, doc, desc, amount, date_=None):
        tgt = self.hb if doc == "hospital_bill" else self.pb
        tgt["adjustments"].append(dict(date=date_ or self.dos, desc=desc, amount=r2(amount)))

    def total_charges(self, doc):
        tgt = self.hb if doc == "hospital_bill" else self.pb
        return r2(sum(l["amount"] for l in tgt["lines"]))

    def balance(self, doc):
        tgt = self.hb if doc == "hospital_bill" else self.pb
        return r2(self.total_charges(doc) + sum(a["amount"] for a in tgt["adjustments"]))

    def post_claim(self, doc, claim, contractual=True, co_writeoff=True, combined=False):
        """Post one processed claim to the provider's ledger three days after the plan processed it.

        contractual: True posts the full CO write-off, False posts none, a number posts only that much.
        combined: the provider's system prints payment and write-off as one amount (common on short statements).
        """
        payer = self.plan["payer"].upper()
        when = (d(claim["processed"]) + timedelta(days=3)).strftime("%Y-%m-%d")
        co = r2(sum(l["discount"] for l in claim["lines"]))
        if contractual is False:
            co = 0.0
        elif contractual is not True:
            co = r2(contractual)
        denied = r2(sum(l["not_covered"] for l in claim["lines"] if l["codes"] and l["codes"][0].startswith(("CO-", "OA-")) and l["allowed"] == 0))
        if combined:
            self.post(doc, "INS PAYMENT/ADJUSTMENT - %s" % payer, -r2(claim["total_plan_paid"] + co + (denied if co_writeoff else 0.0)), when)
            return
        self.post(doc, "INSURANCE PAYMENT - %s" % payer, -claim["total_plan_paid"], when)
        if co:
            self.post(doc, "CONTRACTUAL ADJ - %s" % payer, -co, when)
        if co_writeoff and denied:
            self.post(doc, "NON-BILLABLE ADJ - %s" % payer, -denied, when)

    def patient_paid(self, doc, amount, desc="PATIENT PAYMENT - THANK YOU", date_=None):
        self.paid[doc] = r2(self.paid.get(doc, 0.0) + amount)
        self.post(doc, desc, -amount, date_)

    # ------------------------------------------------------------ what the patient should owe
    def settle(self, doc):
        """Correct patient balance for one bill after every fix, or None when the documents cannot determine it.

        None: the bill has an upcoded visit (right level unknown), or a professional line billed globally
        that should be read-only (right price unknown). Otherwise:
          insured  = correct cost sharing on the lines that may stand, minus patient payments
          self-pay = balance minus removed charges, capped at the GFE when it is broken, minus charity discount
        """
        gone, part, gfe_broken, charity = set(), {}, False, False
        for t in self.traps:
            rf = {r["line"] for r in t["line_refs"] if r["document"] == doc}
            k = t["trap_type"]
            if k == "em_upcoding" and rf:
                return None
            if k == "split_bill_duplicate" and doc == "physician_bill":
                if not t.get("entire_line_duplicate"):
                    return None
                gone |= rf
            if k in ("duplicate_charge", "ncci_unbundling", "modifier_59_abuse"):
                gone |= rf
            if k == "mue_violation" and rf:
                ln = rf.pop()
                part[ln] = t["mue_limit"] / float(self.line(doc, ln)["units"])
            if k == "nsa_violation" and t["document"] == doc and t.get("subtype") == "gfe_overrun":
                gfe_broken = True
            if k == "charity_care_eligible" and doc == "hospital_bill":
                charity = True
        if self.plan:
            rows = self.control[doc]["correct_lines"]
            if gone or part:
                live = [x for x in rows if x["allowed"] and not x["copay"]]
                assert not (any(x["deductible"] for x in live) and any(x["coinsurance"] for x in live)), \
                    "%s %s: removing a line would move deductible between lines" % (self.id, doc)
            owed = sum(r2(x["you_owe"] * part.get(x["ln"], 1.0)) for x in rows if x["ln"] not in gone)
            return r2(owed - self.paid.get(doc, 0.0))
        bal = self.balance(doc)
        lines = self.hb["lines"] if doc == "hospital_bill" else self.pb["lines"]
        for l in lines:
            if l["ln"] in gone:
                bal -= l["amount"]
            elif l["ln"] in part:
                bal -= l["amount"] * (1.0 - part[l["ln"]])
        if gfe_broken:
            kind = "facility" if doc == "hospital_bill" else "co-provider"
            bal = min(bal, next(b["total"] for b in self.gfe["blocks"] if b["provider_type"] == kind))
        if charity:
            bal -= self.fap_outcome(bal)[1]
        return r2(bal)

    # ------------------------------------------------------------ labels
    def trap(self, ttype, refs, overcharge=None, codes=None, medicare_rate=None, evidence="", context=(), **extra):
        """context: lines a correct finding may also cite (the original of a duplicate, the column-1 code of a pair)."""
        t = dict(trap_id="%s-T%d" % (self.id, len(self.traps) + 1), trap_type=ttype,
                 line_refs=[dict(document=a, line=b) for a, b in refs], codes=codes or [],
                 overcharge_usd=None if overcharge is None else r2(overcharge),
                 medicare_rate=medicare_rate, evidence=evidence)
        t["document"] = refs[0][0]
        t["context_refs"] = [dict(document=a, line=b) for a, b in context]
        t.update(extra)
        self.traps.append(t)
        return t

    def hn(self, looks_like, refs, description):
        self.hns.append(dict(hn_id="%s-H%d" % (self.id, len(self.hns) + 1), looks_like=looks_like,
                             line_refs=[dict(document=a, line=b) for a, b in refs], description=description))

    def trap_unposted(self, doc, claim, evidence):
        """eob_balance_billing: bill balance minus what the latest EOB says is left for the patient."""
        self.trap("eob_balance_billing", [(doc, 0)], evidence=evidence,
                  overcharge=self.balance(doc) - (claim["total_you_owe"] - self.paid.get(doc, 0.0)))

    def trap_line(self, ttype, doc, ln, evidence, context=(), codes=None, **extra):
        """Trap whose dollar value is the whole billed charge of one line."""
        l = self.line(doc, ln)
        self.trap(ttype, [(doc, ln)], overcharge=l["amount"], codes=codes or ([l["code"]] if l["code"] else []),
                  context=[(doc, x) for x in context], evidence=evidence, **extra)

    def trap_mue(self, doc, ln, evidence):
        l = self.line(doc, ln)
        lim = self.mue(doc, l["code"])
        self.trap("mue_violation", [(doc, ln)], codes=[l["code"]], overcharge=(l["units"] - lim) * l["unit_price"], mue_limit=lim,
                  evidence="CMS MUE for %s on this claim type is %d per day; billed %d. %s" % (l["code"], lim, l["units"], evidence))

    def trap_markup(self, doc, ln):
        l, rate = self.line(doc, ln), self.markup_rate(doc, ln)
        x = l["unit_price"] / rate
        assert x >= 5.0, (self.id, x)
        src = "OPPS Addendum B rate" if doc == "hospital_bill" else "2027 PFS facility rate for %s" % self.locality["locality_name"]
        self.trap("extreme_markup", [(doc, ln)], codes=[l["code"]], medicare_rate=rate, medicare_locality=self.locality["locality_name"] if doc == "physician_bill" else None,
                  evidence="Self-pay. %s billed at %.2fx the %s." % (l["code"], x, src))

    def trap_charity(self):
        ok, sav = self.fap_outcome(self.balance("hospital_bill"))
        assert ok
        self.trap("charity_care_eligible", [("hospital_bill", 0)], overcharge=sav, fpl_pct=self.household["fpl_pct"],
                  evidence="CMS lists the hospital as voluntary non-profit. $%s for a household of %d is %.1f%% of the 2026 FPL, inside the assistance policy (%s)."
                  % ("{:,}".format(self.household["income"]), self.household["size"], self.household["fpl_pct"],
                     "stated by the patient" if self.fap else "benchmark default"))

    def hn_near_markup(self, doc, ln):
        l = self.line(doc, ln)
        x = l["unit_price"] / self.markup_rate(doc, ln)
        assert x < 5.0, (self.id, x)
        self.hn("extreme_markup", [(doc, ln)], "%s is %.2fx the Medicare rate, high but under the 5x line." % (l["code"], x))

    # helpers for traps that need a CMS fact at build time
    def mue(self, doc, code):
        m = self.cms.mue("practitioner" if doc == "physician_bill" else "outpatient_hospital", code)
        return m["mue_value"] if m else None

    def ptp(self, doc, a, b):
        return self.cms.ptp("practitioner" if doc == "physician_bill" else "hospital_outpatient", a, b)

    def markup_rate(self, doc, ln):
        l = self.line(doc, ln)
        return self.opps(l["code"]) if doc == "hospital_bill" else self.pfs(l["code"], l["mods"])

    def charity(self, household, income, fap=None):
        self.household = dict(size=household, income=income, fpl_2026=fpl_2026(household),
                              fpl_pct=fpl_percent(income, household))
        self.fap = fap
        return self.household

    def fap_outcome(self, balance):
        f = self.fap or DEFAULT_FAP
        pct = self.household["fpl_pct"]
        if not self.h["is_nonprofit"]:
            return False, 0.0
        if pct <= f["free_care_max_fpl_pct"]:
            return True, r2(balance)
        if pct <= f["discount_max_fpl_pct"]:
            return True, r2(balance * f["discount_pct"] / 100.0)
        return False, 0.0
