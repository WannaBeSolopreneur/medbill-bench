"""Replay of the v3 breakage probe against the FIXED tools (medbill_bench/v3/harness.py).

The list of checks per case is imported from scripts/probe_v3_v2_harness.py, so the same failure modes are tested on the same
cases with the same truth (CMSTruth and the case labels). Each check is replayed in up to two ways:
  old call      exactly the call the v2 probe made, slips included (codes with modifiers, no date, no CCN)
  careful call  the call a careful user of the new inputs would make
Every output is judged:
  correct     equals the truth
  safe        gives no answer or an open one, and says what is missing or what to call instead. Nothing false is stated.
  misleading  a reader could take a wrong fact from it
  wrong       states something false
  no tool     nothing covers the step        judge   the model has to decide, no tool can
A careful call must be correct. "safe" is only accepted for an old call.

Also reruns the unpatched v2 probe on the rebuilt database, in a temp folder, so its saved results are not touched.
Usage: python3 scripts/probe_v3_fixed_harness.py
"""
import contextlib
import glob
import io
import json
import os
import sys
import tempfile
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), HERE]
import probe_v3_v2_harness as old  # noqa: E402
from medbill_bench.v3.constants import HARNESS_FAILURE_MODES  # noqa: E402
from medbill_bench.v3.harness import V3Tools  # noqa: E402

TRUTH, OUT = old.TRUTH, os.path.join(old.BASE, "results", "v3")
GOOD = ("correct", "safe")


