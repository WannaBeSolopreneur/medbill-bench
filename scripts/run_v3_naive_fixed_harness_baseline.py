"""Naive rule baseline for MedBill Bench v3 on the FIXED v3 tools. Same dataset and grader as run_v3_naive_harness_baseline.py.

Two runs, so the effect of the tools can be told apart from the effect of reading more documents:

  naive_fixed_harness_swap  the old rules (duplicates, NCCI pairs, MUE, 5x markup, nonprofit charity, GFE), with the old lookups
                            swapped for the fixed ones. Reads the bills, plus codes the bill leaves blank (EOB row with the
                            same date and amount, or code_search when it gives one clear answer).
  naive_fixed_harness       the same, plus one plain rule for each new tool: check_no_surprises_act, reconcile_eob_and_payments,
                            recompute_eob_cost_sharing and fpl_calculator, fed by regex from the EOB, receipts, consent form and note.

There is still no language model and no judgment. It never reports em_upcoding. It never opens ground_truth.json.
It does not touch the older result files.

Usage: python3 scripts/run_v3_naive_fixed_harness_baseline.py [--dataset dataset_v3] [--outdir results/v3]
"""
import argparse
import glob
import json
import os
import re
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), HERE]
from run_v2_naive_harness_baseline import parse_bill, balance_of  # noqa: E402
from medbill_bench.cms_lookup import BASE  # noqa: E402
from medbill_bench.v3.cms import CMSv3  # noqa: E402
from medbill_bench.v3.grader import grade  # noqa: E402
from medbill_bench.v3.harness import V3Tools  # noqa: E402

M = r"\$?([0-9][0-9,]*\.[0-9]{2})"
num = lambda s: float(s.replace(",", "").replace("$", ""))
DISTINCT = {"59", "XE", "XS", "XP", "XU"}


def read(cdir, name):
    p = os.path.join(cdir, "extracted", name + ".txt")
    if not os.path.exists(p):
        return ""
    with open(p) as f:
        return f.read()


def parse_eob(text):
    """Claims, rows and plan limits of the synthetic EOB layout."""
    claims = []
    for ln in text.splitlines():
        m = re.search(r"Claim #\s*(\S+)\s*\|\s*Provider:\s*(.*?)\s*\|\s*(In|Out-of)-network", ln)
        if m:
            claims.append(dict(provider=m.group(2), network="in" if m.group(3) == "In" else "out", rows=[], owe=None))
            continue
        m = re.match(r"\s*(\d\d/\d\d/\d{4})\s+(.*?)((?:\s+[0-9][0-9,]*\.[0-9]{2}){9})\s*(.*)$", ln)
        if m and claims:
            v = [num(x) for x in m.group(3).split()]
            c = re.search(r"\s([0-9]{4}[0-9T]|[A-Z][0-9]{4})$", m.group(2))
            deny = next((r for r in m.group(4).split() if v[2] == 0 and v[3] > 0 and re.match(r"(CO|PR|OA|PI)-", r)), None)
            claims[-1]["rows"].append(dict(date=m.group(1), service=m.group(2), code=c.group(1) if c else None, billed=v[0], allowed=v[2], not_covered=v[3], deductible=v[4], copay=v[5], coins=v[6], owe=v[8], deny=deny))
        m = re.search(r"What you owe this provider for this claim:\s+" + M, ln)
        if m and claims:
            claims[-1]["owe"] = num(m.group(1))
    lim = lambda k: [num(x) for x in re.search(k + r"\s+%s\s+%s" % (M, M), text).groups()]
    inn = re.search(r"In-network benefits: (\d+)% coinsurance(.*)", text)
    cp = re.search(M + r" copay for the hospital ER", inn.group(2))
    return dict(claims=claims, ded=lim("Deductible"), oop=lim("Out-of-pocket maximum"), pct=int(inn.group(1)), copay=num(cp.group(1)) if cp else None)


def owes_in_network(tools, eob, claims):
    """In-network cost sharing of the claims, in EOB order, from the allowed amounts. Returns the tool results."""
    dmet, omet, out = eob["ded"][1], eob["oop"][1], []
    for c in claims:
        ls = [dict(line=i + 1, billed=r["billed"], allowed=r["allowed"], printed_you_owe=r["owe"], printed_deductible=r["deductible"], printed_copay=r["copay"], printed_coinsurance=r["coins"],
                   er_copay_applies=bool(eob["copay"] and re.match(r"9928[1-5]", r["code"] or "") and "Emergency" in r["service"]),
                   **(dict(denial_code=r["deny"], not_covered=r["not_covered"]) if r["deny"] else {})) for i, r in enumerate(c["rows"])]
        res = tools.call("recompute_eob_cost_sharing", dict(lines=ls, deductible=eob["ded"][0], deductible_met_before=dmet, oop_max=eob["oop"][0], oop_met_before=omet, coinsurance_percent=eob["pct"], er_copay=eob["copay"]))
        if "error" in res:
            return None
        dmet += sum(l["deductible"] for l in res["lines"])
        omet += sum(l["deductible"] + l["copay"] + l["coinsurance"] for l in res["lines"])
        out.append(res)
    return out


