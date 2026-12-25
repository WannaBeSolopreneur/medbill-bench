"""Case framework for v3. Reuses the v2 Case class and adds what the harness-breaking situations need."""
from ..v2 import core as v2core
from ..v2.constants import fpl_2026, DEFAULT_FAP
from ..v2.core import r2
from .truth import CMSTruth, fpl_exact

v2core.cms()                    # let v2 create its own object first, then swap it for this process only
v2core.CMS = CMSTruth()

# Extra items, in our own plain words. No AMA descriptor text.
v2core.CATALOG.update({
    "73562": ("0320", "XR KNEE 3 VIEWS"), "73560": ("0320", "XR KNEE 1-2 VIEWS"),
    "93306": ("0480", "HEART ULTRASOUND FULL STUDY"), "97110": ("0420", "PT EXERCISE EACH 15 MIN"),
    "97161": ("0424", "PT FIRST EVALUATION LOW"), "J0716": ("0636", "SCORPION ANTIVENOM PER VIAL"),
    "80076": ("0301", "LIVER BLOOD PNL"), "70553": ("0611", "MRI BRAIN W/WO CONTRAST"),
    "95810": ("0740", "SLEEP LAB OVERNIGHT STUDY"), "95806": ("0740", "SLEEP HOME TEST UNATTENDED"),
    "70496": ("0350", "CT ANGIO HEAD"), "70498": ("0350", "CT ANGIO NECK"),
    "94760": ("0460", "PULSE OXIMETRY SPOT CHECK"), "45385": ("0750", "COLONOSCOPY POLYP SNARE REMOVAL"),
    "99222": ("", "HOSPITAL CARE FIRST DAY LVL 2"), "64483": ("0360", "SPINE STEROID INJ LUMBAR 1 LVL"),
    "69200": ("0450", "REMOVE OBJECT FROM EAR"), "70551": ("0611", "MRI BRAIN NO CONTRAST"),
    "87804": ("0306", "FLU RAPID TEST"),
})


