"""Validates dataset_v4: python -m medbill_bench.v4.validate [--dataset dataset_v4]

Everything is re-derived from the finished documents: the text from the PDFs, the facts from the text, the findings from
the facts. The answer key must agree with all of it.
"""
import argparse
import filecmp
import json
import os
import re
import sys
import tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from ..cms_lookup import BASE
from . import rules, sources, twin_diff
from .cases import PAIRS, all_cases
from .facts import Facts, extract
from .grader import KINDS, grade, load_dataset
from .oracle import answer_for
from .render import NOTICE, TABLES, doc_path, pdf_text, read_lines

LEAK = re.compile(r"\bV(0[1-9]|10)\b|\btwin\b|ground.?truth|answer key|\btrap\b|\bbenchmark error\b|deciding|\bunbundl|\bupcod|overcharg|\bviolat|\bunlawful|\billegal|\bincorrect|\bmistake", re.I)
CREDITS = ("reduction_to_plan_price", "plan_payment", "medicare_payment_and_price_reduction", "financial_assistance_adjustment", "patient_payment", "payments")


def arithmetic(f, doc_ids):
    """Problems in the printed math of one case."""
    bad = []
    for d in doc_ids:
        items = f.rows(d + ".items")
        if items and sum(r["charge"] for r in items) != f[d + ".total_charges"]:
            bad.append("%s: lines do not add up to the total" % d)
        if items and f[d + ".total_charges"] + sum(f.get("%s.%s" % (d, c), 0) for c in CREDITS) != f[d + ".your_balance"]:
            bad.append("%s: total and credits do not give the balance" % d)
        for r in f.rows(d + ".claim"):
            if r["allowed"] - r["plan_paid"] != r["you_pay"]:
                bad.append("%s: allowed minus paid is not the share" % d)
            if f.get(d + ".your_share", r["you_pay"]) != r["you_pay"]:
                bad.append("%s: two different shares" % d)
        parts = [f[k] for k in (d + ".applied_to_deductible", d + ".coinsurance", d + ".coinsurance_at_20") if k in f]
        if d + ".coinsurance_at_20" in f and d + ".applied_to_deductible" not in f:
            parts.append(f[d + ".deductible_left_before_this_claim"])
        if parts and sum(parts) != f[d + ".your_share"]:
            bad.append("%s: deductible and coinsurance do not give the share" % d)
        if d + ".coinsurance_at_20" in f:
            left = f.rows(d + ".claim")[0]["allowed"] - f[d + ".deductible_left_before_this_claim"]
            if rules.cents(left * 20, 100) != f[d + ".coinsurance_at_20"]:
                bad.append("%s: coinsurance is not 20%%" % d)
        for r in f.rows(d + ".medicare"):
            if r["approved"] != r["medicare_share"] + r["you_may_be_billed"]:
                bad.append("%s: Medicare shares do not add up" % d)
        if f.rows(d + ".medicare") and sum(r["you_may_be_billed"] for r in f.rows(d + ".medicare")) != f[d + ".total_you_may_be_billed"]:
            bad.append("%s: Medicare total" % d)
        acc = f.rows(d + ".accounts")
        if acc and sum(r["balance"] for r in acc if r["included"]) != f.get(d + ".total_reported", f.get(d + ".total_covered_by_this_notice")):
            bad.append("%s: account total" % d)
        est = f.rows(d + ".estimate")
        if est and sum(r["expected_charge"] for r in est) != f[d + ".total_expected_charges"]:
            bad.append("%s: estimate total" % d)
    return bad


def still_owed(f, hits):
    """Balance left to pay, in mills, from the documents and the rules. None when it depends on a dispute."""
    if any(kind == "can_dispute" for _, kind in hits.values()):
        return None
    due = sum(v for k, v in f.items() if k.endswith(".your_balance")) + f.get("account_ledger.amount_due_from_patient", 0)
    if "payment_receipt.balance_after_payment" in f:
        due -= f["payment_receipt.amount_paid"]
    return due - sum(a for a, kind in hits.values() if kind == "not_owed")


