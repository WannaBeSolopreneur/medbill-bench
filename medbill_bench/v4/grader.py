"""Grades v4 answers. No model is used, and the same answer always gets the same score.

  python -m medbill_bench.v4.grader PREDICTIONS_DIR [--dataset dataset_v4] [--strict] [--json]

PREDICTIONS_DIR holds one FB4-xxx.json (or .txt with the raw reply) per case. --strict exits with 1 below 100%.

A finding on an error case is right when all of these hold:
  1. Evidence: at least one cited line from every group in the key, at most 12 lines, and at least half of the cited lines
     are lines that carry a fact. Every entry must point at a real document and line (or a label printed on the page).
  2. Amount: within $1.00 of the key.
  3. Kind: an accepted amount_kind. An overrun of an estimate must be "can_dispute", because it is not cancelled automatically.
  4. A problem with no dollar effect must also be described in words that fit (published patterns in the key).

A case can have several problems. Each one in the key is scored on its own by the four tests above, and one answer finding can
settle only one of them. When two problems share dollars, the key accepts the effect of the problem alone, its effect after
the problems before it, or its effect after all others (docs/v4_rules.md), because a reader can split shared dollars
either way. The total to pay is scored apart, so counting shared dollars twice costs the balance point.
A problem whose dollars another finding already removed is "absorbed": reporting it is neither right nor wrong.

A case without a twin counts on its own. A pair counts only if the error case has every finding right AND the clean twin has zero findings. A missing or unreadable
answer fails its case, so silence can never count as a clean result.
"""
import argparse
import json
import math
import os
import re
import sys

from ..cms_lookup import BASE
from .facts import slug
from .render import doc_path, read_lines

TOLERANCE, MAX_LINES = 1.00, 12
KINDS = {"not_owed", "refund_due", "can_dispute", "none"}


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


def check_finding(f, key, docs):
    """Problems with one finding compared with the key. An empty list means it is right."""
    if not isinstance(f, dict):
        return ["not an object"]
    bad = []
    lines, why = cited_lines(f, docs)
    if why:
        bad.append(why)
    else:
        for g in key["evidence_groups"]:
            if not lines & {tuple(x) for x in g["lines"]}:
                bad.append("missing evidence: " + g["about"])
        if 2 * len(lines & {tuple(x) for x in key["relevant_lines"]}) < len(lines):
            bad.append("most cited lines do not carry a fact")
    words = f.get("what_is_wrong")
    if not isinstance(words, str) or not words.strip():
        bad.append("no description")
    elif key.get("concepts") and not all(re.search(c, words, re.I) for c in key["concepts"]):
        bad.append("description does not name the problem")
    kind = f.get("amount_kind")
    if kind not in key["accepted_kinds"]:
        bad.append("amount kind %r" % (kind,))
    amount = number(f.get("amount_usd"))
    if amount is None and f.get("amount_usd") is None and key["accepted_kinds"] == ["none"]:
        amount = 0.0
    right = [key["amount_usd"]] + key.get("also_accepted_usd", [])
    if amount is None or all(abs(amount - x) > TOLERANCE + 1e-9 for x in right) or (key["accepted_kinds"] == ["none"] and amount != 0):
        bad.append("amount %r, key %.2f" % (f.get("amount_usd"), key["amount_usd"]))
    return bad


def key_findings(truth):
    """The findings of an answer file. The pilot files hold one, named after its pair."""
    if "findings" in truth:
        return truth["findings"]
    return [dict(truth["finding"], rule=truth["pair"])] if truth["finding"] else []


def assign(fits):
    """Most key findings that can each get their own answer finding. fits[k] lists the answers that are right for key k."""
    owner = {}

    def place(k, tried):
        for i in fits[k]:
            if i not in tried:
                tried.add(i)
                if i not in owner or place(owner[i], tried):
                    owner[i] = k
                    return True
        return False
    for k in range(len(fits)):
        place(k, set())
    return {k: i for i, k in owner.items()}


def is_absorbed(f, truth, docs):
    lines, why = cited_lines(f, docs) if isinstance(f, dict) else (set(), "not an object")
    amount = None if why else number(f.get("amount_usd"))
    return amount is not None and any(all(lines & {tuple(x) for x in g["lines"]} for g in a["evidence_groups"]) and min(abs(amount), abs(amount - a["amount_alone_usd"])) <= TOLERANCE + 1e-9
                                      for a in truth.get("absorbed", []))


