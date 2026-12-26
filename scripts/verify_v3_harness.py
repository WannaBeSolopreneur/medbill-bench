#!/usr/bin/env python3
"""Broad checks of the fixed v3 harness against independent sources. Exit code 1 if anything fails.

Usage: python3 scripts/verify_v3_harness.py     (about 20 seconds, no network, no model)
"""
import csv
import glob
import io
import json
import os
import random
import re
import sys
import zipfile
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from medbill_bench.cms_lookup import BASE  # noqa: E402
from medbill_bench.v2.constants import NSA_ANCILLARY_SPECIALTIES  # noqa: E402
from medbill_bench.v3.harness import STATUS, TOOL_NAMES, TOOL_SCHEMAS, V3Tools  # noqa: E402
from medbill_bench.v3.plain_codes import PLAIN  # noqa: E402
from medbill_bench.v3.truth import CMSTruth  # noqa: E402

T, TRUTH, FAILS = V3Tools(), CMSTruth(), []


def ok(name, bad, n):
    print("%-4s %-78s %6d checked, %d wrong" % ("ok" if not bad else "FAIL", name, n, len(bad)))
    if bad:
        FAILS.append(name)
        print("     e.g.", bad[:4])


def raw_opps():
    z = zipfile.ZipFile(os.path.join(BASE, "data", "raw", "October-2026-OPPS-Addendum-B.zip"))
    name = next(n for n in z.namelist() if n.lower().endswith(".txt"))
    for r in csv.reader(io.StringIO(z.read(name).decode("cp1252")), delimiter="\t"):
        if len(r) > 5 and re.match(r"^[0-9A-Z]{5}$", r[0].strip()):
            yield r


def cms_facts():
    bad, letters, labels, n = [], set(), [], 0
    for r in raw_opps():
        code, v = r[0].strip(), r[5].replace("$", "").replace(",", "").strip()
        want = round(float(v), 2) if v and v != "." else None
        got = T.medicare_rate(code, "hospital_outpatient")
        n += 1
        letters.add(r[2].strip())
        if got["payment_rate"] != want or got["status_indicator"] != r[2].strip():
            bad.append((code, want, got["payment_rate"]))
        if code in PLAIN:
            a, b = re.sub(r"\W", "", r[1]).lower(), re.sub(r"\W", "", PLAIN[code][1]).lower()
            if a == b:
                labels.append(code)
    ok("HB03/HB04 OPPS rate and status letter equal the raw CMS file", bad, n)
    ok("HB04 every status letter in Addendum B is explained", sorted(letters - set(STATUS)), len(letters))
    ok("HB12 our plain labels never equal a CMS short descriptor, codes exist", labels + [c for c in PLAIN if not T.cms.known_code(c)], len(PLAIN))


def hospitals():
    rows = [dict(r) for r in T.cms.con.execute("SELECT * FROM hospitals")]
    ccn, name, loc, none, area = [], [], [], [], {}
    for h in rows:
        r = T.call("hospital_lookup", dict(ccn=h["facility_id"]))
        if r.get("best_match") != h["facility_id"]:
            ccn.append(h["facility_id"])
        k = (h["state"], h["county"])
        if k not in area:
            mine = T.call("medicare_locality", dict(state=k[0], county=k[1]))
            try:
                t = TRUTH.locality_for(*k)
                area[k] = "same" if (mine.get("mac"), mine.get("locality_number")) == (t["mac"], t["locality_number"]) else (k, mine)
            except LookupError:
                area[k] = "same" if "error" not in mine or k[0] in ("GU", "AS", "MP") else (k, mine)
        if area[k] != "same":
            loc.append(area[k])
        if "error" in T.call("medicare_locality", dict(state=k[0], county=k[1])):
            none.append(k[0])
    for h in rows[::5]:
        r = T.call("hospital_lookup", dict(name=h["facility_name"], state=h["state"]))
        if h["facility_id"] not in [x["facility_id"] for x in r.get("results", [])]:
            name.append((h["facility_name"], h["state"], r.get("error")))
    ok("HB01 every hospital is found by CCN", ccn, len(rows))
    ok("HB02 every fifth hospital is found by its CMS name and state", name, len(rows[::5]))
    ok("HB15/HB16 county of every hospital gives the right locality", loc, len(rows))
    print("     hospitals with no physician locality at all:", {s: none.count(s) for s in set(none)} or "none")


