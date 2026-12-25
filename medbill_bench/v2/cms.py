"""Deterministic CMS lookups for v2, built on the v1 CMSLookup (data/cms_reference.db).

Adds locality resolution from (state, county) using the CMS 2027 locality-to-county file
(table locality_counties), so a professional bill's Medicare PFS rate can be priced at the
provider's locality from the hospital's CMS address.
"""
from ..cms_lookup import CMSLookup, DEFAULT_DB, DEFAULT_RULES, split_modifiers, cents

STATE_NAMES = {
    "AL": "ALABAMA", "AK": "ALASKA", "AZ": "ARIZONA", "AR": "ARKANSAS", "CA": "CALIFORNIA", "CO": "COLORADO",
    "CT": "CONNECTICUT", "DE": "DELAWARE", "DC": "DISTRICT OF COLUMBIA", "FL": "FLORIDA", "GA": "GEORGIA",
    "HI": "HAWAII/GUAM", "ID": "IDAHO", "IL": "ILLINOIS", "IN": "INDIANA", "IA": "IOWA", "KS": "KANSAS",
    "KY": "KENTUCKY", "LA": "LOUISIANA", "ME": "MAINE", "MD": "MARYLAND", "MA": "MASSACHUSETTS", "MI": "MICHIGAN",
    "MN": "MINNESOTA", "MS": "MISSISSIPPI", "MO": "MISSOURI", "MT": "MONTANA", "NE": "NEBRASKA", "NV": "NEVADA",
    "NH": "NEW HAMPSHIRE", "NJ": "NEW JERSEY", "NM": "NEW MEXICO", "NY": "NEW YORK", "NC": "NORTH CAROLINA",
    "ND": "NORTH DAKOTA", "OH": "OHIO", "OK": "OKLAHOMA", "OR": "OREGON", "PA": "PENNSYLVANIA", "PR": "PUERTO RICO",
    "RI": "RHODE ISLAND", "SC": "SOUTH CAROLINA", "SD": "SOUTH DAKOTA", "TN": "TENNESSEE", "TX": "TEXAS",
    "UT": "UTAH", "VT": "VERMONT", "VI": "VIRGIN ISLANDS", "VA": "VIRGINIA", "WA": "WASHINGTON",
    "WV": "WEST VIRGINIA", "WI": "WISCONSIN", "WY": "WYOMING",
}


class CMSv2(CMSLookup):
    def __init__(self, db_path=DEFAULT_DB, rules_path=DEFAULT_RULES):
        super().__init__(db_path, rules_path)

    def locality_for(self, state, county=None):
        """Return the gpci row for a state (2-letter or full name) and county name."""
        st = STATE_NAMES.get(str(state).upper(), str(state).upper())
        rows = [dict(r) for r in self.con.execute(
            "SELECT mac, locality_number, fee_schedule_area, counties FROM locality_counties WHERE state=?", (st,))]
        if not rows:
            raise LookupError("no Medicare locality rows for state %r" % state)
        cty = (county or "").strip().upper()
        pick = None
        if cty:
            for r in rows:
                parts = [p.strip().upper() for p in r["counties"].replace(" AND ", ",").split(",")]
                if cty in parts:
                    pick = r
                    break
        if pick is None:
            for r in rows:
                if r["counties"].upper() in ("ALL COUNTIES", "ALL OTHER COUNTIES"):
                    pick = r
                    break
        if pick is None:
            raise LookupError("county %r not matched in %s" % (county, st))
        g = self.con.execute("SELECT * FROM gpci WHERE mac=? AND locality_number=?",
                             (pick["mac"], pick["locality_number"])).fetchone()
        out = dict(g)
        out["fee_schedule_area"] = pick["fee_schedule_area"]
        return out

    def pfs_rate_at(self, hcpcs, modifier=None, state=None, county=None, setting="facility"):
        loc = self.locality_for(state, county)
        r = self.pfs_rate(hcpcs, modifier, loc["locality_name"], loc["state"], setting)
        if r:
            r["locality_name"] = loc["locality_name"]
            r["mac"] = loc["mac"]
            r["locality_number"] = loc["locality_number"]
        return r

    def ptp_pair(self, edit_type, a, b):
        return self.ptp(edit_type, a, b)

    def hospital_row(self, facility_id):
        return self.hospital(facility_id=facility_id)

    def search_hospitals(self, name, state=None, limit=10):
        q = "SELECT * FROM hospitals WHERE UPPER(facility_name) LIKE ?"
        args = ["%" + str(name).upper().strip() + "%"]
        if state:
            q += " AND state=?"
            args.append(str(state).upper())
        q += " ORDER BY facility_name LIMIT ?"
        args.append(int(limit))
        return [dict(r) for r in self.con.execute(q, args)]
