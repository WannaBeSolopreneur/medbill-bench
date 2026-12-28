"""The generator's own model of a case: bills, lines, limits and the problems put into them. Whole cents only.

This is a second, separate calculation. It does not import rules.py or ledger.py. A problem here is something the generator
put on the page, so the right amount follows from how the page was made. The rules read the finished page and must arrive at
the same amounts, which the validator checks to the cent.

A bill answers one question: what is the patient responsible for when a given set of problems C is corrected? With
R(C) as that amount over all bills, and the problems in the documented order p1, p2, ...:

  amount of pi             R(p1..pi-1) - R(p1..pi)
  the problem alone        R(nothing) - R(pi)
  the problem taken last   R(all but pi) - R(all)

The last two are also accepted by the grader when they differ. 0 is accepted only when the problem taken last removes nothing. A problem with a value alone but none in order is absorbed.
"""
import hashlib
import json
import os
from datetime import date, timedelta

from ..cms_lookup import BASE
from .cases import doc

with open(os.path.join(BASE, "data", "v4_reference.json"), encoding="utf-8") as _f:
    REF = json.load(_f)
SEQ = "V10 V21 V18 V19 V14 V11 V09 V15 V20 V12 V13 V02 V22 V05 V07 V23 V16 V01 V17 V24 V08 V03 V06 V04".split()     # docs/v4_rules.md
ANY = ["not_owed", "refund_due", "can_dispute"]
LOOKUP = frozenset({"V12", "V13", "V22"})        # the amount needs a fee schedule rate that is not on the page
ONE_A_VISIT = {"36415"}     # one unit for a whole visit, whatever the daily limit says (NCCI manual, chapter V, G.6)
KINDS = {"V02": ["can_dispute"], "V22": ["can_dispute"], "V04": ["none"], "V06": ["refund_due", "not_owed", "can_dispute"]}
SMALLEST, SMALLEST_OTHER = 500, 150      # cents, for the amount itself and for the other accepted ones. The grader accepts $1.00 either way, so tiny problems would prove little


class Unfit(Exception):
    """The drawn numbers do not give the planned problems. The roster draws again with the next attempt number."""


def half_up(n, d):
    return (2 * n + d) // (2 * d)


def plain(c):
    return ("-" if c < 0 else "") + "{:,}.{:02d}".format(*divmod(abs(c), 100))


def usd(c):
    return ("-$" if c < 0 else "$") + plain(abs(c))


def long_day(d):
    return d.strftime("%B %d, %Y").replace(" 0", " ")


def short_day(d):
    return d.strftime("%m/%d/%Y")


def head(pairs):
    """Label blocks: short pairs two on a line, long ones on their own line."""
    short = [p for p in pairs if len(p[0]) + len(p[1]) <= 38]
    wide = [p for p in pairs if len(p[0]) + len(p[1]) > 38]
    return [("kv2", short)] * bool(short) + [("kv", wide)] * bool(wide)


class Line:
    def __init__(self, day, code, service, units, charge, allowed=None, drop=None, keep=None, price=None, recharge=False):
        """drop: the problem that makes the whole line wrong. keep: (problem, units that may stay).
        price: function of the corrected problems, gives the right price of all printed units, or None for the printed one.
        recharge: the right price also replaces the charge, on a bill without plan prices."""
        self.day, self.code, self.service, self.units, self.charge = day, code, service, units, charge
        self.allowed, self.drop, self.keep, self.price, self.recharge = allowed, drop, keep, price, recharge


