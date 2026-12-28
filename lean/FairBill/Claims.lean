import FairBill.Rules
/-!
# Rules V11 to V24

Written from the cited rules, not generated from `rules.py`. These rules find their documents by the fields printed on
them and take their findings off the ledger. A case that holds something a rule was not written for is an error, never
"no finding". No rule sees the answer key.
-/
namespace FairBill

/-! ## Codes and wording the rules know -/

def distinctMods : List String := ["59", "XE", "XS", "XP", "XU"]
def anatomicMods : List String := ["LT", "RT", "LC", "LD", "RC", "LM", "RI", "TA", "FA", "E1", "E2", "E3", "E4",
  "F1", "F2", "F3", "F4", "F5", "F6", "F7", "F8", "F9", "T1", "T2", "T3", "T4", "T5", "T6", "T7", "T8", "T9"]
def otherBypassMods : List String := ["24", "25", "57", "58", "78", "79", "27", "91"]
def repeatMods : List String := ["76", "77", "91"]
/-- Place of service codes paid at the hospital rate, and at the office rate. -/
def facilityPlaces : List Int := [2, 19, 21, 22, 23, 24, 26, 31, 34, 41, 42, 51, 52, 53, 56, 61]
def officePlaces : List Int := [1, 3, 4, 9, 10, 11, 12, 13, 14, 15, 16, 17, 20, 25, 27, 32, 33, 49, 50, 54, 55, 57, 58, 60,
  62, 65, 71, 72, 81, 99]
def namedPlaces : List (String × Bool) := [("Hospital outpatient department, on campus", true),
  ("Hospital outpatient department, off campus", true), ("Emergency department", true), ("Physician office", false)]
def visitCodes : List String := ["99202", "99203", "99204", "99205", "99211", "99212", "99213", "99214", "99215"]
def recoveryReasons : List String := ["Recovery check after the surgery", "Problem after the surgery, treated in the office"]
def otherReasons : List String := ["New problem, not related to the surgery", "Visit to decide on the surgery"]
def regions : List (String × String) := [("48 states or DC", "48_states_dc"), ("Alaska", "AK"), ("Hawaii", "HI")]

/-! ## Shared readings -/

def meets (a b : List String) : Bool := a.any b.contains
def sameSet (a b : List String) : Bool := a.all b.contains && b.all a.contains
def among (known mods : List String) : List String := mods.filter known.contains

def Line.theCode (x : Line) : String := x.code.getD ""

/-- Do Medicare's claim rules bind this bill? Medicare Part B, or a bill that says it follows them. -/
def medicareRules (f : Facts) (doc : String) : Read Bool := do
  if (← f.facility doc).isNone then return false
  return f.starts doc "insurance" "Medicare Part" || f.says doc "coding_rules" "Medicare (CMS)"

/-- Bills that Medicare's claim rules bind, with `true` for a hospital outpatient bill. -/
def Ledger.medicareBills (f : Facts) (st : Ledger) : Read (List (String × Bool)) := do
  let bills ← st.docs.mapM fun d => do
    match ← f.facility d with
    | some hospital => return if ← medicareRules f d then [(d, hospital)] else []
    | none => return []
  return bills.flatten

/-- Units of a code on a day that the medical record explains, over all documents. -/
def documentedUnits (f : Facts) (x : Line) : Read Int := do
  let units ← f.docs.mapM fun d => do
    let rows ← (f.rows d "units_record").mapM fun n => do
      let day ← f.date ⟨d, "units_record", n, "date"⟩
      let code ← f.text ⟨d, "units_record", n, "code"⟩
      if day = x.date ∧ some code = x.code then f.count ⟨d, "units_record", n, "units_documented"⟩ else return 0
    return rows.sum
  return units.sum

