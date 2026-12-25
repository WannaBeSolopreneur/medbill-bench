#!/usr/bin/env python3
"""Run the local Qwen2.5-1.5B-Instruct evaluations on the 15-bill phone-photo subset.

Eval C: naked Qwen (no CMS harness) on PDF text.
Eval D: Qwen extraction + deterministic CMS/NCCI harness, on PDF text and photo OCR text.

Usage: python scripts/run_local_llm_evals.py [--only C|D] [--sources pdf,photo] [--limit N]
Predictions are cached per bill so an interrupted run can resume.
"""
import argparse
import json
import os
import sys
import time

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

from medbill_bench.eval_common import RESULTS, photo_bill_ids, get_text, grade_run, summarize, print_summary, save_json  # noqa
from medbill_bench import local_llm  # noqa


def cached(path, fn):
    if os.path.exists(path):
        return json.load(open(path))
    res = fn()
    save_json(path, res)
    return res


def run_naked(ids, source):
    preds, timing = {}, {}
    pdir = os.path.join(RESULTS, "predictions", "eval_C_qwen_naked_%s" % source)
    for i, bid in enumerate(ids, 1):
        txt, t_ex, meta = get_text(bid, source, os.path.join(RESULTS, "extracted_text", source))
        t = time.time()
        res = cached(os.path.join(pdir, bid + ".json"), lambda: local_llm.naked_audit(txt, bid))
        preds[bid] = res
        timing[bid] = {"extract_seconds": round(t_ex, 3), "llm_seconds": res["llm_seconds"],
                       "total_seconds": round(t_ex + res["llm_seconds"], 3)}
        print("C", source, i, bid, res["llm_seconds"], "s", [f.get("trap_type") for f in res["findings"]], flush=True)
    return preds, timing


def run_harness(ids, source):
    preds, timing = {}, {}
    pdir = os.path.join(RESULTS, "predictions", "eval_D_qwen_harness_%s" % source)
    for i, bid in enumerate(ids, 1):
        txt, t_ex, meta = get_text(bid, source, os.path.join(RESULTS, "extracted_text", source))
        res = cached(os.path.join(pdir, bid + ".json"), lambda: local_llm.harness_extract_and_audit(txt, bid))
        preds[bid] = res
        timing[bid] = {"extract_seconds": round(t_ex, 3), "llm_seconds": res["llm_seconds"],
                       "total_seconds": round(t_ex + res["llm_seconds"], 3)}
        print("D", source, i, bid, res["llm_seconds"], "s", [(f["trap_type"], f["line_numbers"]) for f in res["findings"]],
              "fallback" if res.get("used_parser_fallback") else "", flush=True)
    return preds, timing


def finish(preds, timing, ids, name):
    rep = grade_run(preds, ids, name)
    s = summarize(rep)
    s["avg_seconds_per_bill"] = round(sum(t["total_seconds"] for t in timing.values()) / len(timing), 2)
    s["avg_llm_seconds_per_bill"] = round(sum(t["llm_seconds"] for t in timing.values()) / len(timing), 2)
    rep["summary"] = s
    rep["timing_per_bill"] = timing
    print_summary(name, s)
    print("   avg s/bill", s["avg_seconds_per_bill"], flush=True)
    return rep


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", choices=["C", "D"])
    ap.add_argument("--sources", default="pdf,photo")
    ap.add_argument("--limit", type=int)
    a = ap.parse_args()
    ids = photo_bill_ids()
    if a.limit:
        ids = ids[: a.limit]
    sources = [s.strip() for s in a.sources.split(",") if s.strip()]
    local_llm.get_llm()
    if a.only in (None, "C"):
        out = {"eval": "C", "model": "Qwen2.5-1.5B-Instruct Q4_K_M GGUF via llama-cpp-python, CPU, temperature 0, JSON-schema grammar",
               "subset_bill_ids": ids, "runs": {}}
        for src in sources:
            preds, timing = run_naked(ids, src)
            out["runs"][src] = finish(preds, timing, ids, "Eval C: naked Qwen2.5-1.5B, %s text" % src)
        save_json(os.path.join(RESULTS, "eval_qwen1.5b_naked_15.json"), out)
    if a.only in (None, "D"):
        out = {"eval": "D", "model": "Qwen2.5-1.5B-Instruct Q4_K_M GGUF extraction + deterministic CMS/NCCI harness",
               "subset_bill_ids": ids, "runs": {}}
        for src in sources:
            preds, timing = run_harness(ids, src)
            out["runs"][src] = finish(preds, timing, ids, "Eval D: Qwen2.5-1.5B + harness, %s text" % src)
        save_json(os.path.join(RESULTS, "eval_qwen1.5b_harness_15.json"), out)


if __name__ == "__main__":
    main()
