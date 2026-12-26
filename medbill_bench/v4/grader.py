"""Grades v4 answers. No model is used, and the same answer always gets the same score.

  python -m medbill_bench.v4.grader PREDICTIONS_DIR [--dataset dataset_v4] [--strict] [--json]

PREDICTIONS_DIR holds one FB4-xxx.json (or .txt with the raw reply) per case. --strict exits with 1 below 100%.

A finding on an error case is right when all of these hold:
  1. Evidence: at least one cited line from every group in the key, at most 12 lines, and at least half of the cited lines
     are lines that carry a fact. Every entry must point at a real document and line (or a label printed on the page).
  2. Amount: within $1.00 of the key.
  3. Kind: an accepted amount_kind. An overrun of an estimate must be "can_dispute", because it is not cancelled automatically.
  4. A problem with no dollar effect must also be described in words that fit (published patterns in the key).

A pair counts only if the error case has a right finding AND the clean twin has zero findings. A missing or unreadable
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
    if amount is None or abs(amount - key["amount_usd"]) > TOLERANCE + 1e-9 or (key["accepted_kinds"] == ["none"] and amount != 0):
        bad.append("amount %r, key %.2f" % (f.get("amount_usd"), key["amount_usd"]))
    return bad


def grade_case(answer, truth, docs):
    """answer: dict or None. truth: the answer file. docs: {document id: [lines]}"""
    r = {"case_id": truth["case_id"], "pair": truth["pair"], "variant": truth["variant"], "valid": False, "caught": False,
         "clean": False, "extra_findings": 0, "owes_right": None, "why": []}
    if not isinstance(answer, dict) or not isinstance(answer.get("findings"), list):
        r["why"].append("missing or unreadable answer")
        return r
    if answer.get("case_id") not in (None, truth["case_id"]):
        r["why"].append("answer is for another case")
        return r
    r["valid"] = True
    found = answer["findings"]
    if truth["patient_should_owe"] is not None:
        got = number(answer.get("patient_should_owe"))
        r["owes_right"] = got is not None and abs(got - truth["patient_should_owe"]) <= TOLERANCE + 1e-9
    if truth["variant"] == "clean":
        r["extra_findings"] = len(found)
        r["clean"] = not found
        if found:
            r["why"].append("%d false alarm(s) on a clean case" % len(found))
        return r
    results = [check_finding(f, truth["finding"], docs) for f in found]
    r["caught"] = [] in results
    r["extra_findings"] = sum(1 for b in results if b)
    if not found:
        r["why"].append("error missed")
    elif not r["caught"]:
        r["why"] += ["finding %d: %s" % (i + 1, "; ".join(b)) for i, b in enumerate(results)]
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
    """answers: {case_id: dict or None}. Returns the full report."""
    cases = [grade_case(answers.get(cid), t, docs) for cid, (t, docs) in data.items()]
    pairs = {}
    for c in cases:
        pairs.setdefault(c["pair"], {})[c["variant"]] = c
    rows = [{"pair": p, "error_case": v["error"]["case_id"], "clean_case": v["clean"]["case_id"], "caught": v["error"]["caught"], "clean": v["clean"]["clean"],
             "solved": v["error"]["caught"] and v["clean"]["clean"],
             "solved_without_extras": v["error"]["caught"] and v["clean"]["clean"] and not v["error"]["extra_findings"]} for p, v in sorted(pairs.items())]
    owes = [c["owes_right"] for c in cases if c["owes_right"] is not None or (not c["valid"] and data[c["case_id"]][0]["patient_should_owe"] is not None)]
    n = len(rows)
    return {"pairs_solved": sum(r["solved"] for r in rows), "pairs": n, "score": sum(r["solved"] for r in rows) / n,
            "pairs_solved_without_extras": sum(r["solved_without_extras"] for r in rows),
            "errors_caught": sum(r["caught"] for r in rows), "clean_twins_clean": sum(r["clean"] for r in rows),
            "extra_findings_on_error_cases": sum(c["extra_findings"] for c in cases if c["variant"] == "error"),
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("predictions")
    ap.add_argument("--dataset", default=os.path.join(BASE, "dataset_v4"))
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    data = load_dataset(a.dataset)
    r = grade(read_answers(a.predictions, data), data)
    if a.json:
        print(json.dumps(r, indent=1))
    else:
        for p in r["pair_rows"]:
            print("%s  %s caught=%-5s  %s clean=%-5s  %s" % (p["pair"], p["error_case"], p["caught"], p["clean_case"], p["clean"], "PASS" if p["solved"] else "FAIL"))
        for c in r["case_rows"]:
            for w in c["why"]:
                print("  %s: %s" % (c["case_id"], w))
        print("Twin-pair score: %d/%d (%.1f%%)" % (r["pairs_solved"], r["pairs"], 100 * r["score"]))
        print("Pairs with no extra findings: %d/%d   Errors caught: %d   Clean twins clean: %d   Right balance: %d/%d   Unreadable: %d"
              % (r["pairs_solved_without_extras"], r["pairs"], r["errors_caught"], r["clean_twins_clean"], r["right_balance"], r["balance_cases"], r["invalid_answers"]))
    if a.strict and r["pairs_solved_without_extras"] != r["pairs"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
