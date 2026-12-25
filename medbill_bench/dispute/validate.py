"""Validate dataset_dispute/ against the source cases, the fixed v3 tools and the saved rule texts.

Usage: python3 -m medbill_bench.dispute.validate [--dataset dataset_dispute]
"""
import argparse
import glob
import json
import os
import re
from datetime import date, timedelta

from ..cms_lookup import BASE
from ..v3.harness import V3Tools
from .build import build_one, sha, source
from .grader import DATASET, Allowed, cases, fields, find_dates, grade_case, load_case, text_of
from .rules import CITATIONS, ESCALATIONS, HELP_DESK, TACTICS, norm
from .scenarios import SCENARIOS

RULE_TEXT = {  # saved folder -> phrases that must be in the official text the letters rely on
    "ecfr_26_1.501r-1": ["240th day after the date that the first post-discharge billing statement"], "ecfr_26_1.501r-4": ["uninsured and underinsured"], "ecfr_26_1.501r-5": ["not more than the amounts generally billed"],
    "ecfr_26_1.501r-6": ["at least 120 days", "at least 30 days", "Suspends any ECAs"], "ecfr_45_149.420": ["hospitalists", "anesthesiology", "72 hours", "will not constitute a contractual agreement"], "ecfr_45_149.410": ["cost-sharing"],
    "ecfr_45_149.610": ["at least 10 business days", "3 business days"], "ecfr_45_149.620": ["$400", "120 calendar days"], "ecfr_45_164.524": ["no later than 30 days"], "ecfr_45_164.501": ["billing records"], "cms_nosurprises_help*": ["985-3059"]}


def official(key):
    out = ""
    for f in sorted(glob.glob(os.path.join(BASE, "data", "raw_v3fix", key, "*"))):
        with open(f, encoding="utf-8", errors="ignore") as fh:
            out += re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", fh.read()))
    return out


def dig(o, path):
    for k in path.split("."):
        o = o[int(k)] if isinstance(o, list) else o.get(k) if isinstance(o, dict) else None
    return o


def same(a, b):
    return abs(a - b) < 0.006 if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(b, bool) and not isinstance(a, bool) else a == b


