#!/usr/bin/env python3
"""MedBill Bench v2 runner: frontier models via OpenRouter, naked vs tool-assisted (agentic).

naked   : model gets the v2 rules + every patient document (pdftotext text + patient_context.txt). No tools.
tools   : same input, plus the v2 grounding toolset (medbill_bench/v2/harness.py) through OpenAI-style
          function calling. The tools only look things up; the model must read and reconcile the documents.
          (--modes harness is accepted as an alias of tools.)

Leakage rule: only files listed in each case manifest's model_inputs are sent. ground_truth.json and
dataset_v2/structured/ are opened only by the grader after predictions are written.
The API key is read from OPENROUTERKEY and is never printed or written.

Hardening (MB-9):
  * one SQLite connection per worker thread (thread-local CMSv2), so no connection is shared across threads
  * every prediction and log is written atomically (temp file + os.replace) as soon as the case finishes
  * resume-safe: a saved prediction is reused only if it is valid JSON with a findings list
  * retries with backoff for 429/5xx/network errors, provider errors inside 200 responses, and truncated or
    unparseable final answers (max_tokens doubled on truncation); failed cases are retried in extra passes
  * HTTP 402 (out of credits) stops launching new cases immediately
  * every attempt (including failed or unparseable ones) is logged with its cost
  * --runs lets several model/mode runs share one worker pool

Usage:
  python scripts/run_v2_openrouter_eval.py --runs anthropic/claude-opus-5.6:naked,x-ai/grok-4.7:tools --workers 10
  python scripts/run_v2_openrouter_eval.py --models anthropic/claude-opus-5.6 --modes naked,tools --workers 4
  python scripts/run_v2_openrouter_eval.py --dry-run
"""
import argparse
import glob
import json
import os
import sqlite3
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
_orig_connect = sqlite3.connect
sqlite3.connect = lambda *a, **k: _orig_connect(*a, **dict(k, check_same_thread=False))

from medbill_bench.v2.prompts import build_messages  # noqa: E402
from medbill_bench.v2.harness import V2Tools, TOOL_SCHEMAS  # noqa: E402
from medbill_bench.v2.cms import CMSv2  # noqa: E402
from medbill_bench.v2.grader import grade  # noqa: E402
from medbill_bench.local_llm import parse_json_loose  # noqa: E402

API = "https://openrouter.ai/api/v1/chat/completions"
DATASET = os.path.join(BASE, "dataset_v2")
OUT = os.path.join(BASE, "results", "v2")
MODELS = {"anthropic/claude-opus-5.6": "claude-opus-5.6", "openai/gpt-6.3-astra": "gpt-6.3-astra",
          "google/gemini-4-argon": "gemini-4-argon", "x-ai/grok-4.7": "grok-4.7"}

_tls = threading.local()
STOP = threading.Event()   # set on HTTP 402
PRINT_LOCK = threading.Lock()


def credits_remaining():
    try:
        req = urllib.request.Request("https://openrouter.ai/api/v1/credits",
                                     headers={"Authorization": "Bearer " + os.environ["OPENROUTERKEY"]})
        with urllib.request.urlopen(req, timeout=30) as resp:
            d = json.load(resp)["data"]
        return float(d["total_credits"]) - float(d["total_usage"])
    except Exception:
        return None


def thread_cms():
    if not hasattr(_tls, "cms"):
        _tls.cms = CMSv2()
    return _tls.cms


def log(*a):
    with PRINT_LOCK:
        print(time.strftime("%H:%M:%S"), *a, flush=True)


def atomic_dump(obj, path):
    tmp = "%s.tmp.%d.%d" % (path, os.getpid(), threading.get_ident())
    with open(tmp, "w") as fh:
        json.dump(obj, fh, indent=1, default=str)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)


def valid_pred_file(path):
    try:
        d = json.load(open(path))
        return isinstance(d, dict) and isinstance(d.get("findings"), list)
    except Exception:
        return False

import subprocess


class _HTTPStatus(Exception):
    def __init__(self, code, body):
        super().__init__(code)
        self.code = code
        self.body = body


