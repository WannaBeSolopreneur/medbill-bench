"""PDF renderers for MedBill Bench v2 documents (reportlab).

Hospital bill layouts: ub04, portal, summary_detail, chargemaster.
Also: CMS-1500 style physician bill, insurer EOB (initial or revised), Good Faith Estimate, NSA notice and consent form.
Every page carries a synthetic-document notice. Names, IDs, plans and payers are fictional.
"""
import os
from datetime import datetime, timedelta

from reportlab.lib.pagesizes import letter, landscape
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.lib import colors

FONT_DIR = "/usr/share/fonts/truetype/dejavu"
_F = False
NOTICE = "SYNTHETIC SAMPLE FOR MEDBILL BENCH V2 - FICTIONAL PATIENT AND PLAN - NOT A REAL BILL"


def fonts():
    global _F
    if _F:
        return
    for n, f in [("DV", "DejaVuSans.ttf"), ("DVB", "DejaVuSans-Bold.ttf"), ("DVM", "DejaVuSansMono.ttf"),
                 ("DVMB", "DejaVuSansMono-Bold.ttf"), ("DVS", "DejaVuSerif.ttf"), ("DVSB", "DejaVuSerif-Bold.ttf")]:
        pdfmetrics.registerFont(TTFont(n, os.path.join(FONT_DIR, f)))
    _F = True


def money(x, style="plain"):
    if x is None:
        return ""
    v = float(x)
    s = "{:,.2f}".format(abs(v))
    if v < 0:
        if style == "trailing":
            return s + "-"
        if style == "paren":
            return "($" + s + ")"
        if style == "dollar":
            return "-$" + s
        return "-" + s
    return ("$" + s) if style in ("dollar", "paren") else s


def mdY(s):
    if not s:
        return ""
    return datetime.strptime(s[:10], "%Y-%m-%d").strftime("%m/%d/%Y")


ABBR = {"ER", "XR", "CT", "US", "EKG", "IV", "IM/SUBQ", "CBC", "HCG", "RM", "HR", "PNL", "W/", "W/WO", "GI", "EST", "PT", "LVL", "NEB", "INJ", "TAB", "PKT",
        "SUSP", "ODT", "LES", "BX", "IM", "INS", "HC"}


def nice(desc):
    """Portal-style mixed case that keeps abbreviations and strengths readable."""
    return " ".join(w if w in ABBR or any(ch.isdigit() for ch in w) else w.capitalize() for w in desc.split())


EOB_SERVICE = {"045": "Emergency room", "032": "X-ray", "035": "CT scan", "040": "Imaging", "030": "Laboratory", "031": "Pathology lab",
               "026": "IV / injection", "025": "Pharmacy", "063": "Pharmacy", "027": "Medical supplies", "036": "Outpatient surgery",
               "037": "Anesthesia supplies", "071": "Recovery room", "051": "Outpatient clinic", "073": "Heart test (EKG)", "075": "GI procedure",
               "076": "Observation / treatment"}


def eob_service(l, doc):
    """Plans print a generic service category, not the hospital's own charge description."""
    code = l["code"] or ""
    if doc == "hospital_bill":
        return EOB_SERVICE.get((l.get("rev") or "")[:3], "Hospital services")
    if code.startswith("99"):
        return "Doctor visit"
    if code.startswith("0") and len(code) == 5:
        return "Anesthesia"
    return {"7": "Radiology", "8": "Laboratory", "9": "Medical service"}.get(code[:1], "Surgery / procedure")


def code_str(l):
    if not l.get("code"):
        return ""
    return l["code"] + ("".join("-" + m for m in l.get("mods", [])) if l.get("mods") else "")


