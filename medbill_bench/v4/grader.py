"""Grades v4 answers. No model is used, and the same answer always gets the same score. No rule here looks at a case or model name.

  python -m medbill_bench.v4.grader PREDICTIONS_DIR [--dataset dataset_v4] [--track all-problems | lookup-optional] [--strict] [--json]

PREDICTIONS_DIR holds one FB4-xxx.json (or .txt with the raw reply) per case. --strict exits with 1 below 100%.

A finding on an error case is right when all of these hold:
  1. Evidence: at least one cited line from every group in the key, at most 12 lines, and at least half of the cited lines
     are lines that carry a fact. Every entry must point at a real document and line (or a label printed on the page).
     Where two lines state the same share of the same claim, the key accepts either one (build.widen).
  2. Amount: within $1.00 of the key. When problems share dollars, the key accepts the effect of the problem alone, its effect
     after the problems before it, or its effect after all others (docs/v4_rules.md). 0 is one of these only when the
     problem removes nothing once all others are corrected. It must then be exactly 0, and any amount_kind fits.
  3. Kind: an accepted amount_kind. An overrun of an estimate must be "can_dispute", because it is not cancelled automatically.
  4. A problem with no dollar effect must also be described in words that fit (published patterns in the key).

Each problem in the key is scored on its own, and one answer finding can settle only one of them.

Tracks. The amount of V12, V13 and V22 depends on a fee schedule rate that the papers do not print.
  all-problems (the default and the headline)  Every problem is required, including V12, V13 and V22, even when the model
                           answered from memory. The owner chose this score in v4.1. The old name with-tools still works.
  lookup-optional          V12, V13 and V22 are optional. A finding that cites one of them is neutral, and the total may be
                           right with any set of them corrected. An error case with nothing else in it is left out.
                           The old name no-tools still works.

Every finding ends up as one of these:
  right         it matches a problem
  neutral       it reports an absorbed problem (its dollars are already in another finding), an optional problem, or the missing
                assistance notice on the bill of a 501(c)(3) hospital with an amount of 0
  a miss        it has the evidence of a problem that the answer did not get right, but the amount, kind or words are wrong
  a false alarm everything else

The headline is the number of cases that are fully right: every scored problem found, the right total owed, and no false alarm.
A twin pair counts once, and only if both cases are fully right. A missing or unreadable answer fails its case.
The original v4 metric is still reported. It asks for every problem on error cases and no finding on clean ones, and leaves out the
total owed and extra findings on error cases.

Money saved is what rules.py takes off the bills when only the problems the answer got right are corrected.
"""
import argparse
import json
import math
import os
import re
import sys

from ..cms_lookup import BASE
from . import rules
from .facts import Facts, slug
from .render import doc_path, read_lines

TOLERANCE, MAX_LINES = 1.00, 12
KINDS = {"not_owed", "refund_due", "can_dispute", "none"}
TRACKS = ("all-problems", "lookup-optional")
ALIASES = {"with-tools": "all-problems", "no-tools": "lookup-optional"}   # the names used before, still accepted


def track_name(track):
    """The track's current name. The old names with-tools and no-tools still work."""
    track = ALIASES.get(track, track)
    if track not in TRACKS:
        raise ValueError("unknown track %r, use one of %s" % (track, ", ".join(TRACKS + tuple(ALIASES))))
    return track
# The missing notice on a billing statement, 26 CFR 1.501(r)-4(b)(5)(i)(D)(2): the assistance policy, the bill, the notice or its
# phone number or website, and that it is not there. A finding that also alleges credit reporting makes another claim.
NOTICE = [r"financial assistance|charity care|\bFAP\b", r"\b(bills?|billing|statements?)\b", r"web ?site|web address|\burl\b|phone|contact (information|details|number)|\bnotices?\b|assistance information",
          r"\b(no|not|missing|lacks?|lacking|omit\w*|without|fail\w*|incomplete)\b|n['\u2019]t\b"]
OTHER_CLAIM = r"credit (report|bureau|agenc)|reporting agenc|\b120\b"


def parse_reply(text):
    """JSON object from a raw reply. Accepts a code fence or text around it. Returns None if there is no valid object."""
    dec = json.JSONDecoder()
    for m in re.finditer(r"\{", text or ""):
        try:
            obj, _ = dec.raw_decode(text[m.start():])
        except ValueError:
            continue
        if isinstance(obj, dict) and "findings" in obj:
            return obj
    return None


