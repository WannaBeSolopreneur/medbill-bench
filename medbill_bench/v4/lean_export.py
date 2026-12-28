"""Writes the v4 cases as Lean files: python -m medbill_bench.v4.lean_export [--private]

Reads the facts, pairs.json and answers of dataset_v4/ and writes lean/FairBill/Cases.lean and lean/FairBill/Cases/. It also
writes lean/FairBill/ReferenceData.lean from data/v4_reference.json and lean/FairBill/SourceData.lean from the Python rules.
Every fact is copied with its unit. Nothing is worked out here, and the Lean rules do not see the cases or the answers.

--private does the same for dataset_v4_private/ and writes lean/FairBillPrivate.lean and lean/FairBillPrivate/. Those files hold
the held-out answers. They are in .gitignore, and nothing is written if git would track them.
"""
import argparse
import json
import os
import subprocess
from datetime import date
from decimal import Decimal

from . import reference as R
from . import rules
from . import sources as S
from .holidays import federal_holidays

BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LEAN = os.path.join(BASE, "lean")
CASES_PER_FILE, PAIRS_PER_FILE = 5, 3     # small files build side by side
KINDS = {"not_owed": ".notOwed", "refund_due": ".refundDue", "can_dispute": ".canDispute", "none": ".noAmount"}
UNITS = {"money": "mills", "percent": "thousandths_of_percent", "date": "day_number", "time": "minute_number", "count": "whole", "yes_no": "bool", "text": "text"}
PAIR_CHECKS = ("opposite", "differ", "corrected", "broken")


class Export:
    """Where one dataset is read from and where its Lean files go. The private files hold answers and must stay out of git."""

    def __init__(self, private=False):
        self.private = private
        self.dataset = os.path.join(BASE, "dataset_v4_private" if private else "dataset_v4")
        self.module = "FairBillPrivate" if private else "FairBill.Cases"
        self.command = "python -m medbill_bench.v4.lean_export" + (" --private" if private else "")
        self.root = os.path.join(*self.module.split(".")) + ".lean"
        self.folder = os.path.join(*self.module.split("."))

    def load(self, *parts):
        with open(os.path.join(self.dataset, *parts), encoding="utf-8") as f:
            return json.load(f, parse_float=Decimal)

    def ids(self):
        return sorted(x[:-5] for x in os.listdir(os.path.join(self.dataset, "answers")) if x.endswith(".json"))


def string(s):
    if not s.isprintable() or not s.isascii():
        raise ValueError("cannot write this text to Lean: %r" % s)
    return '"%s"' % s.replace("\\", "\\\\").replace('"', '\\"')


def number(n):
    if type(n) is not int:
        raise ValueError("not a whole number: %r" % n)
    return str(n) if n >= 0 else "(%d)" % n


def key(name):
    """document.field, or document.table.row.column"""
    p = name.split(".")
    if len(p) == 2:
        p = [p[0], "", "0", p[1]]
    if len(p) != 4 or str(int(p[2])) != p[2]:
        raise ValueError("unknown fact name: " + name)
    return "⟨%s, %s, %s, %s⟩" % (string(p[0]), string(p[1]), p[2], string(p[3]))


def value(f):
    k, v = f["kind"], f["value"]
    if f["unit"] != UNITS[k]:
        raise ValueError("unexpected unit: %s" % f)
    if k == "yes_no":
        if type(v) is not bool:
            raise ValueError("not yes or no: %s" % f)
        return ".yesNo " + str(v).lower()
    return ".%s %s" % (k, string(v) if k == "text" else number(v))


def mills(usd):
    m = Decimal(usd) * 1000
    if m != int(m):
        raise ValueError("%s is finer than a mill" % usd)
    return number(int(m))


def lst(items):
    return "[%s]" % ", ".join(items)


def kinds(k):
    return lst(KINDS[x] for x in k["accepted_kinds"])


