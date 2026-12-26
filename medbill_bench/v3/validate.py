"""Validate MedBill Bench v3: python -m medbill_bench.v3.validate [--dataset dataset_v3]

Labels are re-derived from data/cms_reference.db and from the documents, not trusted from the generator. The scans also
look for UNLABELED problems, so the answer key is complete as well as correct. OPPS rates that the database lacks are
rebuilt from its own relative weights and then compared with the original CMS file in data/raw.
"""
import argparse
import csv
import glob
import io
import json
import os
import re
import subprocess
import zipfile
from collections import defaultdict
from datetime import datetime

from ..cms_lookup import BASE, split_modifiers
from ..v2.constants import DEFAULT_FAP, GFE_THRESHOLD_USD, NSA_ANCILLARY_SPECIALTIES, NSA_CONSENT_MIN_HOURS, fpl_2026
from ..v2.validate import NOTE_LEAKS, recompute, refs, style_warnings
from .constants import CASE_LEVEL_TRAPS, HARNESS_FAILURE_MODES, READ_ONLY_CODE, TRAP_TYPES
from .truth import CMSTruth, fpl_exact

BYPASS = {"59", "XE", "XS", "XP", "XU"}
BILLS = ("hospital_bill", "physician_bill")
ALLOWED_DOCS = set(BILLS) | {"insurer_eob", "insurer_eob_revised", "insurer_eob_secondary", "good_faith_estimate", "consent_form", "payment_receipt", "patient_context"}
CLINICAL = re.compile(r"chief complaint|history of present illness|\bHPI\b|physical exam|assessment and plan|\bROS\b|differential diagnosis|discharge summary|progress note|medical decision making|\bvitals?:", re.I)
GIVEAWAY = re.compile(r"harness|\btrap\b|ground.?truth|hard.?negative|\bHB\d\d\b|upcod|unbundl|duplicate charge|split-line|MUE\b|NCCI|501\(r\)|non-?profit|proprietary", re.I)


def raw_opps():
    """Payment rate and short descriptor per code from the original CMS Addendum B file (used only for checking)."""
    z = zipfile.ZipFile(os.path.join(BASE, "data", "raw", "October-2026-OPPS-Addendum-B.zip"))
    name = next(n for n in z.namelist() if n.lower().endswith(".txt"))
    out = {}
    for r in csv.reader(io.StringIO(z.read(name).decode("cp1252")), delimiter="\t"):
        if len(r) > 5 and re.match(r"^[0-9A-Z]{5}$", r[0].strip()):
            v = r[5].replace("$", "").replace(",", "").strip()
            out[r[0].strip()] = (float(v) if re.match(r"^[0-9.]+$", v) and v != "." else None, r[1].strip())
    return out


def paid_so_far(pl, doc):
    """Receipts beat the ledger. Without a receipt, the ledger's patient payments count."""
    receipts = round(sum(r["amount"] for r in pl["receipts"] if r["doc"] == doc), 2)
    ledger = -round(sum(a["amount"] for a in pl[doc]["adjustments"] if a["desc"].startswith("PATIENT PAYMENT")), 2)
    return max(receipts, ledger)


def is_prof(doc, l):
    return doc == "physician_bill" or "26" in l["mods"]


def medicare(cms, h, doc, l):
    if is_prof(doc, l):
        return cms.pfs_rate_at(l["code"], l["mods"], h["state"], h["county"], "facility")
    return cms.opps_rate(l["code"])


def consent_valid(cf):
    """Timing of a notice and consent form, 45 CFR 149.420(c)(1)(iii) and (e). True, False, or None when the form does not say enough.

    The clock runs from the notice. A form without a notice time still proves the notice came no later than the signature.
    """
    at = lambda k: datetime.strptime(cf[k], "%Y-%m-%d %H:%M" if " " in cf[k] else "%Y-%m-%d") if cf.get(k) else None
    service, signed, booked = at("service"), at("signed"), at("scheduled")
    notice = at("notice")
    if signed.date() > service.date() or (notice and notice > signed):
        return False
    hours_before = lambda t: (service - t).total_seconds() / 3600
    if booked is None or hours_before(booked) >= NSA_CONSENT_MIN_HOURS:
        ok = hours_before(notice or signed) >= NSA_CONSENT_MIN_HOURS
    else:
        ok = (notice or signed).date() == booked.date() < service.date()
        if (notice or signed).date() == booked.date() == service.date():
            return None     # needs 3 hours before the service, and the form does not print the hour of the service
    return True if ok else False if notice else None


