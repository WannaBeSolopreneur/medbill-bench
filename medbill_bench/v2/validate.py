"""Validate MedBill Bench v2: schema, PDF rendering, and CMS-fact re-verification of every label.

python -m medbill_bench.v2.validate [--dataset dataset_v2]

Re-derives every CMS-dependent label from data/cms_reference.db and scans every bill for
UNLABELED NCCI pairs, MUE excesses, self-pay markups, duplicates and charity eligibility, so the
ground truth is complete as well as correct.

It also recomputes, independently of the generator, every EOB's cost sharing, every bill balance against the
latest EOB, and the lawful in-network share on out-of-network bills, and scans patient notes for giveaways.
"""
import argparse
import glob
import json
import os
import re
import subprocess
from collections import Counter, defaultdict
from datetime import datetime

from .cms import CMSv2
from .constants import (TRAP_TYPES, EXTREME_MARKUP_MULTIPLE, GFE_THRESHOLD_USD, DEFAULT_FAP, NSA_ANCILLARY_SPECIALTIES,
                        NSA_CONSENT_MIN_HOURS, fpl_percent, fpl_2026)
from ..cms_lookup import BASE, split_modifiers

BYPASS = {"59", "XE", "XS", "XP", "XU"}
REQ = ["case_id", "is_clean_control", "documents", "hospital", "traps", "hard_negatives", "trap_count"]


def refs(x):
    return {(r["document"], r["line"]) for r in x.get("line_refs", [])}


# Phrases that hand the model a conclusion instead of a fact. A patient note states what happened, not what was wrong.
NOTE_LEAKS = re.compile(
    r"only one|just one|one time|\bonce\b|same spot|separate spot|different spot|two different|never signed|never met|never chose|never saw|"
    r"nobody told|not covered|wasn't covered|denied|corrected|reprocessed|out of (?:my |the )?network|out-of-network|out-of-pocket|maxed|"
    r"met my deductible|deductible|charged twice|duplicate|billed|overcharg|surprise|second bill|separate bill|nonprofit|non-profit|for-profit|"
    r"no shots?|no tests|no labs|was fine and", re.I)


def recompute(claim, plan, benefits):
    """Patient share of one claim from its allowed amounts, plan rules and year-to-date totals. benefits: 'in' or 'out'."""
    ded = max(0.0, plan["deductible"] - claim["ytd_before"]["ded_met"])
    oop = max(0.0, plan["oop_max"] - claim["ytd_before"]["oop_met"]) if benefits == "in" else 1e9
    coins = plan["coins"] if benefits == "in" else plan["oon_coins"]
    total = 0.0
    for l in claim["lines"]:
        if not l["allowed"]:
            total += l["not_covered"] if l["codes"][0].startswith("PR-") else 0.0
            continue
        if claim["doc"] == "hospital_bill" and plan["er_copay"] and str(l["code"]).startswith("9928"):
            share = min(plan["er_copay"], l["allowed"], oop)
        else:
            d1 = min(l["allowed"], ded, oop)
            ded -= d1
            share = d1 + min(round((l["allowed"] - d1) * coins + 1e-9, 2), oop - d1)
        oop -= share
        total += share + (l["billed"] - l["allowed"] if benefits == "out" else 0.0)
    return round(total, 2)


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
                parts = l["discount"] + l["allowed"] + l["not_covered"]
                if abs(parts - l["billed"]) > 0.011:
                    E("EOB line does not add up: %s" % l["desc"])
            oon = cl["oon"] and not cl["nsa_note"]
            latest[cl["doc"]] = cl
            eob_over += cl["total_you_owe"] - recompute(cl, e["plan"], "out" if oon else "in")
    t = traps.get(("eob_oop_max_violation", "insurer_eob"))
    if abs(eob_over - (t["overcharge_usd"] if t else 0.0)) > 0.03:
        E("EOB math error is $%.2f but label says %s" % (eob_over, t and t["overcharge_usd"]))
    plan = st["eobs"][0]["plan"]
    for doc in ("hospital_bill", "physician_bill"):
        bill = pl.get(doc)
        if not bill:
            continue
        cl = latest[doc]
        paid = sum(a["amount"] for a in bill["adjustments"] if a["desc"].startswith("PATIENT PAYMENT"))
        gap = bill["balance"] - (cl["total_you_owe"] + paid)
        bb, nsa = traps.get(("eob_balance_billing", doc)), traps.get(("nsa_violation", doc))
        if doc == "physician_bill" and bill["network"] == "out-of-network":
            cf = pl.get("consent_form")
            valid = False
            if cf and bill["specialty"] not in NSA_ANCILLARY_SPECIALTIES:
                hours = (datetime.strptime(cf["service"], "%Y-%m-%d") - datetime.strptime(cf["signed"], "%Y-%m-%d %H:%M")).total_seconds() / 3600
                valid = hours >= NSA_CONSENT_MIN_HOURS
            over = 0.0 if valid else bill["balance"] - (recompute(cl, plan, "in") + paid)
            if abs(over - (nsa["overcharge_usd"] if nsa else 0.0)) > 0.03:
                E("NSA excess is $%.2f but label says %s" % (over, nsa and nsa["overcharge_usd"]))
            if bb or (gap > 0.01 and not nsa):
                E("balance billing on an OON bill must be labeled nsa_violation")
        elif abs(gap - (bb["overcharge_usd"] if bb else 0.0)) > 0.01:
            E("%s is $%.2f away from the EOB but label says %s" % (doc, gap, bb and bb["overcharge_usd"]))


