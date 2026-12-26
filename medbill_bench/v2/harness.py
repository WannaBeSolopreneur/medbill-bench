"""MedBill Bench v2 grounding toolset (agentic tool harness).

Unlike v1, this harness does NOT parse the bill or decide traps. It gives a model deterministic,
read-only lookups against data/cms_reference.db and the official 2026 HHS poverty guidelines.
The model must read every document, reconcile bill vs EOB vs physician bill vs GFE / consent form vs
the patient's own intake note, infer missing codes from chargemaster text, and decide.

Tools (OpenAI function-calling schemas in TOOL_SCHEMAS, dispatch with V2Tools().call(name, args)):
  medicare_rate          OPPS Addendum B facility rate, or 2027 PFS professional rate at a state/county locality
  ncci_ptp_lookup        active Q1 2027 NCCI PTP edits between two codes (practitioner or hospital outpatient)
  mue_lookup             Q1 2027 MUE value and MAI for a code (practitioner or outpatient hospital)
  hospital_lookup        CMS Hospital General Information search (ownership, nonprofit proxy, county)
  medicare_locality      PFS locality for a state + county
  fpl_calculator         2026 HHS poverty guideline and income as % of FPL (48 states + DC)
  adjustment_code_lookup plain-English meaning of a group / CARC / RARC code
"""
import json

from .cms import CMSv2
from .constants import fpl_2026, fpl_percent, CARC, RARC, GROUP_CODES, CODE_SOURCES, FPL_2026_48, FPL_2026_48_ADDITIONAL


def _s(x):
    return str(x).strip().upper() if x is not None else None


class V2Tools:
    def __init__(self, cms=None):
        self.cms = cms or CMSv2()
        self.calls = []

    # ------------------------------------------------------------ tools
    def medicare_rate(self, hcpcs, setting, modifier=None, state=None, county=None, pfs_site="facility"):
        hcpcs = _s(hcpcs)
        if setting == "hospital_outpatient":
            r = self.cms.opps_rate(hcpcs)
            row = self.cms.con.execute("SELECT status_indicator, apc, payment_rate FROM opps_addendum_b WHERE hcpcs=?", (hcpcs,)).fetchone()
            if not r:
                return dict(hcpcs=hcpcs, found=bool(row), payment_rate=None,
                            status_indicator=row["status_indicator"] if row else None,
                            note="No separate OPPS payment rate (packaged, not paid under OPPS, or not found).")
            return dict(hcpcs=hcpcs, found=True, payment_rate=r["rate"], status_indicator=row["status_indicator"], apc=row["apc"],
                        source="CMS OPPS Addendum B, October 2026 (national unadjusted, per unit)")
        if setting == "physician":
            if not state:
                return dict(error="state is required for physician (PFS) rates")
            try:
                r = self.cms.pfs_rate_at(hcpcs, modifier, state, county, pfs_site)
            except LookupError as e:
                return dict(error=str(e))
            if not r:
                return dict(hcpcs=hcpcs, found=False, payment_rate=None, note="No payable 2027 PFS amount (status not A, NA in this setting, or not found).")
            return dict(hcpcs=hcpcs, modifier=modifier, found=True, payment_rate=r["rate"], locality=r["locality_name"],
                        source=r["source"], detail=r["detail"])
        return dict(error="setting must be 'hospital_outpatient' or 'physician'")

    def ncci_ptp_lookup(self, code_a, code_b, claim_type):
        et = "practitioner" if claim_type == "physician" else "hospital_outpatient"
        rows = self.cms.ptp(et, _s(code_a), _s(code_b))
        out = []
        for r in rows:
            mi = r["modifier_indicator"]
            out.append(dict(column1=r["column1"], column2=r["column2"], modifier_indicator=mi, effective_date=r["effective_date"],
                            meaning={0: "Never billable together; no modifier allowed.",
                                     1: "Column 2 is bundled unless a modifier (59/XE/XS/XP/XU etc.) is justified by a truly separate site, session or encounter.",
                                     9: "Edit not applicable."}.get(mi, "")))
        return dict(edit_type=et, pair=[_s(code_a), _s(code_b)], active_edits=out,
                    source="CMS NCCI PTP edits v33.0, effective 2027-01-01")

    def mue_lookup(self, hcpcs, claim_type):
        mt = "practitioner" if claim_type == "physician" else "outpatient_hospital"
        m = self.cms.mue(mt, _s(hcpcs))
        if not m:
            return dict(hcpcs=_s(hcpcs), mue_type=mt, found=False)
        return dict(hcpcs=_s(hcpcs), mue_type=mt, found=True, mue_value=m["mue_value"], mai=m["mai_code"], mai_text=m["mai_text"],
                    source="CMS NCCI MUE tables effective 2027-01-01")

    def hospital_lookup(self, name, state=None):
        rows = self.cms.search_hospitals(name, state, limit=8)
        return dict(query=name, state=state, results=[dict(facility_id=r["facility_id"], name=r["facility_name"], city=r["city"],
                                                           state=r["state"], county=r["county"], ownership=r["hospital_ownership"],
                                                           is_nonprofit_501r_proxy=bool(r["is_nonprofit"])) for r in rows],
                    source="CMS Hospital General Information (Provider Data Catalog xubh-q36u)",
                    note="Nonprofit proxy = ownership starting with 'Voluntary non-profit'.")

    def medicare_locality(self, state, county=None):
        try:
            loc = self.cms.locality_for(state, county)
        except LookupError as e:
            return dict(error=str(e))
        return dict(state=state, county=county, locality_name=loc["locality_name"], mac=loc["mac"], locality_number=loc["locality_number"],
                    gpci=dict(work=loc["pw_gpci_with_floor"], pe=loc["pe_gpci"], mp=loc["mp_gpci"]))

    def fpl_calculator(self, household_size, annual_income):
        n = int(household_size)
        return dict(household_size=n, annual_income=float(annual_income), fpl_2026=fpl_2026(n),
                    percent_of_fpl=fpl_percent(annual_income, n),
                    source="HHS 2026 Poverty Guidelines, 48 contiguous states and DC (Federal Register 2026-00755)")

    def adjustment_code_lookup(self, code):
        c = _s(code).replace(" ", "")
        if c in RARC:
            return dict(code=c, kind="RARC", text=RARC[c], source=CODE_SOURCES["rarc"])
        if "-" in c:
            g, n = c.split("-", 1)
            if g == "CO" and n == "18":
                g = "OA"
            return dict(code=c, kind="group+CARC", group=g, group_text=GROUP_CODES.get(g), carc=n, carc_text=CARC.get(n),
                        patient_owes=(g == "PR"), source=CODE_SOURCES["carc"])
        if c in GROUP_CODES:
            return dict(code=c, kind="group", text=GROUP_CODES[c], source=CODE_SOURCES["group"])
        if c in CARC:
            return dict(code=c, kind="CARC", text=CARC[c], source=CODE_SOURCES["carc"])
        return dict(code=c, found=False)

    # ------------------------------------------------------------ dispatch
    def call(self, name, args):
        fn = getattr(self, name, None)
        if fn is None or name.startswith("_") or name == "call":
            res = dict(error="unknown tool %s" % name)
        else:
            try:
                res = fn(**(args or {}))
            except TypeError as e:
                res = dict(error="bad arguments: %s" % e)
        self.calls.append(dict(tool=name, args=args, result=res))
        return res