def edits():
    rnd, bad, n = random.Random(7), [], 0
    top = T.cms.con.execute("SELECT MAX(rowid) FROM ncci_ptp").fetchone()[0]
    for _ in range(3000):
        r = T.cms.con.execute("SELECT * FROM ncci_ptp WHERE rowid=?", (rnd.randint(1, top),)).fetchone()
        if not (T.cms.known_code(r["column1"]) and T.cms.known_code(r["column2"])):
            continue
        day = rnd.choice([r["effective_date"], r["deletion_date"] or "2026-10-15", "2026-10-15", "2027-01-01"])
        got = T.call("ncci_ptp_lookup", dict(code_a=r["column2"] + "-59", code_b=r["column1"], claim_type="physician" if r["edit_type"] == "practitioner" else "hospital", service_date=day))
        want = {(e["column1"], e["column2"], e["modifier_indicator"]) for e in TRUTH.ptp_on(r["edit_type"], r["column1"], r["column2"], day)}
        have = {(e["column1"], e["column2"], e["modifier_indicator"]) for e in got.get("active_edits", [])}
        n += 1
        if want != have:
            bad.append((dict(r), day, got))
    ok("HB13/HB08 random NCCI edits, codes typed with a modifier, on random dates", bad, n)


def structured():
    for v in ("v2", "v3"):
        for p in sorted(glob.glob(os.path.join(BASE, "dataset_" + v, "structured", "*.json"))):
            cid = os.path.basename(p)[:-5]
            with open(p) as f, open(os.path.join(BASE, "dataset_" + v, "cases", cid, "ground_truth.json")) as g:
                yield cid, json.load(f), json.load(g)


def eobs_and_balances():
    math, oop, bal, nsa, gfe, n = [], [], [], [], [], [0] * 5
    for cid, st, gt in structured():
        pl, traps = st["payload"], {(t["trap_type"], t["document"]): t for t in gt["traps"]}
        latest = {}
        for e in st["eobs"]:
            pn = e["plan"]
            over = 0.0
            for cl in e["claims"]:
                latest[cl["doc"]] = (cl, pn)
                out = cl["oon"] and not cl["nsa_note"]
                er = next((l["ln"] for l in cl["lines"] if cl["doc"] == "hospital_bill" and pn["er_copay"] and str(l["code"]).startswith("9928")), None)
                lines = [dict(line=l["ln"], billed=l["billed"], allowed=l["allowed"], er_copay_applies=l["ln"] == er, not_covered=l["not_covered"], printed_you_owe=l["you_owe"], printed_deductible=l["deductible"],
                              printed_copay=l["copay"], printed_coinsurance=l["coinsurance"], denial_code=l["codes"][0] if l["codes"] and l["not_covered"] and not l["allowed"] else None) for l in cl["lines"]]
                r = T.call("recompute_eob_cost_sharing", dict(lines=lines, deductible=pn["deductible"], deductible_met_before=cl["ytd_before"]["ded_met"], oop_max=pn["oop_max"], oop_met_before=cl["ytd_before"]["oop_met"],
                                                              coinsurance_percent=100 * pn["coins"], er_copay=pn["er_copay"]))
                n[0] += 1
                want = cl["correct_you_owe"]
                if out:      # printed at out-of-network benefits: the tool gives the lawful in-network share instead
                    t = traps.get(("nsa_violation", cl["doc"]))
                    want = round(gt["billed_balances"][cl["doc"]] - t["overcharge_usd"], 2) if t else r.get("correct_patient_responsibility")
                if abs(r.get("correct_patient_responsibility", -9) - want) > 0.011:
                    math.append((cid, cl["doc"], want, r))
                if not out:
                    over += r.get("eob_overcharge", 0)
            t = traps.get(("eob_oop_max_violation", e["kind"]))
            n[1] += 1
            if abs(over - (t["overcharge_usd"] if t else 0)) > 0.03:
                oop.append((cid, over, t and t["overcharge_usd"]))
        sec = pl.get("secondary")
        for doc, (cl, pn) in latest.items():
            t, x = traps.get(("eob_balance_billing", doc)), traps.get(("nsa_violation", doc))
            pay = [dict(amount=r["amount"], receipt_number=r["number"], kind=r["purpose"], credited_on_bill=False) for r in pl.get("receipts", []) if r["doc"] == doc]
            net = -round(sum(a["amount"] for a in pl[doc]["adjustments"] if "PATIENT PAYMENT" in a["desc"] or "PAYMENT TRANSFER" in a["desc"]), 2)
            if net > 0:
                pay = [dict(amount=net, credited_on_bill=True)]
            a = dict(eob_patient_responsibility=cl["total_you_owe"], billed_balance=pl[doc]["balance"], payments=pay,
                     denials=[dict(code=l["codes"][0], amount=l["not_covered"]) for l in cl["lines"] if l["not_covered"] and not l["allowed"] and l["codes"][0].startswith("CO")])
            if sec and sec["doc"] == doc:
                a.update(secondary_paid=sec["paid"], secondary_patient_responsibility=sec["patient"])
            r = T.call("reconcile_eob_and_payments", a)
            n[2] += 1
            if not (x and x.get("overcharge_usd") and not t and r.get("overbilled", 0) > 0) and abs(r.get("overbilled", -9) - (t["overcharge_usd"] if t else 0)) > 0.011:
                bal.append((cid, doc, t and t["overcharge_usd"], r))
            if cl["network"] != "Out-of-network":
                continue
            cf = pl.get("consent_form") or {}
            er = any(str(l["code"]).startswith("9928") for l in pl["hospital_bill"]["lines"])
            r = T.call("check_no_surprises_act", dict(coverage="insured", provider_network="out-of-network", facility_network="out-of-network" if doc == "hospital_bill" else "in-network", service_date=gt.get("date_of_service") or pl[doc]["lines"][0]["date"],
                                                      service_type="emergency" if doc == "hospital_bill" else "post_stabilization" if er and pl[doc]["specialty"] == "hospitalist" else "emergency" if er else "non_emergency",
                                                      provider_specialty=pl[doc]["specialty"] if doc != "hospital_bill" else None, consent_signed_at=cf.get("signed"), appointment_scheduled_date=cf.get("scheduled_on")))
            n[3] += 1
            anc = doc == "physician_bill" and pl[doc]["specialty"] in NSA_ANCILLARY_SPECIALTIES
            if r.get("protected") is not (doc == "hospital_bill" or er or anc):
                nsa.append((cid, doc, r))
        for blk in (pl.get("good_faith_estimate") or {}).get("blocks", []):
            doc = "hospital_bill" if blk["provider_type"] == "facility" else "physician_bill"
            r, t = T.call("check_no_surprises_act", dict(coverage="self_pay", good_faith_estimate_total=blk["total"], total_billed_charges=pl[doc]["total_charges"])), traps.get(("nsa_violation", doc))
            n[4] += 1
            if r.get("violation") is not bool(t) or (t and abs(r["over_estimate_usd"] - t["overcharge_usd"]) > 0.005):
                gfe.append((cid, doc, r))
    ok("HB25 recomputed cost sharing equals the control claim, every v2 and v3 EOB", math, n[0])
    ok("HB25 EOB overcharge equals the eob_oop_max_violation label", oop, n[1])
    ok("HB18 reconciled overbilling equals the eob_balance_billing label", bal, n[2])
    ok("HB17 out-of-network bills: protected or validly waived, as labeled", nsa, n[3])
    ok("HB17 Good Faith Estimate overrun equals the label", gfe, n[4])


