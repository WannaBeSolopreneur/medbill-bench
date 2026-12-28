#!/usr/bin/env python3
"""FairBill Bench v4 runner, based on scripts/run_v3_openrouter_eval.py. Same retries, logs and resume rules.

The model gets only the open patient prompt from medbill_bench/v4/prompt.py: the system text, the patient's note, today's
date and the numbered lines of the case documents. It never gets the answer key (dataset_v4/answers), the facts
(dataset_v4/facts) or the case title. There are no tools in v4, so every run is from memory.

  --set public (default)  all 100 public cases, FB4-001 to FB4-100
  --set lite              the 30 public cases in dataset_v4/lite.json

Any OpenRouter model id is accepted. Temperature 0 is sent only to models known to accept it, and max_tokens is capped for
known models. Answers are saved as results/v4/predictions/openrouter_<model>/FB4-xxx.json and graded with the v4 grader.
A case that already has a saved answer is skipped, so a stopped run can be resumed by running the same command again.
--dry-run builds and prints every request and sends nothing. It does not need an API key.

Usage:
  python3 scripts/run_v4_openrouter_eval.py --dry-run
  python3 scripts/run_v4_openrouter_eval.py --set lite --models google/gemma-3-12b-it --dry-run
  python3 scripts/run_v4_openrouter_eval.py --set lite --models anthropic/claude-opus-5.6 --workers 4
  python3 -m medbill_bench.v4.grader results/v4/predictions/openrouter_claude-opus-5.6
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

from medbill_bench.v4.prompt import build_prompt  # noqa: E402
from medbill_bench.v4.grader import grade, load_dataset, parse_reply, subset  # noqa: E402

API = "https://openrouter.ai/api/v1/chat/completions"
DATASET = os.path.join(BASE, "dataset_v4")
LITE = os.path.join(DATASET, "lite.json")
OUT = os.path.join(BASE, "results", "v4")
REMINDER = "Reply again with ONLY the JSON object described in the instructions. No other text."
# temperature / max_out for models used before. Any other model id gets no temperature and the --max-tokens value.
KNOWN = {
    "anthropic/claude-opus-5.6": dict(temperature=False, max_out=128000),
    "openai/gpt-6.3-astra": dict(temperature=False, max_out=128000),
    "google/gemini-4-argon": dict(temperature=True, max_out=128000),
    "google/gemma-3-12b-it": dict(temperature=True, max_out=16384),
    "google/gemma-3-4b-it": dict(temperature=True, max_out=16384),
    "google/gemma-4-26b-a4b-it": dict(temperature=True, max_out=128000),
    "mistralai/ministral-3b-2512": dict(temperature=True, max_out=32000),
}
DEFAULT_MODELS = ["google/gemma-3-12b-it"]
MODEL_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._\-]*(/[A-Za-z0-9._:\-]+)+$")

STOP = threading.Event()   # set on HTTP 402
PRINT_LOCK = threading.Lock()


def slug_of(model):
    return re.sub(r"[^A-Za-z0-9._\-]+", "_", model.split("/", 1)[-1])


def messages_for(cid):
    system, user = build_prompt(os.path.join(DATASET, "cases", cid))
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def request_body(model, messages, max_tokens):
    cfg = KNOWN.get(model, dict(temperature=False, max_out=max_tokens))
    body = {"model": model, "messages": messages, "max_tokens": min(max_tokens, cfg["max_out"]), "usage": {"include": True}}
    if cfg["temperature"]:
        body["temperature"] = 0.0
    return body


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
        with open(path) as fh:
            d = json.load(fh)
        return isinstance(d, dict) and isinstance(d.get("findings"), list)
    except Exception:
        return False


def credits_remaining():
    try:
        req = urllib.request.Request("https://openrouter.ai/api/v1/credits",
                                     headers={"Authorization": "Bearer " + os.environ["OPENROUTERKEY"]})
        with urllib.request.urlopen(req, timeout=30) as resp:
            d = json.load(resp)["data"]
        return float(d["total_credits"]) - float(d["total_usage"])
    except Exception:
        return None


def _post_curl(data, timeout):
    """POST via curl so --max-time is a hard wall-clock limit, as in the v3 runner.
    The key is passed on curl's stdin config, never on the command line."""
    key = os.environ["OPENROUTERKEY"]
    with tempfile.NamedTemporaryFile(suffix=".json") as bf:
        bf.write(data)
        bf.flush()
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