/-- Was the patient at a hospital? The visit record decides. Without one, the place code on the bill does. -/
def inFacility (f : Facts) (x : Line) : Read Bool := do
  let records ← (f.having "place_of_care").mapM fun d => do
    if (← f.optional (at_ d "visit_date") Facts.date) = some x.date then return [← f.text (at_ d "place_of_care")] else return []
  match records.flatten with
  | place :: others =>
    unless others.all (· = place) do fail "two places of care on one day"
    let some hospital := namedPlaces.lookup place | fail "unknown place of care"
    return hospital
  | [] =>
    let pos ← f.count (at_ x.doc "place_of_service_code")
    if facilityPlaces.contains pos then return true
    if officePlaces.contains pos then return false
    fail "unknown place of service code"

/-- Medicare physician fee of a line for all its units. `none` when the code has no fee. -/
def lineFee (f : Facts) (x : Line) (hospital : Bool) : Read (Option Int) := do
  let part := if x.mods.contains "26" then "26" else if x.mods.contains "TC" then "TC" else ""
  match ← Reference.physicianFee x.theCode part (← f.text (at_ x.doc "medicare_payment_locality")) hospital with
  | some one => return if one = 0 then none else some (one * x.units)
  | none => return none

/-- A line that bills only the doctor's reading of a test. -/
def isReading (x : Line) : Read Bool := do
  if x.mods.contains "26" then return true
  return (← Reference.fee x.theCode "").testPart = "2"

/-! ## Lines that should not be there -/

/-- V21. The same line twice on one bill, with nothing that explains a repeat: no modifier for a repeat, a separate
service or a body side, and no record of that many units. Medicare Claims Processing Manual, chapter 4, section 20.6.5. -/
def duplicates : Step := fun f o st =>
  st.docs.foldlM (init := st) fun st d => do
    let (st, _) ← (st.live d).foldlM (init := (st, ([] : List Line))) fun (st, seen) x => do
      let same := seen.any fun y => decide (y.date = x.date ∧ y.code = x.code ∧ y.units = x.units ∧ y.charge = x.charge
        ∧ y.service = x.service) && sameSet y.mods x.mods
      if !same || meets x.mods (repeatMods ++ distinctMods ++ anatomicMods) then return (st, seen ++ [x])
      let billed := ((seen.filter fun y => y.date = x.date ∧ y.code = x.code).map (·.units)).sum + x.units
      if (← documentedUnits f x) < billed then return (← st.remove f o .V21 x, seen) else return (st, seen ++ [x])
    return st

/-- V18. One reading of one test, billed by the hospital and by the doctor. Whoever read the test may bill it.
Medicare Claims Processing Manual, chapter 12, section 30.3. -/
def splitBill : Step := fun f o st => do
  let readings (st : Ledger) (hospital : Bool) : Read (List Line) := do
    let bills ← st.docs.mapM fun d => do
      if (← f.facility d) = some hospital then (st.live d).filterM isReading else return []
    return bills.flatten
  (← readings st true).foldlM (init := st) fun st x => do
    (← readings st false).foldlM (init := st) fun st y => do
      unless (st.now x).live && x.date = y.date && x.code = y.code do return st
      let readers ← (f.having "read_by").mapM fun d => do
        if (← f.date (at_ d "test_date")) = x.date ∧ some (← f.text (at_ d "test_code")) = x.code then
          return [← f.text (at_ d "read_by")]
        else return []
      let [reader] := readers.flatten | fail "one report must say who read the test"
      if reader = (← f.text (at_ y.doc "billed_by")) then st.remove f o .V18 x
      else if reader = (← f.text (at_ x.doc "billed_by")) then st.remove f o .V18 y
      else fail "neither bill is from the reader of the test"

/-- Did the two procedures have their own site or session? For a pair with modifier 59, XE or XS. -/
def separateService (f : Facts) (a b : Line) : Read Bool := do
  let mods := among distinctMods (a.mods ++ b.mods)
  if meets mods ["XP", "XU"] then fail "modifiers XP and XU are not covered"
  let record (x : Line) : Read (String × Int) := do
    let rows ← f.docs.mapM fun d => do
      let rows ← (f.rows d "procedures").mapM fun n => do
        let cell (col : String) : Key := ⟨d, "procedures", n, col⟩
        if (← f.date (cell "date")) = x.date ∧ some (← f.text (cell "procedure_code")) = x.code then
          return [(← f.text (cell "body_site"), ← f.count (cell "session"))]
        else return []
      return rows.flatten
    let [r] := rows.flatten | fail "no record shows one site and session for each procedure"
    return r
  let p ← record a
  let q ← record b
  let site := decide (p.1 ≠ q.1)
  let session := decide (p.2 ≠ q.2)
  return if sameSet mods ["XS"] then site else if sameSet mods ["XE"] then session else site || session