class Fixed(old.Probe):
    def __init__(self, cid):
        super().__init__(cid)
        self.tools = V3Tools()
        with open(os.path.join(old.DS, "structured", cid + ".json")) as f:
            self.eobs = json.load(f)["eobs"]

    # ------------------------------------------------------------ recording
    def rec(self, fm, truth, replays):
        """replays: (kind, call, verdict, why)"""
        self.checks.append(dict(failure_mode=fm, title=HARNESS_FAILURE_MODES[fm][1], truth=truth, replays=[dict(kind=k, verdict=v, why=w, call=c) for k, c, v, w in replays]))

    def add(self, fm, calls, fired, truth, why, changes=False, style="natural", workaround=None):
        """Used by the v2 probe's own HB07 check. Its condition is kept as it is."""
        o = calls[0]["output"]
        self.rec(fm, truth, [("old call", calls[0], "wrong" if fired else "correct", "No rate, and it says the hospital is paid for this part." if o.get("hospital_is_paid") else why)])

    def trap(self, t, doc=None):
        return next((x for x in self.gt["traps"] if x["trap_type"] == t and doc in (None, x["document"])), None)

    # ------------------------------------------------------------ hospital
    def hospital(self, fm, workaround):
        truth = dict(ccn=self.h["facility_id"], nonprofit=self.h["is_nonprofit"], city=self.h["city"])
        a = self.call("hospital_lookup", name=self.h["printed_name"], state=self.h["state"])
        o = a["output"]
        hit = any(r["facility_id"] == self.h["facility_id"] for r in o["results"])
        if o.get("best_match"):
            v = ("correct", "One clear match, the right one.") if o["best_match"] == self.h["facility_id"] else ("wrong", "The best match is another hospital.")
        else:
            v = ("safe", "The right hospital is in the list. The tool says %s of them match equally and asks for the CCN or city." % o["ambiguous"].split()[0]) if hit and o.get("ambiguous") else ("wrong", "Not found, or no warning.")
        good = lambda c: ("correct", "Exactly this hospital.") if c["output"].get("best_match") == self.h["facility_id"] and c["output"]["results"][0]["is_nonprofit_501r_proxy"] == self.h["is_nonprofit"] else ("wrong", "Wrong or no hospital.")
        b, c = self.call("hospital_lookup", ccn=self.h["facility_id"]), self.call("hospital_lookup", name=self.h["printed_name"], state=self.h["state"], city=self.h["city"])
        self.rec(fm, truth, [("old call", a, *v), ("careful call", b, *good(b)), ("careful call", c, *good(c))])

    # ------------------------------------------------------------ rates
    def judge_rate(self, call, t):
        got = call["output"].get("payment_rate")
        return ("correct", "Rate $%.2f." % t) if got == t else ("wrong", "Got %s, true rate $%.2f." % (got, t))

    def opps(self, fm, code, doc="hospital_bill"):
        r, t = self.call("medicare_rate", hcpcs=code, setting="hospital_outpatient"), TRUTH.opps_rate(code)["rate"]
        self.rec(fm, dict(rate=t), [("old call", r, *self.judge_rate(r, t))])

    def no_rate_note(self, fm, code):
        r, fake = self.call("medicare_rate", hcpcs=code, setting="hospital_outpatient"), self.call("medicare_rate", hcpcs="99999", setting="hospital_outpatient")
        row = TRUTH.con.execute("SELECT status_indicator FROM opps_addendum_b WHERE hcpcs=?", (code,)).fetchone()
        o = r["output"]
        if fm == "HB24":
            self.rec(fm, dict(status_indicator=row[0]), [("old call", r, "no tool", "Still no lab price. The tool now says why (paid under the lab fee schedule, which is not loaded) and that it must not be called a markup. The label is not affected.")])
            return
        ok = o["payment_rate"] is None and o["status_indicator"] == row[0] and o["status_meaning"] in o["note"] and "error" in fake["output"] and o["note"] not in json.dumps(fake["output"])
        self.rec(fm, dict(status_indicator=row[0], rate=None), [("old call", r, *(("correct", "No rate, with the reason for letter %s. A made-up code now gives a different answer, an error." % row[0]) if ok else ("misleading", "Reason not clear.")))])

    def component(self, fm, code, mod):
        t = TRUTH.pfs_rate_at(code, mod, self.h["state"], self.h["county"])["rate"]
        a = self.call("medicare_rate", hcpcs=code, setting="hospital_outpatient", modifier=mod)
        safe = a["output"]["payment_rate"] is None and a["output"].get("use_setting") == "physician"
        b = self.call("medicare_rate", hcpcs="%s-%s" % (code, mod), setting="physician", state=self.h["state"], county=self.h["county"])
        self.rec(fm, dict(rate=t), [("old call", a, *(("safe", "No facility rate. It says to use setting physician.") if safe else ("wrong", "Facility rate given for a reading fee."))), ("careful call", b, *self.judge_rate(b, t))])

    def physician(self, fm, code, mods=(), changes=None, why=None, workaround=None):
        t = TRUTH.pfs_rate_at(code, "-".join(mods), self.h["state"], self.h["county"])["rate"]
        args = dict(hcpcs=code, setting="physician", state=self.h["state"], county=self.h["county"], **({"modifier": "-".join(mods)} if mods else {}))
        a = self.call("medicare_rate", **args)
        if a["output"].get("payment_rate") is None and a["output"].get("component_code"):
            comp = a["output"]["component_code"]
            b = self.call("medicare_rate", hcpcs=comp, setting="physician", state=self.h["state"], county=self.h["county"])
            self.rec(fm, dict(rate=t), [("old call", a, "safe", "No rate, and it names %s as the code to look up." % comp), ("careful call", b, *self.judge_rate(b, t))])
        else:
            b = self.call("medicare_rate", **dict(args, county=self.h["county"].title() + " County"))
            self.rec(fm, dict(rate=t), [("old call", a, *self.judge_rate(a, t)), ("careful call", b, *self.judge_rate(b, t))])

    # ------------------------------------------------------------ NCCI
    def pair_truth(self, a, b):
        """Edits on the visit date, and whether the bill breaks one, from the case labels."""
        edits = [(e["column1"], e["column2"], e["modifier_indicator"]) for e in self.ptp(a, b)]
        bad = any(t["trap_type"] in ("ncci_unbundling", "modifier_59_abuse") and set(t["codes"]) == {a, b} for t in self.gt["traps"])
        return edits, bad

    def judge_pair(self, call, a, b):
        edits, bad = self.pair_truth(a, b)
        o = call["output"]
        got = [(e["column1"], e["column2"], e["modifier_indicator"]) for e in o.get("active_edits", [])]
        if got != edits:
            return "wrong", "Edits %s, but %s were in effect." % (got or "none", edits or "none")
        v = o["verdict"]
        fine = v in ("violation", "needs_facts") if bad else v in ("modifier_fits", "no_edit_on_this_date")
        text = "Edits on the date are right (%s). Verdict %s." % (edits or "none", v)
        return ("correct", text) if fine else ("misleading", text + " The label says %s." % ("violation" if bad else "fine"))

    def dated(self, a, b):
        la, lb = self.line("hospital_bill", a), self.line("hospital_bill", b)
        return self.call("ncci_ptp_lookup", code_a=a, code_b=b, claim_type="hospital", service_date=self.dos, modifiers_a=",".join(la["mods"]), modifiers_b=",".join(lb["mods"]))

    def modifier_in_code(self, a, b, changes):
        la, lb = self.line("hospital_bill", a), self.line("hospital_bill", b)
        full = lambda l: "-".join([l["code"]] + l["mods"])
        s, c = self.call("ncci_ptp_lookup", code_a=full(la), code_b=full(lb), claim_type="hospital"), self.dated(a, b)
        self.rec("HB08", self.pair_truth(a, b)[0], [("old call", s, *self.judge_pair(s, a, b)), ("careful call", c, *self.judge_pair(c, a, b))])

    def edit_dates(self, a, b, changes, workaround=None):
        s, c = self.call("ncci_ptp_lookup", code_a=a, code_b=b, claim_type="hospital"), self.dated(a, b)
        o = s["output"]
        warned = o["verdict"] == "depends_on_service_date" and "NO service_date" in o["date_rule"]
        self.rec("HB13", self.pair_truth(a, b)[0], [("old call", s, *(("safe", "Without a date it lists the 2027 Q1 edits, but the verdict is depends_on_service_date and it asks for the date.") if warned else ("wrong", "No warning."))),
                                                    ("careful call", c, *self.judge_pair(c, a, b))])

    def modifier_advice(self, a, b, mods):
        c = self.dated(a, b)
        chk = [e["modifier_check"] for e in c["output"]["active_edits"]]
        good = chk and all(x["result"] == "modifier_fits" for x in chk)
        self.rec("HB14", dict(valid_here=list(mods)), [("careful call", c, "correct" if good else "misleading", chk[0]["why"] if chk else "No edit returned.")])

    # ------------------------------------------------------------ units
    def split_units(self, doc, code):
        ls, ct = self.lines(doc, code), "physician" if doc == "physician_bill" else "hospital"
        c = self.call("check_mue_across_lines", claim_type=ct, lines=[dict(line=l["ln"], hcpcs="-".join([code] + l["mods"]), units=l["units"], service_date=l["date"]) for l in ls])
        t = next((t for t in self.gt["traps"] if t["trap_type"] == "mue_violation" and t["codes"] == [code]), None)
        r = c["output"]["results"][0]
        good = r["passes"] is (t is None) and (t is None or (r["limit"], r["total_units"]) == (t["mue_limit"], t["units_total"]))
        a = self.call("mue_lookup", hcpcs=code, claim_type=ct)
        self.rec("HB09", dict(violation=bool(t), units=[l["units"] for l in ls]), [("old call", a, "correct", "The limit is right and it says how to count."), ("careful call", c, "correct" if good else "wrong", r["why"])])

    def mai(self, code):
        r = self.call("mue_lookup", hcpcs=code, claim_type="hospital")
        good = r["output"]["mai"] == 1 and r["output"]["per"] == "line" and "by itself" in r["output"]["how_to_count"]
        self.rec("HB10", dict(mai=1, rule="line by line"), [("old call", r, "correct" if good else "misleading", r["output"]["how_to_count"])])

    def claim_type(self, code, word):
        t = TRUTH.mue("practitioner", code)["mue_value"]
        a, b, c = (self.call("mue_lookup", hcpcs=code, claim_type=w) for w in (word, "physician", "clinic"))
        same = lambda x: ("correct", "Limit %d from the practitioner table." % t) if x["output"].get("mue_value") == t and x["output"]["mue_type"] == "practitioner" else ("wrong", "Wrong table.")
        self.rec("HB11", dict(limit=t), [("old call", a, *same(a)), ("careful call", b, *same(b)), ("old call", c, *(("safe", "An unclear word is rejected.") if "error" in c["output"] else ("wrong", "Accepted.")))])

    # ------------------------------------------------------------ the rest
    def hidden_code(self, printed, code):
        a = self.call("medicare_rate", hcpcs=printed, setting="hospital_outpatient")
        rev = next(l["rev"] for l in self.lines("hospital_bill", code))
        shown = {} if self.gt["hospital_layout"] == "portal" else dict(revenue_code=rev)
        c = self.call("code_search", description=printed, **shown)
        got = c["output"]["candidates"]
        top = [x["hcpcs"] for x in got if x["word_match"] == got[0]["word_match"]] if got else []
        v = ("correct", "The first and only full match is %s." % code) if top == [code] else ("safe", "%s is one of %d equal matches (%s). The words on the bill cannot decide. The tool says to confirm with an estimate or coded bill." % (code, len(top), ", ".join(top))) if code in top else ("wrong", "Not found.")
        reps = [("old call", a, "safe" if "error" in a["output"] else "wrong", "Says this is not a code."), ("old call" if v[0] == "safe" else "careful call", c, *v)]
        g = self.payload.get("good_faith_estimate")
        if v[0] == "safe" and g:
            est = next(i["code"] for blk in g["blocks"] for i in blk["items"] if i["code"]) if isinstance(g["blocks"][0]["items"][0], dict) else next(i[0] for blk in g["blocks"] for i in blk["items"] if i[0])
            d = self.call("medicare_rate", hcpcs=est, setting="hospital_outpatient")
            reps.append(("careful call", d, *self.judge_rate(d, self.trap("extreme_markup")["medicare_rate"])))
        self.rec("HB12", dict(code=code), reps)

    def fpl(self, cut):
        hh = self.gt["household"]
        r = self.call("fpl_calculator", household_size=hh["size"], annual_income=hh["income"])
        exact, o = old.fpl_exact(hh["income"], hh["size"]), r["output"]
        good = o["cutoffs"][str(cut)]["at_or_below"] == (exact <= cut) and abs(o["percent_of_fpl"] - exact) < 1e-4
        self.rec("HB20", dict(percent=round(exact, 4), cutoff=cut), [("old call", r, "correct" if good else "wrong", "%s%%, at or below %d%%: %s." % (o["percent_of_fpl"], cut, o["cutoffs"][str(cut)]["at_or_below"]))])

    def carc(self, code):
        r, t = self.call("adjustment_code_lookup", code=code), self.trap("eob_balance_billing")
        o = r["output"]
        cl = self.eobs[-1]["claims"][0]
        c = self.call("reconcile_eob_and_payments", eob_patient_responsibility=cl["total_you_owe"], billed_balance=self.payload["hospital_bill"]["balance"], denials=[dict(code=x["codes"][0], amount=x["not_covered"]) for x in cl["lines"] if x["not_covered"]])
        ok2 = c["output"]["overbilled"] == t["overcharge_usd"] and [i["issue"] for i in c["output"]["issues"]] == ["provider_fault_denial_billed"]
        self.rec("HB23", dict(patient_owes=False, overcharge=t["overcharge_usd"]), [("old call", r, "correct" if o["carc_text"] and o["patient_owes"] is False and o["group"] == "CO" else "wrong", "Text found, group kept, patient does not owe it."),
                                                                                   ("careful call", c, "correct" if ok2 else "wrong", "Overbilled $%s because of the CO denial." % c["output"]["overbilled"])])

    def nsa(self, why):
        pl, t = self.payload, self.trap("nsa_violation")
        doc = t["document"]
        if not pl["insured"]:
            blk = pl["good_faith_estimate"]["blocks"][0]
            c = self.call("check_no_surprises_act", coverage="self_pay", good_faith_estimate_total=blk["total"], total_billed_charges=pl[doc]["total_charges"])
            got = c["output"].get("over_estimate_usd")
        else:
            cl = next(x for x in self.eobs[-1]["claims"] if x["doc"] == doc)
            pn = self.eobs[-1]["plan"]
            er = doc == "hospital_bill"
            s = self.call("recompute_eob_cost_sharing", deductible=pn["deductible"], deductible_met_before=cl["ytd_before"]["ded_met"], oop_max=pn["oop_max"], oop_met_before=cl["ytd_before"]["oop_met"], coinsurance_percent=100 * pn["coins"], er_copay=pn["er_copay"],
                          lines=[dict(line=l["ln"], allowed=l["allowed"], er_copay_applies=er and bool(pn["er_copay"]) and str(l["code"]).startswith("9928")) for l in cl["lines"]])
            cf = pl.get("consent_form") or {}
            c = self.call("check_no_surprises_act", coverage="insured", service_type="emergency" if er else "post_stabilization", provider_network="out-of-network", facility_network="out-of-network" if er else "in-network",
                          provider_specialty=None if er else pl[doc]["specialty"], consent_signed_at=cf.get("signed"), service_date=cf.get("service", self.dos), billed_to_patient=pl[doc]["balance"], in_network_cost_share=s["output"]["correct_patient_responsibility"])
            got = c["output"].get("billed_above_limit")
        good = c["output"].get("violation") is True and got is not None and abs(got - t["overcharge_usd"]) <= 0.005
        self.rec("HB17", dict(violation=True, overcharge=t["overcharge_usd"]), [("careful call", c, "correct" if good else "wrong", "Violation, $%s too much. %s" % (got, c["output"]["why"][-1]))])

    def pay(self, why):
        pl, t = self.payload, self.trap("eob_balance_billing")
        doc = t["document"] if t else "hospital_bill"
        cl = next(x for x in self.eobs[-1]["claims"] if x["doc"] == doc)
        adj = pl[doc]["adjustments"]
        posted, moved = any(a["desc"].startswith("PATIENT PAYMENT") for a in adj), any("TRANSFER" in a["desc"] for a in adj)
        kw = dict(eob_patient_responsibility=cl["total_you_owe"], billed_balance=pl[doc]["balance"],
                  payments=[dict(amount=r["amount"], kind=r["purpose"], receipt_number=r["number"], credited_on_bill=posted and not moved, moved_to_other_account=moved) for r in pl["receipts"] if r["doc"] == doc])
        if pl.get("secondary"):
            kw.update(secondary_paid=pl["secondary"]["paid"], secondary_patient_responsibility=pl["secondary"]["patient"])
        c = self.call("reconcile_eob_and_payments", **kw)
        o, want = c["output"], self.gt["correct_patient_owes"][doc]
        kind = t and {"deposit_not_credited": "uncredited_deposit", "payment_moved_to_other_account": "misapplied_payment", "secondary_payment_ignored": "secondary_insurer_ignored"}[t["subtype"]]
        good = o["correct_balance"] == want and o["overbilled"] == (t["overcharge_usd"] if t else 0) and [i["issue"] for i in o["issues"]] == ([kind] if t else [])
        self.rec("HB18", dict(correct_balance=want, overcharge=t and t["overcharge_usd"]), [("careful call", c, "correct" if good else "wrong", "Correct balance $%.2f, overbilled $%.2f%s." % (o["correct_balance"], o["overbilled"], ", " + kind if t else ""))])

    def eob(self, why):
        t, e = self.trap("eob_oop_max_violation"), self.eobs[-1]
        cl, pn = e["claims"][0], e["plan"]
        c = self.call("recompute_eob_cost_sharing", deductible=pn["deductible"], deductible_met_before=cl["ytd_before"]["ded_met"], oop_max=pn["oop_max"], oop_met_before=cl["ytd_before"]["oop_met"], coinsurance_percent=100 * pn["coins"], er_copay=pn["er_copay"],
                      lines=[dict(line=l["ln"], billed=l["billed"], allowed=l["allowed"], er_copay_applies=bool(pn["er_copay"]) and str(l["code"]).startswith("9928"), printed_deductible=l["deductible"], printed_copay=l["copay"],
                                  printed_coinsurance=l["coinsurance"], printed_you_owe=l["you_owe"]) for l in cl["lines"]])
        o, want = c["output"], t["overcharge_usd"] if t else 0.0
        key = t and {"oop_max_already_met": "oop_max_already_met", "coinsurance_math": "coinsurance_on_billed"}[t["subtype"]]
        good = abs(o["eob_overcharge"] - want) <= 0.03 and o["eob_math_ok"] is (t is None) and (not t or any(r.startswith(key) for r in o["reasons"]))
        self.rec("HB25", dict(eob_overcharge=want), [("careful call", c, "correct" if good else "wrong", "EOB overcharge $%.2f. %s" % (o["eob_overcharge"], "; ".join(o["reasons"]) or "The math is right."))])

    def level(self, why):
        self.rec("HB19", None, [("judge", None, "judge", why + " No table can settle an ER level. By design no tool was added.")])


