import FairBill.Basic
import FairBill.Calendar
import FairBill.Sources
import FairBill.Reference
import FairBill.Ledger
/-!
# Rules V01 to V10

Written from the cited rules, not generated from `rules.py`. Each rule reads only the facts of one case and
returns a finding, no finding, or the reason it could not be evaluated. No rule sees the answer key.
`Settle.lean` runs them on the ledger, together with V11 to V24 from `Claims.lean`.
-/
namespace FairBill

/-- A nonprofit hospital that 26 CFR 1.501(r) covers: a nonprofit ownership value of the CMS hospital table together with a
stated 501(c)(3) status, or the pilot's one phrase for both. 26 CFR 1.501(r)-1(b)(18). -/
def covered501r (f : Facts) (bill : String) : Read Bool := do
  let owner ← f.text (at_ bill "hospital_ownership")
  return owner = Sources.pilotNonprofit
    || (Sources.nonprofitOwnership.contains owner && f.says bill "tax_status" Sources.taxExempt)

/-- The admitting hospital, or an entity it wholly owns or operates, gave the outpatient service. Certification
numbers decide when both bills print one. Otherwise the facility names on the two Medicare notices do. -/
def sameHospital (f : Facts) : Read Bool := do
  if f.get? (at_ "hospital_bill" "wholly_owned_or_operated_by_the_admitting_hospital") = some (.yesNo true) then return true
  match f.get? (at_ "hospital_bill" "cms_certification_number"), f.get? (at_ "hospital_bill_2" "cms_certification_number") with
  | some a, some b => return decide (a = b)
  | _, _ => return decide ((← f.text (at_ "medicare_notice" "facility")) = (← f.text (at_ "medicare_notice_2" "facility")))

/-- V01. Emergency cost sharing paid out of network counts toward the in-network deductible.
45 CFR 149.110(b)(3)(v). -/
def deductibleCredit (f : Facts) : Read (Option Finding) := do
  unless f.says "insurer_eob" "type_of_care" "Emergency" && f.says "insurer_eob" "network_status" "Out of network"
      && f.says "insurer_eob_2" "network_status" "In network" do return none
  let emergencyDay ← f.date (at_ "insurer_eob" "date_processed")
  let laterDay ← f.date (at_ "insurer_eob_2" "date_processed")
  if laterDay ≤ emergencyDay then return none
  let deductible ← f.money (at_ "plan_summary" "in_network_deductible")
  let pct ← f.percent (at_ "plan_summary" "your_coinsurance_after_the_deductible")
  let emergencyShare ← f.money (at_ "insurer_eob" "your_share")
  let credited ← f.money (at_ "insurer_eob_2" "deductible_met_before_this_claim")
  let allowed ← f.money ⟨"insurer_eob_2", "claim", 1, "allowed"⟩
  let shareWith (met : Int) : Int :=
    let ded := min allowed (excess deductible met)
    ded + share (allowed - ded) pct
  if min deductible emergencyShare ≤ credited then return none
  return owedBack (shareWith credited - shareWith (min deductible emergencyShare)) .notOwed

/-- V02. A self-pay bill at least $400 above the provider's good faith estimate can be disputed. A replacement
provider is held to the original estimate unless it gave its own at least 1 business day ahead.
Business days leave out weekends and federal holidays. Gives each bill over its estimate, with the overrun.
45 CFR 149.620(a)(2)(ii), 149.620(b)(2), 149.610(b)(1)(vii) and (b)(2), 5 U.S.C. 6103. -/
def estimateOverruns (f : Facts) : Read (List (String × Int)) := do
  unless f.has "good_faith_estimate" "total_expected_charges" do return []
  let newDay := "good_faith_estimate_from_the_new_group_date_given"
  let newCharge := "good_faith_estimate_from_the_new_group_expected_charge"
  let expected (bill : String) : Read Int := do
    let role ← f.text (at_ bill "care_team_role")
    let biller ← f.text (at_ bill "billed_by")
    let line (n : Nat) (col : String) : Key := ⟨"good_faith_estimate", "estimate", n, col⟩
    let some n := (f.rows "good_faith_estimate" "estimate").find?
        fun n => decide (f.get? (line n "care_team_role") = some (.text role))
      | throw (.outOfScope "a bill has no line in the estimate")
    let original ← f.money (line n "expected_charge")
    if biller = (← f.text (line n "provider")) then return original
    if biller ≠ (← f.text (at_ "anesthesia_notice" "new_anesthesia_group")) then return original
    if f.says "anesthesia_notice" newDay "None" then return original
    let given ← f.date (at_ "anesthesia_notice" newDay)
    if businessDays given (← f.date (at_ bill "date_of_service")) < 1 then return original
    f.money (at_ "anesthesia_notice" newCharge)
  let overs ← ["hospital_bill", "surgeon_bill", "anesthesia_bill"].mapM fun bill => do
    let over := (← f.money (at_ bill "total_charges")) - (← expected bill)
    return if Sources.disputeThreshold ≤ over then [(bill, over)] else []
  return overs.flatten

