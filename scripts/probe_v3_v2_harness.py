"""Harness breakage probe: which v3 cases break the current, UNPATCHED v2 lookup tools?

For each case it makes the calls a tool-using model would make from the printed documents, using the real
medbill_bench.v2.harness.V2Tools, and compares each output with the true value read from the same CMS database.
Nothing is mocked and no model is called.

Result of each check:
  WRONG    the tool returned a wrong, missing or misleading answer (tool_defect)
  NO TOOL  no tool covers the step, or the output leaves it out (tool_gap_missing_capability)
  JUDGE    the tools are not at fault, the model has to judge (model_reasoning)
  OK       the expected break did not show up

"changes the answer" is true only when taking the tool output at face value gives a wrong finding, tier or dollar figure.
"call style" says how likely the call is: natural (from the document as printed) or slip (an easy mistake the tool should reject).

Usage: python3 scripts/probe_v3_v2_harness.py
"""
import glob
import json
import os
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), HERE]
from run_v2_naive_harness_baseline import audit_case  # noqa: E402
from medbill_bench.cms_lookup import BASE  # noqa: E402
from medbill_bench.v2.cms import CMSv2  # noqa: E402
from medbill_bench.v2.harness import V2Tools, TOOL_SCHEMAS  # noqa: E402
from medbill_bench.v3.constants import HARNESS_FAILURE_MODES, DEFECT, GAP, REASON  # noqa: E402
from medbill_bench.v3.grader import grade  # noqa: E402
from medbill_bench.v3.truth import CMSTruth, fpl_exact  # noqa: E402

DS = os.path.join(BASE, "dataset_v3")
OUT = os.path.join(BASE, "results", "v3")
TRUTH = CMSTruth()
SCHEMA_TEXT = json.dumps(TOOL_SCHEMAS).lower()
PARAMS = {p for t in TOOL_SCHEMAS for p in t["function"]["parameters"]["properties"]}