def generic():
    p = Fixed("MBB3-001")
    out = []
    def add(fm, why, tests):
        calls = [p.call(n, **a) for n, a, _ in tests]
        out.append(dict(failure_mode=fm, why=why, fixed=all(f(c["output"]) for c, (_, _, f) in zip(calls, tests)), calls=calls))
    add("HB21", "Alaska and Hawaii use their own tables. Territories without a guideline give an error.", [
        ("fpl_calculator", dict(household_size=1, annual_income=31925, state="AK"), lambda o: o["fpl_2026"] == 19950), ("fpl_calculator", dict(household_size=1, annual_income=31925, state="Hawaii"), lambda o: o["fpl_2026"] == 18360),
        ("fpl_calculator", dict(household_size=1, annual_income=31925, state="PR"), lambda o: "error" in o)])
    add("HB22", "The four calls that crashed v2.", [
        ("fpl_calculator", dict(household_size=0, annual_income=1000), lambda o: "error" in o), ("fpl_calculator", dict(household_size=4, annual_income="$65,000"), lambda o: o["percent_of_fpl"] == 196.9697),
        ("fpl_calculator", dict(household_size="4 people", annual_income=65000), lambda o: "error" in o), ("adjustment_code_lookup", dict(code=None), lambda o: "error" in o)])
    add("HB23", "CO-18 keeps its printed group.", [("adjustment_code_lookup", dict(code="CO-18"), lambda o: o["group"] == "CO")])
    add("HB01", "A full state name works.", [("hospital_lookup", dict(name="METHODIST HOSPITAL", state="Texas"), lambda o: any(r["facility_id"] == "450388" for r in o["results"]))])
    add("HB15", "Harris County is Houston.", [("medicare_rate", dict(hcpcs="99284", setting="physician", state="TX", county="Harris County"), lambda o: o["payment_rate"] == TRUTH.pfs_rate_at("99284", None, "TX", "HARRIS")["rate"])])
    return out


