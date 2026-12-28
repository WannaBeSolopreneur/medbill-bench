/-!
# Rule numbers and their sources

Each value is also recorded, with its source file, in `medbill_bench/v4/sources.py`. CMS rates are in `ReferenceData.lean`.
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

/-- Federal Register document 2026-00755: 2026 poverty guideline for three people, $27,320, in mills. V08 reads it here,
V24 reads every household size from `ReferenceData.lean`. -/
def povertyGuidelineThree : Int := 27320000

/-- Medicare Claims Processing Manual, chapter 3, section 40.3.B: days before admission. -/
def paymentWindowDays : Int := 3

/-- Medicare Claims Processing Manual, chapter 12, section 40.1.E: days after major surgery that are in the package. -/
def globalDays : Int := 90

/-- 26 CFR 1.501(r)-1(b)(3): days from the first bill in which an application for charity care counts. -/
def applicationDays : Int := 240

/-- 2026 NCCI Medicare Policy Manual, chapter V, section G.6: blood draws are one unit for a whole visit. -/
def onePerEpisode : List String := ["36415"]

/-- A self-pay price this many times the Medicare rate can be disputed. This benchmark's own line, not a law. -/
def markupTimes : Int := 5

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
  ("FPL_2026_THREE", povertyGuidelineThree), ("WINDOW_DAYS", paymentWindowDays), ("GLOBAL_DAYS", globalDays),
  ("APPLICATION_DAYS", applicationDays), ("MARKUP_TIMES", markupTimes)]

end FairBill.Sources