class Doc:
    def __init__(self, path, size=letter, font="DV"):
        fonts()
        self.c = canvas.Canvas(path, pagesize=size)
        self.W, self.H = size
        self.page = 1
        self.y = self.H - 40
        self.font = font
        self.on_new_page = None

    def notice(self):
        self.c.setFont("DV", 6.5)
        self.c.setFillColor(colors.grey)
        self.c.drawString(30, 18, NOTICE)
        self.c.drawRightString(self.W - 30, 18, "Page %d" % self.page)
        self.c.setFillColor(colors.black)

    def new_page(self):
        self.notice()
        self.c.showPage()
        self.page += 1
        self.y = self.H - 40
        if self.on_new_page:
            self.on_new_page(self)

    def need(self, h):
        if self.y - h < 40:
            self.new_page()

    def text(self, x, s, font=None, size=9, right=False, center=False, color=None):
        self.c.setFont(font or self.font, size)
        if color:
            self.c.setFillColor(color)
        if right:
            self.c.drawRightString(x, self.y, s)
        elif center:
            self.c.drawCentredString(x, self.y, s)
        else:
            self.c.drawString(x, self.y, s)
        if color:
            self.c.setFillColor(colors.black)

    def down(self, h=12):
        self.y -= h

    def hline(self, x1=None, x2=None, w=0.5):
        self.c.setLineWidth(w)
        self.c.line(x1 or 30, self.y, x2 or self.W - 30, self.y)

    def row(self, cols, vals, font=None, size=8.5, h=11):
        """cols: list of (x, align) ; vals: strings."""
        self.need(h)
        for (x, al), v in zip(cols, vals):
            self.text(x, str(v), font=font, size=size, right=(al == "r"))
        self.down(h)

    def save(self):
        self.notice()
        self.c.save()


def wrap(s, n):
    words, out, cur = s.split(), [], ""
    for w in words:
        if len(cur) + len(w) + 1 > n:
            out.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    if cur:
        out.append(cur)
    return out


# ------------------------------------------------------------------ hospital bills
def hosp_header(d, case, title, mono=False):
    h = case["hospital"]
    f = "DVMB" if mono else "DVB"
    d.text(30, h["facility_name"], font=f, size=12)
    d.down(12)
    d.text(30, "%s, %s, %s %s   Tel %s" % (h["address"].title(), h["city"].title(), h["state"], h["zip_code"], h["telephone"]),
           font="DVM" if mono else "DV", size=8)
    d.down(16)
    d.text(30, title, font=f, size=10.5)
    d.down(14)


def patient_block(d, case, mono=False):
    p = case["patient"]
    hb = case["hospital_bill"]
    f = "DVM" if mono else "DV"
    payer = case["payer_line"]
    rows = [("Patient", p["name"], "Statement date", mdY(hb["statement_date"])),
            ("Address", p["address"], "Account #", case["account"]),
            ("Date of birth", p["dob"], "Service dates", "%s - %s" % (mdY(hb["from"]), mdY(hb["through"]))),
            ("Primary payer", payer, "Payment due", mdY(hb["due_date"]))]
    for a, b, cc, dd in rows:
        d.text(30, a + ":", font=f, size=8)
        d.text(110, b[:60], font=f, size=8)
        d.text(380, cc + ":", font=f, size=8)
        d.text(470, dd, font=f, size=8)
        d.down(11)
    d.down(6)


def fap_footer(d, case, mono=False):
    h = case["hospital"]
    d.need(40)
    d.down(8)
    f = "DVM" if mono else "DV"
    d.text(30, "Questions about this bill? Call Patient Financial Services at %s, Mon-Fri 8am-5pm." % h["telephone"], font=f, size=7.5)
    d.down(10)
    d.text(30, "Need help paying? Ask about financial assistance and payment plans. You may request an itemized statement at any time.", font=f, size=7.5)
    d.down(10)


def adjustments_block(d, case, x_amt, style, mono=False, label="PAYMENTS AND ADJUSTMENTS"):
    hb = case["hospital_bill"]
    f = "DVM" if mono else "DV"
    fb = "DVMB" if mono else "DVB"
    d.need(30 + 11 * len(hb["adjustments"]))
    d.text(30, "TOTAL CHARGES", font=fb, size=9)
    d.text(x_amt, money(hb["total_charges"], style), font=fb, size=9, right=True)
    d.down(14)
    if hb["adjustments"]:
        d.text(30, label, font=fb, size=8.5)
        d.down(11)
        for a in hb["adjustments"]:
            d.text(40, mdY(a["date"]), font=f, size=8)
            d.text(110, a["desc"], font=f, size=8)
            d.text(x_amt, money(a["amount"], style), font=f, size=8, right=True)
            d.down(11)
    d.down(4)
    d.hline(300, x_amt + 5)
    d.down(12)
    d.text(30, "PATIENT BALANCE DUE", font=fb, size=10)
    d.text(x_amt, money(hb["balance"], "dollar"), font=fb, size=10, right=True)
    d.down(16)


