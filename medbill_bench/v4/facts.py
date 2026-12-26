"""Reads facts from finished case documents. It never sees the generator or the answer key.

Every "Label: value" pair and every table cell becomes one fact with the document and line it came from.
Units are whole numbers, ready for a proof checker:
  money    mills (tenths of a cent)          $1,350.00 -> 1350000
  percent  thousandths of one percent        17.885%   -> 17885
  date     day number, 0001-01-01 is day 1   plus the ISO date
  time     day number x 1440 + minute of the day, plus the ISO time
  count    whole number
  yes_no   true or false
  text     as printed
"""
import json
import os
import re
from datetime import date, datetime

from .render import TABLES, doc_path, read_lines

PAIR = re.compile(r"([A-Z][A-Za-z0-9 ,'()/%-]{1,60}?):\s+(\S.*?)(?=\s{2,}[A-Z][A-Za-z0-9 ,'()/%-]{1,60}?:\s|$)")
MONEY = re.compile(r"^-?\$?\d[\d,]*\.\d\d$")
UNITS = {"money": "mills", "percent": "thousandths_of_percent", "date": "day_number", "time": "minute_number", "count": "whole", "yes_no": "bool", "text": "text"}


def slug(s):
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")


def typed(s):
    """(kind, value, iso or None)"""
    if MONEY.match(s):
        neg, digits = s.startswith("-"), re.sub(r"\D", "", s)
        return "money", int(digits) * 10 * (-1 if neg else 1), None
    m = re.match(r"^(\d+)(?:\.(\d{1,3}))?%( .*)?$", s)
    if m:
        return "percent", int(m[1]) * 1000 + int((m[2] or "0").ljust(3, "0")), None
    for f in ("%m/%d/%Y", "%B %d, %Y"):
        try:
            d = datetime.strptime(s, f).date()
            return "date", d.toordinal(), d.isoformat()
        except ValueError:
            pass
    try:
        t = datetime.strptime(s, "%B %d, %Y at %I:%M %p")
        return "time", t.toordinal() * 1440 + t.hour * 60 + t.minute, t.isoformat(timespec="minutes")
    except ValueError:
        pass
    if re.match(r"^\d{1,4}$", s):
        return "count", int(s), None
    if s in ("Yes", "No"):
        return "yes_no", s == "Yes", None
    return "text", s, None


def read_document(doc, lines):
    heads = {tuple(c[0] for c in cols): name for name, cols in TABLES.items()}
    out, table, row = [], None, 0

    def add(name, printed, n):
        kind, value, iso = typed(printed)
        f = {"name": name, "kind": kind, "unit": UNITS[kind], "value": value, "printed": printed, "document": doc, "line": n}
        if iso:
            f["iso"] = iso
        out.append(f)

    for n, line in enumerate(lines, 1):
        cells = tuple(re.split(r"\s{2,}", line.strip()))
        if cells in heads:
            table, row = heads[cells], 0
            continue
        if table and len(cells) == len(TABLES[table]):
            row += 1
            for (col, _, _), v in zip(TABLES[table], cells):
                add("%s.%s.%d.%s" % (doc, table, row, slug(col)), v, n)
            continue
        table = None
        for k, v in PAIR.findall(line.strip()):
            add("%s.%s" % (doc, slug(k)), v.strip(), n)
    names = [f["name"] for f in out]
    dup = {x for x in names if names.count(x) > 1}
    if dup:
        raise ValueError("%s: the same field is printed twice: %s" % (doc, sorted(dup)))
    return out


def extract(case_dir):
    """Facts of one case, from its text files only."""
    with open(os.path.join(case_dir, "case.json"), encoding="utf-8") as f:
        case = json.load(f)
    facts = []
    for d in case["documents"]:
        facts += read_document(d["id"], read_lines(doc_path(case_dir, d["id"], "txt")))
    return {"case_id": case["case_id"], "format": "fairbill-v4-facts-1", "facts": facts}


def iso_day(iso):
    return date.fromisoformat(iso).toordinal()


class Facts(dict):
    """name -> value, with .line(name) for the place it was read."""

    def __init__(self, export):
        super().__init__((f["name"], f["value"]) for f in export["facts"])
        self.where = {f["name"]: (f["document"], f["line"]) for f in export["facts"]}

    def rows(self, prefix):
        """Rows of one table as dicts: rows("hospital_bill.items")"""
        out = {}
        for k, v in self.items():
            if k.startswith(prefix + "."):
                n, col = k[len(prefix) + 1:].split(".")
                out.setdefault(int(n), {})[col] = v
        return [out[n] for n in sorted(out)]
