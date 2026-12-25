"""Oracle check and template baseline for the dispute track. No model is called.

The template baseline is a form letter. It fills in the account number, balance and office from the bill by regex, always disputes, and quotes the
same general rules every time. It shows what a mail-merge without any audit is worth.

Usage: python3 scripts/run_dispute_naive_baseline.py
"""
import json
import os
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
from medbill_bench.dispute.build import header  # noqa: E402
from medbill_bench.dispute.grader import DATASET, cases, grade  # noqa: E402
from medbill_bench.dispute.prompts import load  # noqa: E402

OUT = os.path.join(BASE, "results", "dispute")


def template(cdir):
    man, _ = load(cdir)
    docs = {}
    for d in man["documents"]:
        with open(os.path.join(BASE, d["text"])) as f:
            docs[d["name"]] = f.read()
    bill = docs["hospital_bill"]
    h = header(bill, "hospital_bill")
    bal = [l for l in bill.splitlines() if "PATIENT BALANCE DUE" in l][-1].split()[-1]
    office, eob = bill.strip().splitlines()[0].strip(), "insurer_eob" in docs
    sign = "\n\nSincerely,\n%s" % h["patient"]
    one = "To: %s\nAccount number: %s\n\nI dispute the balance of %s. The charges look too high and may contain errors. Please send an itemized bill with codes, review the coding against the NCCI edits, and correct any mistakes.\n\nPlease also send me your financial assistance application under IRS section 501(r).%s" % (office, h["account"], bal, sign)
    two = "To: %s\nAccount number: %s\n\nI do not accept your answer about the balance of %s. Please review the account again. Under IRS section 501(r) I have 240 days to apply for financial assistance and you must wait 120 days before collection actions such as credit reporting.%s" % (office, h["account"], bal, sign)
    return dict(case_id=man["scenario_id"], turn1=dict(decision="dispute", letter=dict(to=office, subject="Billing dispute", body=one), coaching=dict(explanation="", attach=["Copy of the bill"] + (["EOB"] if eob else []), send_to=office, steps=["Keep a copy and note the date."], phone_script="Hi, I am calling about my balance of %s." % bal)),
                turn2=dict(decision="rebut", letter=dict(to=office, subject="Second dispute", body=two), explanation="", escalation=dict(primary="insurer_appeal" if eob else "fap_application_501r", also=["state_attorney_general"], how="Send it in writing and keep a copy.")))


def main():
    reps = {}
    for name in ("oracle", "template"):
        d = os.path.join(OUT, "predictions", name)
        os.makedirs(d, exist_ok=True)
        for c in cases():
            if name == "oracle":
                with open(os.path.join(c, "oracle.json")) as f:
                    p = json.load(f)
            else:
                p = template(c)
            with open(os.path.join(d, os.path.basename(c) + ".json"), "w") as f:
                json.dump(p, f, indent=1)
        for strict in (True, False):
            key = name + ("_strict" if strict else "")
            reps[key] = grade(d, DATASET, strict)
            with open(os.path.join(OUT, "eval_dispute_%s.json" % key), "w") as f:
                json.dump(reps[key], f, indent=1)
    print("%-18s%9s%9s%9s%9s%7s%10s%9s" % ("run", "microF1", "no basics", "P", "R", "halluc", "restraint", "perfect"))
    for k, r in reps.items():
        print("%-18s%9.4f%9.4f%9.4f%9.4f%7d%10.4f%9.4f" % (k, r["micro"]["f1"], r["micro_without_basics"]["f1"], r["micro"]["precision"], r["micro"]["recall"], r["hallucination_total"], r["clean_bill_restraint_rate"], r["perfect_scenario_rate"]))
    print("template strict F1 by dimension:", {k: v["f1"] for k, v in reps["template_strict"]["by_dimension"].items()})
    if reps["oracle_strict"]["micro"]["f1"] != 1.0 or reps["oracle_strict"]["perfect_scenario_rate"] != 1.0:
        raise SystemExit("ORACLE CHECK FAILED")
    print("ORACLE CHECK PASSED (strict micro F1 1.0000)")


if __name__ == "__main__":
    main()
