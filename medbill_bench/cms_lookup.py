"""Deterministic lookups against data/cms_reference.db.

Shared by the auditor and the synthetic bill generator so both use exactly the
same Medicare rate, NCCI PTP, MUE and hospital rules.

Rate rules
----------
* cms1500 (professional): 2027 Medicare Physician Fee Schedule, January 2027
  release RVU27A. Allowed amount = [(work RVU x work GPCI) + (PE RVU x PE GPCI)
  + (MP RVU x MP GPCI)] x standard non-QP conversion factor. The work GPCI with
  the statutory 1.0 floor (pw_gpci_with_floor) is used. Facility PE RVUs are used
  for emergency department and hospital visits, non-facility PE RVUs for office
  visits (controlled by bill field pfs_setting).
* ub04 (hospital outpatient facility): OPPS Addendum B payment_rate
  (October 2026 quarterly addendum). Codes with no payment rate (for example
  packaged lab codes with status indicator Q4) have no comparable rate.
* A Medicare rate is only returned when it is a positive dollar amount.
"""
import json
import os
import sqlite3
from decimal import Decimal, ROUND_HALF_UP

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# MEDBILL_CMS_DB points the builders at another copy. The published v2 and v3 datasets were priced from
# data/cms_reference.v2_original.db, so use that copy to rebuild them byte for byte.
DEFAULT_DB = os.environ.get("MEDBILL_CMS_DB") or os.path.join(BASE, "data", "cms_reference.db")
DEFAULT_RULES = os.path.join(BASE, "data", "nsa_501r_rules.json")

REPEAT_MODIFIERS = {"76", "77", "59", "XE", "XS", "XP", "XU"}
NCCI_MODIFIERS = (
    {"59", "XE", "XS", "XP", "XU", "25", "24", "57", "79", "91", "LT", "RT"}
    | {"E%d" % i for i in range(1, 5)}
    | {"F%d" % i for i in range(1, 10)}
    | {"T%d" % i for i in range(1, 10)}
)


