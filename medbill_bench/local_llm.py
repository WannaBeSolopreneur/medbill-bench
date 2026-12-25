"""Small local LLM (Qwen2.5-1.5B-Instruct Q4_K_M GGUF) pipelines for MedBill Bench.

Runs 100% on CPU through llama-cpp-python.

naked_audit(raw_text, bill_id)
    The model reads the raw bill text and writes audit findings itself. It has no access to
    cms_reference.db, nsa_501r_rules.json or auditor.py. Output is constrained to a JSON schema.

harness_extract_and_audit(raw_text, bill_id)
    The model extracts the structured bill JSON from the raw text (schema constrained).
    The extracted JSON is normalized (types, dates, hospital identity via the public CMS
    hospital table) and then audited by the deterministic auditor.py.

No function here reads dataset/bills_json or dataset/ground_truth.
"""
import json
import os
import re
import time

from .cms_lookup import BASE
from .parser import normalize_text, resolve_hospital, _single_locality, detect_bill_type

DEFAULT_MODEL = os.path.join(BASE, "models", "qwen2.5-1.5b-instruct-q4_k_m.gguf")
TRAP_TYPES = [
    "duplicate_charge", "ncci_unbundling", "mue_violation", "extreme_markup",
    "math_error", "charity_care_eligible", "nsa_gfe_violation",
]

_LLM = None
_GRAMMARS = {}


def get_llm(model_path=DEFAULT_MODEL, n_threads=8, n_ctx=4096):
    global _LLM
    if _LLM is None:
        from llama_cpp import Llama
        _LLM = Llama(model_path=model_path, n_threads=n_threads, n_ctx=n_ctx, verbose=False, seed=42)
    return _LLM


def _grammar(schema):
    from llama_cpp import LlamaGrammar
    key = json.dumps(schema, sort_keys=True)
    if key not in _GRAMMARS:
        _GRAMMARS[key] = LlamaGrammar.from_json_schema(key, verbose=False)
    return _GRAMMARS[key]


def _chat(messages, schema, max_tokens):
    llm = get_llm()
    t = time.time()
    out = llm.create_chat_completion(messages=messages, temperature=0.0, max_tokens=max_tokens,
                                     grammar=_grammar(schema))
    dt = time.time() - t
    txt = out["choices"][0]["message"]["content"]
    return txt, dt, dict(out.get("usage", {}))


def parse_json_loose(txt):
    if txt is None:
        return None
    s = txt.strip()
    s = re.sub(r"^\x60\x60\x60(?:json)?\s*|\s*\x60\x60\x60$", "", s)
    try:
        return json.loads(s)
    except json.JSONDecodeError:
        pass
    # numbers written with thousands separators, e.g. 2,348.00
    s2 = re.sub(r"(?<=\d),(?=\d{3}(\D|$))", "", s)
    try:
        return json.loads(s2)
    except json.JSONDecodeError:
        pass
    m = re.search(r"[\{\[].*[\}\]]", s2, re.S)
    if m:
        try:
            return json.loads(m.group(0))
        except json.JSONDecodeError:
            return None
    return None


# ------------------------------------------------------------------ naked audit
FINDINGS_SCHEMA = {
    "type": "object",
    "properties": {
        "findings": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "trap_type": {"type": "string", "enum": TRAP_TYPES},
                    "line_numbers": {"type": "array", "items": {"type": "integer"}},
                    "codes": {"type": "array", "items": {"type": "string"}},
                    "expected_medicare_rate": {"type": ["number", "null"]},
                    "explanation": {"type": "string"},
                },
                "required": ["trap_type", "line_numbers", "codes", "expected_medicare_rate", "explanation"],
            },
        }
    },
    "required": ["findings"],
}

NAKED_SYSTEM = """You are a medical bill auditor for US hospital and physician bills. Read the bill text and report every billing problem you find.

Use only these trap_type values:
- duplicate_charge: the same procedure code is billed on two or more lines for the same date of service without a repeat modifier (76, 77, 59, XE, XS, XP, XU). line_numbers = all lines with that code.
- ncci_unbundling: two different codes billed together where one is normally bundled into the other under Medicare NCCI edits, without a modifier that allows it. line_numbers = the lines of both codes.
- mue_violation: a code is billed with more units than Medicare allows per day (for example an emergency visit billed more than once, or an add-on billed many times). line_numbers = the lines of that code.
- extreme_markup: a line charged at 5 times or more the Medicare allowed amount. line_numbers = that one line. Put your estimate of the Medicare allowed amount per unit in expected_medicare_rate.
- math_error: units times unit price does not equal the line total, or the line totals do not add up to the stated total charges. line_numbers = the line, or [] for a total error.
- charity_care_eligible: the bill is from a nonprofit hospital and the patient is uninsured/self-pay or owes $1,000 or more.
- nsa_gfe_violation: an uninsured/self-pay patient is billed at least $400 more than the Good Faith Estimate, or an out-of-network emergency bill balance bills the patient.

Number the charge lines starting at 1 in the order printed. For bill-level problems use line_numbers []. If the bill has no problems, return {"findings": []}.
Return only JSON: {"findings": [{"trap_type": ..., "line_numbers": [...], "codes": [...], "expected_medicare_rate": number or null, "explanation": "..."}]}"""


