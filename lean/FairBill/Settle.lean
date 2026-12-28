import FairBill.Claims
/-!
# Running the rules and settling a case

All 24 rules run on every case, in the order of `order`, on one ledger.
-/
namespace FairBill

/-- A rule from `Rules.lean` on the ledger. Its amount comes off this bill, and is never more than what is left on it.
A refund, a rights problem or a case without this bill is only noted. -/
def onBill (rule : RuleId) (doc : String) (check : Facts → Read (Option Finding)) : Step := fun f o st => do
  let some x ← check (st.view f) | return st
  if st.has doc ∧ x.kind ≠ .noAmount then st.cut o rule doc x.mills x.kind else return st.note o rule x.mills x.kind

/-- V02 on the ledger: one finding for all bills over their estimate. -/
def overEstimate : Step := fun f o st => do
  if o.blocks ⟨.V02, "", 0⟩ .canDispute then return st
  let (st, taken) ← (← estimateOverruns (st.view f)).foldlM (init := (st, (0 : Int))) fun (st, taken) (d, over) => do
    let got := min over (← st.bill d).left
    return ({ st with bills := st.bills.map (Bill.minus d got) }, taken + got)
  return if taken = 0 then st else st.note o .V02 taken .canDispute

/-- V09 on the ledger. The first line then holds the units that were really given. -/
def overPackage : Step := fun f o st => do
  let after ← onBill .V09 "doctor_bill" drugUnits f o st
  if after.found.length = st.found.length then return after
  let (_, given) ← drugUnitsGiven f
  return { after with lines := after.lines.map fun x => if x.doc = "doctor_bill" ∧ x.row = 1 then { x with units := given } else x }

/-- The fixed order: take off lines, cut units, correct prices, cap the patient's share, then refunds and rights. -/
def order : List (RuleId × Step) := [
  (.V10, onBill .V10 "hospital_bill" paymentWindow), (.V21, duplicates), (.V18, splitBill), (.V19, codePairs false),
  (.V14, codePairs true), (.V11, globalPeriod),
  (.V09, overPackage), (.V15, anesthesiaUnits), (.V20, unitLimit),
  (.V12, siteOfService), (.V13, endoscopyFamily), (.V02, overEstimate), (.V22, markup),
  (.V05, onBill .V05 "imaging_bill" preventiveCare), (.V07, onBill .V07 "surgeon_bill" consentTiming), (.V23, emergencyBalance),
  (.V16, planShare), (.V01, onBill .V01 "hospital_bill_2" deductibleCredit), (.V17, yearlyLimit), (.V24, charityCare),
  (.V08, onBill .V08 "hospital_bill" charityTier), (.V03, onBill .V03 "hospital_bill" charityCap),
  (.V06, onBill .V06 "" missingRefund), (.V04, onBill .V04 "" earlyCreditReport)]

/-- The ledger after all rules. -/
def run (f : Facts) (o : Options) : Read Ledger := do
  order.foldlM (init := ← Ledger.start f) fun st step => step.2 f o st

/-- What each rule finds alone, with every other problem left on the bill. -/
def runAlone (f : Facts) : Read (List Taken) := do
  let start ← Ledger.start f
  let each ← RuleId.all.mapM fun r => do
    let some step := order.lookup r | fail "a rule is not in the order"
    return (← step f {} start).found.reverse
  return each.flatten

/-! ## Settling -/

/-- One finding with its other right amounts, lowest first: the problem alone, and the problem corrected after all others. Zero is
right only when the problem removes nothing after all others are corrected. A problem that is not found alone is not worth zero. -/
structure Settled where
  place : Place
  mills : Int
  kind : Kind
  also : List Int
  deriving DecidableEq

/-- Everything the answer key needs. -/
structure Settlement where
  findings : List Settled
  /-- Problems that are real alone, but whose dollars another finding already removed. -/
  absorbed : List (Place × Int)
  /-- Still to pay if a disputed amount is not taken off, and if all of it is. -/
  owed : List Int
  /-- What the corrections took off the bills. -/
  removed : Int
  deriving DecidableEq

def total (xs : List Taken) : Int := (xs.map (·.mills)).sum

def settle (f : Facts) : Read Settlement := do
  let full ← run f {}
  let found := full.found.reverse
  let alone ← runAlone f
  unless (found.map (·.place)).Nodup ∧ (alone.map (·.place)).Nodup do fail "two findings at one place"
  let findings ← found.mapM fun x => do
    let last := total found - total (← run f { skip := [x.place] }).found
    let first := ((alone.find? (·.place = x.place)).map (·.mills)).getD last
    let also := ([min first last, max first last].filter fun m => m ≠ x.mills ∧ (0 < m ∨ (m = 0 ∧ last = 0))).eraseDups
    return { place := x.place, mills := x.mills, kind := x.kind, also }
  let hidden := alone.filter fun x => !(found.map (·.place)).contains x.place
  let owed ← full.owed f
  let firm ← (← run f { disputes := false }).owed f
  return { findings, absorbed := hidden.map fun x => (x.place, x.mills), owed := [firm, owed].eraseDups, removed := full.removed }

end FairBill
