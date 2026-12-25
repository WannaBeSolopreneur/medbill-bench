"""Prompts for v3: the v2 rules with the few clarifications the new situations need. The answer format is unchanged.

Each edit replaces an exact piece of the v2 text, and the import fails if v2 ever changes under it.
"""
import json
import os

from ..v2.prompts import RULES as V2_RULES, TOOLS_ADDENDUM, NAKED_ADDENDUM

EDITS = [
    ("any Good Faith Estimate or consent form, and the patient's own short note.",
     "a second insurer's EOB, any Good Faith Estimate or consent form, any payment receipt, and the patient's own short note."),
    ("or a revised EOB ignored). Report once per bill",
     "a revised EOB ignored, a second insurer's payment ignored, or a payment shown on a receipt that the bill does not credit). Report once per bill"),
    ("clearly higher than what the patient describes and what the bill shows was done.",
     "clearly higher than what the patient describes and what the bill shows was done. The hospital's level and the doctor's level follow different rules and may differ, so a one-level difference alone is not upcoding."),
    ("(for example the hospital bills an X-ray/lab/test and a doctor or outside lab bills the same service globally instead of only the professional component with modifier 26 or the read-only code).",
     "(for example the hospital bills an X-ray/lab/test and a doctor or outside lab bills the same service globally, or bills the technical component TC again, instead of only the professional component with modifier 26 or the read-only code). Cite the line that should not be there."),
    ("an active NCCI PTP pair billed on the same bill and date without a valid bypass (modifier indicator 0, or indicator 1 with no modifier).",
     "an NCCI PTP pair, in effect on the date of service, billed on the same bill and date without a valid bypass. Indicator 0 can never be bypassed, even with modifier 59. Indicator 1 needs a valid modifier (59/X, LT and RT on different sides, or 25 on a visit)."),
    ("(hospital bills use the outpatient-hospital MUE table, physician bills the practitioner table).",
     "(hospital bills use the outpatient-hospital MUE table, physician bills the practitioner table). With adjudication indicator (MAI) 2 or 3, add up all lines of the code for that date and cite all of them. With MAI 1, check each line alone. A 26 line and a TC line of one test are one unit."),
    ("(hospital lines: OPPS Addendum B rate; physician lines: 2027 PFS facility rate at the provider's locality).",
     "(hospital lines: OPPS Addendum B rate; physician lines: 2027 PFS facility rate at the provider's locality). A line with modifier 26, on either bill, is a doctor's read and uses the PFS professional (26) rate, or the read-only code's rate when the code has no 26 rate. If a code has no Medicare rate of its own (packaged items, most labs), do not report it."),
    ("(waivers cannot apply to these);", "(waivers cannot apply to these); an out-of-network hospital billing more than in-network cost sharing for emergency care;"),
    ('"document": "hospital_bill|physician_bill|insurer_eob|insurer_eob_revised"', '"document": "hospital_bill|physician_bill|insurer_eob|insurer_eob_revised|insurer_eob_secondary"'),
    ("minus payments the patient already made;", "after every insurer has paid, minus payments the patient already made (a receipt counts even if the bill does not show it);"),
]


def _apply(text):
    for old, new in EDITS:
        assert text.count(old) == 1, "v2 prompt text changed: %r" % old[:60]
        text = text.replace(old, new)
    return text


RULES = _apply(V2_RULES)


def load_case(case_dir):
    with open(os.path.join(case_dir, "manifest.json")) as f:
        man = json.load(f)
    parts = []
    for d in man["documents"]:
        with open(os.path.join(case_dir, d["text"])) as f:
            parts.append("===== %s =====\n%s" % (d["name"].upper(), f.read().strip()))
    return man["case_id"], "\n\n".join(parts)


def build_messages(case_dir, mode="naked"):
    cid, body = load_case(case_dir)
    return [dict(role="system", content=RULES + (TOOLS_ADDENDUM if mode == "tools" else NAKED_ADDENDUM)),
            dict(role="user", content="Case %s. Documents follow.\n\n%s" % (cid, body))]