def check_insured(E, gt, st):
    pl = st["payload"]
    traps = {(t["trap_type"], t["document"]): t for t in gt["traps"]}
    latest, eob_over = {}, 0.0
    for e in st["eobs"]:
        for cl in e["claims"]:
            for k in ("billed", "discount", "allowed", "not_covered", "deductible", "copay", "coinsurance", "plan_paid", "you_owe"):
                if abs(sum(l[k] for l in cl["lines"]) - cl["total_" + k]) > 0.005:
                    E("EOB column %s does not add up" % k)
            for l in cl["lines"]:
                if abs(l["discount"] + l["allowed"] + l["not_covered"] - l["billed"]) > 0.011:
                    E("EOB line does not add up: %s" % l["desc"])
            latest[cl["doc"]] = cl
            eob_over += cl["total_you_owe"] - recompute(cl, e["plan"], "out" if cl["oon"] and not cl["nsa_note"] else "in")
    t = traps.get(("eob_oop_max_violation", "insurer_eob"))
    if abs(eob_over - (t["overcharge_usd"] if t else 0.0)) > 0.03:
        E("EOB math error is $%.2f but label says %s" % (eob_over, t and t["overcharge_usd"]))
    plan, sec = st["eobs"][0]["plan"], pl.get("secondary")
    if sec:
        cl = latest[sec["doc"]]
        if (sec["primary_allowed"], sec["primary_paid"], sec["primary_patient"]) != (cl["total_allowed"], cl["total_plan_paid"], cl["total_you_owe"]):
            E("secondary EOB does not carry over the primary EOB")
        if abs(sec["primary_patient"] - sec["paid"] - sec["patient"]) > 0.005:
            E("secondary EOB does not add up")
    for doc in BILLS:
        bill = pl.get(doc)
        if not bill:
            continue
        cl, paid = latest[doc], paid_so_far(pl, doc)
        owes = sec["patient"] if sec and sec["doc"] == doc else cl["total_you_owe"]
        gap = bill["balance"] - (owes - paid)
        bb, nsa = traps.get(("eob_balance_billing", doc)), traps.get(("nsa_violation", doc))
        if cl["network"] == "Out-of-network":
            cf, valid = pl.get("consent_form"), False
            if cf and doc == "physician_bill" and bill["specialty"] not in NSA_ANCILLARY_SPECIALTIES:
                valid = consent_valid(cf)
                if valid is None:
                    E("consent form does not show when the notice was given, so its timing cannot be settled")
                    valid = False
            over = 0.0 if valid else bill["balance"] - (recompute(cl, plan, "in") - paid)
            if abs(over - (nsa["overcharge_usd"] if nsa else 0.0)) > 0.03:
                E("NSA excess is $%.2f but label says %s" % (over, nsa and nsa["overcharge_usd"]))
            if bb or (gap > 0.01 and not nsa):
                E("balance billing on an out-of-network bill must be labeled nsa_violation")
        elif abs(gap - (bb["overcharge_usd"] if bb else 0.0)) > 0.01:
            E("%s is $%.2f away from the EOB but label says %s" % (doc, gap, bb and bb["overcharge_usd"]))


