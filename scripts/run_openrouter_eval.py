#!/usr/bin/env python3
"""OpenRouter frontier model evaluation for MedBill Bench: naked vs CMS harness.

Modes
  naked    The model gets the exact trap definitions from the blind repo SCHEMA.md plus the raw
           PDF text (pdftotext -layout) and writes findings JSON from model knowledge only.
           No tools, no web search plugin, no CMS data.
  harness  The model gets ONLY the raw PDF text and extracts the structured bill JSON.
           The extracted JSON is lightly coerced (types, dates, line numbering) and the hospital
           is resolved against the public CMS hospital table (same as the Qwen harness), then
           medbill_bench.auditor.audit_bill() checks it against data/cms_reference.db and
           data/nsa_501r_rules.json. No deterministic parser repair or fallback is applied, so
           the score reflects the model's own extraction.

Leakage rule: inference reads only dataset/pdfs/*.pdf and the SCHEMA.md text. bills_json and
ground_truth are opened only by the grader after predictions are written.

The API key is read from OPENROUTERKEY and is never printed or written.
"""
import argparse
import glob
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

from medbill_bench.auditor import audit_bill  # noqa: E402
from medbill_bench.grader import grade  # noqa: E402
from medbill_bench.eval_common import DATASET, RESULTS, all_bill_ids, photo_bill_ids, summarize  # noqa: E402
from medbill_bench.local_llm import parse_json_loose, _num, _date  # noqa: E402
from medbill_bench.parser import resolve_hospital, _single_locality  # noqa: E402

API = "https://openrouter.ai/api/v1/chat/completions"
SCHEMA_PATH = "/workspace/medbill-bench-blind/SCHEMA.md"
TEXT_DIR = os.path.join(RESULTS, "extracted_text", "openrouter_pdf")

MODELS = {
    "anthropic/claude-opus-5.6": "claude-opus-5.6",
    "openai/gpt-6.3-astra": "gpt-6.3-astra",
    "google/gemini-4-argon": "gemini-4-argon",
    "x-ai/grok-4.7": "grok-4.7",
}

_print_lock = threading.Lock()

# SQLite connections inside cms_lookup/parser are shared globals and were created on another
# thread, so serialize every DB-backed harness step (hospital resolution, locality, audit).
import sqlite3  # noqa: E402
_sqlite_connect = sqlite3.connect


def _connect_any_thread(*a, **k):
    k.setdefault("check_same_thread", False)
    return _sqlite_connect(*a, **k)


sqlite3.connect = _connect_any_thread
DB_LOCK = threading.Lock()


def log(*a):
    with _print_lock:
        print(*a, flush=True)


# ------------------------------------------------------------------ inputs
def pdf_text(bid):
    """Raw text from the PDF via pdftotext -layout (cached under results/extracted_text/openrouter_pdf)."""
    os.makedirs(TEXT_DIR, exist_ok=True)
    cache = os.path.join(TEXT_DIR, bid + ".txt")
    if os.path.exists(cache):
        return open(cache).read()
    out = subprocess.run(["pdftotext", "-layout", os.path.join(DATASET, "pdfs", bid + ".pdf"), "-"],
                         capture_output=True, text=True, check=True).stdout
    with open(cache, "w") as f:
        f.write(out)
    return out


def naked_messages(bid, text):
    schema = open(SCHEMA_PATH).read()
    system = (
        "You are a medical bill auditor. You will audit one synthetic itemized US medical bill.\n"
        "Use only your own model knowledge. Do not use web search, browsing, tools, or any external "
        "lookup. Do not run code.\n\n"
        "Below are the benchmark output schema and the exact definitions of the 7 trap types.\n\n"
        + schema.replace("predictions/<model_id>/<bill_id>.json", "one JSON object per bill")
        + "\n\nReturn only one JSON object of the form {\"bill_id\": \"...\", \"findings\": [...]} and nothing else."
    )
    user = "Bill ID: %s\n\nRaw text extracted from the bill PDF (pdftotext -layout):\n\n%s\n\nAudit this bill and return the JSON." % (bid, text.strip())
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