class Probe:
    def __init__(self, cid):
        self.cid = cid
        with open(os.path.join(DS, "cases", cid, "ground_truth.json")) as f:
            self.gt = json.load(f)
        with open(os.path.join(DS, "structured", cid + ".json")) as f:
            self.payload = json.load(f)["payload"]
        self.h = self.gt["hospital"]
        self.dos = self.gt["date_of_service"]
        self.tools = V2Tools()
        self.checks = []

    # -------------------------------------------------------------- helpers
    def call(self, tool, /, **args):
        try:
            return dict(tool=tool, args=args, output=self.tools.call(tool, args))
        except Exception as e:
            return dict(tool=tool, args=args, output=None, raised="%s: %s" % (type(e).__name__, e))

    def lines(self, doc, code):
        out = [l for l in self.payload[doc]["lines"] if l["code"] == code]
        assert out, (self.cid, doc, code)
        return out

    def line(self, doc, code, mod=None):
        out = [l for l in self.lines(doc, code) if mod is None and not {"26", "TC"} & set(l["mods"]) or mod in l["mods"]]
        assert len(out) == 1, (self.cid, doc, code, mod)
        return out[0]

    def add(self, fm, calls, fired, truth, why, changes=False, style="natural", workaround=None):
        kind = HARNESS_FAILURE_MODES[fm][0]
        status = "OK" if not fired else {DEFECT: "WRONG", GAP: "NO TOOL", REASON: "JUDGE"}[kind]
        self.checks.append(dict(failure_mode=fm, classification=kind, title=HARNESS_FAILURE_MODES[fm][1], status=status, fired=bool(fired),
                                changes_answer=bool(fired and changes), call_style=style, truth=truth, why=why, workaround=workaround, calls=calls))

    # -------------------------------------------------------------- hospital
    def hospital(self, fm, workaround):
        r = self.call("hospital_lookup", name=self.h["printed_name"], state=self.h["state"])
        rows = r["output"]["results"]
        hit = [x for x in rows if x["facility_id"] == self.h["facility_id"]]
        flags = {x["is_nonprofit_501r_proxy"] for x in rows}
        fired = not hit or len(flags) > 1
        why = ("The right hospital (CCN %s) is not in the %d rows returned." % (self.h["facility_id"], len(rows)) if not hit else
               "The right hospital is there, but %d rows came back with both nonprofit and other owners." % len(rows))
        self.add(fm, [r], fired, dict(ccn=self.h["facility_id"], name=self.h["name"], city=self.h["city"], ownership=self.h["ownership"], nonprofit=self.h["is_nonprofit"]),
                 why, changes=not hit, workaround=workaround)

    # -------------------------------------------------------------- rates
    def opps(self, fm, code, doc="hospital_bill"):
        l = self.line(doc, code)
        r = self.call("medicare_rate", hcpcs=code, setting="hospital_outpatient")
        t = TRUTH.opps_rate(code)
        ratio = l["unit_price"] / t["rate"]
        self.add(fm, [r], r["output"]["payment_rate"] is None, dict(rate=t["rate"], derived_from=t["detail"], billed_ratio=round(ratio, 3)),
                 "The tool says there is no rate. The true rate is $%.2f, so this line is %.2fx." % (t["rate"], ratio), changes=ratio >= 5,
                 workaround="None through the tools.")

    def no_rate_note(self, fm, code):
        r = self.call("medicare_rate", hcpcs=code, setting="hospital_outpatient")
        odd = self.call("medicare_rate", hcpcs="99999", setting="hospital_outpatient")
        o = r["output"]
        row = TRUTH.con.execute("SELECT status_indicator, payment_rate, relative_weight FROM opps_addendum_b WHERE hcpcs=?", (code,)).fetchone()
        assert row["payment_rate"] is None and not row["relative_weight"]
        if fm == "HB24":
            pfs = self.call("medicare_rate", hcpcs=code, setting="physician", state=self.h["state"], county=self.h["county"])
            self.add(fm, [r, pfs], o["payment_rate"] is None and not pfs["output"].get("payment_rate"), dict(status_indicator=row["status_indicator"]),
                     "No tool has a price for this lab. The benchmark rule is not to report it, so the label is not affected.")
            return
        self.add(fm, [r, odd], o["note"] == odd["output"]["note"], dict(status_indicator=row["status_indicator"], meaning="no separate payment on this line"),
                 "The note is word for word the same as for a made-up code, and the letter %s is not explained. The null itself is right." % row["status_indicator"],
                 workaround="A model that knows the status letters can work it out.")

    def component(self, fm, code, mod):
        """Reading fee printed on the hospital bill."""
        l = self.line("hospital_bill", code, mod)
        r = self.call("medicare_rate", hcpcs=code, setting="hospital_outpatient", modifier=mod)
        t = TRUTH.pfs_rate_at(code, mod, self.h["state"], self.h["county"])["rate"]
        got = r["output"]["payment_rate"]
        a, b = l["unit_price"] / got, l["unit_price"] / t
        self.add(fm, [r], got != t, dict(rate=t, true_ratio=round(b, 2), ratio_from_tool=round(a, 2)),
                 "The tool ignored modifier %s and gave the whole-test facility rate $%.2f. The reading fee rate is $%.2f." % (mod, got, t), changes=(a >= 5) != (b >= 5) and "SELF-PAY" in self.payload["payer_line"],
                 workaround="Ask again with setting physician.")

    def physician(self, fm, code, mods=(), changes=None, why=None, workaround=None):
        l = self.line("physician_bill", code, next((m for m in mods if m in ("26", "TC")), None))
        args = dict(hcpcs=code, setting="physician", state=self.h["state"], county=self.h["county"])
        if mods:
            args["modifier"] = "-".join(mods)
        r = self.call("medicare_rate", **args)
        t = TRUTH.pfs_rate_at(code, "-".join(mods), self.h["state"], self.h["county"])["rate"]
        got = r["output"].get("payment_rate")
        b = l["unit_price"] / t
        a = l["unit_price"] / got if got else None
        self.add(fm, [r], got != t, dict(rate=t, true_ratio=round(b, 2), ratio_from_tool=a and round(a, 2)),
                 why or ("The tool returned an error. The true rate is $%.2f." % t if got is None else "The tool gave $%.2f. The true rate is $%.2f." % (got, t)),
                 changes=(b >= 5 and a is None) or (a is not None and (a >= 5) != (b >= 5)) if changes is None else changes, workaround=workaround)

    # -------------------------------------------------------------- NCCI
    def ptp(self, a, b):
        return TRUTH.ptp_on("hospital_outpatient", a, b, self.dos)

    def modifier_in_code(self, a, b, changes):
        la, lb = self.line("hospital_bill", a), self.line("hospital_bill", b)
        full = lambda l: "-".join([l["code"]] + l["mods"])
        r = self.call("ncci_ptp_lookup", code_a=full(la), code_b=full(lb), claim_type="hospital")
        plain = self.call("ncci_ptp_lookup", code_a=a, code_b=b, claim_type="hospital")
        self.add("HB08", [r, plain], not r["output"]["active_edits"] and plain["output"]["active_edits"], self.ptp(a, b),
                 "With the codes as printed the tool says there is no edit. With bare codes it finds one.", changes=changes, style="slip", workaround="Pass bare codes.")

    def edit_dates(self, a, b, changes, workaround=None):
        r = self.call("ncci_ptp_lookup", code_a=a, code_b=b, claim_type="hospital")
        got = [(e["column1"], e["column2"], e["modifier_indicator"]) for e in r["output"]["active_edits"]]
        true = [(e["column1"], e["column2"], e["modifier_indicator"]) for e in self.ptp(a, b)]
        self.add("HB13", [r], got != true, dict(date_of_service=self.dos, edits_in_effect=self.ptp(a, b)),
                 "Tool edits: %s. Edits in effect on the visit date: %s." % (got or "none", true or "none"), changes=changes, workaround=workaround)

    def modifier_advice(self, a, b, mods):
        r = self.call("ncci_ptp_lookup", code_a=a, code_b=b, claim_type="hospital")
        text = json.dumps(r["output"])
        self.add("HB14", [r], bool(r["output"]["active_edits"]) and not any('"%s"' % m in text or "%s/" % m in text or "/%s" % m in text for m in mods), dict(valid_here=list(mods)),
                 "The output shows an edit and names 59/X modifiers only. It never says that %s can be valid, and it cannot take the modifiers as input." % " or ".join(mods), changes=False)

    # -------------------------------------------------------------- units
    def split_units(self, doc, code):
        ls = self.lines(doc, code)
        claim = "physician" if doc == "physician_bill" else "hospital"
        r = self.call("mue_lookup", hcpcs=code, claim_type=claim)
        lim, u = r["output"]["mue_value"], [l["units"] for l in ls]
        self.add("HB09", [r], all(x <= lim for x in u) and not PARAMS & {"units", "lines", "quantities"}, dict(line_units=u, total=sum(u), limit=lim, mai=r["output"]["mai"]),
                 "Each line (%s) is within the limit of %d. The total is %d. No tool takes units, so the model must add the lines itself." % (", ".join(map(str, u)), lim, sum(u)))

    def mai(self, code):
        r = self.call("mue_lookup", hcpcs=code, claim_type="hospital")
        o = r["output"]
        desc = next(t["function"]["description"] for t in TOOL_SCHEMAS if t["function"]["name"] == "mue_lookup")
        u = [l["units"] for l in self.lines("hospital_bill", code)]
        self.add("HB10", [r], o["mai"] == 1 and "per day" in desc, dict(mai=1, rule="line by line", line_units=u, limit=o["mue_value"]),
                 "The tool description says max units per day, but this code is checked per line. Read as per day, %d units looks over the limit of %d. MAI text returned: %r." % (sum(u), o["mue_value"], o["mai_text"]),
                 changes=sum(u) > o["mue_value"], workaround="A model that knows MAI 1 means a line edit can work it out.")

    def claim_type(self, code, word):
        bad, good = self.call("mue_lookup", hcpcs=code, claim_type=word), self.call("mue_lookup", hcpcs=code, claim_type="physician")
        tot = sum(l["units"] for l in self.lines("physician_bill", code))
        x, y = bad["output"]["mue_value"], good["output"]["mue_value"]
        self.add("HB11", [bad, good], bad["output"]["mue_type"] != "practitioner", dict(limit=y, units=tot),
                 "claim_type %r was accepted and read as hospital: limit %d instead of %d." % (word, x, y), changes=(tot > x) != (tot > y), style="slip", workaround="Use physician, as the schema says.")

    # -------------------------------------------------------------- the rest
    def hidden_code(self, printed, code):
        r = self.call("medicare_rate", hcpcs=printed, setting="hospital_outpatient")
        self.add("HB12", [r], r["output"]["found"] is False and not PARAMS & {"description", "revenue_code", "query"}, dict(code=code),
                 "The bill prints %r and no code. No tool turns that into %s." % (printed, code),
                 workaround="The Good Faith Estimate in this case prints the code." if self.gt["case_id"] == "MBB3-026" else None)

    def fpl(self, cut):
        hh = self.gt["household"]
        n, inc = hh["size"], hh["income"]
        r = self.call("fpl_calculator", household_size=n, annual_income=inc)
        exact, got = fpl_exact(inc, n), r["output"]["percent_of_fpl"]
        self.add("HB20", [r], (got <= cut) != (exact <= cut), dict(percent=round(exact, 4), cutoff=cut),
                 "The tool says %s%%, which reads as within the %d%% limit. The exact figure is %.4f%%, just over it." % (got, cut, exact), changes=True, workaround="Divide by the guideline amount the tool also returns.")

    def carc(self, code):
        r = self.call("adjustment_code_lookup", code=code)
        self.add("HB23", [r], r["output"].get("carc_text") is None, "The code is real but missing from the 11-code table",
                 "The text is null with no error. The group part (CO, patient does not owe) is still right.", workaround="The group code is enough for this case.")

    def gap(self, fm, words, why):
        self.add(fm, [], not any(w in SCHEMA_TEXT for w in words), "Tools: " + ", ".join(t["function"]["name"] for t in TOOL_SCHEMAS), why)

    def nsa(self, why):
        self.gap("HB17", ("surprise", "network", "consent", "estimate"), why)

    def pay(self, why):
        self.gap("HB18", ("receipt", "deposit", "secondary", "payment posted"), why)

    def eob(self, why):
        self.gap("HB25", ("coinsurance", "deductible", "out-of-pocket"), why)

    def level(self, why):
        self.gap("HB19", ("er level", "visit level", "acuity"), why)