class Bill:
    def __init__(self, id, org, sub, title, style, fields, rate=None, credits=(), paid=0, note=""):
        """rate: the patient's percentage, for a bill that prints a price and a share on every line."""
        self.id, self.org, self.sub, self.title, self.style, self.fields = id, org, sub, title, style, list(fields)
        self.rate, self.credits, self.paid, self.note = rate, list(credits), paid, note
        self.lines, self.limits = [], []
        self.table = "items" if rate is None else "lines"

    def add(self, *a, **k):
        self.lines.append(Line(*a, **k))
        return self.lines[-1]

    @property
    def gross(self):
        return sum(x.charge for x in self.lines)

    @property
    def printed(self):
        """Responsibility on the page: the balance plus what the patient paid."""
        if self.rate is not None:
            return sum(self.share(x.allowed) for x in self.lines)
        return self.gross + sum(c for _, c in self.credits)

    def recharge_line(self, x):
        return x.recharge and self.rate is None

    def share(self, price):
        return half_up(price * self.rate, 100)

    def line_amount(self, x):
        if self.rate is not None:
            return self.share(x.allowed)
        if any(k == "Financial assistance adjustment" for k, _ in self.credits):
            return half_up(x.charge * self.printed, self.gross)
        return x.charge

    def after(self, fixed, shared=0, early=False):
        """(charges, responsibility) when the problems in `fixed` are corrected.

        shared: what this bill gives up because several bills share the yearly limit (V17). early: stop just before V17."""
        gross, left = self.gross, self.printed
        for x in self.lines:
            now = was = self.line_amount(x)
            charge, units = x.charge, x.units
            if x.drop in fixed:
                now = charge = 0
            else:
                if x.keep and x.keep[0] in fixed:
                    units = x.keep[1]
                    now, charge = half_up(now * units, x.units), half_up(charge * units, x.units)
                price = x.price(fixed) if x.price else None
                if price is not None:
                    price = half_up(price * units, x.units)
                    now = price if self.rate is None else self.share(price)
                    if self.recharge_line(x):
                        charge = price
            gross -= x.charge - charge
            left -= was - now
        turn = SEQ.index("V17")
        for rule, limit in sorted(self.limits + [("V17", None)], key=lambda k: SEQ.index(k[0])):
            if early and SEQ.index(rule) >= turn:
                break
            if limit is None:
                left -= shared
            elif rule in fixed:
                left = max(0, min(left, limit(fixed, gross, left)))
        return gross, left

    def limit(self, rule, f):
        """f(corrected problems, charges, responsibility) -> what the patient may be asked at most."""
        self.limits.append((rule, f))

    def doc(self):
        rows = []
        for x in self.lines:
            r = [short_day(x.day), x.code, x.service, str(x.units), plain(x.charge)]
            rows.append(r if self.rate is None else r + [plain(x.allowed), plain(self.share(x.allowed))])
        foot = [("Total charges", usd(self.gross))]
        if self.rate is None:
            foot += [(k, usd(c)) for k, c in self.credits]
        else:
            foot += [("Your coinsurance rate", "%d%%" % self.rate), ("Your share", usd(self.printed))]
        if self.paid:
            foot += [("Patient payment", usd(-self.paid))]
        foot += [("Your balance", usd(self.printed - self.paid))]
        return doc(self.id, self.org, self.sub, self.title, self.style, *head(self.fields), ("table", self.table, rows), ("kv", foot), *([("p", self.note)] if self.note else []))