/-- V19 and V14. Two codes on one day under an active Medicare code pair edit: the column 2 code is not payable.
V19 has no modifier that could separate them. V14 has 59, XS or XE, but no separate site or session, or the pair can never be
separated. 2026 NCCI Medicare Policy Manual, introduction and chapter I. -/
def codePairs (withModifier : Bool) : Step := fun f o st => do
  let rule : RuleId := if withModifier then .V14 else .V19
  (← st.medicareBills f).foldlM (init := st) fun st (d, hospital) =>
    -- every pair is checked on the lines as they were, so the printed order does not matter
    let lines := st.live d
    lines.foldlM (init := st) fun st a => lines.foldlM (init := st) fun st b => do
      unless a.date = b.date && a.code ≠ b.code do return st
      unless (st.now b).live do return st
      let some (first, indicator) ← Reference.codePair hospital a.theCode b.theCode | return st
      if first ≠ a.theCode then return st
      let mods := a.mods ++ b.mods
      if meets mods distinctMods ≠ withModifier then return st
      if indicator = 0 then return ← st.remove f o rule b
      if withModifier then
        if ← separateService f a b then return st else st.remove f o rule b
      else if !meets mods otherBypassMods && sameSet (among anatomicMods a.mods) (among anatomicMods b.mods) then
        st.remove f o rule b
      else return st

/-- V11. A visit about the recovery, from the day before major surgery to day 90 after it, by the surgeon's practice.
Medicare Claims Processing Manual, chapter 12, sections 40.1 and 40.2. -/
def globalPeriod : Step := fun f o st => do
  (← st.medicareBills f).foldlM (init := st) fun st (d, hospital) => do
    if hospital then return st
    ((st.live d).filter fun x => visitCodes.contains x.theCode).foldlM (init := st) fun st x =>
      (f.having "date_of_surgery").foldlM (init := st) fun st op => do
        let day := x.date - (← f.date (at_ op "date_of_surgery"))
        let handedOver := (← f.optional (at_ op "aftercare_given_to_another_practice") Facts.yesNo) = some true
        if (← f.text (at_ op "practice")) ≠ (← f.text (at_ d "billed_by")) ∨ handedOver ∨ !(st.now x).live then return st
        if (← Reference.fee (← f.text (at_ op "procedure_code")) "").globalDays ≠ "090" then fail "only 90-day procedures are covered"
        unless -1 ≤ day && day ≤ Sources.globalDays do return st
        let reasons ← (f.having "reason_for_visit").mapM fun r => do
          if (← f.optional (at_ r "visit_date") Facts.date) = some x.date then return [← f.text (at_ r "reason_for_visit")] else return []
        let [reason] := reasons.flatten | fail "a visit in the global period needs one record with its reason"
        if recoveryReasons.contains reason then st.remove f o .V11 x
        else if otherReasons.contains reason then return st
        else fail "unknown reason for the visit"

/-! ## Units -/

