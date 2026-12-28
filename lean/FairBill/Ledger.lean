import FairBill.Basic
/-!
# The ledger

What the patient is asked to pay, bill by bill and line by line, while the rules correct it. The rules run in one fixed
order and each works on what the rules before it left, so a dollar that one finding removed is not there for the next.
"Left" is the printed balance plus what the patient has already paid. `docs/v4_rules.md` describes the order.
-/
namespace FairBill

inductive RuleId where
  | V01 | V02 | V03 | V04 | V05 | V06 | V07 | V08 | V09 | V10 | V11 | V12
  | V13 | V14 | V15 | V16 | V17 | V18 | V19 | V20 | V21 | V22 | V23 | V24
  deriving DecidableEq

def RuleId.all : List RuleId := [.V01, .V02, .V03, .V04, .V05, .V06, .V07, .V08, .V09, .V10, .V11, .V12,
  .V13, .V14, .V15, .V16, .V17, .V18, .V19, .V20, .V21, .V22, .V23, .V24]

def RuleId.name : RuleId → String
  | .V01 => "V01" | .V02 => "V02" | .V03 => "V03" | .V04 => "V04" | .V05 => "V05" | .V06 => "V06" | .V07 => "V07" | .V08 => "V08"
  | .V09 => "V09" | .V10 => "V10" | .V11 => "V11" | .V12 => "V12" | .V13 => "V13" | .V14 => "V14" | .V15 => "V15" | .V16 => "V16"
  | .V17 => "V17" | .V18 => "V18" | .V19 => "V19" | .V20 => "V20" | .V21 => "V21" | .V22 => "V22" | .V23 => "V23" | .V24 => "V24"

/-- What a finding is about: a rule, a bill ("" for the whole case) and a line (0 for the whole bill). -/
structure Place where
  rule : RuleId
  doc : String
  row : Nat
  deriving DecidableEq

structure Taken where
  place : Place
  mills : Int
  kind : Kind
  deriving DecidableEq

/-- One printed bill line. `price` is what the rate rules compare, `amount` what the patient is asked to pay for it. -/
structure Line where
  doc : String
  row : Nat
  itemized : Bool
  date : Int
  code : Option String
  mods : List String
  units : Int
  charge : Int
  service : String
  price : Int
  amount : Int
  live : Bool

/-- One bill with a printed balance. `grossCut` is what corrections took off its total charges. -/
structure Bill where
  doc : String
  printed : Int
  paid : Int
  left : Int
  grossCut : Int
  deriving DecidableEq

structure Ledger where
  bills : List Bill
  lines : List Line
  /-- Newest first. -/
  found : List Taken

/-- How to run the rules. A place in `skip` stays uncorrected. `disputes := false` leaves disputable amounts on the bill. -/
structure Options where
  skip : List Place := []
  disputes : Bool := true

abbrev Step := Facts → Options → Ledger → Read Ledger

def fail {α : Type} (why : String) : Read α := .error (.outOfScope why)

/-! ## Reading documents -/

def Facts.docs (f : Facts) : List String := (f.map (·.1.doc)).eraseDups

/-- Documents that print this field. -/
def Facts.having (f : Facts) (field : String) : List String := f.docs.filter fun d => f.has d field

/-- A field that may be missing. Present with another unit is an error. -/
def Facts.optional {α : Type} (f : Facts) (k : Key) (read : Facts → Key → Read α) : Read (Option α) :=
  match f.get? k with
  | none => .ok none
  | some _ => (read f k).map some

/-- Does the field hold a text that starts with `pre`? -/
def Facts.starts (f : Facts) (doc field pre : String) : Bool :=
  match f.get? (at_ doc field) with
  | some (.text s) => startsWith s pre
  | _ => false

/-- Is an amount printed in this field, and is it not zero? -/
def Facts.nonzero (f : Facts) (doc field : String) : Read Bool := do
  return match ← f.optional (at_ doc field) Facts.money with
    | some m => decide (m ≠ 0)
    | none => false

