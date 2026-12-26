"""Draws v4 documents as PDFs and reads them back as text.

A document is {"id", "org", "sub", "title", "style", "blocks"}. Blocks:
  ("kv", [(label, value), ...])     one "Label: value" per line; ("kv2", ...) puts two on a line
  ("h", text)                       section heading
  ("p", text)                       paragraph (no "Label: value" wording, so the fact reader is never confused)
  ("table", name, rows)             columns come from TABLES[name]
"""
import os
import subprocess

from reportlab import rl_config
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

from ..v2.render import fonts, wrap

NOTICE = "SYNTHETIC SAMPLE FOR FAIRBILL BENCH V4 - FICTIONAL PATIENT, PROVIDER AND PLAN - NOT A REAL BILL"

# name: [(column heading, relative width, align)]
TABLES = {
    "items": [("Date", 1.1, "l"), ("Code", .9, "l"), ("Service", 3.6, "l"), ("Units", .8, "r"), ("Charge", 1.2, "r")],
    # a bill that prints the plan's or Medicare's price and the patient's share of every line
    "lines": [("Date", 1.1, "l"), ("Code", .95, "l"), ("Service", 3, "l"), ("Units", .7, "r"), ("Charge", 1.05, "r"), ("Allowed", 1.05, "r"), ("Your share", 1.05, "r")],
    "procedures": [("Date", 1.1, "l"), ("Procedure code", 1.4, "l"), ("Body site", 2.6, "l"), ("Session", 1, "r")],
    "units_record": [("Date", 1.1, "l"), ("Code", .9, "l"), ("Units documented", 1.6, "r")],
    "estimate": [("Care team role", 1.4, "l"), ("Provider", 2.6, "l"), ("Code", .8, "l"), ("Expected service", 2.4, "l"), ("Expected charge", 1.4, "r")],
    "claim": [("Date of service", 1.3, "l"), ("Service", 2.9, "l"), ("Billed", 1.1, "r"), ("Allowed", 1.1, "r"), ("Plan paid", 1.1, "r"), ("You pay", 1.1, "r")],
    "ledger": [("Posted", 1.1, "l"), ("Entry", 4, "l"), ("Amount", 1.2, "r")],
    "accounts": [("Account", 1.3, "l"), ("Date of care", 1.5, "l"), ("Balance", 1.1, "r"), ("Included", 1.1, "r")],
    "tiers": [("Household income", 3.6, "l"), ("Discount on your balance", 2.2, "r")],
    "medicare": [("Date", 1.1, "l"), ("Service", 2.8, "l"), ("Billed", 1.1, "r"), ("Approved", 1.1, "r"), ("Medicare share", 1.3, "r"), ("You may be billed", 1.5, "r")],
    "drugs": [("Given on", 1.1, "l"), ("Drug", 2.2, "l"), ("NDC on package", 1.7, "l"), ("Packages used", 1.3, "r"), ("Amount discarded", 1.4, "r")],
}
# (regular, bold, accent, header layout)
STYLES = {
    "hospital": ("DV", "DVB", "#1F4E6B", "band"),
    "hospital_b": ("DV", "DVB", "#3D5A3A", "rule"),
    "office": ("DVM", "DVMB", "#222222", "plain"),
    "plan": ("DV", "DVB", "#5A3E6B", "rule"),
    "medicare": ("DVS", "DVSB", "#1B3A66", "band"),
    "letter": ("DVS", "DVSB", "#222222", "plain"),
    "form": ("DV", "DVB", "#444444", "rule"),
}


