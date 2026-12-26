"""Adversarial self-test of the v3 grader and validator: python3 -m medbill_bench.v3.selftest

Adapted from medbill_bench/v2/selftest.py (copied so v2 stays frozen).
Each check tries a way to game the grader, or plants a labeling mistake the validator must catch.
Works in a temporary directory; never writes to the dataset.
"""
import copy
import glob
import json
import os
import shutil
import tempfile

from ..cms_lookup import BASE
from .checks import consent_check, nsa
from .grader import grade
from .validate import consent_valid, validate

DS = os.path.join(BASE, "dataset_v3")
GT = {}
for _p in sorted(glob.glob(os.path.join(DS, "cases", "MBB3-*", "ground_truth.json"))):
    with open(_p) as _f:
        _g = json.load(_f)
    GT[_g["case_id"]] = _g


def perfect(gt):
    out = []
    for t in gt["traps"]:
        doc = t["document"]
        out.append(dict(trap_type=t["trap_type"], document=doc, line_numbers=[r["line"] for r in t["line_refs"] if r["document"] == doc],
                        codes=t["codes"], overcharge_usd=t["overcharge_usd"], medicare_rate=t["medicare_rate"]))
    return dict(case_id=gt["case_id"], findings=out, correct_patient_owes=gt["correct_patient_owes"])


def run(change, strict=False, raw=False):
    with tempfile.TemporaryDirectory() as td:
        for cid, gt in GT.items():
            p = change(perfect(copy.deepcopy(gt)), gt)
            if p is not None:
                with open(os.path.join(td, cid + ".json"), "w") as f:
                    f.write(p if raw else json.dumps(p))
        return grade(td, DS, strict)


def each(fn):
    """Apply fn to every finding."""
    def change(p, gt):
        for f in p["findings"]:
            fn(f, gt)
        return p
    return change