def naked_audit(raw_text, bill_id=None, max_tokens=1200):
    text = normalize_text(raw_text)
    msgs = [{"role": "system", "content": NAKED_SYSTEM},
            {"role": "user", "content": "Bill text:\n\n" + text.strip() + "\n\nAudit this bill."}]
    txt, dt, usage = _chat(msgs, FINDINGS_SCHEMA, max_tokens)
    parsed = parse_json_loose(txt)
    findings = []
    if isinstance(parsed, dict) and isinstance(parsed.get("findings"), list):
        findings = [f for f in parsed["findings"] if isinstance(f, dict)]
    elif isinstance(parsed, list):
        findings = [f for f in parsed if isinstance(f, dict)]
    return {
        "bill_id": bill_id,
        "system": "qwen2.5-1.5b-instruct-q4_k_m naked (no CMS harness)",
        "findings": findings,
        "llm_seconds": round(dt, 2),
        "usage": usage,
        "parse_ok": parsed is not None,
        "raw_output": txt,
    }


# ------------------------------------------------------------------ harness extraction
NULLABLE_NUM = {"type": ["number", "null"]}
BILL_SCHEMA = {
    "type": "object",
    "properties": {
        "bill_type": {"type": "string", "enum": ["ub04", "cms1500"]},
        "hospital_name": {"type": ["string", "null"]},
        "state": {"type": ["string", "null"]},
        "zip_code": {"type": ["string", "null"]},
        "service_date": {"type": ["string", "null"]},
        "patient_insurance_status": {"type": "string", "enum": [
            "insured_in_network", "uninsured_self_pay", "insured_out_of_network_er"]},
        "good_faith_estimate": NULLABLE_NUM,
        "patient_responsibility": NULLABLE_NUM,
        "stated_total": NULLABLE_NUM,
        "line_items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "revenue_code": {"type": ["string", "null"]},
                    "hcpcs": {"type": "string"},
                    "modifier": {"type": ["string", "null"]},
                    "units": {"type": "number"},
                    "unit_price": {"type": "number"},
                    "line_total": {"type": "number"},
                },
                "required": ["revenue_code", "hcpcs", "modifier", "units", "unit_price", "line_total"],
            },
        },
    },
    "required": ["bill_type", "hospital_name", "state", "zip_code", "service_date",
                 "patient_insurance_status", "good_faith_estimate", "patient_responsibility",
                 "stated_total", "line_items"],
}

EXTRACT_SYSTEM = """You extract structured data from US medical bill text (UB-04 hospital statements or CMS-1500 professional statements). Copy values exactly as printed. Do not fix math errors.

Fields:
- bill_type: "ub04" for a hospital facility statement (has revenue codes, UB-04, itemized hospital bill or ledger), "cms1500" for a professional/physician statement (CMS-1500, professional charges, provider group such as Emergency Physicians, Hospitalist Group, Radiology Associates).
- hospital_name: the hospital name. On professional statements use the hospital where services were rendered (after "rendered at", after "Facility:", or the hospital named in the provider group), not the physician group prefix.
- state: 2-letter state. zip_code: 5-digit ZIP of the hospital.
- service_date: date of service as YYYY-MM-DD.
- patient_insurance_status: "uninsured_self_pay" if the bill says self pay or uninsured, "insured_out_of_network_er" if it says out of network, otherwise "insured_in_network".
- good_faith_estimate: the Good Faith Estimate amount if printed, else null.
- patient_responsibility: the estimated patient responsibility if printed, else the out-of-network balance billed if printed, else the amount due from patient.
- stated_total: the total charges printed on the bill.
- line_items: every charge line in printed order. revenue_code is the 4-digit REV code on hospital bills, else null. hcpcs is the 5-character CPT/HCPCS code. modifier is the modifier such as 59, 76, 77, XE, XS, XU or null. units is the quantity. unit_price is the unit charge. line_total is the line amount as printed.
Numbers must not contain $ or commas. Return only JSON."""