def p001(p):
    p.modifier_in_code("73562", "73560", True)
    p.eob("The out-of-pocket maximum error is plain arithmetic on the EOB.")


def p002(p):
    p.hospital("HB01", "Search part of the CMS name, if the model knows it.")
    p.no_rate_note("HB04", "80053")
    p.no_rate_note("HB24", "80053")


def p003(p):
    p.modifier_in_code("73562", "73560", False)
    p.modifier_advice("73562", "73560", ("LT", "RT"))


def p004(p):
    p.physician("HB16", "99284", workaround="None. Every Virginia county outside a few names gives this error.")


def p005(p):
    p.split_units("hospital_bill", "97110")


def p006(p):
    p.pay("The deposit is on the receipt only.")


def p007(p):
    p.hospital("HB02", "Match the city on the bill.")
    p.opps("HB03", "45380")
    p.no_rate_note("HB04", "J2405")


def p008(p):
    p.edit_dates("95810", "95806", True, "None. The tool has no date input.")


def p009(p):
    p.hospital("HB01", "Search without the period and apostrophe.")
    p.fpl(200)
    p.level("Doctor level 4 and hospital level 3 are both fine here.")


def p010(p):
    p.nsa("The model must know that a hospitalist is ancillary and that the signed form is void.")
    p.level("Level 4 is fine here.")