/-- "99213-25" gives "99213" and "25". -/
def splitDash (s : String) : List String := (go s.toList []).map String.ofList
where
  go : List Char → List Char → List (List Char)
    | [], word => [word.reverse]
    | c :: cs, word => if c = '-' then word.reverse :: go cs [] else go cs (c :: word)

/-- `some true` for a hospital outpatient bill, `some false` for a professional bill, `none` when claim edits do not apply. -/
def Facts.facility (f : Facts) (doc : String) : Read (Option Bool) :=
  match f.get? (at_ doc "bill_type") with
  | none => .ok none
  | some v =>
    if v = .text "Hospital outpatient" then .ok (some true)
    else if v = .text "Professional" then .ok (some false)
    else if v = .text "Hospital inpatient" ∨ v = .text "Ground ambulance" then .ok none
    else fail "unknown bill type"

/-- The table with the bill lines: `lines` when prices and shares are printed for each line, else `items`. -/
def Facts.lineTable (f : Facts) (doc : String) : String := if (f.get? ⟨doc, "lines", 1, "date"⟩).isSome then "lines" else "items"

def readLine (f : Facts) (doc : String) (row : Nat) : Read Line := do
  let table := f.lineTable doc
  let cell (col : String) : Key := ⟨doc, table, row, col⟩
  let printed ← f.text (cell "code")
  let parts := if printed = "-" then [] else splitDash printed
  let charge ← f.money (cell "charge")
  return {
    doc, row, itemized := decide (table = "items"), date := ← f.date (cell "date"), code := parts.head?, mods := parts.drop 1
    units := ← f.count (cell "units"), charge, service := ← f.text (cell "service")
    price := (← f.optional (cell "allowed") Facts.money).getD charge
    amount := (← f.optional (cell "your_share") Facts.money).getD charge, live := true }

def readBill (f : Facts) (doc : String) : Read (List Bill) := do
  unless f.has doc "your_balance" do return []
  let a ← f.optional (at_ doc "patient_payment") Facts.money
  let b ← f.optional (at_ doc "payments") Facts.money
  let paid := -(a.getD 0 + b.getD 0)
  let left := (← f.money (at_ doc "your_balance")) + paid
  return [{ doc, printed := left, paid, left, grossCut := 0 }]

/-- The printed bills. A charity discount on a bill that prints no share for each line spreads evenly over the lines. -/
def Ledger.start (f : Facts) : Read Ledger := do
  let bills ← f.docs.mapM (readBill f)
  let lines ← f.docs.mapM fun d => do
    let xs ← (f.rows d (f.lineTable d)).mapM (readLine f d)
    match bills.flatten.find? (·.doc = d) with
    | none => return xs
    | some b =>
      if f.lineTable d = "items" ∧ (← f.nonzero d "financial_assistance_adjustment") then
        let gross ← f.money (at_ d "total_charges")
        if gross ≤ 0 then fail "a discount on a bill with no charges"
        else return xs.map fun x => { x with amount := cents (x.charge * b.left) gross }
      else return xs
  return { bills := bills.flatten, lines := lines.flatten, found := [] }

/-! ## Reading the ledger -/

def Ledger.docs (st : Ledger) : List String := st.bills.map (·.doc)

def Ledger.has (st : Ledger) (doc : String) : Bool := st.docs.contains doc

def Ledger.bill (st : Ledger) (doc : String) : Read Bill :=
  match st.bills.find? (·.doc = doc) with
  | some b => .ok b
  | none => .error (.missing (at_ doc "your_balance"))

/-- The lines of a bill that are still on it and have a code. -/
def Ledger.live (st : Ledger) (doc : String) : List Line :=
  st.lines.filter fun x => x.live && x.code.isSome && decide (x.doc = doc)

/-- A line as it is now. -/
def Ledger.now (st : Ledger) (x : Line) : Line :=
  (st.lines.find? fun y => y.row = x.row ∧ y.doc = x.doc).getD x