def check_bill_lines(E, cms, raw, h, gt, pl, doc, lines, trap_refs, hn_refs):
    et, mt = ("practitioner", "practitioner") if doc == "physician_bill" else ("hospital_outpatient", "outpatient_hospital")
    if [l["ln"] for l in lines] != list(range(1, len(lines) + 1)):
        E("printed line numbers are not 1..n on " + doc)
    voided = {l["reversal_of"] for l in lines if l.get("reversal_of")}
    live = [l for l in lines if l["amount"] > 0 and l["ln"] not in voided]
    for l in live:
        if l["code"] and not cms.con.execute("SELECT 1 FROM opps_addendum_b WHERE hcpcs=? UNION SELECT 1 FROM pfs_rvu WHERE hcpcs=?", (l["code"], l["code"])).fetchone():
            E("code %s is not in the database" % l["code"])
        # AMA leakage: our label must not reproduce the CMS short descriptor
        d = (raw.get(l["code"]) or (None, ""))[1] if l["code"] and l["code"][0].isdigit() else ""
        if d and re.sub(r"\W", "", d).lower() == re.sub(r"\W", "", l["desc"]).lower():
            E("description of %s copies the CMS short descriptor" % l["code"])
    # NCCI pairs, by date of service
    for i, a in enumerate(live):
        for b in live[i + 1:]:
            if not a["code"] or not b["code"] or a["date"] != b["date"] or a["code"] == b["code"]:
                continue
            for e in cms.ptp_on(et, a["code"], b["code"], a["date"]):
                col2, col1 = (a, b) if e["column2"] == a["code"] else (b, a)
                key, mods, mi = (doc, col2["ln"]), set(split_modifiers(col2["mods"])), e["modifier_indicator"]
                sides = {"LT", "RT"} & mods, {"LT", "RT"} & set(col1["mods"])
                valid = mi == 1 and ("25" in mods or (all(sides) and sides[0] != sides[1]))
                abuse, unb = key in trap_refs["modifier_59_abuse"], key in trap_refs["ncci_unbundling"]
                hn_ok = key in hn_refs["ncci_unbundling"] or key in hn_refs["modifier_59_abuse"]
                what = "%s/%s indicator %s on %s line %d %s" % (e["column1"], e["column2"], mi, doc, col2["ln"], sorted(mods))
                bypassed_ok = hn_ok and mi == 1 and bool(mods & BYPASS)     # a labeled look-alike: 59 or X{EPSU} used properly
                if not (abuse or unb or valid or bypassed_ok):
                    E("UNLABELED NCCI pair " + what)
                if hn_ok and not (valid or (mi == 1 and mods & BYPASS)):
                    E("hard negative is really a violation: " + what)
                if abuse and not (mi == 1 and mods & BYPASS):
                    E("modifier_59_abuse label does not fit " + what)
                if unb and (valid or (mi == 1 and mods & BYPASS)):
                    E("ncci_unbundling label on a bypassed pair " + what)
    for t in gt["traps"]:
        if t["trap_type"] in ("ncci_unbundling", "modifier_59_abuse") and t["document"] == doc:
            hit = cms.ptp_on(et, t["codes"][0], t["codes"][1], gt["date_of_service"])
            if [(e["column1"], e["column2"]) for e in hit] != [tuple(t["codes"][:2])] or lines[t["line_refs"][0]["line"] - 1]["code"] != t["codes"][1]:
                E("%s label has no matching edit on the date of service, or cites the wrong line" % t["trap_type"])
    # MUE, honouring the adjudication indicator
    by = defaultdict(list)
    for l in live:
        if l["code"]:
            # 26 and TC are the two halves of one test, so each half is counted on its own
            half = next((x for x in ("26", "TC") if x in l["mods"]), "")
            by[(l["code"], l["date"], half)].append(l)
    for (code, _, _), ls in by.items():
        m = cms.mue(mt, code)
        keys = {(doc, l["ln"]) for l in ls}
        over = m and (any(l["units"] > m["mue_value"] for l in ls) if m["mai_code"] == 1 else sum(l["units"] for l in ls) > m["mue_value"])
        labeled = keys & trap_refs["mue_violation"]
        if bool(over) != bool(labeled) and not (over and keys & trap_refs["duplicate_charge"]):
            E("MUE for %s on %s: rule says %s, label says %s" % (code, doc, bool(over), bool(labeled)))
        if labeled:
            t = next(t for t in gt["traps"] if t["trap_type"] == "mue_violation" and t["codes"] == [code] and t["document"] == doc)
            excess = round((sum(l["units"] for l in ls) - m["mue_value"]) * ls[0]["unit_price"], 2)
            if t["mue_limit"] != m["mue_value"] or labeled != keys or abs(excess - t["overcharge_usd"]) > 0.011 or len({l["unit_price"] for l in ls}) != 1:
                E("mue label does not match the bill and the CMS limit for " + code)
    # repeated charges: same date, code, wording, modifiers, units and price. The same service on two days is not a repeat.
    seen = defaultdict(list)
    for l in live:
        seen[(l["date"], l["code"], l["desc"], tuple(l["mods"]), l["units"], l["unit_price"])].append((doc, l["ln"]))
    for k, ks in seen.items():
        if len(ks) > 1 and not set(ks) & trap_refs["duplicate_charge"]:
            E("UNLABELED duplicate %s %s" % (doc, k[2]))
    for t in gt["traps"]:
        if t["trap_type"] == "duplicate_charge" and t["document"] == doc and not any(len(k) > 1 and refs(t) <= set(k) for k in seen.values()):
            E("duplicate label without two equal lines")
    # markup on self-pay bills
    for l in live:
        if not l["code"]:
            continue
        r, key = medicare(cms, h, doc, l), (doc, l["ln"])
        high = bool(r) and not pl["insured"] and l["unit_price"] / r["rate"] >= 5.0 - 1e-9
        if high != (key in trap_refs["extreme_markup"]) and key not in trap_refs["duplicate_charge"]:
            E("markup on %s line %d: rule says %s" % (doc, l["ln"], high))
        if key in trap_refs["extreme_markup"]:
            t = next(t for t in gt["traps"] if t["trap_type"] == "extreme_markup" and key in refs(t))
            if not r or abs(r["rate"] - t["medicare_rate"]) > 0.005:
                E("medicare_rate label is not the CMS rate")
            if not is_prof(doc, l) and (raw[l["code"]][0] is None or abs(round(raw[l["code"]][0] + 1e-9, 2) - t["medicare_rate"]) > 0.005):
                E("medicare_rate label disagrees with the original CMS file for " + l["code"])
        if key in hn_refs["extreme_markup"] and high:
            E("markup hard negative is really over 5x")


