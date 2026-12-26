"""CMS values for the v4 rules, read from data/v4_reference.json (built by scripts/build_v4_reference.py). Whole numbers only.

A code or locality that is not in the file stops the rule with OutOfScope. A lookup never answers "nothing found" for a
code it does not hold.
"""
import json
import os

from ..cms_lookup import BASE

PATH = os.path.join(BASE, "data", "v4_reference.json")
with open(PATH, encoding="utf-8") as _f:
    DATA = json.load(_f)
CODES = set(DATA["codes"])


class OutOfScope(ValueError):
    """The facts hold something the rules were not written for. It is an error in the case, never "no finding"."""


def cents(num, den):
    """num/den mills, rounded half up to a whole cent, in mills."""
    return (2 * num + den * 10) // (2 * den * 10) * 10


def need(code):
    if code not in CODES:
        raise OutOfScope("code %s is not in data/v4_reference.json" % code)
    return code


def pfs(code, modifier=""):
    row = DATA["pfs"].get(need(code) + ("-" + modifier if modifier else ""))
    if row is None:
        raise OutOfScope("no fee schedule row for %s %s" % (code, modifier))
    return row


def pfs_amount(code, locality, facility, modifier=""):
    """Medicare fee for one unit in mills: RVUs x GPCIs x conversion factor, rounded once. None if the code has no fee."""
    row = pfs(code, modifier)
    if row["status"] not in ("A", "R", "T"):
        return None
    if locality not in DATA["gpci"]:
        raise OutOfScope("unknown Medicare locality %r" % locality)
    _, w, p, m = DATA["gpci"][locality]
    rvu = row["work"] * w + row["facility_pe" if facility else "nonfacility_pe"] * p + row["malpractice"] * m
    return cents(rvu * DATA["conversion_factor"], 10 ** 6)       # hundredths x thousandths x ten-thousandths = 10^-9 dollars


def opps_rate(code):
    """National unadjusted OPPS rate for one unit in mills, not wage adjusted. None if the code has no rate of its own."""
    return DATA["opps"].get(need(code), [None, None])[1]


def mue(facility, code):
    """(units, adjudication indicator) or None if CMS publishes no limit for the code."""
    v = DATA["mue"]["outpatient_hospital" if facility else "practitioner"].get(need(code))
    return tuple(v) if v else None


def ptp(facility, a, b):
    """(column 1 code, column 2 code, modifier indicator) of the edit active in Q4 2026, or None."""
    edits = DATA["ptp"]["hospital_outpatient" if facility else "practitioner"]
    for x, y in ((need(a), need(b)), (b, a)):
        if x + "|" + y in edits:
            return x, y, edits[x + "|" + y]
    return None


def poverty_guideline(people, region):
    """2026 guideline in mills."""
    t = DATA["poverty"][region]
    if people < 1:
        raise OutOfScope("household of %d" % people)
    return 1000 * (t["by_size"][str(min(people, 8))] + max(0, people - 8) * t["each_additional"])
