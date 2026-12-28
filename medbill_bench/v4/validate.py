"""Validates a v4 dataset: python -m medbill_bench.v4.validate [--dataset dataset_v4 | dataset_v4_private]

Everything is re-derived from the finished documents: the text from the PDFs, the facts from the text, the findings from
the facts. The answer key must agree with all of it. Which cases a folder must hold comes from roster.py. For a private folder
the cases are drawn again from its SEED file.
"""
import argparse
import filecmp
import json
import os
import re
import sqlite3
import sys
import tempfile
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from datetime import date

from ..cms_lookup import BASE
from . import rules, sources, twin_diff
from .facts import Facts, extract
from .grader import KINDS, TOLERANCE, TRACKS, grade, key_findings, load_dataset, perfect
from .oracle import answer_for
from .ledger import PAID_BY_PATIENT
from .render import NOTICE, TABLES, doc_path, pdf_text, read_lines
from .roster import BUCKETS, TARGET, is_private, specs_for

LEAK = re.compile(r"\bV(0[1-9]|1\d|2[0-4])\b|\btwin\b|ground.?truth|answer key|\btrap\b|\bbenchmark error\b|deciding|\bunbundl|\bupcod|overcharg|\bviolat|\bunlawful|\billegal|\bincorrect|\bmistake", re.I)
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
        items = f.rows(d + ".lines")
        if items:
            if sum(r["charge"] for r in items) != f[d + ".total_charges"]:
                bad.append("%s: lines do not add up to the total" % d)
            if sum(r["your_share"] for r in items) != f[d + ".your_share"]:
                bad.append("%s: line shares do not add up to the share" % d)
            if f[d + ".your_share"] + sum(f.get("%s.%s" % (d, c), 0) for c in PAID_BY_PATIENT) != f[d + ".your_balance"]:
                bad.append("%s: share and payments do not give the balance" % d)
            for r in items:
                if r["your_share"] != rules.cents(r["allowed"] * f[d + ".your_coinsurance_rate"], 100_000):
                    bad.append("%s: a line share is not the printed coinsurance" % d)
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


