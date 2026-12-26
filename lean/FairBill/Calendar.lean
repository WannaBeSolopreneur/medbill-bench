/-!
# Calendar arithmetic on day numbers

Day 1 is Monday 0001-01-01 in the proleptic Gregorian calendar, the numbering of Python's `date.toordinal`.
-/
namespace FairBill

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

/-- Monday to Friday. Day 1 is a Monday, so remainders 6 and 0 are Saturday and Sunday. -/
def isWeekday (n : Int) : Bool := decide (1 ≤ n % 7 ∧ n % 7 ≤ 5)

/-- The nth given weekday of a month, as a day number. `weekday` is the remainder mod 7, Monday 1. -/
def nthWeekday (year month weekday nth : Int) : Int :=
  let first := dayNumber ⟨year, month, 1⟩
  first + (weekday - first) % 7 + 7 * (nth - 1)

/-- The last Monday of May. -/
def memorialDay (year : Int) : Int :=
  let last := dayNumber ⟨year, 5, 31⟩
  last - (last - 1) % 7

/-- A Saturday holiday is taken on the Friday before, 5 U.S.C. 6103(b)(1). A Sunday holiday is taken on Monday,
Executive Order 11582, section 3. -/
def observed (n : Int) : Int := if n % 7 = 6 then n - 1 else if n % 7 = 0 then n + 1 else n

/-- The days taken for the eleven federal holidays of a year, 5 U.S.C. 6103(a), in calendar order. -/
def federalHolidays (year : Int) : List Int :=
  [dayNumber ⟨year, 1, 1⟩, nthWeekday year 1 1 3, nthWeekday year 2 1 3, memorialDay year, dayNumber ⟨year, 6, 19⟩,
    dayNumber ⟨year, 7, 4⟩, nthWeekday year 9 1 1, nthWeekday year 10 1 2, dayNumber ⟨year, 11, 11⟩,
    nthWeekday year 11 4 4, dayNumber ⟨year, 12, 25⟩].map observed

/-- A weekday that is not a federal holiday. January 1 of the next year can be taken on December 31. -/
def isBusinessDay (n : Int) : Bool :=
  let year := (civil n).year
  isWeekday n && !(federalHolidays year).contains n && !(federalHolidays (year + 1)).contains n

/-- Business days from day `a` up to, but not including, day `b`. -/
def businessDays (a b : Int) : Nat := ((List.range (b - a).toNat).filter fun (i : Nat) => isBusinessDay (a + i)).length

/-- Age in whole years on day `seen`: one less than the year difference until the birthday is reached. -/
def ageOn (born seen : Int) : Int :=
  let b := civil born
  let s := civil seen
  if s.month < b.month ∨ (s.month = b.month ∧ s.day < b.day) then s.year - b.year - 1 else s.year - b.year

end FairBill