def _post_curl(data, timeout):
    """POST via curl so --max-time is a hard wall-clock limit. OpenRouter sends keepalive bytes while a
    reasoning model thinks, which resets urllib's inactivity timeout and let requests hang for 20+ minutes.
    The key is passed on curl's stdin config, never on the command line."""
    import tempfile
    key = os.environ["OPENROUTERKEY"]
    with tempfile.NamedTemporaryFile(suffix=".json") as bf:
        bf.write(data); bf.flush()
        cfg = 'header = "Authorization: Bearer %s"\n' % key
        p = subprocess.run(["curl", "-sS", "--max-time", str(timeout), "-X", "POST", API, "-K", "-",
                            "-H", "Content-Type: application/json", "-H", "X-Title: MedBill Bench v2",
                            "--data-binary", "@" + bf.name, "-w", "\n%{http_code}"],
                           input=cfg.encode(), capture_output=True, timeout=timeout + 30)
    if p.returncode != 0:
        raise TimeoutError("curl exit %d after max-time %ss: %s" % (p.returncode, timeout, p.stderr.decode("utf-8", "replace")[:120]))
    body, _, code = p.stdout.decode("utf-8", "replace").rpartition("\n")
    code = int(code or 0)
    if code >= 400:
        e = urllib.error.HTTPError(API, code, body[:200], {}, None)
        e.read = lambda *a, _b=body: _b.encode()
        raise e
    return json.loads(body)


class Stop402(Exception):
    pass


def call(model, messages, tools=None, max_tokens=32000, retries=6, timeout=1200):
    body = {"model": model, "messages": messages, "temperature": 0.0, "max_tokens": max_tokens, "usage": {"include": True}}
    if tools:
        body["tools"] = tools
        body["tool_choice"] = "auto"
    data = json.dumps(body).encode()
    delay = 3.0
    last = None
    for attempt in range(retries + 1):
        if STOP.is_set():
            raise Stop402()
        req = urllib.request.Request(API, data=data, headers={"Authorization": "Bearer " + os.environ["OPENROUTERKEY"],
                                                              "Content-Type": "application/json", "X-Title": "MedBill Bench v2"})
        try:
            r = _post_curl(data, timeout)
            if r.get("choices"):
                ch = r["choices"][0]
                if ch.get("finish_reason") == "error" or (ch.get("message") or {}).get("error"):
                    last = {"error": "provider_error_in_200", "usage": r.get("usage")}
                    if attempt < retries:
                        time.sleep(delay); delay = min(delay * 2, 60)
                        continue
                    return last
                return r
            err = r.get("error") or {}
            code = err.get("code") if isinstance(err, dict) else None
            last = {"error": "no_choices: %s" % json.dumps(err)[:200], "usage": r.get("usage")}
            if code == 402:
                STOP.set(); raise Stop402()
            if attempt < retries:
                time.sleep(delay); delay = min(delay * 2, 60)
                continue
            return last
        except urllib.error.HTTPError as e:
            try:
                detail = e.read().decode("utf-8", "replace")[:200]
            except Exception:
                detail = ""
            last = {"error": "HTTP %d %s" % (e.code, detail)}
            if e.code == 402:
                # OpenRouter can return a transient 402 under many concurrent in-flight requests even when
                # credits remain. Only stop for good if the account balance is actually exhausted.
                rem = credits_remaining()
                log("HTTP 402 on", model, "attempt", attempt + 1, "balance remaining", rem, detail[:160])
                if rem is not None and rem < 0.50:
                    STOP.set(); raise Stop402()
                if attempt < retries:
                    time.sleep(delay * 2); delay = min(delay * 2, 60)
                    continue
                return last
            if (e.code in (408, 409, 429) or e.code >= 500) and attempt < retries:
                time.sleep(delay); delay = min(delay * 2, 60)
                continue
            if e.code in (408, 409, 429) or e.code >= 500:
                return last
            return last
        except (Stop402,):
            raise
        except Exception as e:  # network errors, timeouts, truncated HTTP bodies
            last = {"error": repr(e)[:200]}
            if attempt < retries:
                time.sleep(delay); delay = min(delay * 2, 60)
                continue
            return last
    return last or {"error": "unknown"}