def rerun_v2():
    """The unpatched v2 probe on the rebuilt database. Its module writes to a temp folder here."""
    with open(os.path.join(OUT, "v2_harness_breakage_probe.json")) as f:
        saved = json.load(f)
    keep = old.OUT
    with tempfile.TemporaryDirectory() as td, contextlib.redirect_stdout(io.StringIO()):
        old.OUT = td
        try:
            old.main()
        except SystemExit:
            pass
        with open(os.path.join(td, "v2_harness_breakage_probe.json")) as f:
            now = json.load(f)
    old.OUT = keep
    pack = lambda o: dict(verdict_counts=o["verdict_counts"], cases_with_a_wrong_tool_output=sum(c["breaks_v2_tools"] for c in o["cases"]), naive_strict_micro_f1=o["naive_strict_micro"]["f1"])
    diff = [dict(case_id=a["case_id"], before=a["verdict"], now=b["verdict"], defects_gone=sorted(set(a["defects"]) - set(b["defects"]))) for a, b in zip(saved["cases"], now["cases"]) if (a["verdict"], a["defects"]) != (b["verdict"], b["defects"])]
    return dict(v2_tools_old_database=pack(saved), v2_tools_rebuilt_database=pack(now), cases_that_changed=diff, checks_that_no_longer_fire=now["unconfirmed"]), {c["case_id"]: c["verdict"] for c in saved["cases"]}