def render_ub04(case, path):
    d = Doc(path, font="DVM")
    hb = case["hospital_bill"]
    hosp_header(d, case, "PATIENT ITEMIZED STATEMENT - UB-04 DETAIL (FL4 TYPE OF BILL 0131)", mono=True)
    h = case["hospital"]
    d.text(30, "FL5 FED TAX NO %s   FL6 STMT COVERS PERIOD %s THRU %s   FL3a PAT CNTL # %s" %
           (case["hospital_tin"], mdY(hb["from"]), mdY(hb["through"]), case["account"]), font="DVM", size=7.5)
    d.down(11)
    d.text(30, "FL57 CCN %s   FL56 NPI %s   FL50 PAYER %s" % (h["facility_id"], case["hospital_npi"], case["payer_line"][:56]), font="DVM", size=7.5)
    d.down(14)
    patient_block(d, case, mono=True)
    cols = [(30, "l"), (52, "l"), (88, "l"), (300, "l"), (382, "l"), (448, "r"), (530, "r"), (580, "r")]
    hdr = ["LN", "FL42", "FL43 DESCRIPTION", "FL44 HCPCS", "FL45 DATE", "FL46 UN", "FL47 TOT CHG", "FL48 NC"]

    def head(dd):
        dd.row(cols, hdr, font="DVMB", size=7.5)
        dd.hline()
        dd.down(9)
    head(d)
    d.on_new_page = lambda dd: (hosp_header(dd, case, "PATIENT ITEMIZED STATEMENT - CONTINUED", mono=True), head(dd))
    for l in hb["lines"]:
        d.row(cols, ["%02d" % l["ln"], l["rev"], l["desc"][:34], code_str(l) if l["show_code"] else "",
                     mdY(l["date"]), str(l["units"]), money(l["amount"], "trailing"), "0.00"], size=7.5)
    d.hline()
    d.down(10)
    d.row(cols, ["", "0001", "TOTAL CHARGES", "", "", "", money(hb["total_charges"], "trailing"), "0.00"], font="DVMB", size=7.5)
    d.on_new_page = None
    d.down(6)
    adjustments_block(d, case, 530, "trailing", mono=True)
    fap_footer(d, case, mono=True)
    d.save()


def render_portal(case, path):
    d = Doc(path)
    hb = case["hospital_bill"]
    h = case["hospital"]
    c = d.c
    c.setFillColor(colors.HexColor("#1f4e79"))
    c.rect(0, d.H - 60, d.W, 60, fill=1, stroke=0)
    c.setFillColor(colors.white)
    c.setFont("DVB", 13)
    c.drawString(30, d.H - 30, h["facility_name"].title())
    c.setFont("DV", 8.5)
    c.drawString(30, d.H - 45, "Patient Portal  >  Billing  >  Itemized Statement")
    c.setFillColor(colors.black)
    d.y = d.H - 82
    c.setFillColor(colors.HexColor("#eef3f8"))
    c.rect(28, d.y - 50, d.W - 56, 62, fill=1, stroke=0)
    c.setFillColor(colors.black)
    d.text(40, "Amount due", size=8)
    d.text(200, "Due date", size=8)
    d.text(330, "Account", size=8)
    d.text(450, "Statement date", size=8)
    d.down(16)
    d.text(40, money(hb["balance"], "dollar"), font="DVB", size=15)
    d.text(200, mdY(hb["due_date"]), font="DVB", size=11)
    d.text(330, case["account"], font="DVB", size=11)
    d.text(450, mdY(hb["statement_date"]), font="DVB", size=11)
    d.down(16)
    d.text(40, "Guarantor: %s    Coverage on file: %s" % (case["patient"]["name"], case["payer_line"]), size=8)
    d.down(30)
    d.text(30, "Visit details", font="DVB", size=10.5)
    d.down(13)
    d.text(30, "%s visit  |  %s - %s  |  %s" % (case["setting_label"], mdY(hb["from"]), mdY(hb["through"]), h["city"].title() + ", " + h["state"]), size=8)
    d.down(16)
    cols = [(30, "l"), (52, "l"), (112, "l"), (470, "r"), (575, "r")]

    def head(dd):
        dd.c.setFillColor(colors.HexColor("#d9e2ec"))
        dd.c.rect(28, dd.y - 3, dd.W - 56, 13, fill=1, stroke=0)
        dd.c.setFillColor(colors.black)
        dd.row(cols, ["#", "Date", "Description", "Qty", "Amount"], font="DVB", size=8)
    head(d)
    d.on_new_page = head
    for l in hb["lines"]:
        d.row(cols, [str(l["ln"]), mdY(l["date"]), nice(l["desc"])[:50],
                     str(l["units"]), money(l["amount"], "dollar")], size=8)
    d.on_new_page = None
    d.down(4)
    d.text(30, "Procedure codes are not shown online. Contact us for a coded statement.", size=7)
    d.down(16)
    d.text(30, "Account activity", font="DVB", size=10.5)
    d.down(14)
    adjustments_block(d, case, 575, "dollar", label="Payments, adjustments and credits")
    fap_footer(d, case)
    d.save()