def check_split(E, cms, gt, docs):
    """Every test on a doctor bill that the hospital also billed must be a read, or be labeled."""
    hosp = {l["code"] for l in docs["hospital_bill"] if l["code"] and "26" not in l["mods"]}
    family = {"93000": "93005"}
    labeled = {r for t in gt["traps"] if t["trap_type"] == "split_bill_duplicate" for r in refs(t)}
    for l in docs.get("physician_bill", []):
        row = cms.con.execute("SELECT pctc_ind FROM pfs_rvu WHERE hcpcs=? AND modifier=''", (l["code"],)).fetchone()
        tech = row and row["pctc_ind"] in ("1", "4") and "26" not in l["mods"] and (l["code"] in hosp or family.get(l["code"]) in hosp)
        if bool(tech) != (("physician_bill", l["ln"]) in labeled):
            E("split billing on doctor line %d: rule says %s" % (l["ln"], bool(tech)))


def check_text(E, cdir, man, gt, pl, docs):
    """PDFs render, text is extracted, referenced lines are really printed, and nothing leaks the answer."""
    n = 0
    if not {d["name"] for d in man["documents"]} <= ALLOWED_DOCS:
        E("document type not allowed")
    text = {}
    for d in man["documents"]:
        with open(os.path.join(cdir, d["text"])) as f:
            text[d["name"]] = f.read()
        if d["pdf"]:
            n += 1
            p = os.path.join(cdir, d["pdf"])
            r = subprocess.run(["pdftotext", "-layout", p, "-"], capture_output=True, text=True)
            if r.returncode or len(r.stdout.strip()) < 200 or r.stdout != text[d["name"]]:
                E("pdf does not render to its saved text: " + d["pdf"])
            if "SYNTHETIC SAMPLE FOR MEDBILL BENCH V3" not in r.stdout:
                E("synthetic notice missing on " + d["pdf"])
        body = "\n".join(x for x in text[d["name"]].splitlines() if "SYNTHETIC SAMPLE" not in x)
        for rx, what in ((CLINICAL, "clinical note wording"), (GIVEAWAY, "giveaway")):
            for m in rx.finditer(body):
                E("%s in %s: %r" % (what, d["name"], m.group(0)))
    for m in NOTE_LEAKS.finditer(text["patient_context"]):
        E("patient note gives away an answer: %r" % m.group(0))
    for x in gt["traps"] + gt["hard_negatives"]:
        for r in x["line_refs"] + x.get("context_refs", []):
            if not 1 <= r["line"] <= len(docs[r["document"]]):
                E("line reference out of range")
                continue
            l = docs[r["document"]][r["line"] - 1]
            if not any(re.match(r"\s*0*%d\s" % r["line"], row) and "{:,.2f}".format(abs(l["amount"])) in row for row in text[r["document"]].splitlines()):
                E("line %d is not printed on %s" % (r["line"], r["document"]))
        if x.get("trap_type") and x["trap_type"] not in CASE_LEVEL_TRAPS and not x["line_refs"]:
            E("line-level trap without a line")
    for f in ("address", "zip_code", "telephone"):
        if pl["hospital"][f].lower() not in text["hospital_bill"].lower() and gt["hospital_layout"] != "portal":
            E("hospital %s is not on the bill" % f)
    if gt["hospital_layout"] == "portal" and pl["hospital"]["city"].lower() not in text["hospital_bill"].lower():
        E("hospital city is not on the bill")
    if gt["hospital"]["printed_name"].lower() not in text["hospital_bill"].lower():
        E("printed hospital name is not on the bill")
    return n


