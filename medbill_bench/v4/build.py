"""Builds dataset_v4: python -m medbill_bench.v4.build [--out dataset_v4]     Same input gives the same files, byte for byte.

  cases/FB4-xxx/     what a model may see: case.json, one PDF and one text file per document
  facts/FB4-xxx.json facts read back from the finished text files
  answers/FB4-xxx.json  answer key (never show it to a model)
  pairs.json         which cases are twins and what separates them (never show it to a model)
"""
import argparse
import json
import os
import shutil

from ..cms_lookup import BASE
from .cases import PAIRS, all_cases
from .facts import extract
from .render import doc_path, pdf_text, render
from .sources import sources_for


def dump(path, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1, ensure_ascii=False)
        f.write("\n")


def answer(cid, pair, err, c, export):
    where = {f["name"]: [f["document"], f["line"]] for f in export["facts"]}
    k = c["finding"]
    out = {"case_id": cid, "pair": pair, "variant": "error" if err else "clean", "documents": [d["id"] for d in c["docs"]],
           "patient_should_owe": c["owes"], "finding": None, "sources": sources_for(pair)}
    if err:
        out["finding"] = {"what_is_wrong": k["what"], "amount_usd": k["amount"], "accepted_kinds": k["kinds"], "math": k["math"],
                          "evidence_groups": [{"about": " or ".join(g), "lines": sorted({tuple(where[n]) for n in g})} for g in k["must_cite"]],
                          "relevant_lines": sorted({tuple(w) for w in where.values()})}
        if "concepts" in k:
            out["finding"]["concepts"] = k["concepts"]
    return out


def build(out):
    for sub in ("cases", "facts", "answers"):
        shutil.rmtree(os.path.join(out, sub), ignore_errors=True)
        os.makedirs(os.path.join(out, sub))
    pairs = {}
    for cid, pair, err, c in all_cases():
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
        dump(os.path.join(out, "answers", cid + ".json"), answer(cid, pair, err, c, export))
        p = pairs.setdefault(pair, {"pair": pair, "title": c["title"]})
        p["error_case" if err else "clean_case"] = cid
        p.update(deciding_facts=c["deciding"], facts_that_follow=c["follows"])
    dump(os.path.join(out, "pairs.json"), [pairs[p] for p in PAIRS])
    return len(pairs) * 2


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(BASE, "dataset_v4"))
    print("built %d cases" % build(ap.parse_args().out))