/-- V15. Time units are minutes / 15 to one decimal. A doctor who directs two to four cases at once is paid half.
The base units and the unit price are printed on the bill. Medicare Claims Processing Manual, chapter 12, section 50. -/
def anesthesiaUnits : Step := fun f o st =>
  (f.having "base_units").foldlM (init := st) fun st d => do
    unless ← medicareRules f d do return st
    let day ← f.date (at_ d "date_of_service")
    let records ← (f.having "anesthesia_start").filterM fun r => do
      return decide ((← f.time (at_ r "anesthesia_start")) / 1440 = day)
    let [r] := records | fail "an anesthesia bill needs one record"
    let [x] := st.live d | fail "an anesthesia bill needs one line"
    let minutes := (← f.time (at_ r "anesthesia_end")) - (← f.time (at_ r "anesthesia_start"))
    let cases ← f.count (at_ r "cases_directed_at_the_same_time")
    if minutes ≤ 0 ∨ cases = 1 ∨ 4 < cases then fail "anesthesia time or number of directed cases"
    let tenths := (2 * minutes * 10 + 15) / 30
    let full := (10 * (← f.count (at_ d "base_units")) + tenths) * (← f.money (at_ d "price_per_unit"))
    let right := cents (full * (if cases = 0 then 2 else 1)) 20
    st.reprice f o .V15 x right x.row (chargeToo := x.itemized)

/-- Lines grouped by a key, both in order of first appearance. -/
def groupBy {α κ : Type} [DecidableEq κ] (key : α → κ) (xs : List α) : List (List α) :=
  (xs.map key).eraseDups.map fun k => xs.filter fun x => key x = k

/-- V20. Units above the Medicare limit for one day come off, last line first. Limits with indicator 1 count each line.
With indicator 3 the record can explain more. On a hospital bill the codes of `onePerEpisode` are one unit for a visit, and a count
of units is no proof of two visits. 2026 NCCI Medicare Policy Manual, chapter I and chapter V, section G.6. -/
def unitLimit : Step := fun f o st => do
  (← st.medicareBills f).foldlM (init := st) fun st (d, hospital) => do
    let limited ← (st.live d).mapM fun x => do
      return (← Reference.unitLimit hospital x.theCode).toList.map fun limit =>
        (x, if hospital && Sources.onePerEpisode.contains x.theCode then (1, limit.2) else limit)
    let groups := groupBy (fun (x, limit) => (x.date, x.code, if limit.2 = 1 then x.row else 0)) limited.flatten
    groups.foldlM (init := st) fun st group => do
      let some (first, limit, indicator) := group.head? | return st
      let xs := group.map (·.1)
      let last := (xs.getLast?.getD first).row
      let extra := (xs.map (·.units)).sum - limit
      if extra ≤ 0 || o.blocks ⟨.V20, d, last⟩ .notOwed then return st
      if limit = 0 then fail "a unit limit of 0 means not payable rather than too many"
      let oneVisit := hospital && Sources.onePerEpisode.contains first.theCode
      if !oneVisit && indicator = 3 && limit < (← documentedUnits f first) then return st
      if xs.any fun x => x.units ≤ 0 || x.charge * first.units ≠ first.charge * x.units || x.amount * first.units ≠ first.amount * x.units then
        fail "different unit prices, so the papers do not say which units come off"
      let (st, _) ← xs.reverse.foldlM (init := (st, extra)) fun (st, extra) x => do
        let off := min extra x.units
        if off = 0 then return (st, extra)
        let keep := x.units - off
        let y := { x with units := keep, amount := cents (x.amount * keep) x.units, charge := cents (x.charge * keep) x.units
                          price := cents (x.price * keep) x.units, live := decide (0 < keep) }
        return (← st.lineTo f o .V20 x y last, extra - off)
      return st

/-! ## Prices -/

/-- Doctors' bills that print the Medicare payment locality and follow Medicare's rules. -/
def Ledger.localityBills (f : Facts) (st : Ledger) : Read (List String) :=
  (f.having "medicare_payment_locality").filterM fun d => do
    return st.has d && (← medicareRules f d) && (← f.facility d) = some false

/-- V12. The office price was charged although the patient was in a hospital outpatient department.
Medicare Claims Processing Manual, chapter 12, section 20.4.2. -/
def siteOfService : Step := fun f o st => do
  (← st.localityBills f).foldlM (init := st) fun st d =>
    (st.live d).foldlM (init := st) fun st x => do
      unless ← inFacility f x do return st
      let some low ← lineFee f x true | return st
      let some high ← lineFee f x false | return st
      if x.price = high ∧ low < high then st.reprice f o .V12 x low 0 else return st

