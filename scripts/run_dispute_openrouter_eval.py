#!/usr/bin/env python3
"""OpenRouter runner for the dispute track. Two turns per scenario, with the fixed v3 tools.

Turn 1: the model sees the patient's papers and request, and writes the dispute and the coaching (or says the bill is right).
Turn 2: in the same conversation it gets the billing office's reply, and writes the rebuttal and the next step.
The reply is fixed text, so every model answers the same words.

Requests, retries, cost logs and the text-tool-call fallback come from scripts/run_v3_openrouter_eval.py.
--dry-run builds and prints the requests and sends nothing. It needs no API key. In a dry run turn 2 uses a stand-in for the model's first answer.

Usage:
  python3 scripts/run_dispute_openrouter_eval.py --dry-run
  python3 scripts/run_dispute_openrouter_eval.py --models anthropic/claude-opus-5.6 --modes tools --workers 4
"""
import argparse
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(HERE)
sys.path[:0] = [BASE, HERE]
import run_v3_openrouter_eval as R  # noqa: E402
from medbill_bench.dispute import prompts  # noqa: E402
from medbill_bench.dispute.grader import DATASET, cases, grade  # noqa: E402
from medbill_bench.v3.harness import TOOL_SCHEMAS, V3Tools  # noqa: E402

OUT = os.path.join(BASE, "results", "dispute")
MODELS = {
    "anthropic/claude-opus-5.6": dict(slug="claude-opus-5.6", tools=True, temperature=False, max_out=128000),
    "openai/gpt-6.3-astra": dict(slug="gpt-6.3-astra", tools=True, temperature=False, max_out=128000),
    "google/gemini-4-argon": dict(slug="gemini-4-argon", tools=True, temperature=True, max_out=128000),
    "google/gemma-3-12b-it": dict(slug="gemma-3-12b-it", tools=True, temperature=True, max_out=16384),
    "mistralai/ministral-3b-2512": dict(slug="ministral-3b-2512", tools=True, temperature=True, max_out=32000),
}
R.MODELS = MODELS        # request_body and call read the model settings from here
REMINDER = "Reply again with ONLY the JSON object described in the instructions. No other text."


def ask(model, convo, tools, a):
    """Run one turn to a JSON answer. Appends to convo. Returns (answer, error, usage list)."""
    usage, reminded, mt, err = [], False, a.max_tokens, "max_steps"
    for _ in range(a.max_steps):
        r = R.call(model, convo, TOOL_SCHEMAS if tools else None, max_tokens=mt, timeout=a.timeout, retries=a.retries)
        if r.get("usage"):
            usage.append(r["usage"])
        if not r.get("choices"):
            return None, r.get("error"), usage
        ch = r["choices"][0]
        m, cut = ch.get("message") or {}, ch.get("finish_reason") == "length"
        tcs = m.get("tool_calls") or []
        if tools and tcs and not cut:
            convo.append({"role": "assistant", "content": m.get("content") or "", "tool_calls": tcs, **{k: m[k] for k in ("reasoning", "reasoning_details") if m.get(k) is not None}})
            for tc in tcs:
                try:
                    args = json.loads(tc["function"].get("arguments") or "{}")
                except ValueError:
                    args = "not valid JSON"            # V3Tools answers with a clear error
                convo.append({"role": "tool", "tool_call_id": tc.get("id"), "content": json.dumps(tools.call(tc["function"]["name"], args), default=str)})
            continue
        text = m.get("content")
        if isinstance(text, list):
            text = "".join(p.get("text", "") for p in text if isinstance(p, dict))
        if cut:
            if mt >= 96000:
                return None, "truncated", usage
            mt = min(mt * 2, 96000)
            err = "truncated"
            continue
        ans = R.parse_json_loose(text) if text else None
        ans = ans[0] if isinstance(ans, list) and len(ans) == 1 else ans
        typed = R.text_tool_call(ans) if tools else None
        if typed:
            convo += [{"role": "assistant", "content": text}, {"role": "user", "content": "Tool result for %s: %s" % (typed[0], json.dumps(tools.call(*typed), default=str))}]
            continue
        if isinstance(ans, dict) and ans.get("decision"):
            convo.append({"role": "assistant", "content": text})
            return ans, None, usage
        if reminded or not text:
            return None, "no_usable_json", usage
        reminded = True
        convo += [{"role": "assistant", "content": text}, {"role": "user", "content": REMINDER}]
    return None, err, usage


def run_case(model, mode, cdir, a):
    man, reply = prompts.load(cdir)
    tools = V3Tools(cms=R.thread_cms()) if mode == "tools" else None
    t0, convo = time.time(), prompts.turn1(man, tools=bool(tools))
    one, err, usage = ask(model, convo, tools, a)
    two = None
    if one is not None:
        convo.append(prompts.turn2(man, reply))
        two, err, more = ask(model, convo, tools, a)
        usage += more
    pred = dict(case_id=man["scenario_id"], turn1=one, turn2=two) if one is not None and two is not None else None
    return pred, dict(error=err, usage=usage, tool_log=tools.calls if tools else [], latency_seconds=round(time.time() - t0, 2), partial=None if pred else dict(turn1=one, turn2=two), conversation=convo)


