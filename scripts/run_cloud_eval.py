#!/usr/bin/env python3
"""Cloud model evaluation runner for MedBill Bench (model agnostic).

Providers and env keys:
  openrouter  OPENROUTER_API_KEY   (OpenAI-compatible chat completions)
  openai      OPENAI_API_KEY
  xai         XAI_API_KEY          (OpenAI-compatible chat completions)
  anthropic   ANTHROPIC_API_KEY    (Messages API)

Modes:
  --mode naked    the model audits the raw bill text itself and returns findings JSON.
                  No CMS database is used.
  --mode harness  the model extracts structured bill JSON, the output is normalized and
                  validated, then medbill_bench.auditor audits it with cms_reference.db.

Inputs:
  --input pdf     text extracted from the PDF with pdftotext
  --input photo   text extracted from the phone photo with RapidOCR (local)
  --input image   the photo JPEG itself, sent as an image (needs a vision model)

Examples:
  python scripts/run_cloud_eval.py --provider openrouter --model openai/gpt-5 --mode naked --input pdf
  python scripts/run_cloud_eval.py --provider anthropic --model claude-sonnet-4-5 --mode harness --subset photos
  python scripts/run_cloud_eval.py --provider openai --model gpt-5 --mode naked --input image --dry-run

Uses only the Python standard library for HTTP. Nothing reads bills_json. ground_truth is
read only by the grader after all predictions are written.
"""
import argparse
import base64
import json
import os
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

from medbill_bench.eval_common import (RESULTS, all_bill_ids, photo_bill_ids, get_text, photo_path,  # noqa
                                       grade_run, summarize, print_summary, save_json)
from medbill_bench.local_llm import NAKED_SYSTEM, EXTRACT_SYSTEM, parse_json_loose, normalize_extracted_bill  # noqa

PROVIDERS = {
    "openrouter": {"key_env": "OPENROUTER_API_KEY", "url": "https://openrouter.ai/api/v1/chat/completions", "style": "openai"},
    "openai": {"key_env": "OPENAI_API_KEY", "url": "https://api.openai.com/v1/chat/completions", "style": "openai"},
    "xai": {"key_env": "XAI_API_KEY", "url": "https://api.x.ai/v1/chat/completions", "style": "openai"},
    "anthropic": {"key_env": "ANTHROPIC_API_KEY", "url": "https://api.anthropic.com/v1/messages", "style": "anthropic"},
}


def build_request(provider, model, system, user_text, image_b64, max_tokens, temperature):
    cfg = PROVIDERS[provider]
    key = os.environ.get(cfg["key_env"])
    if not key:
        raise SystemExit("Missing %s in the environment for provider %s" % (cfg["key_env"], provider))
    if cfg["style"] == "openai":
        if image_b64:
            content = [{"type": "text", "text": user_text},
                       {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + image_b64}}]
        else:
            content = user_text
        body = {"model": model, "temperature": temperature, "max_tokens": max_tokens,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": content}]}
        headers = {"Authorization": "Bearer " + key, "Content-Type": "application/json"}
    else:
        content = [{"type": "text", "text": user_text}]
        if image_b64:
            content.append({"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": image_b64}})
        body = {"model": model, "temperature": temperature, "max_tokens": max_tokens, "system": system,
                "messages": [{"role": "user", "content": content}]}
        headers = {"x-api-key": key, "anthropic-version": "2023-06-01", "Content-Type": "application/json"}
    return cfg["url"], headers, body


def call_model(provider, model, system, user_text, image_b64=None, max_tokens=4000, temperature=0.0, retries=4):
    url, headers, body = build_request(provider, model, system, user_text, image_b64, max_tokens, temperature)
    data = json.dumps(body).encode()
    last = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, data=data, headers=headers, method="POST")
            with urllib.request.urlopen(req, timeout=300) as r:
                resp = json.loads(r.read().decode())
            if PROVIDERS[provider]["style"] == "openai":
                txt = resp["choices"][0]["message"].get("content") or ""
                if isinstance(txt, list):
                    txt = "".join(p.get("text", "") for p in txt if isinstance(p, dict))
            else:
                txt = "".join(p.get("text", "") for p in resp.get("content", []) if p.get("type") == "text")
            return txt, resp.get("usage", {})
        except urllib.error.HTTPError as e:
            last = "HTTP %s: %s" % (e.code, e.read().decode(errors="replace")[:500])
            if e.code in (400, 401, 403, 404):
                break
        except (urllib.error.URLError, TimeoutError, KeyError, json.JSONDecodeError) as e:
            last = repr(e)
        time.sleep(2 ** attempt * 2)
    raise RuntimeError("model call failed: %s" % last)


def load_input(bid, input_kind):
    if input_kind == "pdf":
        txt, dt, meta = get_text(bid, "pdf")
        return txt, None, dt
    if input_kind == "photo":
        txt, dt, meta = get_text(bid, "photo")
        return txt, None, dt
    with open(photo_path(bid), "rb") as f:
        return "", base64.b64encode(f.read()).decode(), 0.0