/-- Highest fee first. Equal fees stay in printed order. -/
def rankIn (x : Line × Int) : List (Line × Int) → List (Line × Int)
  | [] => [x]
  | y :: ys => if y.2 < x.2 then x :: y :: ys else y :: rankIn x ys

/-- V13. Scopes of one family: the highest at full price, each other one only for what it adds to the base scope.
Medicare Claims Processing Manual, chapter 12, section 40.6.C.13. -/
def endoscopyFamily : Step := fun f o st => do
  (← st.localityBills f).foldlM (init := st) fun st d => do
    let scopes ← (st.live d).mapM fun x => do
      let row ← Reference.fee x.theCode ""
      return if row.multiple = "3" ∧ row.baseScope ≠ "" then [(x, row.baseScope)] else []
    (groupBy (fun (x, base) => (x.date, base)) scopes.flatten).foldlM (init := st) fun st family => do
      let (x, base) :: _ :: _ := family | return st
      if family.any fun (y, _) => y.units ≠ 1 then fail "a scope with more than one unit"
      let hospital ← inFacility f x
      let some baseFee ← Reference.physicianFee base "" (← f.text (at_ d "medicare_payment_locality")) hospital
        | fail "the base scope has no fee"
      let priced ← family.mapM fun (y, _) => do
        let some full ← lineFee f y hospital | fail "a scope has no fee"
        return (y, full)
      ((priced.foldl (fun sorted y => rankIn y sorted) []).drop 1).foldlM (init := st) fun st (y, full) =>
        if y.price = full then st.reprice f o .V13 y (max 0 (full - baseFee)) 0 else return st

/-- V22. Self-pay lines at five times the Medicare rate or more can be disputed down to that rate. The five-times line is this
benchmark's own. Dollars that an estimate overrun already took are not taken again. -/
def markup : Step := fun f o st =>
  st.docs.foldlM (init := st) fun st d => do
    let some hospital ← f.facility d | return st
    unless f.starts d "insurance" "None" do return st
    let gaps ← (st.live d).mapM fun x => do
      let rate : Option Int ← if hospital && !(← isReading x) then
          pure ((← Reference.hospitalRate x.theCode).map (· * x.units))
        else if ["A", "R", "T"].contains (← Reference.fee x.theCode "").status then
          lineFee f x (← if hospital then pure true else inFacility f x)
        else pure none
      return match rate with
        | some r => if r ≠ 0 ∧ Sources.markupTimes * r ≤ x.charge ∧ r < x.amount then [(x.row, x.amount - r)] else []
        | none => []
    let onBill := (st.lines.filter fun x => x.live && decide (x.doc = d)).map (·.amount)
    let floor := onBill.sum - (gaps.flatten.map (·.2)).sum
    gaps.flatten.foldlM (init := st) fun st (row, gap) => do
      if o.blocks ⟨.V22, d, row⟩ .canDispute then return st
      st.take ⟨.V22, d, row⟩ (min gap ((← st.bill d).left - floor)) .canDispute

/-! ## The patient's share -/

/-- Out-of-network emergency care by a hospital or a doctor. -/
def protectedEmergency (f : Facts) (e d : String) : Read Bool := do
  unless f.says e "network_status" "Out of network" && f.says e "type_of_care" "Emergency" do return false
  unless f.says d "bill_type" "Hospital outpatient" || f.says d "bill_type" "Professional" do
    fail "only emergency hospitals and doctors are covered"
  return true

/-- V23. Out-of-network emergency care costs the patient no more than the in-network share. 45 CFR 149.410(a). -/
def emergencyBalance : Step := fun f o st => do
  (← st.claims f).foldlM (init := st) fun st (e, d) => do
    if ← protectedEmergency f e d then st.cap o .V23 d (← f.money (at_ e "your_in_network_share")) else return st