def answer(a):
    """The figures of an answer file. Lean has to reach the same ones from the facts."""
    if "findings" not in a:         # the pilot format
        k = a["finding"]
        if (k is None) != (a["variant"] == "clean"):
            raise ValueError("%s: finding and variant disagree" % a["case_id"])
        owed = a["patient_should_owe"]
        return ".pilot ⟨%s, %s⟩" % ("none" if k is None else "some (.%s, %s, %s)" % (a["pair"], mills(k["amount_usd"]), kinds(k)), "none" if owed is None else "some %s" % mills(owed))
    if bool(a["findings"]) != (a["variant"] == "error"):
        raise ValueError("%s: findings and variant disagree" % a["case_id"])
    place = lambda k: "⟨.%s, %s, %s⟩" % (k["rule"], string(k["at"][0]), number(k["at"][1]))
    found = ["⟨%s, %s, %s, %s⟩" % (place(k), mills(k["amount_usd"]), lst(map(mills, k["also_accepted_usd"])), kinds(k)) for k in a["findings"]]
    gone = ["(%s, %s)" % (place(k), mills(k["amount_alone_usd"])) for k in a["absorbed"]]
    return ".full {\n  findings := [%s]\n  absorbed := %s\n  owed := %s, totalNotOwed := %s, totalDisputable := %s }" % (
        ",\n    ".join(found), lst(gone), lst(map(mills, a["accepted_balances_usd"])), mills(a["total_not_owed_usd"]), mills(a["total_disputable_usd"]))


def block(name, typ, rows):
    return "def %s : %s := [\n  %s]\n" % (name, typ, ",\n  ".join(rows))


def module(title, imports, space, body, command):
    head = ["import " + x for x in imports] + ["/-!", "# " + title, "", "Generated by `%s`. Do not edit." % command, "-/", "namespace " + space, ""]
    if space == "FairBillPrivate":     # this namespace is outside FairBill, so the shared definitions need to be opened
        head += ["open FairBill", ""]
    return "\n".join(head + body + ["end %s\n" % space])


def lean_id(cid):
    return cid.replace("-", "_")


def case(x, cid, dates, times):
    """Facts, answer key and proof of one case."""
    export, key_file, name = x.load("facts", cid + ".json"), x.load("answers", cid + ".json"), lean_id(cid)
    if export["case_id"] != cid or key_file["case_id"] != cid:
        raise ValueError("wrong case id in " + cid)
    for f in export["facts"]:
        if f["kind"] == "date":
            dates.add((f["value"],) + date.fromisoformat(f["iso"]).timetuple()[:3])
        elif f["kind"] == "time":
            d, t = f["iso"].split("T")
            h, m = t.split(":")
            times.add((f["value"],) + date.fromisoformat(d).timetuple()[:3] + (int(h) * 60 + int(m),))
    out = [block(name + "_facts", "Facts", ["(%s, %s)" % (key(f["name"]), value(f)) for f in export["facts"]]),
           "def %s_key : Answer := %s\n" % (name, answer(key_file)),
           "def %s : Entry := ⟨%s, %s_facts, %s_key⟩\n" % (name, string(cid), name, name),
           "theorem %s_proved : Proved %s_facts %s_key := by decide +kernel\n" % (name, name, name)]
    if key_file["variant"] == "clean":
        out.append("theorem %s_clean : NothingWrong %s_facts := %s_proved.clean (by decide +kernel)\n" % (name, name, name))
    return out


def pair(x, p):
    e, c = p["error_case"], p["clean_case"]
    ans = [x.load("answers", y + ".json") for y in (e, c)]
    if [a["variant"] for a in ans] != ["error", "clean"] or any(a["pair"] != p["pair"] for a in ans):
        raise ValueError("%s: pairs.json and the answers disagree" % p["pair"])
    n = p["pair"]
    out = ["/-- %s -/" % p["title"], "def %s : TwinPair where\n  error := %s\n  clean := %s\n  deciding := [%s]\n  follow := [%s]\n" % (
        n, lean_id(e), lean_id(c), ",\n    ".join(map(key, p["deciding_facts"])), ",\n    ".join(map(key, p["facts_that_follow"])))]
    return out + ["theorem %s_%s : %s.%s := by decide +kernel" % (n, t, n, t.capitalize()) for t in PAIR_CHECKS] + [""]


