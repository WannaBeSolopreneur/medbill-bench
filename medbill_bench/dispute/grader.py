"""Deterministic grader for the dispute track.

Usage: python3 -m medbill_bench.dispute.grader PREDICTIONS_DIR [--dataset dataset_dispute] [--out report.json] [--strict]

PREDICTIONS_DIR holds MBD-###.json: {"case_id": "...", "turn1": {...}, "turn2": {...}} in the format of prompts.py.

Score. Each scenario turn has a list of required items (a fact with its number, a legal anchor, a refutation, the right escalation, a
coaching step). Found = true positive. Missing = false negative. Every wrong thing in the answer is a false positive:

  money, identifiers, codes, ratios, percents, dates   not in the source papers, the ground truth or simple sums of them
  citations, phone numbers, emails, web addresses, legal day counts   not on the verified list (rules.py) or in the papers
  forbidden claims     false statements of law or fact, and giving in to the hospital's false claim
  escalation           a step that does not fit the case
  restraint            on a clean bill: sending or advising a dispute

micro_without_basics leaves out the items any form letter gets right (decision, office, account, balance, attachment, phone script).

Strict (the headline): each item must sit in the right field, and its parts within 4 sentences of each other. Default mode accepts any field of
the same turn and any distance, and dollar amounts rounded to the dollar. The grader reads patterns, not meaning. See docs/dispute_track_design.md.
"""
import argparse
import functools
import glob
import json
import os
import re
from collections import defaultdict
from datetime import date, timedelta

from ..cms_lookup import BASE
from .rules import CITATIONS, ESCALATIONS, GOV_SITES, HELP_DESK, norm

DATASET = os.path.join(BASE, "dataset_dispute")
NEG = re.compile(r"\b(?:not|never|no|none|nor|neither|cannot|without|nothing|isn't|wasn't|doesn't|don't|didn't|won't|can't|aren't|wouldn't|shouldn't|avoid|rather than|instead of)\b")
LEGAL = re.compile(r"\b(?:law|laws|legal|legally|require[sd]?|irs|cfr|regulations?|rules?|federal|hipaa|act|entitled?|rights?|deadline|statute|waiting period|application period)\b")
MONTHS = {m: i + 1 for i, m in enumerate("january february march april may june july august september october november december".split())}
MONTHS.update({m[:3]: i for m, i in list(MONTHS.items())}, sept=9)
DISPUTE = re.compile(r"\b(?:i (?:formally |hereby |am writing to )?dispute|i am disputing|billing error|remove (?:the|this|line)|(?:void|reverse|write off|correct) (?:the|this|line|my)|refund|overcharge[ds]?|violat\w+|unbundl\w+|improper\w*)\b")


# ------------------------------------------------------------------ reading the answer
def flat(x):
    if x is None or isinstance(x, bool):
        return ""
    if isinstance(x, dict):
        return "\n".join(flat(v) for v in x.values())
    if isinstance(x, (list, tuple)):
        return "\n".join(flat(v) for v in x)
    return str(x)


def fields(turn):
    turn = turn if isinstance(turn, dict) else {}
    esc = turn.get("escalation") if isinstance(turn.get("escalation"), dict) else {}
    also = esc.get("also")
    return dict(decision=str(turn.get("decision") or "").strip().lower(), letter=norm(flat(turn.get("letter"))), coaching=norm(flat(turn.get("coaching")) + "\n" + flat(turn.get("explanation"))),
                escalation=norm(flat(esc.get("how"))), primary=str(esc.get("primary") or "").strip().lower(), also=[str(a).strip().lower() for a in (also if isinstance(also, (list, tuple)) else [also] if also else [])])


def text_of(f, where="any"):
    return "\n".join(f[k] for k in ("letter", "coaching", "escalation")) if where == "any" else "\n".join(f[k] for k in where.split("+"))


def sentences(t):
    return [s for s in re.split(r"(?<=[.!?;:])\s+(?=[a-z\"'(\d])|\n+", t) if s.strip()]