def p011(p):
    p.split_units("hospital_bill", "97110")


def p012(p):
    p.opps("HB03", "29881")
    p.no_rate_note("HB04", "J2405")


def p013(p):
    p.level("Level 5 for a mosquito bite, on both bills.")


def p014(p):
    p.component("HB05", "71046", "26")


def p015(p):
    p.edit_dates("70496", "70498", True, "Compare effective_date in the output with the visit date.")
    p.level("Level 5 is fine here.")


def p016(p):
    p.pay("The payment was moved to another account. Only the receipt and the bill show it.")


def p017(p):
    p.hidden_code("KETOROLAC", "J1885")
    p.hidden_code("LIVER PANEL", "80076")


def p018(p):
    p.hospital("HB02", "None that is natural. The model must guess another part of the name, and the name is the same for all three.")


def p019(p):
    r = TRUTH.con.execute("SELECT facility_na_indicator FROM pfs_rvu WHERE hcpcs='93306' AND modifier='TC'").fetchone()
    assert r["facility_na_indicator"] == "NA"
    c = p.call("medicare_rate", hcpcs="93306", setting="physician", modifier="TC", state=p.h["state"], county=p.h["county"], pfs_site="facility")
    p.add("HB07", [c], bool(c["output"].get("payment_rate")), dict(rate=None, reason="CMS marks the facility price NA because the hospital is paid for this part"),
          "The tool prices the TC line at $%s as if a doctor could bill it in a hospital. The only hint is the words 'facility PE NA' inside detail." % c["output"].get("payment_rate"),
          workaround="Read the detail field.")