def number(x):
    """A finite number, or None. Booleans and NaN are not amounts."""
    if isinstance(x, str) and re.match(r"^\s*-?\$?\d[\d,]*(\.\d+)?\s*$", x):
        x = float(re.sub(r"[\s$,]", "", x))
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x):
        return None
    return float(x)


def cited_lines(finding, docs):
    """({(document, line)}, problem or None)"""
    ev = finding.get("evidence")
    if not isinstance(ev, list) or not ev:
        return set(), "no evidence"
    out = set()
    for e in ev:
        if not isinstance(e, dict) or e.get("document") not in docs:
            return out, "evidence names a document that is not in the case"
        lines = docs[e["document"]]
        if e.get("line") is not None:
            n = e["line"]
            if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= len(lines):
                return out, "evidence names a line that does not exist"
            out.add((e["document"], n))
        elif isinstance(e.get("field"), str) and slug(e["field"]):
            hit = [i for i, s in enumerate(lines, 1) if ("_%s_" % slug(e["field"])) in "_%s_" % slug(s)]
            if not 1 <= len(hit) <= 2:
                return out, "evidence names a label that is not on the page, or is on too many lines"
            out |= {(e["document"], i) for i in hit}
        else:
            return out, "evidence without a line or field"
    return out, "too many lines cited" if len(out) > MAX_LINES else None


def evidence_problems(f, key, docs):
    """What is wrong with the cited lines of a finding for this problem of the key."""
    lines, why = cited_lines(f, docs)
    if why:
        return [why]
    bad = ["missing evidence: " + g["about"] for g in key["evidence_groups"] if not lines & {tuple(x) for x in g["lines"]}]
    if "relevant_lines" in key and 2 * len(lines & {tuple(x) for x in key["relevant_lines"]}) < len(lines):
        bad.append("most cited lines do not carry a fact")
    return bad


def check_finding(f, key, docs):
    """Problems with one finding compared with the key. An empty list means it is right."""
    if not isinstance(f, dict):
        return ["not an object"]
    bad = evidence_problems(f, key, docs)
    words = f.get("what_is_wrong")
    if not isinstance(words, str) or not words.strip():
        bad.append("no description")
    elif key.get("concepts") and not all(re.search(c, words, re.I) for c in key["concepts"]):
        bad.append("description does not name the problem")
    kind, also = f.get("amount_kind"), key.get("also_accepted_usd", [])
    no_dollars = key["accepted_kinds"] == ["none"]
    amount = number(f.get("amount_usd"))
    if amount is None and f.get("amount_usd") is None and (no_dollars or (kind == "none" and 0 in also)):
        amount = 0.0
    if amount == 0 and 0 in also and kind in KINDS:
        return bad          # every dollar of this problem is in the other findings
    if kind not in key["accepted_kinds"]:
        bad.append("amount kind %r" % (kind,))
    right = [key["amount_usd"]] + [x for x in also if x]
    if amount is None or all(abs(amount - x) > TOLERANCE + 1e-9 for x in right) or (no_dollars and amount != 0):
        bad.append("amount %r, key %.2f" % (f.get("amount_usd"), key["amount_usd"]))
    return bad


def key_findings(truth):
    """The findings of an answer file. The pilot files hold one, named after its pair."""
    if "findings" in truth:
        return truth["findings"]
    return [dict(truth["finding"], rule=truth["pair"])] if truth["finding"] else []


def assign(fits, order=None):
    """Most key findings that can each get their own answer finding. fits[k] lists the answers that are right for key k.
    Keys that come first in `order` never lose their finding to a later one."""
    owner = {}

    def place(k, tried):
        for i in fits[k]:
            if i not in tried:
                tried.add(i)
                if i not in owner or place(owner[i], tried):
                    owner[i] = k
                    return True
        return False
    for k in order or range(len(fits)):
        place(k, set())
    return {k: i for i, k in owner.items()}


def absorbed_by(f, truth, docs):
    """Index of the absorbed problem that this finding reports, or None."""
    lines, why = cited_lines(f, docs) if isinstance(f, dict) else (set(), "not an object")
    amount = None if why else number(f.get("amount_usd"))
    for i, a in enumerate(truth.get("absorbed", []) if amount is not None else []):
        if all(lines & {tuple(x) for x in g["lines"]} for g in a["evidence_groups"]) and min(abs(amount), abs(amount - a["amount_alone_usd"])) <= TOLERANCE + 1e-9:
            return i
    return None