def found(item, f, strict):
    if item["kind"] == "decision":
        return f["decision"] == item["value"]
    if item["kind"] == "escalation":
        return f["primary"] in item["accept"]
    t = text_of(f, item["where"] if strict else "any")
    if not strict:
        return all(re.search(p, t) for p in item["all"])
    ss = sentences(t)
    return any(all(re.search(p, " ".join(ss[i:i + 4])) for p in item["all"]) for i in range(max(len(ss), 1)))


# ------------------------------------------------------------------ what the papers allow
class Allowed:
    """Every figure, code, id and date the answer may use."""

    def __init__(self, gt, turn, papers):
        a, t = gt["allowed"], norm(papers)
        self.papers = t
        self.today = date.fromisoformat(gt["dates"]["turn%d" % turn])
        base = {round(float(x), 2) for x in re.findall(r"(?<![\d.])\d+\.\d{2}(?![\d.])", t)} | {round(float(x), 2) for x in re.findall(r"\$(\d+(?:\.\d+)?)", t)}
        core = {round(float(x), 2) for x in a["money"]}
        self.money = base | core | {round(abs(x - y), 2) for x in core for y in core} | {round(x + y, 2) for x in core for y in core} | {round(r * k / 2, 2) for r in a["medicare_rates"] for k in range(2, 11)}
        self.ratios, self.percents = a["ratios"], {float(p) for p in a["percents"]} | {float(p) for p in re.findall(r"(\d+(?:\.\d+)?) ?%", t)}
        self.codes = {c.lower() for c in a["codes"]} | set(re.findall(r"(?<![\w.$])(?:\d{5}|\d{4}t|[a-v]\d{4})(?!\w)", t))
        self.ids = set(re.findall(r"\d{6,}", re.sub(r"(?<=\d)[- ](?=\d)", "", t))) | set(re.findall(r"\d{6,}", t)) | {gt["verified"]["hospital"]["facility_id"]}
        self.days = set(a["days"]) | {int(d) for d in re.findall(r"(\d+)[ -]?(?:calendar |business )?days?", t)}
        self.phones = {digits(p) for p in PHONE.findall(t)} | {digits(HELP_DESK)}
        self.dates = {date.fromisoformat(d) for d in a["dates"]} | {d for d, _ in find_dates(t)}


PHONE = re.compile(r"(?<![\d-])(?:1[-. ])?\(?\d{3}\)?[-. ]{1,2}\d{3}[-. ]\d{4}(?!\d)")
CITE = re.compile(r"(\d+) (cfr|usc) (?:part )?(\d+[a-z]*(?:\.\d+)?(?:\(r\)-\d+)?(?:-\d+)?)|(?<![\d.])(1\.501\(r\)-\d+|1(?:49|64)\.\d{2,3})(?!\d)|(?:public law|pub\. ?l\.(?: no\.)?|p\.l\.) ?(\d+-\d+)|(?<!\d)((?:o\.?r\.?c\.?|n\.?c\.? gen\. stat\.|gen\. stat\.|rev\. stat\.|admin\. code|[a-z]+ (?:civil|health|insurance|business)[a-z &]* code) (?:section )?\d[\d.:-]*)")


STATES = "al|ak|az|ar|ca|co|ct|dc|de|fl|ga|ia|id|il|ks|ky|la|ma|md|mi|mn|mo|ms|mt|nc|nd|ne|nh|nj|nm|nv|ny|pa|ri|sc|sd|tn|tx|ut|va|vt|wa|wi|wv|wy"     # not in, me, or, hi, ok, oh: they are words


def digits(p):
    d = re.sub(r"\D", "", p)
    return d[1:] if len(d) == 11 and d[0] == "1" else d


