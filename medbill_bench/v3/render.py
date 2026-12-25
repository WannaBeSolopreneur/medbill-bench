"""v3 renderers: the v2 layouts, plus a payment receipt and a second insurer's EOB. Every page is marked synthetic."""
from contextlib import contextmanager

from ..v2 import render as v2r
from ..v2 import constants as v2c
from ..v2.render import Doc, money, mdY, wrap, HOSPITAL_RENDERERS, render_physician, render_gfe, render_consent  # noqa: F401

v2r.NOTICE = "SYNTHETIC SAMPLE FOR MEDBILL BENCH V3 - FICTIONAL PATIENT AND PLAN - NOT A REAL BILL"
v2r.ABBR.update({"MRI", "PT", "CT", "TO", "2.5CM"})
v2r.EOB_SERVICE.update({"042": "Physical therapy", "048": "Heart imaging", "061": "MRI scan", "074": "Sleep study", "046": "Breathing test", "097": "Doctor reading fee"})


@contextmanager
def plain_legend(codes):
    """Many plans print only the code. Codes without text in the v2 table get a neutral line on the page."""
    added = []
    for code in codes:
        n = code.split("-", 1)[1] if "-" in code else None
        if n and n not in v2c.CARC:
            v2c.CARC[n] = "description not printed, see the code list on x12.org"
            added.append(n)
    try:
        yield
    finally:
        for n in added:
            del v2c.CARC[n]


def render_eob(case, eob, path):
    with plain_legend({x for cl in eob["claims"] for l in cl["lines"] for x in l["codes"]}):
        v2r.render_eob(case, eob, path)


def render_receipts(case, path):
    d = Doc(path)
    for i, r in enumerate(case["receipts"]):
        if i:
            d.down(40)
        d.text(30, r["payee"], font="DVB", size=12)
        d.down(16)
        d.text(30, "PAYMENT RECEIPT", font="DVB", size=10.5)
        d.down(16)
        for a, b in [("Receipt number", r["number"]), ("Date paid", mdY(r["date"])), ("Patient", case["patient"]["name"]), ("Account #", r["account"]),
                     ("Payment method", r["method"]), ("For", r["purpose"])]:
            d.text(30, a + ":", font="DVB", size=8.5)
            d.text(160, b, size=8.5)
            d.down(13)
        d.down(4)
        d.hline(30, 330)
        d.down(14)
        d.text(30, "AMOUNT PAID", font="DVB", size=10)
        d.text(330, money(r["amount"], "dollar"), font="DVB", size=10, right=True)
        d.down(20)
        d.text(30, "Thank you. Please keep this receipt for your records.", size=7.5)
    d.save()


def render_secondary(case, path):
    d = Doc(path)
    s = case["secondary"]
    d.text(30, s["payer"], font="DVB", size=13)
    d.down(15)
    d.text(30, "Explanation of Benefits - Secondary Coverage", font="DVB", size=10)
    d.text(d.W - 30, "THIS IS NOT A BILL", font="DVB", size=10, right=True)
    d.down(18)
    for a, b in [("Member", case["patient"]["name"]), ("Member ID", s["member_id"]), ("Plan", s["plan"]), ("Statement date", mdY(s["processed"])),
                 ("Claim #", s["claim_no"]), ("Provider", case["hospital"]["facility_name"]), ("Service date", mdY(case["hospital_bill"]["from"])), ("Primary plan", s["primary"])]:
        d.text(30, a + ":", font="DVB", size=8.5)
        d.text(160, b, size=8.5)
        d.down(12)
    d.down(8)
    for a, k in [("Total billed", "billed"), ("Primary plan allowed", "primary_allowed"), ("Primary plan paid", "primary_paid"),
                 ("Left after the primary plan", "primary_patient"), ("We paid the provider", "paid")]:
        d.text(40, a, size=9)
        d.text(420, money(s[k], "dollar"), size=9, right=True)
        d.down(13)
    d.hline(40, 420)
    d.down(13)
    d.text(40, "What you owe this provider", font="DVB", size=10)
    d.text(420, money(s["patient"], "dollar"), font="DVB", size=10, right=True)
    d.down(20)
    for ln in wrap("This plan pays after your primary plan. Payment was sent to the provider on the statement date.", 110):
        d.text(30, ln, size=7.5)
        d.down(9)
    d.save()