/-- V16. An in-network bill above the share on the plan's own statement. -/
def planShare : Step := fun f o st => do
  (← st.claims f).foldlM (init := st) fun st (e, d) => do
    if (← f.text (at_ e "network_status")) = "In network" then st.cap o .V16 d (← f.money (at_ e "your_share")) else return st

/-- How much of `asked` on this bill counts toward the yearly limit, `none` when nothing does. In network, all of it. For
protected care out of network, at most the in-network share: the rest is balance billing, not cost sharing. Protected is emergency
care, and care at an in-network facility without valid consent. 45 CFR 149.110(b)(3)(v), 149.120(b) and (c)(5). -/
def counted (f : Facts) (e d : String) (asked : Bill → Int) (b : Bill) : Read (Option Int) := do
  if (← f.text (at_ e "network_status")) = "In network" then return some (asked b)
  let isProtected ← if ← protectedEmergency f e d then pure true
    else if !f.says e "place_of_care_network_status" "In network" then pure false
    else if f.has "consent_form" "notice_received_by_patient" then (!·) <$> validConsent f
    else pure true
  if isProtected then return some (min (asked b) (← f.money (at_ e "your_in_network_share"))) else return none

/-- A claim that counts toward the yearly limit. -/
structure Counted where
  eob : String
  doc : String
  day : Int
  /-- Before any correction, and now. -/
  printed : Int
  now : Int

def lettersBefore : List Char → List Char → Bool
  | _, [] => false
  | [], _ :: _ => true
  | a :: as, b :: bs => a.toNat < b.toNat || (a.toNat = b.toNat && lettersBefore as bs)

/-- Earlier processed first. On one day the claim of the first counter comes first, then by the name of the statement. -/
def Counted.before (first : String) (a b : Counted) : Bool :=
  if a.day ≠ b.day then a.day < b.day
  else if a.eob = first ∨ b.eob = first then a.eob = first && b.eob ≠ first
  else lettersBefore a.eob.toList b.eob.toList

def Counted.insert (first : String) (x : Counted) : List Counted → List Counted
  | [] => [x]
  | y :: ys => if x.before first y then x :: y :: ys else y :: x.insert first ys

/-- What each claim costs above the room that the claims before it left. -/
def overRoom (room : Int) : List (String × Int) → List (String × Int)
  | [] => []
  | (doc, now) :: rest => (doc, now - min now room) :: overRoom (room - min now room) rest

/-- V17. All claims together cost the patient more than what was left of the plan's yearly limit. The counter on a plan statement
holds what came before that claim, so the claim of the first counter and every claim processed later share the room that was left.
45 CFR 149.110(b)(3)(v), 149.120(c)(5). -/
def yearlyLimit : Step := fun f o st => do
  let counter := "counted_toward_the_yearly_limit_before_this_claim"
  let counters ← (f.having counter).mapM fun e => do return (e, ← f.date (at_ e "date_processed"))
  let c :: cs := counters | return st
  if o.blocks ⟨.V17, "", 0⟩ .notOwed then return st
  let (first, start) := cs.foldl (fun a b => if b.2 < a.2 then b else a) c
  let claims ← st.statements f
  unless (claims.map (·.1)).contains first do fail "the counter names no bill"
  for e in (f.having "date_processed").filter fun e => !(claims.map (·.1)).contains e do
    if start ≤ (← f.date (at_ e "date_processed")) then fail "a plan statement after the counter names no bill"
  let known ← claims.mapM fun (e, d) => do
    let b ← st.bill d
    let some now ← counted f e d (·.left) b | return []
    let some printed ← counted f e d (·.printed) b | return []
    return [({ eob := e, doc := d, day := ← f.date (at_ e "date_processed"), printed, now } : Counted)]
  let known := known.flatten
  let after := known.filter fun x => x.eob = first ∨ start < x.day
  let sameDay := known.filter fun x => x.eob ≠ first ∧ x.day = start
  let earlier := known.filter fun x => x.eob ≠ first ∧ x.day < start
  let unlinked := st.bills.filter fun b => !(claims.map (·.2)).contains b.doc
  let unclear := (unlinked.map (·.left)).sum + (sameDay.map (·.now)).sum
  let room := excess (← f.money (at_ "plan_summary" "in_network_yearly_limit_on_your_costs")) (← f.money (at_ first counter))
  let over := (after.map (·.now)).sum - room
  if unclear ≠ 0 ∧ 0 < over + unclear then fail "a bill without its own place in the order of claims could change the answer"
  if over ≤ 0 then return st
  if o.skip.isEmpty && earlier.any fun x => x.now < x.printed then fail "the counter may hold dollars that are not owed"
  let sorted := after.foldl (fun xs x => x.insert first xs) []
  return st.pool o .V17 (overRoom room (sorted.map fun x => (x.doc, x.now)))

