"""Fixed CMS lookups for the v3 harness. Reads data/cms_reference.db and data/v3fix_reference.json.

The v2 lookups (medbill_bench/v2/cms.py, medbill_bench/cms_lookup.py) stay as they were so both can be compared.
Inputs are cleaned here, and anything that cannot be resolved raises LookupErr with a message a caller can act on.
"""
import difflib
import json
import os
import re
import unicodedata
from datetime import datetime

from ..cms_lookup import BASE, CMSLookup, D, cents
from ..v2.cms import STATE_NAMES

REFERENCE = os.path.join(BASE, "data", "v3fix_reference.json")
CODE_RE = re.compile(r"^(?:CPT|HCPCS)?[\s:#]*([0-9]{4}[0-9A-Z]|[A-Z][0-9]{4})((?:[\s,\-/]+[0-9A-Z]{2})*)$")
STATE_TO_ABBR = {v: k for k, v in STATE_NAMES.items()}
STATE_TO_ABBR.update({"HAWAII": "HI", "GUAM": "GU", "WASHINGTON DC": "DC", "WASHINGTON D C": "DC", "D C": "DC", "US VIRGIN ISLANDS": "VI", "U S VIRGIN ISLANDS": "VI",
                      "AMERICAN SAMOA": "AS", "NORTHERN MARIANA ISLANDS": "MP"})
# Trade names. Only names printed on a benchmark bill next to the CCN of the CMS row are allowed here.
HOSPITAL_ALIASES = {"ATRIUM HEALTH WAKE FOREST BAPTIST": ("340047", "Trade name printed on a bill whose CCN, street address and phone are those of this CMS row.")}


class LookupErr(LookupError):
    """A bad or unresolvable input. `info` is merged into the error object."""
    def __init__(self, msg, **info):
        super().__init__(msg)
        self.info = info


def norm(s):
    """Upper case, no accents or punctuation, single spaces. ST. MARY'S -> ST MARYS."""
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().upper()
    s = re.sub(r"['`]", "", s.replace("&", " AND "))
    return re.sub(r"\s+", " ", re.sub(r"[^A-Z0-9]+", " ", s)).strip()


def squash(s):
    return norm(s).replace(" ", "")


def parse_code(raw, modifiers=None):
    """'99284-25' -> ('99284', ['25']). Modifiers passed separately are added. Raises on anything that is not one code."""
    m = CODE_RE.match(str(raw if raw is not None else "").strip().upper())
    if not m:
        raise LookupErr("%r is not a HCPCS/CPT code. Pass one five-character code such as 99284, with or without modifiers (99284-25)." % (raw,))
    return m.group(1), list(dict.fromkeys(re.findall(r"[0-9A-Z]{2}", m.group(2)) + parse_modifiers(modifiers)))


def parse_modifiers(raw):
    if raw is None:
        return []
    parts = raw if isinstance(raw, (list, tuple)) else re.split(r"[\s,\-/;]+", str(raw))
    out = [str(p).strip().upper() for p in parts if p is not None and str(p).strip()]
    bad = [p for p in out if not re.fullmatch(r"[0-9A-Z]{2}", p)]
    if bad:
        raise LookupErr("%s is not a two-character modifier" % ", ".join(map(repr, bad)))
    return out


def parse_date(raw, field="service_date"):
    for f in ("%Y-%m-%d", "%m/%d/%Y"):
        try:
            return datetime.strptime(str(raw).strip(), f).strftime("%Y-%m-%d")
        except ValueError:
            pass
    raise LookupErr("%s must be a real date written YYYY-MM-DD, got %r" % (field, raw))


def parse_state(raw):
    s = norm(raw)
    if s in STATE_NAMES or s in ("GU", "AS", "MP"):
        return s
    if s in STATE_TO_ABBR:
        return STATE_TO_ABBR[s]
    raise LookupErr("unknown state %r. Use a 2-letter code or the full state name." % (raw,))


COUNTY_WORDS = r"\b(COUNTY|CNTY|PARISH|BOROUGH|CENSUS AREA|MUNICIPIO|MUNICIPALITY|PLANNING REGION|ISLAND)\b"


def county_key(name):
    """Harris County -> HARRIS, City of Baltimore -> BALTIMORECITY, Prince George's -> PRINCEGEORGES, Saint Clair -> STCLAIR."""
    s = norm(name)
    s = re.sub(r"^(CITY AND COUNTY|COUNTY) OF ", "", s)
    s = re.sub(r"^CITY OF (.+)$", r"\1 CITY", s)
    s = re.sub(r"\bSAINT\b", "ST", s)
    s = re.sub(r"\bSAINTE\b", "STE", s)
    k = re.sub(COUNTY_WORDS, "", s).replace(" ", "")
    return {"MIAMIDADE": "DADE", "ORAGNGE": "ORANGE"}.get(k, k)    # old name of Miami-Dade, and a typo in the CMS file