def render_summary_detail(case, path):
    d = Doc(path, font="DVS")
    hb = case["hospital_bill"]
    hosp_header(d, case, "PATIENT STATEMENT - SUMMARY OF CHARGES")
    patient_block(d, case)
    groups = {}
    names = {"045": "EMERGENCY ROOM", "032": "RADIOLOGY - DIAGNOSTIC", "035": "CT SCAN", "030": "LABORATORY",
             "031": "PATHOLOGY", "026": "IV THERAPY", "025": "PHARMACY", "063": "DRUGS - DETAILED CODING",
             "027": "MEDICAL/SURGICAL SUPPLIES", "036": "OPERATING ROOM", "037": "ANESTHESIA", "071": "RECOVERY ROOM",
             "040": "OTHER IMAGING", "051": "CLINIC", "076": "OBSERVATION/TREATMENT RM", "073": "EKG/ECG", "075": "GI SERVICES"}
    for l in hb["lines"]:
        k = l["rev"][:3]
        groups.setdefault(k, 0.0)
        groups[k] += l["amount"]
    cols = [(30, "l"), (90, "l"), (520, "r")]
    d.row(cols, ["REV", "DEPARTMENT", "CHARGES"], font="DVSB", size=8.5)
    d.hline()
    d.down(10)
    for k in sorted(groups):
        d.row(cols, [k + "X", names.get(k, "OTHER SERVICES"), money(groups[k], "paren")], size=8.5)
    d.down(4)
    adjustments_block(d, case, 520, "paren")
    d.text(30, "An itemized detail of charges follows on the next pages.", size=8)
    d.down(10)
    fap_footer(d, case)
    # detail pages: force page breaks every 6 lines with page subtotal and balance forward
    d.new_page()
    cols = [(30, "l"), (55, "l"), (120, "l"), (165, "l"), (390, "l"), (460, "r"), (560, "r")]
    hdr = ["LN", "DATE", "REV", "DESCRIPTION", "CPT/HCPCS", "QTY", "AMOUNT"]
    running = 0.0
    chunk = 6
    lines = hb["lines"]
    for i in range(0, len(lines), chunk):
        if i:
            d.new_page()
        hosp_header(d, case, "DETAIL OF CHARGES (continued)" if i else "DETAIL OF CHARGES")
        if i:
            d.text(30, "BALANCE FORWARD FROM PREVIOUS PAGE", font="DVSB", size=8.5)
            d.text(560, money(running, "paren"), font="DVSB", size=8.5, right=True)
            d.down(14)
        d.row(cols, hdr, font="DVSB", size=8)
        d.hline()
        d.down(10)
        sub = 0.0
        for l in lines[i:i + chunk]:
            d.row(cols, [str(l["ln"]), mdY(l["date"]), l["rev"], l["desc"][:36], code_str(l) if l["show_code"] else "",
                         str(l["units"]), money(l["amount"], "paren")], size=8)
            sub += l["amount"]
        running += sub
        d.down(4)
        d.text(165, "PAGE SUBTOTAL", font="DVSB", size=8.5)
        d.text(560, money(sub, "paren"), font="DVSB", size=8.5, right=True)
        d.down(12)
        d.text(165, "RUNNING TOTAL OF CHARGES", font="DVSB", size=8.5)
        d.text(560, money(running, "paren"), font="DVSB", size=8.5, right=True)
        d.down(12)
    d.save()