def render(doc, path):
    rl_config.invariant = 1
    fonts()
    reg, bold, accent, layout = STYLES[doc["style"]]
    accent = colors.HexColor(accent)
    W, H = letter
    c = canvas.Canvas(path, pagesize=letter)
    c.setTitle(doc["title"])
    L, R = 48, W - 48
    st = {"y": H - 50, "page": 1}

    def put(x, s, font=reg, size=9, al="l", color=colors.black):
        c.setFont(font, size)
        c.setFillColor(color)
        (c.drawRightString if al == "r" else c.drawString)(x, st["y"], s)
        c.setFillColor(colors.black)

    def foot():
        c.setFont("DV", 6.3)
        c.setFillColor(colors.grey)
        c.drawString(L, 24, NOTICE)
        c.setFillColor(colors.black)

    def need(h):
        if st["y"] - h < 44:
            foot()
            c.showPage()
            st["page"] += 1
            st["y"] = H - 50

    if layout == "band":
        c.setFillColor(accent)
        c.rect(0, H - 74, W, 74, stroke=0, fill=1)
        st["y"] = H - 36
        put(L, doc["org"], bold, 14, color=colors.white)
        st["y"] -= 17
        put(L, doc["sub"], reg, 8, color=colors.white)
        st["y"] = H - 100
    else:
        put(L, doc["org"], bold, 13, color=accent)
        st["y"] -= 14
        put(L, doc["sub"], reg, 8)
        st["y"] -= 9
        if layout == "rule":
            c.setStrokeColor(accent)
            c.setLineWidth(1.6)
            c.line(L, st["y"], R, st["y"])
            c.setStrokeColor(colors.black)
        st["y"] -= 20
    put(L, doc["title"], bold, 11.5)
    st["y"] -= 20
    for b in doc["blocks"]:
        if b[0] == "h":
            need(40)
            st["y"] -= 6
            put(L, b[1], bold, 9.5, color=accent)
            st["y"] -= 15
        elif b[0] == "p":
            for s in wrap(b[1], 82 if reg == "DVM" else 96):
                need(13)
                put(L, s)
                st["y"] -= 12.5
            st["y"] -= 5
        elif b[0] in ("kv", "kv2"):
            step = 2 if b[0] == "kv2" else 1
            for i in range(0, len(b[1]), step):
                need(14)
                for j, (k, v) in enumerate(b[1][i:i + step]):
                    x = L + j * (R - L) / 2
                    put(x, k + ":", bold, 8.3)
                    put(x + c.stringWidth(k + ":", bold, 8.3) + 6, v, reg, 8.6)
                st["y"] -= 13.5
            st["y"] -= 5
        elif b[0] == "table":
            cols = TABLES[b[1]]
            unit = (R - L) / sum(w for _, w, _ in cols)
            xs, x = [], L
            for _, w, al in cols:
                xs.append(x + w * unit - 8 if al == "r" else x + 4)
                x += w * unit
            need(20 + 14 * min(len(b[2]), 4))
            c.setFillColor(colors.HexColor("#E9EDF0"))
            c.rect(L, st["y"] - 4, R - L, 14, stroke=0, fill=1)
            for (name, _, al), x in zip(cols, xs):
                put(x, name, bold, 7.3, al)
            st["y"] -= 15
            for r in b[2]:
                need(14)
                assert len(r) == len(cols) and all(r), r
                for (_, _, al), x, v in zip(cols, xs, r):
                    put(x, v, reg, 7.8, al)
                c.setStrokeColor(colors.HexColor("#CCCCCC"))
                c.setLineWidth(.4)
                c.line(L, st["y"] - 4, R, st["y"] - 4)
                c.setStrokeColor(colors.black)
                st["y"] -= 14
            st["y"] -= 7
        else:
            raise ValueError(b[0])
    foot()
    c.save()


def pdf_text(path):
    """Text of a PDF as a list of lines. Blank lines are dropped, so line numbers count printed lines."""
    out = subprocess.run(["pdftotext", "-layout", path, "-"], capture_output=True, text=True, check=True).stdout
    return [s.rstrip() for s in out.replace("\f", "\n").split("\n") if s.strip()]


def read_lines(path):
    with open(path, encoding="utf-8") as f:
        return f.read().rstrip("\n").split("\n")


def doc_path(case_dir, doc_id, ext):
    return os.path.join(case_dir, "%s.%s" % (doc_id, ext))