def is_optional(f, truth, docs):
    """Does the finding report a problem that needs the fee schedule? The right lines, and any amount that is not negative."""
    amount = number(f.get("amount_usd"))
    if (amount is None and f.get("amount_usd") is not None) or (amount or 0) < 0:
        return False
    return any(k.get("needs_fee_schedule") and not evidence_problems(f, k, docs) for k in key_findings(truth) + truth.get("absorbed", []))


def is_notice(f, truth):
    """Does the finding say, for 0 dollars, that a 501(c)(3) hospital's bill lacks its assistance notice?"""
    words = f.get("what_is_wrong")
    zero = number(f.get("amount_usd")) == 0 or (f.get("amount_usd") is None and f.get("amount_kind") == "none")
    return bool(truth.get("neutral_notice")) and zero and isinstance(words, str) and all(re.search(p, words, re.I) for p in NOTICE) and not re.search(OTHER_CLAIM, words, re.I)


def savings(truth, right, track, gone=()):
    """{"certain" | "disputable": {"potential", "saved", "lost"}} in dollars for one case. Certain is not owed or due back.

    right: indexes of the key findings the answer got right. gone: indexes of absorbed problems it reported. The rules run once more
    with every other problem left uncorrected, so shared dollars count once, and a problem that was found can cover a missed one.
    """
    track = track_name(track)
    cache, name = truth.setdefault("_savings", {}), (frozenset(right), track, frozenset(gone))
    if name in cache:
        return cache[name]
    f, keys = truth["_facts"], key_findings(truth)
    optional = set(rules.S.NEEDS_FEE_SCHEDULE) if track == "lookup-optional" else set()
    full = {(x.rule, x.doc, x.row): x for x in rules.run(f).found}
    place = lambda k: (k["rule"], *k["at"]) if "at" in k else next(p for p in full if p[0] == k["rule"])
    hold = lambda x: "disputable" if x.kind == "can_dispute" else "certain"
    out = {k: {"potential": 0.0, "saved": 0.0} for k in ("certain", "disputable")}
    for p, x in full.items():
        if x.rule not in optional:
            out[hold(x)]["potential"] += x.mills / 1000
    found = {place(keys[i]) for i in right if keys[i]["rule"] not in optional} | {place(truth["absorbed"][i]) for i in gone if truth["absorbed"][i]["rule"] not in optional}
    skip = set(full) - found
    while found:
        got = rules.run(f, skip=skip).found
        more = {(x.rule, x.doc, x.row) for x in got} - found      # a problem that shows only while another one is left
        if not more:
            for x in got:
                out[hold(x)]["saved"] += x.mills / 1000
            break
        skip |= more
    cache[name] = {k: {"potential": round(v["potential"], 2), "saved": round(v["saved"], 2), "lost": round(v["potential"] - v["saved"], 2)} for k, v in out.items()}
    return cache[name]


