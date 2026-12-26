"""Prompts and document loading for MedBill Bench v2 model runs (naked vs tool-assisted)."""
import json
import os

from .constants import TRAP_TYPES

RULES = """You are auditing one patient's medical billing documents. You only see what a real patient has:
the hospital bill, any physician bill, insurer EOB(s), any Good Faith Estimate or consent form, and the patient's own short note.

Report every billing problem of these 11 types and nothing else:
1. eob_balance_billing: a provider bills the patient more than the latest EOB's patient responsibility for that claim (for example a CO-45 write-off never posted, a CO denial billed to the patient, or a revised EOB ignored). Report once per bill, document = the bill. If the provider is out of network, use nsa_violation instead when it applies, never both.
2. eob_oop_max_violation: the EOB itself charges the patient wrongly: cost sharing after the out-of-pocket max was already met, more deductible than remained, or coinsurance computed on the wrong base. Report once, document = insurer_eob. An out-of-network claim that should have had in-network cost sharing is nsa_violation, not this.
3. em_upcoding: an E&M level (ER 99281-99285 or office 99212-99215) clearly higher than what the patient describes and what the bill shows was done.
4. split_bill_duplicate: the same service is billed in full by two different bills (for example the hospital bills an X-ray/lab/test and a doctor or outside lab bills the same service globally instead of only the professional component with modifier 26 or the read-only code). Visits, procedures and surgery normally have both a facility charge and a doctor charge; that is not a duplicate.
5. modifier_59_abuse: modifier 59/XE/XS/XP/XU used to bypass an NCCI pair (modifier indicator 1) when the documents show one spot/site/session or service. Cite the line carrying the modifier (you may add the other line of the pair).
6. ncci_unbundling: an active NCCI PTP pair billed on the same bill and date without a valid bypass (modifier indicator 0, or indicator 1 with no modifier). Cite the column-2 line (you may add the column-1 line). Codes may be missing from hospital lines; get them from the EOB or infer them.
7. mue_violation: units for a code on one date above the CMS MUE (hospital bills use the outpatient-hospital MUE table, physician bills the practitioner table).
8. duplicate_charge: the same item charged twice on one bill with no offsetting credit/reversal. Late postings can carry a later date than the visit. Cite the extra line (you may add the original).
9. extreme_markup: for a self-pay/uninsured bill only, a line billed at 5x or more of the Medicare rate (hospital lines: OPPS Addendum B rate; physician lines: 2027 PFS facility rate at the provider's locality). Report medicare_rate per unit. Never flag insured bills (CO-45 applies).
10. nsa_violation: No Surprises Act problem: an out-of-network emergency or ancillary provider (emergency medicine, anesthesiology, pathology, radiology, neonatology, assistant surgeon, hospitalist, intensivist, lab) at an in-network facility billing more than in-network cost sharing (waivers cannot apply to these); a non-ancillary OON provider without valid notice and consent (separate form, signed at least 72 hours ahead when scheduled that far ahead); or a self-pay provider/facility bill at least $400 above its own Good Faith Estimate. Report once per offending bill, document = that bill.
11. charity_care_eligible: uninsured/self-pay patient at a hospital that CMS lists as voluntary non-profit (IRS 501(r)), with household income within the hospital's financial assistance limit. Use the 2026 HHS poverty guidelines. If the patient does not state the hospital's limits, use: free care at or below 200% FPL, 50% discount at or below 400% FPL.

Report each problem under one type only: never report the same units as both duplicate_charge and mue_violation, or the same pair as both ncci_unbundling and modifier_59_abuse. Cite only the lines that belong to the problem.

Dollar conventions for overcharge_usd (exact to the cent, each trap measured on its own): eob_balance_billing = bill balance minus what the latest EOB says the patient owes for that claim (after patient payments); eob_oop_max_violation = patient amount printed on the EOB minus the amount recomputed from the EOB's own allowed amounts and benefits, all claims together; duplicate_charge, ncci_unbundling, modifier_59_abuse = the billed charge of the cited line; mue_violation = excess units x unit charge; nsa_violation = balance billed minus in-network cost sharing on the EOB's allowed amount (or, for self-pay, total charges minus that provider's GFE total); charity_care_eligible = the part of the printed balance the policy forgives. Use null for em_upcoding, split_bill_duplicate and extreme_markup.

Many bills contain things that look wrong but are fine (reversed charges, valid modifiers, legitimate high-deductible balances, PR-204 non-covered items, proper 26/TC splits, for-profit hospitals, incomes above the limit, small GFE differences, valid consent forms). Do not flag those. A clean case has no findings.

Return ONLY JSON:
{"case_id": "...", "findings": [{"trap_type": "<one of the 11>", "document": "hospital_bill|physician_bill|insurer_eob|insurer_eob_revised", "line_numbers": [..], "codes": ["..."], "overcharge_usd": number|null, "medicare_rate": number|null, "explanation": "short"}],
 "correct_patient_owes": {"hospital_bill": number, "physician_bill": number|null}}
Line numbers are the LN / # / 24 line numbers printed on that bill. correct_patient_owes is what the patient should actually owe on each bill after every fix:
- insured: correct cost sharing (in-network share when the No Surprises Act applies) on the lines that may stand, dropping the patient share of duplicate, unbundled, modifier-abuse and excess-unit charges, minus payments the patient already made;
- self-pay: the balance minus those same charges, capped at that provider's GFE total when the bill is $400 or more over it, then minus any charity discount. A high markup by itself does not change this number;
- null when it cannot be known: a bill with an upcoded visit, or a doctor bill that should have been read-only (modifier 26)."""

TOOLS_ADDENDUM = """
You have deterministic lookup tools (CMS OPPS/PFS rates, NCCI PTP edits, MUE limits, CMS hospital ownership, Medicare locality, 2026 FPL calculator, CARC/RARC code meanings). The tools do not read the documents for you. Use them to ground every CMS fact you rely on."""

NAKED_ADDENDUM = """
You have no tools. Use your own knowledge of CMS rates, NCCI edits, MUE limits, hospital ownership and poverty guidelines."""


def load_case(case_dir):
    man = json.load(open(os.path.join(case_dir, "manifest.json")))
    parts = []
    for d in man["documents"]:
        txt = open(os.path.join(case_dir, d["text"])).read()
        parts.append("===== %s =====\n%s" % (d["name"].upper(), txt.strip()))
    return man["case_id"], "\n\n".join(parts)


def build_messages(case_dir, mode="naked"):
    cid, body = load_case(case_dir)
    system = RULES + (TOOLS_ADDENDUM if mode == "tools" else NAKED_ADDENDUM)
    user = "Case %s. Documents follow.\n\n%s" % (cid, body)
    return [dict(role="system", content=system), dict(role="user", content=user)]