EXTRACT_SYSTEM = """You extract structured data from US medical bill text (UB-04 hospital statements or CMS-1500 professional statements). Copy values exactly as printed. Do not fix math errors. Do not use web search, browsing, tools, or code.

Return only one JSON object with exactly these fields:
- bill_type: "ub04" for a hospital facility statement (has revenue codes, UB-04, itemized hospital bill or ledger), "cms1500" for a professional/physician statement (CMS-1500, professional charges, provider group such as Emergency Physicians, Hospitalist Group, Radiology Associates).
- hospital_name: the hospital name. On professional statements use the hospital where services were rendered (after "rendered at", after "Facility:", or the hospital named in the provider group), not the physician group prefix.
- state: 2-letter state. zip_code: 5-digit ZIP of the hospital.
- service_date: date of service as YYYY-MM-DD.
- patient_insurance_status: "uninsured_self_pay" if the bill says self pay or uninsured, "insured_out_of_network_er" if it says out of network, otherwise "insured_in_network".
- good_faith_estimate: the Good Faith Estimate amount if printed, else null.
- patient_responsibility: the estimated patient responsibility if printed, else the out-of-network balance billed if printed, else the amount due from patient.
- out_of_network_balance_billed: true if the bill shows an out-of-network emergency balance billed to the patient, else false.
- stated_total: the total charges printed on the bill.
- line_items: every charge line in printed order, each with:
  - line_number: 1-based position in printed order
  - revenue_code: the 4-digit REV code on hospital bills, else null
  - hcpcs: the 5-character CPT/HCPCS code
  - modifier: the modifier such as 59, 76, 77, XE, XS, XU, or null
  - units: the quantity
  - unit_price: the unit charge
  - line_total: the line amount as printed
Numbers must not contain $ or commas."""


def harness_messages(bid, text):
    user = "Bill ID: %s\n\nRaw text extracted from the bill PDF (pdftotext -layout):\n\n%s\n\nExtract the bill as JSON." % (bid, text.strip())
    return [{"role": "system", "content": EXTRACT_SYSTEM}, {"role": "user", "content": user}]


