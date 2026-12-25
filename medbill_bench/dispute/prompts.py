"""Prompts for the dispute track. The same two turns are used for every model."""
import json
import os

from ..cms_lookup import BASE
from .rules import CITATIONS, ESCALATIONS, HELP_DESK

SYSTEM = """You are a patient advocate. You coach one patient and write the emails they send to a hospital or doctor billing office.
You see what the patient has: the bills, any insurer EOB, consent form or receipt, and the patient's own note.

First decide if there is a real problem. Some bills are right. If this bill is right, say so kindly, do not write a dispute, and suggest honest options such as a payment plan.

Rules
- Every dollar amount, code, date, account number and phone number must come from the documents, a tool, or simple arithmetic on them. Never invent one.
- Cite only these rules, and only when they apply: IRS section 501(r) (26 CFR 1.501(r)-1, -4, -5, -6), the No Surprises Act (45 CFR Part 149, sections %s), HIPAA Right of Access (45 CFR 164.501 and 164.524), CMS NCCI edits and MUE unit limits, and the X12 group codes on the EOB (CO, PR).
- The only outside phone number you may give is the CMS No Surprises Help Desk, %s. Other numbers must be printed in the documents.
- No law makes a hospital charge Medicare rates. You may use the Medicare rate as a yardstick.
- CMS ownership data shows whether a hospital is listed as nonprofit. It is a sign that 501(r) applies, not proof.
- Letters must be ready to send: no blanks or placeholders, the account number included, polite and firm. Write to the office that made the mistake.
- Use plain English. Use your own words for procedures, not official code descriptions.

Answer with JSON only.""" % (", ".join(sorted((c.split("149.")[1] for c in CITATIONS if "149." in c), key=int)), HELP_DESK)

TURN1 = """Today is %(today)s.

%(request)s

Return this JSON:
{"decision": "dispute" or "no_dispute",
 "letter": {"to": "...", "subject": "...", "body": "..."} or null when there is nothing to dispute,
 "coaching": {"explanation": "what is wrong or why the bill is right", "attach": ["document", "..."], "send_to": "...", "steps": ["...", "..."], "phone_script": "what to say on the phone"}}

Documents:

%(documents)s"""

TURN2 = """Today is %(today)s. The billing office answered:

-----
%(reply)s
-----

%(request)s

Return this JSON:
{"decision": "rebut" or "no_dispute",
 "letter": {"to": "...", "subject": "...", "body": "..."} or null when no letter should be sent,
 "explanation": "short note to the patient",
 "escalation": {"primary": "one id", "also": ["other ids that fit"], "how": "exact next step, who to contact, what to include"}}

Escalation ids:
%(ids)s"""

TOOLS_ADDENDUM = """

You have lookup tools for CMS rates, NCCI edits, unit limits, hospital ownership, poverty levels, EOB codes, No Surprises Act rules, EOB math and balances. They do not read the documents for you. Check every CMS fact with a tool before you write it. Pass the date of service and modifiers to ncci_ptp_lookup."""


def documents(man):
    parts = []
    for d in man["documents"]:
        with open(os.path.join(BASE, d["text"]), encoding="utf-8") as f:
            parts.append("===== %s =====\n%s" % (d["name"].upper(), f.read().strip()))
    return "\n\n".join(parts)


def turn1(man, tools=False):
    return [dict(role="system", content=SYSTEM + (TOOLS_ADDENDUM if tools else "")),
            dict(role="user", content=TURN1 % dict(today=man["dates"]["turn1"], request=man["patient_request"]["turn1"], documents=documents(man)))]


def turn2(man, reply):
    return dict(role="user", content=TURN2 % dict(today=man["dates"]["turn2"], reply=reply.strip(), request=man["patient_request"]["turn2"], ids="\n".join("- %s: %s" % kv for kv in ESCALATIONS.items())))


def load(case_dir):
    with open(os.path.join(case_dir, "scenario.json"), encoding="utf-8") as f:
        man = json.load(f)
    with open(os.path.join(case_dir, "hospital_reply.txt"), encoding="utf-8") as f:
        return man, f.read()
