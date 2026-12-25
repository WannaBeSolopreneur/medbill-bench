"""Constants for MedBill Bench v3 (Harness-Breaker). Trap types are the 11 v2 types, unchanged.

HARNESS_FAILURE_MODES lists each way the v2 lookup harness breaks. The class is one of
  tool_defect                 the tool returns wrong, missing or misleading data
  tool_gap_missing_capability no tool covers the step
  model_reasoning             the tools are fine, the model has to judge
"""
from ..v2.constants import TRAP_TYPES, CMS_LOOKUP_TRAPS, CASE_LEVEL_TRAPS  # noqa: F401

DEFECT, GAP, REASON = "tool_defect", "tool_gap_missing_capability", "model_reasoning"

HARNESS_FAILURE_MODES = {
    "HB01": (DEFECT, "Hospital search misses trade names, punctuation, city and CCN"),
    "HB02": (DEFECT, "Hospital search is cut at 8 rows in A to Z order and mixes ownership types"),
    "HB03": (DEFECT, "Every OPPS rate of $1,000 or more is missing from the database"),
    "HB04": (DEFECT, "One vague note covers packaged, unpaid and unknown codes, and the status letter is not explained"),
    "HB05": (DEFECT, "Modifier 26 or TC is ignored for hospital_outpatient rates"),
    "HB06": (DEFECT, "A missing 26 or TC row silently becomes the global rate"),
    "HB07": (DEFECT, "Global and TC lines in a hospital are priced with the office rate"),
    "HB08": (DEFECT, "A code typed with its modifier returns a false all-clear"),
    "HB09": (GAP, "No tool adds up units over split lines"),
    "HB10": (GAP, "The MUE adjudication indicator is not explained (per line or per day)"),
    "HB11": (DEFECT, "An unknown claim_type silently means hospital"),
    "HB12": (GAP, "No way to go from a description or revenue code to a code"),
    "HB13": (DEFECT, "NCCI edits are filtered to Q1 2027, not to the date of service"),
    "HB14": (GAP, "NCCI output does not judge the modifiers on the bill (LT/RT, 25)"),
    "HB15": (DEFECT, "A county that fails to match silently gets the rest-of-state rate"),
    "HB16": (DEFECT, "Physician rates always fail in most of VA and MD, and in DC and PR"),
    "HB17": (GAP, "No tool for No Surprises Act rules or network status"),
    "HB18": (GAP, "No tool for payments, deposits or a second insurer"),
    "HB19": (REASON, "ER visit level has no lookup and needs judgment"),
    "HB20": (DEFECT, "Percent of poverty level is rounded before the cutoff is applied"),
    "HB21": (DEFECT, "Poverty calculator is wrong for Alaska and Hawaii"),
    "HB22": (DEFECT, "Common bad arguments raise an exception instead of returning an error"),
    "HB23": (DEFECT, "Adjustment code table has 11 codes, returns blank text for the rest and rewrites CO-18"),
    "HB24": (GAP, "No fee schedule for labs, drugs, therapy, anesthesia or ambulance"),
    "HB25": (GAP, "No tool to recompute EOB cost sharing"),
}

# Whole-test code -> read-only code, for a line billed as <whole test>-26 when the PFS has no 26 row.
# The validator proves each pair from pfs_rvu (PC/TC indicator 4 = whole test only, 2 = read only).
READ_ONLY_CODE = {"93000": "93010"}
