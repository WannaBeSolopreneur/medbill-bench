"""Fixed grounding toolset for MedBill Bench v3 (docs/v3_harness_fix_report.md lists every change by audit id).

The v2 harness (medbill_bench/v2/harness.py) is untouched so the two can be compared. Tool names and argument shapes of v2 still
work. New inputs are optional. V3Tools().call never raises: a problem comes back as {"error": ...}.
"""
import inspect
import re
from decimal import Decimal, ROUND_HALF_UP

from . import checks
from .checks import LookupErr, as_list, money, usd, whole
from .cms import CMSv3, norm, parse_code, parse_date, parse_modifiers, parse_state, squash
from .plain_codes import PLAIN, REVENUE, STOP, SYNONYMS

DISTINCT = {"59": "distinct service", "XE": "separate encounter", "XS": "separate body structure", "XP": "different practitioner", "XU": "unusual, non-overlapping service"}
FINER_SITES = {"E1", "E2", "E3", "E4", "TA", "FA"} | {"T%d" % i for i in range(1, 10)} | {"F%d" % i for i in range(1, 10)}
CLAIM_TYPES = {"hospital": "hospital", "facility": "hospital", "outpatient hospital": "hospital", "hospital outpatient": "hospital", "ub04": "hospital", "ub 04": "hospital",
               "physician": "physician", "professional": "physician", "practitioner": "physician", "doctor": "physician", "cms1500": "physician", "cms 1500": "physician"}
SETTINGS = {"hospital outpatient": "hospital_outpatient", "hospital": "hospital_outpatient", "facility": "hospital_outpatient", "physician": "physician", "professional": "physician"}
MI = {0: "0: never billable together. No modifier, not even 59, can override this edit.",
      1: "1: column 2 is bundled into column 1 unless a correct modifier shows a truly separate service.",
      9: "9: the edit does not apply (it was removed as of its start date). Treat it as no edit."}
MAI = {1: "1: checked on each claim line by itself. Do not add lines together.",
       2: "2: checked per date of service. Add up all lines of the code for that date. This is an absolute limit set by policy.",
       3: "3: checked per date of service. Add up all lines of the code for that date. More units can be paid only if records show they were needed."}
# Plain reasons for each OPPS status letter, written by us from CMS Addendum D1 (CY 2026).
STATUS = {
    "A": "Medicare pays this under another fee schedule (such as lab, therapy or ambulance), not OPPS. That schedule is not in this database.",
    "B": "Not accepted by OPPS on a hospital outpatient bill. Another code may be needed.", "C": "Inpatient-only procedure. Not paid as outpatient care.", "D": "Discontinued code.",
    "E1": "Not covered by Medicare on outpatient bills.", "E2": "Not paid because CMS has no price data for it.", "F": "Paid at reasonable cost, not at an OPPS rate.",
    "G": "New drug paid separately.", "H": "New device paid at cost. There is no fixed rate.", "H1": "Pain-relief device paid at cost. There is no fixed rate.",
    "J1": "One payment covers this main service and nearly everything else on the claim.", "J2": "Paid separately, or as one payment for the whole visit when CMS conditions are met.",
    "K": "Drug paid separately.", "K1": "Pain-relief drug paid separately.", "L": "Vaccine paid at reasonable cost, not at an OPPS rate.", "M": "Not billable to the Medicare contractor on this kind of bill.",
    "N": "Packaged. The payment is already inside the payment for the main service, so there is never a separate rate.", "P": "Paid per day in a mental health day program.",
    "Q1": "Paid separately only when no visit or procedure (status S, T or V) is on the same claim. Otherwise it is packaged.", "Q2": "Paid separately only when no status T procedure is on the same claim. Otherwise it is packaged.",
    "Q3": "Paid separately, or inside one combined payment when billed with certain other services.",
    "Q4": "Lab test. Packaged when other hospital services are on the claim. Otherwise paid under the lab fee schedule, which is not in this database.",
    "R": "Blood product paid separately.", "S": "Paid separately, with no cut when several are done.", "S1": "Skin substitute paid separately.", "T": "Paid separately, with a cut for the second and later procedures.",
    "U": "Radiation source paid separately.", "V": "Visit paid separately.", "Y": "Home equipment billed to a different Medicare contractor."}
NO_RATE_RULE = "There is no Medicare rate to compare this line with, so do not call it a markup."
PFS_STATUS = {"C": "priced by the local contractor, no national amount", "X": "not a physician fee schedule service (many labs and ambulance codes)", "E": "excluded by regulation", "N": "not covered by Medicare",
              "B": "always bundled into another service", "I": "not valid for Medicare, another code is used", "M": "a reporting code only", "P": "bundled or excluded", "R": "restricted coverage, not priced here",
              "T": "paid only when nothing else is billed that day, not priced here", "J": "anesthesia, priced with units and time, not priced here"}