def grader_checks():
    n_lines = {}
    for cid in GT:
        with open(os.path.join(DS, "structured", cid + ".json")) as f:
            n_lines[cid] = len(json.load(f)["payload"]["hospital_bill"]["lines"])
    r = run(lambda p, g: p, strict=True)
    yield "perfect answers score 1.0 everywhere", (r["micro"]["f1"], r["fully_reconciled_case_rate"], r["hard_negative_resistance_rate"], r["clean_control_pass_rate"],
                                                   r["patient_balance_reconciliation"]["rate_exact"], r["overcharge_accuracy"]["rate_exact"]) == (1.0,) * 6
    r = run(lambda p, g: None)
    yield "missing files earn nothing", (r["exact_case_match_rate"], r["hard_negative_resistance_rate"], r["clean_control_pass_rate"]) == (0.0, 0.0, 0.0)
    r = run(lambda p, g: '"not an object"', raw=True)
    yield "malformed files earn nothing", r["missing_or_invalid_predictions"] == len(GT) and r["exact_case_match_rate"] == 0.0
    r = run(lambda p, g: dict(p, case_id="MBB3-999"))
    yield "answers for another case earn nothing", r["micro"]["tp"] == 0

    line_types = {"em_upcoding", "modifier_59_abuse", "ncci_unbundling", "mue_violation", "duplicate_charge", "extreme_markup", "split_bill_duplicate"}
    r = run(each(lambda f, g: f.update(line_numbers=list(range(1, 40)))))
    yield "citing every line matches no line-level trap", all(r["per_type"][t]["tp"] == 0 for t in line_types)
    r = run(each(lambda f, g: f.update(line_numbers=[])), strict=True)
    yield "strict mode needs line numbers", all(r["per_type"][t]["tp"] == 0 for t in line_types)
    r = run(each(lambda f, g: f.pop("document")))
    two = sum(1 for g in GT.values() if "physician_bill" in g["documents"] for t in g["traps"] if t["trap_type"] not in ("eob_oop_max_violation", "charity_care_eligible"))
    yield "no document: only resolvable when a single document is possible", r["micro"]["fn"] == two
    r = run(lambda p, g: dict(p, findings=p["findings"] * 2))
    yield "repeating findings costs precision", r["micro"]["precision"] == 0.5
    r = run(lambda p, g: dict(p, findings=p["findings"] + ["junk", {"trap_type": "other"}]))
    yield "junk findings are false positives", r["micro"]["fp"] == 2 * len(GT) and r["clean_control_pass_rate"] == 0.0

    def with_original(p, g):
        for f, t in zip(p["findings"], g["traps"]):
            f["line_numbers"] += [x["line"] for x in t["context_refs"]]
        return p
    yield "citing the pair's other line is accepted", run(with_original, strict=True)["micro"]["f1"] == 1.0

    def original_only(p, g):
        for f, t in zip(p["findings"], g["traps"]):
            if t["context_refs"]:
                f["line_numbers"] = [x["line"] for x in t["context_refs"]]
        return p
    r = run(original_only)
    yield "duplicate copies are interchangeable, code-pair lines are not", r["per_type"]["duplicate_charge"]["f1"] == 1.0 and r["per_type"]["ncci_unbundling"]["tp"] == 0

    def bait(lines):
        def change(p, g):
            for h in g["hard_negatives"]:
                p["findings"].append(dict(trap_type=h["looks_like"], document=h["document"],
                                          line_numbers=[x["line"] for x in h["line_refs"] if x["document"] == h["document"]] if lines else []))
            return p
        return change
    yield "taking the bait fails every hard negative", run(bait(True))["hard_negative_resistance_rate"] == 0.0
    yield "omitting line numbers does not dodge a hard negative", run(bait(False))["hard_negative_resistance_rate"] == 0.0

    r = run(each(lambda f, g: f.update(overcharge_usd=(f["overcharge_usd"] or 0) + 1.01)))
    yield "dollars off by $1.01 are wrong, and nulls must stay null", r["overcharge_accuracy"]["within_tolerance"] == 0 and r["overcharge_accuracy"]["nonnull_where_null"] > 0
    r = run(each(lambda f, g: f.update(overcharge_usd=float("nan"), medicare_rate=float("inf"))))
    yield "NaN and infinity never count", r["overcharge_accuracy"]["within_tolerance"] == 0 and r["medicare_rate_accuracy"]["within_2pct"] == 0
    r = run(lambda p, g: dict(p, correct_patient_owes=g["billed_balances"]))
    yield "echoing the printed balance is not reconciliation", r["patient_balance_reconciliation"]["rate"] < 0.6
    r = run(each(lambda f, g: f.update(overcharge_usd=None if f["overcharge_usd"] is None else "${:,.2f}".format(f["overcharge_usd"]))))
    yield "money strings are accepted", r["overcharge_accuracy"]["rate_exact"] == 1.0


def edit(cid, ds, fn):
    paths = [os.path.join(ds, "cases", cid, "ground_truth.json"), os.path.join(ds, "structured", cid + ".json")]
    data = []
    for p in paths:
        with open(p) as f:
            data.append(json.load(f))
    fn(*data)
    for p, v in zip(paths, data):
        with open(p, "w") as f:
            json.dump(v, f)


def drop(ttype):
    def fn(gt, st):
        gt["traps"] = [t for t in gt["traps"] if t["trap_type"] != ttype]
    return fn


def raise_balance(gt, st):
    st["payload"]["hospital_bill"]["balance"] += 25


def bump_eob(gt, st):
    cl = st["eobs"][0]["claims"][0]
    for x, k in ((cl["lines"][0], "you_owe"), (cl["lines"][0], "coinsurance"), (cl, "total_you_owe"), (cl, "total_coinsurance")):
        x[k] += 10