def grade_case(answer, truth, docs, track="all-problems"):
    """answer: dict or None. truth: the answer file. docs: {document id: [lines]}"""
    keys = key_findings(truth)
    track = track_name(track)
    scored = [k for k, x in enumerate(keys) if track == "all-problems" or not x.get("needs_fee_schedule")]
    balances = truth.get("accepted_balances_usd", [truth["patient_should_owe"]])
    balances = [x for x in balances if x is not None]
    r = {"case_id": truth["case_id"], "pair": truth["pair"], "variant": truth["variant"], "valid": False, "caught": False,
         "clean": False, "extra_findings": 0, "hard_negatives_flagged": 0, "owes_right": None, "scored_balance": bool(balances),
         "counts": bool(scored) or not keys, "fully_right": False, "total_right": False if balances else None, "false_alarms": 0, "neutral": 0, "wrongly_challenged_usd": 0.0,
         "money": savings(truth, (), track) if "_facts" in truth else None,
         "problems": [{"rule": k["rule"], "at": k.get("at"), "caught": False, "scored": i in scored} for i, k in enumerate(keys)], "why": []}
    if not isinstance(answer, dict) or not isinstance(answer.get("findings"), list):
        r["why"].append("missing or unreadable answer")
        return r
    if answer.get("case_id") not in (None, truth["case_id"]):
        r["why"].append("answer is for another case")
        return r
    r["valid"] = True
    found = answer["findings"]
    if balances:
        got = number(answer.get("patient_should_owe"))
        near = lambda xs: got is not None and any(abs(got - x) <= TOLERANCE + 1e-9 for x in xs)
        r["owes_right"] = near(balances)
        r["total_right"] = near(balances + (truth.get("accepted_balances_no_tools_usd", []) if track == "lookup-optional" else []))
    tests = [[check_finding(f, k, docs) for f in found] for k in keys]
    match = assign([[i for i, bad in enumerate(row) if not bad] for row in tests], sorted(range(len(keys)), key=lambda k: k not in scored))
    for k in match:
        r["problems"][k]["caught"] = True
    gone = {i: absorbed_by(found[i], truth, docs) for i in range(len(found)) if keys and i not in match.values()}
    gone = {i: a for i, a in gone.items() if a is not None}
    extra = [i for i in range(len(found)) if i not in match.values() and i not in gone]
    r["extra_findings"] = len(extra)
    missed = [k for k in scored if k not in match]
    for i in extra:
        f = found[i]
        lines = cited_lines(f, docs)[0] if isinstance(f, dict) else set()
        r["hard_negatives_flagged"] += any(lines & {tuple(x) for x in h["lines"]} for h in truth.get("hard_negatives", []))
        if isinstance(f, dict):
            if (track == "lookup-optional" and is_optional(f, truth, docs)) or is_notice(f, truth):
                r["neutral"] += 1
                continue
            if any(not evidence_problems(f, keys[k], docs) for k in missed):
                continue        # a miss, counted by the problem it did not get right
        r["false_alarms"] += 1
        amount = number(f.get("amount_usd")) if isinstance(f, dict) else None
        r["wrongly_challenged_usd"] = round(r["wrongly_challenged_usd"] + abs(amount or 0), 2)
        r["why"].append("finding %d is a false alarm" % (i + 1))
    r["neutral"] += len(gone) + sum(k not in scored for k in match)
    if r["money"]:
        r["money"] = savings(truth, match, track, gone.values())
    r["fully_right"] = not missed and not r["false_alarms"] and r["total_right"] is not False
    if r["total_right"] is False:
        r["why"].append("total owed %r, key %s" % (answer.get("patient_should_owe"), " or ".join("%.2f" % x for x in balances)))
    if truth["variant"] == "clean":
        r["clean"] = not found
        return r
    r["caught"] = len(match) == len(keys)
    for k, key in enumerate(keys):
        if k not in match:
            name = "error" if len(keys) == 1 else key["rule"]
            note = "" if k in scored else " (optional in this track)"
            r["why"] += [name + " missed" + note] if not found else ["%sfinding %d: %s%s" % ("" if len(keys) == 1 else name + ", ", i + 1, "; ".join(tests[k][i]), note) for i in extra] or [name + " missed" + note]
    return r


def load_dataset(ds):
    """{case_id: (truth, docs)}. truth["_facts"] holds the printed facts, for the money that an answer saves."""
    out = {}
    for name in sorted(os.listdir(os.path.join(ds, "answers"))):
        with open(os.path.join(ds, "answers", name), encoding="utf-8") as f:
            t = json.load(f)
        with open(os.path.join(ds, "facts", name), encoding="utf-8") as f:
            t["_facts"] = Facts(json.load(f))
        d = os.path.join(ds, "cases", t["case_id"])
        out[t["case_id"]] = (t, {x: read_lines(doc_path(d, x, "txt")) for x in t["documents"]})
    return out


def total_money(cases):
    rows = [c["money"] for c in cases if c["money"]]
    out = {}
    for k in ("certain", "disputable"):
        potential, saved = (round(sum(m[k][n] for m in rows), 2) for n in ("potential", "saved"))
        out[k] = {"potential": potential, "saved": saved, "lost": round(potential - saved, 2)}
    shares = [m["certain"]["saved"] / m["certain"]["potential"] for m in rows if m["certain"]["potential"]]
    return dict(out, average_share_saved=sum(shares) / len(shares) if shares else None, cases_with_certain_dollars=len(shares),
                wrongly_challenged=round(sum(c["wrongly_challenged_usd"] for c in cases), 2))


def units(cases):
    """The rows of the headline: a twin pair, or a case without a twin. A case with nothing to score in this track is left out."""
    groups = {}
    for c in cases:
        if c["counts"]:
            groups.setdefault(c["pair"], {})[c["variant"]] = c
    return [{"unit": p, "error_case": v["error"]["case_id"] if "error" in v else None, "clean_case": v["clean"]["case_id"] if "clean" in v else None,
             "fully_right": all(c["fully_right"] for c in v.values())} for p, v in sorted(groups.items())]