/-- The highest percent of the guideline in an income tier: "Up to 250% of the guideline", "Above 250% and up to 300% of the
guideline", or no top for "Above 300% of the guideline". -/
def tierTop (s : String) : Read (Option Int) := do
  let ending := "% of the guideline".toList
  let strip (pre : String) (cs : List Char) : Option (List Char) :=
    if pre.toList.isPrefixOf cs then some (cs.drop pre.toList.length) else none
  let number (cs : List Char) : Int × List Char :=
    (cs.takeWhile Char.isDigit |>.foldl (fun n c => 10 * n + (c.toNat - 48)) 0, cs.dropWhile Char.isDigit)
  let startsWithDigit (cs : List Char) : Bool := (cs.head?.map Char.isDigit).getD false
  let top (cs : List Char) : Read (Option Int) :=
    if startsWithDigit cs && (number cs).2 = ending then .ok (some (number cs).1) else fail "unknown income tier"
  match strip "Up to " s.toList, strip "Above " s.toList with
  | some rest, _ => top rest
  | none, some rest =>
    unless startsWithDigit rest do fail "unknown income tier"
    if (number rest).2 = ending then return none
    match strip "% and up to " (number rest).2 with
    | some more => top more
    | none => fail "unknown income tier"
  | none, none => fail "unknown income tier"

/-- The discount of the first tier that the income fits. -/
def discountFor (f : Facts) (income line : Int) : List Nat → Read Int
  | [] => fail "no income tier fits"
  | n :: rest => do
    let fits := match ← tierTop (← f.text ⟨"aid_policy", "tiers", n, "household_income"⟩) with
      | none => true
      | some top => decide (income * 100 ≤ line * top)
    if fits then f.percent ⟨"aid_policy", "tiers", n, "discount_on_your_balance"⟩ else discountFor f income line rest

/-- V24. A complete application by day 240 after the first bill, and the bill is above what the hospital's own printed policy
allows. The policy binds any hospital that prints it. At a 501(c)(3) hospital the law says the same: 26 CFR 1.501(r)-1(b)(3), 1.501(r)-5(a)(1). Guidelines: Federal Register 2026-00755. -/
def charityCare : Step := fun f o st =>
  (f.having "application_complete").foldlM (init := st) fun st a => do
    let d ← st.account f (at_ a "account")
    unless ← f.yesNo (at_ a "application_complete") do return st
    if Sources.applicationDays < (← f.date (at_ a "application_date")) - (← f.date (at_ d "first_bill_date")) then return st
    unless f.starts d "insurance" "None" do fail "only self-pay bills are covered"
    let some region := regions.lookup (← f.text (at_ a "where_the_household_lives")) | fail "unknown region"
    let line ← Reference.povertyGuideline (← f.count (at_ a "people_in_household")) region
    let income ← f.money (at_ a "household_income_for_the_last_12_months")
    let off ← discountFor f income line (f.rows "aid_policy" "tiers")
    let gross ← (st.view f).money (at_ d "total_charges")
    let policy := gross - share gross off
    let agb ← f.optional (at_ "aid_policy" "amounts_generally_billed_percentage") Facts.percent
    st.cap o .V24 d (match agb with
      | some pct => if off = 0 then policy else min policy (share gross pct)
      | none => policy)

end FairBill
