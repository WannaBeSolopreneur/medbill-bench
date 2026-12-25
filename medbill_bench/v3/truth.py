"""CMS facts for v3 ground truth, read from data/cms_reference.db without the v2 lookup bugs.

Same database, same formulas. What differs from CMSv2:
  * locality_for   resolves the county properly and raises when it cannot
  * opps_rate      when payment_rate is blank, uses relative_weight x the OPPS conversion factor (both from the table)
  * ptp_on         uses edits in effect on the date of service (effective_date and deletion_date)
  * pfs_rate       never swaps a 26 or TC request for the global row
  * fpl_pct        is not rounded to one decimal before a cutoff is applied
"""
import re

from ..cms_lookup import cents, split_modifiers
from ..v2.cms import CMSv2, STATE_NAMES
from ..v2.constants import fpl_2026
from .constants import READ_ONLY_CODE

DC_SUBURBS = {"VIRGINIA": {"ALEXANDRIA CITY", "ARLINGTON", "FAIRFAX", "FAIRFAX CITY", "FALLS CHURCH CITY"},
              "MARYLAND": {"MONTGOMERY", "PRINCE GEORGES"}}


def squash(s):
    return re.sub(r"[^A-Z]", "", str(s or "").upper())


def fpl_exact(income, household):
    return 100.0 * float(income) / fpl_2026(household)


class CMSTruth(CMSv2):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        # The OPPS conversion factor is implied by every priced row (payment_rate / relative_weight).
        # Heavy rows give the most digits, because payment_rate is rounded to the cent.
        rows = self.con.execute("SELECT payment_rate, relative_weight FROM opps_addendum_b WHERE payment_rate>300 AND relative_weight>0").fetchall()
        ks = sorted(r[0] / r[1] for r in rows)
        self.opps_cf = round(ks[len(ks) // 2], 3)

    # ---------------------------------------------------------------- locality
    def locality_for(self, state, county=None):
        st = STATE_NAMES.get(str(state).upper(), str(state).upper())
        cty = squash(county)
        cty = {"MIAMIDADE": "DADE"}.get(cty, cty)
        if cty in {squash(x) for x in DC_SUBURBS.get(st, ())}:
            st, cty = "DISTRICT OF COLUMBIA", ""
        rows = [dict(r) for r in self.con.execute("SELECT * FROM locality_counties WHERE state=?", (st,))]
        if not rows:
            raise LookupError("no Medicare locality rows for %r" % state)
        pick = None
        if len(rows) == 1:
            pick = rows[0]
        else:
            if not cty:
                raise LookupError("county is required in %s" % st)
            for r in rows:
                if "ALL " in r["counties"]:
                    continue
                parts = {squash(re.sub(r"\bCNTY\b", "", p)) for p in re.split(r",|/|\bAND\b", r["counties"])}
                # the CMS file spells Orange County, CA as "ORAGNGE"
                parts = {"ORANGE" if p == "ORAGNGE" else p for p in parts}
                if cty in parts:
                    pick = r
                    break
            if pick is None:
                known = self.con.execute("SELECT 1 FROM hospitals WHERE state=? AND REPLACE(REPLACE(UPPER(county),' ',''),'.','')=? LIMIT 1",
                                         (str(state).upper(), cty)).fetchone()
                if not known:
                    raise LookupError("county %r not found in %s" % (county, st))
                pick = next(r for r in rows if r["counties"].startswith("ALL "))
        g = self.con.execute("SELECT * FROM gpci WHERE mac=? AND locality_number=?", (pick["mac"], pick["locality_number"])).fetchone()
        return dict(g, fee_schedule_area=pick["fee_schedule_area"])

    # ---------------------------------------------------------------- rates
    def opps_rate(self, hcpcs):
        r = super().opps_rate(hcpcs)
        if r:
            return dict(r, derived=False)
        row = self.con.execute("SELECT * FROM opps_addendum_b WHERE hcpcs=?", (hcpcs,)).fetchone()
        if row and row["payment_rate"] is None and row["relative_weight"]:
            return dict(rate=cents(row["relative_weight"] * self.opps_cf), derived=True, source="CMS OPPS Addendum B (October 2026)",
                        detail="payment_rate blank in the database, relative weight %s x conversion factor %s" % (row["relative_weight"], self.opps_cf))
        return None

    def pfs_rate(self, hcpcs, modifier=None, locality_name=None, state=None, setting="facility"):
        comp = {"26", "TC"} & set(split_modifiers(modifier))
        if comp:
            m = comp.pop()
            if not self.con.execute("SELECT 1 FROM pfs_rvu WHERE hcpcs=? AND modifier=?", (hcpcs, m)).fetchone():
                if m == "26" and hcpcs in READ_ONLY_CODE:
                    return super().pfs_rate(READ_ONLY_CODE[hcpcs], None, locality_name, state, setting)
                return None
        return super().pfs_rate(hcpcs, modifier, locality_name, state, setting)

    # ---------------------------------------------------------------- NCCI on the date of service
    def ptp_on(self, edit_type, a, b, dos):
        q = ("SELECT column1, column2, modifier_indicator, effective_date, deletion_date, active_2027q1 FROM ncci_ptp "
             "WHERE edit_type=? AND column1=? AND column2=? AND effective_date<=? AND (deletion_date IS NULL OR deletion_date>=?) AND modifier_indicator IN (0,1)")
        out = []
        for x, y in ((a, b), (b, a)):
            out += [dict(r) for r in self.con.execute(q, (edit_type, x, y, dos, dos))]
        return out