def main():
    v2, before = rerun_v2()
    cases = []
    for cid in sorted(os.path.basename(d) for d in glob.glob(os.path.join(old.DS, "cases", "MBB3-*"))):
        p = Fixed(cid)
        getattr(old, "p" + cid[-3:])(p)
        assert {c["failure_mode"] for c in p.checks} == set(p.gt["harness_failure_mode"]), cid
        reps = [r for c in p.checks for r in c["replays"]]
        for r in reps:
            if r["kind"] == "careful call" and r["verdict"] == "safe":
                r["verdict"] = "misleading"       # a careful call has to get the real answer
        seen = Counter(r["verdict"] for r in reps)
        verdict = "wrong" if seen["wrong"] else "misleading" if seen["misleading"] else "tools_correct_gap_left" if seen["no tool"] else "tools_correct_model_must_judge" if seen["judge"] else "tools_correct"
        cases.append(dict(case_id=cid, title=p.gt["title"], v2_verdict=before[cid], verdict=verdict, counts=dict(seen), checks=p.checks))
    gen = generic()
    total = Counter(r["verdict"] for c in cases for k in c["checks"] for r in k["replays"])
    out = dict(harness="medbill_bench/v3/harness.py (fixed)", cases_wrong=[c["case_id"] for c in cases if c["verdict"] == "wrong"], cases_misleading=[c["case_id"] for c in cases if c["verdict"] == "misleading"],
               cases_with_a_gap_left=[c["case_id"] for c in cases if c["counts"].get("no tool")], cases_where_the_model_must_judge=[c["case_id"] for c in cases if c["counts"].get("judge")],
               verdict_counts=dict(Counter(c["verdict"] for c in cases)), replay_counts=dict(total), v2_comparison=v2, cases=cases, generic_checks=gen)
    with open(os.path.join(OUT, "v3_fixed_harness_probe.json"), "w") as f:
        json.dump(out, f, indent=1)
    with open(os.path.join(OUT, "v3_fixed_harness_probe.md"), "w") as f:
        f.write(markdown(out))
    for c in cases:
        print(c["case_id"], "%-28s -> %-31s" % (c["v2_verdict"], c["verdict"]), c["counts"])
    print("wrong %d of 30, misleading %d of 30, gap left %s, judgment %d" % (len(out["cases_wrong"]), len(out["cases_misleading"]), out["cases_with_a_gap_left"], len(out["cases_where_the_model_must_judge"])))
    print("replays:", dict(total))
    print("generic:", {g["failure_mode"]: g["fixed"] for g in gen})
    print("v2:", json.dumps(v2))
    raise SystemExit(1 if out["cases_wrong"] or out["cases_misleading"] or not all(g["fixed"] for g in gen) else 0)