class Case:
    """One case while it is being written. err: problems to put in. lure: look-alikes that are right as printed."""

    def __init__(self, seed, key, err, lure, twin, names, attempt=0):
        self.key, self.err, self.lure, self.twin, self.names = "%s|%s|%d" % (seed, key, attempt), frozenset(err), frozenset(lure), twin, names
        self.present = self.err | self.lure
        self.docs, self.bills, self.problems, self.negatives, self.used = [], [], [], [], {}
        self.deciding, self.follows, self.extra_due = {}, {}, 0
        self.room, self.sharing = None, []       # V17: cents left of the yearly limit, and [(bill, most that counts)] in the order the plan processed them
        self.title = self.note = None
        self.patient = names["patient"]
        self.born = date(1962, 1, 1) + timedelta(self.n("born", 15000))

    # drawing: every draw has a label, so twins draw the same values in any order
    def n(self, label, k):
        return int.from_bytes(hashlib.sha256(("%s|%s" % (self.key, label)).encode()).digest()[:8], "big") % k

    def pick(self, label, seq):
        seq = list(seq)
        return seq[self.n(label, len(seq))]

    def span(self, label, lo, hi, step=1):
        return lo + step * self.n(label, (hi - lo) // step + 1)

    def acct(self, label):
        return "%s%s-%05d" % (self.pick(label + "a", "ABCDEFGHJKLMNPRSTW"), self.pick(label + "b", "ABCDEFGHJKLMNPRSTW"), 10000 + self.n(label, 89999))

    def phone(self, label):
        return "555-01%02d" % self.n("phone " + label, 100)

    def street(self, label):
        return "%d %s" % (self.span("no " + label, 2, 940), self.pick("street " + label, ["Mill Street", "Station Road", "Harbor Avenue", "Orchard Lane", "Quarry Road", "Church Street", "Canal Street", "Ridge Road", "Foundry Lane", "Garden Avenue", "Bridge Street", "Meadow Road"]))

    # CMS values, with a record of each one used
    def use(self, what, table, key, value):
        self.used[what, table, key] = value
        return value

    def fee(self, code, facility, part=""):
        """Medicare physician fee in cents: the three RVUs, each times its GPCI, times the conversion factor, rounded once."""
        r = REF["pfs"][code + ("-" + part if part else "")]
        _, w, p, m = REF["gpci"][self.locality]
        rvu = r["work"] * w + (r["facility_pe"] if facility else r["nonfacility_pe"]) * p + r["malpractice"] * m      # 10^-5
        c = half_up(rvu * REF["conversion_factor"], 10 ** 7)        # 10^-9 dollars to cents
        self.use("RVUs, %s setting" % ("facility" if facility else "office"), "pfs_rvu", code + ("-" + part if part else ""), [r["work"], r["facility_pe"] if facility else r["nonfacility_pe"], r["malpractice"]])
        self.use("GPCIs", "gpci", self.locality, [w, p, m])
        self.use("Conversion factor", "conversion_factors", "standard_non_qp", REF["conversion_factor"])
        return c

    def opps(self, code):
        """National OPPS rate in cents, or None."""
        v = REF["opps"].get(code, [None, None])[1]
        return None if v is None else half_up(v, 10)

    def unit_limit(self, facility, code):
        t = "outpatient_hospital" if facility else "practitioner"
        return self.use("Unit limit", "ncci_mue", "%s %s" % (t, code), REF["mue"][t][code][0])

    def edit(self, facility, a, b):
        t = "hospital_outpatient" if facility else "practitioner"
        return self.use("Code pair, modifier indicator", "ncci_ptp", "%s %s|%s" % (t, a, b), REF["ptp"][t]["%s|%s" % (a, b)])

    # writing
    def bad(self, rule):
        return rule in self.err

    def has(self, rule):
        return rule in self.present

    def paper(self, id, org, sub, title, style, *blocks):
        self.docs.append(doc(id, org, sub, title, style, *blocks))

    def bill(self, *a, **k):
        b = Bill(*a, **k)
        self.bills.append(b)
        self.docs.append(b)
        return b

    def problem(self, rule, at, cite, what, math, concepts=None, fixed=None, why="An earlier correction already takes off these dollars."):
        """at: a Line, or (document, 0). cite: groups of facts, each a name or (Line, column). fixed: cents, for a refund or a rights problem."""
        self.problems.append(dict(rule=rule, at=at, cite=cite, what=what, math=math, concepts=concepts, fixed=fixed, why=why))

    def looks_odd(self, about, *facts):
        self.negatives.append((about, facts))

    def twin_facts(self, rule, deciding, follows=()):
        self.deciding[rule], self.follows[rule] = deciding, list(follows)

    def name(self, ref):
        if isinstance(ref, str):
            return ref
        line, col = ref
        for b in self.bills:
            if line in b.lines:
                return "%s.%s.%d.%s" % (b.id, b.table, b.lines.index(line) + 1, col)
        raise KeyError(ref)

    def share_limit(self, room, *bills):
        """The bills that share what is left of the yearly limit, in the order the plan processed them: each a Bill, or (Bill, the most
        of it that is cost sharing) for protected care out of network."""
        self.room, self.sharing = room, [b if isinstance(b, tuple) else (b, None) for b in bills]

    def left(self, fixed):
        """{bill: responsibility} when the problems in `fixed` are corrected. The yearly limit looks at all bills at once."""
        cut, room = {}, self.room
        for b, most in self.sharing if "V17" in fixed else ():
            share = b.after(fixed, early=True)[1]
            share = share if most is None else min(share, most)
            cut[b] = share - min(share, room)
            room -= min(share, room)
        return {b: b.after(fixed, cut.get(b, 0))[1] for b in self.bills}

    def owed(self, fixed):
        return self.extra_due + sum(max(0, left - b.paid) for b, left in self.left(fixed).items())

    def finish(self, today):
        total = lambda c: sum(self.left(c).values())
        todo = sorted(self.problems, key=lambda p: SEQ.index(p["rule"]))
        order = [p["rule"] for p in todo]
        assert len(set(order)) == len(order), order
        everything = frozenset(order)
        found, absorbed, done = [], [], set()
        for p in todo:
            r = p["rule"]
            if p["fixed"] is not None:
                if r in self.err:
                    found.append((p, p["fixed"], []))
                continue
            before, done = frozenset(done), done | {r}
            amount, alone = total(before) - total(frozenset(done)), total(frozenset()) - total(frozenset({r}))
            last = total(everything - {r}) - total(everything)
            if min(amount, alone, last) < 0:       # an estimate overrun can vanish below $400, which would make a correction cost money
                raise Unfit("a correction would raise the amount owed")
            if amount > 0:
                found.append((p, amount, sorted(a for a in {alone, last} - {amount} if a or not last)))      # 0 only when nothing is left to remove at the end
            elif alone > 0:
                absorbed.append((p, alone))
        if {p["rule"] for p, *_ in found} != self.err or (absorbed and (self.twin or not self.err)):       # a case with a twin has one problem and nothing hidden behind it
            raise Unfit("planned %s, got %s, absorbed %s" % (sorted(self.err), [p["rule"] for p, *_ in found], [p["rule"] for p, _ in absorbed]))
        at = lambda p: (next(b.id for b in self.bills if p["at"] in b.lines), int(self.name((p["at"], "x")).split(".")[2])) if isinstance(p["at"], Line) else p["at"]
        cites = lambda p: [[self.name(f) for f in g] for g in p["cite"]]
        out = []
        for p, amount, also in found:
            math = p["math"].replace("{amount}", plain(amount))
            if also:
                math += " This problem shares dollars with another one. In the fixed order it removes %s. Counted another way it is %s." % (plain(amount), " or ".join(map(plain, also)))
            out.append({"rule": p["rule"], "at": list(at(p)), "what": p["what"].replace("{amount}", usd(amount)), "amount": amount / 100, "kinds": KINDS.get(p["rule"], ANY), "also": [a / 100 for a in also], "must_cite": cites(p), "math": math})
            if p["concepts"]:
                out[-1]["concepts"] = p["concepts"]
        if any(0 < a < SMALLEST or any(0 < o < SMALLEST_OTHER for o in also) for _, a, also in found):
            raise Unfit("an amount is too small to test anything")
        rules = frozenset(p["rule"] for p, *_ in found) | {p["rule"] for p, _ in absorbed}
        firm = self.owed(rules - {"V02", "V22"})
        both = sorted({firm, self.owed(rules)})
        look = sorted(rules & LOOKUP)
        some = [frozenset(r for i, r in enumerate(look) if n >> i & 1) for n in range(2 ** len(look))]
        any_price = sorted({self.owed(c) for left_out in some for c in (rules - left_out, rules - left_out - {"V02", "V22"})})
        twin = [self.twin] if self.twin else []
        return {"title": self.title, "today": today.isoformat(), "note": self.note, "docs": [d.doc() if isinstance(d, Bill) else d for d in self.docs],
                "deciding": [self.name(f) for r in twin for f in self.deciding[r]], "follows": [self.name(f) for r in twin for f in self.follows[r]],
                "findings": out, "owes": firm / 100, "owes_any": [x / 100 for x in both], "owes_no_tools": [x / 100 for x in any_price], "tested": sorted(self.present),
                "absorbed": [{"rule": p["rule"], "at": list(at(p)), "amount": a / 100, "must_cite": cites(p), "why": p["why"]} for p, a in absorbed],
                "hard_negatives": [{"about": a, "facts": [self.name(f) for f in facts]} for a, facts in self.negatives],
                "reference_values": [{"what": w, "table": t, "key": k, "value": v} for (w, t, k), v in sorted(self.used.items(), key=str)]}