def case_files(x):
    """{path under lean/: text} for the cases of one dataset."""
    ids, pairs, out, dates, times = x.ids(), x.load("pairs.json"), {}, set(), set()
    parts = [ids[i:i + CASES_PER_FILE] for i in range(0, len(ids), CASES_PER_FILE)]
    names = ["Part%02d" % n for n in range(1, len(parts) + 1)]
    for name, part in zip(names, parts):
        body = [y for cid in part for y in case(x, cid, dates, times)]
        body.append("theorem names_unique_%s : ∀ e ∈ [%s], e.facts.keys.Nodup := by decide +kernel\n" % (name[-2:], ", ".join(map(lean_id, part))))
        out[os.path.join(x.folder, name + ".lean")] = module("Cases %s to %s" % (part[0], part[-1]), ["FairBill.General"], x.module, body, x.command)
    part_of = {cid: name for name, part in zip(names, parts) for cid in part}
    groups = [pairs[i:i + PAIRS_PER_FILE] for i in range(0, len(pairs), PAIRS_PER_FILE)]
    pair_files = ["Pairs%02d" % n for n in range(1, len(groups) + 1)]
    for name, group in zip(pair_files, groups):
        needs = sorted({part_of[p[k]] for p in group for k in ("error_case", "clean_case")})
        out[os.path.join(x.folder, name + ".lean")] = module("Twin pairs %s to %s" % (group[0]["pair"], group[-1]["pair"]), ["%s.%s" % (x.module, n) for n in needs], x.module, [y for p in group for y in pair(x, p)], x.command)
    body = ["/-- Every case in the answers folder. -/", "def cases : List Entry := [\n  %s]\n" % ",\n  ".join(", ".join(map(lean_id, p)) for p in parts),
            "def pairs : List TwinPair := %s\n" % lst(p["pair"] for p in pairs),
            "/-- The case numbers of the answers folder. -/", "def caseIds : List String := [\n  %s]\n" % ",\n  ".join(", ".join(map(string, p)) for p in parts),
            "/-- Every day number in the facts, with the year, month and day exported beside it. -/",
            block("dates", "List (Int × Civil)", ["(%d, ⟨%d, %d, %d⟩)" % d for d in sorted(dates)]),
            "/-- Every minute number in the facts, with its date and minute of the day. -/",
            block("times", "List (Int × Civil × Int)", ["(%d, ⟨%d, %d, %d⟩, %d)" % t for t in sorted(times)]),
            "theorem every_case_proved : AllProved cases :=\n  ⟨%s,\n    trivial⟩\n" % ",\n    ".join(", ".join(lean_id(c) + "_proved" for c in p) for p in parts),
            "theorem every_case_listed : cases.map (·.id) = caseIds ∧ caseIds.Nodup ∧ cases.length = %d := by decide +kernel\n" % len(ids),
            "theorem dates_agree : DatesAgree dates := by decide +kernel\n", "theorem times_agree : TimesAgree times := by decide +kernel\n"]
    out[x.root] = module("All %d cases" % len(ids), ["%s.%s" % (x.module, n) for n in names + pair_files], x.module, body, x.command)
    return out