/-- V03. A patient approved for charity care at a nonprofit hospital owes at most the amounts generally billed,
measured on the patient's own share. 26 CFR 1.501(r)-5(b)(2). -/
def charityCap (f : Facts) : Read (Option Finding) := do
  unless f.has "assistance_policy" "amounts_generally_billed_percentage"
      && f.says "assistance_letter" "decision" "Approved" do return none
  unless startsWith (← f.text (at_ "hospital_bill" "hospital_ownership")) "Nonprofit" do return none
  let pct ← f.percent (at_ "assistance_policy" "amounts_generally_billed_percentage")
  let cap := share (← f.money (at_ "hospital_bill" "total_charges")) pct
  return owedBack (excess (← f.money (at_ "hospital_bill" "your_balance")) cap) .notOwed

/-- V04. No credit report until 120 days after the first bill of every reported account, the newest included,
and 30 days after a written notice that names it. Binds only hospitals that section 501(r) covers. 26 CFR 1.501(r)-6(b)(1)(ii), (c)(3)(i), (c)(4)(i), (c)(4)(ii). -/
def earlyCreditReport (f : Facts) : Read (Option Finding) := do
  unless f.has "credit_report_letter" "date_reported" do return none
  unless (← covered501r f "hospital_bill") && (← covered501r f "hospital_bill_2") do return none
  let reportDay ← f.date (at_ "credit_report_letter" "date_reported")
  let noticeDay ← f.date (at_ "collection_notice" "notice_date")
  let included (doc : String) : Read (List String) := do
    let names ← (f.rows doc "accounts").mapM fun n => do
      let account ← f.text ⟨doc, "accounts", n, "account"⟩
      return if ← f.yesNo ⟨doc, "accounts", n, "included"⟩ then [account] else []
    return names.flatten
  let firstBill (account : String) : Read Int := do
    if account = (← f.text (at_ "hospital_bill" "account")) then return ← f.date (at_ "hospital_bill" "first_bill_date")
    if account = (← f.text (at_ "hospital_bill_2" "account")) then return ← f.date (at_ "hospital_bill_2" "first_bill_date")
    throw (.outOfScope "a reported account has no bill")
  let reported ← included "credit_report_letter"
  let noticed ← included "collection_notice"
  if reported.isEmpty then throw (.outOfScope "a credit report with no accounts")
  let allowed ← reported.mapM fun a => do
    return decide ((← firstBill a) + Sources.creditWaitDays ≤ reportDay) && decide (a ∈ noticed)
  if allowed.all id && noticeDay + Sources.creditNoticeDays ≤ reportDay then return none
  return some ⟨0, .noAmount⟩

/-- V05. A routine in-network screening breast X-ray, ages 40 to 74 and at least a year after the last one, has no
cost sharing in a plan that is not grandfathered. Out of network counts only when the network has no provider.
45 CFR 147.130(a)(1), (a)(3)(i)-(ii). -/
def preventiveCare (f : Facts) : Read (Option Finding) := do
  unless f.has "imaging_bill" "date_of_care" do return none
  unless Sources.screeningCodes.contains (← f.text ⟨"imaging_bill", "items", 1, "code"⟩) do return none
  if ← f.yesNo (at_ "plan_summary" "grandfathered_plan") then return none
  let seen ← f.date (at_ "imaging_bill" "date_of_care")
  let age := ageOn (← f.date (at_ "imaging_bill" "date_of_birth")) seen
  let last ← f.date (at_ "imaging_order" "last_screening")
  let routine := f.says "imaging_order" "reason" "Routine screening" && f.says "imaging_order" "symptoms" "None"
  let nearby ← f.count (at_ "plan_summary" "in_network_locations_within_15_miles")
  let covered := f.says "insurer_eob" "network_status" "In network" || nearby = 0
  let ofAge := Sources.screeningMinAge ≤ age && age ≤ Sources.screeningMaxAge
  unless routine && covered && ofAge && last + 365 ≤ seen do return none
  return owedBack (← f.money (at_ "insurer_eob" "your_share")) .notOwed

/-- V06. What the patient paid above the corrected share, less refunds already posted, is due back.
Paper trail in the case, no outside rate. -/
def missingRefund (f : Facts) : Read (Option Finding) := do
  unless f.has "account_ledger" "amount_due_from_patient" do return none
  let refunds ← (f.rows "account_ledger" "ledger").mapM fun n => do
    if startsWith (← f.text ⟨"account_ledger", "ledger", n, "entry"⟩) "Refund to patient"
      then f.money ⟨"account_ledger", "ledger", n, "amount"⟩ else return 0
  let paid ← f.money (at_ "payment_receipt" "amount_paid")
  return owedBack (paid - (← f.money (at_ "insurer_eob_2" "your_share")) - refunds.sum) .refundDue