def render_chargemaster(case, path):
    d = Doc(path, font="DVM")
    hb = case["hospital_bill"]
    hosp_header(d, case, "DETAILED PATIENT ACCOUNT LEDGER", mono=True)
    patient_block(d, case, mono=True)
    cols = [(30, "l"), (52, "l"), (112, "l"), (168, "l"), (198, "l"), (420, "l"), (480, "r"), (575, "r")]
    hdr = ["LN", "SVC DATE", "CDM#", "REV", "CHARGE DESCRIPTION", "CODE", "QTY", "CHARGE"]
    d.row(cols, hdr, font="DVMB", size=7.5)
    d.hline()
    d.down(9)
    for l in hb["lines"]:
        d.row(cols, ["%03d" % l["ln"], mdY(l["date"]), l["cdm"], l["rev"], ("HC " + l["desc"])[:36],
                     code_str(l) if l["show_code"] else "", str(l["units"]), money(l["amount"])], size=7.5)
    d.hline()
    d.down(10)
    adjustments_block(d, case, 575, "plain", mono=True, label="LEDGER POSTINGS (PAYMENTS / ADJ / CREDITS)")
    d.text(30, "CODE column blank = no HCPCS on chargemaster line (code assigned at claim level).", font="DVM", size=7)
    d.down(10)
    fap_footer(d, case, mono=True)
    d.save()


HOSPITAL_RENDERERS = {"ub04": render_ub04, "portal": render_portal, "summary_detail": render_summary_detail,
                      "chargemaster": render_chargemaster}


# ------------------------------------------------------------------ physician bill
def render_physician(case, path):
    d = Doc(path)
    pb = case["physician_bill"]
    p = case["patient"]
    d.text(30, pb["group"], font="DVB", size=12)
    d.down(12)
    d.text(30, pb["address"] + "   TIN " + pb["tin"] + "   NPI " + pb["npi"], size=8)
    d.down(16)
    d.text(30, "PROFESSIONAL SERVICES STATEMENT - CLAIM DETAIL (CMS-1500 STYLE)", font="DVB", size=10)
    d.down(15)
    boxes = [("1a INSURED ID", p["member_id"] if case["insured"] else "SELF-PAY"), ("2 PATIENT", p["name"]),
             ("3 DOB", p["dob"]), ("11c PLAN", case["plan_name"]),
             ("32 SERVICE FACILITY", case["hospital"]["facility_name"]), ("33 BILLING PROVIDER", pb["group"]),
             ("SPECIALTY", pb["specialty"].title()), ("26 PATIENT ACCT", pb["account"]),
             ("STATEMENT DATE", mdY(pb["statement_date"])), ("29 PAYMENTS", "See below")]
    for i in range(0, len(boxes), 2):
        for j, (a, b) in enumerate(boxes[i:i + 2]):
            x = 30 + j * 280
            d.text(x, a, font="DVB", size=7)
            d.text(x + 100, str(b)[:44], size=8)
        d.down(12)
    d.down(6)
    cols = [(30, "l"), (60, "l"), (125, "l"), (155, "l"), (225, "l"), (430, "r"), (470, "r"), (560, "r")]
    d.row(cols, ["24", "A DATE", "B POS", "D CPT/MOD", "DESCRIPTION", "G UNITS", "J NPI", "F CHARGES"], font="DVB", size=7.5)
    d.hline()
    d.down(10)
    for l in pb["lines"]:
        d.row(cols, [str(l["ln"]), mdY(l["date"]), l["pos"], code_str(l), l["desc"][:36], str(l["units"]),
                     pb["npi"][-4:], money(l["amount"], "dollar")], size=8)
    d.hline()
    d.down(12)
    d.text(30, "28 TOTAL CHARGE", font="DVB", size=9)
    d.text(560, money(pb["total_charges"], "dollar"), font="DVB", size=9, right=True)
    d.down(14)
    for a in pb["adjustments"]:
        d.text(40, mdY(a["date"]), size=8)
        d.text(110, a["desc"], size=8)
        d.text(560, money(a["amount"], "dollar"), size=8, right=True)
        d.down(11)
    d.down(4)
    d.hline(330, 565)
    d.down(13)
    d.text(30, "AMOUNT YOU OWE", font="DVB", size=11)
    d.text(560, money(pb["balance"], "dollar"), font="DVB", size=11, right=True)
    d.down(18)
    d.text(30, "This statement covers only the services listed above. Other providers may bill you separately.", size=7.5)
    d.down(10)
    d.text(30, "Please pay within 30 days. Questions: call our billing office.", size=7.5)
    d.save()