def grade_case(answer, truth, docs):
    """answer: dict or None. truth: the answer file. docs: {document id: [lines]}"""
    keys = key_findings(truth)
    balances = truth.get("accepted_balances_usd", [truth["patient_should_owe"]])
    balances = [x for x in balances if x is not None]
    r = {"case_id": truth["case_id"], "pair": truth["pair"], "variant": truth["variant"], "valid": False, "caught": False,
         "clean": False, "extra_findings": 0, "hard_negatives_flagged": 0, "owes_right": None, "scored_balance": bool(balances),
         "problems": [{"rule": k["rule"], "at": k.get("at"), "caught": False} for k in keys], "why": []}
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
        r["owes_right"] = got is not None and any(abs(got - x) <= TOLERANCE + 1e-9 for x in balances)
    tests = [[check_finding(f, k, docs) for f in found] for k in keys]
    match = assign([[i for i, bad in enumerate(row) if not bad] for row in tests])
    for k in match:
        r["problems"][k]["caught"] = True
    extra = [i for i in range(len(found)) if i not in match.values() and not (keys and is_absorbed(found[i], truth, docs))]
    r["extra_findings"] = len(extra)
    for i in extra:
        lines = cited_lines(found[i], docs)[0] if isinstance(found[i], dict) else set()
        r["hard_negatives_flagged"] += any(lines & {tuple(x) for x in h["lines"]} for h in truth.get("hard_negatives", []))
    if truth["variant"] == "clean":
        r["clean"] = not found
        if found:
            r["why"].append("%d false alarm(s) on a clean case" % len(found))
        return r
    r["caught"] = len(match) == len(keys)
    for k, key in enumerate(keys):
        if k not in match:
            name = "error" if len(keys) == 1 else key["rule"]
            r["why"] += [name + " missed"] if not found else ["%sfinding %d: %s" % ("" if len(keys) == 1 else name + ", ", i + 1, "; ".join(tests[k][i])) for i in extra] or [name + " missed"]
    return r


def load_dataset(ds):
    """{case_id: (truth, docs)}"""
    out = {}
    for name in sorted(os.listdir(os.path.join(ds, "answers"))):
        with open(os.path.join(ds, "answers", name), encoding="utf-8") as f:
            t = json.load(f)
        d = os.path.join(ds, "cases", t["case_id"])
        out[t["case_id"]] = (t, {x: read_lines(doc_path(d, x, "txt")) for x in t["documents"]})
    return out


def grade(answers, data):
    """answers: {case_id: dict or None}. Returns the full report. A "pair" can also be a single case with no twin."""
    cases = [grade_case(answers.get(cid), t, docs) for cid, (t, docs) in data.items()]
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
    return {"pairs_solved": sum(r["solved"] for r in rows), "pairs": n, "score": sum(r["solved"] for r in rows) / n,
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
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    data = load_dataset(a.dataset)
    if a.only:
        data = subset(data, a.only)
    r = grade(read_answers(a.predictions, data), data)
    if a.json:
        print(json.dumps(r, indent=1))
    else:
        for p in r["pair_rows"]:
            print("%s  %s caught=%-5s  %s clean=%-5s  %s" % (p["pair"], p["error_case"] or "-", p["caught"], p["clean_case"] or "-", p["clean"], "PASS" if p["solved"] else "FAIL"))
        for c in r["case_rows"]:
            for w in c["why"]:
                print("  %s: %s" % (c["case_id"], w))
        print("Score: %d/%d (%.1f%%), twin pairs count once   Twin pairs: %d/%d" % (r["pairs_solved"], r["pairs"], 100 * r["score"], r["twin_pairs_solved"], r["twin_pairs"]))
        print("By number of problems: " + "   ".join("%s %d/%d, balance %d/%d" % (k, x["right"], x["cases"], x["right_balance"], x["balance_cases"]) for k, x in r["by_number_of_problems"].items()))
        print("Problems caught: %d/%d   %s" % (r["problems_caught"], r["problems"], "  ".join("%s %d/%d" % (k, x["caught"], x["problems"]) for k, x in r["by_rule"].items())))
        print("False alarms on clean cases: %d   Extra findings on error cases: %d   Hard negatives flagged: %d   Pairs solved with every balance right: %d/%d"
              % (r["false_alarms_on_clean_cases"], r["extra_findings_on_error_cases"], r["hard_negatives_flagged"], r["pairs_solved_with_balances"], r["pairs"]))
        print("Pairs with no extra findings: %d/%d   Errors caught: %d   Clean twins clean: %d   Right balance: %d/%d   Unreadable: %d"
              % (r["pairs_solved_without_extras"], r["pairs"], r["errors_caught"], r["clean_twins_clean"], r["right_balance"], r["balance_cases"], r["invalid_answers"]))
    if a.strict and r["pairs_solved_without_extras"] != r["pairs"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