TOOL_SCHEMAS = [
    {"type": "function", "function": {"name": "medicare_rate", "description": "Medicare rate for a HCPCS/CPT code. setting='hospital_outpatient' returns the OPPS Addendum B per-unit payment rate (use for hospital facility lines). setting='physician' returns the 2027 PFS amount at the provider's state/county locality (use for professional lines; pfs_site 'facility' for ER/hospital services).",
                                        "parameters": {"type": "object", "properties": {"hcpcs": {"type": "string"}, "setting": {"type": "string", "enum": ["hospital_outpatient", "physician"]},
                                                                                        "modifier": {"type": "string"}, "state": {"type": "string"}, "county": {"type": "string"},
                                                                                        "pfs_site": {"type": "string", "enum": ["facility", "nonfacility"]}}, "required": ["hcpcs", "setting"]}}},
    {"type": "function", "function": {"name": "ncci_ptp_lookup", "description": "Active NCCI procedure-to-procedure edits between two codes. claim_type 'hospital' for facility bills, 'physician' for professional bills.",
                                        "parameters": {"type": "object", "properties": {"code_a": {"type": "string"}, "code_b": {"type": "string"}, "claim_type": {"type": "string", "enum": ["hospital", "physician"]}}, "required": ["code_a", "code_b", "claim_type"]}}},
    {"type": "function", "function": {"name": "mue_lookup", "description": "NCCI Medically Unlikely Edit (max units per day) for a code.",
                                        "parameters": {"type": "object", "properties": {"hcpcs": {"type": "string"}, "claim_type": {"type": "string", "enum": ["hospital", "physician"]}}, "required": ["hcpcs", "claim_type"]}}},
    {"type": "function", "function": {"name": "hospital_lookup", "description": "Search CMS Hospital General Information by (partial) name and optional 2-letter state. Returns ownership and the nonprofit (IRS 501(r)) proxy flag.",
                                        "parameters": {"type": "object", "properties": {"name": {"type": "string"}, "state": {"type": "string"}}, "required": ["name"]}}},
    {"type": "function", "function": {"name": "medicare_locality", "description": "Medicare PFS locality and GPCIs for a state and county.",
                                        "parameters": {"type": "object", "properties": {"state": {"type": "string"}, "county": {"type": "string"}}, "required": ["state"]}}},
    {"type": "function", "function": {"name": "fpl_calculator", "description": "2026 HHS poverty guideline (48 contiguous states + DC) and income as a percent of FPL.",
                                        "parameters": {"type": "object", "properties": {"household_size": {"type": "integer"}, "annual_income": {"type": "number"}}, "required": ["household_size", "annual_income"]}}},
    {"type": "function", "function": {"name": "adjustment_code_lookup", "description": "Plain-English meaning of an EOB remark: group+CARC like 'CO-45' or 'PR-204', a bare CARC, a group code, or a RARC like 'M15'.",
                                        "parameters": {"type": "object", "properties": {"code": {"type": "string"}}, "required": ["code"]}}},
]


if __name__ == "__main__":
    t = V2Tools()
    print(json.dumps(t.medicare_rate("99285", "hospital_outpatient"), indent=1))
    print(json.dumps(t.ncci_ptp_lookup("80053", "80048", "hospital"), indent=1))
    print(json.dumps(t.fpl_calculator(4, 65000), indent=1))