# ------------------------------------------------------------------ EOB
PAYER_STYLE = {"bcbs": "#0b5394", "uhc": "#002677", "aetna": "#7d3f98", "cigna": "#00788a"}


def render_eob(case, eob, path):
    size = landscape(letter)
    d = Doc(path, size=size)
    plan = eob["plan"]
    p = eob["patient"]
    col = colors.HexColor(PAYER_STYLE[plan["style"]])
    c = d.c
    c.setFillColor(col)
    c.rect(0, d.H - 54, d.W, 54, fill=1, stroke=0)
    c.setFillColor(colors.white)
    c.setFont("DVB", 15)
    c.drawString(30, d.H - 30, plan["payer"])
    c.setFont("DV", 9)
    c.drawString(30, d.H - 45, "Explanation of Benefits" + ("  -  Revised" if eob["revised"] else ""))
    c.setFont("DVB", 12)
    c.drawRightString(d.W - 30, d.H - 32, "THIS IS NOT A BILL")
    c.setFillColor(colors.black)
    d.y = d.H - 74
    info = [("Member", p["name"]), ("Member ID", p["member_id"]), ("Group #", p["group"]),
            ("Plan", plan["plan"]), ("Plan type", plan["plan_type"]), ("Statement date", mdY(eob["processed"]))]
    for i in range(0, len(info), 3):
        for j, (a, b) in enumerate(info[i:i + 3]):
            d.text(30 + j * 250, a + ":", font="DVB", size=8.5)
            d.text(30 + j * 250 + 80, b, size=8.5)
        d.down(12)
    if eob["revised"]:
        d.down(2)
        d.text(30, "This statement replaces an earlier statement for the claim below.", size=8)
        d.down(10)
    d.down(6)
    cols = [(26, "l"), (78, "l"), (186, "l"), (264, "r"), (318, "r"), (366, "r"), (418, "r"), (466, "r"), (508, "r"),
            (560, "r"), (612, "r"), (660, "r"), (668, "l")]
    hdr = {"bcbs": ["Svc date", "Service", "Code", "Billed", "Plan disc.", "Allowed", "Not cov.", "Deductible", "Copay", "Coins.", "Plan paid", "You owe", "Remarks"],
           "uhc": ["Date", "Type of service", "Code", "Amt billed", "Discounts", "Allowed", "Not cov.", "Deductible", "Copay", "Coins.", "Plan paid", "You owe", "Notes"],
           "aetna": ["Date", "Service", "Code", "Billed", "Mbr savings", "Mbr rate", "Not payable", "Deductible", "Copay", "Coins.", "Plan share", "Your share", "Remarks"],
           "cigna": ["Service dt", "Service", "Code", "Billed", "Discount", "Allowed", "Not cov.", "Deductible", "Copay", "Coins.", "Plan paid", "You owe", "See notes"]}[plan["style"]]
    all_codes = set()
    for cl in eob["claims"]:
        d.need(70)
        d.text(30, "Claim # %s   |   Provider: %s   |   %s   |   Patient: %s" % (cl["claim_no"], cl["provider"], cl["network"], p["name"]),
               font="DVB", size=8.5)
        d.down(13)
        d.c.setFillColor(colors.HexColor("#eeeeee"))
        d.c.rect(28, d.y - 3, d.W - 56, 12, fill=1, stroke=0)
        d.c.setFillColor(colors.black)
        d.row(cols, hdr, font="DVB", size=6.6)
        for l in cl["lines"]:
            all_codes.update(l["codes"])
            d.row(cols, [mdY(l["date"]), eob_service(l, cl["doc"])[:24], l["code"] or "", money(l["billed"]), money(l["discount"]),
                         money(l["allowed"]), money(l["not_covered"]), money(l["deductible"]), money(l["copay"]),
                         money(l["coinsurance"]), money(l["plan_paid"]), money(l["you_owe"]), " ".join(l["codes"])], size=6.8)
        d.hline()
        d.down(10)
        d.row(cols, ["Claim totals", "", "", money(cl["total_billed"]), money(cl["total_discount"]), money(cl["total_allowed"]),
                     money(cl["total_not_covered"]), money(cl["total_deductible"]), money(cl["total_copay"]),
                     money(cl["total_coinsurance"]), money(cl["total_plan_paid"]), money(cl["total_you_owe"]), ""], font="DVB", size=6.8)
        d.text(30, "What you owe this provider for this claim:", font="DVB", size=9)
        d.text(330, money(cl["total_you_owe"], "dollar"), font="DVB", size=10, right=True)
        d.down(12)
        if cl.get("nsa_note"):
            d.text(30, "Cost sharing for this claim was calculated under the federal No Surprises Act.", size=7.5)
            d.down(9)
        d.down(8)
    # YTD tracker
    d.need(80)
    d.text(30, "Your plan year progress (in-network, individual)", font="DVB", size=9.5)
    d.down(13)
    first, last = eob["claims"][0]["ytd_before"], eob["claims"][-1]["ytd_after"]
    ycols = [(30, "l"), (250, "r"), (380, "r"), (510, "r")]
    d.row(ycols, ["", "Plan year limit", "Met before this statement", "Met after this statement"], font="DVB", size=8)
    d.row(ycols, ["Deductible", money(plan["deductible"], "dollar"), money(first["ded_met"], "dollar"), money(last["ded_met"], "dollar")], size=8)
    d.row(ycols, ["Out-of-pocket maximum", money(plan["oop_max"], "dollar"), money(first["oop_met"], "dollar"), money(last["oop_met"], "dollar")], size=8)
    d.down(4)
    d.text(30, "In-network benefits: %d%% coinsurance on the allowed amount after the deductible%s." % (
        round(plan["coins"] * 100),
        ("; %s copay for the hospital ER visit charge instead of deductible and coinsurance" % money(plan["er_copay"], "dollar")) if plan["er_copay"] else ""), size=7.5)
    d.down(9)
    d.text(30, ("Out-of-network benefits: %d%% coinsurance after the same deductible, plus any amount above the allowed amount. "
                "These do not count toward the in-network out-of-pocket maximum." % round(plan["oon_coins"] * 100)) if plan["oon_coins"]
           else "Out-of-network benefits: emergency care only.", size=7.5)
    d.down(14)
    # remark legend
    from .constants import CARC, RARC, GROUP_CODES
    d.need(20 + 10 * len(all_codes))
    d.text(30, "Remark code explanations", font="DVB", size=9)
    d.down(11)
    for code in sorted(all_codes):
        if "-" in code:
            g, n = code.split("-", 1)
            desc = "%s (%s): %s" % (code, GROUP_CODES.get(g, g), CARC.get(n, ""))
        else:
            desc = "%s: %s" % (code, RARC.get(code, ""))
        for ln in wrap(desc, 160):
            d.text(30, ln, size=7)
            d.down(9)
    d.down(6)
    d.text(30, "Questions or appeals: call %s. You have 180 days to file an appeal." % plan["phone"], size=7.5)
    d.save()