def run_case(model, mode, cdir, max_steps=40, max_tokens=32000, answer_retries=2, timeout=1200, retries=6):
    msgs = build_messages(cdir, "tools" if mode == "tools" else "naked")
    tools = V2Tools(cms=thread_cms()) if mode == "tools" else None
    attempts = []   # every API response usage, across answer retries
    t0 = time.time()
    mt = max_tokens
    last_err = None
    for ans_try in range(answer_retries + 1):
        convo = list(msgs)
        truncated = False
        for step in range(max_steps):
            r = call(model, convo, TOOL_SCHEMAS if tools else None, max_tokens=mt, timeout=timeout, retries=retries)
            if not r.get("choices"):
                last_err = r.get("error")
                if r.get("usage"):
                    attempts.append(r["usage"])
                break
            attempts.append(r.get("usage") or {})
            ch = r["choices"][0]
            m = ch.get("message") or {}
            tcs = m.get("tool_calls") or []
            if tools and tcs and ch.get("finish_reason") != "length":
                am = {"role": "assistant", "content": m.get("content") or "", "tool_calls": tcs}
                for k in ("reasoning", "reasoning_details"):
                    if m.get(k) is not None:
                        am[k] = m[k]
                convo.append(am)
                for tc in tcs:
                    try:
                        args = json.loads(tc["function"].get("arguments") or "{}")
                        if not isinstance(args, dict):
                            args = {}
                    except Exception:
                        args = {}
                    res = tools.call(tc["function"]["name"], args)
                    convo.append({"role": "tool", "tool_call_id": tc.get("id"), "content": json.dumps(res, default=str)})
                continue
            content = m.get("content")
            if isinstance(content, list):
                content = "".join(p.get("text", "") for p in content if isinstance(p, dict))
            pred = parse_json_loose(content) if content else None
            if isinstance(pred, list) and len(pred) == 1 and isinstance(pred[0], dict):
                pred = pred[0]
            if isinstance(pred, dict) and isinstance(pred.get("findings"), list):
                return pred, dict(usage=attempts, steps=step + 1, answer_retries=ans_try,
                                  tool_calls=len(tools.calls) if tools else 0,
                                  tool_log=tools.calls if tools else [],
                                  finish_reason=ch.get("finish_reason"), provider=r.get("provider"),
                                  latency_seconds=round(time.time() - t0, 2), raw=content, error=None)
            truncated = ch.get("finish_reason") == "length"
            last_err = "truncated" if truncated else "unparseable_final_answer"
            raw_last = content
            break
        else:
            last_err = "max_steps"
        if truncated:
            mt = min(mt * 2, 96000)
        if STOP.is_set():
            break
    return None, dict(error=last_err, usage=attempts, answer_retries=answer_retries,
                      tool_calls=len(tools.calls) if tools else 0, latency_seconds=round(time.time() - t0, 2),
                      raw=locals().get("raw_last"))


