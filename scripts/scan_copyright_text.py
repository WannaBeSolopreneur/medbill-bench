#!/usr/bin/env python3
"""Look for copyrighted X12 and AMA CPT wording in every tracked file and in dataset_v4_private/. No network, no model.

X12: data/x12_text_hashes.json holds hashes of every 6-word run in the X12 code lists, and of every whole text of 2 to 5
words. Each tracked text file and the text of each tracked PDF is hashed the same way. Reported: 8 or more words in a row
from the lists, a whole text of 3 to 5 words printed right after its code, and the X12 group names.
CPT: every (code, description) pair in our label tables and bills is compared with the CMS short descriptors (AMA text)
in the local RVU26D file, if that download is present. Equal wording, ignoring abbreviations and word order, is reported.

Usage: python3 scripts/scan_copyright_text.py [--list]      exit code 1 if anything is found outside the allowed files
"""
import argparse
import csv
import glob
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import zipfile
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
RVU = os.path.join(BASE, "data", "raw", "cms_reports", "tables", "rvu26d-updated-08-26-2026.zip")
SKIP = (".png", ".jpg", ".glb", ".woff2", ".ttf", ".min.js", ".ico", ".mp4", ".webp")
# Saved answers of AI models. They are records of past runs and are not edited. Hits there are listed apart.
PUBLIC = re.compile(r"^data/raw_v3fix/ecfr_|^data/nsa_501r_rules.json")  # federal regulations, public domain, share stock phrases with the code lists
ACCEPTS = {"medbill_bench/dispute/scenarios.py", "dataset_dispute/cases/MBD-016/ground_truth.json"}  # grader patterns that accept the words "contractual obligation" in an answer
RECORDS = re.compile(r"^results/(.*/)?predictions/|^results/grok_4_7_predictions/")


def words(s):
    return re.findall(r"[a-z0-9]+", s.lower().replace("'", "").replace("\u2019", ""))


def digest(ws):
    return hashlib.sha256(" ".join(ws).encode()).hexdigest()[:12]


def tracked():
    out = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=BASE, capture_output=True, text=True, check=True).stdout
    return sorted({f for f in out.split("\0") if f and os.path.isfile(os.path.join(BASE, f)) and not f.endswith(SKIP) and f != "data/x12_text_hashes.json"})


def private():
    """The held-out v4 cases. Git ignores them, but they must be as clean as the rest."""
    root = os.path.join(BASE, "dataset_v4_private")
    return sorted(os.path.relpath(os.path.join(d, f), BASE) for d, _, fs in os.walk(root) for f in fs)


def text_of(rel):
    p = os.path.join(BASE, rel)
    if rel.endswith(".pdf"):
        return subprocess.run(["pdftotext", "-layout", p, "-"], capture_output=True, text=True).stdout
    with open(p, encoding="utf-8", errors="replace") as f:
        return f.read()


def x12_hits(text, runs, short):
    ws = words(text)
    hits, i, n = [], 0, len(ws) - 5
    on = [digest(ws[i:i + 6]) in runs for i in range(n)]
    while i < n:
        k = i
        while k < n and on[k]:
            k += 1
        # 8 or more words in a row count as copied. Shorter overlaps are ordinary phrases such as "on the same date of service".
        if k > i:
            hits.append(("" if k - i >= 3 else "common phrase: ") + " ".join(ws[i:k + 5]))
        i = k + 1
    # short texts count only as a printed legend: right after a code such as CO-45, or as the value of a code field
    for m in re.finditer(r'(?:\b(?:CO|PR|OA|PI)(?:-[A-Z]?\d+)?\b[ "\']*(?:\([^)]*\))?[ ]*[:=(]|"(?:text|carc_text|group_text)": *)[ "\']*([^\n"]{4,90})', text):
        v = words(m.group(1))
        for n in range(2, 6):
            if len(v) >= n and "%d:%s" % (n, digest(v[:n])) in short:
                hits.append(("legend: " if n > 2 else "common phrase: ") + " ".join(v[:n]))
    for m in re.finditer(r"contractual obligation|payor initiated", text, re.I):
        hits.append("group name: " + m.group(0).lower())
    return hits


SAME = {"w": "with", "wo": "without", "no": "without", "dye": "contrast", "pnl": "panel", "abd": "abdomen", "abdom": "abdomen", "xr": "xray", "comprehen": "comprehensive", "premalig": "premalignant",
        "premalg": "premalignant", "electrocardiogram": "ekg", "views": "view", "vws": "view", "two": "2", "three": "3", "single": "1", "echo": "us", "pelvic": "pelvis", "ultrasound": "us", "therapeutic": "ther"}
FILLER = {"exam", "of", "assay", "and", "the", "a", "or", "in", "for", "test", "total", "ca", "one"}


def content(s):
    s = s.lower().replace("x-ray", "xray").replace("w/o", " wo ").replace("w/", " w ").replace("/", " ")
    return frozenset(SAME.get(x, x) for x in words(s)) - FILLER


