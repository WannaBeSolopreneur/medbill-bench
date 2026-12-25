#!/usr/bin/env python3
"""MedBill Bench v3 runner, based on scripts/run_v2_openrouter_eval.py. Same retries, logs and resume rules.

naked : the model gets the v3 rules and every patient document. No tools.
tools : same input plus lookup tools. --harness picks which ones:
          v3 (default)  the fixed tools, medbill_bench/v3/harness.py
          v2            the unpatched tools, medbill_bench/v2/harness.py, for a side by side comparison
        Tools runs are saved per harness: predictions/openrouter_<model>_tools_v3 and ..._tools_v2. Naked runs do not
        depend on the harness and are shared.

What differs from the v2 runner:
  * dataset_v3, v3 prompts and the v3 grader
  * frontier models plus phone-sized Gemma models
  * a model without tool support is skipped in tools mode with a message, or run naked with --no-tool-support naked
  * temperature is sent only to models that list it, and max_tokens is capped per model
  * small models: a tool call written as text is run, bad arguments get an error message back, and a reply that is not
    JSON gets one reminder. A tool that raises is logged as harness_exception (audit HB22) and the case goes on
  * --dry-run builds and prints every request and sends nothing. It does not need an API key

Usage:
  python3 scripts/run_v3_openrouter_eval.py --dry-run
  python3 scripts/run_v3_openrouter_eval.py --harness v2 --dry-run
  python3 scripts/run_v3_openrouter_eval.py --models anthropic/claude-opus-5.6 --modes naked,tools --workers 4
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

from medbill_bench.v3.prompts import build_messages  # noqa: E402
from medbill_bench.v2 import harness as v2_harness  # noqa: E402
from medbill_bench.v2.cms import CMSv2  # noqa: E402
from medbill_bench.v3 import harness as v3_harness  # noqa: E402
from medbill_bench.v3.cms import CMSv3  # noqa: E402
from medbill_bench.v3.grader import grade  # noqa: E402
from medbill_bench.local_llm import parse_json_loose  # noqa: E402

API = "https://openrouter.ai/api/v1/chat/completions"
DATASET = os.path.join(BASE, "dataset_v3")
OUT = os.path.join(BASE, "results", "v3")
# tools / temperature / max_out come from the OpenRouter model list saved in scratch_v3/openrouter_models.json
MODELS = {
    "anthropic/claude-opus-5.6": dict(slug="claude-opus-5.6", tools=True, temperature=False, max_out=128000),
    "openai/gpt-6.3-astra": dict(slug="gpt-6.3-astra", tools=True, temperature=False, max_out=128000),
    "google/gemini-4-argon": dict(slug="gemini-4-argon", tools=True, temperature=True, max_out=128000),
    "google/gemma-3-12b-it": dict(slug="gemma-3-12b-it", tools=True, temperature=True, max_out=16384),
    "google/gemma-3-4b-it": dict(slug="gemma-3-4b-it", tools=False, temperature=True, max_out=16384),
    "google/gemma-4-26b-a4b-it": dict(slug="gemma-4-26b-a4b-it", tools=True, temperature=True, max_out=128000),
    "mistralai/ministral-3b-2512": dict(slug="ministral-3b-2512", tools=True, temperature=True, max_out=32000),
}
DEFAULT_MODELS = [m for m in MODELS if m != "google/gemma-4-26b-a4b-it"]   # the last one is optional
HARNESSES = {"v2": dict(tools=v2_harness.V2Tools, cms=CMSv2, schemas=v2_harness.TOOL_SCHEMAS, addendum=""),
             "v3": dict(tools=v3_harness.V3Tools, cms=CMSv3, schemas=v3_harness.TOOL_SCHEMAS,
                        addendum="\nPass the date of service and the modifiers to ncci_ptp_lookup, and the CCN or city to hospital_lookup. There are also tools that add up units over lines, find a code "
                                 "from a description, check No Surprises Act rules, reconcile payments with the EOB and redo EOB cost sharing. You supply the facts from the documents.")}
H = dict(HARNESSES["v3"], name="v3")      # set once in main() from --harness


def tool_names():
    return {t["function"]["name"] for t in H["schemas"]}


def messages_for(cdir, mode):
    msgs = build_messages(cdir, mode)
    if mode == "tools":
        msgs[0]["content"] += H["addendum"]
    return msgs
REMINDER = "Reply again with ONLY the JSON object described in the instructions. No other text."


def request_body(model, messages, tools, max_tokens):
    cfg = MODELS[model]
    body = {"model": model, "messages": messages, "max_tokens": min(max_tokens, cfg["max_out"]), "usage": {"include": True}}
    if cfg["temperature"]:
        body["temperature"] = 0.0
    if tools:
        body["tools"] = tools
        body["tool_choice"] = "auto"
    return body


def text_tool_call(obj):
    """Small models sometimes write {"name": ..., "arguments"|"parameters": {...}} as plain text."""
    if isinstance(obj, list) and len(obj) == 1:
        obj = obj[0]
    if isinstance(obj, dict) and obj.get("name") in tool_names():
        args = obj.get("arguments", obj.get("parameters", {}))
        return obj["name"], args if isinstance(args, dict) else {}
    return None


def run_tool(tools, name, args):
    """V2Tools.call lets ValueError and AttributeError escape (V3Tools does not). Keep the case alive and leave a trace."""
    try:
        return tools.call(name, args)
    except Exception as e:
        res = dict(error="harness_exception: %s: %s" % (type(e).__name__, e))
        tools.calls.append(dict(tool=name, args=args, result=res))
        return res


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
        _tls.cms = H["cms"]()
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
                            "-H", "Content-Type: application/json",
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
    data = json.dumps(request_body(model, messages, tools, max_tokens)).encode()
    delay = 3.0
    last = None
    for attempt in range(retries + 1):
        if STOP.is_set():
            raise Stop402()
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
    msgs = messages_for(cdir, "tools" if mode == "tools" else "naked")
    tools = H["tools"](cms=thread_cms()) if mode == "tools" else None
    attempts = []   # every API response usage, across answer retries
    t0 = time.time()
    mt = max_tokens
    raw_last = None
    last_err = None
    for ans_try in range(answer_retries + 1):
        convo = list(msgs)
        truncated = reminded = False
        for step in range(max_steps):
            r = call(model, convo, H["schemas"] if tools else None, max_tokens=mt, timeout=timeout, retries=retries)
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
                    res = run_tool(tools, tc["function"]["name"], args)
                    convo.append({"role": "tool", "tool_call_id": tc.get("id"), "content": json.dumps(res, default=str)})
                continue
            content = m.get("content")
            if isinstance(content, list):
                content = "".join(p.get("text", "") for p in content if isinstance(p, dict))
            pred = parse_json_loose(content) if content else None
            typed = text_tool_call(pred) if tools else None
            if typed:
                convo += [{"role": "assistant", "content": content},
                          {"role": "user", "content": "Tool result for %s: %s" % (typed[0], json.dumps(run_tool(tools, *typed), default=str))}]
                continue
            if isinstance(pred, list) and len(pred) == 1 and isinstance(pred[0], dict):
                pred = pred[0]
            if isinstance(pred, dict) and isinstance(pred.get("findings"), list):
                return pred, dict(usage=attempts, steps=step + 1, answer_retries=ans_try,
                                  tool_calls=len(tools.calls) if tools else 0,
                                  tool_log=tools.calls if tools else [],
                                  finish_reason=ch.get("finish_reason"), provider=r.get("provider"),
                                  latency_seconds=round(time.time() - t0, 2), raw=content, error=None)
            truncated = ch.get("finish_reason") == "length"
            if content and not truncated and not reminded:
                reminded = True
                convo += [{"role": "assistant", "content": content}, {"role": "user", "content": REMINDER}]
                continue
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
                      raw=raw_last)


def run_name(mode):
    return "tools_" + H["name"] if mode == "tools" else mode


def cost_of(usage_list):
    return sum((u or {}).get("cost") or 0.0 for u in usage_list or [])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default=",".join(DEFAULT_MODELS))
    ap.add_argument("--modes", default="naked,tools")
    ap.add_argument("--harness", choices=sorted(HARNESSES), default="v3", help="which lookup tools the tools mode offers")
    ap.add_argument("--runs", default=None, help="comma list of model:mode pairs, overrides --models/--modes")
    ap.add_argument("--cases", default=None, help="comma list of case ids (default all 30)")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--passes", type=int, default=3, help="extra passes over failed cases")
    ap.add_argument("--max-tokens", type=int, default=32000)
    ap.add_argument("--no-grade", action="store_true")
    ap.add_argument("--timeout", type=int, default=1200, help="per-request HTTP timeout seconds")
    ap.add_argument("--retries", type=int, default=6, help="retries per request")
    ap.add_argument("--no-tool-support", choices=["skip", "naked"], default="skip", help="what tools mode does for a model without tool support")
    ap.add_argument("--dry-run", action="store_true", help="build and print the requests, send nothing")
    ap.add_argument("--full", action="store_true", help="with --dry-run, print full request bodies")
    a = ap.parse_args()
    H.update(HARNESSES[a.harness], name=a.harness)
    cdirs = sorted(glob.glob(os.path.join(DATASET, "cases", "MBB3-*")))
    if a.cases:
        keep = set(a.cases.split(","))
        cdirs = [c for c in cdirs if os.path.basename(c) in keep]
    if a.runs:
        runs = [tuple(x.split(":")) for x in a.runs.split(",")]
    else:
        runs = [(m, md) for m in a.models.split(",") for md in a.modes.split(",")]
    planned = []
    for m, md in runs:
        md = "tools" if md == "harness" else md
        if m not in MODELS or md not in ("naked", "tools"):
            ap.error("unknown run %s:%s. Known models: %s" % (m, md, ", ".join(MODELS)))
        if md == "tools" and not MODELS[m]["tools"]:
            if a.no_tool_support == "skip":
                print("SKIP %s tools: this model does not list tool support on OpenRouter. Use --no-tool-support naked to run it naked instead." % m)
                continue
            print("FALLBACK %s tools -> naked: this model does not list tool support on OpenRouter." % m)
            md = "naked"
        if (m, md) not in planned:
            planned.append((m, md))
    runs = planned
    if a.dry_run:
        n = 0
        for model, mode in runs:
            total = 0
            for c in cdirs:
                body = request_body(model, messages_for(c, mode), H["schemas"] if mode == "tools" else None, a.max_tokens)
                size = len(json.dumps(body))
                total += size
                n += 1
                if a.full:
                    print(json.dumps(body, indent=1))
                elif c == cdirs[0]:
                    print(json.dumps(dict(body, messages=[dict(role=x["role"], content=x["content"][:110] + "... (%d chars)" % len(x["content"])) for x in body["messages"]],
                                          **({"tools": sorted(tool_names())} if "tools" in body else {}))))
            print("DRY RUN %s %s: %d first requests, %d characters in total" % (model, run_name(mode), len(cdirs), total))
        print("DRY RUN done: %d requests built, 0 sent." % n)
        return
    if not os.environ.get("OPENROUTERKEY"):
        raise SystemExit("OPENROUTERKEY is not set")

    jobs = []
    dirs = {}
    for model, mode in runs:
        slug = MODELS[model]["slug"]
        key = (slug, run_name(mode))
        pdir = os.path.join(OUT, "predictions", "openrouter_%s_%s" % key)
        ldir = os.path.join(OUT, "logs", "openrouter_%s_%s" % key)
        os.makedirs(pdir, exist_ok=True)
        os.makedirs(ldir, exist_ok=True)
        dirs[key] = (pdir, ldir)
        for c in cdirs:
            jobs.append((model, mode, c))
    # interleave runs so slow runs start early and share the pool
    jobs.sort(key=lambda j: os.path.basename(j[2]))

    def work(job):
        model, mode, cdir = job
        slug = MODELS[model]["slug"]
        pdir, ldir = dirs[(slug, run_name(mode))]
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
            atomic_dump(rep, os.path.join(OUT, "eval_v3_openrouter_%s_%s.json" % (slug, mode)))
            log(slug, mode, "micro F1", rep["micro"]["f1"], "macro F1", rep["macro"].get("f1"),
                "exact", rep["exact_case_match_rate"], "clean FP", rep["clean_control_false_positive_rate"],
                "HN resist", rep["hard_negative_resistance_rate"], "missing", rep["missing_or_invalid_predictions"])


if __name__ == "__main__":
    main()