def run_one(bid, a):
    t0 = time.time()
    text, image_b64, t_ex = load_input(bid, a.input)
    bill_part = ("Bill text:\n\n" + text.strip()) if text else "The bill is in the attached photo."
    if a.mode == "naked":
        system, user = NAKED_SYSTEM, bill_part + "\n\nAudit this bill. Return only JSON."
    else:
        system, user = EXTRACT_SYSTEM, bill_part + "\n\nExtract the bill as JSON. Return only JSON."
    if a.dry_run:
        return {"bill_id": bid, "dry_run": True, "system_prompt_chars": len(system), "user_prompt": user[:3000],
                "image_attached": bool(image_b64), "findings": []}
    txt, usage = call_model(a.provider, a.model, system, user, image_b64, a.max_tokens, a.temperature)
    parsed = parse_json_loose(txt)
    rec = {"bill_id": bid, "raw_output": txt, "usage": usage}
    if a.mode == "naked":
        if isinstance(parsed, dict) and isinstance(parsed.get("findings"), list):
            rec["findings"] = [f for f in parsed["findings"] if isinstance(f, dict)]
        elif isinstance(parsed, list):
            rec["findings"] = [f for f in parsed if isinstance(f, dict)]
        else:
            rec["findings"] = []
        rec["parse_ok"] = parsed is not None
    else:
        from medbill_bench.auditor import audit_bill
        from medbill_bench.parser import parse_bill_deterministic, extract_photo_text, extract_pdf_text
        raw_for_norm = text
        if not raw_for_norm:  # image input: OCR locally only to validate extracted fields
            raw_for_norm = extract_photo_text(photo_path(bid))
        if not isinstance(parsed, dict) or not parsed.get("line_items"):
            bill = parse_bill_deterministic(raw_for_norm, bid)
            rec["used_parser_fallback"] = True
        else:
            bill = normalize_extracted_bill(parsed, raw_for_norm, bid)
            rec["used_parser_fallback"] = False
        res = audit_bill(bill)
        rec["findings"] = res["findings"]
        rec["extracted_bill"] = bill
        rec["model_extraction"] = parsed
    rec["timing"] = {"extract_seconds": round(t_ex, 3), "total_seconds": round(time.time() - t0, 3)}
    return rec


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--provider", required=True, choices=sorted(PROVIDERS))
    ap.add_argument("--model", required=True)
    ap.add_argument("--mode", required=True, choices=["naked", "harness"])
    ap.add_argument("--input", default="pdf", choices=["pdf", "photo", "image"])
    ap.add_argument("--subset", default="all", help="'all' (50 bills), 'photos' (15 bills with phone photos) or comma separated ids")
    ap.add_argument("--out-dir", default=None)
    ap.add_argument("--concurrency", type=int, default=4)
    ap.add_argument("--max-tokens", type=int, default=4000)
    ap.add_argument("--temperature", type=float, default=0.0)
    ap.add_argument("--dry-run", action="store_true", help="build prompts and show the plan without calling the API")
    ap.add_argument("--limit", type=int)
    a = ap.parse_args()

    if a.subset == "all":
        ids = photo_bill_ids() if a.input in ("photo", "image") else all_bill_ids()
        if a.input in ("photo", "image"):
            pass
    elif a.subset == "photos":
        ids = photo_bill_ids()
    else:
        ids = [x.strip() for x in a.subset.split(",") if x.strip()]
    if a.input in ("photo", "image"):
        ids = [b for b in ids if os.path.exists(photo_path(b))]
    if a.limit:
        ids = ids[: a.limit]

    tag = "%s_%s_%s_%s" % (a.provider, a.model.replace("/", "-"), a.mode, a.input)
    out_dir = a.out_dir or os.path.join(RESULTS, "cloud", tag + ("_dryrun" if a.dry_run else ""))
    pred_dir = os.path.join(out_dir, "predictions")
    os.makedirs(pred_dir, exist_ok=True)

    if not a.dry_run and not os.environ.get(PROVIDERS[a.provider]["key_env"]):
        raise SystemExit("Missing %s in the environment. Set it or use --dry-run." % PROVIDERS[a.provider]["key_env"])

    def work(bid):
        p = os.path.join(pred_dir, bid + ".json")
        if os.path.exists(p) and not a.dry_run:
            return bid, json.load(open(p))
        try:
            rec = run_one(bid, a)
        except Exception as e:  # keep going, grade missing findings as empty
            rec = {"bill_id": bid, "findings": [], "error": str(e)}
        save_json(p, rec)
        return bid, rec

    preds = {}
    with ThreadPoolExecutor(max_workers=max(1, a.concurrency)) as ex:
        for bid, rec in ex.map(work, ids):
            preds[bid] = rec
            print(bid, "findings:", [(f.get("trap_type"), f.get("line_numbers")) for f in rec.get("findings", [])],
                  rec.get("error", ""), flush=True)

    if a.dry_run:
        print("Dry run complete. %d prompts written to %s. No API calls made." % (len(ids), pred_dir))
        return
    rep = grade_run(preds, ids, "cloud %s %s %s input=%s" % (a.provider, a.model, a.mode, a.input))
    s = summarize(rep)
    lat = [r["timing"]["total_seconds"] for r in preds.values() if "timing" in r]
    s["avg_seconds_per_bill"] = round(sum(lat) / len(lat), 2) if lat else None
    s["errors"] = sum(1 for r in preds.values() if r.get("error"))
    rep["summary"] = s
    rep["config"] = {"provider": a.provider, "model": a.model, "mode": a.mode, "input": a.input, "subset": a.subset,
                     "bill_ids": ids, "temperature": a.temperature}
    save_json(os.path.join(out_dir, "report.json"), rep)
    print_summary(tag, s)
    print("Report:", os.path.join(out_dir, "report.json"))


if __name__ == "__main__":
    main()