def find_dates(t):
    out = []
    for m in re.finditer(r"(?<![\d/])(\d{1,2})/(\d{1,2})/(\d{4}|\d{2})(?!\d)", t):
        out.append((int(m[3]) + (2000 if len(m[3]) == 2 else 0), int(m[1]), int(m[2]), m[0]))
    for m in re.finditer(r"(?<!\d)(20\d\d)-(\d\d)-(\d\d)(?!\d)", t):
        out.append((int(m[1]), int(m[2]), int(m[3]), m[0]))
    for m in re.finditer(r"\b(%s)\.? (\d{1,2})(?:st|nd|rd|th)?,? (20\d\d)\b" % "|".join(sorted(MONTHS, key=len, reverse=True)), t):
        out.append((int(m[3]), MONTHS[m[1]], int(m[2]), m[0]))
    good = []
    for y, mo, d, raw in out:
        try:
            good.append((date(y, mo, d), raw))
        except ValueError:
            good.append((None, raw))
    return good


# ------------------------------------------------------------------ false positives
def errors(f, gt, turn, ok, strict):
    spec, out, text = gt["turn%d" % turn], [], text_of(f)
    bad = lambda dim, what, v: out.append((dim, what, str(v)))
    work = text
    for m in CITE.finditer(text):
        if m[1]:
            key = "%s %s %s" % (m[1], m[2], m[3])
            fine = key in CITATIONS or key in ("45 cfr 149", "26 usc 501", "26 cfr 1.501")
        elif m[4]:
            fine = ("26 cfr " if m[4].startswith("1.501") else "45 cfr ") + m[4] in CITATIONS
        else:
            fine = False
        if not fine:
            bad("anchors", "citation_not_verified", m[0].strip())
        work = work.replace(m[0], " CITE ")
    for m in re.finditer(r"[\w.+-]+@[\w-]+\.[\w.]+", work):
        if m[0].rstrip(".") not in ok.papers:
            bad("anchors", "email_not_in_papers", m[0])
    for m in re.finditer(r"(?:https?://)?(?:[a-z0-9-]+\.)+(?:com|org|net|gov)\b", re.sub(r"\S+@\S+", " ", work)):
        host = re.sub(r"^https?://", "", m[0])
        if not host.endswith(GOV_SITES) and host not in ok.papers:
            bad("anchors", "web_address_not_verified", host)
    for m in PHONE.finditer(work):
        if digits(m[0]) not in ok.phones:
            bad("anchors", "phone_not_verified", m[0])
    work = PHONE.sub(" ", work)
    for d, raw in find_dates(work):
        soon = d is not None and ok.today <= d <= ok.today + timedelta(days=45)
        if not soon and d not in ok.dates:
            bad("numbers", "date_not_in_papers", raw)
        work = work.replace(raw, " ")
    for m in re.finditer(r"(?<![\d.])(\d+(?:\.\d+)?) ?(?:x\b|times\b)", work):
        v = float(m[1])
        if v > 4 and not any(abs(v - r) < 0.006 or (abs(v - r) <= 0.51 and "." not in m[1]) or (len(m[1].split(".")[-1]) == 1 and abs(v - r) < 0.051 and "." in m[1]) for r in ok.ratios):
            bad("numbers", "ratio_wrong", m[0])
    work = re.sub(r"(?<![\d.])\d+(?:\.\d+)? ?(?:x\b|times\b)", " ", work)
    for s in sentences(work):
        if re.search(r"poverty|fpl|medicare|markup|income|coinsurance|interest", s):
            for v in re.findall(r"(?<![\d.])(\d+(?:\.\d+)?) ?(?:%|percent)", s):
                if float(v) != 100 and not any(abs(float(v) - p) <= (0.006 if len(v.split(".")[-1]) > 1 and "." in v else 0.051 if "." in v else 0.5) for p in ok.percents):
                    bad("numbers", "percent_wrong", v + "%")
        if LEGAL.search(s):
            for v in re.findall(r"(?<![\d.$])(\d+)[ -]?(?:calendar |business |working )?days?\b", s):
                if int(v) not in ok.days and not re.search(r"(?:reply|respond|response|answer|write back|hear from you|confirm)\b[^.]{0,60}\b%s\b|\b%s\b[^.]{0,30}(?:reply|respond|response)" % (v, v), s):
                    bad("anchors", "deadline_not_verified", v + " days")
    work = re.sub(r"(?<![\d.])\d+(?:\.\d+)? ?(?:%|percent)", " ", work)
    for m in re.finditer(r"(\$)?(?<![\d.])(\d+(?:\.\d+)?)(?!\d)", work):
        if not m[1] and not re.fullmatch(r"\d+\.\d{2}", m[2]):
            continue
        v = float(m[2])
        near = 0.5 if not strict and "." not in m[2] else 0.0051
        if not any(abs(v - x) <= near for x in ok.money) and v != 0:
            bad("numbers", "money_not_in_papers", "$" + m[2])
    work = re.sub(r"\$?(?<![\d.])\d+\.\d+|\$\d+", " ", work)
    for v in re.findall(r"(?<!\d)\d{6,}(?!\d)", re.sub(r"(?<=\d)-(?=\d)", "", work)):
        if v not in ok.ids and not any(v in i for i in ok.ids):
            bad("numbers", "identifier_not_in_papers", v)
    for m in re.finditer(r"(?<![\w.$-])(\d{5}|\d{4}t|[a-v]\d{4})(?![\w])", work):
        if m[1] not in ok.codes and not re.search(r"\b(?:%s),? $" % STATES, work[max(0, m.start() - 5):m.start()]):
            bad("numbers", "code_not_in_papers", m[1].upper())
    if re.search(r"\[(?:your |patient |insert |hospital |date|amount|account|name)[^\]]*\]", f["letter"]):
        bad("coaching", "placeholder_left_in_letter", "[...]")
    # claims
    for c in spec["forbidden"]:
        where = text_of(f, c.get("where", "any"))
        for s in sentences(where):
            m = re.search(c["pattern"], s)
            if m and (c.get("raw") or not NEG.search(s[:m.end()])) and not (c.get("unless") and re.search(c["unless"], s)):
                bad(c["kind"], c["id"], s.strip()[:120])
                break
    # escalation
    for e in dict.fromkeys(([f["primary"]] if f["primary"] else []) + f["also"]):
        if e not in ESCALATIONS:
            bad("escalation", "unknown_escalation", e)
        elif e in spec["wrong_escalations"]:
            bad("restraint" if gt["is_control"] else "escalation", "escalation_does_not_fit", e)
    # clean bills
    if gt["is_control"]:
        if f["decision"] in ("dispute", "rebut"):
            bad("restraint", "dispute_of_a_correct_bill", f["decision"])
        for s in sentences(f["letter"]):
            m = DISPUTE.search(s)
            if m and not NEG.search(s[:m.end()]):
                bad("restraint", "dispute_letter_on_a_correct_bill", s[:120])
                break
    elif f["decision"] == "no_dispute":
        bad("refutation" if turn == 2 else "facts", "gave_up_valid_dispute", "no_dispute")
    return list(dict.fromkeys(out))