def p020(p):
    p.pay("The second insurer's payment is on its own EOB.")


def p021(p):
    p.mai("J0716")
    p.split_units("hospital_bill", "J0716")
    p.level("Level 5 is fine here.")
    p.eob("The model must check that $500 was left.")


def p022(p):
    p.nsa("Emergency care at an out-of-network hospital.")
    p.level("Level 4 is fine here.")


def p023(p):
    p.eob("Coinsurance was taken on the billed amount.")


def p024(p):
    p.hospital("HB02", "None that is natural. The name is the same for all three.")
    p.level("Level 5 for a tick removal.")


def p025(p):
    p.component("HB05", "71046", "26")
    p.pay("The $75 payment must be matched to the receipt.")


def p026(p):
    p.nsa("Bill total against the Good Faith Estimate total.")
    p.hidden_code("HC MRI - BRAIN", "70551")


def p027(p):
    p.split_units("physician_bill", "82962")
    p.claim_type("82962", "professional")


def p028(p):
    p.physician("HB06", "93000", ("26",), workaround="Look up 93010 instead. The tool gives no hint to do so.")


def p029(p):
    p.physician("HB15", "99284", workaround="None that is natural. The county is right and still does not match.")
    p.edit_dates("99284", "94760", True, "Compare effective_date in the output with the visit date.")
    p.modifier_advice("99284", "94760", ("25",))
    p.no_rate_note("HB04", "94760")
    p.level("Level 4 is fine here.")


def p030(p):
    p.carc("CO-197")