def units():
    bad, n = [], 0
    for cid, st, gt in structured():
        for doc in ("hospital_bill", "physician_bill"):
            b = st["payload"].get(doc)
            ls = [l for l in (b or {}).get("lines", []) if l["code"]]
            if not ls:
                continue
            r = T.call("check_mue_across_lines", dict(claim_type="hospital" if doc == "hospital_bill" else "physician", lines=[dict(line=l["ln"], hcpcs="-".join([l["code"]] + l["mods"]), units=l["units"], service_date=l["date"]) for l in ls]))
            got = {x["hcpcs"] for x in r["results"] if x["passes"] is False}
            want = {t["codes"][0] for t in gt["traps"] if t["trap_type"] == "mue_violation" and t["document"] == doc}
            dup = {c for t in gt["traps"] if t["trap_type"] == "duplicate_charge" for c in t["codes"]}
            n += 1
            if got - dup != want - dup:
                bad.append((cid, doc, got, want))
    ok("HB09/HB10 unit limits over all lines equal the mue_violation labels", bad, n)


def fuzz():
    rnd, bad, n = random.Random(3), [], 0
    junk = [None, "", "%", "4 people", "$65,000", -1, 0, 3.7, 10 ** 30, "nan", "inf", [], {}, [1, 2], [{}], [{"amount": "x"}], True, "99284-25", "9928425", "2026-13-45", "\x00", "'; DROP TABLE hospitals", "é" * 50]
    for t in TOOL_SCHEMAS:
        f = t["function"]
        for _ in range(400):
            args = {k: rnd.choice(junk) for k in f["parameters"]["properties"] if k in f["parameters"]["required"] or rnd.random() < 0.3}
            n += 1
            try:
                json.dumps(T.call(f["name"], args), allow_nan=False)
            except Exception as e:
                bad.append((f["name"], args, repr(e)))
    for name, args in (("nope", {}), ("call", {}), ("_opps", {}), ("medicare_rate", None), ("medicare_rate", "99284"), ("medicare_rate", {"bad": 1})):
        n += 1
        if "error" not in T.call(name, args):
            bad.append((name, args))
    ok("HB22 junk arguments: always an object, never an exception", bad, n)


