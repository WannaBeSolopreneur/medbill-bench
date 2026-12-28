"""What the patient is asked to pay, line by line, while the rules correct it. This is the interaction math of v4.

The ledger starts from the printed bills. Rules run in the fixed order of rules.ORDER, and each one works on what the
rules before it left:

  1. lines that should not be there are taken off      (payment window, duplicates, unbundled lines, global surgery visits)
  2. units are cut to what may be billed               (package contents, anesthesia time, unit limit)
  3. prices are corrected                              (place of service, endoscopy family, estimate, markup)
  4. the patient's share is capped                     (preventive care, surprise billing, EOB, yearly limit, charity care)

A finding's amount is what that step removes from the remaining responsibility, so the amounts add up to the exact
difference between the printed and the corrected responsibility, and no dollar is counted twice. A problem whose dollars
were all removed by an earlier step has no amount left. It is "absorbed" and is not a finding.

"Responsibility" is the printed balance plus what the patient has paid. All money is in mills.
"""
from collections import namedtuple

from .facts import Facts
from .reference import OutOfScope, cents

# row is 0 for a finding about a whole document, facts are the printed facts the rule rests on
Finding = namedtuple("Finding", "rule doc row mills kind facts")
BILL_TYPES = {"Hospital outpatient": True, "Professional": False, "Hospital inpatient": None, "Ground ambulance": None}
PAID_BY_PATIENT = ("patient_payment", "payments")
OTHER_CREDITS = ("reduction_to_plan_price", "plan_payment", "medicare_payment_and_price_reduction")


class Line:
    def __init__(self, doc, table, row, r):
        self.doc, self.row, self.name = doc, row, "%s.%s.%d." % (doc, table, row)
        self.date, self.units, self.charge, self.service = r["date"], r["units"], r["charge"], r["service"]
        parts = r["code"].split("-") if r["code"] != "-" else [None]
        self.code, self.mods = parts[0], set(parts[1:])
        self.price = r.get("allowed", r["charge"])      # what the rate rules compare
        self.amount = r.get("your_share", r["charge"])  # what the patient is asked to pay for this line
        self.live = True

    def facts(self, *cols):
        return [self.name + c for c in cols]