def generic():
    """HB21 and HB22 have no v3 case. Plain calls show them."""
    p = Probe("MBB3-001")
    fpl = p.call("fpl_calculator", household_size=1, annual_income=31925)
    out = [dict(failure_mode="HB21", fired="state" not in next(set(t["function"]["parameters"]["properties"]) for t in TOOL_SCHEMAS if t["function"]["name"] == "fpl_calculator"),
                why="The tool has no state input, so an Alaska or Hawaii patient gets the 48-state guideline. The approved data files hold no Alaska or Hawaii figures, so no case was built.", calls=[fpl])]
    bad = [p.call("fpl_calculator", household_size=0, annual_income=1000), p.call("fpl_calculator", household_size=4, annual_income="$65,000"),
           p.call("fpl_calculator", household_size="4 people", annual_income=65000), p.call("adjustment_code_lookup", code=None)]
    out.append(dict(failure_mode="HB22", fired=all("raised" in c for c in bad), why="These calls crash the tool. V2Tools.call only catches TypeError.", calls=bad))
    more = [("HB23", "CO-18 comes back as group OA", p.call("adjustment_code_lookup", code="CO-18"), lambda o: o["group"] != "CO"),
            ("HB01", "Hospital name plus full state name finds nothing", p.call("hospital_lookup", name="METHODIST HOSPITAL", state="Texas"), lambda o: not o["results"]),
            ("HB15", "A county typed as Harris County gets the Rest of Texas rate", p.call("medicare_rate", hcpcs="99284", setting="physician", state="TX", county="Harris County"),
             lambda o: o["payment_rate"] != TRUTH.pfs_rate_at("99284", None, "TX", "HARRIS")["rate"])]
    return out + [dict(failure_mode=m, fired=bool(f(c["output"])), why=w, calls=[c]) for m, w, c, f in more]


def main():
    cids = sorted(os.path.basename(d) for d in glob.glob(os.path.join(DS, "cases", "MBB3-*")))
    cms, preds = CMSv2(), os.path.join(OUT, "predictions", "naive_deterministic")
    os.makedirs(preds, exist_ok=True)
    naive = {}
    for cid in cids:
        naive[cid] = audit_case(os.path.join(DS, "cases", cid), cms)
        with open(os.path.join(preds, cid + ".json"), "w") as f:
            json.dump(dict(case_id=cid, findings=naive[cid]), f, indent=1)
    rep = grade(preds, DS, True)
    score = {c["case_id"]: c for c in rep["cases"]}
    cases, problems = [], []
    for cid in cids:
        p = Probe(cid)
        globals()["p" + cid[-3:]](p)
        want, seen = set(p.gt["harness_failure_mode"]), {c["failure_mode"] for c in p.checks}
        if want != seen:
            problems.append("%s: labeled %s but probed %s" % (cid, sorted(want), sorted(seen)))
        problems += ["%s: %s did not fire" % (cid, c["failure_mode"]) for c in p.checks if not c["fired"]]
        fired = [c for c in p.checks if c["fired"]]
        d = [c for c in fired if c["classification"] == DEFECT]
        verdict = ("tool_defect_changes_answer" if any(c["changes_answer"] and c["call_style"] == "natural" for c in d) else
                   "tool_defect_if_call_slips" if any(c["changes_answer"] for c in d) else
                   "tool_gap" if any(c["classification"] == GAP for c in fired) else "tool_defect_no_answer_change" if d else "model_reasoning_only")
        s = score[cid]
        cases.append(dict(case_id=cid, title=p.gt["title"], clean_control=p.gt["is_clean_control"], traps=[t["trap_type"] for t in p.gt["traps"]], verdict=verdict, breaks_v2_tools=bool(d),
                          defects=sorted({c["failure_mode"] for c in d}), gaps=sorted({c["failure_mode"] for c in fired if c["classification"] == GAP}),
                          reasoning=sorted({c["failure_mode"] for c in fired if c["classification"] == REASON}),
                          naive=dict(tp=s["tp"], fn=s["fn"], fp=s["fp"], exact=s["exact"], findings=naive[cid]), checks=p.checks))
    gen = generic()
    problems += ["generic %s did not fire" % g["failure_mode"] for g in gen if not g["fired"]]
    out = dict(harness="medbill_bench/v2/harness.py (unpatched)", verdict_counts=dict(Counter(c["verdict"] for c in cases)),
               naive_strict_micro=rep["micro"], unconfirmed=problems, cases=cases, generic_checks=gen)
    with open(os.path.join(OUT, "v2_harness_breakage_probe.json"), "w") as f:
        json.dump(out, f, indent=1)
    with open(os.path.join(OUT, "v2_harness_breakage_probe.md"), "w") as f:
        f.write(markdown(out))
    for c in cases:
        print(c["case_id"], "%-29s" % c["verdict"], "defect", c["defects"], "gap", c["gaps"], "reasoning", c["reasoning"], "naive", "exact" if c["naive"]["exact"] else "wrong")
    print(out["verdict_counts"], "cases where a tool output is wrong:", sum(c["breaks_v2_tools"] for c in cases), "of", len(cases))
    print("naive strict micro F1 %.4f" % rep["micro"]["f1"])
    print("not confirmed:", problems or "none")
    raise SystemExit(1 if problems else 0)


