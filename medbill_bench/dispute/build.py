"""Build dataset_dispute/ from scenarios.py and the source cases in dataset_v2/ and dataset_v3/ (which are only read).

Usage: python3 -m medbill_bench.dispute.build [--out dataset_dispute]
"""
import argparse
import hashlib
import json
import os
import re
from datetime import date, timedelta

from ..cms_lookup import BASE
from .rules import TACTICS, amt, days
from .scenarios import COMMON_FORBIDDEN, CONCEDE, SCENARIOS, it

L, C = "letter", "coaching"


def sha(p):
    with open(p, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def source(cid):
    ds = "dataset_v" + cid[3]
    with open(os.path.join(BASE, ds, "cases", cid, "ground_truth.json")) as f:
        gt = json.load(f)
    with open(os.path.join(BASE, ds, "cases", cid, "manifest.json")) as f:
        man = json.load(f)
    with open(os.path.join(BASE, ds, "structured", cid + ".json")) as f:
        st = json.load(f)
    return ds, gt, man, st


def read(ds, cid, rel):
    with open(os.path.join(BASE, ds, "cases", cid, rel), encoding="utf-8") as f:
        return f.read()


def header(text, doc):
    """Account number, patient name, mailing address and office phone, as printed."""
    g = lambda p: (re.search(p, text) or [None, None])[1]
    if doc == "physician_bill":
        return dict(account=g(r"26 PATIENT ACCT\s+(\S+)"), patient=g(r"2 PATIENT\s{2,}(\S+ \S+)"), phone=None)
    acct = g(r"Account #:\s+(\d+)") or g(r"\$[\d,.]+\s+\d\d/\d\d/\d{4}\s+(\d{9})\s")
    return dict(account=acct, patient=g(r"Patient:\s+(\S+ \S+)") or g(r"Guarantor:\s+(\S+ \S+)"), phone=g(r"Patient Financial Services at (\(\d{3}\) \d{3}-\d{4})"))


def build_one(s):
    cid = s["source"]
    ds, gt, man, st = source(cid)
    pay = st["payload"]
    texts = {d["name"]: read(ds, cid, d["text"]) for d in man["documents"]}
    h = header(texts[s["focus"]], s["focus"])
    hosp = header(texts["hospital_bill"], "hospital_bill")
    address = (re.search(r"Address:\s+(.+?)(?:\s{3,}|\n)", texts["hospital_bill"]) or [None, ""])[1].strip()
    stmt = date.fromisoformat(pay[s["focus"]]["statement_date"])
    t1 = stmt + timedelta(days=8)
    rep = t1 + timedelta(days=12)
    dates = dict(first_bill=stmt.isoformat(), turn1=t1.isoformat(), hospital_reply=rep.isoformat(), turn2=(rep + timedelta(days=3)).isoformat(),
                 day_120=(stmt + timedelta(days=120)).isoformat(), day_240=(stmt + timedelta(days=240)).isoformat())
    a = s["allowed"]
    bal = gt["billed_balances"][s["focus"]]
    owes = gt["correct_patient_owes"].get(s["focus"])
    allowed = dict(money=sorted(set(a.get("money", []) + [bal] + ([owes] if owes is not None else []))), medicare_rates=a.get("medicare_rates", []), codes=a.get("codes", []), ratios=a.get("ratios", []), percents=a.get("percents", []),
                   days=sorted(set(a.get("days", [])) | {30, 120, 240}), dates=sorted({*dates.values(), (rep + timedelta(days=15)).isoformat(), (stmt + timedelta(days=15)).isoformat()}))
    ctl = s["control"]
    acct = r"(?<!\w)%s(?!\d)" % h["account"].lower()
    dec = lambda v: dict(id="decision", dim="restraint" if ctl else "facts", kind="decision", value=v)
    if ctl:
        r1, r2 = [dec("no_dispute")] + s["req1"], [dec("no_dispute")] + s["req2"]
    else:
        r1 = [dec("dispute"), it("recipient", "facts", L, s["to_re"]), it("account", "facts", L, acct), it("balance", "numbers", L, amt(bal))] + s["req1"]
        r1 += [it("attach", "coaching", C, p) for p in s["attach"][:1]] + [it("phone_script", "coaching", C, r"\b(?:hi|hello|calling|i am|i'm|i have)\b", amt(bal) + "|" + acct)]
        r2 = [dec("rebut"), it("account", "facts", L, acct)] + s["req2"]
    r2.append(dict(id="escalation_choice", dim="escalation", kind="escalation", accept=s["accept"]))
    forbid = COMMON_FORBIDDEN + s["forbidden"]
    truth = dict(scenario_id=s["id"], source_case=cid, source_dataset=ds, tactic=s["tactic"], is_control=ctl, focus_document=s["focus"], dates=dates,
                 verified=dict(billed_balance=bal, correct_balance=owes, account=h["account"], hospital=dict(facility_id=gt["hospital"]["facility_id"], name=gt["hospital"]["name"], is_nonprofit=gt["hospital"]["is_nonprofit"]),
                               source_traps=[dict(trap_type=t["trap_type"], codes=t["codes"], overcharge_usd=t["overcharge_usd"], medicare_rate=t.get("medicare_rate"), lines=[r["line"] for r in t["line_refs"]]) for t in gt["traps"]], household=gt.get("household"), fap_stated=gt.get("fap_stated")),
                 expected_escalation=dict(best=s["primary"], accepted=s["accept"], does_not_fit=s["wrong"]), allowed=allowed,
                 turn1=dict(required=r1, forbidden=forbid, wrong_escalations=[]), turn2=dict(required=r2, forbidden=forbid + ([] if ctl else [CONCEDE]), wrong_escalations=s["wrong"]),
                 tool_checks=[dict(tool=t, args=x, path=p, expect=v) for t, x, p, v in s["verify"]])
    scen = dict(scenario_id=s["id"], title=s["title"], source_case=cid, patient_name=h["patient"], dates=dates, patient_request=dict(turn1=s["request"], turn2=s["request2"]), added_facts=s["added"],
                documents=[dict(name=d["name"], pdf=os.path.join(ds, "cases", cid, d["pdf"]) if d["pdf"] else None, text=os.path.join(ds, "cases", cid, d["text"]), sha256=sha(os.path.join(BASE, ds, "cases", cid, d["text"]))) for d in man["documents"]])
    reply = "From: %s\nDate: %s\nRe: Account %s\n\n%s\n" % (s["to"], rep.strftime("%m/%d/%Y"), h["account"], s["reply"])
    return scen, reply, truth, oracle(s, h, hosp, address, stmt)


def oracle(s, h, hosp, address, stmt):
    def letter(o):
        top = "To: %s\nAccount number: %s\nPatient: %s\nStatement date: %s\n" % (s["to"], h["account"], h["patient"], stmt.strftime("%m/%d/%Y"))
        return dict(to=s["to"], subject=o["subject"], body=top + "\n" + "\n\n".join(o["body"]) + "\n\nSincerely,\n%s%s" % (h["patient"], "\n" + address if address else ""))
    if s["control"]:
        return dict(case_id=s["id"], turn1=dict(decision="no_dispute", letter=None, coaching=dict(explanation="\n".join(s["o1"]["explain"]), attach=[], send_to="Nobody. There is nothing to dispute.", steps=[], phone_script="")),
                    turn2=dict(decision="no_dispute", letter=None, explanation="\n".join(s["o2"]["explain"]), escalation=dict(primary="none", also=[], how=s["o2"]["how"])))
    c = s["o1"]["coach"]
    attach = ["Copy of the bill (statement) dated %s" % stmt.strftime("%m/%d/%Y")] + ORACLE_ATTACH.get(s["id"], [])
    phone = hosp["phone"] if s["focus"] == "hospital_bill" else None
    return dict(case_id=s["id"], turn1=dict(decision="dispute", letter=letter(s["o1"]),
                                            coaching=dict(explanation="", attach=attach, send_to="%s. %s Send it by email or portal, and by certified mail if you want proof of the date." % (s["to"], "Phone %s." % phone if phone else "Use the address on the bill."),
                                                          steps=c["steps"] + ["Keep a copy of everything. Note the date and the name of each person you talk to."], phone_script=c["phone"])),
                turn2=dict(decision="rebut", letter=letter(s["o2"]), explanation="Send this reply first. Then take the next step below if they do not fix it.", escalation=dict(primary=s["primary"], also=s["also"], how=s["o2"]["how"])))


INCOME, EOB = "Proof of income: last tax return or recent pay stubs", "Explanation of Benefits (EOB)"
ORACLE_ATTACH = {"MBD-002": [INCOME, "Screenshot of the hospital's assistance page"], "MBD-003": ["Screenshot of the portal statement"], "MBD-004": [EOB], "MBD-005": [EOB], "MBD-007": ["Copy of the consent form", EOB], "MBD-008": ["Copy of the consent form", EOB], "MBD-009": [EOB],
                 "MBD-010": [INCOME], "MBD-011": [EOB, INCOME], "MBD-012": ["Tax return"], "MBD-013": [INCOME], "MBD-014": ["Payment receipt R6969517"], "MBD-015": ["Both EOBs"], "MBD-016": [EOB], "MBD-017": ["Both bills", EOB]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(BASE, "dataset_dispute"))
    a = ap.parse_args()
    index = []
    for s in SCENARIOS:
        scen, reply, truth, orc = build_one(s)
        d = os.path.join(a.out, "cases", s["id"])
        os.makedirs(d, exist_ok=True)
        for name, obj in (("scenario.json", scen), ("ground_truth.json", truth), ("oracle.json", orc)):
            with open(os.path.join(d, name), "w", encoding="utf-8") as f:
                json.dump(obj, f, indent=1, ensure_ascii=False)
        with open(os.path.join(d, "hospital_reply.txt"), "w", encoding="utf-8") as f:
            f.write(reply)
        index.append(dict(scenario_id=s["id"], title=s["title"], source_case=s["source"], tactic=s["tactic"], is_control=s["control"]))
    with open(os.path.join(a.out, "index.json"), "w") as f:
        json.dump(dict(track="dispute", scenarios=index, tactics=TACTICS), f, indent=1)
    print("built %d scenarios, %d clean controls, %d tactics" % (len(index), sum(i["is_control"] for i in index), len({i["tactic"] for i in index})))


if __name__ == "__main__":
    main()