MUE_NOTE = "MUE table effective 2027-01-01. It is the only quarter in the database, so a visit in another quarter could have a different limit."
DEFAULT_CUTOFFS = (200, 400)
NO_WORDING = "This is a real published code, but no plain wording is stored for it here."
RECENT = "2025-01-01"     # a call without a date is only decided when the pair did not change after this day


def pick(value, table, field, allowed):
    k = norm(value).lower()
    if k not in table:
        raise LookupErr("%s must be %s, got %r. Nothing was assumed." % (field, " or ".join(repr(a) for a in allowed), value))
    return table[k]


def is_visit(code):
    return code == "G0463" or (code.isdigit() and ("99202" <= code <= "99499" or code in ("92002", "92004", "92012", "92014")))


class V3Tools:
    def __init__(self, cms=None):
        self.cms = cms or CMSv3()
        self.calls = []

    # ------------------------------------------------------------ rates
    def medicare_rate(self, hcpcs, setting, modifier=None, state=None, county=None, pfs_site="facility"):
        setting = pick(setting, SETTINGS, "setting", ("hospital_outpatient", "physician"))
        code, mods = self.cms.need_code(hcpcs, modifier)
        comp = [m for m in mods if m in ("26", "TC")]
        if len(comp) > 1:
            raise LookupErr("a line cannot carry both 26 and TC")
        comp = comp[0] if comp else ""
        return self._opps(code, comp) if setting == "hospital_outpatient" else self._pfs(code, comp, mods, state, county, pfs_site)

    def _opps(self, code, comp):
        row = self.cms.con.execute("SELECT * FROM opps_addendum_b WHERE hcpcs=?", (code,)).fetchone()
        if comp == "26":
            read, _ = self.cms.split_codes(code)
            return dict(hcpcs=code, modifier="26", found=False, payment_rate=None, use_setting="physician", component_code=read,
                        note="Modifier 26 is a doctor's reading fee, not a hospital facility charge, even when it is printed on the hospital bill. The facility rate does not apply. "
                             "Call medicare_rate again with setting='physician', the state and the county%s." % (", and code %s, which is the reading of this test" % read if read else " and modifier='26'"))
        if row is None:
            return dict(hcpcs=code, found=False, payment_rate=None, status_indicator=None, note="This code exists in other CMS tables but is not in OPPS Addendum B (October 2026). " + NO_RATE_RULE)
        si, rate = row["status_indicator"], row["payment_rate"]
        out = dict(hcpcs=code, found=True, payment_rate=round(rate, 2) if rate else None, status_indicator=si, status_meaning=STATUS.get(si, "Status letter not explained by CMS Addendum D1."), apc=row["apc"])
        if not rate:
            return dict(out, note="No separate OPPS rate. %s %s" % (STATUS.get(si, ""), NO_RATE_RULE))
        if comp:
            out.update(modifier=comp, note="The OPPS rate already is the hospital's technical part of the test, so TC does not change it.")
        return dict(out, source="CMS OPPS Addendum B, October 2026 (national unadjusted, per unit)")

    def _pfs(self, code, comp, mods, state, county, site):
        site = pick(site, {"facility": "facility", "nonfacility": "nonfacility", "non facility": "nonfacility", "office": "nonfacility"}, "pfs_site", ("facility", "nonfacility"))
        if not str(state or "").strip():
            raise LookupErr("state is required for physician (PFS) rates")
        loc = self.cms.locality_for(state, county)
        base = dict(hcpcs=code, modifier=comp or None, locality=loc["locality_name"], county_match=loc["county_match"])
        price = lambda r, pe: self.cms.pfs_amount(r, pe, loc)
        whole_row, row = self.cms.pfs_row(code), self.cms.pfs_row(code, comp)
        if whole_row is None:
            return dict(base, found=False, payment_rate=None, note="This code is not in the 2027 physician fee schedule. " + NO_RATE_RULE)
        if comp and row is None:
            read, tech = self.cms.split_codes(code)
            other = read if comp == "26" else tech
            if whole_row["pctc_ind"] == "2":
                why = "%s is already a reading-only code, so 26 does not belong on it. Look it up without a modifier." % code if comp == "26" else "%s is a reading-only code and has no technical part." % code
                other = code if comp == "26" else None
            elif whole_row["pctc_ind"] == "3":
                why = "%s is already the technical part only%s." % (code, ", so a doctor's reading cannot be billed with it" if comp == "26" else ", so TC does not belong on it. Look it up without a modifier")
                other = code if comp == "TC" else None
            elif whole_row["pctc_ind"] == "4":
                why = "%s is a whole-test code and has no %s row. %s" % (code, comp, "The separate code for that part is %s. Look that up." % other if other else "Its separate part code could not be proven from the table.")
            else:
                why = "%s cannot be split into a reading and a technical part, so there is no %s rate." % (code, comp)
            return dict(base, found=False, payment_rate=None, component_code=other, note=why + " The whole-test rate was not used.")
        st = row["status_code"]
        if st != "A":
            return dict(base, found=False, payment_rate=None, status_code=st, note="No physician rate: Medicare status %s, %s. %s" % (st, PFS_STATUS.get(st, "not payable"), NO_RATE_RULE))
        if site == "facility" and row["facility_na_indicator"] == "NA":
            out = dict(base, found=False, payment_rate=None, hospital_is_paid=True)
            if comp == "TC" or row["pctc_ind"] == "3":
                return dict(out, note="No physician rate. In a hospital the technical part (machine and staff) is paid to the hospital, so a doctor cannot also bill it. If the hospital billed this test too, it is billed twice.")
            if row["pctc_ind"] in ("1", "4"):
                read = self.cms.split_codes(code)[0]
                pro = self.cms.pfs_row(read) if read else self.cms.pfs_row(code, "26")
                out["reading_only"] = dict(hcpcs=read or code, modifier=None if read else "26", payment_rate=price(pro, pro["facility_pe_rvu"])) if pro and pro["status_code"] == "A" else None
                return dict(out, component_code=read, note="No whole-test physician rate in a hospital. The hospital is paid for the technical part. The doctor may bill only the reading (see reading_only).")
            return dict(out, note="CMS does not price this service for a doctor in a hospital (facility amount is NA). The hospital is paid for it.")
        if site == "nonfacility" and row["nonfac_na_indicator"] == "NA":
            return dict(base, found=False, payment_rate=None, note="CMS does not price this service in an office (non-facility amount is NA).")
        amt = price(row, row["facility_pe_rvu"] if site == "facility" else row["nonfac_pe_rvu"])
        if amt <= 0:
            return dict(base, found=False, payment_rate=None, note="The relative values are zero, so there is no rate. " + NO_RATE_RULE)
        return dict(base, found=True, payment_rate=amt, pfs_site=site, source="2027 Medicare PFS RVU27A (January 2027 release). It is the only year in the database, so a 2026 visit is compared with 2027 prices.",
                    detail="RVU work %s, practice %s, malpractice %s. GPCI %s / %s / %s. Conversion factor %s." % (
                        row["work_rvu"], row["facility_pe_rvu"] if site == "facility" else row["nonfac_pe_rvu"], row["mp_rvu"], loc["pw_gpci_with_floor"], loc["pe_gpci"], loc["mp_gpci"], self.cms.cf))

    # ------------------------------------------------------------ NCCI pairs
    def ncci_ptp_lookup(self, code_a, code_b, claim_type, service_date=None, modifiers_a=None, modifiers_b=None):
        ct = pick(claim_type, CLAIM_TYPES, "claim_type", ("hospital", "physician"))
        et = "practitioner" if ct == "physician" else "hospital_outpatient"
        (a, ma), (b, mb) = self.cms.need_code(code_a, modifiers_a), self.cms.need_code(code_b, modifiers_b)
        out = dict(edit_type=et, pair=[a, b], modifiers={"code_a": ma, "code_b": mb})
        if a == b:
            return dict(out, active_edits=[], verdict="same_code", note="Pair edits never apply to one code twice. Check for a duplicate charge, and use check_mue_across_lines for the units.")
        rows = self.cms.ptp_rows(et, a, b)
        if service_date is None or not str(service_date).strip():
            dos, rule = None, "NO service_date WAS GIVEN. These are the edits active in 2027 Q1 (on 2027-01-01). Pairs change every quarter, so pass the date on the bill."
            on = [r for r in rows if r["active_2027q1"]]
        else:
            dos = parse_date(service_date)
            rule = "Edits in effect on the service date %s (start date on or before it, and no end date before it)." % dos
            on = [r for r in rows if r["effective_date"] <= dos and (r["deletion_date"] is None or dos <= r["deletion_date"])]
        edits, worst = [], []
        for r in on:
            mi = r["modifier_indicator"]
            e = dict(column1=r["column1"], column2=r["column2"], modifier_indicator=mi, effective_date=r["effective_date"], deletion_date=r["deletion_date"], meaning=MI.get(mi, "not stated"))
            if mi != 9:
                m1, m2 = (ma, mb) if r["column1"] == a else (mb, ma)
                e["denied_line"] = "%s (column 2) is the line that should not be paid" % r["column2"]
                e["modifier_check"] = self._judge(mi, r["column1"], m1, r["column2"], m2)
                worst.append(e["modifier_check"]["result"])
            edits.append(e)
        others = [dict(column1=r["column1"], column2=r["column2"], modifier_indicator=r["modifier_indicator"], effective_date=r["effective_date"], deletion_date=r["deletion_date"]) for r in rows if r not in on]
        out.update(active_edits=[e for e in edits if e["modifier_indicator"] != 9], date_rule=rule, verdict="no_edit_on_this_date" if not worst else worst[0])
        recent = [r for r in rows if r["effective_date"] >= RECENT or (r["deletion_date"] or "") >= RECENT]
        if dos is None and recent:
            out["verdict"] = "depends_on_service_date"       # the pair started or ended lately: do not pretend to know
            out["warning"] = "This pair changed since %s, so the answer depends on the service date. Call again with service_date." % RECENT
        nine = [e for e in edits if e["modifier_indicator"] == 9]
        if nine:
            out["not_applicable_edits"] = nine
        if others:
            out["edits_not_in_effect"] = others
            out["edits_not_in_effect_note"] = "For information only. These do NOT apply on the date used." if dos else "These apply on other dates. Without service_date the tool cannot tell which row governs this bill."
        if dos and dos > "2027-03-31":
            out["warning"] = "The table was published for 2027 Q1. Later changes are not in it."
        return dict(out, source="CMS NCCI PTP edit files v33.0, which list start and end dates")

    @staticmethod
    def _judge(mi, c1, m1, c2, m2):
        if mi == 0:
            has = [m for m in m1 + m2 if m in DISTINCT or m in ("25", "LT", "RT")]
            return dict(result="violation", can_override=False, why="Indicator 0. %s" % ("Modifier %s is on the bill but cannot override it." % ", ".join(has) if has else "No modifier can override it."))
        if mi != 1:
            return dict(result="unclear", can_override=None, why="The indicator is not 0, 1 or 9.")
        side1, side2 = {"LT", "RT"} & set(m1), {"LT", "RT"} & set(m2)
        same = bool(side1) and side1 == side2
        if len(side1) == 1 and len(side2) == 1 and side1 != side2:
            return dict(result="modifier_fits", can_override=True, why="One line is %s and the other %s, so they are opposite sides of the body. That is a valid reason to bill both." % (*side1, *side2))
        if "25" in m2 and is_visit(c2):
            return dict(result="modifier_fits", can_override=True, why="Modifier 25 is on the visit line %s. It is the right modifier for a separate visit on the day of another service." % c2)
        if "25" in m1 and is_visit(c1):
            return dict(result="needs_facts", can_override=None, why="Modifier 25 is on the visit line %s, which is column 1 here. Check that %s was really a separate service." % (c1, c2))
        used = [m for m in m2 + m1 if m in DISTINCT]
        if used:
            why = "Modifier %s (%s) can override this edit, but only if the records show a separate site, visit or session." % (used[0], DISTINCT[used[0]])
            return dict(result="needs_facts", can_override=True, why=why + (" Both lines say %s, so the side is the same and does not support it." % next(iter(side1)) if same else ""))
        sites = [set(m) & FINER_SITES for m in (m1, m2)]
        if all(sites) and sites[0] != sites[1]:
            return dict(result="modifier_fits", can_override=True, why="The lines name different fingers, toes or eyelids.")
        wrong = "Modifier 25 is only for a visit line. " if "25" in m1 + m2 else ""
        return dict(result="violation", can_override=True, why=wrong + ("Both lines are %s, the same side, and no other modifier separates them." % next(iter(side1)) if same else
                    "No modifier on these lines separates the two services.") + " It could only be valid with 59, XE, XS, XP or XU, with LT and RT on opposite sides, or with 25 on a visit line, and records to back it up.")

    # ------------------------------------------------------------ units
    def _mue(self, code, ct):
        return self.cms.mue("practitioner" if ct == "physician" else "outpatient_hospital", code)

    def mue_lookup(self, hcpcs, claim_type):
        ct = pick(claim_type, CLAIM_TYPES, "claim_type", ("hospital", "physician"))
        code, mods = self.cms.need_code(hcpcs)
        mt, m = "practitioner" if ct == "physician" else "outpatient_hospital", self._mue(code, ct)
        out = dict(hcpcs=code, modifiers_ignored=mods, mue_type=mt)
        if not m:
            return dict(out, found=False, note="The code is real but CMS publishes no unit limit for it on this claim type.")
        return dict(out, found=True, mue_value=m["mue_value"], mai=m["mai_code"], mai_text=m["mai_text"], how_to_count=MAI.get(m["mai_code"], "not stated"), per="line" if m["mai_code"] == 1 else "date of service",
                    note=MUE_NOTE, source="CMS NCCI MUE tables effective 2027-01-01")

    def check_mue_across_lines(self, lines, claim_type, service_date=None):
        ct = pick(claim_type, CLAIM_TYPES, "claim_type", ("hospital", "physician"))
        groups, default = {}, parse_date(service_date) if service_date else None
        for i, l in enumerate(as_list(lines, "lines")):
            code, mods = self.cms.need_code(l.get("hcpcs", l.get("code")), l.get("modifiers"))
            day = parse_date(l["service_date"], "lines[%d].service_date" % i) if l.get("service_date") else default
            half = next((m for m in ("26", "TC") if m in mods), "")      # the read and the picture are two halves of one test
            groups.setdefault((code, day, half), []).append((l.get("line", i + 1), whole(l.get("units", 1), "lines[%d].units" % i)))
        if not groups:
            raise LookupErr("lines is empty")
        out = []
        for (code, day, half), ls in groups.items():
            m, units = self._mue(code, ct), [u for _, u in ls]
            r = dict(hcpcs=code, component=half or None, service_date=day or "not given, treated as one date", line_numbers=[n for n, _ in ls], line_units=units, total_units=sum(units))
            if not m:
                out.append(dict(r, passes=None, limit=None, why="CMS publishes no unit limit for this code on this claim type."))
                continue
            lim, mai = m["mue_value"], m["mai_code"]
            excess = sum(max(u - lim, 0) for u in units) if mai == 1 else max(sum(units) - lim, 0)
            why = ("Indicator 1, so each line is checked alone. " + ("Every line is within %d." % lim if not excess else "A line is over %d." % lim) if mai == 1 else
                   "Indicator %s, so all lines on the date are added: %d units against a limit of %d." % (mai, sum(units), lim))
            out.append(dict(r, passes=not excess, limit=lim, mai=mai, excess_units=excess, why=why))
        return dict(mue_type="practitioner" if ct == "physician" else "outpatient_hospital", all_pass=all(r["passes"] is not False for r in out), results=out, note=MUE_NOTE, source="CMS NCCI MUE tables effective 2027-01-01")

    # ------------------------------------------------------------ hospitals and places
    def hospital_lookup(self, name=None, state=None, ccn=None, city=None, limit=25):
        limit = min(whole(limit, "limit", 1), 100)
        hits = self.cms.find_hospitals(name, state, city, ccn)
        show = lambda r, why: dict(facility_id=r["facility_id"], name=r["facility_name"], address=r["address"], city=r["city"], state=r["state"], county=r["county"], telephone=r["telephone"],
                                   ownership=r["hospital_ownership"], is_nonprofit_501r_proxy=bool(r["is_nonprofit"]), **({"match": why} if why else {}))
        rows = [show(r, why) for _, why, r in hits[:limit]]
        best = [r for k, _, r in hits if k == hits[0][0]] if hits else []
        out = dict(query=dict(name=name, state=state, ccn=ccn, city=city), total_matches=len(hits), returned=len(rows), truncated=len(hits) > len(rows), results=rows)
        if not hits:
            out["note_no_match"] = "No match does NOT mean the hospital is missing from CMS. Bills often print a trade name. Search again with the CCN (UB-04 field 57), or with the city and state."
            if str(name or "").strip():
                out["did_you_mean"] = [show(r, None) for r in self.cms.near_hospitals(name, state, city)]
        elif len(best) == 1 and (hits[0][0] <= 2 or len(hits) == 1):
            out["best_match"] = best[0]["facility_id"]
        else:
            mixed = len({bool(r["is_nonprofit"]) for r in best}) > 1
            out["ambiguous"] = "%d hospitals match equally well%s. Do not pick one by name. Use the CCN, city, address or phone on the bill." % (len(best), ", and they do not have the same kind of owner" if mixed else "")
        if ccn and hits and str(name or "").strip() and squash(name) not in squash(hits[0][2]["facility_name"]):
            out["name_check"] = "The CCN belongs to %s. The bill's name differs, which is common with trade names. Compare address and phone." % hits[0][2]["facility_name"]
        return dict(out, source="CMS Hospital General Information (Provider Data Catalog xubh-q36u)", note="Nonprofit proxy = ownership starting with 'Voluntary non-profit'. It does not prove 501(c)(3) status.")

    def medicare_locality(self, state, county=None):
        loc = self.cms.locality_for(state, county)
        return dict(state=loc["requested_state"], county=county, locality_name=loc["locality_name"], mac=loc["mac"], locality_number=loc["locality_number"], county_match=loc["county_match"],
                    gpci=dict(work=loc["pw_gpci_with_floor"], pe=loc["pe_gpci"], mp=loc["mp_gpci"]))

    # ------------------------------------------------------------ poverty level
    def fpl_calculator(self, household_size, annual_income, state=None, cutoffs=None):
        n, inc = whole(household_size, "household_size", 1), money(annual_income, "annual_income")
        if inc < 0:
            raise LookupErr("annual_income cannot be negative")
        st = parse_state(state) if str(state or "").strip() else None
        if st in ("PR", "VI", "GU", "AS", "MP"):
            raise LookupErr("HHS does not set poverty guidelines for %s. Ask the hospital which table its policy uses." % st)
        key = st if st in ("AK", "HI") else "48_states_dc"
        t = self.cms.ref["fpl_2026"][key]
        g = t["by_size"][str(min(n, 8))] + max(n - 8, 0) * t["each_additional"]
        cuts = DEFAULT_CUTOFFS if cutoffs in (None, "", []) else cutoffs if isinstance(cutoffs, (list, tuple)) else re.split(r"[,;\s]+", str(cutoffs).strip())
        res = {}
        for c in cuts:
            p = money(str(c).replace("%", ""), "cutoffs")
            lim = p * g / 100
            res["%g" % p] = dict(at_or_below=inc <= lim, income_limit=usd(lim), over_by=usd(max(inc - lim, Decimal(0))))
        exact = inc * 100 / g
        return dict(household_size=n, annual_income=usd(inc), table={"AK": "Alaska", "HI": "Hawaii"}.get(key, "48 states and DC"), fpl_2026=g, percent_of_fpl=float(exact.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)),
                    cutoffs=res, note=("No state was given, so the table for the 48 states and DC was used. " if st is None else "") + "Each yes or no compares the exact income with the exact limit. Nothing is rounded first."
                    + (" 200 and 400 are only examples. Use the limits in the hospital's own policy." if cuts is DEFAULT_CUTOFFS else ""),
                    source="HHS 2026 Poverty Guidelines (Federal Register 2026-00755)")

    # ------------------------------------------------------------ EOB codes
    def adjustment_code_lookup(self, code):
        ref = self.cms.ref
        c = re.sub(r"[\s_]+", "-", str(code if code is not None else "").strip().upper())
        if not c:
            raise LookupErr("code is empty. Pass one code such as CO-45, PR-204, 197 or M15.")
        m = re.fullmatch(r"(CO|OA|PI|PR)-?([A-Z]?[0-9]{1,3})", c)
        state = lambda e: dict(status=e["status"], **({"stopped_on": e["stop"]} if "stop" in e else {}))
        if m:
            g, n = m.group(1), m.group(2)
            e = ref["carc"].get(n) or ref["carc"].get(n.lstrip("0"))
            who = {"PR": "The plan says the patient owes this.", "CO": "The provider must absorb this. It cannot be billed to the patient.", "PI": "The payer reduced this. It is not assigned to the patient.",
                   "OA": "Not assigned to the patient by this code. Look at the 'you owe' column."}[g]
            out = dict(code="%s-%s" % (g, n), found=bool(e), kind="group+CARC", group=g, group_text=ref["group_codes"][g]["text"], patient_owes=g == "PR", who_pays=who, carc=n)
            if not e:
                return dict(out, carc_text=None, note="CARC %s is not on the published code list. Only the group part is explained." % n)
            out.update(carc_text=e.get("text"), **state(e), source=ref["sources"]["carc"])
            need, notes = e.get("usual_groups"), []
            if not e.get("text"):
                notes.append(NO_WORDING)
            if need and g not in need:
                notes.append("The EOB prints group %s and it is kept as printed. This code normally goes with %s." % (g, " or ".join(need)))
            if notes:
                out["note"] = " ".join(notes)
            return out
        if c in ref["group_codes"]:
            return dict(code=c, found=True, kind="group", text=ref["group_codes"][c]["text"], patient_owes=c == "PR", source=ref["sources"]["group"])
        for kind in ("rarc", "carc"):
            if c in ref[kind]:
                e = ref[kind][c]
                notes = ([] if e.get("text") else [NO_WORDING]) + (["The group letters in front of it (CO, PR, OA, PI) decide who pays."] if kind == "carc" else [])
                return dict(code=c, found=True, kind=kind.upper(), text=e.get("text"), **state(e), source=ref["sources"][kind], **({"note": " ".join(notes)} if notes else {}))
        return dict(code=c, found=False, note="Not a published group, CARC or RARC code. Pass one code at a time, such as CO-45, PR-204, 197 or M15. Plans also print their own local codes.")

    # ------------------------------------------------------------ description to code
    def code_search(self, description=None, revenue_code=None, limit=8):
        words = lambda s: {SYNONYMS.get(w, w) for w in re.findall(r"[a-z]+|[0-9]+", str(s or "").lower().replace("x-ray", "xray").replace("w/wo", "wo").replace("w/", "with "))} - STOP
        q, rev = words(description), re.sub(r"[^0-9]", "", str(revenue_code or ""))
        rev = rev.zfill(4) if len(rev) == 3 else rev
        if not q and not rev:
            raise LookupErr("pass a description, a revenue_code, or both")
        dept = REVENUE.get(rev[:3]) if rev else None
        hits = []
        for code, (r, label, extra) in PLAIN.items():
            have, extra_w = words(label), words(extra)
            got = q & (have | extra_w)
            if q and not got:
                continue
            same = bool(rev) and r[:3] == rev[:3]
            if not q and not same:
                continue
            missed = (have & {"with", "without", "level"}) - q
            hits.append((round(len(got) / len(q), 3) if q else 0.5, same, -len(missed), code, label))
        hits.sort(key=lambda h: (-h[0], -h[1], -h[2], h[3]))
        top = [h for h in hits if h[0] >= 0.5][:whole(limit, "limit", 1)]
        return dict(query=dict(description=description, revenue_code=revenue_code), department=dept, found=bool(top),
                    candidates=[dict(hcpcs=c, plain_label=l, word_match=s, revenue_code_fits=f if rev else None) for s, f, _, c, l in top],
                    note="Candidates only, from our own list of %d common codes. Not finding a code proves nothing. Confirm with an estimate, the EOB or a coded itemized bill." % len(PLAIN))

    # ------------------------------------------------------------ rule checkers
    def check_no_surprises_act(self, coverage, service_type=None, provider_network=None, facility_network=None, provider_specialty=None, consent_signed_at=None, notice_given_at=None, appointment_scheduled_date=None,
                               service_date=None, billed_to_patient=None, in_network_cost_share=None, urgent_unforeseen=None, no_in_network_provider_available=None,
                               good_faith_estimate_total=None, total_billed_charges=None, initial_bill_date=None, today=None):
        a = dict(locals())
        a.pop("self")
        return checks.nsa(self.cms.rules, **a)

    def reconcile_eob_and_payments(self, eob_patient_responsibility, billed_balance, payments=None, secondary_paid=None, secondary_patient_responsibility=None, denials=None):
        return checks.reconcile(eob_patient_responsibility, billed_balance, payments, secondary_paid, secondary_patient_responsibility, denials)

    def recompute_eob_cost_sharing(self, lines, deductible, deductible_met_before, oop_max, oop_met_before, coinsurance_percent, er_copay=None):
        return checks.recompute(lines, deductible, deductible_met_before, oop_max, oop_met_before, coinsurance_percent, er_copay)

    # ------------------------------------------------------------ dispatch
    def call(self, name, args):
        try:
            if name not in TOOL_NAMES:
                res = dict(error="unknown tool %s" % name, tools=sorted(TOOL_NAMES))
            elif args is not None and not isinstance(args, dict):
                res = dict(error="arguments must be an object, got %s" % type(args).__name__)
            else:
                fn = getattr(self, name)
                try:
                    inspect.signature(fn).bind(**(args or {}))
                except TypeError as e:
                    res = dict(error="bad arguments: %s" % e, accepted=list(inspect.signature(fn).parameters))
                else:
                    res = fn(**(args or {}))
        except LookupErr as e:
            res = dict(e.info, error=str(e))
        except Exception as e:
            res = dict(error="bad arguments for %s (%s: %s)" % (name, type(e).__name__, e))
        self.calls.append(dict(tool=name, args=args, result=res))
        return res