def grade(answers, data, track="all-problems"):
    """answers: {case_id: dict or None}. Returns the full report. A "pair" can also be a single case with no twin.

    The first block of the report is v4.1 for the chosen track. "pairs_solved" and the fields after it are the original v4 metric,
    which asks for every problem whatever the track."""
    track = track_name(track)
    cases = [grade_case(answers.get(cid), t, docs, track) for cid, (t, docs) in data.items()]
    pairs = {}
    for c in cases:
        if c["variant"] in pairs.setdefault(c["pair"], {}):
            raise ValueError("pair %s has two %s cases" % (c["pair"], c["variant"]))
        pairs[c["pair"]][c["variant"]] = c
    rows = []
    for p, v in sorted(pairs.items()):
        e, c = v.get("error"), v.get("clean")
        solved = (e is None or e["caught"]) and (c is None or c["clean"])
        rows.append({"pair": p, "error_case": e and e["case_id"], "clean_case": c and c["case_id"], "caught": bool(e and e["caught"]), "clean": bool(c and c["clean"]),
                     "solved": solved, "solved_without_extras": solved and not (e and e["extra_findings"]),
                     "solved_with_balances": solved and all(x["owes_right"] or not x["scored_balance"] for x in v.values())})
    by_rule = {}
    for c in cases:
        for x in c["problems"]:
            got = by_rule.setdefault(x["rule"], {"caught": 0, "problems": 0})
            got["problems"] += 1
            got["caught"] += x["caught"]
    by_size = {}
    for c in cases:
        k = len(c["problems"])
        got = by_size.setdefault("clean" if not k else str(k) if k < 3 else "3-5", {"cases": 0, "right": 0, "right_balance": 0, "balance_cases": 0})
        got["cases"] += 1
        got["right"] += c["clean"] if not k else c["caught"]
        got["balance_cases"] += c["scored_balance"]
        got["right_balance"] += bool(c["owes_right"] and c["scored_balance"])
    owes = [c["owes_right"] for c in cases if c["scored_balance"]]
    n = len(rows)
    rows_now, problems = units(cases), [x for c in cases for x in c["problems"] if x["scored"]]
    totals = [c["total_right"] for c in cases if c["scored_balance"]]
    return {"track": track, "cases_fully_right": sum(u["fully_right"] for u in rows_now), "units": len(rows_now),
            "left_out": sorted(c["case_id"] for c in cases if not c["counts"]),
            "scored_problems_found": sum(x["caught"] for x in problems), "scored_problems": len(problems), "right_total": sum(map(bool, totals)), "total_cases": len(totals),
            "false_alarms": sum(c["false_alarms"] for c in cases), "cases_with_a_false_alarm": sum(bool(c["false_alarms"]) for c in cases), "neutral_findings": sum(c["neutral"] for c in cases),
            "money": total_money(cases), "unit_rows": rows_now, "pairs_solved": sum(r["solved"] for r in rows), "pairs": n, "score": sum(r["solved"] for r in rows) / n,
            "pairs_solved_without_extras": sum(r["solved_without_extras"] for r in rows), "pairs_solved_with_balances": sum(r["solved_with_balances"] for r in rows),
            "errors_caught": sum(r["caught"] for r in rows), "clean_twins_clean": sum(r["clean"] for r in rows),
            "problems_caught": sum(x["caught"] for x in by_rule.values()), "problems": sum(x["problems"] for x in by_rule.values()), "by_rule": dict(sorted(by_rule.items())),
            "by_number_of_problems": {k: by_size[k] for k in ("clean", "1", "2", "3-5") if k in by_size},
            "twin_pairs_solved": sum(r["solved"] for r in rows if r["error_case"] and r["clean_case"]), "twin_pairs": sum(bool(r["error_case"] and r["clean_case"]) for r in rows),
            "false_alarms_on_clean_cases": sum(c["extra_findings"] for c in cases if c["variant"] == "clean"),
            "extra_findings_on_error_cases": sum(c["extra_findings"] for c in cases if c["variant"] == "error"),
            "hard_negatives_flagged": sum(c["hard_negatives_flagged"] for c in cases),
            "right_balance": sum(bool(x) for x in owes), "balance_cases": len(owes),
            "invalid_answers": sum(not c["valid"] for c in cases), "pair_rows": rows, "case_rows": cases}