def check_key(f, ans, fresh):
    """Problems in the answer key, compared with what the rules find in the facts. Works for one finding or several."""
    bad, result, keys = [], rules.settle(f), key_findings(ans)
    many = "findings" in ans
    got = {((x.rule, x.doc, x.row) if many else x.rule): (x, also) for x, also in result["findings"]}
    want = {((k["rule"], *k["at"]) if many else k["rule"]): k for k in keys}
    if set(got) != set(want) or len(want) != len(keys):
        return ["rules found %s, key has %s" % (sorted(got), sorted(want))]
    line_of = {x["name"]: (x["document"], x["line"]) for x in fresh["facts"]}
    where = set(line_of.values())
    groups = {}
    for at, k in want.items():
        x, also = got[at]
        name = "%s: " % k["rule"]
        if x.mills != round(k["amount_usd"] * 1000):
            bad.append(name + "key amount %.2f, rules %.3f" % (k["amount_usd"], x.mills / 1000))
        if many and [round(a * 1000) for a in k["also_accepted_usd"]] != also:
            bad.append(name + "other accepted amounts %s, rules %s" % (k["also_accepted_usd"], [a / 1000 for a in also]))
        if x.kind not in k["accepted_kinds"] or not set(k["accepted_kinds"]) <= KINDS or (x.kind == "can_dispute") != (k["accepted_kinds"] == ["can_dispute"]):
            bad.append(name + "amount kind")
        if {tuple(y) for y in k["relevant_lines"]} != where:
            bad.append(name + "relevant lines are not the fact lines")
        g = groups[at] = [{tuple(y) for y in h["lines"]} for h in k["evidence_groups"]]
        one_line = x.facts and len({line_of[n] for n in x.facts}) == 1       # too many units or a high price can sit on one line
        if len(g) < (1 if one_line else 2) or not all(y and y <= where for y in g) or any(a & b for i, a in enumerate(g) for b in g[:i]):
            bad.append(name + "evidence groups are missing, empty or overlap")
        if x.facts and not all(y & {line_of[n] for n in x.facts} for y in g):
            bad.append(name + "an evidence group has no line that the rule rests on")
    amounts = {at: [k["amount_usd"]] + k.get("also_accepted_usd", []) for at, k in want.items()}
    for a in want:              # one answer must not fit two problems, or the score per rule would be a guess
        for b in want:
            if a < b and any(abs(x - y) <= 2 * TOLERANCE for x in amounts[a] for y in amounts[b]) and all(any(g & h for h in groups[b]) for g in groups[a]) and not (want[a].get("concepts") and want[b].get("concepts")):
                bad.append("%s and %s can be satisfied by the same answer" % (a, b))
    owed = sorted({x / 1000 for x in result["owed"]})
    if not many and len(owed) > 1:
        owed = [None]           # the pilot leaves the balance open when a dispute decides it
    printed = ans["accepted_balances_usd"] if many else [ans["patient_should_owe"]]
    if sorted(printed, key=str) != sorted(owed, key=str) or ans["patient_should_owe"] not in printed:
        bad.append("balance in key %s, from documents %s" % (printed, owed))
    if many:
        if sorted(ans["accepted_balances_no_tools_usd"]) != [x / 1000 for x in rules.balances_without_lookups(f)]:
            bad.append("balances without a fee schedule %s, rules %s" % (ans["accepted_balances_no_tools_usd"], [x / 1000 for x in rules.balances_without_lookups(f)]))
        if any(k["needs_fee_schedule"] is not (k["rule"] in sources.NEEDS_FEE_SCHEDULE) for k in keys + ans["absorbed"]):
            bad.append("the mark for problems that need the fee schedule")
    covered = [d for d in rules.run(f).left if d + ".hospital_ownership" in f and rules.covered_501r(f, d)]
    if ans.get("neutral_notice", {}).get("bills", []) != covered:
        bad.append("the bills of 501(c)(3) hospitals without an assistance notice")
    for k in keys:
        for g in k["evidence_groups"]:
            names = [n for n in line_of if line_of[n] in {tuple(y) for y in g["lines"]}]
            for doc in {n.split(".")[0] for n in names if n.partition(".")[2] in ("your_balance", "your_share", "your_in_network_share", "claim.1.you_pay")}:
                same = [doc + c for c in ((".your_balance", ".your_share") if doc + ".your_balance" in f else (".your_share", ".your_in_network_share", ".claim.1.you_pay") if doc + ".claim.1.you_pay" in f else ())]
                if any(n in line_of and n not in names for n in same):
                    bad.append("%s: %s states the same share on a line that the key does not accept" % (k["rule"], doc))
    ledger = rules.run(f)
    if sum(ledger.printed.values()) - sum(ledger.left.values()) != sum(x.mills for x in ledger.found if x.kind != "refund_due"):
        bad.append("the amounts do not add up to the change in what the patient is asked to pay")
    if many:
        gone = {(x.rule, x.doc, x.row): x.mills for x in result["absorbed"]}
        if gone != {(k["rule"], *k["at"]): round(k["amount_alone_usd"] * 1000) for k in ans["absorbed"]}:
            bad.append("absorbed problems in key %s, rules %s" % (ans["absorbed"], gone))
        flagged = {line_of[n] for at in got if at[2] for n in line_of if re.match(r"%s\.(items|lines)\.%d\." % at[1:], n)}
        for h in ans["hard_negatives"]:
            if flagged & {tuple(x) for x in h["lines"]}:
                bad.append("hard negative is a finding: " + h["about"])
        for d in ledger.left:
            if ledger.get(d + ".bill_type") is None:
                bad.append("%s prints no bill type, so the claim rules would skip it" % d)
    return bad


def bucket(ans):
    n = len(key_findings(ans))
    return "clean" if not n else str(n) if n < 3 else "3-5" if n <= 5 else "more"


FUTURE = ("due_date", "earliest_reporting_date")


