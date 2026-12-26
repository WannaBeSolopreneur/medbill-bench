import FairBill.Rules
/-!
# Proofs for all amounts and all dates
-/
namespace FairBill

/-! ## Rounding and limits, for all amounts -/

theorem cents_whole (num den : Int) : cents num den % 10 = 0 := by
  unfold cents; omega

/-- The rounded amount is within half a cent (5 mills) of `num / den`, and a tie goes up. -/
theorem cents_within_half (num den : Int) (h : 0 < den) :
    num - 5 * den < cents num den * den ∧ cents num den * den ≤ num + 5 * den := by
  have lo := Int.emod_nonneg (2 * num + 10 * den) (b := 20 * den) (by omega)
  have hi := Int.emod_lt_of_pos (2 * num + 10 * den) (b := 20 * den) (by omega)
  have eq := Int.mul_ediv_add_emod (2 * num + 10 * den) (20 * den)
  unfold cents
  generalize (2 * num + 10 * den) / (20 * den) = q at eq ⊢
  have l : 20 * den * q = 20 * (den * q) := Int.mul_assoc ..
  have r : q * 10 * den = 10 * (den * q) := by rw [Int.mul_comm q 10, Int.mul_assoc, Int.mul_comm q den]
  omega

/-- An amount that is already a whole number of cents is not changed. -/
theorem cents_exact (k den : Int) (h : 0 < den) : cents (10 * k * den) den = 10 * k := by
  have e : 2 * (10 * k * den) + 10 * den = 10 * den + 20 * den * k := by ac_nf
  unfold cents
  rw [e, Int.add_mul_ediv_left _ _ (by omega), Int.ediv_eq_zero_of_lt (by omega) (by omega)]
  omega

/-- The cap excess is zero exactly when the balance is at or below the cap. -/
theorem excess_eq_zero_iff (balance cap : Int) : excess balance cap = 0 ↔ balance ≤ cap := by
  unfold excess; omega

/-- Above the cap, removing the excess brings the balance down to exactly the cap. -/
theorem excess_restores_cap (balance cap : Int) (h : cap ≤ balance) : balance - excess balance cap = cap := by
  unfold excess; omega

/-- A charge at or below its limit never gives a finding. -/
theorem no_finding_iff (balance cap : Int) (k : Kind) : owedBack (excess balance cap) k = none ↔ balance ≤ cap := by
  unfold owedBack excess; split <;> simp <;> omega

/-! ## Calendar -/

/-- Any seven days in a row hold five weekdays. -/
theorem week_has_five_weekdays (a : Int) : ((List.range 7).filter fun (i : Nat) => isWeekday (a + i)).length = 5 := by
  have h : a % 7 = 0 ∨ a % 7 = 1 ∨ a % 7 = 2 ∨ a % 7 = 3 ∨ a % 7 = 4 ∨ a % 7 = 5 ∨ a % 7 = 6 := by omega
  rcases h with h | h | h | h | h | h | h <;> simp [isWeekday, List.range, List.range.loop, List.filter, Int.add_emod, h]

/-- 2026 has eleven different holidays, all on weekdays, and 250 business days. -/
theorem business_days_2026 : (federalHolidays 2026).Nodup ∧ (federalHolidays 2026).all isWeekday = true
    ∧ (federalHolidays 2026).length = 11 ∧ businessDays (dayNumber ⟨2026, 1, 1⟩) (dayNumber ⟨2027, 1, 1⟩) = 250 := by
  decide +kernel

/-- Columbus Day 2026 is Monday, October 12. An estimate given that day, or the weekend before, comes less than one
business day before care on Tuesday, October 13. One given on Friday, October 9 is in time. -/
theorem columbus_day_2026 : businessDays (dayNumber ⟨2026, 10, 12⟩) (dayNumber ⟨2026, 10, 13⟩) = 0
    ∧ businessDays (dayNumber ⟨2026, 10, 10⟩) (dayNumber ⟨2026, 10, 13⟩) = 0
    ∧ businessDays (dayNumber ⟨2026, 10, 9⟩) (dayNumber ⟨2026, 10, 13⟩) = 1 := by decide +kernel

end FairBill
