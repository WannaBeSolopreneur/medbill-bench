"""On-device bill parsing for MedBill Bench.

extract_pdf_text(pdf_path)      pdftotext -layout (fallback pypdf)
extract_photo_text(image_path)  RapidOCR on CPU, deskew from OCR box angles, row reconstruction
parse_bill_deterministic(raw_text, bill_id)  raw text -> structured bill JSON for auditor.audit_bill

Zero leakage: nothing here reads dataset/bills_json or dataset/ground_truth. The only
inputs are the PDF or photo file, and the public CMS Hospital General Information table
inside data/cms_reference.db (used to resolve the hospital's CMS facility id from the
printed name, street address, state and ZIP).
"""
import difflib
import math
import os
import re
import sqlite3
import subprocess
import unicodedata

from .cms_lookup import BASE, DEFAULT_DB

# ------------------------------------------------------------------ extraction
def extract_pdf_text(pdf_path):
    try:
        out = subprocess.run(["pdftotext", "-layout", str(pdf_path), "-"], capture_output=True,
                             text=True, timeout=60)
        if out.returncode == 0 and out.stdout.strip():
            return out.stdout
    except (OSError, subprocess.TimeoutExpired):
        pass
    from pypdf import PdfReader
    return "\n".join((p.extract_text() or "") for p in PdfReader(str(pdf_path)).pages)


_OCR = None


def _ocr_engine():
    global _OCR
    if _OCR is None:
        from rapidocr_onnxruntime import RapidOCR
        _OCR = RapidOCR()
    return _OCR


def _boxes(result):
    items = []
    for box, txt, conf in result or []:
        xs = [p[0] for p in box]
        ys = [p[1] for p in box]
        items.append({"x0": min(xs), "x1": max(xs), "yc": sum(ys) / 4.0, "h": max(ys) - min(ys),
                      "text": txt, "conf": float(conf), "box": box})
    return items


