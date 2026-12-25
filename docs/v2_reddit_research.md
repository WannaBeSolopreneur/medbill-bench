# MedBill Bench v2: real-world research summary

Compiled 2026-12-24 (America/Chicago). Purpose: ground the v2 trap taxonomy in real patient complaints and real US EOB mechanics.
Reddit pages could not be fetched directly for every thread (some fetches failed). Where a thread is marked "search excerpt", the details come from the search engine's excerpt of that page, not a full read.

## 1. Real patient billing disputes on Reddit

### EOB vs hospital bill (balance billing, CO-45 ignored)
- r/HealthInsurance, "Hospital Trying to Charge Balance After My Insurance Paid The Contracted Rate" (read in full): EOB said the patient owed about $350 (mostly deductible), the in-network hospital billed nearly $3,500 after taking the contracted payment. https://www.reddit.com/r/HealthInsurance/comments/1o89boh/hospital_trying_to_charge_balance_after_my
- r/HealthInsurance, "Processed as In-network but only for 'Allowed Amount'" (search excerpt). https://www.reddit.com/r/HealthInsurance/comments/1nomc3t/processed_as_innetwork_but_only_for_allowed_amount
- r/HealthInsurance, "Received a new EOB and bill nearly three years after service" (search excerpt): reprocessed claim, new EOB, then a new hospital bill. https://www.reddit.com/r/HealthInsurance/comments/1rrckuz/received_a_new_eob_and_bill_nearly_three_years/
- r/CodingandBilling, "Repaired claim resubmissions" (search excerpt). https://www.reddit.com/r/CodingandBilling/comments/1i2b605/repaired_claim_resubmissions/

### Out-of-pocket max and EOB math
- r/HealthInsurance, "OOP max but EOB's show coinsurance due" (read in full): "we have met our OOP max for the year but the EOB's still show co-insurance due." https://www.reddit.com/r/HealthInsurance/comments/1gnl21c/oop_max_but_eobs_show_coinsurance_due/
- r/HealthInsurance, "Coinsurance on Single Bill Exceeds Out of Pocket Maximum" (search excerpt). https://www.reddit.com/r/HealthInsurance/comments/1gw3noa/coinsurance_on_single_bill_exceeds_out_of_pocket/
- r/HealthInsurance, "OOP Max Hit... and then some" (search excerpt). https://www.reddit.com/r/HealthInsurance/comments/1ka1zh2/oop_max_hit_and_then_some/

### ER E&M upcoding (Level 5 for minor visits)
- r/HealthInsurance, "ER for sprained Ankle billed 3k" (search excerpt): about one hour in the ER for a suspected broken ankle. https://www.reddit.com/r/HealthInsurance/comments/1lxk298/er_for_sprained_ankle_billed_3k/
- r/CodingandBilling, "Level 5 ER visit" (from market-map.md): "I basically took 3 allergy pills and that's it... charged $7500 for Level 5 ER visit." https://www.reddit.com/r/CodingandBilling/comments/1cnsx5y/level_5_er_visit
- r/HealthInsurance, "Upcoded at ER insurance cant help. Er refuses to re-code." (from market-map.md). https://www.reddit.com/r/HealthInsurance/comments/1q1ycsx/upcoded_at_er_insurance_cant_help_er_refuses_to
- r/HospitalBills, "ER claims it's a level 5 visit" (from market-map.md). https://www.reddit.com/r/HospitalBills/comments/1kil0jw/er_claims_its_a_level_5_visit/
- r/CodingandBilling, "Any ideas why ER Level 5 possibly billed twice?" (search excerpt). Used for the unit-limit trap on professional 9928x lines. https://www.reddit.com/r/CodingandBilling/comments/1moi4je/any_ideas_why_er_level_5_possibly_billed_twice/
- r/HealthInsurance, "How to dispute a coding error on my sons medical bill?" (search excerpt). https://www.reddit.com/r/HealthInsurance/comments/zymfli/how_to_dispute_a_coding_error_on_my_sons_medical/

### Split billing, facility fees, double billing across bills
- r/MedicalCoding, "Double billing?" (read in full): wrist X-ray billed once as 73100 and again two months later as 73110; billing office said "the second one was for someone to read the X-ray"; patient notes the reader should bill with modifier 26. https://www.reddit.com/r/MedicalCoding/comments/1h2w3u7/double_billing/
- r/HealthInsurance, "Facility fees billed as separate claims triggering separate copayment" (search excerpt): plan charges a separate facility copay when a hospital clinic sends a separate facility claim. https://www.reddit.com/r/HealthInsurance/comments/1lh1sfv/facility_fees_billed_as_separate_claims
- r/HealthInsurance, "Does everyone else have insane facility fees and outpatient hospital provider fees?" (search excerpt). https://www.reddit.com/r/HealthInsurance/comments/1luzarb/does_everyone_else_have_insane_facility_fees_and/