# ------------------------------------------------------------------ GFE and consent
def render_gfe(case, path):
    d = Doc(path)
    g = case["good_faith_estimate"]
    p = case["patient"]
    d.text(30, "Good Faith Estimate for Health Care Items and Services", font="DVB", size=13)
    d.down(16)
    d.text(30, "Under the No Surprises Act, uninsured or self-pay patients have the right to receive a Good Faith Estimate.", size=8)
    d.down(16)
    for a, b in [("Patient", p["name"]), ("Date of birth", p["dob"]), ("Estimate issued", mdY(g["issued"])),
                 ("Service scheduled for", mdY(g["scheduled"])), ("Reason for service", g["diagnosis"])]:
        d.text(30, a + ":", font="DVB", size=8.5)
        d.text(160, b, size=8.5)
        d.down(12)
    d.down(6)
    grand = 0.0
    for blk in g["blocks"]:
        d.text(30, "%s (%s)" % (blk["provider"], blk["provider_type"]), font="DVB", size=9.5)
        d.down(12)
        cols = [(40, "l"), (110, "l"), (420, "r"), (560, "r")]
        d.row(cols, ["Code", "Service", "Qty", "Estimated cost"], font="DVB", size=8)
        for code, desc, qty, est in blk["items"]:
            d.row(cols, [code, desc, str(qty), money(est * qty, "dollar")], size=8)
        d.row(cols, ["", "Total estimated cost for this provider", "", money(blk["total"], "dollar")], font="DVB", size=8.5)
        grand += blk["total"]
        d.down(6)
    d.text(30, "TOTAL ESTIMATED COST", font="DVB", size=10)
    d.text(560, money(grand, "dollar"), font="DVB", size=10, right=True)
    d.down(20)
    for ln in wrap("Disclaimer: This Good Faith Estimate shows the costs of items and services that are reasonably expected for your health care needs. "
                   "The estimate is based on information known at the time it was created. If you are billed for more than this Good Faith Estimate, you have the right to dispute the bill. "
                   "You may contact the health care provider or facility to let them know the billed charges are higher, ask them to update the bill, or ask if there is financial assistance available. "
                   "You may also start a dispute resolution process with the U.S. Department of Health and Human Services (HHS). Save a copy or picture of this Good Faith Estimate.", 120):
        d.text(30, ln, size=7.5)
        d.down(9)
    d.save()


