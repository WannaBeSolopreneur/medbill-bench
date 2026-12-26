/-!
# Calendar arithmetic on day numbers

Day 1 is Monday 0001-01-01 in the proleptic Gregorian calendar, the numbering of Python's `date.toordinal`.
-/
namespace FairBill

/-- Weekdays after day `a`, up to and including day `b`. Day 1 is a Monday, so remainders 6 and 0 are
Saturday and Sunday. Public holidays are not considered. -/
def businessDays (a b : Int) : Nat :=
  ((List.range (b - a).toNat).filter fun (i : Nat) => decide (1 ≤ (a + 1 + i) % 7 ∧ (a + 1 + i) % 7 ≤ 5)).length

structure Civil where
  year : Int
  month : Int
  day : Int
  deriving DecidableEq

/-- Day number of a calendar date. The year is counted from 1 March, so a leap day is the last day of its year. -/
def dayNumber (c : Civil) : Int :=
  let y := if c.month ≤ 2 then c.year - 1 else c.year
  let m := if c.month ≤ 2 then c.month + 9 else c.month - 3
  365 * y + y / 4 - y / 100 + y / 400 + (153 * m + 2) / 5 + c.day - 306

/-- Calendar date of a day number. -/
def civil (n : Int) : Civil :=
  let z := n + 305
  let era := z / 146097
  let doe := z % 146097
  let yoe := (doe - doe / 1460 + doe / 36524 - doe / 146096) / 365
  let doy := doe - (365 * yoe + yoe / 4 - yoe / 100)
  let mp := (5 * doy + 2) / 153
  let m := if mp < 10 then mp + 3 else mp - 9
  ⟨yoe + era * 400 + (if m ≤ 2 then 1 else 0), m, doy - (153 * mp + 2) / 5 + 1⟩

/-- Age in whole years on day `seen`: one less than the year difference until the birthday is reached. -/
def ageOn (born seen : Int) : Int :=
  let b := civil born
  let s := civil seen
  if s.month < b.month ∨ (s.month = b.month ∧ s.day < b.day) then s.year - b.year - 1 else s.year - b.year

end FairBill