def cost_of(usage_list):
    return sum((u or {}).get("cost") or 0.0 for u in usage_list or [])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default=",".join(MODELS))
    ap.add_argument("--modes", default="naked,tools")
    ap.add_argument("--runs", default=None, help="comma list of model:mode pairs, overrides --models/--modes")
    ap.add_argument("--cases", default=None, help="comma list of case ids (default all 40)")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--passes", type=int, default=3, help="extra passes over failed cases")
    ap.add_argument("--max-tokens", type=int, default=32000)
    ap.add_argument("--no-grade", action="store_true")
    ap.add_argument("--timeout", type=int, default=1200, help="per-request HTTP timeout seconds")
    ap.add_argument("--retries", type=int, default=6, help="retries per request")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    cdirs = sorted(glob.glob(os.path.join(DATASET, "cases", "MBB2-*")))
    if a.cases:
        keep = set(a.cases.split(","))
        cdirs = [c for c in cdirs if os.path.basename(c) in keep]
    if a.dry_run:
        msgs = build_messages(cdirs[0], "tools")
        t = V2Tools(cms=thread_cms())
        print("system chars", len(msgs[0]["content"]), "user chars", len(msgs[1]["content"]))
        print(json.dumps(t.call("ncci_ptp_lookup", {"code_a": "80053", "code_b": "80048", "claim_type": "hospital"}))[:300])
        print(json.dumps(t.call("fpl_calculator", {"household_size": 3, "annual_income": 67500})))
        return
    if a.runs:
        runs = [tuple(x.split(":")) for x in a.runs.split(",")]
    else:
        runs = [(m, md) for m in a.models.split(",") for md in a.modes.split(",")]
    runs = [(m, "tools" if md == "harness" else md) for m, md in runs]

    jobs = []
    dirs = {}
    for model, mode in runs:
        slug = MODELS.get(model, model.split("/")[-1])
        key = (slug, mode)
        pdir = os.path.join(OUT, "predictions", "openrouter_%s_%s" % key)
        ldir = os.path.join(OUT, "logs", "openrouter_%s_%s" % key)
        os.makedirs(pdir, exist_ok=True)
        os.makedirs(ldir, exist_ok=True)
        dirs[key] = (pdir, ldir)
        for c in cdirs:
            jobs.append((model, mode, c))
    # interleave runs so slow runs (grok naked) start early and share the pool
    jobs.sort(key=lambda j: os.path.basename(j[2]))

    def work(job):
        model, mode, cdir = job
        slug = MODELS.get(model, model.split("/")[-1])
        pdir, ldir = dirs[(slug, mode)]
        cid = os.path.basename(cdir)
        ppath = os.path.join(pdir, cid + ".json")
        if valid_pred_file(ppath):
            return (slug, mode, cid, "skip")
        if STOP.is_set():
            return (slug, mode, cid, "stopped_402")
        try:
            pred, meta = run_case(model, mode, cdir, max_tokens=a.max_tokens, timeout=a.timeout, retries=a.retries)
        except Stop402:
            return (slug, mode, cid, "stopped_402")
        except Exception as e:
            pred, meta = None, dict(error="exception: %r" % (e,)[:1])
        # keep cost history of earlier failed attempts for this case
        lpath = os.path.join(ldir, cid + ".json")
        prev = []
        if os.path.exists(lpath):
            try:
                old = json.load(open(lpath))
                prev = old.get("previous_attempts", []) + [dict(error=old.get("error"), usage=old.get("usage"))]
            except Exception:
                prev = []
        meta["previous_attempts"] = prev
        atomic_dump(meta, lpath)
        ok = isinstance(pred, dict)
        if ok:
            pred["case_id"] = cid
            if not isinstance(pred.get("findings"), list):
                pred["findings"] = []
            atomic_dump(pred, ppath)
        log(slug, mode, cid, "ok" if ok else "FAILED %s" % meta.get("error"),
            "%.0fs" % (meta.get("latency_seconds") or 0), "$%.4f" % cost_of(meta.get("usage")),
            "tools=%s" % meta.get("tool_calls"))
        return (slug, mode, cid, "ok" if ok else "failed")

    pending = jobs
    for p in range(a.passes + 1):
        if not pending or STOP.is_set():
            break
        log("pass", p + 1, "jobs", len(pending), "workers", a.workers)
        with ThreadPoolExecutor(a.workers) as ex:
            res = list(ex.map(work, pending))
        pending = [j for j, r in zip(pending, res) if r[3] == "failed"]
        if pending:
            log("failed cases to retry:", [(r[0], r[1], r[2]) for r in res if r[3] == "failed"])
    if STOP.is_set():
        log("STOPPED: HTTP 402 out of credits")

    if not a.no_grade:
        for (slug, mode), (pdir, ldir) in dirs.items():
            rep = grade(pdir, DATASET, strict=True)
            atomic_dump(rep, os.path.join(OUT, "eval_v2_openrouter_%s_%s.json" % (slug, mode)))
            log(slug, mode, "micro F1", rep["micro"]["f1"], "macro F1", rep["macro"].get("f1"),
                "exact", rep["exact_case_match_rate"], "clean FP", rep["clean_control_false_positive_rate"],
                "HN resist", rep["hard_negative_resistance_rate"], "missing", rep["missing_or_invalid_predictions"])


if __name__ == "__main__":
    main()
