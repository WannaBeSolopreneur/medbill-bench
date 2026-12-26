"""Checks the Lean proofs of the answer key: python -m medbill_bench.v4.lean_check

1. Regenerates lean/FairBill/Cases.lean and fails if the file on disk differs.
2. Runs a fresh lake build. Any warning is a failure.
3. Scans the source for unfinished proofs, axioms and compiler shortcuts.
4. Lists the axioms behind every theorem and fails on any that is not standard.
5. Replays the compiled proofs through leanchecker.
Needs Lean through elan (the version is in lean/lean-toolchain). It uses no network once that version is installed.
"""
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

from .lean_export import BASE, OUT, generate, load, pilot_pairs

LEAN = os.path.join(BASE, "lean")
STANDARD = {"propext", "Classical.choice", "Quot.sound"}
BANNED = re.compile(r"\b(sorry|admit|axiom|native_decide|unsafe|opaque|partial|extern|implemented_by|csimp|ofReduceBool|trustCompiler|debug\.\w+|skipKernelTC)\b")
CASE_CHECKS = ("error", "clean", "names", "differ", "corrected", "broken")


def run(*cmd):
    env = dict(os.environ, PATH=os.path.expanduser("~/.elan/bin") + os.pathsep + os.environ.get("PATH", ""))
    if not shutil.which(cmd[0], path=env["PATH"]):
        sys.exit("FAIL: %s is not installed. Install elan, then run again." % cmd[0])
    p = subprocess.run(cmd, cwd=LEAN, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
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


def main():
    bad = []

    def step(name, problems, note=""):
        bad.extend(problems)
        print("%-34s %s" % (name, "FAIL" if problems else "ok") + ("  " + note if note else ""))
        for p in problems:
            print("   " + p)

    text = generate()
    with open(OUT, encoding="utf-8", newline="") as f:
        same = f.read() == text
    step("Cases file matches the pilot", [] if same else ["lean/FairBill/Cases.lean differs. Run python -m medbill_bench.v4.lean_export and review the change."])

    code, version = run("lean", "--version")
    with open(os.path.join(LEAN, "lean-toolchain")) as f:
        pin = f.read().strip().split(":v")[1]
    step("Lean version", [] if code == 0 and "version %s," % pin in version else ["expected %s, got: %s" % (pin, version.strip())], version.strip())

    run("lake", "clean")
    code, log = run("lake", "build")
    warned = [x for x in log.splitlines() if re.search(r"warning|error|⚠|✖", x, re.I)]
    print(log.rstrip())
    step("lake build, no warnings", warned + (["lake build exit code %d" % code] if code else []))

    paths = [os.path.join(LEAN, x) for x in ("FairBill.lean", "Audit.lean")]
    paths += [os.path.join(LEAN, "FairBill", x) for x in sorted(os.listdir(os.path.join(LEAN, "FairBill")))]
    lines, hits, declared = {}, [], []
    for p in paths:
        with open(p, encoding="utf-8") as f:
            src = f.read()
        name = os.path.relpath(p, LEAN)
        lines[name] = src.count("\n")
        code_only = uncommented(src)
        if name != "Audit.lean":     # the audit script names axioms but proves nothing
            hits += ["%s:%d %s" % (name, n, x.strip()) for n, x in enumerate(code_only.split("\n"), 1) if BANNED.search(x)]
        declared += re.findall(r"^\s*(?:@\[[^\]]*\]\s*)?(?:private |protected )?(?:theorem|lemma)\s+(\S+)", code_only, re.M)
    step("No sorry, admit or axiom", hits)

    with ThreadPoolExecutor(2) as pool:
        audit = pool.submit(run, "lake", "env", "lean", "Audit.lean")
        replay = pool.submit(run, "lake", "env", "leanchecker", "FairBill.General", "FairBill.Coverage", "FairBill.Pairs")
        (code, out), (code2, out2) = audit.result(), replay.result()
    rows = [(k, n, set(filter(None, a.split(", ")))) for k, n, a in re.findall(r"^AUDIT (\w+) (.+?) \[(.*)\]$", out, re.M)]
    problems = ["%s uses %s" % (n, sorted(a - STANDARD)) for k, n, a in rows if a - STANDARD]
    problems += ["%s is declared as %s" % (n, k) for k, n, _ in rows if k in ("axiom", "opaque")]
    axioms = {n.removeprefix("FairBill."): a for k, n, a in rows if k == "theorem"}
    problems += ["theorem %s was not audited" % n for n in declared if n not in axioms]
    if code or not rows:
        problems.append("audit did not run: " + out[-500:])
    for n in declared:
        print("   %-32s %s" % (n, "NOT AUDITED" if n not in axioms else ", ".join(sorted(axioms[n])) or "no axioms"))
    step("Only standard axioms", problems, "%d constants checked" % len(rows))

    step("leanchecker replay", [out2.strip()[-500:] or "exit code %d" % code2] if code2 else [])

    pairs = pilot_pairs()
    proved = 0
    print("\n%-5s %-11s %-11s %s" % ("Pair", "Error case", "Clean twin", "Proved"))
    for p in pairs:
        missing = [c for c in CASE_CHECKS if "%s_%s" % (p["pair"], c) not in axioms]
        k = load("answers", p["error_case"] + ".json")["finding"]
        ok = not bad and not missing
        proved += 2 if ok else 0
        if missing:
            bad.append("%s has no theorem for %s" % (p["pair"], ", ".join(missing)))
        print("%-5s %-11s %-11s %s" % (p["pair"], p["error_case"], p["clean_case"], "$%s %s / no finding" % (format(k["amount_usd"], ",.2f"), k["accepted_kinds"][0]) if ok else "NOT PROVED %s" % ", ".join(missing)))
    total = sum(n for f, n in lines.items() if f != "Audit.lean")
    made = lines["FairBill/Cases.lean"]
    print("\nCases proved: %d of %d. Theorems: %d. Lean lines: %d written, %d generated, %d in all, plus %d in Audit.lean." % (
        proved, 2 * len(pairs), len(declared), total - made, made, total, lines["Audit.lean"]))
    print("Answer key arithmetic and rule logic machine-checked. Lean does not check how the facts were read or what the law means.")
    print("RESULT: %s" % ("FAIL, %d problems" % len(bad) if bad else "ok"))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
