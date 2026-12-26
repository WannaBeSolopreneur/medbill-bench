import FairBill.Cases
/-!
# The exported data is complete and matches its sources
-/
namespace FairBill
open Cases

/-! ## Calendar -/

/-- Every exported day number is the day number of its printed date, and converts back to it. -/
theorem dates_agree : ∀ d ∈ dates, dayNumber d.2 = d.1 ∧ civil d.1 = d.2 := by decide +kernel

theorem times_agree : ∀ t ∈ times, dayNumber t.2.1 * 1440 + t.2.2 = t.1 ∧ 0 ≤ t.2.2 ∧ t.2.2 < 1440 := by decide +kernel

/-- The holiday rules here and in `holidays.py` give the same days for 2026 and 2027. -/
theorem holidays_match_sources : (federalHolidays 2026 ++ federalHolidays 2027) = sourceHolidays.map dayNumber := by decide +kernel

/-! ## Coverage and constants -/

theorem all_rules_listed (r : RuleId) : r ∈ RuleId.all := by cases r <;> decide
theorem one_pair_per_rule : pairs.map (·.rule) = RuleId.all := by decide +kernel
theorem every_case_in_one_pair : (pairs.flatMap fun p => [p.errorId, p.cleanId]).isPerm caseIds = true ∧ caseIds.length = 20 := by
  decide +kernel
theorem fact_names_unique : ∀ p ∈ pairs, p.error.keys.Nodup ∧ p.clean.keys.Nodup := by decide +kernel
theorem keys_name_their_rule : ∀ p ∈ pairs, p.errorKey.map (·.rule) = some p.rule ∧ (p.cleanKey.map (·.rule)) = none := by
  decide +kernel
theorem constants_match_sources : Sources.table = sourceNumbers ∧ Sources.unitsPerPackage = sourcePackages
    ∧ Sources.screeningCodes = sourceScreeningCodes
    ∧ (Sources.nonprofitOwnership, Sources.taxExempt, Sources.pilotNonprofit) = sourceOwnership := by decide +kernel

end FairBill
