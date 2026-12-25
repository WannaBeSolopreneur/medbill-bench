#!/usr/bin/env python3
"""Run the on-device deterministic evaluations.

Eval A: PDF text (pdftotext) + deterministic parser + CMS/NCCI harness, all 50 PDFs.
Eval B: phone photo (RapidOCR) + deterministic parser + CMS/NCCI harness, 15 photos.

Usage: python scripts/run_local_evals.py [--only A|B]
"""
import argparse
import os
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

from medbill_bench.eval_common import (RESULTS, all_bill_ids, photo_bill_ids, deterministic_pipeline,  # noqa
                                       grade_run, summarize, print_summary, save_json)


def run(ids, source, pred_dir, text_dir):
    preds, timing, texts = {}, {}, {}
    for bid in ids:
        res, txt = deterministic_pipeline(bid, source, text_dir)
        preds[bid] = res
        timing[bid] = res["timing"]
        texts[bid] = txt
        save_json(os.path.join(pred_dir, bid + ".json"), res)
    return preds, timing


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", choices=["A", "B"])
    a = ap.parse_args()
    if a.only in (None, "A"):
        ids = all_bill_ids()
        preds, timing = run(ids, "pdf", os.path.join(RESULTS, "predictions", "eval_A_pdf_deterministic"),
                            os.path.join(RESULTS, "extracted_text", "pdf"))
        rep = grade_run(preds, ids, "Eval A: pdftotext + deterministic parser + CMS/NCCI harness")
        s = summarize(rep)
        lat = [t["total_seconds"] for t in timing.values()]
        s["avg_seconds_per_bill"] = round(sum(lat) / len(lat), 3)
        s["avg_extract_seconds"] = round(sum(t["extract_seconds"] for t in timing.values()) / len(lat), 3)
        rep["summary"] = s
        rep["timing_per_bill"] = timing
        rep["input"] = "50 PDF files only (no bills_json, no ground_truth)"
        save_json(os.path.join(RESULTS, "eval_pdf_deterministic_harness.json"), rep)
        print_summary("Eval A", s)
        print("   avg s/bill", s["avg_seconds_per_bill"])
    if a.only in (None, "B"):
        ids = photo_bill_ids()
        preds, timing = run(ids, "photo", os.path.join(RESULTS, "predictions", "eval_B_photo_deterministic"),
                            os.path.join(RESULTS, "extracted_text", "photo"))
        rep = grade_run(preds, ids, "Eval B: RapidOCR photo + deterministic parser + CMS/NCCI harness")
        s = summarize(rep)
        lat = [t["total_seconds"] for t in timing.values()]
        s["avg_seconds_per_bill"] = round(sum(lat) / len(lat), 3)
        s["avg_extract_seconds"] = round(sum(t["extract_seconds"] for t in timing.values()) / len(lat), 3)
        rep["summary"] = s
        rep["timing_per_bill"] = timing
        rep["input"] = "15 phone-photo JPEG files only (no bills_json, no ground_truth)"
        save_json(os.path.join(RESULTS, "eval_photo_rapidocr_harness.json"), rep)
        print_summary("Eval B", s)
        print("   avg s/bill", s["avg_seconds_per_bill"])


if __name__ == "__main__":
    main()