class Ledger(Facts):
    """The facts of a case with running totals. total_charges and your_balance follow the corrections."""

    def __init__(self, f, skip=(), disputes=True):
        dict.__init__(self, f)
        self.where = f.where
        self.skip, self.disputes, self.found = set(skip), disputes, []
        self.docs = list(dict.fromkeys(k.split(".")[0] for k in f))
        self.lines, self.left, self.paid, self.table = {}, {}, {}, {}
        for d in self.docs:
            table = "lines" if d + ".lines.1.date" in f else "items"
            self.table[d] = table
            self.lines[d] = [Line(d, table, i, r) for i, r in enumerate(f.rows("%s.%s" % (d, table)), 1)]
            if d + ".your_balance" in f:
                self.paid[d] = -sum(f.get("%s.%s" % (d, c), 0) for c in PAID_BY_PATIENT)
                self.left[d] = f[d + ".your_balance"] + self.paid[d]
        for d in self.left:         # a charity discount spreads evenly over the lines
            if self.table[d] == "items" and f.get(d + ".financial_assistance_adjustment"):
                for x in self.lines[d]:
                    x.amount = cents(x.charge * self.left[d], f[d + ".total_charges"])
        self.printed = dict(self.left)

    # reading
    def having(self, field):
        """Documents that print this field."""
        return [d for d in self.docs if "%s.%s" % (d, field) in self]

    def live(self, doc):
        return [x for x in self.lines[doc] if x.live and x.code]

    def is_facility(self, doc):
        """True for a hospital outpatient bill, False for a professional bill, None if the claim edits do not apply."""
        t = self.get(doc + ".bill_type")
        if t is not None and t not in BILL_TYPES:
            raise OutOfScope("unknown bill type %r" % t)
        return BILL_TYPES.get(t)

    # correcting
    def take(self, rule, doc, row, mills, kind, facts=()):
        """Take an amount off a bill, never more than is left on it. Returns what was taken."""
        got = min(mills, self.left[doc])
        if got <= 0:
            return 0
        self.left[doc] -= got
        self[doc + ".your_balance"] -= got
        last = self.found[-1] if self.found else None
        if last and last[:3] == (rule, doc, row):       # one problem that touches several lines
            self.found[-1] = last._replace(mills=last.mills + got, facts=list(dict.fromkeys(last.facts + list(facts))))
        else:
            self.found.append(Finding(rule, doc, row, got, kind, list(facts)))
        return got

    def blocked(self, rule, doc, row, kind):
        return (rule, doc, row) in self.skip or (kind == "can_dispute" and not self.disputes)

    def statements(self):
        """[(plan statement, bill)]. By account number, or by the fixed document names of the screening and the consent papers,
        whose statement prints no account."""
        out = []
        for e in self.having("patient_account"):
            bills = [d for d in self.left if self.get(d + ".account") == self[e + ".patient_account"]]
            if len(bills) != 1:
                raise OutOfScope("%s names an account with %d bills" % (e, len(bills)))
            out.append((e, bills[0]))
        if "insurer_eob.network_status" in self and "insurer_eob.patient_account" not in self:
            out += [("insurer_eob", d) for d, sign in (("imaging_bill", "imaging_order.reason"), ("surgeon_bill", "consent_form.notice_received_by_patient")) if d in self.left and sign in self]
        return out

    def balance_billed(self, doc):
        """An out-of-network bill that asks for its full charges less what the plan paid. Each dollar of charges is the patient's."""
        return any(d == doc and self[e + ".network_status"] == "Out of network" for e, d in self.statements())

    def _need_line_shares(self, doc):
        credits = [c for c in OTHER_CREDITS if self.get("%s.%s" % (doc, c))]
        if self.table[doc] == "items" and credits and not (credits == ["plan_payment"] and self.balance_billed(doc)):
            raise OutOfScope("%s: a line is wrong, but the bill does not print the patient's share of each line" % doc)

    def line_to(self, rule, x, amount, facts, kind="not_owed", charge=None, units=None, price=None, at=None):
        """Bring one line down to a new patient amount. at: the row that names the finding, 0 for the whole bill."""
        row = x.row if at is None else at
        if self.blocked(rule, x.doc, row, kind):
            return
        self._need_line_shares(x.doc)
        self.take(rule, x.doc, row, x.amount - amount, kind, facts)
        x.amount = min(x.amount, amount)
        if units is not None:
            x.units = self[x.name + "units"] = units
        if price is not None:
            x.price = price
        if charge is not None:
            self[x.doc + ".total_charges"] -= x.charge - charge
            x.charge = charge

    def remove(self, rule, x, facts):
        if not self.blocked(rule, x.doc, x.row, "not_owed"):
            self.line_to(rule, x, 0, facts, charge=0)
            x.live = False

    def reprice(self, rule, x, price, facts, at=None, charge=None):
        """Bring one line down to a new price. The patient keeps the same coinsurance rate. charge: the right charge, if that is wrong too."""
        if price < x.price:
            self.line_to(rule, x, self.share_of(x, price), facts, price=price, at=at, charge=charge)

    def share_of(self, x, price):
        if self.table[x.doc] == "items":
            return price
        rate = self.get(x.doc + ".your_coinsurance_rate")
        if rate is None:
            raise OutOfScope("%s: a price is wrong, but no coinsurance rate is printed" % x.doc)
        return cents(price * rate, 100_000)

    def cap(self, rule, doc, limit, facts, kind="not_owed"):
        self.cut(rule, doc, self.left[doc] - limit, facts, kind)

    def cut(self, rule, doc, mills, facts=(), kind="not_owed"):
        if not self.blocked(rule, doc, 0, kind):
            self.take(rule, doc, 0, mills, kind, facts)

    def note(self, rule, mills, kind, facts=()):
        """A finding that changes no open balance: a refund of money already paid, or a rights problem."""
        if not self.blocked(rule, "", 0, kind):
            self.found.append(Finding(rule, "", 0, mills, kind, list(facts)))

    def pool(self, rule, cuts, kind, facts=()):
        """One finding that takes dollars off several bills. cuts: [(document, mills)]"""
        if self.blocked(rule, "", 0, kind):
            return
        for doc, mills in cuts:
            self.left[doc] -= mills
            self[doc + ".your_balance"] -= mills
        if sum(m for _, m in cuts) > 0:
            self.note(rule, sum(m for _, m in cuts), kind, facts)

    # totals
    def owed(self):
        """What is still to pay on all bills. One provider's refund does not pay another provider's bill."""
        due = self.get("account_ledger.amount_due_from_patient", 0)
        for d in self.left:
            due += max(0, self.left[d] - self.paid[d] - self._receipts(d))
        return due

    def _receipts(self, doc):
        return sum(self[r + ".amount_paid"] for r in self.having("balance_after_payment") if self[r + ".account"] == self.get(doc + ".account"))
