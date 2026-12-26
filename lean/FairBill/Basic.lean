/-!
# Facts, units and rounding

Units are the ones in `medbill_bench/v4/facts.py`, all whole numbers:
money in mills (tenths of a cent), percent in thousandths of one percent, dates as day numbers
(0001-01-01 is day 1), times as day number x 1440 + minute of the day.
-/
namespace FairBill

/-- One printed value. The unit is part of the type, so a date can never be read as money. -/
inductive Val where
  | money (mills : Int)
  | percent (thousandths : Int)
  | date (day : Int)
  | time (minute : Int)
  | count (n : Int)
  | yesNo (b : Bool)
  | text (s : String)
  deriving DecidableEq

/-- Where a value is printed. A table cell has a table, row and column. A plain field has table "" and row 0. -/
structure Key where
  doc : String
  table : String
  row : Nat
  field : String
  deriving DecidableEq

/-- The facts of one case, in document order. -/
abbrev Facts := List (Key × Val)

/-- How an amount affects the patient. These are the `amount_kind` values of the grader. -/
inductive Kind where
  | notOwed | refundDue | canDispute | noAmount
  deriving DecidableEq

structure Finding where
  mills : Int
  kind : Kind
  deriving DecidableEq

/-- Why a rule could not be evaluated. An unreadable fact is an error, never a silent "no finding". -/
inductive Problem where
  | missing (k : Key)
  | outOfScope (why : String)
  deriving DecidableEq

abbrev Read := Except Problem

/-! ## Reading facts -/

def Facts.get? (f : Facts) (k : Key) : Option Val :=
  (f.find? fun p => decide (p.1 = k)).map (·.2)

/-- The key of a plain field. -/
def at_ (doc field : String) : Key := ⟨doc, "", 0, field⟩

def Facts.has (f : Facts) (doc field : String) : Bool := (f.get? (at_ doc field)).isSome

def Facts.read {α : Type} (f : Facts) (k : Key) (pick : Val → Option α) : Read α :=
  match (f.get? k).bind pick with
  | some a => .ok a
  | none => .error (.missing k)

def Facts.money (f : Facts) (k : Key) : Read Int := f.read k fun | .money m => some m | _ => none
def Facts.percent (f : Facts) (k : Key) : Read Int := f.read k fun | .percent p => some p | _ => none
def Facts.date (f : Facts) (k : Key) : Read Int := f.read k fun | .date d => some d | _ => none
def Facts.time (f : Facts) (k : Key) : Read Int := f.read k fun | .time t => some t | _ => none
def Facts.count (f : Facts) (k : Key) : Read Int := f.read k fun | .count n => some n | _ => none
def Facts.yesNo (f : Facts) (k : Key) : Read Bool := f.read k fun | .yesNo b => some b | _ => none
def Facts.text (f : Facts) (k : Key) : Read String := f.read k fun | .text s => some s | _ => none

/-- Is this field present with exactly this printed text? -/
def Facts.says (f : Facts) (doc field s : String) : Bool := decide (f.get? (at_ doc field) = some (.text s))

/-- The row numbers of a table, in order. -/
def Facts.rows (f : Facts) (doc table : String) : List Nat :=
  (f.filterMap fun p => if p.1.doc = doc ∧ p.1.table = table then some p.1.row else none).eraseDups

def startsWith (s pre : String) : Bool := pre.toList.isPrefixOf s.toList

/-! ## Rounding -/

/-- `num / den` mills, rounded half up to a whole cent, in mills. The one rounding rule of the answer key. -/
def cents (num den : Int) : Int := (2 * num + 10 * den) / (20 * den) * 10

/-- A share of an amount: `amount x pct`, with `pct` in thousandths of one percent. -/
def share (amount pct : Int) : Int := cents (amount * pct) 100000

/-- The part of `billed` above `limit`, never negative. -/
def excess (billed limit : Int) : Int := max 0 (billed - limit)

/-- A dollar finding when the amount is above zero. -/
def owedBack (mills : Int) (kind : Kind) : Option Finding := if 0 < mills then some ⟨mills, kind⟩ else none

end FairBill