def _skew_angle(result):
    angs = []
    for box, txt, conf in result or []:
        (x0, y0), (x1, y1) = box[0], box[1]
        if x1 - x0 > 80:
            angs.append(math.degrees(math.atan2(y1 - y0, x1 - x0)))
    if not angs:
        return 0.0
    angs.sort()
    return angs[len(angs) // 2]


def reconstruct_lines(items, tol_ratio=0.5):
    """Group OCR boxes into rows by vertical center, then sort each row left to right."""
    items = sorted(items, key=lambda d: d["yc"])
    rows = []
    for d in items:
        for r in rows:
            if abs(r["yc"] - d["yc"]) < tol_ratio * max(d["h"], 8):
                r["items"].append(d)
                r["yc"] = sum(i["yc"] for i in r["items"]) / len(r["items"])
                break
        else:
            rows.append({"yc": d["yc"], "items": [d]})
    out = []
    for r in rows:
        out.append("   ".join(i["text"] for i in sorted(r["items"], key=lambda i: i["x0"])))
    return out


def extract_photo_text(image_path, deskew=True, return_meta=False):
    import numpy as np
    from PIL import Image
    ocr = _ocr_engine()
    im = Image.open(image_path).convert("RGB")
    angle = 0.0
    if deskew:
        res, _ = ocr(np.array(im))
        angle = _skew_angle(res)
        if abs(angle) > 0.2:
            # PIL rotates counter-clockwise for positive angles. Text sloping down to the
            # right has a positive atan2 angle in image coordinates, so rotating by +angle
            # levels it (verified on the phone-photo set).
            im = im.rotate(angle, resample=Image.BICUBIC, expand=True, fillcolor=(255, 255, 255))
    res, _ = ocr(np.array(im))
    items = _boxes(res)
    text = "\n".join(reconstruct_lines(items))
    if return_meta:
        return text, {"deskew_angle_deg": round(angle, 2), "ocr_boxes": len(items),
                      "mean_conf": round(sum(i["conf"] for i in items) / len(items), 4) if items else None}
    return text


# ------------------------------------------------------------------ helpers
MONEY_RE = re.compile(r"(?<![\d/.,])\$?\s?(\d{1,3}(?:,\d{3})+|\d+)\.(\d{2})(?!\d)")
DATE_RE = re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b")
MODIFIERS = {"25", "26", "59", "76", "77", "91", "XE", "XS", "XP", "XU", "TC", "LT", "RT", "50"}
GROUPS = ["EMERGENCY PHYSICIANS OF", "HOSPITALIST GROUP AT", "RADIOLOGY ASSOCIATES OF"]


def normalize_text(t):
    t = unicodedata.normalize("NFKC", t or "")
    t = t.replace("\u00a0", " ").replace("\f", "\n")
    # OCR sometimes glues a date to the code that follows it: 03/11/202771045
    t = re.sub(r"(\d{2}/\d{2}/\d{4})(?=[0-9A-Z])", r"\1 ", t)
    return t


def squash(s):
    return re.sub(r"[^A-Z0-9]", "", (s or "").upper())


def _money(m):
    return float((m.group(1) + "." + m.group(2)).replace(",", ""))


def _iso(d):
    m = DATE_RE.search(d or "")
    if not m:
        return None
    mm, dd, yy = m.groups()
    return "%s-%02d-%02d" % (yy, int(mm), int(dd))


def _amount_after_label(lines, label_re, exclude_re=None):
    for ln in lines:
        s = squash(ln)
        if re.search(label_re, s) and not (exclude_re and re.search(exclude_re, s)):
            ms = list(MONEY_RE.finditer(ln))
            if ms:
                return _money(ms[-1])
    return None


# ------------------------------------------------------------------ line items
def _parse_item_line(ln):
    ms = list(MONEY_RE.finditer(ln))
    if len(ms) < 2:
        return None
    head = ln[: ms[0].start()]
    # tokens before the first amount
    toks = head.split()
    if not toks:
        return None
    date = None
    dm = DATE_RE.search(head)
    if dm:
        date = _iso(dm.group(0))
    # HCPCS candidate: 5 digits or letter + 4 digits, not part of a date
    head_nodate = DATE_RE.sub(" ", head)
    cands = re.findall(r"(?<![0-9A-Z])(\d{5}|\d{4}[A-Z]|[A-Z]\d{4})(?![0-9A-Z])", head_nodate.upper())
    if not cands:
        return None
    code = cands[-1] if len(cands) == 1 else cands[-1]
    rev = None
    if len(cands) >= 1:
        # revenue code: a 4-digit token before the HCPCS (UB-04)
        pre = head_nodate.upper().split(code)[0]
        rm = re.findall(r"(?<!\d)(\d{4})(?!\d)", pre)
        if rm:
            rev = rm[-1]
    # modifier: token right after the code
    modifier = None
    after = head_nodate.upper().split(code, 1)[1] if code in head_nodate.upper() else ""
    for tk in after.split()[:2]:
        tk2 = re.sub(r"[^0-9A-Z]", "", tk)
        if tk2 in MODIFIERS:
            modifier = tk2
            break
        if re.search(r"[A-Z]{3,}", tk2):
            break
    amounts = [_money(m) for m in ms]
    # units: integer token between code and first amount
    units = None
    tail_toks = after.split()
    for tk in reversed(tail_toks):
        if re.fullmatch(r"\d{1,3}", tk) and tk not in MODIFIERS or re.fullmatch(r"\d{1,3}", tk) and units is None and tk not in ("25", "26", "50", "59", "76", "77", "91"):
            units = float(tk)
            break
    unit_price = amounts[-2]
    line_total = amounts[-1]
    if units is None:
        units = round(line_total / unit_price) if unit_price else 1.0
        if units < 1:
            units = 1.0
    desc = after
    if modifier:
        desc = re.sub(r"^\s*" + modifier + r"\b", "", desc, flags=re.I)
    desc = re.sub(r"\s+\d{1,3}\s*$", "", desc).strip()
    return {
        "revenue_code": rev, "hcpcs": code, "modifier": modifier, "description": desc,
        "units": units, "unit_price": unit_price, "line_total": line_total, "service_date": date,
    }


# ------------------------------------------------------------------ hospital resolution
_HOSP = None


def _hospitals(db_path=DEFAULT_DB):
    global _HOSP
    if _HOSP is None:
        con = sqlite3.connect(db_path)
        con.row_factory = sqlite3.Row
        _HOSP = [dict(r) for r in con.execute(
            "SELECT facility_id, facility_name, address, city, state, zip_code, hospital_type FROM hospitals ORDER BY facility_id")]
        con.close()
    return _HOSP


def _sim(a, b):
    a, b = squash(a), squash(b)
    if not a or not b:
        return 0.0
    if a in b or b in a:
        return 0.95 * min(len(a), len(b)) / max(len(a), len(b)) + 0.05
    return difflib.SequenceMatcher(None, a, b).ratio()


def resolve_hospital(lines, state, zip_code, db_path=DEFAULT_DB):
    """Find the CMS facility that issued the bill using printed name, street, state and ZIP."""
    hs = _hospitals(db_path)
    header = lines[:8]
    header_sq = squash(" ".join(header))
    pool = hs
    if zip_code:
        z = [h for h in hs if (h["zip_code"] or "")[:5] == zip_code]
        if z:
            pool = z
    if state and pool is hs:
        pool = [h for h in hs if h["state"] == state]
    best, best_score, why = None, 0.0, None
    for h in pool:
        name_score = max(_sim(h["facility_name"], x) for x in header) if header else 0.0
        # provider group prefixes on CMS-1500 statements, e.g. "Radiology Associates of <hospital>"
        for g in GROUPS:
            if g.replace(" ", "") in header_sq:
                idx = header_sq.find(g.replace(" ", "")) + len(g.replace(" ", ""))
                name_score = max(name_score, _sim(h["facility_name"], header_sq[idx: idx + len(squash(h["facility_name"])) + 4]))
        if squash(h["facility_name"]) and squash(h["facility_name"]) in header_sq:
            name_score = max(name_score, 1.0)
        addr_score = 0.0
        if h.get("address"):
            addr_score = max(_sim(h["address"], x.split(",")[0]) for x in lines[:8]) if lines else 0.0
            if squash(h["address"]) in squash(" ".join(lines[:8])):
                addr_score = 1.0
        score = max(name_score, 0.9 * addr_score)
        if pool is not hs and len(pool) == 1 and zip_code:
            score = max(score, 0.6)
        if h.get("hospital_type") == "Acute Care Hospitals":
            score += 0.001  # tie-break only, duplicate CMS records can share name and address
        if score > best_score:
            best, best_score = h, score
    if best is None or best_score < 0.55:
        return None, round(best_score, 3)
    return best, round(best_score, 3)


# ------------------------------------------------------------------ main parser
def detect_bill_type(text):
    s = squash(text)
    ub = sum(k in s for k in ["UB04", "ITEMIZEDHOSPITALBILL", "PATIENTITEMIZEDLEDGER", "REVCD"])
    ub += 1 if re.search(r"\bREV\b", text.upper()) else 0
    pfs = sum(k in s for k in ["CMS1500", "PROFESSIONAL", "CPTHCPCS", "ENCOUNTERBILLINGSUMMARY"])
    return "ub04" if ub > pfs else "cms1500"


def parse_bill_deterministic(raw_text, bill_id=None, db_path=DEFAULT_DB):
    text = normalize_text(raw_text)
    lines = [l.rstrip() for l in text.splitlines() if l.strip()]
    bill_type = detect_bill_type(text)
    joined = "\n".join(lines)
    sq_all = squash(joined)

    # address: ", City, ST 12345" (OCR may drop spaces or read 0 as O)
    state = zip_code = None
    street = None
    for ln in lines[:10]:
        m = re.search(r"[,.]\s*([A-Za-z .'-]+?)[,.]?\s*([A-Z]{2})\s*(\d{5})(?:-\d{4})?(?!\d)", ln)
        if m:
            state = m.group(2).replace("0", "O")
            zip_code = m.group(3)
            street = ln
            break

    # service date
    service_date = None
    for ln in lines:
        s = squash(ln)
        if "STATEMENTDATE" in s and not re.search(r"SERVICE|DOS", s):
            # could still contain DOS on same line (template C)
            pass
        m = re.search(r"(?i)(service\s*date|date\s*of\s*service|\bDOS\b)\s*:?\s*(\d{1,2}/\d{1,2}/\d{4})", ln)
        if m:
            service_date = _iso(m.group(2))
            break

    # line items
    items = []
    in_table = False
    for ln in lines:
        s = squash(ln)
        if not in_table:
            if ("DESCRIPTION" in s or "SERVICEDESCRIPTION" in s) and ("TOTAL" in s or "AMOUNT" in s):
                in_table = True
            continue
        if re.search(r"TOTALCHARGES", s):
            break
        it = _parse_item_line(ln)
        if it:
            items.append(it)
    if not items:  # header row not recognized, scan everything
        for ln in lines:
            if re.search(r"(?i)total\s*charges", ln):
                break
            it = _parse_item_line(ln)
            if it:
                items.append(it)
    if service_date is None:
        ds = [i["service_date"] for i in items if i["service_date"]]
        service_date = ds[0] if ds else None
    line_items = []
    for n, it in enumerate(items, 1):
        d = {"line_number": n, "revenue_code": it["revenue_code"] if bill_type == "ub04" else None,
             "hcpcs": it["hcpcs"], "modifier": it["modifier"], "description": it["description"],
             "units": it["units"], "unit_price": it["unit_price"], "line_total": it["line_total"]}
        if it["service_date"]:
            d["service_date"] = it["service_date"]
        line_items.append(d)

    # totals
    stated_total = _amount_after_label(lines, r"TOTALCHARGES", exclude_re=r"QTY|UNITCHARGE|DESCRIPTION")
    gfe = _amount_after_label(lines, r"GOODFAITHESTIMATE")
    est_resp = _amount_after_label(lines, r"ESTIMATEDPATIENTRESPONSIBILITY")
    oon_bal = _amount_after_label(lines, r"OUTOFNETWORKBALANCEBILLED")
    amount_due = _amount_after_label(lines, r"AMOUNTDUEFROMPATIENT")
    patient_resp = est_resp if est_resp is not None else (oon_bal if oon_bal is not None else amount_due)

    # insurance status
    if "OUTOFNETWORK" in sq_all:
        status = "insured_out_of_network_er"
    elif "UNINSURED" in sq_all or "SELFPAY" in sq_all:
        status = "uninsured_self_pay"
    else:
        status = "insured_in_network"
    oon_flag = status == "insured_out_of_network_er" and (oon_bal is not None or "BALANCEBILLED" in sq_all)

    # hospital
    hosp, hscore = resolve_hospital(lines, state, zip_code, db_path)
    hospital_name = hosp["facility_name"] if hosp else None
    if hosp:
        state = state or hosp["state"]
        zip_code = zip_code or hosp["zip_code"]

    # PFS setting for professional bills: office visit codes mean non-facility
    pfs_setting = None
    locality = None
    if bill_type == "cms1500":
        office = any(re.fullmatch(r"9920[2-5]|9921[1-5]", li["hcpcs"]) for li in line_items)
        pfs_setting = "nonfacility" if office else "facility"
        locality = _single_locality(state, db_path)

    return {
        "bill_id": bill_id,
        "bill_type": bill_type,
        "hospital_facility_id": hosp["facility_id"] if hosp else None,
        "hospital_name": hospital_name,
        "state": state,
        "zip_code": zip_code,
        "locality_name": locality,
        "pfs_setting": pfs_setting,
        "service_date": service_date,
        "patient_insurance_status": status,
        "good_faith_estimate": gfe,
        "patient_responsibility": patient_resp,
        "out_of_network_balance_billed": bool(oon_flag),
        "stated_total": stated_total,
        "line_items": line_items,
        "parser": {"hospital_match_score": hscore, "source": "deterministic text parser"},
    }


_LOC = {}


def _single_locality(state, db_path=DEFAULT_DB):
    """If a state has exactly one PFS locality, use it. Otherwise the locality is not printed
    on the bill, so leave it unset and let the lookup use national GPCI values."""
    if not state:
        return None
    if state not in _LOC:
        con = sqlite3.connect(db_path)
        rows = con.execute("SELECT DISTINCT locality_name FROM gpci WHERE state=?", (state,)).fetchall()
        con.close()
        _LOC[state] = rows[0][0] if len(rows) == 1 else None
    return _LOC[state]