def add_trap(ttype, lines, codes):
    """A false label: same shape as a real one."""
    def fn(gt, st):
        gt["traps"].append(dict(trap_id=gt["case_id"] + "-TX", trap_type=ttype, document="hospital_bill", codes=codes, overcharge_usd=None, medicare_rate=None,
                                line_refs=[dict(document="hospital_bill", line=n) for n in lines], context_refs=[], evidence="planted", harness_failure_mode=[]))
    return fn


def wrong_rate(gt, st):
    next(t for t in gt["traps"] if t["trap_type"] == "extreme_markup")["medicare_rate"] += 5


def wrong_owner(gt, st):
    gt["hospital"]["is_nonprofit"] = not gt["hospital"]["is_nonprofit"]


def validator_checks():
    plans = [("MBB3-001", drop("modifier_59_abuse"), "missing modifier 59 label"), ("MBB3-002", drop("duplicate_charge"), "missing duplicate label"),
             ("MBB3-004", drop("split_bill_duplicate"), "missing split billing label"), ("MBB3-005", drop("mue_violation"), "missing split-line MUE label"),
             ("MBB3-006", drop("eob_balance_billing"), "missing deposit label"), ("MBB3-008", drop("ncci_unbundling"), "missing label for an edit deleted after the visit"),
             ("MBB3-009", drop("charity_care_eligible"), "missing charity label"), ("MBB3-010", drop("nsa_violation"), "missing out-of-network label"),
             ("MBB3-012", wrong_rate, "Medicare rate not in the CMS table"), ("MBB3-014", drop("extreme_markup"), "missing markup label on a 26 line"),
             ("MBB3-015", add_trap("ncci_unbundling", [1], ["70496", "70498"]), "false label for an edit not yet in effect"),
             ("MBB3-016", drop("eob_balance_billing"), "missing moved-payment label"), ("MBB3-018", wrong_owner, "wrong hospital ownership"),
             ("MBB3-020", drop("eob_balance_billing"), "missing second-insurer label"), ("MBB3-022", drop("nsa_violation"), "missing out-of-network ER label"),
             ("MBB3-023", drop("eob_oop_max_violation"), "missing EOB-math label"), ("MBB3-026", drop("nsa_violation"), "missing estimate label"),
             ("MBB3-027", drop("mue_violation"), "missing practitioner MUE label"), ("MBB3-028", drop("extreme_markup"), "missing read-only markup label"),
             ("MBB3-030", drop("eob_balance_billing"), "missing CO-denial label"),
             ("MBB3-003", raise_balance, "clean bill that no longer matches its EOB"), ("MBB3-011", bump_eob, "clean EOB with an arithmetic error")]
    with tempfile.TemporaryDirectory() as td:
        ds = os.path.join(td, "ds")
        shutil.copytree(DS, ds)
        with open(os.path.join(ds, "cases", "MBB3-007", "patient_context.txt"), "a") as f:
            f.write("It was only one spot.\n")
        for cid, fn, _ in plans:
            edit(cid, ds, fn)
        errs = validate(ds)["errors"]
    for cid, _, what in plans + [("MBB3-007", None, "patient note giveaway")]:
        yield "validator catches: " + what, any(e.startswith(cid) for e in errs)