class CMSv3(CMSLookup):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        with open(REFERENCE) as f:
            self.ref = json.load(f)

    # ---------------------------------------------------------------- codes
    def known_code(self, code):
        return bool(self.con.execute("SELECT 1 FROM opps_addendum_b WHERE hcpcs=?1 UNION ALL SELECT 1 FROM pfs_rvu WHERE hcpcs=?1 UNION ALL SELECT 1 FROM ncci_mue WHERE hcpcs=?1 LIMIT 1", (code,)).fetchone())

    def need_code(self, raw, modifiers=None):
        code, mods = parse_code(raw, modifiers)
        if not self.known_code(code):
            raise LookupErr("code %s is not in the CMS tables (OPPS Addendum B, PFS, MUE). Check it for a typo. This is not an all-clear." % code, hcpcs=code, found=False)
        return code, mods

    # ---------------------------------------------------------------- locality
    def _areas(self, st):
        """[(row, set of county keys or None for the rest of the state)] for one state, DC suburbs moved to their own state."""
        name = STATE_NAMES["HI" if st == "GU" else st] if st in STATE_NAMES or st == "GU" else None
        rows = [dict(r) for r in self.con.execute("SELECT DISTINCT * FROM locality_counties WHERE state=?", (name,))] if name else []
        out = []
        for r in rows:
            if r["counties"].startswith("ALL "):
                out.append((r, None))
            elif st == "DC":
                out.append((r, None))
            else:
                out.append((r, {county_key(p) for p in re.split(r"[,/;]|\bAND\b", r["counties"]) if p.strip()}))
        if st in ("VA", "MD"):
            dc = dict(self.con.execute("SELECT * FROM locality_counties WHERE state='DISTRICT OF COLUMBIA'").fetchone())
            part = next(p for p in dc["counties"].split(";") if p.strip().endswith("IN " + STATE_NAMES[st]))
            out.append((dc, {county_key(p) for p in re.split(r",|\bAND\b", part.replace("IN " + STATE_NAMES[st], ""))}))
        return out

    def _real_counties(self, st):
        """Key -> printable name, from the Census list and the CMS hospital table."""
        names = {county_key(r[0]): r[0] for r in self.con.execute("SELECT DISTINCT county FROM hospitals WHERE state=?", (st,)) if r[0]}
        for c in self.ref["counties"].get(st, []):
            # Virginia's independent cities are printed as "Alexandria city"
            names[county_key(c)] = c
        return names

    def locality_for(self, state, county=None):
        """GPCI row plus how the county was matched. Never falls back to the rest of the state without being sure."""
        st = parse_state(state)
        areas = self._areas(st)
        if not areas:
            raise LookupErr("the CMS 2027 locality file has no row for %s, so no physician rate can be given" % st)
        how = "the whole area is one Medicare locality, no county needed"
        distinct = {(r["mac"], r["locality_number"]) for r, _ in areas}
        if len(distinct) == 1:
            pick = areas[0][0]
        else:
            named = sorted({n for _, ks in areas if ks for n in ks})
            real = self._real_counties(st)
            show = [real.get(n, n) for n in named]
            if not str(county or "").strip():
                raise LookupErr("county is required in %s, because its Medicare localities differ" % st, counties_with_their_own_locality=show)
            key = county_key(county)
            if key not in named and key not in real and (key + "CITY" in named or key + "CITY" in real):
                key += "CITY"                       # Alexandria and Norfolk, VA exist only as independent cities
            pick = next((r for r, ks in areas if ks and key in ks), None)
            if pick:
                how = "county named in the CMS locality file"
            elif key in real:
                pick = next(r for r, ks in areas if ks is None)
                how = "a real county that CMS does not list by name, so it is in the rest-of-state locality"
            else:
                near = difflib.get_close_matches(key, list(set(real) | set(named)), 3, 0.75)
                more = dict(did_you_mean=[real.get(n, n) for n in near]) if near else dict(valid_counties=sorted(set(real.values())))
                raise LookupErr("county %r was not found in %s. No rate was guessed." % (county, st), counties_with_their_own_locality=show, **more)
        g = self.con.execute("SELECT * FROM gpci WHERE mac=? AND locality_number=?", (pick["mac"], pick["locality_number"])).fetchone()
        return dict(g, county_match=how, requested_state=st)

    # ---------------------------------------------------------------- physician fee schedule
    def pfs_row(self, code, mod=""):
        r = self.con.execute("SELECT * FROM pfs_rvu WHERE hcpcs=? AND modifier=?", (code, mod)).fetchone()
        return dict(r) if r else None

    def split_codes(self, code):
        """Separate read-only and tracing-only codes of a whole-test code (PC/TC indicator 4), proven from the RVUs.

        The read-only code must be the only one in the family with indicator 2 and the same work RVU. The tracing-only
        code must have indicator 3, and the two totals must add up to the whole-test total."""
        g = self.pfs_row(code)
        if not g or g["pctc_ind"] != "4" or not g["work_rvu"]:
            return None, None
        fam = [dict(r) for r in self.con.execute("SELECT * FROM pfs_rvu WHERE hcpcs LIKE ? AND modifier='' AND status_code='A' AND pctc_ind IN ('2','3')", (code[:3] + "%",))]
        reads = [r for r in fam if r["pctc_ind"] == "2" and abs(r["work_rvu"] - g["work_rvu"]) < 1e-6]
        if len(reads) != 1:
            return None, None
        tech = [r["hcpcs"] for r in fam if r["pctc_ind"] == "3" and abs(r["nonfac_total_rvu"] + reads[0]["nonfac_total_rvu"] - g["nonfac_total_rvu"]) < 0.005]
        return reads[0]["hcpcs"], tech[0] if len(tech) == 1 else None

    def pfs_amount(self, row, pe, loc):
        return cents((D(row["work_rvu"] or 0) * D(loc["pw_gpci_with_floor"]) + D(pe or 0) * D(loc["pe_gpci"]) + D(row["mp_rvu"] or 0) * D(loc["mp_gpci"])) * D(self.cf))

    # ---------------------------------------------------------------- NCCI
    def ptp_rows(self, edit_type, a, b):
        q = "SELECT column1, column2, modifier_indicator, effective_date, deletion_date, active_2027q1 FROM ncci_ptp WHERE edit_type=? AND column1=? AND column2=? ORDER BY effective_date"
        rows = self.con.execute(q, (edit_type, a, b)).fetchall()
        if a != b:
            rows += self.con.execute(q, (edit_type, b, a)).fetchall()
        return [dict(r) for r in rows]

    # ---------------------------------------------------------------- hospitals
    def _hosp_index(self):
        if not hasattr(self, "_hosp"):
            fix = lambda s: re.sub(r"\bSAINT\b", "ST", norm(s))
            self._hosp = [(dict(r), fix(r["facility_name"]), fix(r["city"])) for r in self.con.execute("SELECT * FROM hospitals")]
        return self._hosp

    def find_hospitals(self, name=None, state=None, city=None, ccn=None):
        """[(rank, reason, row)] best first. Rank 0 CCN, 1 exact name, 2 alias, 3 starts with, 4 phrase, 5 all words."""
        idx, fix = self._hosp_index(), lambda s: re.sub(r"\bSAINT\b", "ST", norm(s))
        if ccn is not None and str(ccn).strip():
            c = re.sub(r"[^0-9A-Z]", "", str(ccn).upper())
            c = c.zfill(6) if c.isdigit() else c
            return [(0, "CCN", h) for h, _, _ in idx if h["facility_id"] == c]
        q, st, ct = fix(name), parse_state(state) if str(state or "").strip() else None, fix(city)
        if len(re.sub(r"[^A-Z0-9]", "", q)) < 3 and not (ct and not q):
            raise LookupErr("give at least 3 letters of the hospital name, a city, or the CCN. Wildcards are not supported.")
        if not q and not st:
            raise LookupErr("a city search needs the state too")
        alias, out = HOSPITAL_ALIASES.get(q), []
        for h, n, c in idx:
            if (st and h["state"] != st) or (ct and c != ct):
                continue
            if not q:
                out.append((3, "city", h))
            elif n == q:
                out.append((1, "exact name", h))
            elif alias and h["facility_id"] == alias[0]:
                out.append((2, "known trade name. " + alias[1], h))
            elif n.startswith(q + " "):
                out.append((3, "name starts with the query", h))
            elif " %s " % q in " %s " % n or (" " not in q and q in n):
                out.append((4, "name contains the query", h))
            elif set(q.split()) <= set(n.split()):
                out.append((5, "all words appear in the name", h))
        return sorted(out, key=lambda x: (x[0], x[2]["facility_name"], x[2]["facility_id"]))

    def near_hospitals(self, name, state=None, city=None):
        """Weak suggestions when nothing matched: most shared uncommon words first."""
        skip = {"HOSPITAL", "MEDICAL", "CENTER", "HEALTH", "SYSTEM", "THE", "OF", "AND", "REGIONAL"}
        q = set(norm(name).split()) - skip
        st = parse_state(state) if str(state or "").strip() else None
        hits = [(len(q & set(n.split())), h) for h, n, c in self._hosp_index() if (not st or h["state"] == st) and (not city or c == norm(city))]
        return [h for k, h in sorted(hits, key=lambda x: (-x[0], x[1]["facility_name"])) if k][:5]
