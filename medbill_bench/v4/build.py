"""Builds dataset_v4: python -m medbill_bench.v4.build [--out dataset_v4 | --private]     Same input gives the same files, byte for byte.

--private builds the held-out set in dataset_v4_private/ from the seed in its SEED file. --new-seed makes that file first, and
refuses if there is one. The folder is in .gitignore and must stay out of git.

  cases/FB4-xxx/     what a model may see: case.json, one PDF and one text file per document
  facts/FB4-xxx.json facts read back from the finished text files
  answers/FB4-xxx.json  answer key (never show it to a model)
  pairs.json         which cases are twins and what separates them (never show it to a model)
  splits.json, lite.json, composition.json   written by medbill_bench.v4.composition (public set only)
"""
import argparse
import json
import os
import re
import shutil
import subprocess
from concurrent.futures import ProcessPoolExecutor

from ..cms_lookup import BASE
from . import sources
from .facts import Facts, extract
from .render import doc_path, pdf_text, read_lines, render
from .rules import balances_without_lookups, covered_501r
from .sources import sources_for, sources_many


WEBSITE = re.compile(r"https?:|www\.|\.(org|com|gov|net)\b", re.I)


def dump(path, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1, ensure_ascii=False)
        f.write("\n")


def widen(facts, group):
    """An evidence group with every line that states the same thing about the same claim. One table for all rules:

      what the bill asks    "Your balance" and "Your share" of that bill
      what the plan says    "Your share", "Your in-network share" and the claim row of that plan statement, and "Applied to
                            deductible" when it is the whole share
    """
    out = list(group)
    for name in group:
        doc, _, field = name.partition(".")
        if doc + ".your_balance" in facts and field in ("your_balance", "your_share"):
            out += [doc + ".your_balance", doc + ".your_share"]
        elif doc + ".claim.1.you_pay" in facts and field in ("your_share", "your_in_network_share", "claim.1.you_pay"):
            out += [doc + ".your_share", doc + ".your_in_network_share", doc + ".claim.1.you_pay"]
            if facts.get(doc + ".applied_to_deductible") == facts[doc + ".claim.1.you_pay"]:
                out.append(doc + ".applied_to_deductible")
    return [n for n in dict.fromkeys(out) if n in facts]


def notice_bills(facts, texts):
    """Bills of a 501(c)(3) hospital that print no website address, so they lack the notice of 26 CFR 1.501(r)-4(b)(5)(i)(D)(2)."""
    return [d for d, lines in texts.items() if d + ".your_balance" in facts and d + ".hospital_ownership" in facts and covered_501r(facts, d) and not WEBSITE.search(" ".join(lines))]


def answer_many(cid, pair, err, c, export):
    """Answer key of a case that can have several findings. A case with "findings" gets this format, a pilot case the older one."""
    where = {f["name"]: [f["document"], f["line"]] for f in export["facts"]}
    facts = Facts(export)
    lines = lambda names: sorted({tuple(where[n]) for n in names})
    groups = lambda k: [{"about": " or ".join(g), "lines": lines(g)} for g in (widen(facts, g) for g in k["must_cite"])]
    found = []
    for k in c["findings"] if err else []:
        x = {"rule": k["rule"], "at": k.get("at", ["", 0]), "what_is_wrong": k["what"], "amount_usd": k["amount"], "also_accepted_usd": k.get("also", []), "accepted_kinds": k["kinds"], "math": k["math"],
             "needs_fee_schedule": k["rule"] in sources.NEEDS_FEE_SCHEDULE, "evidence_groups": groups(k), "relevant_lines": lines(where)}
        if "concepts" in k:
            x["concepts"] = k["concepts"]
        found.append(x)
    return {"case_id": cid, "format": "fairbill-v4-answer-2", "pair": pair, "variant": "error" if err else "clean", "documents": [d["id"] for d in c["docs"]],
            "patient_should_owe": c["owes"], "accepted_balances_usd": c.get("owes_any", [c["owes"]]),
            "accepted_balances_no_tools_usd": c.get("owes_no_tools") or no_tools(facts), "findings": found,
            "absorbed": [{"rule": k["rule"], "at": k["at"], "amount_alone_usd": k["amount"], "needs_fee_schedule": k["rule"] in sources.NEEDS_FEE_SCHEDULE, "evidence_groups": groups(k), "why": k["why"]} for k in (c.get("absorbed", []) if err else [])],
            "hard_negatives": [{"about": h["about"], "lines": lines(h["facts"])} for h in c.get("hard_negatives", [])],
            "total_not_owed_usd": round(sum(k["amount"] for k in found_kind(c, err, False)), 2), "total_disputable_usd": round(sum(k["amount"] for k in found_kind(c, err, True)), 2),
            "sources": sources_for(*sorted({k["rule"] for k in c["findings"]})) if "tested" not in c else sources_many(*c["tested"]),
            **({} if "tested" not in c else {"rules_tested": c["tested"], "reference_values": c["reference_values"]})}