def reference_problems(ans, con):
    """Every CMS value an answer file lists, looked up in the Q4 2026 database again."""
    bad = []
    one = lambda q, *a: con.execute(q, a).fetchone()
    for v in ans.get("reference_values", []):
        t, k, want = v["table"], v["key"], v["value"]
        code, _, mod = k.partition("-")
        if t == "pfs_rvu":
            side = "facility_pe_rvu" if "facility" in v["what"] else "nonfac_pe_rvu"
            got = [round(x * 100) for x in one("SELECT work_rvu, %s, mp_rvu FROM pfs_rvu WHERE hcpcs=? AND modifier=?" % side, code, mod)]
        elif t in ("pfs_rvu global_days", "pfs_rvu endo_base"):
            got = one("SELECT %s FROM pfs_rvu WHERE hcpcs=? AND modifier=''" % t.split()[1], k)[0]
        elif t == "gpci":
            got = [round(x * 1000) for x in one("SELECT pw_gpci_with_floor, pe_gpci, mp_gpci FROM gpci WHERE TRIM(mac)=? AND TRIM(locality_number)=?", code, mod)]
        elif t == "conversion_factors":
            got = round(one("SELECT conversion_factor FROM conversion_factors WHERE cf_type=?", k)[0] * 10000)
        elif t.startswith("opps_addendum_b"):
            got = round(one("SELECT %s FROM opps_addendum_b WHERE hcpcs=?" % (t.split()[1:] or ["payment_rate"])[0], k)[0] * 1000)
        elif t == "ncci_mue":
            got = one("SELECT mue_value FROM ncci_mue WHERE mue_type=? AND hcpcs=?", *k.split())[0]
        elif t == "ncci_ptp":
            kind, pair = k.split()
            got = one("SELECT modifier_indicator FROM ncci_ptp WHERE active_2026q4=1 AND edit_type=? AND column1=? AND column2=?", kind, *pair.split("|"))[0]
        elif t.startswith("asp_payment_limit"):
            got = one("SELECT %s FROM asp_payment_limit WHERE hcpcs=?" % (t.split()[1:] or ["payment_limit_mills"])[0], k)[0]
        elif t == "ndc_hcpcs":
            got = one("SELECT billunits_per_pkg FROM ndc_hcpcs WHERE source_list='ASP' AND hcpcs=? AND ndc=?", *k.split())[0]
        elif t == "hospitals":
            state, owner = k.split(" ", 1)
            got = bool(one("SELECT is_nonprofit FROM hospitals WHERE state=? AND hospital_ownership=?", state, owner)[0])
        elif t in ("poverty", "anesthesia_base_units"):
            continue        # not in the database. build_v4_reference.py --check compares them with their own saved files
        else:
            got = "unknown table"
        if got != want:
            bad.append("%s %s: key %s, database %s" % (t, k, want, got))
    return bad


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
    late = [x["name"] for x in fresh["facts"] if x["kind"] in ("date", "time") and x["iso"][:10] > case["today"] and not x["name"].endswith(FUTURE)] if "tested" in spec else []
    ck(not late, "dates after today: %s" % late)
    names = {f[k] for k in f if k.endswith((".patient", ".beneficiary", ".applicant"))}
    ck(len(names) == 1, "patient name differs between documents: %s" % names)
    wrong = check_key(f, ans, fresh)
    ck(not wrong, "; ".join(wrong))
    ck(ans["variant"] == ("error" if err else "clean") and bool(key_findings(ans)) == err, "variant and findings disagree")
    ids = sorted({k["rule"] for k in spec["findings"]}) if "findings" in spec else [pair]
    ck(ans["sources"] == (sources.sources_many(*spec["tested"]) if "tested" in spec else sources.sources_for(*ids)) and ans["sources"], "sources")
    if ans.get("reference_values") and os.path.exists(sources.DB):
        con = sqlite3.connect("file:%s?mode=ro" % sources.DB, uri=True)
        off = reference_problems(ans, con)
        con.close()
        ck(not off, "; ".join(off))
    return bad, n


def check_job(job):
    return check_case(*job)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default=os.path.join(BASE, "dataset_v4"))
    ds = ap.parse_args().dataset
    errors, checks, skipped = [], 0, []
    specs = specs_for(ds)
    with ProcessPoolExecutor() as ex:
        for bad, n in ex.map(check_job, [(ds, *c) for c in specs], chunksize=4):
            errors += bad
            checks += n
    ids = {c[0] for c in specs}
    for sub, ext in (("cases", ""), ("facts", ".json"), ("answers", ".json")):
        checks += 1
        if set(os.listdir(os.path.join(ds, sub))) != {i + ext for i in ids}:
            errors.append("%s/ does not hold exactly the %d cases" % (sub, len(ids)))
    checks += 1
    data = load_dataset(ds)
    split = "private" if is_private(ds) else "public"
    have = Counter(bucket(t) for t, _ in data.values())
    if {b: have[b] for b in BUCKETS} != TARGET[split] or len(ids) != sum(TARGET[split].values()):
        errors.append("the %s set should hold %s, it holds %s" % (split, TARGET[split], dict(have)))
    twins = {p["pair"]: (p["error_case"], p["clean_case"]) for p in twin_diff.load(os.path.join(ds, "pairs.json"))}
    checks += 1
    if twins != {p: (next(c for c, q, e, _ in specs if (q, e) == (p, True)), next(c for c, q, e, _ in specs if (q, e) == (p, False))) for p in {q for c, q, *_ in specs if q != c}}:
        errors.append("pairs.json does not list the twins of the roster")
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
    for track in TRACKS:
        r = grade({c: answer_for(t) for c, (t, _) in data.items()}, data, track)
        checks += 1
        if not perfect(r) or (r["right_balance"], r["problems_caught"], r["false_alarms_on_clean_cases"]) != (r["balance_cases"], r["problems"], 0):
            errors.append("answer key does not score 100%% (%s): %s of %s" % (track, r["cases_fully_right"], r["units"]))
    try:
        import reportlab  # noqa: F401
        from .build import build
        with tempfile.TemporaryDirectory() as tmp:
            build(tmp, specs)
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
    print("v4 %s: %d cases, %d documents, %d checks, %d skipped, %d errors" % (split, len(data), sum(len(d) for _, d in data.values()), checks, len(skipped), len(errors)))
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