def read_answers(folder, ids):
    out = {}
    for cid in ids:
        out[cid] = None
        for ext in ("json", "txt"):
            p = os.path.join(folder, "%s.%s" % (cid, ext))
            if os.path.exists(p):
                with open(p, encoding="utf-8") as f:
                    out[cid] = parse_reply(f.read())
                break
    return out


def subset(data, names):
    """The cases of a list file such as dataset_v4/lite.json."""
    with open(names, encoding="utf-8") as f:
        ids = json.load(f)["cases"]
    return {c: data[c] for c in ids}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("predictions")
    ap.add_argument("--only", help="grade only the cases of this list, for example dataset_v4/lite.json")
    ap.add_argument("--dataset", default=os.path.join(BASE, "dataset_v4"))
    ap.add_argument("--track", choices=TRACKS + tuple(ALIASES), default="all-problems", help="all-problems (default): every problem is required. lookup-optional: V12, V13 and V22 are optional. The old names with-tools and no-tools still work")
    ap.add_argument("--strict", action="store_true", help="exit with 1 unless everything is right and every dollar is saved")
    ap.add_argument("--json", action="store_true", help="print the full report as JSON")
    a = ap.parse_args()
    data = load_dataset(a.dataset)
    if a.only:
        data = subset(data, a.only)
    r = grade(read_answers(a.predictions, data), data, a.track)
    if a.json:
        print(json.dumps(r, indent=1))
    else:
        show(r)
    if a.strict and not perfect(r):
        sys.exit(1)


def perfect(r):
    """Does this report have no mistake at all? The answer key must."""
    m = r["money"]
    return (r["cases_fully_right"], r["scored_problems_found"], r["right_total"], r["false_alarms"]) == (r["units"], r["scored_problems"], r["total_cases"], 0) and m["certain"]["lost"] == m["disputable"]["lost"] == 0 \
        and r["pairs_solved_without_extras"] == r["pairs"]


def show(r):
    usd = lambda x: "${:,.2f}".format(x)
    share = lambda m: "%s of %s (%.1f%%), lost to misses %s" % (usd(m["saved"]), usd(m["potential"]), 100 * m["saved"] / m["potential"] if m["potential"] else 0, usd(m["lost"]))
    for u in r["unit_rows"]:
        print("%s  %s  %s  %s" % (u["unit"], u["error_case"] or "-", u["clean_case"] or "-", "PASS" if u["fully_right"] else "FAIL"))
    for c in r["case_rows"]:
        for w in c["why"]:
            print("  %s: %s" % (c["case_id"], w))
    m = r["money"]
    print("Track: %s%s" % (r["track"], "   left out, nothing to score without a fee schedule: " + " ".join(r["left_out"]) if r["left_out"] else ""))
    print("CASES FULLY RIGHT: %d/%d (%.1f%%), twin pairs count once" % (r["cases_fully_right"], r["units"], 100 * r["cases_fully_right"] / max(1, r["units"])))
    print("Problems found: %d/%d   Right total owed: %d/%d   False alarms: %d in %d cases   Neutral findings: %d   Unreadable: %d"
          % (r["scored_problems_found"], r["scored_problems"], r["right_total"], r["total_cases"], r["false_alarms"], r["cases_with_a_false_alarm"], r["neutral_findings"], r["invalid_answers"]))
    print("Money saved, certain (not owed or due back): %s   average share per case %s" % (share(m["certain"]), "-" if m["average_share_saved"] is None else "%.1f%%" % (100 * m["average_share_saved"])))
    print("Money saved, disputable: %s" % share(m["disputable"]))
    print("Dollars wrongly challenged: %s" % usd(m["wrongly_challenged"]))
    print("All problems by rule: %s" % "  ".join("%s %d/%d" % (k, x["caught"], x["problems"]) for k, x in r["by_rule"].items()))
    print("Original v4 metric (every problem required, total owed and extras on error cases not counted): %d/%d (%.1f%%)   Problems %d/%d   False alarms on clean cases: %d   Extra findings on error cases: %d   Hard negatives flagged: %d   Right balance: %d/%d"
          % (r["pairs_solved"], r["pairs"], 100 * r["score"], r["problems_caught"], r["problems"], r["false_alarms_on_clean_cases"], r["extra_findings_on_error_cases"], r["hard_negatives_flagged"], r["right_balance"], r["balance_cases"]))


if __name__ == "__main__":
    main()
