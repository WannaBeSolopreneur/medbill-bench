/-!
# Rule numbers and their sources

Each value is also recorded, with its source file, in `medbill_bench/v4/sources.py`.
`Coverage.lean` proves that the two lists agree.
-/
namespace FairBill.Sources

/-- 45 CFR 149.620(a)(2)(ii): at least $400 above the estimate, in mills. -/
def disputeThreshold : Int := 400000

/-- 26 CFR 1.501(r)-6(c)(3)(i): days from the first bill before a credit report. -/
def creditWaitDays : Int := 120

/-- 26 CFR 1.501(r)-6(c)(4)(i): days of written notice before a credit report. -/
def creditNoticeDays : Int := 30

/-- USPSTF A and B list (April 2024) and HRSA women's preventive services guidelines. -/
def screeningCodes : List String := ["77067"]
def screeningMinAge : Int := 40
def screeningMaxAge : Int := 74

/-- 45 CFR 149.420(c)(1)(iii)(A): hours of notice before the service. -/
def consentHours : Int := 72

/-- Federal Register document 2026-00755: 2026 poverty guideline for three people, $27,320, in mills. -/
def povertyGuidelineThree : Int := 27320000

/-- CMS NDC to HCPCS crosswalk: J0897 billing units in one package. -/
def unitsPerPackage : List (String × Int) := [("55513-0710-01", 60), ("55513-0730-01", 120)]

/-- CMS October 2026 Part B payment limit for J0897, $29.856 per unit, in mills. -/
def j0897Limit : Int := 29856

/-- CMS October 2026 Part B coinsurance for J0897, 17.885%, in thousandths of one percent. -/
def j0897Coinsurance : Int := 17885

/-- Medicare Claims Processing Manual, chapter 3, section 40.3.B: days before admission. -/
def paymentWindowDays : Int := 3

/-- `hospital_ownership` values flagged nonprofit in the CMS Hospital General Information table. -/
def nonprofitOwnership : List String :=
  ["Voluntary non-profit - Church", "Voluntary non-profit - Other", "Voluntary non-profit - Private"]
def taxExempt : String := "501(c)(3) tax-exempt"
def pilotNonprofit : String := "Nonprofit, tax-exempt"

/-- Every number above by its name in `sources.py`, for the comparison in `Coverage.lean`. -/
def table : List (String × Int) := [
  ("GFE_DISPUTE_MILLS", disputeThreshold), ("CREDIT_WAIT_DAYS", creditWaitDays),
  ("CREDIT_NOTICE_DAYS", creditNoticeDays), ("SCREENING_AGES.min", screeningMinAge),
  ("SCREENING_AGES.max", screeningMaxAge), ("CONSENT_HOURS", consentHours),
  ("FPL_2026_THREE", povertyGuidelineThree), ("J0897_LIMIT_MILLS", j0897Limit),
  ("J0897_COINS", j0897Coinsurance), ("WINDOW_DAYS", paymentWindowDays)]

end FairBill.Sources