### Duplicate charges and credit or reversal lines
- r/HospitalBills, "Was I double charged?" (read in full): two EKG charges and two 99204 charges for one cardiology visit. https://www.reddit.com/r/HospitalBills/comments/1jqdiwk/was_i_double_charged/
- r/CodingandBilling, "Am I being charged twice for the same thing?" (search excerpt). https://www.reddit.com/r/CodingandBilling/comments/1ppw7cj/am_i_being_charged_twice_for_the_same_thing

### Missing CPT codes and chargemaster jargon
- r/HospitalBills, "No CPT codes on itemized bill" (search excerpt). https://www.reddit.com/r/HospitalBills/comments/1k2yeku/no_cpt_codes_on_itemized_bill/
- r/CodingandBilling, "Not allowed to see CPT codes" (search excerpt). https://www.reddit.com/r/CodingandBilling/comments/1bvzf5m/not_allowed_to_see_cpt_codes/
- r/CodingandBilling, "CPT Code for Every Charge on Statement?" (search excerpt). https://www.reddit.com/r/CodingandBilling/comments/13y0oz9/cpt_code_for_every_charge_on_statement/
- r/HealthInsurance, "Hospital says they dont do itemized bills. Florida" (from market-map.md). https://www.reddit.com/r/HealthInsurance/comments/1hbo7b1/hospital_says_they_dont_do_itemized_bills_florida

### No Surprises Act (OON ancillary providers, consent forms, Good Faith Estimates)
- r/HealthInsurance, "Surprise bill with no way to dispute" (search excerpt): commenter points to the No Surprises Help Desk. https://www.reddit.com/r/HealthInsurance/comments/1hrwaiw/surprise_bill_with_no_way_to_dispute/
- r/HealthInsurance, "Deductible: Anesthesiologist out of network but surgery center in network" (search excerpt). https://www.reddit.com/r/HealthInsurance/comments/1e1q0ma/deductible_anesthesiologist_out_of_network_but/
- r/personalfinance, "How to Handle Surprise Billing for OON Anesthesiologist" (search excerpt). https://www.reddit.com/r/personalfinance/comments/18uita2/how_to_handle_surprise_billing_for_oon
- r/HealthInsurance, "Labor and Delivery paperwork form authorizing out of network specialist" (search excerpt): commenter identifies it as a notice and consent form. https://www.reddit.com/r/HealthInsurance/comments/1ditkgz/labor_and_delivery_paperwork_form_authorizing_out/
- r/HealthInsurance, "Prepay & Sign Rights Away?" (search excerpt). https://www.reddit.com/r/HealthInsurance/comments/1l2yxle/prepay_sign_rights_away/
- r/HospitalBills, "Can a hospital deny an uninsured discount on a bill because the Good Faith Estimate was a 'package' price?" (search excerpt): commenter cites the $400 rule. https://www.reddit.com/r/HospitalBills/comments/1jdxu0e/can_a_hospital_deny_an_uninsured_discount_on_a
- r/science comment on the $400 GFE rule (from market-map.md). https://www.reddit.com/r/science/comments/1n1mekw/the_no_surprises_act_has_reduced_patients/

### Modifier 59 and NCCI bundling
- r/MedicalCoding, "Modifier 51 vs 59?" (search excerpt): example 17110-51-59 with 11103-59 and the explanation that 59 means separate procedures. https://www.reddit.com/r/MedicalCoding/comments/vsvcg2/modifier_51_vs_59
- r/CodingandBilling, "Modifier 59 Use Question" (search excerpt). https://www.reddit.com/r/CodingandBilling/comments/v8ia5d/modifier_59_use_question/

### Nonprofit charity care (IRS 501(r)) and FPL
- r/YouShouldKnow, "hospitals are required to help pay for your medical bills if you make under a certain amount of money (typically 200-300% of the Federal Poverty Level)" (search excerpt). https://www.reddit.com/r/YouShouldKnow/comments/q5byx0/ysk_in_the_us_hospitals_are_required_to_help_pay
- r/personalfinance, "Super high medical bills" (from market-map.md): "FINANCIAL ASSISTANCE COVERED ALL OF IT!!!" https://reddit.com/r/personalfinance/comments/1vlnkkb/super_high_medical_bills/
- r/StLouis, "Tax-exempt BJC gave 40% less financial assistance to patients in 2024" (search excerpt). https://www.reddit.com/r/StLouis/comments/1ugaras/taxexempt_bjc_gave_40_less_financial_assistance/

## 2. Real US EOB structure used in v2
Common fields across major US insurer EOBs, used in every v2 EOB: plan name and type (PPO, HDHP, EPO), member and group ID, claim number, processed date, provider and network status, service date, service code, amount billed, plan discount (contractual adjustment, CARC 45 with group CO), allowed amount, not-covered amount with reason code, deductible (PR-1), copay (PR-3), coinsurance (PR-2), plan paid, what you owe, remark codes, and year-to-date deductible and out-of-pocket max progress. Every EOB carries "THIS IS NOT A BILL". Plan and payer names in v2 are fictional.