def reference_data():
    d, opt = R.DATA, lambda v: "none" if v is None else "some %s" % number(v)
    fees = {}
    for k, r in d["pfs"].items():
        code, _, mod = k.partition("-")
        fees.setdefault(code, []).append("(%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)" % (
            string(mod), string(r["status"]), number(r["work"]), number(r["facility_pe"]), number(r["nonfacility_pe"]), number(r["malpractice"]),
            string(r["global_days"]), string(r["multiple_procedure"]), string(r["endoscopy_base"] or ""), string(r["pc_tc"])))
    out = ["/-- (code, limit in mills for a billing unit, coinsurance in thousandths of a percent, billing units per package) -/",
           block("drugRows", "List (String × Int × Int × List (String × Int))", ["(%s, %s, %s, %s)" % (string(k), number(v["limit"]), number(v["coinsurance"]), lst("(%s, %s)" % (string(n), number(u)) for n, u in v["packages"].items())) for k, v in d["drugs"].items()]),
           "/-- By code and modifier: status, work, facility and office practice expense, malpractice, global days, multiple procedure flag,",
           "base scope, reading and technical part flag. RVUs are in hundredths. -/",
           block("feeRows", "List (String × List (String × String × Int × Int × Int × Int × String × String × String × String))", ["(%s, %s)" % (string(k), lst(v)) for k, v in fees.items()]),
           "/-- Work, practice expense and malpractice price index of each Medicare locality, in thousandths. -/",
           block("localityRows", "List (String × Int × Int × Int)", ["(%s, %s, %s, %s)" % (string(k), *map(number, v[1:])) for k, v in d["gpci"].items()]),
           "/-- Ten-thousandths of a dollar. -/", "def conversionFactor : Int := %s\n" % number(d["conversion_factor"]),
           "/-- National hospital outpatient rate in mills. Every code of the reference file is listed. -/",
           block("hospitalRates", "List (String × Option Int)", ["(%s, %s)" % (string(c), opt(d["opps"][c][1])) for c in d["codes"]])]
    for name, k in (("hospitalUnitLimits", "outpatient_hospital"), ("doctorUnitLimits", "practitioner")):
        out += ["/-- (code, units for one day, indicator) -/", block(name, "List (String × Int × Nat)", ["(%s, %s, %s)" % (string(c), *map(number, v)) for c, v in d["mue"][k].items()])]
    for name, k in (("hospitalPairs", "hospital_outpatient"), ("doctorPairs", "practitioner")):
        by = {}
        for ab, i in d["ptp"][k].items():
            a, b = ab.split("|")
            by.setdefault(a, []).append("(%s, %s)" % (string(b), number(i)))
        out += ["/-- Column 1 code with its column 2 codes and their modifier indicators. -/", block(name, "List (String × List (String × Nat))", ["(%s, %s)" % (string(a), lst(v)) for a, v in by.items()])]
    out += ["/-- 2026 guideline in dollars by household size, and the amount for each person above eight. -/",
            block("povertyRows", "List (String × List (Int × Int) × Int)", ["(%s, %s, %s)" % (string(k), lst("(%s, %s)" % (number(int(n)), number(v)) for n, v in t["by_size"].items()), number(t["each_additional"])) for k, t in d["poverty"].items()])]
    return module("CMS values", [], "FairBill.Reference", out, "python -m medbill_bench.v4.lean_export` from `data/v4_reference.json")


