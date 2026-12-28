import FairBill.Twins
/-!
# Proofs for all amounts, all dates and all cases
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

/-! ## The ledger, for all bills -/

theorem sum_minus_absent (doc : String) (m : Int) (bs : List Bill) (h : doc ∉ bs.map (·.doc)) :
    (bs.map (Bill.minus doc m)) = bs := by
  induction bs with
  | nil => rfl
  | cons b bs ih =>
    simp only [List.map_cons, List.mem_cons, not_or] at h ⊢
    rw [ih h.2, Bill.minus, ite_eq_right (Ne.symm h.1)]

/-- Taking an amount off one bill lowers the sum of what is left on all bills by exactly that amount. -/
theorem sum_minus (doc : String) (m : Int) (bs : List Bill) (once : (bs.map (·.doc)).Nodup) (h : doc ∈ bs.map (·.doc)) :
    ((bs.map (Bill.minus doc m)).map (·.left)).sum = (bs.map (·.left)).sum - m := by
  induction bs with
  | nil => simp at h
  | cons b bs ih =>
    simp only [List.map_cons, List.nodup_cons, List.sum_cons, List.mem_cons] at once h ⊢
    by_cases e : b.doc = doc
    · rw [sum_minus_absent doc m bs (e ▸ once.1), Bill.minus, ite_eq_left e]
      show b.left - m + _ = _
      omega
    · rw [ih once.2 (h.resolve_left (Ne.symm e)), Bill.minus, ite_eq_right e]
      omega

theorem total_addTaken (t : Taken) (ts : List Taken) : total (addTaken t ts) = total ts + t.mills := by
  cases ts with
  | nil => simp [addTaken, total]
  | cons u ts =>
    by_cases h : u.place = t.place <;> simp [addTaken, total, h] <;> omega

/-- Whatever a finding takes comes off the bills once: findings plus what is left is the same before and after. -/
theorem take_adds_up (st after : Ledger) (p : Place) (mills : Int) (kind : Kind) (once : st.docs.Nodup)
    (h : st.take p mills kind = .ok after) :
    total after.found + (after.bills.map (·.left)).sum = total st.found + (st.bills.map (·.left)).sum := by
  unfold Ledger.take Ledger.bill at h
  cases e : st.bills.find? (·.doc = p.doc) with
  | none => rw [e] at h; exact nomatch h
  | some b =>
    rw [e] at h
    simp only [bind, Except.bind, pure, Except.pure] at h
    have found := List.find?_some e
    have listed : p.doc ∈ st.bills.map (·.doc) :=
      List.mem_map.mpr ⟨b, List.mem_of_find?_eq_some e, by simpa using found⟩
    split at h
    · cases h; rfl
    · cases h
      simp only [total_addTaken, sum_minus p.doc _ st.bills once listed]
      omega

theorem minus_docs (doc : String) (m : Int) (bs : List Bill) : (bs.map (Bill.minus doc m)).map (·.doc) = bs.map (·.doc) := by
  rw [List.map_map]
  refine List.map_congr_left fun b _ => ?_
  show (Bill.minus doc m b).doc = b.doc
  unfold Bill.minus; split <;> rfl

theorem sum_minusAll (cuts : List (String × Int)) (bs : List Bill) (once : (bs.map (·.doc)).Nodup)
    (listed : ∀ c ∈ cuts, c.1 ∈ bs.map (·.doc)) :
    ((minusAll cuts bs).map (·.left)).sum = (bs.map (·.left)).sum - (cuts.map (·.2)).sum := by
  induction cuts generalizing bs with
  | nil => simp [minusAll]
  | cons c cs ih =>
    have docs := minus_docs c.1 c.2 bs
    have rest := ih (bs.map (Bill.minus c.1 c.2)) (docs ▸ once) fun d h => docs ▸ listed d (List.mem_cons_of_mem _ h)
    have one := sum_minus c.1 c.2 bs once (listed c List.mem_cons_self)
    simp only [minusAll, List.foldl_cons, List.map_cons, List.sum_cons] at rest ⊢
    omega

/-- The shared finding of several bills holds exactly what came off them. -/
theorem pool_adds_up (st : Ledger) (o : Options) (rule : RuleId) (cuts : List (String × Int)) (kind : Kind) (once : st.docs.Nodup)
    (listed : ∀ c ∈ cuts, c.1 ∈ st.docs) :
    total (st.pool o rule cuts kind).found + ((st.pool o rule cuts kind).bills.map (·.left)).sum
      = total st.found + (st.bills.map (·.left)).sum := by
  unfold Ledger.pool
  simp only
  split
  · rfl
  · simp only [total, List.map_cons, List.sum_cons, sum_minusAll cuts st.bills once listed]
    omega

/-- The yearly limit: what is left on the claims after the cuts is never more than the room. -/
theorem overRoom_leaves (claims : List (String × Int)) (room : Int) (h : 0 ≤ room) :
    (claims.map (·.2)).sum - ((overRoom room claims).map (·.2)).sum ≤ room := by
  induction claims generalizing room with
  | nil => simpa [overRoom] using h
  | cons c cs ih =>
    have rest := ih (room - min c.2 room) (by omega)
    simp only [overRoom, List.map_cons, List.sum_cons]
    omega

/-- A case that is proved against a key with no findings has nothing wrong: no rule fires, alone or after the others, and
nothing comes off any bill. -/
theorem Proved.clean {f : Facts} {key : Answer} (h : Proved f key) (none_in_key : key.isClean = true) : NothingWrong f := by
  obtain ⟨s, settled, agrees⟩ := h
  suffices g : s.findings = [] ∧ s.absorbed = [] ∧ s.addsUp = true by
    refine ⟨s, settled, g.1, g.2.1, ?_⟩
    have sums := g.2.2
    simpa [Settlement.addsUp, Settlement.sumOf, g.1] using sums
  cases key with
  | full k =>
    simp only [Settlement.agrees, Bool.and_eq_true] at agrees
    simp only [Answer.isClean, Bool.and_eq_true, List.isEmpty_iff] at none_in_key
    rw [none_in_key.1, none_in_key.2] at agrees
    exact ⟨(List.isPerm_iff.mp agrees.1.1.1.1.1.1).eq_nil, (List.isPerm_iff.mp agrees.1.1.1.1.2).eq_nil, agrees.2⟩
  | pilot k =>
    simp only [Settlement.agrees, Bool.and_eq_true] at agrees
    have empty : k.finding = none := by simpa [Answer.isClean] using none_in_key
    have nothing : s.findings = [] := by simpa [empty] using agrees.1.1.1.1
    exact ⟨nothing, by simpa using agrees.1.1.2, agrees.2⟩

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
