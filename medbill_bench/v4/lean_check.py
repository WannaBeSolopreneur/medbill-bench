"""Checks the Lean proofs of the answer key: python -m medbill_bench.v4.lean_check [--private]

1. Generates the Lean files of the cases again and fails if a file on disk differs.
2. Runs a fresh lake build. Any warning is a failure.
3. Scans the source for unfinished proofs, axioms and compiler shortcuts.
4. Lists the axioms behind every theorem and fails on any that is not standard.
5. Replays the compiled proofs of every file through leanchecker.
Needs Lean through elan (the version is in lean/lean-toolchain). It uses no network once that version is installed.

--private checks the held-out cases the same way. It writes their Lean files first, into lean/FairBillPrivate/ which git
ignores, and prints no amounts. It stops if git would track them.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from .grader import key_findings
from .lean_export import BASE, LEAN, PAIR_CHECKS, Export, existing, generate, ignored, lean_id, write

STANDARD = {"propext", "Classical.choice", "Quot.sound"}
WORDS = ("sorry", "admit", "axiom", "native_decide")
BANNED = re.compile(r"\b(sorry|admit|axiom|native_decide|unsafe|opaque|partial|extern|implemented_by|csimp|ofReduceBool|trustCompiler|debug\.\w+|skipKernelTC)\b")
THEOREM = re.compile(r"^\s*(?:@\[[^\]]*\]\s*)?(?:private |protected )?(?:theorem|lemma)\s+(\S+)", re.M)
REPLAYS = int(os.environ.get("LEAN_REPLAYS", "4"))   # files replayed at once. Most files need up to 1.5 GB, but one replay was seen at about 7 GB, so set LEAN_REPLAYS=1 on a machine with 16 GB or less.


def run(*cmd, text=None):
    env = dict(os.environ, PATH=os.path.expanduser("~/.elan/bin") + os.pathsep + os.environ.get("PATH", ""))
    if not shutil.which(cmd[0], path=env["PATH"]):
        sys.exit("FAIL: %s is not installed. Install elan, then run again." % cmd[0])
    p = subprocess.run(cmd, cwd=LEAN, env=env, input=text, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    return p.returncode, p.stdout


def uncommented(s):
    """Lean source without comments and string contents. Line breaks stay."""
    out, i, depth = [], 0, 0
    while i < len(s):
        two = s[i:i + 2]
        if two == "/-":
            depth, i = depth + 1, i + 2
        elif depth and two == "-/":
            depth, i = depth - 1, i + 2
        elif depth:
            out.append("\n" if s[i] == "\n" else "")
            i += 1
        elif two == "--":
            i = s.find("\n", i) if "\n" in s[i:] else len(s)
        elif s[i] == '"':
            m = re.compile(r'"(?:\\.|[^"\\])*"').match(s, i)
            out.append('""')
            i = m.end()
        else:
            out.append(s[i])
            i += 1
    return "".join(out)


def read(path):
    with open(os.path.join(LEAN, path), encoding="utf-8", newline="") as f:
        return f.read()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--private", action="store_true", help="the held-out cases of dataset_v4_private")
    private = ap.parse_args().private
    x, bad = Export(private), []
    target = "FairBillPrivate" if private else "FairBill"

    def step(name, problems, note=""):
        bad.extend(problems)
        print("%-34s %s" % (name, "FAIL" if problems else "ok") + ("  " + note if note else ""), flush=True)
        for p in problems:
            print("   " + p)

    made = write(True) if private else generate()
    if private:
        step("Private files stay out of git", [] if ignored(made) else ["git would track them"], "%d files" % len(made))
    else:
        stale = [p for p, text in made.items() if not os.path.exists(os.path.join(LEAN, p)) or read(p) != text] + sorted(set(existing()) - set(made))
        step("Generated files match the dataset", ["lean/%s differs. Run %s and review the change." % (p, x.command) for p in stale], "%d files" % len(made))

    code, version = run("lean", "--version")
    pin = read("lean-toolchain").strip().split(":v")[1]
    step("Lean version", [] if code == 0 and "version %s," % pin in version else ["expected %s, got: %s" % (pin, version.strip())], version.strip())

    run("lake", "clean")
    code, log = run("lake", "build", target)
    warned = [y for y in log.splitlines() if re.search(r"warning|error|⚠|✖", y, re.I)]
    step("lake build, no warnings", warned + (["lake build exit code %d" % code] if code else []), "%d warnings. %s" % (sum("warning" in y.lower() for y in warned), log.strip().splitlines()[-1]))

    # the shared rules and general proofs, and the generated files of this dataset
    paths = ["FairBill.lean", "Audit.lean"] + [os.path.join("FairBill", f) for f in sorted(os.listdir(os.path.join(LEAN, "FairBill"))) if f.endswith(".lean")]
    if private:         # the public case files are not part of this run
        paths = [p for p in paths if p not in ("FairBill.lean", os.path.join("FairBill", "Cases.lean"), os.path.join("FairBill", "Coverage.lean"), os.path.join("FairBill", "SourceData.lean"))]
    paths += [p for p in made if p not in paths]
    generated = set(made) | {os.path.join("FairBill", "ReferenceData.lean")}
    lines, hits, words, declared = Counter(), [], Counter(), {}
    for p in paths:
        src = read(p)
        code_only = uncommented(src)
        if p == "Audit.lean":     # the audit script names axioms but proves nothing
            continue
        lines["generated" if p in generated else "written"] += src.count("\n")
        words.update(BANNED.findall(code_only))
        hits += ["%s:%d %s" % (p, n, y.strip()) for n, y in enumerate(code_only.split("\n"), 1) if BANNED.search(y)]
        declared.update(dict.fromkeys(THEOREM.findall(code_only), p))
    step("No sorry, admit or axiom", hits, ", ".join("%s %d" % (w, words[w]) for w in WORDS) + ", other banned words %d" % sum(n for w, n in words.items() if w not in WORDS))

    modules = [p[:-5].replace(os.sep, ".") for p in paths if p != "Audit.lean"]
    audit_script = read("Audit.lean").replace("import FairBill\n", "import FairBillPrivate\n") if private else read("Audit.lean")
    code, out = run("lake", "env", "lean", "--stdin", text=audit_script)
    with ThreadPoolExecutor(REPLAYS) as pool:
        replays = list(pool.map(lambda m: run("lake", "env", "leanchecker", m), modules))
    rows = [(k, n, set(filter(None, a.split(", ")))) for k, n, a in re.findall(r"^AUDIT (\w+) (.+?) \[(.*)\]$", out, re.M)]
    problems = ["%s uses %s" % (n, sorted(a - STANDARD)) for k, n, a in rows if a - STANDARD]
    problems += ["%s is declared as %s" % (n, k) for k, n, _ in rows if k in ("axiom", "opaque")]
    axioms = {re.sub(r"^FairBill(Private)?\.(Cases\.)?", "", n): a for k, n, a in rows if k == "theorem"}
    problems += ["theorem %s was not audited" % n for n in declared if n not in axioms]
    if code or not rows:
        problems.append("audit did not run: " + out[-500:])
    used = sorted(set().union(*(axioms.get(n, set()) for n in declared)))
    step("Only standard axioms", problems, "%d constants checked, in use: %s" % (len(rows), ", ".join(used) or "none"))
    step("leanchecker replay", [o.strip()[-500:] or "exit code %d" % c for c, o in replays if c], "%d files" % len(modules))

    proved, pairs, sizes = 0, x.load("pairs.json"), Counter()
    for cid in x.ids():
        ans = x.load("answers", cid + ".json")
        keys = key_findings(ans)
        need = [lean_id(cid) + "_proved"] + ([] if keys else [lean_id(cid) + "_clean"])
        missing = [n for n in need if n not in axioms]
        if missing:
            bad.append("%s has no theorem %s" % (cid, ", ".join(missing)))
        proved += not missing and not bad
        sizes[len(keys)] += 1
        if not private:
            what = " + ".join("%s $%s %s" % (k["rule"], format(k["amount_usd"], ",.2f"), k["accepted_kinds"][0]) for k in keys)
            print("   %s  %s" % (cid, "NOT PROVED" if missing or bad else what or "nothing wrong, $0.00"))
    lost = ["%s_%s" % (p["pair"], c) for p in pairs for c in PAIR_CHECKS if "%s_%s" % (p["pair"], c) not in axioms]
    bad.extend(n + " is missing" for n in lost)
    case_theorems = sum(p in generated for p in declared.values())
    print("\nCases proved: %d of %d (%s). Twin pairs proved: %d of %d." % (
        proved, sum(sizes.values()), ", ".join("%d with %s" % (n, "no problem" if not k else "1 problem" if k == 1 else "%d problems" % k) for k, n in sorted(sizes.items())), 0 if bad else len(pairs), len(pairs)))
    print("Theorems: %d (%d written by hand, %d generated)." % (len(declared), len(declared) - case_theorems, case_theorems))
    print("Lean lines: %d written by hand, %d generated, plus %d in Audit.lean." % (lines["written"], lines["generated"], read("Audit.lean").count("\n")))
    print("Answer key arithmetic and rule logic machine-checked. Lean does not check how the facts were read or what the law means.")
    print("RESULT: %s, %s" % ("private" if private else "public", "FAIL, %d problems" % len(bad) if bad else "ok"))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
