"""Writes the answer key as model answers: python -m medbill_bench.v4.oracle [--out results/v4_1/predictions/oracle]"""
import argparse
import os

from ..cms_lookup import BASE
from .build import dump
from .grader import key_findings, load_dataset


def answer_for(truth):
    found = [{
        "what_is_wrong": k["what_is_wrong"], "evidence": [{"document": g["lines"][0][0], "line": g["lines"][0][1]} for g in k["evidence_groups"]],
        "amount_usd": k["amount_usd"], "amount_kind": k["accepted_kinds"][0], "who_must_fix_it": "", "next_step": ""} for k in key_findings(truth)]
    return {"case_id": truth["case_id"], "findings": found, "patient_should_owe": truth["patient_should_owe"], "questions": []}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default=os.path.join(BASE, "dataset_v4"))
    ap.add_argument("--out", default=os.path.join(BASE, "results", "v4_1", "predictions", "oracle"))
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    data = load_dataset(a.dataset)
    for cid, (t, _) in data.items():
        dump(os.path.join(a.out, cid + ".json"), answer_for(t))
    print("wrote %d answers to %s" % (len(data), os.path.relpath(a.out, BASE)))


if __name__ == "__main__":
    main()
