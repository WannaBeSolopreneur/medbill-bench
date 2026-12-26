import FairBill.Rules
/-!
# Answers and twin pairs

The shapes that `Cases.lean` fills in, and the comparisons that `Pairs.lean` proves.
-/
namespace FairBill

deriving instance DecidableEq for Except

/-- One finding from the answer key. `kinds` are the accepted kinds, the key's own kind first. -/
structure Answer where
  rule : RuleId
  mills : Int
  kinds : List Kind

structure TwinPair where
  rule : RuleId
  errorId : String
  cleanId : String
  error : Facts
  clean : Facts
  /-- Answer key of the error case and of the clean twin. -/
  errorKey : Option Answer
  cleanKey : Option Answer
  deciding : List Key
  follow : List Key

/-- The key's own finding: its amount and its first accepted kind. -/
def Answer.finding? (a : Answer) : Option (RuleId × Finding) := a.kinds.head?.map fun k => (a.rule, ⟨a.mills, k⟩)

/-- All ten rules ran and none returned a finding. -/
def allClear : List (RuleId × Read (Option Finding)) := RuleId.all.map fun r => (r, .ok none)

/-- All ten rules ran, only `r` returned a finding, and it is `x`. -/
def only (r : RuleId) (x : Finding) : List (RuleId × Read (Option Finding)) :=
  RuleId.all.map fun q => (q, .ok (if q = r then some x else none))

/-- The result the answer key calls for: its finding and nothing else, or nothing at all. -/
def expected (key : Option Answer) : List (RuleId × Read (Option Finding)) :=
  match key.bind Answer.finding? with
  | some (r, x) => only r x
  | none => allClear

def Facts.keys (f : Facts) : List Key := f.map (·.1)

/-- Names of the facts whose values are not equal in the two cases. -/
def differing (a b : Facts) : List Key := (a.filter fun p => decide (b.get? p.1 ≠ some p.2)).map (·.1)

/-- `into`, with the values of `keys` taken from `source`. -/
def swap (keys : List Key) (source into : Facts) : Facts :=
  into.map fun p => if p.1 ∈ keys then (p.1, (source.get? p.1).getD p.2) else p

/-- The error case with only its deciding facts corrected. -/
def TwinPair.corrected (p : TwinPair) : Facts := swap p.deciding p.clean p.error

/-- The clean twin with only its deciding facts changed. -/
def TwinPair.broken (p : TwinPair) : Facts := swap p.deciding p.error p.clean

end FairBill