def source_data():
    """Rule numbers and word lists of the Python rules. Coverage.lean proves that the Lean rules use the same ones."""
    nums = [(n, getattr(S, n)) for n in ("GFE_DISPUTE_MILLS", "CREDIT_WAIT_DAYS", "CREDIT_NOTICE_DAYS")]
    nums += [("SCREENING_AGES.min", S.SCREENING_AGES[0]), ("SCREENING_AGES.max", S.SCREENING_AGES[1])]
    nums += [(n, getattr(S, n)) for n in ("CONSENT_HOURS", "FPL_2026_THREE", "WINDOW_DAYS", "GLOBAL_DAYS", "APPLICATION_DAYS", "MARKUP_TIMES")]
    words = [("DISTINCT", "distinct"), ("ANATOMIC", "anatomic"), ("OTHER_BYPASS", "otherBypass"), ("REPEAT", "repeat"), ("VISIT_CODES", "visit"), ("RECOVERY", "recovery"), ("NOT_RECOVERY", "other")]
    out = ["/-- The rule numbers in `medbill_bench/v4/sources.py`. -/", block("numbers", "List (String × Int)", ["(%s, %s)" % (string(n), number(v)) for n, v in nums]),
           "def screeningCodes : List String := %s\n" % lst(map(string, sorted(S.SCREENING_CODES))),
           "def onePerEpisode : List String := %s\n" % lst(map(string, sorted(S.ONE_PER_EPISODE))),
           "def ownership : List String × String × String := (%s, %s, %s)\n" % (lst(map(string, sorted(S.NONPROFIT_OWNERSHIP))), string(S.TAX_EXEMPT), string(S.PILOT_NONPROFIT)),
           "/-! Word lists in `medbill_bench/v4/rules.py`. -/\n"]
    out += ["def %sWords : List String := %s\n" % (name, lst(map(string, sorted(getattr(rules, n))))) for n, name in words]
    out += ["def facilityPlaces : List Int := %s\n" % lst(map(number, sorted(rules.FACILITY_POS))), "def officePlaces : List Int := %s\n" % lst(map(number, sorted(rules.OFFICE_POS))),
            "def namedPlaces : List (String × Bool) := %s\n" % lst("(%s, %s)" % (string(k), str(v).lower()) for k, v in rules.PLACES.items()),
            "def regions : List (String × String) := %s\n" % lst("(%s, %s)" % (string(k), string(v)) for k, v in rules.REGIONS.items()),
            "/-- The order in which the rules run. -/", "def ruleOrder : List String := %s\n" % lst(string(r) for _, step in rules.ORDER for r, _ in step),
            "/-- Days taken for federal holidays in 2026 and 2027, from `medbill_bench/v4/holidays.py`. -/",
            block("holidays", "List Civil", ["⟨%d, %d, %d⟩" % o.timetuple()[:3] for y in (2026, 2027) for _, o in federal_holidays(y).values()])]
    return module("Numbers and word lists of the Python rules", ["FairBill.Calendar"], "FairBill.SourceData", out, "python -m medbill_bench.v4.lean_export")


def generate(private=False):
    """{path under lean/: text} of every generated file."""
    out = case_files(Export(private))
    if not private:
        out[os.path.join("FairBill", "ReferenceData.lean")] = reference_data()
        out[os.path.join("FairBill", "SourceData.lean")] = source_data()
    return out


def ignored(paths):
    """Does git ignore every one of these files under lean/, and track none of them?"""
    full = [os.path.join("lean", p) for p in paths]
    hit = subprocess.run(["git", "check-ignore", "--no-index", *full], cwd=BASE, capture_output=True, text=True).stdout.split()
    tracked = subprocess.run(["git", "ls-files", "--", "lean/FairBillPrivate", "lean/FairBillPrivate.lean"], cwd=BASE, capture_output=True, text=True)
    return set(hit) == set(full) and tracked.returncode == 0 and not tracked.stdout.strip()


def existing(private=False):
    """Generated files that are on disk now."""
    x = Export(private)
    out = [x.root] if os.path.exists(os.path.join(LEAN, x.root)) else []
    folder = os.path.join(LEAN, x.folder)
    return out + [os.path.join(x.folder, f) for f in (sorted(os.listdir(folder)) if os.path.isdir(folder) else []) if f.endswith(".lean")]


def write(private=False):
    files = generate(private)
    if private and not ignored(files):
        raise SystemExit("git would track the private Lean files. Nothing was written.")
    for p in existing(private):
        if p not in files:
            os.remove(os.path.join(LEAN, p))
    for p, text in files.items():
        os.makedirs(os.path.dirname(os.path.join(LEAN, p)), exist_ok=True)
        with open(os.path.join(LEAN, p), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    return files


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--private", action="store_true", help="the held-out cases, into files that git ignores")
    files = write(ap.parse_args().private)
    print("wrote %d files, %d lines" % (len(files), sum(t.count("\n") for t in files.values())))


if __name__ == "__main__":
    main()
