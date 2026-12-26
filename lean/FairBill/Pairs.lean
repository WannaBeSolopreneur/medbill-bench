import FairBill.Cases
/-!
# What the Lean kernel checks

`runAll` applies all ten rules to the facts of a case. The answer key appears only on the right-hand side.
These theorems check the key's arithmetic and rule logic for the exported facts. They do not check that the facts
were read correctly from the documents, or that the reading of the law is right.
-/
namespace FairBill
open Cases

/-! ## The ten pairs

For each pair: `error` the pair's own rule returns the key's amount and kind and the other nine return nothing;
`clean` all ten return nothing; `names` the twins have the same facts; `differ` the facts that differ are exactly the
declared ones; `corrected` and `broken` swapping only the deciding facts removes and creates the finding. -/

theorem V01_error : runAll V01.error = only .V01 ⟨272000, .notOwed⟩ ∧ expected V01.errorKey = only .V01 ⟨272000, .notOwed⟩ := by
  decide +kernel
theorem V01_clean : runAll V01.clean = allClear ∧ expected V01.cleanKey = allClear := by decide +kernel
theorem V01_names : V01.error.keys = V01.clean.keys := by decide +kernel
theorem V01_differ : (differing V01.error V01.clean).isPerm (V01.deciding ++ V01.follow) = true := by decide +kernel
theorem V01_corrected : runAll V01.corrected = allClear := by decide +kernel
theorem V01_broken : runAll V01.broken = runAll V01.error := by decide +kernel

theorem V02_error : runAll V02.error = only .V02 ⟨450000, .canDispute⟩ ∧ expected V02.errorKey = only .V02 ⟨450000, .canDispute⟩ := by
  decide +kernel
theorem V02_clean : runAll V02.clean = allClear ∧ expected V02.cleanKey = allClear := by decide +kernel
theorem V02_names : V02.error.keys = V02.clean.keys := by decide +kernel
theorem V02_differ : (differing V02.error V02.clean).isPerm (V02.deciding ++ V02.follow) = true := by decide +kernel
theorem V02_corrected : runAll V02.corrected = allClear := by decide +kernel
theorem V02_broken : runAll V02.broken = runAll V02.error := by decide +kernel

theorem V03_error : runAll V03.error = only .V03 ⟨360000, .notOwed⟩ ∧ expected V03.errorKey = only .V03 ⟨360000, .notOwed⟩ := by
  decide +kernel
theorem V03_clean : runAll V03.clean = allClear ∧ expected V03.cleanKey = allClear := by decide +kernel
theorem V03_names : V03.error.keys = V03.clean.keys := by decide +kernel
theorem V03_differ : (differing V03.error V03.clean).isPerm (V03.deciding ++ V03.follow) = true := by decide +kernel
theorem V03_corrected : runAll V03.corrected = allClear := by decide +kernel
theorem V03_broken : runAll V03.broken = runAll V03.error := by decide +kernel

theorem V04_error : runAll V04.error = only .V04 ⟨0, .noAmount⟩ ∧ expected V04.errorKey = only .V04 ⟨0, .noAmount⟩ := by
  decide +kernel
theorem V04_clean : runAll V04.clean = allClear ∧ expected V04.cleanKey = allClear := by decide +kernel
theorem V04_names : V04.error.keys = V04.clean.keys := by decide +kernel
theorem V04_differ : (differing V04.error V04.clean).isPerm (V04.deciding ++ V04.follow) = true := by decide +kernel
theorem V04_corrected : runAll V04.corrected = allClear := by decide +kernel
theorem V04_broken : runAll V04.broken = runAll V04.error := by decide +kernel

theorem V05_error : runAll V05.error = only .V05 ⟨212000, .notOwed⟩ ∧ expected V05.errorKey = only .V05 ⟨212000, .notOwed⟩ := by
  decide +kernel