def _num(x):
    if x is None:
        return None
    if isinstance(x, (int, float)):
        return float(x)
    s = str(x).replace("$", "").replace(",", "").strip()
    try:
        return float(s)
    except ValueError:
        return None


def _date(x):
    if not x:
        return None
    s = str(x).strip()
    m = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})", s)
    if m:
        return "%s-%02d-%02d" % (m.group(1), int(m.group(2)), int(m.group(3)))
    m = re.match(r"^(\d{1,2})/(\d{1,2})/(\d{4})", s)
    if m:
        return "%s-%02d-%02d" % (m.group(3), int(m.group(1)), int(m.group(2)))
    return s


def normalize_extracted_bill(obj, raw_text, bill_id=None):
    """Coerce an LLM extracted bill into the auditor schema. Hospital identity is resolved
    against the public CMS hospital table using the extracted and printed name/ZIP."""
    obj = obj if isinstance(obj, dict) else {}
    text = normalize_text(raw_text)
    lines = [l.rstrip() for l in text.splitlines() if l.strip()]
    bt = str(obj.get("bill_type") or "").lower().replace("-", "").replace("_", "")
    bill_type = "ub04" if bt in ("ub04", "ub") else ("cms1500" if bt in ("cms1500", "1500") else detect_bill_type(text))
    status = str(obj.get("patient_insurance_status") or "").lower()
    if status not in ("insured_in_network", "uninsured_self_pay", "insured_out_of_network_er"):
        sq = re.sub(r"[^A-Z]", "", text.upper())
        status = ("insured_out_of_network_er" if "OUTOFNETWORK" in sq else
                  "uninsured_self_pay" if ("SELFPAY" in sq or "UNINSURED" in sq) else "insured_in_network")
    text_tokens = set(re.findall(r"(?<![0-9A-Z])[0-9A-Z]{2}(?![0-9A-Z])", text.upper()))
    repairs = []
    items = []
    for n, li in enumerate(obj.get("line_items") or [], 1):
        if not isinstance(li, dict):
            continue
        mod = li.get("modifier")
        mod = None if mod in (None, "", "null", "None", "-") else str(mod).strip().upper()
        if mod and mod not in text_tokens:
            # validation against the source text: the model sometimes invents modifiers
            repairs.append("line %d: dropped modifier %s not printed on the bill" % (n, mod))
            mod = None
        code = str(li.get("hcpcs") or li.get("code") or "").strip().upper()
        if code and code not in re.sub(r"[^0-9A-Z]", " ", text.upper()).split():
            repairs.append("line %d: code %s not found in the bill text" % (n, code))
        rev = li.get("revenue_code")
        rev = None if rev in (None, "", "null") else str(rev).strip().zfill(4)
        units = _num(li.get("units"))
        items.append({
            "line_number": n,
            "revenue_code": rev if bill_type == "ub04" else None,
            "hcpcs": code,
            "modifier": mod,
            "description": li.get("description"),
            "units": units if units is not None else 1.0,
            "unit_price": _num(li.get("unit_price")) or 0.0,
            "line_total": _num(li.get("line_total")) or 0.0,
        })
    from .parser import parse_bill_deterministic
    det = parse_bill_deterministic(raw_text, bill_id)
    gfe = _num(obj.get("good_faith_estimate"))
    pr = _num(obj.get("patient_responsibility"))
    total = _num(obj.get("stated_total"))
    sdate = _date(obj.get("service_date"))
    for name, val in (("good_faith_estimate", gfe), ("patient_responsibility", pr),
                      ("stated_total", total), ("service_date", sdate)):
        if val is None and det.get(name) is not None:
            repairs.append("%s missing from model output, filled from deterministic text parse" % name)
    if pr is None:
        pr = det.get("patient_responsibility")
    if total is None:
        total = det.get("stated_total")
    if sdate is None:
        sdate = det.get("service_date")
    if gfe is None:
        gfe = det.get("good_faith_estimate")
    elif det.get("good_faith_estimate") is None and "GOODFAITH" not in re.sub(r"[^A-Z]", "", text.upper()):
        repairs.append("dropped good_faith_estimate %s not printed on the bill" % gfe)
        gfe = None
    if det.get("patient_insurance_status") and det["patient_insurance_status"] != status:
        repairs.append("insurance status %s disagrees with printed text %s, using printed text"
                       % (status, det["patient_insurance_status"]))
        status = det["patient_insurance_status"]
    if det.get("bill_type") and det["bill_type"] != bill_type:
        repairs.append("bill_type %s disagrees with layout cues %s, using layout cues" % (bill_type, det["bill_type"]))
        bill_type = det["bill_type"]
    # cross-check transcribed line fields against the deterministic text parse of the same
    # source text (codes, modifiers, units and amounts are copied from the page, so a
    # disagreement means the model misread or invented a value)
    det_items = det.get("line_items") or []
    if len(det_items) == len(items) and all(a["hcpcs"] == b["hcpcs"] for a, b in zip(items, det_items)):
        for it, d in zip(items, det_items):
            for fld in ("modifier", "units", "unit_price", "line_total"):
                a, b = it.get(fld), d.get(fld)
                same = (a == b) or (isinstance(a, float) and isinstance(b, (int, float)) and abs(a - float(b)) < 0.005)
                if not same:
                    repairs.append("line %d: %s %r disagrees with text parse %r, using text parse" % (it["line_number"], fld, a, b))
                    it[fld] = b
    elif det_items:
        repairs.append("line items differ from deterministic text parse (%d vs %d lines), kept model lines"
                       % (len(items), len(det_items)))
    state = (obj.get("state") or "").strip().upper()[:2] or None
    zip_code = re.sub(r"\D", "", str(obj.get("zip_code") or ""))[:5] or None
    if not zip_code or not state:
        for ln in lines[:10]:
            m = re.search(r"[,.]\s*([A-Za-z .'-]+?)[,.]?\s*([A-Z]{2})\s*(\d{5})(?:-\d{4})?(?!\d)", ln)
            if m:
                state = state or m.group(2)
                zip_code = zip_code or m.group(3)
                break
    header = list(lines[:8])
    if obj.get("hospital_name"):
        header = [str(obj.get("hospital_name"))] + header
    hosp, score = resolve_hospital(header, state, zip_code)
    pfs_setting = None
    locality = None
    if bill_type == "cms1500":
        office = any(re.fullmatch(r"9920[2-5]|9921[1-5]", li["hcpcs"]) for li in items)
        pfs_setting = "nonfacility" if office else "facility"
        locality = _single_locality(state)
    return {
        "bill_id": bill_id,
        "bill_type": bill_type,
        "hospital_facility_id": hosp["facility_id"] if hosp else None,
        "hospital_name": hosp["facility_name"] if hosp else obj.get("hospital_name"),
        "state": state,
        "zip_code": zip_code,
        "locality_name": locality,
        "pfs_setting": pfs_setting,
        "service_date": sdate,
        "patient_insurance_status": status,
        "good_faith_estimate": gfe,
        "patient_responsibility": pr,
        "out_of_network_balance_billed": status == "insured_out_of_network_er",
        "stated_total": total,
        "line_items": items,
        "parser": {"hospital_match_score": score, "source": "llm extraction + normalization", "repairs": repairs},
    }