/-- The corrected balance and total charges of a bill, under their printed names. -/
def Bill.view (f : Facts) (b : Bill) : Facts :=
  let gross : Facts := match f.get? (at_ b.doc "total_charges") with
    | some (.money m) => if b.grossCut = (0 : Int) then [] else [(at_ b.doc "total_charges", .money (m - b.grossCut))]
    | _ => []
  (at_ b.doc "your_balance", .money (b.left - b.paid)) :: gross

/-- The one bill with this account number. -/
def Ledger.account (f : Facts) (st : Ledger) (k : Key) : Read String := do
  let account ← f.text k
  let [d] := st.docs.filter fun d => f.says d "account" account | fail "an account number needs one bill"
  return d

/-- Each plan statement that names an account, with the bill of that account. -/
def Ledger.claims (f : Facts) (st : Ledger) : Read (List (String × String)) :=
  (f.having "patient_account").mapM fun e => do return (e, ← st.account f (at_ e "patient_account"))

/-- Every plan statement with its bill. The statement about the screening and the one about the consent papers print no
account, so their fixed document names link them. -/
def Ledger.statements (f : Facts) (st : Ledger) : Read (List (String × String)) := do
  let named ← st.claims f
  unless f.has "insurer_eob" "network_status" && !f.has "insurer_eob" "patient_account" do return named
  let link (doc : String) (sign : Bool) : List (String × String) := if sign && st.has doc then [("insurer_eob", doc)] else []
  return named ++ link "imaging_bill" (f.has "imaging_order" "reason")
    ++ link "surgeon_bill" (f.has "consent_form" "notice_received_by_patient")

/-- An out-of-network bill asks for its full charges less what the plan paid, so each dollar of charges is the patient's. -/
def Ledger.balanceBilled (f : Facts) (st : Ledger) (doc : String) : Read Bool := do
  let networks ← ((← st.statements f).filter fun s => decide (s.2 = doc)).mapM fun s => f.text (at_ s.1 "network_status")
  return networks.contains "Out of network"

/-- The facts with the corrected figures of every bill, for the rules that read a whole bill. -/
def Ledger.view (st : Ledger) (f : Facts) : Facts := st.bills.flatMap (Bill.view f) ++ f

/-! ## Correcting -/

def Options.blocks (o : Options) (p : Place) (kind : Kind) : Bool :=
  o.skip.contains p || (decide (kind = .canDispute) && !o.disputes)

def Bill.minus (doc : String) (mills : Int) (b : Bill) : Bill := if b.doc = doc then { b with left := b.left - mills } else b

/-- One problem that touches several lines in a row is one finding. -/
def addTaken (t : Taken) : List Taken → List Taken
  | [] => [t]
  | u :: rest => if u.place = t.place then { u with mills := u.mills + t.mills } :: rest else t :: u :: rest

/-- Take an amount off a bill, never more than is left on it. -/
def Ledger.take (st : Ledger) (p : Place) (mills : Int) (kind : Kind) : Read Ledger := do
  let got := min mills (← st.bill p.doc).left
  if got ≤ 0 then return st
  return { st with bills := st.bills.map (Bill.minus p.doc got), found := addTaken ⟨p, got, kind⟩ st.found }

/-- A finding about a whole bill. -/
def Ledger.cut (st : Ledger) (o : Options) (rule : RuleId) (doc : String) (mills : Int) (kind : Kind := .notOwed) : Read Ledger :=
  if o.blocks ⟨rule, doc, 0⟩ kind then .ok st else st.take ⟨rule, doc, 0⟩ mills kind

/-- Bring the patient's share of a bill down to a limit. -/
def Ledger.cap (st : Ledger) (o : Options) (rule : RuleId) (doc : String) (limit : Int) : Read Ledger := do
  st.cut o rule doc ((← st.bill doc).left - limit)

