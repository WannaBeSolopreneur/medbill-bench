import FairBill.Settle
/-!
# What is proved about a case

The shapes that the generated files fill in from `dataset_v4/` and the statements they prove. The answer key appears only on
one side of each statement. These theorems check the key's arithmetic and rule logic for the exported facts. They do not check
that the facts were read correctly from the documents, or that the reading of the law is right.
-/
namespace FairBill

/-- One finding of an answer file. `kinds` are the accepted kinds, the key's own kind first. -/
structure KeyFinding where
  place : Place
  mills : Int
  also : List Int
  kinds : List Kind

/-- An answer file. Money is in mills. -/
structure AnswerKey where
  findings : List KeyFinding
  absorbed : List (Place × Int)
  /-- Every accepted balance. -/
  owed : List Int
  totalNotOwed : Int
  totalDisputable : Int

/-- An answer file of the pilot, which has one finding or none and does not say on which bill it is. No balance means that a
dispute decides it. -/
structure PilotKey where
  finding : Option (RuleId × Int × List Kind)
  owed : Option Int

inductive Answer where
  | full (k : AnswerKey)
  | pilot (k : PilotKey)

def Answer.isClean : Answer → Bool
  | .full k => k.findings.isEmpty && k.absorbed.isEmpty
  | .pilot k => k.finding.isNone

/-- The rules that are broken in the case. -/
def Answer.rules : Answer → List RuleId
  | .full k => k.findings.map (·.place.rule)
  | .pilot k => (k.finding.map (·.1)).toList

def KeyFinding.settled (k : KeyFinding) : Settled := ⟨k.place, k.mills, k.kinds.headD .noAmount, k.also⟩

/-- There is an accepted kind, and a dispute accepts no other kind. -/
def kindsFit (kinds : List Kind) : Bool :=
  !kinds.isEmpty && decide (kinds.head? = some .canDispute ↔ kinds = [.canDispute])

def Settlement.sumOf (s : Settlement) (p : Kind → Bool) : Int := ((s.findings.filter fun x => p x.kind).map (·.mills)).sum

/-- The findings are the exact difference between the printed and the corrected bills, so no dollar is counted twice. A refund
is money already paid and changes no bill. -/
def Settlement.addsUp (s : Settlement) : Bool := decide (s.removed = s.sumOf (· ≠ .refundDue))

/-- Every figure of the settled case equals the answer key: each finding with its place, amount, kind and other accepted
amounts, the absorbed problems, the balances and the totals. The order of findings does not matter. -/
def Settlement.agrees (s : Settlement) : Answer → Bool
  | .full k =>
    s.findings.isPerm (k.findings.map (·.settled)) && (k.findings.all fun x => kindsFit x.kinds) && s.absorbed.isPerm k.absorbed
      && s.owed.isPerm k.owed && decide (s.sumOf (· ≠ .canDispute) = k.totalNotOwed)
      && decide (s.sumOf (· = .canDispute) = k.totalDisputable) && s.addsUp
  | .pilot k =>
    decide ((s.findings.map fun x => (x.place.rule, x.mills, x.kind, x.also))
        = (k.finding.map fun x => (x.1, x.2.1, x.2.2.headD .noAmount, [])).toList)
      && (k.finding.all fun x => kindsFit x.2.2) && s.absorbed.isEmpty
      && (match k.owed with | some x => decide (s.owed = [x]) | none => decide (s.owed.length = 2)) && s.addsUp

/-- All 24 rules can be evaluated on these facts, and the result is the answer key. -/
def Proved (f : Facts) (key : Answer) : Prop := ∃ s, settle f = .ok s ∧ s.agrees key = true

/-- No rule finds anything, alone or after the others, and nothing comes off any bill. -/
def NothingWrong (f : Facts) : Prop := ∃ s, settle f = .ok s ∧ s.findings = [] ∧ s.absorbed = [] ∧ s.removed = 0

instance {α : Type} (r : Read α) (p : α → Prop) [DecidablePred p] : Decidable (∃ s, r = .ok s ∧ p s) :=
  match r with
  | .ok s => if h : p s then isTrue ⟨s, rfl, h⟩ else isFalse fun ⟨_, e, g⟩ => h (Except.ok.inj e ▸ g)
  | .error _ => isFalse fun ⟨_, e, _⟩ => nomatch e

instance (f : Facts) (key : Answer) : Decidable (Proved f key) := inferInstanceAs (Decidable (∃ s, settle f = .ok s ∧ _))

structure Entry where
  id : String
  facts : Facts
  key : Answer

def AllProved : List Entry → Prop
  | [] => True
  | e :: rest => Proved e.facts e.key ∧ AllProved rest

/-! ## Twin pairs -/

structure TwinPair where
  error : Entry
  clean : Entry
  deciding : List Key
  follow : List Key

deriving instance DecidableEq for Except

/-- What the rules find, in order. -/
def findings (f : Facts) : Read (List Taken) := (·.found.reverse) <$> run f {}

def Facts.keys (f : Facts) : List Key := f.map (·.1)

/-- Names of the facts whose values are not equal in the two cases. -/
def differing (a b : Facts) : List Key := (a.filter fun p => decide (b.get? p.1 ≠ some p.2)).map (·.1)

/-- `into`, with the values of `keys` taken from `source`. -/
def swap (keys : List Key) (source into : Facts) : Facts :=
  into.map fun p => if p.1 ∈ keys then (p.1, (source.get? p.1).getD p.2) else p

/-- One case has a problem and the other has none. -/
def TwinPair.Opposite (p : TwinPair) : Prop := p.error.key.isClean = false ∧ p.clean.key.isClean = true
/-- The twins have the same facts, and the values that differ are exactly the declared ones. -/
def TwinPair.Differ (p : TwinPair) : Prop :=
  p.error.facts.keys = p.clean.facts.keys ∧ (differing p.error.facts p.clean.facts).isPerm (p.deciding ++ p.follow) = true
/-- Correcting only the deciding facts of the error case removes every finding. -/
def TwinPair.Corrected (p : TwinPair) : Prop := findings (swap p.deciding p.clean.facts p.error.facts) = .ok []
/-- Changing only the deciding facts of the clean twin creates the findings of the error case. -/
def TwinPair.Broken (p : TwinPair) : Prop := findings (swap p.deciding p.error.facts p.clean.facts) = findings p.error.facts

instance (p : TwinPair) : Decidable p.Opposite := inferInstanceAs (Decidable (_ ∧ _))
instance (p : TwinPair) : Decidable p.Differ := inferInstanceAs (Decidable (_ ∧ _))
instance (p : TwinPair) : Decidable p.Corrected := inferInstanceAs (Decidable (_ = _))
instance (p : TwinPair) : Decidable p.Broken := inferInstanceAs (Decidable (_ = _))

/-! ## The exported data -/

/-- Every exported day number is the day number of its printed date, and converts back to it. -/
def DatesAgree (dates : List (Int × Civil)) : Prop := ∀ d ∈ dates, dayNumber d.2 = d.1 ∧ civil d.1 = d.2
def TimesAgree (times : List (Int × Civil × Int)) : Prop :=
  ∀ t ∈ times, dayNumber t.2.1 * 1440 + t.2.2 = t.1 ∧ 0 ≤ t.2.2 ∧ t.2.2 < 1440

instance (dates : List (Int × Civil)) : Decidable (DatesAgree dates) := inferInstanceAs (Decidable (∀ _ ∈ dates, _))
instance (times : List (Int × Civil × Int)) : Decidable (TimesAgree times) := inferInstanceAs (Decidable (∀ _ ∈ times, _))

end FairBill