def _tool(name, desc, props, required):
    kinds = {"s": {"type": "string"}, "n": {"type": "number"}, "i": {"type": "integer"}, "b": {"type": "boolean"}}
    return {"type": "function", "function": {"name": name, "description": desc, "parameters": {"type": "object", "properties": {k: kinds[v] if isinstance(v, str) else v for k, v in props.items()}, "required": required}}}


def _d(text, kind="string", **k):
    return dict({"type": kind, "description": text}, **k)


_CT = _d("Which bill the lines are on. facility and ub04 also mean hospital. professional, practitioner, doctor and cms1500 also mean physician. Anything else is an error.", enum=["hospital", "physician"])


def _objs(text, props, required):
    return {"type": "array", "description": text, "items": {"type": "object", "properties": props, "required": required}}


TOOL_SCHEMAS = [
    _tool("medicare_rate", "Medicare rate for one code. setting='hospital_outpatient' gives the OPPS rate per unit for a hospital facility line, and explains the status letter when there is no rate. setting='physician' gives the 2027 "
          "physician fee at the state and county. A line with modifier 26, on either bill, is a doctor's reading and needs setting='physician'.",
          dict(hcpcs=_d("One code, with or without modifiers, such as 71046 or 71046-26"), setting=_d("", enum=["hospital_outpatient", "physician"]), modifier="s", state=_d("2-letter code or full name"),
               county=_d("Needed for physician rates in states with more than one locality"), pfs_site=_d("Use facility for ER and hospital services", enum=["facility", "nonfacility"])), ["hcpcs", "setting"]),
    _tool("ncci_ptp_lookup", "NCCI pair edits between two codes on the date of service, which line is denied (column 2), and whether the modifiers on the bill can override the edit. Always pass service_date and the modifiers.",
          dict(code_a="s", code_b="s", claim_type=_CT, service_date=_d("Date of service, YYYY-MM-DD"), modifiers_a=_d("Modifiers on the code_a line, such as 59,RT"), modifiers_b=_d("Modifiers on the code_b line")), ["code_a", "code_b", "claim_type"]),
    _tool("mue_lookup", "CMS unit limit (MUE) for one code, and whether it is checked per line or per date of service.", dict(hcpcs="s", claim_type=_CT), ["hcpcs", "claim_type"]),
    _tool("check_mue_across_lines", "Adds up units of the same code across bill lines on the same date and compares them with the CMS limit, honoring the per-line or per-date rule.",
          dict(lines=_objs("Every bill line of the code(s)", dict(line=_d("Line number", "integer"), hcpcs={"type": "string"}, units={"type": "integer"}, service_date={"type": "string"}, modifiers={"type": "string"}), ["hcpcs", "units"]),
               claim_type=_CT, service_date=_d("Used for lines without their own date")), ["lines", "claim_type"]),
    _tool("hospital_lookup", "Find a hospital in the CMS list: owner type, nonprofit (IRS 501(r)) proxy flag, address. The CCN on the bill is the surest key. A name search ranks exact matches first and says when it is ambiguous or cut off.",
          dict(name="s", state=_d("2-letter code or full name"), ccn=_d("6-character CMS certification number"), city="s", limit=_d("Default 25, at most 100", "integer")), []),
    _tool("medicare_locality", "Medicare physician payment locality and GPCIs for a state and county.", dict(state="s", county="s"), ["state"]),
    _tool("fpl_calculator", "2026 HHS poverty guideline and exact income percent, with a yes or no for each cutoff. Alaska and Hawaii have their own tables, so pass the state.",
          dict(household_size="i", annual_income="n", state="s", cutoffs={"type": "array", "items": {"type": "number"}, "description": "Percent limits in the hospital's policy, such as [200, 400]"}), ["household_size", "annual_income"]),
    _tool("adjustment_code_lookup", "Plain meaning of one EOB code: group plus reason such as CO-45 or PR-204, a reason code alone, a group, or a remark code such as M15. Says whether the patient owes it.", dict(code="s"), ["code"]),
    _tool("code_search", "Candidate codes for a bill line that prints only a description or a revenue code.", dict(description="s", revenue_code="s", limit="i"), []),
    _tool("check_no_surprises_act", "Federal No Surprises Act check. Insured: out-of-network emergency care, out-of-network providers at in-network facilities, air ambulance, and whether a signed consent form counts. Self-pay: bill $400 or more over the Good Faith Estimate.",
          dict(coverage=_d("", enum=["insured", "self_pay"]), service_type=_d("", enum=["emergency", "post_stabilization", "non_emergency", "air_ambulance", "ground_ambulance"]),
               provider_network=_d("Network status of whoever sent the bill", enum=["in-network", "out-of-network", "unknown"]), facility_network=_d("Network status of the hospital", enum=["in-network", "out-of-network", "unknown"]),
               provider_specialty=_d("Such as anesthesiology, hospitalist, assistant surgeon"), consent_signed_at=_d("YYYY-MM-DD HH:MM"), notice_given_at=_d("When the patient got the written notice, YYYY-MM-DD HH:MM. The 72 hours run from this, not from the signature"), appointment_scheduled_date="s", service_date="s", billed_to_patient="n",
               in_network_cost_share="n", urgent_unforeseen="b", no_in_network_provider_available="b", good_faith_estimate_total=_d("Estimate total of this one provider", "number"), total_billed_charges="n",
               initial_bill_date="s", today="s"), ["coverage"]),
    _tool("reconcile_eob_and_payments", "What the patient still owes after the plan, a second insurer and every payment or deposit, and why the bill differs.",
          dict(eob_patient_responsibility=_d("From the newest EOB for this provider", "number"), billed_balance=_d("Balance printed on the bill", "number"),
               payments=_objs("Patient payments and deposits, from receipts and the bill. List each once.", dict(amount={"type": "number"}, kind=_d("payment or deposit"), receipt_number={"type": "string"},
                              credited_on_bill=_d("true if the bill already subtracts it", "boolean"), moved_to_other_account={"type": "boolean"}), ["amount", "credited_on_bill"]),
               secondary_paid=_d("Paid by a second insurer", "number"), secondary_patient_responsibility=_d("What the second insurer's EOB leaves", "number"),
               denials=_objs("Denied amounts on the EOB", dict(code=_d("Such as CO-197"), amount={"type": "number"}), ["code", "amount"])), ["eob_patient_responsibility", "billed_balance"]),
    _tool("recompute_eob_cost_sharing", "Redo deductible, copay, coinsurance and out-of-pocket maximum for one claim and compare with what the EOB printed.",
          dict(lines=_objs("EOB lines in printed order", dict(line={"type": "integer"}, billed={"type": "number"}, allowed={"type": "number"}, er_copay_applies={"type": "boolean"}, denial_code={"type": "string"}, not_covered={"type": "number"},
                           printed_deductible={"type": "number"}, printed_copay={"type": "number"}, printed_coinsurance={"type": "number"}, printed_you_owe={"type": "number"}), ["allowed"]),
               deductible="n", deductible_met_before="n", oop_max="n", oop_met_before="n", coinsurance_percent=_d("Patient share, such as 20", "number"), er_copay="n"),
          ["lines", "deductible", "deductible_met_before", "oop_max", "oop_met_before", "coinsurance_percent"]),
]
TOOL_NAMES = {t["function"]["name"] for t in TOOL_SCHEMAS}