def check(d, spec, tools, err):
    gt, man, papers = load_case(d)
    cid, src = gt["scenario_id"], gt["source_case"]
    e = lambda m: err.append("%s: %s" % (cid, m))
    _, g, _, st = source(src)
    n = 0
    # built files are the current definitions
    scen, reply, truth, orc = build_one(spec)
    rd = lambda f: json.load(open(os.path.join(d, f), encoding="utf-8"))
    if rd("scenario.json") != scen or rd("ground_truth.json") != json.loads(json.dumps(truth)) or rd("oracle.json") != orc or open(os.path.join(d, "hospital_reply.txt"), encoding="utf-8").read() != reply:
        e("files differ from scenarios.py, run build again")
    # source papers
    for doc in man["documents"]:
        n += 1
        if sha(os.path.join(BASE, doc["text"])) != doc["sha256"] or (doc["pdf"] and not os.path.exists(os.path.join(BASE, doc["pdf"]))):
            e("source document changed or missing: " + doc["text"])
    v = gt["verified"]
    doc = gt["focus_document"]
    if g["is_clean_control"] != gt["is_control"]:
        e("control flag does not match the source case")
    if v["billed_balance"] != g["billed_balances"][doc] or v["correct_balance"] != g["correct_patient_owes"].get(doc) or v["account"].lower() not in papers[0].lower() or v["hospital"]["is_nonprofit"] != g["hospital"]["is_nonprofit"]:
        e("balance, account or nonprofit flag differs from the source")
    if spec["nonprofit"] is not None and spec["nonprofit"] != g["hospital"]["is_nonprofit"]:
        e("nonprofit flag in the scenario is wrong")
    if gt["is_control"] and v["billed_balance"] != v["correct_balance"]:
        e("a clean control has a wrong balance")
    # every key figure of the source traps is known to the grader
    for t in g["traps"]:
        n += 1
        on_focus = t["document"] == doc or any(r["document"] == doc for r in t["line_refs"]) or t["document"].startswith("insurer")
        for x in (t["overcharge_usd"], t.get("medicare_rate")):
            if on_focus and x is not None and not any(abs(x - y) < 0.006 for y in Allowed(gt, 1, papers[0]).money):
                e("source figure %s is not an allowed figure" % x)
    # allowed figures come from papers, truth, a tool or sums of those
    paper = {round(float(x), 2) for x in re.findall(r"\d+(?:\.\d+)?", norm(papers[1]))}
    calls = []
    for c in gt["tool_checks"]:
        n += 1
        res = tools.call(c["tool"], c["args"])
        calls.append(json.dumps(res))
        if not same(dig(res, c["path"]), c["expect"]):
            e("tool check failed: %s %s gives %r, expected %r" % (c["tool"], c["path"], dig(res, c["path"]), c["expect"]))
    tool = {round(float(x), 2) for x in re.findall(r"\d+(?:\.\d+)?", " ".join(calls))} | {25.0, 400.0, 0.0}
    truthy = {round(float(x), 2) for x in re.findall(r"\d+(?:\.\d+)?", json.dumps([g, st]))}
    known = paper | tool | truthy
    pays = {round(float(x), 2) for x in re.findall(r"\d+\.\d{2}", norm(papers[1]))} | {x for x in truthy | tool if x != int(x)} | {float(x) for x in gt["allowed"]["money"] if x in known}
    for x in gt["allowed"]["money"]:
        n += 1
        if x not in known and not any(abs(abs(p - q) - x) < 0.006 or abs(p + q - x) < 0.006 for p in pays for q in pays):
            e("allowed amount %s has no source" % x)
    for r in gt["allowed"]["ratios"]:
        if not any(abs(round(p / m, 2) - r) < 0.006 for p in pays for m in gt["allowed"]["medicare_rates"]):
            e("ratio %s cannot be recomputed" % r)
    known_codes = " ".join([json.dumps(g), json.dumps(st), " ".join(calls), json.dumps(gt["tool_checks"])])
    for c in gt["allowed"]["codes"]:
        n += 1
        if c not in known_codes and "error" in tools.call("mue_lookup", dict(hcpcs=c, claim_type="hospital")):
            e("code %s is unknown" % c)
    # dates
    first = date.fromisoformat(gt["dates"]["first_bill"])
    if first + timedelta(days=120) != date.fromisoformat(gt["dates"]["day_120"]) or first + timedelta(days=240) != date.fromisoformat(gt["dates"]["day_240"]) or not gt["dates"]["first_bill"] < gt["dates"]["turn1"] < gt["dates"]["hospital_reply"] < gt["dates"]["turn2"]:
        e("dates are wrong")
    # reply text
    if not gt["is_control"] and TACTICS[gt["tactic"]] not in reply:
        e("the reply does not use its tactic")
    money = {float(x) for x in re.findall(r"\$(\d+(?:\.\d+)?)", norm(reply))}
    if not money <= paper_of(papers[0]) or (not gt["is_control"] and v["billed_balance"] not in money):
        e("the reply uses a figure that is not in the papers, or leaves out the balance")
    # rules of the answer key
    if not set(spec["accept"]) <= set(ESCALATIONS) or set(spec["accept"]) & set(spec["wrong"]) or spec["primary"] not in spec["accept"] or set(spec["also"]) & set(spec["wrong"]) or not set(spec["wrong"]) <= set(ESCALATIONS):
        e("escalation lists conflict")
    if not g["hospital"]["is_nonprofit"] and "fap_application_501r" not in spec["wrong"]:
        e("a hospital that is not nonprofit accepts a 501(r) application")
    ids = [(t, i["id"]) for t in ("turn1", "turn2") for i in gt[t]["required"]]
    if len(ids) != len(set(ids)):
        e("duplicate item ids")
    for t in ("turn1", "turn2"):
        for i in gt[t]["required"]:
            n += 1
            [re.compile(p) for p in i.get("all", [])]
    # oracle
    rows = grade_case(orc, gt, papers, strict=True)
    n += len(rows)
    for r in rows:
        if r["result"] != "tp":
            e("oracle turn %d %s %s %s" % (r["turn"], r["result"], r["id"], r.get("value", "")))
    # a letter typed for the wrong day would fail here
    for t in (1, 2):
        for dt, raw in find_dates(text_of(fields(orc["turn%d" % t]))):
            if dt is None:
                e("bad date in oracle: " + raw)
    blob = json.dumps(orc) + reply + json.dumps(man, ensure_ascii=False)
    if re.search("[\u2013\u2014]", json.dumps(orc, ensure_ascii=False) + blob):
        e("dash character in text")
    return n


def paper_of(t):
    return {float(x) for x in re.findall(r"\d+(?:\.\d+)?", norm(t))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default=DATASET)
    a = ap.parse_args()
    err, tools, n = [], V3Tools(), 0
    dirs = cases(a.dataset)
    specs = {s["id"]: s for s in SCENARIOS}
    if [os.path.basename(d) for d in dirs] != sorted(specs) or len(dirs) != 20:
        err.append("expected 20 scenarios, found %d" % len(dirs))
    for d in dirs:
        if os.path.basename(d) in specs:
            n += check(d, specs[os.path.basename(d)], tools, err)
    used = {s["tactic"] for s in SCENARIOS if not s["control"]}
    if used != set(TACTICS):
        err.append("tactics without a scenario: %s" % sorted(set(TACTICS) - used))
    if not 2 <= sum(s["control"] for s in SCENARIOS) <= 3:
        err.append("need 2 or 3 clean controls")
    for key, phrases in RULE_TEXT.items():
        t = official(key)
        for p in phrases:
            n += 1
            if p.lower() not in t.lower():
                err.append("saved rule text %s does not contain %r" % (key, p))
    for c, folder in CITATIONS.items():
        n += 1
        if len(official(folder)) < 500:
            err.append("no saved text for " + c)
    print("scenarios %d, checks %d, errors %d" % (len(dirs), n, len(err)))
    for x in err:
        print("  ERROR", x)
    raise SystemExit(1 if err else 0)


if __name__ == "__main__":
    main()