/-- Did the patient receive the surprise billing notice at least 72 hours before surgery, and sign it after receiving it and
before surgery? 45 CFR 149.420(c)(1)(iii)(A), (e)(3). -/
def validConsent (f : Facts) : Read Bool := do
  let surgery ← f.time (at_ "consent_form" "date_and_time_of_surgery")
  let received ← f.time (at_ "consent_form" "notice_received_by_patient")
  let signed ← f.time (at_ "consent_form" "signed_by_patient")
  let booked ← f.date (at_ "consent_form" "appointment_made_on")
  if surgery / 1440 - booked < Sources.consentHours / 24 then
    throw (.outOfScope "booked within 72 hours, where a different notice rule applies")
  return received + Sources.consentHours * 60 ≤ surgery && received ≤ signed && signed < surgery

/-- V07. An out-of-network surgeon may bill above the in-network share only with valid consent. 45 CFR 149.420(c) and (e). -/
def consentTiming (f : Facts) : Read (Option Finding) := do
  unless f.has "consent_form" "notice_received_by_patient" do return none
  if ← validConsent f then return none
  let balance ← f.money (at_ "surgeon_bill" "your_balance")
  return owedBack (balance - (← f.money (at_ "insurer_eob" "your_in_network_share"))) .notOwed

/-- V08. The hospital's own policy sets the discount by household income against the poverty guideline.
The rule first checks that the printed tiers are the 250% and 300% tiers it knows.
Guideline: Federal Register document 2026-00755. -/
def charityTier (f : Facts) : Read (Option Finding) := do
  unless f.has "assistance_application" "household_income_for_the_last_12_months" do return none
  if (← f.count (at_ "assistance_application" "people_in_household")) ≠ 3 then
    throw (.outOfScope "only the guideline for three people is loaded")
  let tier (n : Nat) (col : String) : Key := ⟨"assistance_policy", "tiers", n, col⟩
  let printed := (f.rows "assistance_policy" "tiers").map fun n => f.get? (tier n "household_income")
  if printed ≠ [some (.text "Up to 250% of the guideline"), some (.text "Above 250% and up to 300% of the guideline"),
      some (.text "Above 300% of the guideline")] then
    throw (.outOfScope "unknown income tiers")
  let income ← f.money (at_ "assistance_application" "household_income_for_the_last_12_months")
  let upTo (pct : Int) : Bool := income * 100 ≤ Sources.povertyGuidelineThree * pct
  let row := if upTo 250 then 1 else if upTo 300 then 2 else 3
  let gross ← f.money (at_ "hospital_bill" "total_charges")
  let owed := gross - share gross (← f.percent (tier row "discount_on_your_balance"))
  return owedBack (excess (← f.money (at_ "hospital_bill" "your_balance")) owed) .notOwed

/-- V09. The drug on the first line of the doctor's bill, and the billing units in the packages used. -/
def drugUnitsGiven (f : Facts) : Read (Reference.Drug × Int) := do
  let some code := (splitDash (← f.text ⟨"doctor_bill", "items", 1, "code"⟩)).head? | fail "no drug code"
  let some drug := Reference.drugs.lookup code | fail "no payment limit for this drug"
  let given ← (f.rows "drug_log" "drugs").mapM fun n => do
    let some units := drug.packages.lookup (← f.text ⟨"drug_log", "drugs", n, "ndc_on_package"⟩) | fail "unknown package"
    return units * (← f.count ⟨"drug_log", "drugs", n, "packages_used"⟩)
  return (drug, given.sum)

/-- V09. Units billed beyond the units in the packages used are not owed: the extra units at the Medicare payment
limit, times the coinsurance. CMS October 2026 Part B payment limits and NDC crosswalk. -/
def drugUnits (f : Facts) : Read (Option Finding) := do
  unless (f.get? ⟨"drug_log", "drugs", 1, "ndc_on_package"⟩).isSome do return none
  let (drug, given) ← drugUnitsGiven f
  let extra := excess (← f.count ⟨"doctor_bill", "items", 1, "units"⟩) given
  return owedBack (share (extra * drug.limit) drug.coinsurance) .notOwed

/-- V10. Outpatient tests in the 3 days before an admission belong to the inpatient stay when the admitting hospital, or
an entity it wholly owns or operates, gave them.
Medicare Claims Processing Manual, chapter 3, section 40.3.B. -/
def paymentWindow (f : Facts) : Read (Option Finding) := do
  unless f.has "hospital_bill_2" "admission_date"
      && f.says "hospital_bill_2" "hospital_type" "Acute care, inpatient payment system" do return none
  unless ← sameHospital f do return none
  let admitted ← f.date (at_ "hospital_bill_2" "admission_date")
  let tested ← f.date ⟨"hospital_bill", "items", 1, "date"⟩
  unless tested ≤ admitted && admitted ≤ tested + Sources.paymentWindowDays do return none
  let deductible ← f.text (at_ "medicare_notice_2" "part_a_deductible_for_this_benefit_period")
  unless (← f.yesNo (at_ "medicare_notice_2" "claim_approved")) && startsWith deductible "Met" do return none
  return owedBack (← f.money (at_ "hospital_bill" "your_balance")) .notOwed

end FairBill