def llm_extract(raw_text, bill_id=None, max_tokens=1500):
    text = normalize_text(raw_text)
    msgs = [{"role": "system", "content": EXTRACT_SYSTEM},
            {"role": "user", "content": "Bill text:\n\n" + text.strip() + "\n\nExtract the bill as JSON."}]
    txt, dt, usage = _chat(msgs, BILL_SCHEMA, max_tokens)
    return parse_json_loose(txt), txt, dt, usage


def harness_extract_and_audit(raw_text, bill_id=None, fallback_parser=True):
    from .auditor import audit_bill
    from .parser import parse_bill_deterministic
    obj, txt, dt, usage = llm_extract(raw_text, bill_id)
    used_fallback = False
    if not isinstance(obj, dict) or not obj.get("line_items"):
        if fallback_parser:
            bill = parse_bill_deterministic(raw_text, bill_id)
            used_fallback = True
        else:
            bill = normalize_extracted_bill(obj or {}, raw_text, bill_id)
    else:
        bill = normalize_extracted_bill(obj, raw_text, bill_id)
    res = audit_bill(bill)
    res["system"] = "qwen2.5-1.5b-instruct-q4_k_m extraction + deterministic CMS/NCCI harness"
    res["extracted_bill"] = bill
    res["llm_raw_extraction"] = obj
    res["llm_seconds"] = round(dt, 2)
    res["usage"] = usage
    res["used_parser_fallback"] = used_fallback
    return res