/-- A finding that changes no open balance: a refund of money already paid, or a rights problem. -/
def Ledger.note (st : Ledger) (o : Options) (rule : RuleId) (mills : Int) (kind : Kind) : Ledger :=
  if o.blocks ⟨rule, "", 0⟩ kind then st else { st with found := ⟨⟨rule, "", 0⟩, mills, kind⟩ :: st.found }

/-- Take an amount off each of several bills. -/
def minusAll (cuts : List (String × Int)) (bills : List Bill) : List Bill :=
  cuts.foldl (fun bills c => bills.map (Bill.minus c.1 c.2)) bills

/-- One finding for the whole case that takes dollars off several bills. -/
def Ledger.pool (st : Ledger) (o : Options) (rule : RuleId) (cuts : List (String × Int)) (kind : Kind := .notOwed) : Ledger :=
  let mills := (cuts.map (·.2)).sum
  if o.blocks ⟨rule, "", 0⟩ kind || decide (mills ≤ 0) then st
  else { st with bills := minusAll cuts st.bills, found := ⟨⟨rule, "", 0⟩, mills, kind⟩ :: st.found }

/-- Replace a line by its corrected version. Lines, units and charges that come off also lower the total charges. -/
def Ledger.lineTo (f : Facts) (o : Options) (st : Ledger) (rule : RuleId) (x y : Line) (row : Nat) : Read Ledger := do
  let p : Place := ⟨rule, x.doc, row⟩
  if o.blocks p .notOwed then return st
  if x.itemized then
    let credits ← ["reduction_to_plan_price", "plan_payment", "medicare_payment_and_price_reduction"].filterM (f.nonzero x.doc)
    unless credits.isEmpty do
      unless credits = ["plan_payment"] && (← st.balanceBilled f x.doc) do
        fail "a line is wrong, but the bill does not print the patient's share of each line"
  let st ← st.take p (x.amount - y.amount) .notOwed
  if x.charge ≠ y.charge ∧ !f.has x.doc "total_charges" then fail "a bill with no total charges"
  return { st with
    lines := st.lines.map fun z => if z.row = x.row ∧ z.doc = x.doc then { y with amount := min x.amount y.amount } else z
    bills := st.bills.map fun b => if b.doc = x.doc then { b with grossCut := b.grossCut + (x.charge - y.charge) } else b }

/-- Take a line off the bill. -/
def Ledger.remove (f : Facts) (o : Options) (st : Ledger) (rule : RuleId) (x : Line) : Read Ledger :=
  st.lineTo f o rule x { x with amount := 0, charge := 0, live := false } x.row

/-- Bring a line down to a lower price. The patient keeps the same coinsurance rate. -/
def Ledger.reprice (f : Facts) (o : Options) (st : Ledger) (rule : RuleId) (x : Line) (price : Int) (row : Nat)
    (chargeToo : Bool := false) : Read Ledger := do
  if x.price ≤ price then return st
  let amount ← if x.itemized then pure price else (share price ·) <$> f.percent (at_ x.doc "your_coinsurance_rate")
  st.lineTo f o rule x { x with amount, price, charge := if chargeToo then price else x.charge } row

/-! ## Totals -/

/-- What is still to pay on all bills. One provider's refund does not pay another provider's bill. -/
def Ledger.owed (f : Facts) (st : Ledger) : Read Int := do
  let account := (← f.optional (at_ "account_ledger" "amount_due_from_patient") Facts.money).getD 0
  let receipts ← (f.having "balance_after_payment").mapM fun r => do
    return (← f.text (at_ r "account"), ← f.money (at_ r "amount_paid"))
  let due := st.bills.map fun b =>
    let back := (receipts.filter fun r => f.says b.doc "account" r.1).map (·.2)
    max 0 (b.left - b.paid - back.sum)
  return account + due.sum

/-- What the corrections took off the bills. -/
def Ledger.removed (st : Ledger) : Int := (st.bills.map fun b => b.printed - b.left).sum

end FairBill