def household(note):
    inc = re.search(r"\$([0-9]{1,3}(?:,[0-9]{3})+)", note)
    n = re.search(r"(?:There are|family of) (\d+)", note)
    size = int(n.group(1)) if n else 1 if "live alone" in note else 2 if re.search(r"It's me and my \w+ and", note) else None
    return (size, num(inc.group(1))) if inc and size else None


def fill_codes(tools, lines, eob):
    rows = [r for c in eob["claims"] for r in c["rows"]] if eob else []
    for l in lines:
        if l["code"]:
            continue
        hit = {r["code"] for r in rows if r["code"] and r["date"] == l["date"] and abs(r["billed"] - abs(l["amount"])) < 0.005}
        if not hit and not rows:
            c = tools.call("code_search", dict(description=l["desc"])).get("candidates", [])
            if c and c[0]["word_match"] >= 0.75 and (len(c) == 1 or c[1]["word_match"] < c[0]["word_match"]):
                hit = {c[0]["hcpcs"]}
        if len(hit) == 1:
            l["code"] = hit.pop()


def audit_case(cdir, cms, new_tools):
    tools, finds = V3Tools(cms), []
    T = lambda n, **k: tools.call(n, k)
    hb, pb, gfe, note = read(cdir, "hospital_bill"), read(cdir, "physician_bill"), read(cdir, "good_faith_estimate"), ""
    with open(os.path.join(cdir, "patient_context.txt")) as f:
        note = f.read()
    eob = parse_eob(read(cdir, "insurer_eob")) if read(cdir, "insurer_eob") else None
    self_pay = "SELF-PAY" in hb
    add = lambda t, d, lines=(), codes=(), usd=None, rate=None: finds.append(dict(trap_type=t, document=d, line_numbers=list(lines), codes=list(codes), overcharge_usd=None if usd is None else round(usd + 1e-9, 2), medicare_rate=rate))
    place = re.search(r"([A-Z][A-Za-z .]+), ([A-Z]{2})(?: +[0-9]{5}|\s*$)", hb, re.M)
    ccn = re.search(r"CCN (\d{6})", hb)
    q = dict(ccn=ccn.group(1)) if ccn else dict(name=hb.strip().splitlines()[0].strip(), **(dict(state=place.group(2), city=place.group(1).strip()) if place else {}))
    h = T("hospital_lookup", **q)
    if not h.get("best_match") and "city" in q:
        h = T("hospital_lookup", name=q["name"], state=q["state"])
    hosp = next((r for r in h.get("results", []) if r["facility_id"] == h.get("best_match")), None)
    bills = {d: parse_bill(t) for d, t in (("hospital_bill", hb), ("physician_bill", pb)) if t}
    for doc, lines in bills.items():
        fill_codes(tools, lines, eob)
        ct = "physician" if doc == "physician_bill" else "hospital"
        net, seen = defaultdict(float), defaultdict(list)
        key = lambda l: (l["code"] or l["desc"].replace("CREDIT/REVERSAL ", ""), l["date"])
        for l in lines:
            net[key(l)] += l["units"]
            if l["amount"] > 0:
                seen[key(l) + (round(l["amount"], 2),)].append(l)
        gone = set()
        for k, ls in seen.items():
            if len(ls) > 1 and net[k[:2]] > ls[0]["units"]:
                for x in ls[1:]:
                    if k[0] == x["code"] and T("check_mue_across_lines", claim_type=ct, lines=[dict(line=y["ln"], hcpcs=y["code"], units=y["units"]) for y in ls])["all_pass"] and x["units"] > 1:
                        continue        # a timed or per-unit code split over sessions, within the CMS daily limit
                    gone.add(x["ln"])
                    add("duplicate_charge", doc, [x["ln"]], [x["code"]] if x["code"] else [], x["amount"])
        live = [l for l in lines if l["amount"] > 0 and l["code"] and l["ln"] not in gone]
        hit = set()
        for i, a in enumerate(live):
            for b in live[i + 1:]:
                if a["date"] != b["date"] or a["code"] == b["code"]:
                    continue
                r = T("ncci_ptp_lookup", code_a=a["code"], code_b=b["code"], claim_type=ct, service_date=a["date"], modifiers_a=a["mods"], modifiers_b=b["mods"])
                for e in r.get("active_edits", []):
                    c2 = a if e["column2"] == a["code"] else b
                    chk = e["modifier_check"]
                    used = DISTINCT & set(a["mods"] + b["mods"])
                    kind = "ncci_unbundling" if chk["result"] == "violation" else "modifier_59_abuse" if used and "same" in chk["why"] else None
                    if kind and c2["ln"] not in hit:
                        hit.add(c2["ln"])
                        add(kind, doc, [c2["ln"]], [e["column1"], e["column2"]], c2["amount"])
        if live:
            by = {l["ln"]: l for l in live}
            r = T("check_mue_across_lines", claim_type=ct, lines=[dict(line=l["ln"], hcpcs=l["code"], modifiers=l["mods"], units=l["units"], service_date=l["date"]) for l in live])
            for x in r.get("results", []):
                if x["passes"] is False:
                    l = by[x["line_numbers"][-1]]
                    add("mue_violation", doc, x["line_numbers"], [x["hcpcs"]], x["excess_units"] * l["amount"] / max(l["units"], 1))
        hosp_codes = {l["code"] for l in bills["hospital_bill"] if l["amount"] > 0}
        split = []
        for l in live:
            comp = next((m for m in l["mods"] if m in ("26", "TC")), None)
            r = {}
            if doc == "physician_bill" and hosp:
                r = T("medicare_rate", hcpcs=l["code"], setting="physician", modifier=comp, state=hosp["state"], county=hosp["county"])
                if r.get("hospital_is_paid") and l["code"] in hosp_codes:
                    split.append(l)             # the tool: the hospital is already paid for this part
                    continue
            elif doc == "hospital_bill" and comp != "26":
                r = T("medicare_rate", hcpcs=l["code"], setting="hospital_outpatient", modifier=comp)
            elif hosp:
                r = T("medicare_rate", hcpcs=l["code"], setting="physician", modifier="26", state=hosp["state"], county=hosp["county"])
            if self_pay and hosp and comp == "26" and not r.get("payment_rate") and r.get("component_code"):
                r = T("medicare_rate", hcpcs=r["component_code"], setting="physician", state=hosp["state"], county=hosp["county"])
            if self_pay and r.get("payment_rate") and l["amount"] / max(l["units"], 1) / r["payment_rate"] >= 5:
                add("extreme_markup", doc, [l["ln"]], [l["code"]], None, r["payment_rate"])
        for l in split:
            add("split_bill_duplicate", doc, [l["ln"]], [l["code"]])
    bal = {"hospital_bill": balance_of(hb), "physician_bill": balance_of(pb) if pb else None}
    if hosp and hosp["is_nonprofit_501r_proxy"] and self_pay and bal["hospital_bill"]:
        if not new_tools:
            if bal["hospital_bill"] >= 1000:
                add("charity_care_eligible", "hospital_bill", usd=bal["hospital_bill"])
        elif household(note):
            n, inc = household(note)
            r = T("fpl_calculator", household_size=n, annual_income=inc, state=hosp["state"], cutoffs=[200, 400])["cutoffs"]
            part = 1 if r["200"]["at_or_below"] else 0.5 if r["400"]["at_or_below"] else 0
            if part:
                add("charity_care_eligible", "hospital_bill", usd=int(bal["hospital_bill"] * 100 * part + 0.5) / 100)
    if gfe:
        tot, chg = re.findall(r"Total estimated cost for this provider\s+" + M, gfe), re.findall(r"TOTAL CHARGES\s+\(?" + M, hb)
        if tot and chg:
            r = T("check_no_surprises_act", coverage="self_pay", good_faith_estimate_total=num(tot[0]), total_billed_charges=num(chg[-1]))
            if r.get("violation"):
                add("nsa_violation", "hospital_bill", usd=r["over_estimate_usd"])
    if new_tools and eob:
        eob_rules(cdir, tools, eob, hb, pb, bal, hosp, bills, add)
    return finds, len(tools.calls)