def spot():
    r = lambda n, **a: T.call(n, a)
    d = datetime
    c = [("HB05 26 on a hospital rate", r("medicare_rate", hcpcs="71046-26", setting="hospital_outpatient")["use_setting"] == "physician"),
         ("HB06 93000-26 names 93010", (lambda x: x["found"] is False and x["component_code"] == "93010")(r("medicare_rate", hcpcs="93000", setting="physician", modifier="26", state="TN"))),
         ("HB07 TC in a hospital has no physician rate", r("medicare_rate", hcpcs="93306", modifier="TC", setting="physician", state="Texas", county="Dallas")["payment_rate"] is None),
         ("HB11 unknown claim type", "error" in r("mue_lookup", hcpcs="82962", claim_type="dental")), ("HB11 professional", r("mue_lookup", hcpcs="82962", claim_type="professional")["mue_value"] == 2),
         ("HB14 opposite sides", r("ncci_ptp_lookup", code_a="73562-RT", code_b="73560-LT", claim_type="hospital", service_date="2026-10-10")["verdict"] == "modifier_fits"),
         ("HB14 59 on indicator 0", r("ncci_ptp_lookup", code_a="45385", code_b="45378-59", claim_type="hospital", service_date="2026-10-10")["verdict"] == "violation"),
         ("HB20 $5 over", r("fpl_calculator", household_size=1, annual_income=31925)["cutoffs"]["200"]["at_or_below"] is False),
         ("HB20 exactly at the line", r("fpl_calculator", household_size=1, annual_income=31920)["cutoffs"]["200"]["at_or_below"] is True),
         ("HB21 Alaska, Hawaii", (r("fpl_calculator", household_size=9, annual_income=1, state="AK")["fpl_2026"], r("fpl_calculator", household_size=2, annual_income=1, state="Hawaii")["fpl_2026"]) == (76750, 24890)),
         ("HB23 CO-18 keeps its group", r("adjustment_code_lookup", code="CO-18")["group"] == "CO"), ("HB23 CO45", r("adjustment_code_lookup", code="CO45")["found"]), ("HB23 unknown", r("adjustment_code_lookup", code="CO-999")["found"] is False),
         ("HB17 consent 72 hours ahead", r("check_no_surprises_act", coverage="insured", service_type="non_emergency", provider_network="out-of-network", facility_network="in-network", provider_specialty="orthopedic surgery",
                                           consent_signed_at="2026-10-01 10:00", appointment_scheduled_date="2026-09-20", service_date="2026-10-14")["protected"] is False),
         ("HB17 notice 48 hours ahead", r("check_no_surprises_act", coverage="insured", service_type="non_emergency", provider_network="out-of-network", facility_network="in-network", provider_specialty="orthopedic surgery",
                                           notice_given_at="2026-10-12 00:00", consent_signed_at="2026-10-12 00:00", appointment_scheduled_date="2026-09-20", service_date="2026-10-14")["protected"] is True),
         ("HB17 late signature alone does not settle it", r("check_no_surprises_act", coverage="insured", service_type="non_emergency", provider_network="out-of-network", facility_network="in-network", provider_specialty="orthopedic surgery",
                                           consent_signed_at="2026-10-12 00:00", appointment_scheduled_date="2026-09-20", service_date="2026-10-14")["protected"] is None),
         ("HB17 $399.99 and $400 over", [r("check_no_surprises_act", coverage="self_pay", good_faith_estimate_total=1000, total_billed_charges=x)["violation"] for x in (1399.99, 1400)] == [False, True]),
         ("schemas match the methods", all(set(t["function"]["parameters"]["properties"]) <= set(V3Tools.__dict__[t["function"]["name"]].__code__.co_varnames) for t in TOOL_SCHEMAS) and d)]
    ok("single checks per audit id", [n for n, good in c if not good], len(c))


if __name__ == "__main__":
    for f in (cms_facts, hospitals, edits, eobs_and_balances, units, fuzz, spot):
        f()
    print("RESULT:", "FAIL " + "; ".join(FAILS) if FAILS else "PASS")
    sys.exit(bool(FAILS))