### Official X12 code text (verified on x12.org on 2026-12-24)
Group codes (https://x12.org/codes/claim-adjustment-group-codes): CO = Contractual Obligation, OA = Other Adjustment, PI = Payor Initiated Reduction, PR = Patient Responsibility.

CARC (https://x12.org/codes/claim-adjustment-reason-codes):
- 1 Deductible Amount. 2 Coinsurance Amount. 3 Co-payment Amount.
- 16 Claim/service lacks information or has submission/billing error(s).
- 18 Exact duplicate claim/service (Use only with Group Code OA except where state workers' compensation regulations requires CO). v2 EOBs therefore print OA-18, and the harness accepts CO-18 as an alias.
- 45 Charge exceeds fee schedule/maximum allowable or contracted/legislated fee arrangement.
- 96 Non-covered charge(s). 97 The benefit for this service is included in the payment/allowance for another service/procedure that has already been adjudicated.
- 204 This service/equipment/drug is not covered under the patient's current benefit plan.
- 236 This procedure or procedure/modifier combination is not compatible with another procedure or procedure/modifier combination provided on the same day according to the National Correct Coding Initiative or workers compensation state regulations/ fee schedule requirements.
- 242 Services not provided by network/primary care providers.

RARC (https://x12.org/codes/remittance-advice-remark-codes): M15 Separately billed services/tests have been bundled as they are considered components of the same procedure. Separate payment is not allowed. N20 Service not payable with other service rendered on the same date. M86 Service denied because payment already made for same/similar procedure within set time frame. N130 Consult plan benefit documents/guidelines for information about restrictions for this service. MA01 Alert: If you do not agree with what we approved for these services, you may appeal our decision.

Key EOB logic for traps: CO adjustments are never the patient's to pay (CO-45 write-off, CO-97 bundling denial, CO-16 billing error). PR adjustments are the patient's (PR-1, PR-2, PR-3, PR-204). Once the YTD out-of-pocket max is met, in-network deductible, copay and coinsurance drop to $0.

## 3. 2026 HHS Poverty Guidelines (48 contiguous states and DC)
Verified from two official sources on 2026-12-24:
- Federal Register, 91 FR (January 15, 2026), document 2026-00755: https://www.govinfo.gov/content/pkg/FR-2026-01-15/html/2026-00755.htm
- HHS ASPE: https://aspe.hhs.gov/topics/poverty-economic-mobility/poverty-guidelines

| Household size | 2026 guideline |
| --- | --- |
| 1 | $15,960 |
| 2 | $21,640 |
| 3 | $27,320 |
| 4 | $33,000 |
| 5 | $38,680 |
| 6 | $44,360 |
| 7 | $50,040 |
| 8 | $55,720 |
| Each additional person | +$5,680 |

## 4. No Surprises Act rules used in v2
- 45 CFR 149.420(b), read on eCFR 2026-12-24 (https://www.ecfr.gov/current/title-45/subtitle-A/subchapter-B/part-149/subpart-E/section-149.420): notice and consent can never waive protections for ancillary services, meaning items and services related to emergency medicine, anesthesiology, pathology, radiology and neonatology, services by assistant surgeons, hospitalists and intensivists, diagnostic services including radiology and laboratory, and services where no in-network provider was available at the facility.
- 45 CFR 149.420(c): for non-ancillary, non-emergency care, the written notice must be physically separate from other documents and given at least 72 hours before the service when the appointment was scheduled at least 72 hours ahead (or on the day of scheduling when scheduled within 72 hours).
- Uninsured or self-pay Good Faith Estimate dispute: a provider or facility bill at least $400 above its GFE qualifies for patient-provider dispute resolution (already in data/nsa_501r_rules.json, sourced from cms.gov and 45 CFR 149.610 and 149.620).

## 5. How the research maps to v2 traps
| Real pattern | v2 trap type |
| --- | --- |
| Hospital bills ~$3,500 after EOB says ~$350, CO-45 never posted, CO-97 or CO-16 amounts billed to patient, hospital ignores revised EOB | eob_balance_billing |
| OOP max met but coinsurance still applied, deductible applied past what remained, coinsurance taken on billed instead of allowed | eob_oop_max_violation |
| Level 5 ER for sprain, rash, earache, allergy pills | em_upcoding |
| X-ray or lab billed globally by hospital and again by the reading doctor without modifier 26 | split_bill_duplicate |
| Modifier 59 on a same-spot procedure pair | modifier_59_abuse |
| NCCI pairs, including codes hidden behind chargemaster shorthand | ncci_unbundling |
| "Level 5 billed twice", extra units | mue_violation |
| Two EKG or two visit charges with no reversal | duplicate_charge |
| Uninsured chargemaster prices many times Medicare | extreme_markup |
| OON anesthesiologist, radiologist, pathologist, ER doctor, assistant surgeon at in-network hospital, invalid waivers, GFE overruns of $400 or more | nsa_violation |
| Nonprofit hospital FAP eligibility by FPL | charity_care_eligible |