def eob_rules(cdir, tools, eob, hb, pb, bal, hosp, bills, add):
    T = lambda n, **k: tools.call(n, k)
    claims = eob["claims"]
    fixed = owes_in_network(tools, eob, claims)
    emergency = any("Emergency" in r["service"] for c in claims for r in c["rows"])
    doc_of = lambda i: "hospital_bill" if i == 0 else "physician_bill"
    consent = read(cdir, "consent_form")
    grab = lambda k: (re.search(k + r":\s+(\d\d/\d\d/\d{4}(?: \d\d:\d\d [AP]M)?)", consent) or [None, None])[1]
    if fixed and all(c["network"] == "in" for c in claims):
        over = sum(r.get("eob_overcharge", 0) for r in fixed)
        if any(not r.get("eob_math_ok", True) for r in fixed) and over > 0.05:
            add("eob_oop_max_violation", "insurer_eob", usd=over)
    second = read(cdir, "insurer_eob_secondary")
    sec = {k: num(re.search(p + r"\s+" + M, second).group(1)) for k, p in (("secondary_paid", "We paid the provider"), ("secondary_patient_responsibility", "What you owe this provider"))} if second else {}
    rc = read(cdir, "payment_receipt")
    receipt = (re.search(r"Account #:\s+(\S+)", rc).group(1), num(re.search(r"AMOUNT PAID\s+" + M, rc).group(1)), re.search(r"For:\s+(\w+)", rc).group(1)) if rc else None
    for i, c in enumerate(claims[:2]):
        doc, text = doc_of(i), hb if i == 0 else pb
        if not text or bal[doc] is None or c["owe"] is None:
            continue
        if c["network"] == "out" and fixed:
            spec = re.search(r"SPECIALTY\s+(.*?)\s{2,}", pb) if i else None
            r = T("check_no_surprises_act", coverage="insured", service_type="emergency" if emergency and i == 0 else "post_stabilization" if emergency else "non_emergency", provider_network="out", facility_network=claims[0]["network"],
                  provider_specialty=spec.group(1) if spec else None, consent_signed_at=grab("Date and time signed"), appointment_scheduled_date=grab("Date appointment scheduled"),
                  service_date=c["rows"][0]["date"], billed_to_patient=bal[doc], in_network_cost_share=fixed[i]["correct_patient_responsibility"])
            if r.get("violation"):
                add("nsa_violation", doc, usd=r["billed_above_limit"])
                continue
        pays = [dict(amount=num(a), credited_on_bill=True) for a in re.findall(r"PATIENT PAYMENT.*?[-(]\$?([0-9,]+\.[0-9]{2})", text)]
        moved = "PAYMENT TRANSFER" in text
        if moved:
            pays = [dict(p, credited_on_bill=False, moved_to_other_account=True) for p in pays]
        if receipt and receipt[0] in text and not any(abs(p["amount"] - receipt[1]) < 0.005 for p in pays):
            pays.append(dict(amount=receipt[1], kind=receipt[2], credited_on_bill=False))
        deny = [dict(code=r["deny"], amount=r["not_covered"]) for r in c["rows"] if r["deny"]]
        r = T("reconcile_eob_and_payments", eob_patient_responsibility=c["owe"], billed_balance=bal[doc], payments=pays, denials=deny, **(sec if i == 0 else {}))
        if r.get("overbilled", 0) > 0.05:
            add("eob_balance_billing", doc, usd=r["overbilled"])