# The one place a request leaves the machine. Tests replace it with a mock.
TRANSPORT = _post_curl


class Stop402(Exception):
    pass


def call(model, messages, max_tokens=32000, retries=6, timeout=1200):
    data = json.dumps(request_body(model, messages, max_tokens)).encode()
    delay = 3.0
    last = None
    for attempt in range(retries + 1):
        if STOP.is_set():
            raise Stop402()
        try:
            r = TRANSPORT(data, timeout)
            if r.get("choices"):
                ch = r["choices"][0]
                if ch.get("finish_reason") == "error" or (ch.get("message") or {}).get("error"):
                    last = {"error": "provider_error_in_200", "usage": r.get("usage")}
                    if attempt < retries:
                        time.sleep(delay)
                        delay = min(delay * 2, 60)
                        continue
                    return last
                return r
            err = r.get("error") or {}
            code = err.get("code") if isinstance(err, dict) else None
            last = {"error": "no_choices: %s" % json.dumps(err)[:200], "usage": r.get("usage")}
            if code == 402:
                STOP.set()
                raise Stop402()
            if attempt < retries:
                time.sleep(delay)
                delay = min(delay * 2, 60)
                continue
            return last
        except urllib.error.HTTPError as e:
            try:
                detail = e.read().decode("utf-8", "replace")[:200]
            except Exception:
                detail = ""
            last = {"error": "HTTP %d %s" % (e.code, detail)}
            if e.code == 402:
                rem = credits_remaining()
                log("HTTP 402 on", model, "attempt", attempt + 1, "balance remaining", rem, detail[:160])
                if rem is not None and rem < 0.50:
                    STOP.set()
                    raise Stop402()
                if attempt < retries:
                    time.sleep(delay * 2)
                    delay = min(delay * 2, 60)
                    continue
                return last
            if (e.code in (408, 409, 429) or e.code >= 500) and attempt < retries:
                time.sleep(delay)
                delay = min(delay * 2, 60)
                continue
            return last
        except Stop402:
            raise
        except Exception as e:  # network errors, timeouts, truncated HTTP bodies
            last = {"error": repr(e)[:200]}
            if attempt < retries:
                time.sleep(delay)
                delay = min(delay * 2, 60)
                continue
            return last
    return last or {"error": "unknown"}


def run_case(model, cid, max_tokens=32000, answer_retries=2, timeout=1200, retries=6):
    msgs = messages_for(cid)
    attempts = []
    t0 = time.time()
    mt = max_tokens
    raw_last = None
    last_err = None
    for ans_try in range(answer_retries + 1):
        convo = list(msgs)
        truncated = reminded = False
        r = None
        for _ in range(2):   # the answer, plus one reminder if the reply is not the JSON object
            r = call(model, convo, max_tokens=mt, timeout=timeout, retries=retries)
            if not r.get("choices"):
                last_err = r.get("error")
                if r.get("usage"):
                    attempts.append(r["usage"])
                break
            attempts.append(r.get("usage") or {})
            ch = r["choices"][0]
            m = ch.get("message") or {}
            content = m.get("content")
            if isinstance(content, list):
                content = "".join(p.get("text", "") for p in content if isinstance(p, dict))
            pred = parse_reply(content) if content else None
            if isinstance(pred, dict) and isinstance(pred.get("findings"), list):
                return pred, dict(usage=attempts, answer_retries=ans_try, finish_reason=ch.get("finish_reason"),
                                  provider=r.get("provider"), latency_seconds=round(time.time() - t0, 2), raw=content, error=None)
            truncated = ch.get("finish_reason") == "length"
            if content and not truncated and not reminded:
                reminded = True
                convo += [{"role": "assistant", "content": content}, {"role": "user", "content": REMINDER}]
                continue
            last_err = "truncated" if truncated else "unparseable_final_answer"
            raw_last = content
            break
        if truncated:
            mt = min(mt * 2, 96000)
        if STOP.is_set():
            break
    return None, dict(error=last_err, usage=attempts, answer_retries=answer_retries,
                      latency_seconds=round(time.time() - t0, 2), raw=raw_last)


