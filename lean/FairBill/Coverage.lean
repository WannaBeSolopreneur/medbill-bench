import FairBill.Cases
import FairBill.SourceData
/-!
# The rules use the same numbers and words as the Python rules, and the public set is complete
-/
namespace FairBill

/-- The holiday rules here and in `holidays.py` give the same days for 2026 and 2027. -/
theorem holidays_match_sources :
    (federalHolidays 2026 ++ federalHolidays 2027) = SourceData.holidays.map dayNumber := by decide +kernel

theorem all_rules_listed (r : RuleId) : r ∈ RuleId.all := by cases r <;> decide

/-- Every rule runs exactly once. -/
theorem order_has_every_rule : (order.map (·.1)).isPerm RuleId.all = true := by decide +kernel

/-- The rules run in the order of `rules.py`. -/
theorem order_matches_python : order.map (·.1.name) = SourceData.ruleOrder := by decide +kernel

theorem numbers_match_sources : Sources.table = SourceData.numbers ∧ Sources.screeningCodes = SourceData.screeningCodes
    ∧ Sources.onePerEpisode = SourceData.onePerEpisode
    ∧ (Sources.nonprofitOwnership, Sources.taxExempt, Sources.pilotNonprofit) = SourceData.ownership := by decide +kernel

theorem words_match_python : distinctMods.isPerm SourceData.distinctWords ∧ anatomicMods.isPerm SourceData.anatomicWords
    ∧ otherBypassMods.isPerm SourceData.otherBypassWords ∧ repeatMods.isPerm SourceData.repeatWords
    ∧ visitCodes.isPerm SourceData.visitWords ∧ recoveryReasons.isPerm SourceData.recoveryWords
    ∧ otherReasons.isPerm SourceData.otherWords := by decide +kernel

theorem places_match_python : facilityPlaces.isPerm SourceData.facilityPlaces ∧ officePlaces.isPerm SourceData.officePlaces
    ∧ namedPlaces.isPerm SourceData.namedPlaces ∧ regions.isPerm SourceData.regions := by decide +kernel

/-- V08 and V24 use the same guideline for a household of three. -/
theorem guideline_for_three : Reference.povertyGuideline 3 "48_states_dc" = .ok Sources.povertyGuidelineThree := by decide +kernel

/-- Every rule is broken in at least one public case. -/
theorem every_rule_has_a_case : ∀ r ∈ RuleId.all, (Cases.cases.any fun e => e.key.rules.contains r) = true := by decide +kernel

end FairBill