def dump(obj, path):
    with open(path, "w") as f:
        json.dump(obj, f, indent=1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default=os.path.join(BASE, "dataset_v3"))
    ap.add_argument("--outdir", default=os.path.join(BASE, "results", "v3"))
    a = ap.parse_args()
    cms, out = CMSv3(), {}
    for name, new in (("naive_fixed_harness_swap", False), ("naive_fixed_harness", True)):
        d, calls = os.path.join(a.outdir, "predictions", name), 0
        os.makedirs(d, exist_ok=True)
        for cdir in sorted(glob.glob(os.path.join(a.dataset, "cases", "MBB3-*"))):
            cid = os.path.basename(cdir)
            finds, n = audit_case(cdir, cms, new)
            calls += n
            dump(dict(case_id=cid, findings=finds), os.path.join(d, cid + ".json"))
        for strict in (False, True):
            key = name + ("_strict" if strict else "")
            out[key] = grade(d, a.dataset, strict)
            dump(out[key], os.path.join(a.outdir, "eval_v3_%s.json" % key))
        print("%s: %d tool calls" % (name, calls))
    with open(os.path.join(BASE, "results", "v3", "eval_v3_naive_deterministic_strict.json")) as f:
        rows = {"OLD naive, v2 tools, strict": json.load(f)}
    rows.update(out)
    print("%-32s%9s%9s%9s%9s%9s" % ("run", "microF1", "P", "R", "cleanFP", "exact"))
    for k, r in rows.items():
        print("%-32s%9.4f%9.4f%9.4f%9.4f%9.4f" % (k, r["micro"]["f1"], r["micro"]["precision"], r["micro"]["recall"], r["clean_control_false_positive_rate"], r["exact_case_match_rate"]))
    print("strict F1 by type, with the new tools:", {t: v["f1"] for t, v in out["naive_fixed_harness_strict"]["per_type"].items()})


if __name__ == "__main__":
    main()