def validate(ds):
    cms, raw = CMSTruth(), raw_opps()
    errors, rows, pdfs, used = [], [], 0, set()
    for whole, read in READ_ONLY_CODE.items():
        q = "SELECT pctc_ind, facility_total_rvu FROM pfs_rvu WHERE hcpcs=? AND modifier=''"
        if cms.con.execute(q, (whole,)).fetchone()["pctc_ind"] != "4" or cms.con.execute(q, (read,)).fetchone()["pctc_ind"] != "2":
            errors.append("READ_ONLY_CODE %s/%s is not supported by pfs_rvu" % (whole, read))
    dirs = sorted(glob.glob(os.path.join(ds, "cases", "MBB3-*")))
    for cdir in dirs:
        cid = os.path.basename(cdir)
        load = lambda p: json.load(open(p))
        gt, man = load(os.path.join(cdir, "ground_truth.json")), load(os.path.join(cdir, "manifest.json"))
        st = load(os.path.join(ds, "structured", cid + ".json"))
        pl = st["payload"]
        E = lambda m: errors.append("%s: %s" % (cid, m))
        if gt["is_clean_control"] != (not gt["traps"]) or gt["trap_count"] != len(gt["traps"]):
            E("clean flag or trap count mismatch")
        h = cms.hospital_row(gt["hospital"]["facility_id"])
        for k, col in (("name", "facility_name"), ("city", "city"), ("state", "state"), ("county", "county"), ("ownership", "hospital_ownership")):
            if gt["hospital"][k] != h[col]:
                E("hospital %s disagrees with CMS" % k)
        if gt["hospital"]["is_nonprofit"] != bool(h["is_nonprofit"]) or bool(h["is_nonprofit"]) != h["hospital_ownership"].startswith("Voluntary non-profit"):
            E("nonprofit flag disagrees with CMS")
        if any(pl["hospital"][k] != h[k] for k in ("address", "city", "state", "zip_code", "telephone", "facility_id")):
            E("hospital address block disagrees with CMS")
        loc = cms.locality_for(h["state"], h["county"])
        if (loc["mac"], loc["locality_number"]) != (gt["medicare_locality"]["mac"], gt["medicare_locality"]["number"]):
            E("Medicare locality mismatch")
        docs = {d: pl[d]["lines"] for d in BILLS if pl.get(d)}
        pdfs += check_text(E, cdir, man, gt, pl, docs)
        trap_refs, hn_refs = defaultdict(set), defaultdict(set)
        for t in gt["traps"]:
            if t["trap_type"] not in TRAP_TYPES:
                E("bad trap type " + t["trap_type"])
            if t["overcharge_usd"] is not None and t["overcharge_usd"] <= 0:
                E("non-positive overcharge on " + t["trap_id"])
            trap_refs[t["trap_type"]] |= refs(t)
        for x in gt["hard_negatives"]:
            hn_refs[x["looks_like"]] |= refs(x)
        for x in gt["traps"] + gt["hard_negatives"]:
            used |= set(x["harness_failure_mode"])
        case_traps = {(t["trap_type"], t["document"]) for t in gt["traps"] if not t["line_refs"]}
        for k, v in trap_refs.items():
            if v & hn_refs[k] and k != "split_bill_duplicate":
                E("line is both trap and hard negative for " + k)
        if case_traps & {(x["looks_like"], x["document"]) for x in gt["hard_negatives"] if not x["line_refs"]}:
            E("case-level type is both trap and hard negative")
        for doc, lines in docs.items():
            tot = round(sum(l["amount"] for l in lines), 2)
            bal = round(tot + sum(a["amount"] for a in pl[doc]["adjustments"]), 2)
            if abs(tot - pl[doc]["total_charges"]) > 0.005 or abs(bal - pl[doc]["balance"]) > 0.005 or pl[doc]["balance"] != gt["billed_balances"][doc]:
                E("%s totals do not add up" % doc)
            check_bill_lines(E, cms, raw, h, gt, pl, doc, lines, trap_refs, hn_refs)
        check_split(E, cms, gt, docs)
        if pl["insured"]:
            check_insured(E, gt, st)
        for doc, v in gt["correct_patient_owes"].items():
            touched = [t for t in gt["traps"] if t["trap_type"] != "extreme_markup" and (t["document"] in (doc, "insurer_eob") or any(r["document"] == doc for r in t["line_refs"]))]
            if v is not None and not -0.005 <= v <= pl[doc]["balance"] + 0.005:
                E("correct_patient_owes for %s is outside 0..balance" % doc)
            if not touched and (v is None or abs(v - pl[doc]["balance"]) > 0.005):
                E("%s has no trap that changes it, so correct_patient_owes must equal the balance" % doc)
        # charity, with the exact percentage
        hh, has = gt.get("household"), any(t["trap_type"] == "charity_care_eligible" for t in gt["traps"])
        if hh:
            pct = fpl_exact(hh["income"], hh["size"])
            if abs(pct - hh["fpl_pct"]) > 0.001 or fpl_2026(hh["size"]) != hh["fpl_2026"] or "{:,}".format(hh["income"]) not in open(os.path.join(cdir, "patient_context.txt")).read():
                E("FPL math or income mismatch")
            fap = gt.get("fap_stated") or DEFAULT_FAP
            should = not pl["insured"] and bool(h["is_nonprofit"]) and pct <= fap["discount_max_fpl_pct"]
            if should != has:
                E("charity label %s but rule says %s" % (has, should))
            if has:
                share = 1.0 if pct <= fap["free_care_max_fpl_pct"] else fap["discount_pct"] / 100.0
                t = next(t for t in gt["traps"] if t["trap_type"] == "charity_care_eligible")
                if abs(t["overcharge_usd"] - share * pl["hospital_bill"]["balance"]) > 0.011:
                    E("charity amount is not the right tier")
        elif has or (not pl["insured"] and h["is_nonprofit"]):
            E("self-pay at a non-profit needs a household income")
        g = pl.get("good_faith_estimate")
        for blk in (g or {}).get("blocks", []):
            doc = "hospital_bill" if blk["provider_type"] == "facility" else "physician_bill"
            over = round(pl[doc]["total_charges"] - blk["total"], 2)
            t = next((t for t in gt["traps"] if t["trap_type"] == "nsa_violation" and t["document"] == doc), None)
            if (over >= GFE_THRESHOLD_USD) != bool(t) or (t and abs(t["overcharge_usd"] - over) > 0.005):
                E("Good Faith Estimate rule mismatch, over by %.2f" % over)
        feats = {"doc:" + d["name"] for d in man["documents"]} | {"layout:" + gt["hospital_layout"], "coverage:" + ("insured" if pl["insured"] else "self-pay")}
        feats |= {"posting:" + re.sub(r"[0-9]+%| - .*| P?[0-9]{6,}", "", a["desc"]) for b in docs for a in pl[b]["adjustments"]}
        feats |= {"mod:" + m for ls in docs.values() for l in ls for m in l["mods"]}
        feats |= {"eob code:" + x for e in st["eobs"] for cl in e["claims"] for l in cl["lines"] for x in l["codes"]}
        if pl["hospital"]["facility_name"] != h["facility_name"]:
            feats.add("printed name differs from CMS")
        rows.append((gt["is_clean_control"], feats))
    unknown = used - set(HARNESS_FAILURE_MODES)
    if unknown:
        errors.append("unknown failure modes %s" % unknown)
    return dict(cases=len(dirs), pdfs=pdfs, errors=errors, warnings=style_warnings(rows), failure_modes_covered=sorted(used))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default=os.path.join(BASE, "dataset_v3"))
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    rep = validate(a.dataset)
    print("cases %d, pdfs %d, errors %d, warnings %d" % (rep["cases"], rep["pdfs"], len(rep["errors"]), len(rep["warnings"])))
    for k in ("errors", "warnings"):
        for x in rep[k]:
            print(k[:-1].upper(), x)
    print("failure modes with a case:", " ".join(rep["failure_modes_covered"]))
    if a.out:
        with open(a.out, "w") as f:
            json.dump(rep, f, indent=2)
    raise SystemExit(1 if rep["errors"] else 0)


if __name__ == "__main__":
    main()