def cents(x):
    return float(Decimal(str(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def D(x):
    return Decimal(str(x))


def split_modifiers(mod):
    if mod is None:
        return []
    if isinstance(mod, (list, tuple)):
        parts = list(mod)
    else:
        parts = str(mod).replace(",", " ").replace("-", " ").split()
    return [p.strip().upper() for p in parts if p and p.strip()]


def ncci_edit_type(bill_type):
    return "practitioner" if bill_type == "cms1500" else "hospital_outpatient"


def mue_type(bill_type):
    return "practitioner" if bill_type == "cms1500" else "outpatient_hospital"


class CMSLookup:
    def __init__(self, db_path=DEFAULT_DB, rules_path=DEFAULT_RULES):
        self.con = sqlite3.connect("file:%s?mode=ro" % db_path, uri=True)
        self.con.row_factory = sqlite3.Row
        with open(rules_path) as f:
            self.rules = json.load(f)
        self.gfe_threshold = float(self.rules["no_surprises_act_ppdr"]["threshold_usd_over_good_faith_estimate"])
        self.cf = float(self.con.execute(
            "SELECT conversion_factor FROM conversion_factors WHERE year=2027 AND cf_type='standard_non_qp'"
        ).fetchone()[0])

    # ---------- locality ----------
    def locality(self, locality_name, state=None):
        if not locality_name or str(locality_name).strip().upper() == "NATIONAL":
            return None
        rows = self.con.execute(
            "SELECT * FROM gpci WHERE UPPER(locality_name)=UPPER(?)", (str(locality_name).strip(),)
        ).fetchall()
        if not rows and state:
            rows = self.con.execute(
                "SELECT * FROM gpci WHERE state=? AND locality_number=?", (state, str(locality_name).strip())
            ).fetchall()
        if len(rows) != 1:
            raise LookupError("locality %r not found uniquely in gpci table" % locality_name)
        return dict(rows[0])

    # ---------- Medicare rates ----------
    def pfs_rate(self, hcpcs, modifier=None, locality_name=None, state=None, setting="facility"):
        mods = split_modifiers(modifier)
        pfs_mod = ""
        for m in ("26", "TC"):
            if m in mods:
                pfs_mod = m
        row = self.con.execute(
            "SELECT * FROM pfs_rvu WHERE hcpcs=? AND modifier=?", (hcpcs, pfs_mod)
        ).fetchone()
        if row is None and pfs_mod:
            row = self.con.execute("SELECT * FROM pfs_rvu WHERE hcpcs=? AND modifier=''", (hcpcs,)).fetchone()
            pfs_mod = ""
        if row is None or row["status_code"] != "A":
            return None
        work = row["work_rvu"] or 0.0
        mp = row["mp_rvu"] or 0.0
        if setting == "nonfacility":
            if row["nonfac_na_indicator"] == "NA":
                return None
            pe = row["nonfac_pe_rvu"] or 0.0
        else:
            if row["facility_na_indicator"] == "NA":
                # Diagnostic tests (PC/TC indicator 1, 3 or 4) carry NA in the facility PE
                # column because the facility bills the technical component. The global
                # service is priced with the non-facility PE RVUs.
                if row["nonfac_na_indicator"] == "NA":
                    return None
                pe = row["nonfac_pe_rvu"] or 0.0
                setting = "nonfacility (facility PE NA)"
            else:
                pe = row["facility_pe_rvu"] or 0.0
        loc = self.locality(locality_name, state)
        if loc is None:
            wg, pg, mg, loc_name = 1.0, 1.0, 1.0, "NATIONAL"
        else:
            wg, pg, mg, loc_name = loc["pw_gpci_with_floor"], loc["pe_gpci"], loc["mp_gpci"], loc["locality_name"]
        amt = (D(work) * D(wg) + D(pe) * D(pg) + D(mp) * D(mg)) * D(self.cf)
        amt = cents(amt)
        if amt <= 0:
            return None
        return {
            "rate": amt,
            "source": "2027 Medicare PFS RVU27A (Jan 2027)",
            "detail": "status A, %s PE RVUs, PFS modifier '%s', locality %s, GPCI work %s / PE %s / MP %s, CF %s"
                      % (setting, pfs_mod, loc_name, wg, pg, mg, self.cf),
        }

    def opps_rate(self, hcpcs):
        row = self.con.execute(
            "SELECT status_indicator, apc, payment_rate FROM opps_addendum_b WHERE hcpcs=?", (hcpcs,)
        ).fetchone()
        if row is None or row["payment_rate"] is None or row["payment_rate"] <= 0:
            return None
        return {
            "rate": cents(row["payment_rate"]),
            "source": "CMS OPPS Addendum B (October 2026)",
            "detail": "status indicator %s, APC %s" % (row["status_indicator"], row["apc"]),
        }

    def medicare_rate(self, bill, hcpcs, modifier=None):
        if bill.get("bill_type") == "cms1500":
            return self.pfs_rate(hcpcs, modifier, bill.get("locality_name"), bill.get("state"),
                                 bill.get("pfs_setting") or "facility")
        return self.opps_rate(hcpcs)

    # ---------- NCCI ----------
    def ptp(self, edit_type, a, b):
        """Return active PTP edit rows between codes a and b (either direction)."""
        # Two directional lookups so SQLite uses the (edit_type, column1, column2) index.
        q = ("SELECT column1, column2, modifier_indicator, effective_date FROM ncci_ptp "
             "WHERE edit_type=? AND column1=? AND column2=? AND active_2027q1=1")
        rows = self.con.execute(q, (edit_type, a, b)).fetchall()
        if a != b:
            rows += self.con.execute(q, (edit_type, b, a)).fetchall()
        return [dict(r) for r in rows]

    def mue(self, mtype, hcpcs):
        row = self.con.execute(
            "SELECT mue_value, mai_code, mai_text FROM ncci_mue WHERE mue_type=? AND hcpcs=?", (mtype, hcpcs)
        ).fetchone()
        return dict(row) if row else None

    # ---------- hospitals ----------
    def hospital(self, facility_id=None, name=None, state=None):
        if facility_id:
            row = self.con.execute("SELECT * FROM hospitals WHERE facility_id=?", (str(facility_id),)).fetchone()
            if row:
                return dict(row)
        if name:
            q = "SELECT * FROM hospitals WHERE UPPER(facility_name)=UPPER(?)"
            args = [name]
            if state:
                q += " AND state=?"
                args.append(state)
            rows = self.con.execute(q, args).fetchall()
            if len(rows) == 1:
                return dict(rows[0])
        return None
