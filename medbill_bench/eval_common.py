"""Shared helpers for running and grading MedBill Bench evaluations.

Leakage rule: pipelines receive only the PDF path or photo path (or text extracted from
them). bills_json and ground_truth are opened only by grader.grade after predictions exist.
"""
import glob
import json
import os
import time

from medbill_bench.auditor import audit_bill
from medbill_bench.grader import grade
from medbill_bench.parser import (extract_pdf_text, extract_photo_text, parse_bill_deterministic)

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATASET = os.path.join(BASE, "dataset")
RESULTS = os.path.join(BASE, "results")


def all_bill_ids():
    return sorted(os.path.basename(p)[:-4] for p in glob.glob(os.path.join(DATASET, "pdfs", "*.pdf")))


def photo_bill_ids():
    return sorted(os.path.basename(p)[:-4] for p in glob.glob(os.path.join(DATASET, "photos", "*.jpg")))


def pdf_path(bid):
    return os.path.join(DATASET, "pdfs", bid + ".pdf")


def photo_path(bid):
    return os.path.join(DATASET, "photos", bid + ".jpg")


def get_text(bid, source, cache_dir=None):
    """Return (raw_text, seconds, meta). source is 'pdf' or 'photo'."""
    t = time.time()
    if source == "pdf":
        txt, meta = extract_pdf_text(pdf_path(bid)), {"extractor": "pdftotext -layout"}
    else:
        txt, meta = extract_photo_text(photo_path(bid), return_meta=True)
        meta["extractor"] = "rapidocr-onnxruntime (CPU) with deskew"
    dt = time.time() - t
    if cache_dir:
        os.makedirs(cache_dir, exist_ok=True)
        with open(os.path.join(cache_dir, "%s.%s.txt" % (bid, source)), "w") as f:
            f.write(txt)
    return txt, dt, meta


def deterministic_pipeline(bid, source, cache_dir=None):
    txt, t_extract, meta = get_text(bid, source, cache_dir)
    t = time.time()
    bill = parse_bill_deterministic(txt, bid)
    res = audit_bill(bill)
    t_audit = time.time() - t
    res["extracted_bill"] = bill
    res["timing"] = {"extract_seconds": round(t_extract, 3), "parse_audit_seconds": round(t_audit, 3),
                     "total_seconds": round(t_extract + t_audit, 3)}
    res["extraction_meta"] = meta
    return res, txt


def save_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump(obj, f, indent=2)


def grade_run(preds, bill_ids, system_name):
    return grade(DATASET, preds, system_name, bill_ids)


def summarize(rep):
    o = rep["overall"]
    return {
        "bills_graded": rep["bills_graded"],
        "tp": o["tp"], "fp": o["fp"], "fn": o["fn"],
        "precision": o["micro_precision"], "recall": o["micro_recall"], "f1": o["micro_f1"],
        "macro_f1": o["macro_f1"],
        "bills_exact_match": o["bills_exact_match"],
        "clean_bills": rep["clean_controls"]["clean_bills"],
        "clean_fpr": rep["clean_controls"]["false_positive_rate_bills"],
        "medicare_rate_accuracy": rep["medicare_rate_lookup"]["accuracy"],
        "medicare_rate_checked": rep["medicare_rate_lookup"]["checked"],
        "medicare_rate_correct": rep["medicare_rate_lookup"]["correct"],
    }


def print_summary(name, s):
    print("%s | bills %d | P %.4f R %.4f F1 %.4f | TP %d FP %d FN %d | clean FPR %s | rate acc %s (%s/%s) | exact %d" % (
        name, s["bills_graded"], s["precision"], s["recall"], s["f1"], s["tp"], s["fp"], s["fn"],
        s["clean_fpr"], s["medicare_rate_accuracy"], s["medicare_rate_correct"], s["medicare_rate_checked"],
        s["bills_exact_match"]))