def cpt_hits():
    if not os.path.exists(RVU):
        return None, []
    z, short = zipfile.ZipFile(RVU), {}
    for r in csv.reader(io.StringIO(z.read("PPRRVU2026_Oct_nonQPP.csv").decode("latin-1"))):
        if len(r) > 5 and re.fullmatch(r"[0-9]{4}[0-9A-Z]", r[0]):
            short.setdefault(r[0], r[2])
    from medbill_bench.generator import DESCRIPTIONS
    from medbill_bench.v3.plain_codes import PLAIN
    pairs = defaultdict(set)
    for c, d in DESCRIPTIONS.items():
        pairs[c, d].add("medbill_bench/generator.py")
    for c, v in PLAIN.items():
        pairs[c, v[1]].add("medbill_bench/v3/plain_codes.py")

    def walk(o, f):
        if isinstance(o, dict):
            c = o.get("code") or o.get("hcpcs")
            d = o.get("desc") or o.get("description")
            if isinstance(c, str) and isinstance(d, str):
                pairs[c, d].add(f)
            for v in o.values():
                walk(v, f)
        elif isinstance(o, list):
            if len(o) >= 2 and all(isinstance(x, str) for x in o[:2]):
                pairs[o[0], o[1]].add(f)
            for v in o:
                walk(v, f)
    for f in glob.glob(os.path.join(BASE, "dataset*", "structured", "*.json")) + glob.glob(os.path.join(BASE, "dataset", "bills_json", "*.json")) + glob.glob(os.path.join(BASE, "dataset_v4*", "**", "*.json"), recursive=True):
        with open(f) as h:
            walk(json.load(h), os.path.relpath(f, BASE))
    # v4 facts keep codes and wording in separate fields, so every code of a case is compared with every service text of that case
    for f in glob.glob(os.path.join(BASE, "dataset_v4*", "facts", "*.json")):
        with open(f) as h:
            facts = json.load(h)["facts"]
        codes = {w for x in facts for w in re.findall(r"\b[0-9]{4}[0-9A-Z]\b", str(x["value"])) if w in short}
        texts = {x["value"] for x in facts if x["kind"] == "text" and re.search(r"service|test_ordered|entry$|\.drug$", x["name"].split(".", 1)[1])}
        for c in codes:
            for d in texts:
                pairs[c, d].add(os.path.relpath(f, BASE))
    # our wording for the codes of the 150-case set, used on a bill or not
    from medbill_bench.v4.families import SERVICE
    for c, d in SERVICE.items():
        pairs[c, d].add("medbill_bench/v4/families.py")
    # the test fixtures of v4 are code, not files: every line of every bill
    from medbill_bench.v4.fixtures import PAIRS
    for make in PAIRS.values():
        for doc in make(True)["docs"] + make(False)["docs"]:
            for block in doc["blocks"]:
                if block[0] == "table" and block[1] in ("items", "lines"):
                    for row in block[2]:
                        pairs[row[1].split("-")[0], row[2]].add("medbill_bench/v4/fixtures.py")
    n, bad = 0, []
    for (c, d), fs in sorted(pairs.items()):
        if c in short:
            n += 1
            if content(short[c]) == content(d):
                bad.append((c, d, sorted(fs)[0], len(fs)))
    return n, bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true", help="print every hit, not only the first ones")
    a = ap.parse_args()
    with open(os.path.join(BASE, "data", "x12_text_hashes.json")) as f:
        h = json.load(f)
    runs, short = set(h["runs"]), set(h["short_texts"])
    held_out = private()
    files = tracked() + held_out
    with ThreadPoolExecutor(8) as ex:
        texts = list(ex.map(text_of, files))
    copied, records, phrases, excused = {}, {}, Counter(), []
    for f, t in zip(files, texts):
        c = Counter(x12_hits(t, runs, short))
        phrases.update(k for k in c if k.startswith("common phrase"))
        c = {k: v for k, v in c.items() if not k.startswith("common phrase")}
        if f in ACCEPTS:
            c = {k: v for k, v in c.items() if k != "group name: contractual obligation"}
        if c and (PUBLIC.match(f) or f == os.path.relpath(__file__, BASE)):
            excused.append(f)
        elif c:
            (records if RECORDS.match(f) else copied)[f] = c
    print("X12 wording: %d files scanned (PDFs included, %d of them in dataset_v4_private), %d with copied wording" % (len(files), len(held_out), len(copied)))
    print("  not counted: %d saved model answers, %d federal regulation files or this script, %d short everyday phrases" % (len(records), len(excused), len(phrases)))
    for name, group in (("FOUND", copied), ("model answer", records)):
        for f, c in list(group.items())[:None if a.list else 40]:
            print("  %s %s: %s" % (name, f, "; ".join(list(c)[:4])))
    if a.list:
        for k, v in phrases.most_common():
            print("  %s (%d files)" % (k, v))
        print("  excused: " + ", ".join(excused))
    n, cpt = cpt_hits()
    print("CPT wording: " + ("RVU26D download not present, not checked" if n is None else "%d code and description pairs compared with the CMS short descriptors, %d equal" % (n, len(cpt))))
    for c, d, f, k in cpt:
        print("  FOUND %s %r in %s (%d files)" % (c, d, f, k))
    raise SystemExit(1 if copied or cpt else 0)


if __name__ == "__main__":
    main()