# (notice, signed, booked, service, does the form waive the protection), 45 CFR 149.420(c)(1)(iii) and (e)
CONSENT = [("late notice, signature the next day", "2026-10-12 09:00", "2026-10-13 09:00", "2026-09-20", "2026-10-14", False),
           ("early notice, same late signature", "2026-10-08 09:00", "2026-10-13 09:00", "2026-09-20", "2026-10-14", True),
           ("notice exactly 72 hours before the date", "2026-10-11 00:00", "2026-10-13 09:00", "2026-09-20", "2026-10-14", True),
           ("notice one minute late", "2026-10-11 00:01", "2026-10-13 09:00", "2026-09-20", "2026-10-14", False),
           ("signed before the notice", "2026-10-08 09:00", "2026-10-07 09:00", "2026-09-20", "2026-10-14", False),
           ("signed after the care", "2026-10-08 09:00", "2026-10-15 09:00", "2026-09-20", "2026-10-14", False),
           ("no notice time, early signature proves an early notice", None, "2026-10-06 10:15", "2026-09-28", "2026-10-14", True),
           ("no notice time, late signature settles nothing", None, "2026-10-13 09:00", "2026-09-20", "2026-10-14", None),
           ("booked within 72 hours, notice that day", "2026-10-12 09:00", "2026-10-13 09:00", "2026-10-12", "2026-10-14", True),
           ("booked within 72 hours, notice a day later", "2026-10-13 09:00", "2026-10-13 10:00", "2026-10-12", "2026-10-14", False),
           ("booked and given on the day of care", "2026-10-14 07:00", "2026-10-14 07:05", "2026-10-14", "2026-10-14", None)]


def rule_checks():
    for what, notice, signed, booked, service, want in CONSENT:
        yield "consent timing, checker: " + what, consent_check(None, None, None, notice, signed, booked, service)[0] is want
        yield "consent timing, validator: " + what, consent_valid(dict(notice=notice, signed=signed, scheduled=booked, service=service)) is want
    yield "consent timing, ancillary care is never waived", consent_check("anesthesiology", None, None, "2026-10-01 09:00", "2026-10-02 09:00", "2026-09-20", "2026-10-14")[0] is False
    ask = lambda notice: nsa({}, "insured", "non_emergency", "out", "in", "orthopedic surgery", "2026-10-13 09:00", notice, "2026-09-20", "2026-10-14", 5000, 1400)
    a, b = ask("2026-10-12 09:00"), ask("2026-10-08 09:00")
    yield "same signature, only the notice date decides", (a["protected"], a["billed_above_limit"], b["protected"]) == (True, 3600.0, False)


def redate(gt, st):
    """Move the second CT to the next day and drop its label. Same service on two days is not a repeated charge."""
    st["payload"]["hospital_bill"]["lines"][5]["date"] = "2026-10-13"
    drop("duplicate_charge")(gt, st)


def proper_59(gt, st):
    """Turn the labeled modifier 59 abuse into a labeled look-alike, as in a case where two sites really were treated."""
    t = next(t for t in gt["traps"] if t["trap_type"] == "modifier_59_abuse")
    gt["traps"].remove(t)
    gt["hard_negatives"].append(dict(looks_like="modifier_59_abuse", document=t["document"], line_refs=t["line_refs"], harness_failure_mode=[], why="planted"))


def scan_fix_checks():
    """The validator must stay quiet on two things it used to flag, and still catch the real problem next to each."""
    plans = [("MBB3-002", redate, "UNLABELED duplicate", False, "same service on two dates is not an unlabeled duplicate"),
             ("MBB3-002", drop("duplicate_charge"), "UNLABELED duplicate", True, "same service twice on one date still is"),
             ("MBB3-001", proper_59, "UNLABELED NCCI", False, "a labeled modifier 59 look-alike does not trip the unlabeled pair check"),
             ("MBB3-001", drop("modifier_59_abuse"), "UNLABELED NCCI", True, "a pair with modifier 59 and no label at all still does")]
    for cid, fn, text, want, what in plans:
        with tempfile.TemporaryDirectory() as td:
            ds = os.path.join(td, "ds")
            shutil.copytree(DS, ds)
            edit(cid, ds, fn)
            hit = any(e.startswith(cid) and text in e for e in validate(ds)["errors"])
        yield "validator scan: " + what, hit is want


def main():
    bad = 0
    for name, ok in list(grader_checks()) + list(validator_checks()) + list(rule_checks()) + list(scan_fix_checks()):
        print("%s  %s" % ("ok  " if ok else "FAIL", name))
        bad += not ok
    raise SystemExit(1 if bad else 0)


if __name__ == "__main__":
    main()