def no_tools(facts):
    """For the test fixtures, which do not come from world.py."""
    return [x / 1000 for x in balances_without_lookups(facts)]


def found_kind(c, err, disputed):
    return [k for k in (c["findings"] if err else []) if (k["kinds"] == ["can_dispute"]) is disputed]


def answer(cid, pair, err, c, export):
    if "findings" in c:
        return answer_many(cid, pair, err, c, export)
    where = {f["name"]: [f["document"], f["line"]] for f in export["facts"]}
    k = c["finding"]
    out = {"case_id": cid, "pair": pair, "variant": "error" if err else "clean", "documents": [d["id"] for d in c["docs"]],
           "patient_should_owe": c["owes"], "finding": None, "sources": sources_for(pair)}
    if err:
        out["finding"] = {"what_is_wrong": k["what"], "amount_usd": k["amount"], "accepted_kinds": k["kinds"], "math": k["math"],
                          "evidence_groups": [{"about": " or ".join(g), "lines": sorted({tuple(where[n]) for n in g})} for g in (widen(Facts(export), g) for g in k["must_cite"])],
                          "relevant_lines": sorted({tuple(w) for w in where.values()})}
        if "concepts" in k:
            out["finding"]["concepts"] = k["concepts"]
    return out


def build_case(job):
    """Writes one case and returns its answer key."""
    out, cid, pair, err, c = job
    d = os.path.join(out, "cases", cid)
    os.makedirs(d)
    for x in c["docs"]:
        render(x, doc_path(d, x["id"], "pdf"))
        with open(doc_path(d, x["id"], "txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(pdf_text(doc_path(d, x["id"], "pdf"))) + "\n")
    dump(os.path.join(d, "case.json"), {"case_id": cid, "title": c["title"], "today": c["today"], "patient_note": c["note"],
                                        "documents": [{"id": x["id"], "title": x["title"], "from": x["org"]} for x in c["docs"]]})
    export = extract(d)
    dump(os.path.join(out, "facts", cid + ".json"), export)
    key = answer(cid, pair, err, c, export)
    texts = {x["id"]: read_lines(doc_path(d, x["id"], "txt")) for x in c["docs"]}
    bills = notice_bills(Facts(export), texts)
    if bills:
        key["neutral_notice"] = {"bills": bills, "why": "The bill of a 501(c)(3) hospital has no notice with a phone number and a website address for its assistance policy, 26 CFR 1.501(r)-4(b)(5)(i)(D)(2). Saying so is neither right nor wrong here."}
    dump(os.path.join(out, "answers", cid + ".json"), key)


def build(out, specs=None):
    """specs: [(case_id, pair, is_error, case)], the 100 public cases if not given. A case without a twin is not in pairs.json."""
    if specs is None:
        from .roster import public_specs
        specs = public_specs()
    for sub in ("cases", "facts", "answers"):
        shutil.rmtree(os.path.join(out, sub), ignore_errors=True)
        os.makedirs(os.path.join(out, sub))
    with ProcessPoolExecutor() as ex:
        list(ex.map(build_case, [(out, *s) for s in specs], chunksize=4))
    pairs = {}
    for cid, pair, err, c in specs:
        p = pairs.setdefault(pair, {"pair": pair, "title": c["title"]})
        p["error_case" if err else "clean_case"] = cid
        p.update(deciding_facts=c["deciding"], facts_that_follow=c["follows"])
        if "tested" in c:       # both twins know what is wrong in the pair
            p["rules"] = sorted(set(p.get("rules", [])) | {k["rule"] for k in c["findings"]})
        elif "findings" in c:
            p["rules"] = sorted({k["rule"] for k in c["findings"]})
    order = lambda p: (not p.startswith("V"), p)        # the pilot pairs V01 to V10 first
    dump(os.path.join(out, "pairs.json"), [pairs[p] for p in sorted(pairs, key=order) if {"error_case", "clean_case"} <= set(pairs[p])])
    return len(specs)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(BASE, "dataset_v4"))
    ap.add_argument("--private", action="store_true")
    ap.add_argument("--new-seed", action="store_true", help="with --private: draw a new secret seed first")
    a = ap.parse_args()
    if not a.private:
        print("built %d public cases" % build(a.out))
        return
    from . import roster
    if subprocess.run(["git", "check-ignore", "-q", os.path.join(roster.PRIVATE, "SEED")], cwd=BASE).returncode:
        raise SystemExit("dataset_v4_private/ is not ignored by git. Nothing was written.")
    if a.new_seed:
        roster.make_seed()
    print("built %d private cases" % build(roster.PRIVATE, roster.private_specs(roster.read_seed())))


if __name__ == "__main__":
    main()