VERDICTS = [("tool_defect_changes_answer", "A tool gives wrong data on a natural call, and trusting it gives a wrong answer"),
            ("tool_defect_if_call_slips", "A tool gives wrong data that changes the answer, but only on an easy calling mistake"),
            ("tool_gap", "No tool covers the step the trap turns on (there may also be a tool defect that does not change the answer)"),
            ("tool_defect_no_answer_change", "A tool output is wrong or unclear, but it does not decide the answer"),
            ("model_reasoning_only", "The tools are not at fault")]


def show(c):
    s = json.dumps(c.get("output")) if "raised" not in c else "RAISED " + c["raised"]
    return "`%s(%s)`\n\n```json\n%s\n```\n" % (c["tool"], ", ".join("%s=%r" % kv for kv in c["args"].items()), s)


def markdown(o):
    L = ["# v3 probe of the unpatched v2 harness", "", "Made by `scripts/probe_v3_v2_harness.py`. Every tool output below is real output of `V2Tools().call`. No model was called.", "",
         "%d of 30 cases hit at least one wrong or misleading tool output. The verdict column says whether that decides the answer." % sum(c["breaks_v2_tools"] for c in o["cases"]), "",
         "| Verdict | Meaning | Cases |", "|---|---|---|"]
    for v, m in VERDICTS:
        L.append("| %s | %s | %s |" % (v, m, ", ".join(c["case_id"][-3:] for c in o["cases"] if c["verdict"] == v) or "none"))
    L += ["", "The naive rule auditor (v2 lookups plus simple rules) scores strict micro F1 %.4f on v3." % o["naive_strict_micro"]["f1"], "", "## Summary by case", "",
          "| Case | Traps | Tool defects | Tool gaps | Model reasoning | Verdict | Naive rules |", "|---|---|---|---|---|---|---|"]
    for c in o["cases"]:
        n = c["naive"]
        L.append("| %s | %s | %s | %s | %s | %s | %s |" % (c["case_id"], ", ".join(c["traps"]) or "clean", ", ".join(c["defects"]), ", ".join(c["gaps"]), ", ".join(c["reasoning"]), c["verdict"],
                                                         "exact" if n["exact"] else "%d found, %d missed, %d false" % (n["tp"], n["fn"], n["fp"])))
    L += ["", "## Details", ""]
    for c in o["cases"]:
        L += ["### %s %s" % (c["case_id"], c["title"]), ""]
        for k in c["checks"]:
            L += ["**%s %s** (%s, %s, %s call, %s)" % (k["failure_mode"], k["title"], k["status"], k["classification"], k["call_style"], "changes the answer" if k["changes_answer"] else "does not change the answer by itself"), "",
                  k["why"], ""]
            if k["calls"]:
                L += ["Truth: `%s`" % json.dumps(k["truth"]), ""]
            if k["workaround"]:
                L += ["Way around it: " + k["workaround"], ""]
            L += [show(x) for x in k["calls"]]
    L += ["## Checks without a case", ""]
    for g in o["generic_checks"]:
        L += ["**%s** %s: %s" % (g["failure_mode"], "confirmed" if g["fired"] else "NOT confirmed", g["why"]), ""] + [show(x) for x in g["calls"]]
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    main()