def render_consent(case, path):
    d = Doc(path)
    cf = case["consent_form"]
    p = case["patient"]
    d.text(30, "Surprise Billing Protection Form", font="DVB", size=13)
    d.down(14)
    d.text(30, "Notice and consent to be treated by an out-of-network provider", size=9)
    d.down(18)
    for ln in wrap("You are getting this notice because %s (%s) is not in your health plan's network. Your care is scheduled at %s. "
                   "If you sign this form, you may pay more because the provider can bill you for more than your in-network cost sharing. "
                   "You are not required to sign this form, and you can choose to get care from an in-network provider." %
                   (cf["provider"], cf["specialty"], cf["facility"]), 115):
        d.text(30, ln, size=8.5)
        d.down(11)
    d.down(6)
    for a, b in [("Patient", p["name"]), ("Out-of-network provider", cf["provider"]), ("Provider specialty", cf["specialty"].title()),
                 ("Facility", cf["facility"]), ("Date appointment scheduled", mdY(cf["scheduled"])),
                 ("Date of service", mdY(cf["service"])), ("Estimate of what you could be charged", money(cf["estimate"], "dollar"))]:
        d.text(30, a + ":", font="DVB", size=8.5)
        d.text(230, b, size=8.5)
        d.down(12)
    d.down(16)
    d.text(30, "Patient signature:  %s (signed electronically)" % p["name"], size=9)
    d.down(13)
    dt = datetime.strptime(cf["signed"], "%Y-%m-%d %H:%M")
    d.text(30, "Date and time signed:  %s" % dt.strftime("%m/%d/%Y %I:%M %p"), size=9)
    d.down(20)
    d.text(30, "Keep a copy of this form for your records.", size=7.5)
    d.save()