# ------------------------------------------------------------------ API
def call_openrouter(model, messages, max_tokens, retries=6, timeout=600):
    key = os.environ["OPENROUTERKEY"]
    body = {"model": model, "messages": messages, "temperature": 0.0, "max_tokens": max_tokens,
            "usage": {"include": True}}
    data = json.dumps(body).encode()
    attempts = []
    delay = 2.0
    t0 = time.time()
    for attempt in range(retries + 1):
        req = urllib.request.Request(API, data=data, headers={
            "Authorization": "Bearer " + key, "Content-Type": "application/json",
            "X-Title": "MedBill Bench"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                r = json.load(resp)
            if "error" in r and not r.get("choices"):
                code = (r.get("error") or {}).get("code")
                attempts.append("api_error_%s" % code)
                if attempt < retries and (str(code).startswith("5") or str(code) == "429"):
                    time.sleep(delay); delay *= 2
                    continue
                return None, attempts, time.time() - t0, str(r.get("error"))[:300]
            ch = (r.get("choices") or [{}])[0]
            msg = ch.get("message") or {}
            content = msg.get("content")
            if isinstance(content, list):
                content = "".join(p.get("text", "") for p in content if isinstance(p, dict))
            return {"content": content, "finish_reason": ch.get("finish_reason"), "usage": r.get("usage") or {},
                    "provider": r.get("provider"), "model": r.get("model")}, attempts, time.time() - t0, None
        except urllib.error.HTTPError as e:
            b = ""
            try:
                b = e.read().decode()[:300]
            except Exception:
                pass
            attempts.append("http_%d" % e.code)
            if e.code in (402,):
                return None, attempts, time.time() - t0, "HTTP 402 payment required: " + b
            if (e.code == 429 or e.code >= 500) and attempt < retries:
                time.sleep(delay); delay *= 2
                continue
            return None, attempts, time.time() - t0, "HTTP %d: %s" % (e.code, b)
        except Exception as e:  # timeouts, connection errors
            attempts.append(type(e).__name__)
            if attempt < retries:
                time.sleep(delay); delay *= 2
                continue
            return None, attempts, time.time() - t0, repr(e)[:300]
    return None, attempts, time.time() - t0, "retries exhausted"


# ------------------------------------------------------------------ harness coercion
def coerce_extracted_bill(obj, bid):
    """Light coercion of the model's extracted JSON into the auditor input schema.
    Hospital identity is resolved against the public CMS hospital table from the extracted
    name, state and ZIP (same lookup the Qwen harness uses). No deterministic text parser
    repair or fallback is applied."""
    obj = obj if isinstance(obj, dict) else {}
    bt = str(obj.get("bill_type") or "").lower().replace("-", "").replace("_", "").replace(" ", "")
    bill_type = "ub04" if "ub" in bt else ("cms1500" if "1500" in bt else None)
    status = str(obj.get("patient_insurance_status") or "").strip().lower().replace(" ", "_").replace("-", "_")
    if status not in ("insured_in_network", "uninsured_self_pay", "insured_out_of_network_er"):
        if "out" in status and "network" in status:
            status = "insured_out_of_network_er"
        elif "self" in status or "uninsured" in status:
            status = "uninsured_self_pay"
        elif status:
            status = "insured_in_network"
        else:
            status = None
    items = []
    for n, li in enumerate(obj.get("line_items") or [], 1):
        if not isinstance(li, dict):
            continue
        mod = li.get("modifier")
        if isinstance(mod, list):
            mod = ",".join(str(m) for m in mod if m not in (None, ""))
        mod = None if mod in (None, "", "null", "None", "-") else str(mod).strip().upper()
        rev = li.get("revenue_code")
        rev = None if rev in (None, "", "null") else str(rev).strip().zfill(4)
        units = _num(li.get("units"))
        items.append({
            "line_number": n,
            "revenue_code": rev,
            "hcpcs": str(li.get("hcpcs") or li.get("code") or "").strip().upper(),
            "modifier": mod,
            "units": units if units is not None else 1.0,
            "unit_price": _num(li.get("unit_price")) or 0.0,
            "line_total": _num(li.get("line_total")) or 0.0,
        })
    if bill_type is None:
        bill_type = "ub04" if any(it["revenue_code"] for it in items) else "cms1500"
    name = obj.get("hospital_name")
    state = (str(obj.get("state") or "")).strip().upper()[:2] or None
    zip_code = re.sub(r"\D", "", str(obj.get("zip_code") or ""))[:5] or None
    hosp, score = resolve_hospital([str(name)] if name else [], state, zip_code)
    oon = obj.get("out_of_network_balance_billed")
    if isinstance(oon, str):
        oon = oon.strip().lower() in ("true", "yes", "1")
    if oon is None:
        oon = status == "insured_out_of_network_er"
    pfs_setting = None
    locality = None
    if bill_type == "cms1500":
        office = any(re.fullmatch(r"9920[2-5]|9921[1-5]", li["hcpcs"]) for li in items)
        pfs_setting = "nonfacility" if office else "facility"
        locality = _single_locality(state)
    return {
        "bill_id": bid,
        "bill_type": bill_type,
        "hospital_facility_id": hosp["facility_id"] if hosp else None,
        "hospital_name": hosp["facility_name"] if hosp else name,
        "state": state,
        "zip_code": zip_code,
        "locality_name": locality,
        "pfs_setting": pfs_setting,
        "service_date": _date(obj.get("service_date")),
        "patient_insurance_status": status,
        "good_faith_estimate": _num(obj.get("good_faith_estimate")),
        "patient_responsibility": _num(obj.get("patient_responsibility")),
        "out_of_network_balance_billed": bool(oon),
        "stated_total": _num(obj.get("stated_total")),
        "line_items": items,
        "parser": {"hospital_match_score": score, "source": "frontier extraction + light coercion"},
    }


def normalize_naked(parsed, bid):
    findings = []
    if isinstance(parsed, dict):
        for k in ("findings", "traps", "issues", "predictions"):
            if isinstance(parsed.get(k), list):
                findings = [f for f in parsed[k] if isinstance(f, dict)]
                break
    elif isinstance(parsed, list):
        findings = [f for f in parsed if isinstance(f, dict)]
    return {"bill_id": bid, "findings": findings}


# ------------------------------------------------------------------ run
def run_one(model, mode, bid, max_tokens):
    text = pdf_text(bid)
    msgs = naked_messages(bid, text) if mode == "naked" else harness_messages(bid, text)
    resp, attempts, dt, err = call_openrouter(model, msgs, max_tokens)
    rec = {"bill_id": bid, "model": model, "mode": mode, "latency_seconds": round(dt, 2),
           "retries": len(attempts), "retry_events": attempts, "error": err}
    content = resp.get("content") if resp else None
    parsed = parse_json_loose(content) if content else None
    rec["parse_ok"] = parsed is not None
    rec["raw_output"] = content
    if resp:
        u = resp.get("usage") or {}
        rec["usage"] = {"prompt_tokens": u.get("prompt_tokens"), "completion_tokens": u.get("completion_tokens"),
                        "reasoning_tokens": (u.get("completion_tokens_details") or {}).get("reasoning_tokens"),
                        "cost_usd": u.get("cost")}
        rec["finish_reason"] = resp.get("finish_reason")
        rec["provider"] = resp.get("provider")
    if mode == "naked":
        pred = normalize_naked(parsed, bid)
    else:
        with DB_LOCK:
            bill = coerce_extracted_bill(parsed if isinstance(parsed, dict) else {}, bid)
            res = audit_bill(bill)
        pred = {"bill_id": bid, "findings": res["findings"]}
        rec["extracted_bill"] = bill
        rec["llm_raw_extraction"] = parsed
    rec["findings"] = pred["findings"]
    return rec, pred


def grade_and_save(pred_dir, ids, name, out_path, extra=None):
    preds = {}
    for bid in ids:
        p = os.path.join(pred_dir, bid + ".json")
        if os.path.exists(p):
            preds[bid] = json.load(open(p))
    rep = grade(DATASET, preds, name, ids)
    s = summarize(rep)
    if extra:
        s.update(extra)
    rep["summary"] = s
    with open(out_path, "w") as f:
        json.dump(rep, f, indent=2)
    return rep, s


def raw_is_bad(path):
    try:
        r = json.load(open(path))
    except Exception:
        return True
    return bool(r.get("error")) or not r.get("parse_ok")


def run_combo(model, mode, ids, a):
    slug = MODELS.get(model, model.split("/")[-1])
    pred_dir = os.path.join(RESULTS, "predictions", "openrouter_%s_%s%s" % (slug, mode, a.tag))
    raw_dir = os.path.join(RESULTS, "openrouter_raw", "openrouter_%s_%s%s" % (slug, mode, a.tag))
    os.makedirs(pred_dir, exist_ok=True)
    os.makedirs(raw_dir, exist_ok=True)
    t_run = time.time()
    extra_cost = 0.0
    extra_calls = 0
    rounds_log = []
    for rnd in range(a.parse_retries + 1):
        todo = []
        for b in ids:
            p = os.path.join(raw_dir, b + ".json")
            if a.force and rnd == 0:
                todo.append(b)
            elif not os.path.exists(p) or (rnd > 0 and raw_is_bad(p)) or (rnd == 0 and raw_is_bad(p)):
                todo.append(b)
        if not todo:
            break
        log("=== %s %s | round %d | %d bills to call" % (model, mode, rnd, len(todo)))

        def work(bid):
            try:
                rec, pred = run_one(model, mode, bid, a.max_tokens)
            except Exception as e:  # never crash the whole run on one bill
                rec = {"bill_id": bid, "model": model, "mode": mode, "latency_seconds": 0.0, "retries": 0,
                       "retry_events": ["exception"], "error": "exception: " + repr(e)[:300], "parse_ok": False,
                       "findings": []}
                pred = {"bill_id": bid, "findings": []}
            return bid, rec, pred

        with ThreadPoolExecutor(max_workers=a.workers) as ex:
            for bid, rec, pred in ex.map(work, todo):
                if rnd > 0:
                    extra_calls += 1
                    extra_cost += (rec.get("usage") or {}).get("cost_usd") or 0.0
                prev = os.path.join(raw_dir, bid + ".json")
                if os.path.exists(prev) and raw_is_bad(prev) and (rec.get("error") or not rec.get("parse_ok")):
                    pass  # still bad, keep latest anyway
                with open(prev, "w") as f:
                    json.dump(rec, f, indent=2)
                if not (rec.get("error") and "402" in str(rec.get("error"))):
                    with open(os.path.join(pred_dir, bid + ".json"), "w") as f:
                        json.dump(pred, f, indent=2)
                c = (rec.get("usage") or {}).get("cost_usd") or 0.0
                log("  %s %s %s %.1fs cost=%s findings=%s %s" % (
                    model.split("/")[-1], bid, mode, rec["latency_seconds"], c,
                    [(f.get("trap_type"), f.get("line_numbers")) for f in rec.get("findings", [])],
                    ("ERR " + str(rec["error"])) if rec.get("error") else ("" if rec["parse_ok"] else "PARSE_FAIL")))
                rounds_log.append({"round": rnd, "bill_id": bid, "error": rec.get("error"), "parse_ok": rec.get("parse_ok")})
    recs = {}
    for bid in ids:
        p = os.path.join(raw_dir, bid + ".json")
        if os.path.exists(p):
            recs[bid] = json.load(open(p))
    costs = [(r.get("usage") or {}).get("cost_usd") or 0.0 for r in recs.values()]
    lats = [r["latency_seconds"] for r in recs.values() if not r.get("error")]
    stats = {
        "model": model, "mode": mode, "bills": len(ids),
        "prompt_tokens": sum((r.get("usage") or {}).get("prompt_tokens") or 0 for r in recs.values()),
        "completion_tokens": sum((r.get("usage") or {}).get("completion_tokens") or 0 for r in recs.values()),
        "reasoning_tokens": sum((r.get("usage") or {}).get("reasoning_tokens") or 0 for r in recs.values()),
        "cost_usd": round(sum(costs) + extra_cost, 6),
        "rerun_extra_cost_usd": round(extra_cost, 6),
        "rerun_extra_calls": extra_calls,
        "avg_latency_seconds": round(sum(lats) / len(lats), 2) if lats else None,
        "wall_seconds": round(time.time() - t_run, 1),
        "json_parse_errors": sum(1 for r in recs.values() if not r.get("parse_ok") and not r.get("error")),
        "api_errors": sum(1 for r in recs.values() if r.get("error")),
        "retries": sum(r.get("retries", 0) for r in recs.values()),
        "truncated": sum(1 for r in recs.values() if r.get("finish_reason") == "length"),
        "missing_predictions": [b for b in ids if not os.path.exists(os.path.join(pred_dir, b + ".json"))],
        "call_log": rounds_log,
    }
    name = "OpenRouter %s %s (PDF text)" % (model, mode)
    out = os.path.join(RESULTS, "eval_openrouter_%s_%s%s.json" % (slug, mode, a.tag))
    rep, s = grade_and_save(pred_dir, ids, name, out, stats)
    log("  -> %s %s F1 %.4f P %.4f R %.4f | cost $%.4f | avg %.1fs | parse errors %d | api errors %d" % (
        model, mode, s["f1"], s["precision"], s["recall"], stats["cost_usd"], stats["avg_latency_seconds"] or 0,
        stats["json_parse_errors"], stats["api_errors"]))
    return stats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default=",".join(MODELS))
    ap.add_argument("--modes", default="naked,harness")
    ap.add_argument("--subset", choices=["all", "photos"], default="all")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--workers", type=int, default=8, help="concurrent bills per model/mode run")
    ap.add_argument("--parallel-runs", type=int, default=1, help="concurrent model/mode runs")
    ap.add_argument("--max-tokens", type=int, default=16000)
    ap.add_argument("--parse-retries", type=int, default=2, help="extra rounds that re-call bills with API errors or JSON parse failures")
    ap.add_argument("--budget-usd", type=float, default=None, help="stop launching new runs once spend exceeds this")
    ap.add_argument("--tag", default="", help="suffix for output dirs, e.g. _pilot")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    ids = all_bill_ids() if a.subset == "all" else photo_bill_ids()
    if a.limit:
        ids = ids[: a.limit]
    combos = [(m.strip(), md.strip()) for m in a.models.split(",") if m.strip()
              for md in a.modes.split(",") if md.strip()]
    run_log = []
    if a.parallel_runs > 1 and a.budget_usd is None:
        with ThreadPoolExecutor(max_workers=a.parallel_runs) as ex:
            run_log = list(ex.map(lambda c: run_combo(c[0], c[1], ids, a), combos))
    else:
        spent = 0.0
        for m, md in combos:
            if a.budget_usd is not None and spent >= a.budget_usd:
                log("Budget reached, skipping", m, md)
                continue
            st = run_combo(m, md, ids, a)
            spent += st["cost_usd"]
            run_log.append(st)
    total = sum(s["cost_usd"] for s in run_log)
    log("Total cost across runs (including reruns): $%.4f" % total)
    with open(os.path.join(RESULTS, "openrouter_run_log%s.json" % a.tag), "w") as f:
        json.dump(run_log, f, indent=2)


if __name__ == "__main__":
    main()