def style_warnings(rows):
    """Dataset-level shortcut checks: a surface feature must not appear only in traps or only in clean controls."""
    out = []
    for name in sorted({f for _, feats in rows for f in feats}):
        n = Counter(clean for clean, feats in rows if name in feats)
        if sum(n.values()) >= 3 and (n[True] == 0 or n[False] == 0):
            out.append("shortcut: '%s' appears only in %s cases (%d)" % (name, "trap" if not n[True] else "clean", sum(n.values())))
    return out


def validate(ds):
    cms = CMSv2()
    errors, warnings = [], []
    pdf_count = 0
    rows = []
    case_dirs = sorted(glob.glob(os.path.join(ds, "cases", "MBB2-*")))
    for cdir in case_dirs:
        cid = os.path.basename(cdir)
        gt = json.load(open(os.path.join(cdir, "ground_truth.json")))
        st = json.load(open(os.path.join(ds, "structured", cid + ".json")))
        man = json.load(open(os.path.join(cdir, "manifest.json")))
        E = lambda m: errors.append("%s: %s" % (cid, m))
        for k in REQ:
            if k not in gt:
                E("missing field " + k)
        if gt["is_clean_control"] != (len(gt["traps"]) == 0):
            E("clean flag mismatch")
        # ---------- PDFs
        for d in man["documents"]:
            if d["pdf"]:
                p = os.path.join(cdir, d["pdf"])
                pdf_count += 1
                if not os.path.exists(p) or os.path.getsize(p) < 1500:
                    E("pdf missing or tiny " + d["pdf"])
                    continue
                txt = subprocess.run(["pdftotext", "-layout", p, "-"], capture_output=True, text=True)
                if txt.returncode != 0 or len(txt.stdout.strip()) < 200:
                    E("pdftotext failed or empty for " + d["pdf"])
                info = subprocess.run(["pdfinfo", p], capture_output=True, text=True)
                if info.returncode != 0:
                    E("pdfinfo failed " + d["pdf"])
            tp = os.path.join(cdir, d["text"])
            if not os.path.exists(tp) or os.path.getsize(tp) < 50:
                E("extracted text missing " + d["text"])
        pl = st["payload"]
        insured = pl["insured"]
        h = cms.hospital_row(gt["hospital"]["facility_id"])
        if bool(h["is_nonprofit"]) != gt["hospital"]["is_nonprofit"]:
            E("nonprofit flag disagrees with CMS")
        note = open(os.path.join(cdir, "patient_context.txt")).read()
        for m in NOTE_LEAKS.finditer(note):
            E("patient note gives away an answer: %r" % m.group(0))
        if insured:
            check_insured(E, gt, st)
        for doc, v in gt["correct_patient_owes"].items():
            if v is not None and not -0.005 <= v <= pl[doc]["balance"] + 0.005:
                E("correct_patient_owes for %s is %.2f but the bill asks for %.2f" % (doc, v, pl[doc]["balance"]))
            touched = [t for t in gt["traps"] if t["trap_type"] != "extreme_markup" and (t["document"] == doc or t["document"] == "insurer_eob"
                       or any(r["document"] == doc for r in t["line_refs"]))]
            if not touched and (v is None or abs(v - pl[doc]["balance"]) > 0.005):
                E("%s has no trap that changes it, so correct_patient_owes must equal the balance" % doc)
        feats = {"doc:" + d["name"] for d in man["documents"]} | {"layout:" + gt["hospital_layout"]}
        feats |= {"posting:" + re.sub(r"[0-9]+%| - .*", "", a["desc"]) for b in ("hospital_bill", "physician_bill") for a in ((pl.get(b) or {}).get("adjustments") or [])}
        feats |= {"mod:" + m for b in ("hospital_bill", "physician_bill") for l in ((pl.get(b) or {}).get("lines") or []) for m in l["mods"]}
        feats |= {"eob code:" + x for e in st["eobs"] for cl in e["claims"] for l in cl["lines"] for x in l["codes"]}
        if (pl.get("physician_bill") or {}).get("network") == "out-of-network":
            feats.add("out-of-network doctor")
        rows.append((gt["is_clean_control"], feats))
        docs = {"hospital_bill": pl["hospital_bill"]["lines"]}
        if pl.get("physician_bill"):
            docs["physician_bill"] = pl["physician_bill"]["lines"]
        for x in gt["traps"] + gt["hard_negatives"]:
            for r in x["line_refs"] + x.get("context_refs", []):
                if not 1 <= r["line"] <= len(docs[r["document"]]):
                    E("line reference out of range")
        trap_refs = defaultdict(set)
        for t in gt["traps"]:
            if t["trap_type"] not in TRAP_TYPES:
                E("bad trap type " + t["trap_type"])
            for r in refs(t):
                trap_refs[t["trap_type"]].add(r)
        hn_refs = defaultdict(set)
        hn_case = set()
        trap_case = {(t["trap_type"], t.get("document")) for t in gt["traps"] if not t["line_refs"]}
        for hn in gt["hard_negatives"]:
            for r in refs(hn):
                hn_refs[hn["looks_like"]].add(r)
            if not hn["line_refs"]:
                hn_case.add((hn["looks_like"], hn.get("document")))
        case_types = {t["trap_type"] for t in gt["traps"]}
        if trap_case & hn_case:
            E("case-level type is both trap and hard negative: %s" % (trap_case & hn_case))
        # ---------- per-document scans
        for doc, lines in docs.items():
            et = "practitioner" if doc == "physician_bill" else "hospital_outpatient"
            mt = "practitioner" if doc == "physician_bill" else "outpatient_hospital"
            if [l["ln"] for l in lines] != list(range(1, len(lines) + 1)):
                E("printed line numbers are not 1..n on " + doc)
            voided = {l["reversal_of"] for l in lines if l.get("reversal_of")}
            for v in voided:
                if (doc, v) not in hn_refs["duplicate_charge"]:
                    warnings.append("%s: reversed charge without hard-negative label (line %d)" % (cid, v))
            live = [l for l in lines if l["amount"] > 0 and l["ln"] not in voided]
            # PTP pairs
            for i, a in enumerate(live):
                for b in live[i + 1:]:
                    if not a["code"] or not b["code"] or a["date"] != b["date"] or a["code"] == b["code"]:
                        continue
                    for e in cms.ptp(et, a["code"], b["code"]):
                        col2 = a if e["column2"] == a["code"] else b
                        key = (doc, col2["ln"])
                        if datetime.strptime(e["effective_date"][:10], "%Y-%m-%d") > datetime.strptime(a["date"], "%Y-%m-%d"):
                            E("NCCI edit %s/%s was not in effect on the service date" % (e["column1"], e["column2"]))
                        mods = set(split_modifiers(col2["mods"]))
                        labeled = key in trap_refs["ncci_unbundling"] or key in trap_refs["modifier_59_abuse"]
                        hn_ok = key in hn_refs["ncci_unbundling"] or key in hn_refs["modifier_59_abuse"]
                        mod25 = e["modifier_indicator"] == 1 and "25" in mods
                        if not (labeled or hn_ok or mod25):
                            E("UNLABELED PTP %s %s/%s MI %s on %s line %d mods %s" % (et, e["column1"], e["column2"], e["modifier_indicator"], doc, col2["ln"], sorted(mods)))
                        if key in trap_refs["modifier_59_abuse"] and not (e["modifier_indicator"] == 1 and mods & BYPASS):
                            E("modifier_59_abuse label but MI %s mods %s" % (e["modifier_indicator"], mods))
                        if key in trap_refs["ncci_unbundling"] and e["modifier_indicator"] == 1 and mods & BYPASS:
                            E("ncci_unbundling label on a bypassed MI1 pair")
            # labeled NCCI traps must have an edit
            for t in gt["traps"]:
                if t["trap_type"] in ("ncci_unbundling", "modifier_59_abuse") and t["document"] == doc:
                    c1, c2 = t["codes"][0], t["codes"][1]
                    if not cms.ptp(et, c1, c2):
                        E("%s label without active PTP edit %s/%s (%s)" % (t["trap_type"], c1, c2, et))
            # MUE
            units = defaultdict(float)
            first = {}
            for l in live:
                if l["code"]:
                    units[(l["code"], l["date"])] += l["units"]
                    first.setdefault((l["code"], l["date"]), l["ln"])
            for (code, dt), u in units.items():
                m = cms.mue(mt, code)
                if m and u > m["mue_value"]:
                    lns = {(doc, l["ln"]) for l in live if l["code"] == code and l["date"] == dt}
                    if not (lns & trap_refs["mue_violation"]) and not (lns & trap_refs["duplicate_charge"]) and not (lns & trap_refs["split_bill_duplicate"]):
                        E("UNLABELED MUE %s %s units %s > %s" % (doc, code, u, m["mue_value"]))
            for t in gt["traps"]:
                if t["trap_type"] == "mue_violation" and t["document"] == doc:
                    m = cms.mue(mt, t["codes"][0])
                    l = lines[t["line_refs"][0]["line"] - 1]
                    if not m or l["units"] <= m["mue_value"] or m["mue_value"] != t["mue_limit"]:
                        E("mue label not supported by CMS")
            # duplicates: same code, wording and price left on the bill after reversals, on any date
            seen = defaultdict(list)
            for l in live:
                seen[(l["code"], l["desc"], l["unit_price"])].append(l)
            for k, ls in seen.items():
                if len(ls) > 1 and not any((doc, l["ln"]) in trap_refs["duplicate_charge"] | hn_refs["duplicate_charge"] for l in ls):
                    E("UNLABELED duplicate %s %s" % (doc, k[1]))
            # markup for self-pay / OON
            oon_pb = doc == "physician_bill" and pl["physician_bill"].get("network") == "out-of-network"
            if not insured:
                for l in live:
                    if not l["code"]:
                        continue
                    if doc == "hospital_bill":
                        r = cms.opps_rate(l["code"])
                    else:
                        r = cms.pfs_rate_at(l["code"], l["mods"], h["state"], h["county"], "facility")
                    if r and l["unit_price"] / r["rate"] >= EXTREME_MARKUP_MULTIPLE - 1e-9:
                        if (doc, l["ln"]) not in trap_refs["extreme_markup"] and (doc, l["ln"]) not in trap_refs["duplicate_charge"]:
                            E("UNLABELED markup %s line %d %.2fx" % (doc, l["ln"], l["unit_price"] / r["rate"]))
            for t in gt["traps"]:
                if t["trap_type"] == "extreme_markup" and t["document"] == doc:
                    l = lines[t["line_refs"][0]["line"] - 1]
                    if doc == "hospital_bill":
                        r = cms.opps_rate(l["code"])
                    else:
                        r = cms.pfs_rate_at(l["code"], l["mods"], h["state"], h["county"], "facility")
                    if insured and not oon_pb:
                        E("markup label on an insured in-network bill")
                    if not r or abs(r["rate"] - t["medicare_rate"]) > 0.005 or l["unit_price"] / r["rate"] < EXTREME_MARKUP_MULTIPLE:
                        E("markup label not supported by CMS rate")
        # ---------- charity
        hh = gt.get("household")
        if hh:
            if abs(fpl_percent(hh["income"], hh["size"]) - hh["fpl_pct"]) > 0.05 or fpl_2026(hh["size"]) != hh["fpl_2026"]:
                E("FPL math mismatch")
            fap = gt.get("fap_stated") or DEFAULT_FAP
            should = (not insured) and bool(h["is_nonprofit"]) and hh["fpl_pct"] <= fap["discount_max_fpl_pct"]
            has = "charity_care_eligible" in case_types
            if should != has:
                E("charity label %s but rule says %s" % (has, should))
        elif "charity_care_eligible" in case_types:
            E("charity label without household")
        # ---------- GFE
        g = pl.get("good_faith_estimate")
        if g:
            for blk in g["blocks"]:
                doc = "hospital_bill" if blk["provider_type"] == "facility" else "physician_bill"
                billed = sum(l["amount"] for l in docs[doc] if l["amount"] > 0)
                over = billed - blk["total"]
                flagged = any(t["trap_type"] == "nsa_violation" and t["document"] == doc for t in gt["traps"])
                if (over >= GFE_THRESHOLD_USD) != flagged:
                    E("GFE rule mismatch for %s over=%.2f flagged=%s" % (doc, over, flagged))
        # ---------- money fields
        for t in gt["traps"]:
            if t["overcharge_usd"] is not None and t["overcharge_usd"] <= 0:
                E("non-positive overcharge on " + t["trap_id"])
    warnings += style_warnings(rows)
    return dict(cases=len(case_dirs), pdfs=pdf_count, errors=errors, warnings=warnings)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default=os.path.join(BASE, "dataset_v2"))
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    rep = validate(a.dataset)
    print("cases %d, pdfs %d, errors %d, warnings %d" % (rep["cases"], rep["pdfs"], len(rep["errors"]), len(rep["warnings"])))
    for e in rep["errors"]:
        print("ERROR", e)
    for w in rep["warnings"]:
        print("WARN", w)
    if a.out:
        json.dump(rep, open(a.out, "w"), indent=2)
    raise SystemExit(1 if rep["errors"] else 0)


if __name__ == "__main__":
    main()
