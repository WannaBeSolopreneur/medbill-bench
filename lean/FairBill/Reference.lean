import FairBill.ReferenceData
import FairBill.Ledger
/-!
# Looking up CMS values

`ReferenceData.lean` holds the tables of `data/v4_reference.json`. A code or place that is not in them is an error, so a
lookup never answers "nothing found" for something it does not hold.
-/
namespace FairBill.Reference

structure Drug where
  /-- Medicare payment limit of one billing unit, in mills. -/
  limit : Int
  /-- Thousandths of one percent. -/
  coinsurance : Int
  /-- Billing units in one package, by package number. -/
  packages : List (String × Int)
  deriving DecidableEq

def drugs : List (String × Drug) := drugRows.map fun (code, limit, coinsurance, packages) => (code, ⟨limit, coinsurance, packages⟩)

/-- One row of the physician fee schedule. RVUs are in hundredths. -/
structure Fee where
  status : String
  work : Int
  facilityPe : Int
  officePe : Int
  malpractice : Int
  globalDays : String
  /-- Multiple procedure flag. 3 marks a family of scopes. -/
  multiple : String
  /-- Base scope of the family, or "". -/
  baseScope : String
  /-- Reading and technical part flag. 2 marks a code that is only a reading. -/
  testPart : String

def fee (code modifier : String) : Read Fee :=
  match (feeRows.lookup code).bind (·.lookup modifier) with
  | some (status, work, facilityPe, officePe, malpractice, globalDays, multiple, baseScope, testPart) =>
    .ok { status, work, facilityPe, officePe, malpractice, globalDays, multiple, baseScope, testPart }
  | none => fail "no fee schedule row for this code"

/-- Medicare fee of one unit in mills: RVUs x local price index x conversion factor, rounded once. `none` when Medicare
sets no fee. Hundredths x thousandths x ten-thousandths of a dollar. -/
def physicianFee (code modifier locality : String) (hospital : Bool) : Read (Option Int) := do
  let row ← fee code modifier
  unless ["A", "R", "T"].contains row.status do return none
  let some (work, practice, malpractice) := localityRows.lookup locality | fail "unknown Medicare locality"
  let rvu := row.work * work + (if hospital then row.facilityPe else row.officePe) * practice + row.malpractice * malpractice
  return some (cents (rvu * conversionFactor) 1000000)

/-- National hospital outpatient rate of one unit in mills. `none` when the code has no rate of its own. -/
def hospitalRate (code : String) : Read (Option Int) :=
  match hospitalRates.lookup code with
  | some rate => .ok rate
  | none => fail "this code is not in the reference file"

def known (code : String) : Bool := (hospitalRates.lookup code).isSome

/-- Medicare limit on units for one day with its indicator, or `none` when CMS publishes none. -/
def unitLimit (hospital : Bool) (code : String) : Read (Option (Int × Nat)) :=
  if known code then .ok ((if hospital then hospitalUnitLimits else doctorUnitLimits).lookup code)
  else fail "this code is not in the reference file"

/-- The active edit for two codes: its column 1 code and its modifier indicator. -/
def codePair (hospital : Bool) (a b : String) : Read (Option (String × Nat)) :=
  let edits := if hospital then hospitalPairs else doctorPairs
  let find (x y : String) : Option (String × Nat) := ((edits.lookup x).bind (·.lookup y)).map fun i => (x, i)
  if known a && known b then .ok ((find a b).or (find b a)) else fail "this code is not in the reference file"

/-- 2026 poverty guideline in mills. Household sizes above eight add a fixed amount for each person. -/
def povertyGuideline (people : Int) (region : String) : Read Int := do
  let some (sizes, more) := povertyRows.lookup region | fail "unknown region"
  if people < 1 then fail "a household of nobody"
  let some base := sizes.lookup (min people 8) | fail "no guideline for this household size"
  return 1000 * (base + excess people 8 * more)

end FairBill.Reference