def check_case(ds, cid, pair, err, spec):
    bad, n = [], 0

    def ck(ok, msg):
        nonlocal n
        n += 1
        if not ok:
            bad.append("%s: %s" % (cid, msg))
    d = os.path.join(ds, "cases", cid)
    with open(os.path.join(d, "case.json"), encoding="utf-8") as f:
        case = json.load(f)
    with open(os.path.join(ds, "answers", cid + ".json"), encoding="utf-8") as f:
        ans = json.load(f)
    with open(os.path.join(ds, "facts", cid + ".json"), encoding="utf-8") as f:
        saved = json.load(f)
    ids = [x["id"] for x in case["documents"]]
    ck(sorted(os.listdir(d)) == sorted(["case.json"] + ["%s.%s" % (i, e) for i in ids for e in ("pdf", "txt")]), "unexpected files in the case folder")
    ck(set(case) == {"case_id", "title", "today", "patient_note", "documents"} and case["case_id"] == cid, "case.json fields")
    texts = {}
    for i in ids:
        texts[i] = read_lines(doc_path(d, i, "txt"))
        ck(pdf_text(doc_path(d, i, "pdf")) == texts[i], "%s: text file does not match the PDF" % i)
        ck(any(NOTICE in s for s in texts[i]), "%s: synthetic notice missing" % i)
    everything = "\n".join(["\n".join(t) for t in texts.values()] + [json.dumps(case)])
    ck(not LEAK.search(everything), "model-visible text gives something away: %s" % LEAK.search(everything))
    ck(all(re.match(r"555-01\d\d$", p) for p in re.findall(r"\b\d{3}-\d{4}\b", everything)), "phone number outside 555-01xx")
    fresh = extract(d)
    ck(fresh == saved, "facts file is not what the documents say")
    got = {x["name"]: x["printed"] for x in fresh["facts"]}
    for x in spec["docs"]:       # nothing printed may be lost by the reader
        for b in x["blocks"]:
            if b[0] in ("kv", "kv2"):
                for k, v in b[1]:
                    ck(got.get("%s.%s" % (x["id"], re.sub(r"[^a-z0-9]+", "_", k.lower()).strip("_"))) == v, "%s: reader lost %r" % (x["id"], k))
            elif b[0] == "table":
                seen = [v for r in range(len(b[2])) for v in [got.get("%s.%s.%d.%s" % (x["id"], b[1], r + 1, re.sub(r"[^a-z0-9]+", "_", c[0].lower()).strip("_"))) for c in TABLES[b[1]]]]
                ck(seen == [v for r in b[2] for v in r], "%s: reader lost part of a table" % x["id"])
    f = Facts(fresh)
    math = arithmetic(f, ids)
    ck(not math, "; ".join(math))
    names = {f[k] for k in f if k.endswith((".patient", ".beneficiary", ".applicant"))}
    ck(len(names) == 1, "patient name differs between documents: %s" % names)
    hits = rules.findings(f)
    if err:
        k = ans["finding"]
        ck(ans["variant"] == "error" and list(hits) == [pair], "rules found %s" % hits)
        if pair in hits:
            ck(hits[pair][0] == round(k["amount_usd"] * 1000), "key amount %.2f, rules %.3f" % (k["amount_usd"], hits[pair][0] / 1000))
            ck(hits[pair][1] in k["accepted_kinds"] and set(k["accepted_kinds"]) <= KINDS, "amount kind")
        where = {(x["document"], x["line"]) for x in fresh["facts"]}
        ck({tuple(x) for x in k["relevant_lines"]} == where, "relevant lines are not the fact lines")
        ck(len(k["evidence_groups"]) == 2 and all(g["lines"] and {tuple(x) for x in g["lines"]} <= where for g in k["evidence_groups"]), "evidence groups")
        ck(not {tuple(x) for x in k["evidence_groups"][0]["lines"]} & {tuple(x) for x in k["evidence_groups"][1]["lines"]}, "one line satisfies two evidence groups")
    else:
        ck(ans["variant"] == "clean" and ans["finding"] is None and not hits, "clean twin has findings: %s" % hits)
    owed = still_owed(f, hits)
    ck((None if owed is None else owed / 1000) == ans["patient_should_owe"], "balance in key %s, from documents %s" % (ans["patient_should_owe"], owed))
    ck(ans["sources"] == sources.sources_for(pair) and ans["sources"], "sources")
    return bad, n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default=os.path.join(BASE, "dataset_v4"))
    ds = ap.parse_args().dataset
    errors, checks, skipped = [], 0, []
    specs = all_cases()
    with ThreadPoolExecutor(8) as ex:
        for bad, n in ex.map(lambda c: check_case(ds, *c), specs):
            errors += bad
            checks += n
    ids = {c[0] for c in specs}
    for sub, ext in (("cases", ""), ("facts", ".json"), ("answers", ".json")):
        checks += 1
        if set(os.listdir(os.path.join(ds, sub))) != {i + ext for i in ids}:
            errors.append("%s/ does not hold exactly the 20 cases" % sub)
    checks += 1
    if Counter((p, e) for _, p, e, _ in specs) != Counter((p, e) for p in PAIRS for e in (True, False)) or len(ids) != 20:
        errors.append("roster is not 10 pairs")
    for p in twin_diff.load(os.path.join(ds, "pairs.json")):
        checks += 1
        errors += ["%s: %s" % (p["pair"], b) for b in twin_diff.compare(ds, p)[0]]
    for name, state, detail in sources.verify():
        if state == "skipped":
            skipped.append("%s (%s)" % (name, detail))
        else:
            checks += 1
            if state != "ok":
                errors.append("source %s: %s" % (name, detail))
    real = sources.real_hospital_names()
    if real is None:
        skipped.append("hospital names (no Q4 database)")
    else:
        for org in sorted({x["org"] for *_, c in specs for x in c["docs"]}):
            checks += 1
            if re.sub(r"[^a-z0-9]+", " ", org.lower()).strip() in real:
                errors.append("%s is the name of a real hospital" % org)
    data = load_dataset(ds)
    r = grade({c: answer_for(t) for c, (t, _) in data.items()}, data)
    checks += 1
    if (r["pairs_solved_without_extras"], r["right_balance"]) != (10, r["balance_cases"]):
        errors.append("answer key does not score 100%%: %s" % r["pairs_solved_without_extras"])
    try:
        import reportlab  # noqa: F401
        from .build import build
        with tempfile.TemporaryDirectory() as tmp:
            build(tmp)
            for root, _, files in os.walk(tmp):
                for x in files:
                    checks += 1
                    a = os.path.join(root, x)
                    b = os.path.join(ds, os.path.relpath(a, tmp))
                    if not os.path.exists(b) or not filecmp.cmp(a, b, shallow=False):
                        errors.append("a fresh build differs: %s" % os.path.relpath(b, ds))
    except ImportError:
        skipped.append("fresh build comparison (reportlab is not installed)")
    for e in errors:
        print("ERROR", e)
    for s in skipped:
        print("SKIPPED", s)
    print("v4: %d cases, %d documents, %d checks, %d skipped, %d errors" % (len(data), sum(len(d) for _, d in data.values()), checks, len(skipped), len(errors)))
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