def dry_run(runs, dirs, a):
    n = 0
    for model, mode in runs:
        size = 0
        for c in dirs:
            man, reply = prompts.load(c)
            first = prompts.turn1(man, tools=mode == "tools")
            second = first + [dict(role="assistant", content='{"decision": "(the model\'s own first answer goes here)"}'), prompts.turn2(man, reply)]
            for msgs in (first, second):
                body = R.request_body(model, msgs, TOOL_SCHEMAS if mode == "tools" else None, a.max_tokens)
                size += len(json.dumps(body))
                n += 1
                if a.full:
                    print(json.dumps(body, indent=1))
                elif c == dirs[0] and msgs is second:
                    print(json.dumps(dict(body, messages=[dict(role=x["role"], content=x["content"][:90] + "... (%d chars)" % len(x["content"])) for x in msgs], **({"tools": sorted(t["function"]["name"] for t in TOOL_SCHEMAS)} if "tools" in body else {}))))
        print("DRY RUN %s %s: %d scenarios, 2 turns each, %d characters in total" % (model, mode, len(dirs), size))
    print("DRY RUN done: %d requests built, 0 sent." % n)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default=",".join(MODELS))
    ap.add_argument("--modes", default="tools", help="tools, naked, or both with a comma")
    ap.add_argument("--cases", default=None, help="comma list of scenario ids (default all 20)")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--passes", type=int, default=2, help="extra passes over failed scenarios")
    ap.add_argument("--max-tokens", type=int, default=16000)
    ap.add_argument("--max-steps", type=int, default=40)
    ap.add_argument("--timeout", type=int, default=1200)
    ap.add_argument("--retries", type=int, default=6)
    ap.add_argument("--dry-run", action="store_true", help="build and print the requests, send nothing")
    ap.add_argument("--full", action="store_true", help="with --dry-run, print full request bodies")
    a = ap.parse_args()
    dirs = [d for d in cases() if not a.cases or os.path.basename(d) in a.cases.split(",")]
    runs = [(m, md) for m in a.models.split(",") for md in a.modes.split(",")]
    for m, md in runs:
        if m not in MODELS or md not in ("tools", "naked"):
            ap.error("unknown run %s:%s. Known models: %s" % (m, md, ", ".join(MODELS)))
    if a.dry_run:
        return dry_run(runs, dirs, a)
    if not os.environ.get("OPENROUTERKEY"):
        raise SystemExit("OPENROUTERKEY is not set")
    place = lambda kind, m, md: os.path.join(OUT, kind, "openrouter_%s_%s" % (MODELS[m]["slug"], md))
    for m, md in runs:
        os.makedirs(place("predictions", m, md), exist_ok=True)
        os.makedirs(place("logs", m, md), exist_ok=True)

    def work(job):
        m, md, c = job
        name = os.path.basename(c) + ".json"
        path = os.path.join(place("predictions", m, md), name)
        if os.path.exists(path) or R.STOP.is_set():
            return True
        try:
            pred, meta = run_case(m, md, c, a)
        except R.Stop402:
            return True
        except Exception as e:
            pred, meta = None, dict(error="exception: %r" % (e,))
        log = os.path.join(place("logs", m, md), name)
        if os.path.exists(log):
            with open(log) as f:
                old = json.load(f)
            meta["previous_attempts"] = old.pop("previous_attempts", []) + [dict(error=old.get("error"), usage=old.get("usage"))]
        R.atomic_dump(meta, log)
        if pred:
            R.atomic_dump(pred, path)
        R.log(MODELS[m]["slug"], md, name[:-5], "ok" if pred else "FAILED %s" % meta["error"], "$%.4f" % R.cost_of(meta.get("usage")))
        return pred is not None

    todo = sorted(((m, md, c) for m, md in runs for c in dirs), key=lambda j: j[2])
    for _ in range(a.passes + 1):
        with ThreadPoolExecutor(a.workers) as ex:
            todo = [j for j, done in zip(todo, ex.map(work, todo)) if not done]
        if not todo or R.STOP.is_set():
            break
    for m, md in runs:
        rep = grade(place("predictions", m, md), DATASET, strict=True)
        R.atomic_dump(rep, os.path.join(OUT, "eval_dispute_openrouter_%s_%s.json" % (MODELS[m]["slug"], md)))
        R.log(MODELS[m]["slug"], md, "strict F1", rep["micro"]["f1"], "hallucinations", rep["hallucination_total"], "clean restraint", rep["clean_bill_restraint_rate"], "unanswered", len(rep["unanswered"]))


if __name__ == "__main__":
    main()