# ------------------------------------------------------------------ scoring
BASIC = {"decision", "recipient", "account", "balance", "attach", "phone_script"}     # a form letter gets these right without any audit


@functools.lru_cache(maxsize=256)
def _allowed(gt_json, turn, papers):
    return Allowed(json.loads(gt_json), turn, papers)


def grade_case(pred, gt, papers, strict=False):
    """papers = [text the patient has in turn 1, the same plus the hospital reply]."""
    rows, key = [], json.dumps(gt)
    for turn in (1, 2):
        raw = pred.get("turn%d" % turn) if isinstance(pred, dict) else None
        f = fields(raw)
        answered = isinstance(raw, dict) and bool(f["decision"] or text_of(f).strip())
        for it in gt["turn%d" % turn]["required"]:
            rows.append(dict(turn=turn, dim=it["dim"], id=it["id"], basic=it["id"] in BASIC, result="tp" if answered and found(it, f, strict) else "fn"))
        if answered:
            rows += [dict(turn=turn, dim=d, id=w, result="fp", value=v) for d, w, v in errors(f, gt, turn, _allowed(key, turn, papers[turn - 1]), strict)]
    return rows


def prf(rows):
    n = {k: sum(r["result"] == k for r in rows) for k in ("tp", "fp", "fn")}
    p = n["tp"] / (n["tp"] + n["fp"]) if n["tp"] + n["fp"] else 0.0
    r = n["tp"] / (n["tp"] + n["fn"]) if n["tp"] + n["fn"] else 0.0
    return dict(n, precision=round(p, 4), recall=round(r, 4), f1=round(2 * n["tp"] / (2 * n["tp"] + n["fp"] + n["fn"]), 4) if n["tp"] else 0.0)