theorem V05_clean : runAll V05.clean = allClear ∧ expected V05.cleanKey = allClear := by decide +kernel
theorem V05_names : V05.error.keys = V05.clean.keys := by decide +kernel
theorem V05_differ : (differing V05.error V05.clean).isPerm (V05.deciding ++ V05.follow) = true := by decide +kernel
theorem V05_corrected : runAll V05.corrected = allClear := by decide +kernel
theorem V05_broken : runAll V05.broken = runAll V05.error := by decide +kernel

theorem V06_error : runAll V06.error = only .V06 ⟨175000, .refundDue⟩ ∧ expected V06.errorKey = only .V06 ⟨175000, .refundDue⟩ := by
  decide +kernel
theorem V06_clean : runAll V06.clean = allClear ∧ expected V06.cleanKey = allClear := by decide +kernel
theorem V06_names : V06.error.keys = V06.clean.keys := by decide +kernel
theorem V06_differ : (differing V06.error V06.clean).isPerm (V06.deciding ++ V06.follow) = true := by decide +kernel
theorem V06_corrected : runAll V06.corrected = allClear := by decide +kernel
theorem V06_broken : runAll V06.broken = runAll V06.error := by decide +kernel

theorem V07_error : runAll V07.error = only .V07 ⟨3600000, .notOwed⟩ ∧ expected V07.errorKey = only .V07 ⟨3600000, .notOwed⟩ := by
  decide +kernel
theorem V07_clean : runAll V07.clean = allClear ∧ expected V07.cleanKey = allClear := by decide +kernel
theorem V07_names : V07.error.keys = V07.clean.keys := by decide +kernel
theorem V07_differ : (differing V07.error V07.clean).isPerm (V07.deciding ++ V07.follow) = true := by decide +kernel
theorem V07_corrected : runAll V07.corrected = allClear := by decide +kernel
theorem V07_broken : runAll V07.broken = runAll V07.error := by decide +kernel

theorem V08_error : runAll V08.error = only .V08 ⟨600000, .notOwed⟩ ∧ expected V08.errorKey = only .V08 ⟨600000, .notOwed⟩ := by
  decide +kernel
theorem V08_clean : runAll V08.clean = allClear ∧ expected V08.cleanKey = allClear := by decide +kernel
theorem V08_names : V08.error.keys = V08.clean.keys := by decide +kernel
theorem V08_differ : (differing V08.error V08.clean).isPerm (V08.deciding ++ V08.follow) = true := by decide +kernel
theorem V08_corrected : runAll V08.corrected = allClear := by decide +kernel
theorem V08_broken : runAll V08.broken = runAll V08.error := by decide +kernel

theorem V09_error : runAll V09.error = only .V09 ⟨320380, .notOwed⟩ ∧ expected V09.errorKey = only .V09 ⟨320380, .notOwed⟩ := by
  decide +kernel
theorem V09_clean : runAll V09.clean = allClear ∧ expected V09.cleanKey = allClear := by decide +kernel
theorem V09_names : V09.error.keys = V09.clean.keys := by decide +kernel
theorem V09_differ : (differing V09.error V09.clean).isPerm (V09.deciding ++ V09.follow) = true := by decide +kernel
theorem V09_corrected : runAll V09.corrected = allClear := by decide +kernel
theorem V09_broken : runAll V09.broken = runAll V09.error := by decide +kernel

theorem V10_error : runAll V10.error = only .V10 ⟨71290, .notOwed⟩ ∧ expected V10.errorKey = only .V10 ⟨71290, .notOwed⟩ := by
  decide +kernel
theorem V10_clean : runAll V10.clean = allClear ∧ expected V10.cleanKey = allClear := by decide +kernel
theorem V10_names : V10.error.keys = V10.clean.keys := by decide +kernel
theorem V10_differ : (differing V10.error V10.clean).isPerm (V10.deciding ++ V10.follow) = true := by decide +kernel
theorem V10_corrected : runAll V10.corrected = allClear := by decide +kernel
theorem V10_broken : runAll V10.broken = runAll V10.error := by decide +kernel

end FairBill