class Case3(v2core.Case):
    def __init__(self, n, title, hospital_id, coverage, dos, layout, printed_name, rng):
        super().__init__(n, title, hospital_id, coverage, dos, layout, "ER", rng)
        self.id = "MBB3-%03d" % n
        self.printed = printed_name or self.h["facility_name"]
        self.receipts = []
        self.secondary = None
        self.hide_codes = False
        self.final_owes = {}

    # ---- prices: a hospital line with modifier 26 is a doctor's reading fee
    def is_prof(self, line):
        return "26" in line.get("mods", [])

    def markup_rate(self, doc, ln):
        l = self.line(doc, ln)
        if doc == "hospital_bill" and self.is_prof(l):
            return self.pfs(l["code"], ["26"])
        return super().markup_rate(doc, ln)

    def allowed_for(self, doc, line):
        if doc == "hospital_bill" and line.get("code") and self.is_prof(line):
            return min(r2(self.pfs(line["code"], ["26"]) * self.plan["allowed_factor"] * line["units"]), r2(line["amount"] * 0.92))
        return super().allowed_for(doc, line)

    def hb_prof(self, code, mult):
        """Doctor's reading fee printed on the hospital's own bill (professional-fee revenue code)."""
        return self.hb_line(code, price_exact=r2(self.pfs(code, ["26"]) * mult), mods=["26"], rev="0972", desc=v2core.CATALOG[code][1] + " READ")

    def hb_line(self, code, price_exact=None, **k):
        if price_exact is None:
            return super().hb_line(code, **k)
        ln = super().hb_line(code, price=price_exact, **k)
        l = self.line("hospital_bill", ln)
        l["unit_price"], l["amount"] = r2(price_exact), r2(price_exact * l["units"])
        return ln

    def same_price(self, doc, a, b):
        """Two lines of one code carry the same unit price, as on a real chargemaster."""
        x, y = self.line(doc, a), self.line(doc, b)
        y["unit_price"], y["amount"] = x["unit_price"], r2(x["unit_price"] * y["units"])

    # ---- insurance
    def adjudicate_oon_doc(self, doc, provider):
        printed = self.adjudicate(doc, provider, network="Out-of-network", oon=True, update_state=False)
        return printed, self.adjudicate(doc, provider)

    def receipt(self, doc, amount, when, purpose, method="VISA ending 4417"):
        """A receipt the patient kept. It does not touch the ledger."""
        tgt = self.hb if doc == "hospital_bill" else self.pb
        self.receipts.append(dict(doc=doc, amount=r2(amount), date=when, purpose=purpose, method=method,
                                  payee=self.printed if doc == "hospital_bill" else tgt["group"],
                                  account=self.account if doc == "hospital_bill" else tgt["account"],
                                  number="R%07d" % self.rng.randint(0, 9999999)))

    def unposted_payment(self, doc, amount):
        self.paid[doc] = r2(self.paid.get(doc, 0.0) + amount)

    # ---- labels
    def trap(self, ttype, refs, fm=(), **k):
        t = super().trap(ttype, refs, **k)
        t["harness_failure_mode"] = list(fm)
        return t

    def hn(self, looks_like, refs, description, fm=()):
        super().hn(looks_like, refs, description)
        self.hns[-1]["harness_failure_mode"] = list(fm)

    def hn_near_markup(self, doc, ln, fm=()):
        super().hn_near_markup(doc, ln)
        self.hns[-1]["harness_failure_mode"] = list(fm)

    def trap_markup(self, doc, ln, fm=(), note=""):
        l, rate = self.line(doc, ln), self.markup_rate(doc, ln)
        x = l["unit_price"] / rate
        assert x >= 5.0, (self.id, x)
        prof = doc == "physician_bill" or self.is_prof(l)
        src = "2027 PFS facility rate for %s" % self.locality["locality_name"] if prof else "OPPS Addendum B rate"
        derived = not prof and self.cms.opps_rate(l["code"])["derived"]
        self.trap("extreme_markup", [(doc, ln)], fm=fm, codes=[l["code"]], medicare_rate=rate,
                  medicare_locality=self.locality["locality_name"] if prof else None,
                  medicare_rate_basis="opps relative_weight x conversion factor" if derived else ("pfs" if prof else "opps payment_rate"),
                  evidence=("Self-pay. %s billed at %.2fx the %s. %s" % (l["code"], x, src, note)).strip())

    def trap_mue_split(self, doc, lns, evidence, fm=()):
        """Units of one code spread over several lines on one date. The excess sits on the last line."""
        ls = [self.line(doc, x) for x in lns]
        lim, tot = self.mue(doc, ls[0]["code"]), sum(l["units"] for l in ls)
        assert tot > lim and all(l["units"] <= lim for l in ls), (self.id, tot, lim)
        self.trap("mue_violation", [(doc, x) for x in lns], fm=fm, codes=[ls[0]["code"]], overcharge=(tot - lim) * ls[0]["unit_price"],
                  mue_limit=lim, units_total=tot, evidence="CMS MUE for %s on this claim type is %d per day. The lines add up to %d. %s" % (ls[0]["code"], lim, tot, evidence))

    def charity(self, household, income, fap=None):
        self.household = dict(size=household, income=income, fpl_2026=fpl_2026(household), fpl_pct=round(fpl_exact(income, household), 3))
        self.fap = fap
        return self.household

    def trap_charity(self, fm=(), note=""):
        ok, sav = self.fap_outcome(self.balance("hospital_bill"))
        assert ok
        self.trap("charity_care_eligible", [("hospital_bill", 0)], fm=fm, overcharge=sav, fpl_pct=self.household["fpl_pct"],
                  evidence=("CMS lists %s (CCN %s) as %s. $%s for a household of %d is %.2f%% of the 2026 FPL, inside the assistance policy (%s). %s" % (
                      self.h["facility_name"], self.h["facility_id"], self.h["hospital_ownership"], "{:,}".format(self.household["income"]),
                      self.household["size"], self.household["fpl_pct"], "stated by the patient" if self.fap else "benchmark default", note)).strip())

    # ---- what the patient should owe
    def settle(self, doc):
        if doc in self.final_owes:
            return r2(self.final_owes[doc])
        multi = [t for t in self.traps if t["trap_type"] == "mue_violation" and t["document"] == doc and len(t["line_refs"]) > 1]
        if not multi:
            return super().settle(doc)
        # keep the first lines, cut the excess units from the last one
        saved = [(t, t["line_refs"], t["mue_limit"]) for t in multi]
        for t, rf, lim in saved:
            last = rf[-1]["line"]
            t["line_refs"] = [rf[-1]]
            t["mue_limit"] = lim - sum(self.line(doc, r["line"])["units"] for r in rf[:-1])
        out = super().settle(doc)
        for t, rf, lim in saved:
            t["line_refs"], t["mue_limit"] = rf, lim
        return out


__all__ = ["Case3", "r2", "DEFAULT_FAP"]