def cost_of(usage_list):
    return sum((u or {}).get("cost") or 0.0 for u in usage_list or [])


def case_ids(which, cases=None):
    public = sorted(d for d in os.listdir(os.path.join(DATASET, "cases")) if d.startswith("FB4-"))
    if which == "lite":
        with open(LITE) as fh:
            ids = json.load(fh)["cases"]
        missing = [c for c in ids if c not in public]
        if missing:
            raise SystemExit("lite.json names cases that are not public: %s" % missing)
    else:
        ids = public
    if cases:
        keep = [c.strip() for c in cases.split(",") if c.strip()]
        unknown = [c for c in keep if c not in ids]
        if unknown:
            raise SystemExit("not in the %s set: %s" % (which, ", ".join(unknown)))
        ids = [c for c in ids if c in keep]
    return ids


def main(argv=None):
    ap = argparse.ArgumentParser(description="Run OpenRouter models on FairBill Bench v4, from memory.")
    ap.add_argument("--models", default=",".join(DEFAULT_MODELS), help="comma list of OpenRouter model ids")
    ap.add_argument("--set", dest="which", choices=["public", "lite"], default="public", help="all 100 public cases or the 30-case lite subset")
    ap.add_argument("--cases", default=None, help="comma list of case ids inside the chosen set")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--passes", type=int, default=3, help="extra passes over failed cases")
    ap.add_argument("--max-tokens", type=int, default=32000)
    ap.add_argument("--no-grade", action="store_true")
    ap.add_argument("--out", default=OUT, help="results folder. Use another one, such as results/v4_1, to keep the published answers in results/v4")
    ap.add_argument("--timeout", type=int, default=1200, help="per-request HTTP timeout seconds")
    ap.add_argument("--retries", type=int, default=6, help="retries per request")
    ap.add_argument("--dry-run", action="store_true", help="build and print the requests, send nothing")
    ap.add_argument("--full", action="store_true", help="with --dry-run, print full request bodies")
    a = ap.parse_args(argv)

    models = []
    for m in [x.strip() for x in a.models.split(",") if x.strip()]:
        if not MODEL_ID.match(m):
            ap.error("not an OpenRouter model id: %s (expected provider/model)" % m)
        if m not in models:
            models.append(m)
    ids = case_ids(a.which, a.cases)

    if a.dry_run:
        n = 0
        for model in models:
            total = 0
            for cid in ids:
                body = request_body(model, messages_for(cid), a.max_tokens)
                total += len(json.dumps(body))
                n += 1
                if a.full:
                    print(json.dumps(dict(case_id=cid, body=body), indent=1))
                elif cid == ids[0]:
                    print(json.dumps(dict(body, messages=[dict(role=x["role"], content=x["content"][:110] + "... (%d chars)" % len(x["content"])) for x in body["messages"]])))
            print("DRY RUN %s %s: %d first requests, %d characters in total" % (model, a.which, len(ids), total))
        print("DRY RUN done: %d requests built, 0 sent." % n)
        return 0
    if not os.environ.get("OPENROUTERKEY"):
        raise SystemExit("OPENROUTERKEY is not set")

    dirs = {}
    jobs = []
    for model in models:
        slug = slug_of(model)
        pdir = os.path.join(a.out, "predictions", "openrouter_%s" % slug)
        ldir = os.path.join(a.out, "logs", "openrouter_%s" % slug)
        os.makedirs(pdir, exist_ok=True)
        os.makedirs(ldir, exist_ok=True)
        dirs[model] = (pdir, ldir)
        jobs += [(model, cid) for cid in ids]
    jobs.sort(key=lambda j: j[1])

    def work(job):
        model, cid = job
        pdir, ldir = dirs[model]
        ppath = os.path.join(pdir, cid + ".json")
        if valid_pred_file(ppath):
            return (model, cid, "skip")
        if STOP.is_set():
            return (model, cid, "stopped_402")
        try:
            pred, meta = run_case(model, cid, max_tokens=a.max_tokens, timeout=a.timeout, retries=a.retries)
        except Stop402:
            return (model, cid, "stopped_402")
        except Exception as e:
            pred, meta = None, dict(error="exception: %r" % (e,))
        lpath = os.path.join(ldir, cid + ".json")
        prev = []
        if os.path.exists(lpath):
            try:
                with open(lpath) as fh:
                    old = json.load(fh)
                prev = old.get("previous_attempts", []) + [dict(error=old.get("error"), usage=old.get("usage"))]
            except Exception:
                prev = []
        meta["previous_attempts"] = prev
        atomic_dump(meta, lpath)
        ok = isinstance(pred, dict)
        if ok:
            pred["case_id"] = cid
            atomic_dump(pred, ppath)
        log(slug_of(model), cid, "ok" if ok else "FAILED %s" % meta.get("error"),
            "%.0fs" % (meta.get("latency_seconds") or 0), "$%.4f" % cost_of(meta.get("usage")))
        return (model, cid, "ok" if ok else "failed")

    pending = jobs
    for p in range(a.passes + 1):
        if not pending or STOP.is_set():
            break
        log("pass", p + 1, "jobs", len(pending), "workers", a.workers)
        with ThreadPoolExecutor(max(1, a.workers)) as ex:
            res = list(ex.map(work, pending))
        skipped = sum(r[2] == "skip" for r in res)
        if skipped:
            log("already saved, skipped:", skipped)
        pending = [(r[0], r[1]) for r in res if r[2] == "failed"]
        if pending:
            log("failed cases to retry:", pending)
    if STOP.is_set():
        log("STOPPED: HTTP 402 out of credits")

    if not a.no_grade:
        data = load_dataset(DATASET)
        if a.which == "lite":
            data = subset(data, LITE)
        for model in models:
            pdir, _ = dirs[model]
            answers = {}
            for cid in data:
                answers[cid] = None
                p = os.path.join(pdir, cid + ".json")
                if os.path.exists(p):
                    with open(p, encoding="utf-8") as fh:
                        answers[cid] = parse_reply(fh.read())
            rep = grade(answers, data)
            name = "eval_v4_openrouter_%s%s.json" % (slug_of(model), "_lite" if a.which == "lite" else "")
            atomic_dump(rep, os.path.join(a.out, name))
            log(model, a.which, "fully right %d/%d" % (rep["cases_fully_right"], rep["units"]), "false alarms", rep["false_alarms"],
                "certain dollars saved %.2f of %.2f" % (rep["money"]["certain"]["saved"], rep["money"]["certain"]["potential"]),
                "original metric %d/%d" % (rep["pairs_solved"], rep["pairs"]),
                "problems %d/%d" % (rep["problems_caught"], rep["problems"]),
                "false alarms on clean cases", rep["false_alarms_on_clean_cases"],
                "right balance %d/%d" % (rep["right_balance"], rep["balance_cases"]),
                "unreadable", rep["invalid_answers"], "->", os.path.relpath(os.path.join(a.out, name), BASE))
    return 0


if __name__ == "__main__":
    sys.exit(main())