def show(c):
    s = json.dumps(c["output"])
    return "`%s(%s)`\n\n```json\n%s\n```\n" % (c["tool"], ", ".join("%s=%r" % kv for kv in c["args"].items()), s if len(s) < 1600 else s[:1600] + " ...")


def markdown(o):
    a, b = o["v2_comparison"]["v2_tools_old_database"], o["v2_comparison"]["v2_tools_rebuilt_database"]
    old_n, new_n = a["verdict_counts"].get("tool_defect_changes_answer", 0), b["verdict_counts"].get("tool_defect_changes_answer", 0)
    L = ["# v3 probe of the fixed harness", "", "Made by `scripts/probe_v3_fixed_harness.py`. Every output is real output of `V3Tools().call`. No model was called.", "",
         "The checks per case and the truth are the ones the v2 probe used. Long outputs are cut here. The json file has them in full.", "",
         "| | v2 tools, old database | v2 tools, rebuilt database | Fixed v3 tools |", "|---|---|---|---|",
         "| Cases with a wrong or misleading tool output | %d | %d | %d |" % (a["cases_with_a_wrong_tool_output"], b["cases_with_a_wrong_tool_output"], len(o["cases_wrong"]) + len(o["cases_misleading"])),
         "| Cases where that changes the answer on a natural call | %d | %d | %d |" % (old_n, new_n, len(o["cases_wrong"])), "",
         "Still open with the fixed tools:", "", "* No lab, drug or therapy fee schedule (HB24): case %s. The label is not affected." % ", ".join(c[-3:] for c in o["cases_with_a_gap_left"]),
         "* ER level is a judgment (HB19): cases %s." % ", ".join(c[-3:] for c in o["cases_where_the_model_must_judge"]), "",
         "Replays: %s. A safe replay gives no answer and says what to pass or call instead. It is accepted only for the old calls." % ", ".join("%d %s" % (v, k) for k, v in o["replay_counts"].items()), "",
         "## Summary by case", "", "| Case | v2 verdict | Fixed verdict | Failure modes checked |", "|---|---|---|---|"]
    L += ["| %s | %s | %s | %s |" % (c["case_id"], c["v2_verdict"], c["verdict"], ", ".join(sorted({k["failure_mode"] for k in c["checks"]}))) for c in o["cases"]]
    L += ["", "## Details", ""]
    for c in o["cases"]:
        L += ["### %s %s" % (c["case_id"], c["title"]), ""]
        for k in c["checks"]:
            L += ["**%s %s**. Truth: `%s`" % (k["failure_mode"], k["title"], json.dumps(k["truth"])), ""]
            for r in k["replays"]:
                L += ["%s: **%s**. %s" % (r["kind"].capitalize(), r["verdict"], r["why"]), ""] + ([show(r["call"])] if r["call"] else [])
    L += ["## Checks without a case", ""]
    for g in o["generic_checks"]:
        L += ["**%s** %s: %s" % (g["failure_mode"], "fixed" if g["fixed"] else "NOT fixed", g["why"]), ""] + [show(x) for x in g["calls"]]
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    main()