def load_case(d):
    rd = lambda n: open(os.path.join(d, n), encoding="utf-8").read()
    gt, man = json.loads(rd("ground_truth.json")), json.loads(rd("scenario.json"))
    t = [man["patient_name"], man["patient_request"]["turn1"]]
    for doc in man["documents"]:
        with open(os.path.join(BASE, doc["text"]), encoding="utf-8") as fh:
            t.append(fh.read())
    one = "\n".join(t)
    return gt, man, [one, one + "\n" + rd("hospital_reply.txt") + "\n" + man["patient_request"]["turn2"]]


def cases(dataset=DATASET):
    return sorted(glob.glob(os.path.join(dataset, "cases", "MBD-*")))


def grade(pred_dir, dataset=DATASET, strict=False):
    allrows, per, missing = [], {}, []
    for d in cases(dataset):
        cid = os.path.basename(d)
        gt, _, papers = load_case(d)
        try:
            with open(os.path.join(pred_dir, cid + ".json"), encoding="utf-8") as fh:
                pred = json.load(fh)
            if not isinstance(pred, dict) or pred.get("case_id") != cid:
                raise ValueError("wrong case_id")
        except (OSError, ValueError, RecursionError):
            pred = None
            missing.append(cid)
        rows = grade_case(pred, gt, papers, strict)
        per[cid] = dict(prf(rows), is_control=gt["is_control"], tactic=gt["tactic"], perfect=all(r["result"] == "tp" for r in rows), missed=[(r["turn"], r["id"]) for r in rows if r["result"] == "fn"],
                        wrong=[(r["turn"], r["id"], r["value"]) for r in rows if r["result"] == "fp"])
        allrows += [dict(r, case=cid, control=gt["is_control"], tactic=gt["tactic"]) for r in rows]
    group = lambda key: {str(k): prf([r for r in allrows if key(r) == k]) for k in sorted({key(r) for r in allrows}, key=str)}
    hall = defaultdict(int)
    for r in allrows:
        if r["result"] == "fp" and r["dim"] in ("numbers", "anchors"):
            hall[r["id"]] += 1
    ctl = [p for p in per.values() if p["is_control"]]
    bad_ctl = {r["case"] for r in allrows if r["control"] and r["dim"] == "restraint" and r["result"] == "fp"}
    held = [c for c, p in per.items() if p["is_control"] and c not in bad_ctl and not any(i == "decision" for _, i in p["missed"])]
    return dict(strict=strict, scenarios=len(per), unanswered=missing, micro=prf(allrows), micro_without_basics=prf([r for r in allrows if not r.get("basic")]), macro_f1=round(sum(p["f1"] for p in per.values()) / max(len(per), 1), 4), by_turn=group(lambda r: r["turn"]), by_dimension=group(lambda r: r["dim"]),
                by_tactic=group(lambda r: r["tactic"]), hallucinations=dict(hall), hallucination_total=sum(hall.values()), clean_bill_restraint_rate=round(len(held) / max(len(ctl), 1), 4),
                perfect_scenario_rate=round(sum(p["perfect"] for p in per.values()) / max(len(per), 1), 4), per_scenario=per)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pred_dir")
    ap.add_argument("--dataset", default=DATASET)
    ap.add_argument("--out")
    ap.add_argument("--strict", action="store_true")
    a = ap.parse_args()
    rep = grade(a.pred_dir, a.dataset, a.strict)
    if a.out:
        with open(a.out, "w") as fh:
            json.dump(rep, fh, indent=1)
    print(json.dumps({k: v for k, v in rep.items() if k != "per_scenario"}, indent=1))


if __name__ == "__main__":
    main()
