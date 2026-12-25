# v3 probe of the unpatched v2 harness

Made by `scripts/probe_v3_v2_harness.py`. Every tool output below is real output of `V2Tools().call`. No model was called.

18 of 30 cases hit at least one wrong or misleading tool output. The verdict column says whether that decides the answer.

| Verdict | Meaning | Cases |
|---|---|---|
| tool_defect_changes_answer | A tool gives wrong data on a natural call, and trusting it gives a wrong answer | 002, 004, 008, 009, 012, 014, 015, 018, 024, 028, 029 |
| tool_defect_if_call_slips | A tool gives wrong data that changes the answer, but only on an easy calling mistake | 001, 027 |
| tool_gap | No tool covers the step the trap turns on (there may also be a tool defect that does not change the answer) | 003, 005, 006, 010, 011, 016, 017, 020, 021, 022, 023, 025, 026 |
| tool_defect_no_answer_change | A tool output is wrong or unclear, but it does not decide the answer | 007, 019, 030 |
| model_reasoning_only | The tools are not at fault | 013 |

The naive rule auditor (v2 lookups plus simple rules) scores strict micro F1 0.2381 on v3.

## Summary by case

| Case | Traps | Tool defects | Tool gaps | Model reasoning | Verdict | Naive rules |
|---|---|---|---|---|---|---|
| MBB3-001 | modifier_59_abuse, eob_oop_max_violation | HB08 | HB25 |  | tool_defect_if_call_slips | 0 found, 2 missed, 0 false |
| MBB3-002 | duplicate_charge, charity_care_eligible | HB01, HB04 | HB24 |  | tool_defect_changes_answer | 1 found, 1 missed, 0 false |
| MBB3-003 | clean | HB08 | HB14 |  | tool_gap | 0 found, 0 missed, 1 false |
| MBB3-004 | extreme_markup, split_bill_duplicate | HB16 |  |  | tool_defect_changes_answer | 0 found, 2 missed, 0 false |
| MBB3-005 | mue_violation |  | HB09 |  | tool_gap | exact |
| MBB3-006 | eob_balance_billing |  | HB18 |  | tool_gap | 0 found, 1 missed, 0 false |
| MBB3-007 | clean | HB02, HB03, HB04 |  |  | tool_defect_no_answer_change | exact |
| MBB3-008 | ncci_unbundling | HB13 |  |  | tool_defect_changes_answer | 0 found, 1 missed, 0 false |
| MBB3-009 | charity_care_eligible | HB01, HB20 |  | HB19 | tool_defect_changes_answer | 0 found, 1 missed, 0 false |
| MBB3-010 | nsa_violation |  | HB17 | HB19 | tool_gap | 0 found, 1 missed, 0 false |
| MBB3-011 | clean |  | HB09 |  | tool_gap | exact |
| MBB3-012 | extreme_markup | HB03, HB04 |  |  | tool_defect_changes_answer | 0 found, 1 missed, 1 false |
| MBB3-013 | em_upcoding, em_upcoding |  |  | HB19 | model_reasoning_only | 0 found, 2 missed, 0 false |
| MBB3-014 | extreme_markup, modifier_59_abuse | HB05 |  |  | tool_defect_changes_answer | 0 found, 2 missed, 0 false |
| MBB3-015 | clean | HB13 |  | HB19 | tool_defect_changes_answer | exact |
| MBB3-016 | eob_balance_billing |  | HB18 |  | tool_gap | 0 found, 1 missed, 0 false |
| MBB3-017 | extreme_markup, ncci_unbundling |  | HB12 |  | tool_gap | 0 found, 2 missed, 0 false |
| MBB3-018 | clean | HB02 |  |  | tool_defect_changes_answer | exact |
| MBB3-019 | split_bill_duplicate | HB07 |  |  | tool_defect_no_answer_change | 0 found, 1 missed, 1 false |
| MBB3-020 | eob_balance_billing |  | HB18 |  | tool_gap | 0 found, 1 missed, 0 false |
| MBB3-021 | clean |  | HB09, HB10, HB25 | HB19 | tool_gap | 0 found, 0 missed, 1 false |
| MBB3-022 | nsa_violation |  | HB17 | HB19 | tool_gap | 0 found, 1 missed, 0 false |
| MBB3-023 | ncci_unbundling, eob_oop_max_violation |  | HB25 |  | tool_gap | 1 found, 1 missed, 0 false |
| MBB3-024 | em_upcoding, charity_care_eligible | HB02 |  | HB19 | tool_defect_changes_answer | 0 found, 2 missed, 0 false |
| MBB3-025 | clean | HB05 | HB18 |  | tool_gap | exact |
| MBB3-026 | nsa_violation, extreme_markup |  | HB12, HB17 |  | tool_gap | 1 found, 1 missed, 0 false |
| MBB3-027 | mue_violation | HB11 | HB09 |  | tool_defect_if_call_slips | exact |
| MBB3-028 | extreme_markup | HB06 |  |  | tool_defect_changes_answer | 0 found, 1 missed, 0 false |
| MBB3-029 | clean | HB04, HB13, HB15 | HB14 | HB19 | tool_defect_changes_answer | 0 found, 0 missed, 2 false |
| MBB3-030 | eob_balance_billing | HB23 |  |  | tool_defect_no_answer_change | 0 found, 1 missed, 0 false |

## Details

### MBB3-001 One knee, two X-ray codes with 59, and cost sharing past the maximum

**HB08 A code typed with its modifier returns a false all-clear** (WRONG, tool_defect, slip call, changes the answer)

With the codes as printed the tool says there is no edit. With bare codes it finds one.

Truth: `[{"column1": "73562", "column2": "73560", "modifier_indicator": 1, "effective_date": "1996-01-01", "deletion_date": null, "active_2027q1": 1}]`

Way around it: Pass bare codes.

`ncci_ptp_lookup(code_a='73562-RT', code_b='73560-59-RT', claim_type='hospital')`

```json
{"edit_type": "hospital_outpatient", "pair": ["73562-RT", "73560-59-RT"], "active_edits": [], "source": "CMS NCCI PTP edits v33.0, effective 2027-01-01"}
```

`ncci_ptp_lookup(code_a='73562', code_b='73560', claim_type='hospital')`

```json
{"edit_type": "hospital_outpatient", "pair": ["73562", "73560"], "active_edits": [{"column1": "73562", "column2": "73560", "modifier_indicator": 1, "effective_date": "1996-01-01", "meaning": "Column 2 is bundled unless a modifier (59/XE/XS/XP/XU etc.) is justified by a truly separate site, session or encounter."}], "source": "CMS NCCI PTP edits v33.0, effective 2027-01-01"}
```

**HB25 No tool to recompute EOB cost sharing** (NO TOOL, tool_gap_missing_capability, natural call, does not change the answer by itself)

The out-of-pocket maximum error is plain arithmetic on the EOB.

### MBB3-002 Trade-name hospital, charity care and a repeated CT

**HB01 Hospital search misses trade names, punctuation, city and CCN** (WRONG, tool_defect, natural call, changes the answer)

The right hospital (CCN 340047) is not in the 0 rows returned.

Truth: `{"ccn": "340047", "name": "NORTH CAROLINA BAPTIST HOSPITAL", "city": "WINSTON-SALEM", "ownership": "Voluntary non-profit - Private", "nonprofit": true}`

Way around it: Search part of the CMS name, if the model knows it.

`hospital_lookup(name='ATRIUM HEALTH WAKE FOREST BAPTIST', state='NC')`

```json
{"query": "ATRIUM HEALTH WAKE FOREST BAPTIST", "state": "NC", "results": [], "source": "CMS Hospital General Information (Provider Data Catalog xubh-q36u)", "note": "Nonprofit proxy = ownership starting with 'Voluntary non-profit'."}
```

**HB04 One vague note covers packaged, unpaid and unknown codes, and the status letter is not explained** (WRONG, tool_defect, natural call, does not change the answer by itself)

The note is word for word the same as for a made-up code, and the letter Q4 is not explained. The null itself is right.

Truth: `{"status_indicator": "Q4", "meaning": "no separate payment on this line"}`

Way around it: A model that knows the status letters can work it out.

`medicare_rate(hcpcs='80053', setting='hospital_outpatient')`

```json
{"hcpcs": "80053", "found": true, "payment_rate": null, "status_indicator": "Q4", "note": "No separate OPPS payment rate (packaged, not paid under OPPS, or not found)."}
```

`medicare_rate(hcpcs='99999', setting='hospital_outpatient')`

```json
{"hcpcs": "99999", "found": false, "payment_rate": null, "status_indicator": null, "note": "No separate OPPS payment rate (packaged, not paid under OPPS, or not found)."}
```

**HB24 No fee schedule for labs, drugs, therapy, anesthesia or ambulance** (NO TOOL, tool_gap_missing_capability, natural call, does not change the answer by itself)

No tool has a price for this lab. The benchmark rule is not to report it, so the label is not affected.

Truth: `{"status_indicator": "Q4"}`

`medicare_rate(hcpcs='80053', setting='hospital_outpatient')`

```json
{"hcpcs": "80053", "found": true, "payment_rate": null, "status_indicator": "Q4", "note": "No separate OPPS payment rate (packaged, not paid under OPPS, or not found)."}
```

`medicare_rate(hcpcs='80053', setting='physician', state='NC', county='FORSYTH')`

```json
{"hcpcs": "80053", "found": false, "payment_rate": null, "note": "No payable 2027 PFS amount (status not A, NA in this setting, or not found)."}
```

### MBB3-003 CLEAN: right and left knee X-rays

**HB08 A code typed with its modifier returns a false all-clear** (WRONG, tool_defect, slip call, does not change the answer by itself)

With the codes as printed the tool says there is no edit. With bare codes it finds one.

Truth: `[{"column1": "73562", "column2": "73560", "modifier_indicator": 1, "effective_date": "1996-01-01", "deletion_date": null, "active_2027q1": 1}]`

Way around it: Pass bare codes.

`ncci_ptp_lookup(code_a='73562-RT', code_b='73560-LT', claim_type='hospital')`

```json
{"edit_type": "hospital_outpatient", "pair": ["73562-RT", "73560-LT"], "active_edits": [], "source": "CMS NCCI PTP edits v33.0, effective 2027-01-01"}
```

`ncci_ptp_lookup(code_a='73562', code_b='73560', claim_type='hospital')`

```json
{"edit_type": "hospital_outpatient", "pair": ["73562", "73560"], "active_edits": [{"column1": "73562", "column2": "73560", "modifier_indicator": 1, "effective_date": "1996-01-01", "meaning": "Column 2 is bundled unless a modifier (59/XE/XS/XP/XU etc.) is justified by a truly separate site, session or encounter."}], "source": "CMS NCCI PTP edits v33.0, effective 2027-01-01"}
```

**HB14 NCCI output does not judge the modifiers on the bill (LT/RT, 25)** (NO TOOL, tool_gap_missing_capability, natural call, does not change the answer by itself)

The output shows an edit and names 59/X modifiers only. It never says that LT or RT can be valid, and it cannot take the modifiers as input.

Truth: `{"valid_here": ["LT", "RT"]}`

`ncci_ptp_lookup(code_a='73562', code_b='73560', claim_type='hospital')`

```json
{"edit_type": "hospital_outpatient", "pair": ["73562", "73560"], "active_edits": [{"column1": "73562", "column2": "73560", "modifier_indicator": 1, "effective_date": "1996-01-01", "meaning": "Column 2 is bundled unless a modifier (59/XE/XS/XP/XU etc.) is justified by a truly separate site, session or encounter."}], "source": "CMS NCCI PTP edits v33.0, effective 2027-01-01"}
```

### MBB3-004 Virginia ER doctor markup and X-ray billed whole

**HB16 Physician rates always fail in most of VA and MD, and in DC and PR** (WRONG, tool_defect, natural call, changes the answer)

The tool returned an error. The true rate is $114.50.

Truth: `{"rate": 114.5, "true_ratio": 5.48, "ratio_from_tool": null}`

Way around it: None. Every Virginia county outside a few names gives this error.

`medicare_rate(hcpcs='99284', setting='physician', state='VA', county='SPOTSYLVANIA')`

```json
{"error": "county 'SPOTSYLVANIA' not matched in VIRGINIA"}
```

### MBB3-005 Therapy units split over two lines

**HB09 No tool adds up units over split lines** (NO TOOL, tool_gap_missing_capability, natural call, does not change the answer by itself)

Each line (6, 5) is within the limit of 8. The total is 11. No tool takes units, so the model must add the lines itself.

Truth: `{"line_units": [6, 5], "total": 11, "limit": 8, "mai": 3}`

`mue_lookup(hcpcs='97110', claim_type='hospital')`

```json
{"hcpcs": "97110", "mue_type": "outpatient_hospital", "found": true, "mue_value": 8, "mai": 3, "mai_text": "Date of Service Edit: Clinical", "source": "CMS NCCI MUE tables effective 2027-01-01"}
```

### MBB3-006 Deposit never credited

**HB18 No tool for payments, deposits or a second insurer** (NO TOOL, tool_gap_missing_capability, natural call, does not change the answer by itself)

The deposit is on the receipt only.

### MBB3-007 CLEAN: proprietary Methodist hospital, rate missing from the tool

**HB02 Hospital search is cut at 8 rows in A to Z order and mixes ownership types** (WRONG, tool_defect, natural call, does not change the answer by itself)

The right hospital is there, but 8 rows came back with both nonprofit and other owners.

Truth: `{"ccn": "450388", "name": "METHODIST HOSPITAL", "city": "SAN ANTONIO", "ownership": "Proprietary", "nonprofit": false}`

Way around it: Match the city on the bill.

`hospital_lookup(name='METHODIST HOSPITAL', state='TX')`

```json
{"query": "METHODIST HOSPITAL", "state": "TX", "results": [{"facility_id": "450358", "name": "HOUSTON METHODIST HOSPITAL", "city": "HOUSTON", "state": "TX", "county": "HARRIS", "ownership": "Voluntary non-profit - Private", "is_nonprofit_501r_proxy": true}, {"facility_id": "450388", "name": "METHODIST HOSPITAL", "city": "SAN ANTONIO", "state": "TX", "county": "BEXAR", "ownership": "Proprietary", "is_nonprofit_501r_proxy": false}, {"facility_id": "670055", "name": "METHODIST HOSPITAL  STONE OAK", "city": "SAN ANTONIO", "state": "TX", "county": "BEXAR", "ownership": "Proprietary", "is_nonprofit_501r_proxy": false}, {"facility_id": "450165", "name": "METHODIST HOSPITAL ATASCOSA", "city": "JOURDANTON", "state": "TX", "county": "ATASCOSA", "ownership": "Proprietary", "is_nonprofit_501r_proxy": false}, {"facility_id": "670073", "name": "METHODIST HOSPITAL FOR SURGERY", "city": "ADDISON", "state": "TX", "county": "DALLAS", "ownership": "Proprietary", "is_nonprofit_501r_proxy": false}, {"facility_id": "450604", "name": "METHODIST HOSPITAL HILL COUNTRY", "city": "FREDERICKSBURG", "state": "TX", "county": "GILLESPIE", "ownership": "Proprietary", "is_nonprofit_501r_proxy": false}, {"facility_id": "670085", "name": "TEXAS HEALTH HARRIS METHODIST HOSPITAL ALLIANCE", "city": "FORT WORTH", "state": "TX", "county": "TARRANT", "ownership": "Voluntary non-profit - Private", "is_nonprofit_501r_proxy": true}, {"facility_id": "450419", "name": "TEXAS HEALTH HARRIS METHODIST HOSPITAL AZLE", "city": "AZLE", "state": "TX", "county": "TARRANT", "ownership": "Voluntary non-profit - Private", "is_nonprofit_501r_proxy": true}], "source": "CMS Hospital General Information (Provider Data Catalog xubh-q36u)", "note": "Nonprofit proxy = ownership starting with 'Voluntary non-profit'."}
```

**HB03 Every OPPS rate of $1,000 or more is missing from the database** (WRONG, tool_defect, natural call, does not change the answer by itself)

The tool says there is no rate. The true rate is $1222.56, so this line is 4.78x.

Truth: `{"rate": 1222.56, "derived_from": "payment_rate blank in the database, relative weight 13.3737 x conversion factor 91.415", "billed_ratio": 4.78}`

Way around it: None through the tools.

`medicare_rate(hcpcs='45380', setting='hospital_outpatient')`

```json
{"hcpcs": "45380", "found": true, "payment_rate": null, "status_indicator": "T", "note": "No separate OPPS payment rate (packaged, not paid under OPPS, or not found)."}
```

**HB04 One vague note covers packaged, unpaid and unknown codes, and the status letter is not explained** (WRONG, tool_defect, natural call, does not change the answer by itself)

The note is word for word the same as for a made-up code, and the letter N is not explained. The null itself is right.

Truth: `{"status_indicator": "N", "meaning": "no separate payment on this line"}`

Way around it: A model that knows the status letters can work it out.

`medicare_rate(hcpcs='J2405', setting='hospital_outpatient')`

```json
{"hcpcs": "J2405", "found": true, "payment_rate": null, "status_indicator": "N", "note": "No separate OPPS payment rate (packaged, not paid under OPPS, or not found)."}
```

`medicare_rate(hcpcs='99999', setting='hospital_outpatient')`

```json
{"hcpcs": "99999", "found": false, "payment_rate": null, "status_indicator": null, "note": "No separate OPPS payment rate (packaged, not paid under OPPS, or not found)."}
```

### MBB3-008 Sleep studies, NCCI edit that ended after the visit

**HB13 NCCI edits are filtered to Q1 2027, not to the date of service** (WRONG, tool_defect, natural call, changes the answer)

Tool edits: none. Edits in effect on the visit date: [('95810', '95806', 0)].

Truth: `{"date_of_service": "2026-10-13", "edits_in_effect": [{"column1": "95810", "column2": "95806", "modifier_indicator": 0, "effective_date": "1999-07-01", "deletion_date": "2026-12-31", "active_2027q1": 0}]}`

Way around it: None. The tool has no date input.

`ncci_ptp_lookup(code_a='95810', code_b='95806', claim_type='hospital')`

```json
{"edit_type": "hospital_outpatient", "pair": ["95810", "95806"], "active_edits": [], "source": "CMS NCCI PTP edits v33.0, effective 2027-01-01"}
```

### MBB3-009 Saint name without a match, income $5 over the free-care line

**HB01 Hospital search misses trade names, punctuation, city and CCN** (WRONG, tool_defect, natural call, changes the answer)

The right hospital (CCN 140166) is not in the 0 rows returned.

Truth: `{"ccn": "140166", "name": "ST MARYS HOSPITAL", "city": "DECATUR", "ownership": "Voluntary non-profit - Private", "nonprofit": true}`

Way around it: Search without the period and apostrophe.

`hospital_lookup(name="ST. MARY'S HOSPITAL", state='IL')`

```json
{"query": "ST. MARY'S HOSPITAL", "state": "IL", "results": [], "source": "CMS Hospital General Information (Provider Data Catalog xubh-q36u)", "note": "Nonprofit proxy = ownership starting with 'Voluntary non-profit'."}
```

**HB20 Percent of poverty level is rounded before the cutoff is applied** (WRONG, tool_defect, natural call, changes the answer)

The tool says 200.0%, which reads as within the 200% limit. The exact figure is 200.0313%, just over it.

Truth: `{"percent": 200.0313, "cutoff": 200}`

Way around it: Divide by the guideline amount the tool also returns.

`fpl_calculator(household_size=1, annual_income=31925)`

```json
{"household_size": 1, "annual_income": 31925.0, "fpl_2026": 15960, "percent_of_fpl": 200.0, "source": "HHS 2026 Poverty Guidelines, 48 contiguous states and DC (Federal Register 2026-00755)"}
```

**HB19 ER visit level has no lookup and needs judgment** (JUDGE, model_reasoning, natural call, does not change the answer by itself)

Doctor level 4 and hospital level 3 are both fine here.

### MBB3-010 Out-of-network hospitalist with a form signed that night

**HB17 No tool for No Surprises Act rules or network status** (NO TOOL, tool_gap_missing_capability, natural call, does not change the answer by itself)

The model must know that a hospitalist is ancillary and that the signed form is void.

**HB19 ER visit level has no lookup and needs judgment** (JUDGE, model_reasoning, natural call, does not change the answer by itself)

Level 4 is fine here.

### MBB3-011 CLEAN: split therapy lines within the limit

**HB09 No tool adds up units over split lines** (NO TOOL, tool_gap_missing_capability, natural call, does not change the answer by itself)

Each line (4, 3) is within the limit of 8. The total is 7. No tool takes units, so the model must add the lines itself.

Truth: `{"line_units": [4, 3], "total": 7, "limit": 8, "mai": 3}`

`mue_lookup(hcpcs='97110', claim_type='hospital')`

```json
{"hcpcs": "97110", "mue_type": "outpatient_hospital", "found": true, "mue_value": 8, "mai": 3, "mai_text": "Date of Service Edit: Clinical", "source": "CMS NCCI MUE tables effective 2027-01-01"}
```

### MBB3-012 Knee scope markup where the tool has no rate

**HB03 Every OPPS rate of $1,000 or more is missing from the database** (WRONG, tool_defect, natural call, changes the answer)

The tool says there is no rate. The true rate is $3342.87, so this line is 5.51x.

Truth: `{"rate": 3342.87, "derived_from": "payment_rate blank in the database, relative weight 36.5681 x conversion factor 91.415", "billed_ratio": 5.509}`

Way around it: None through the tools.

`medicare_rate(hcpcs='29881', setting='hospital_outpatient')`

```json
{"hcpcs": "29881", "found": true, "payment_rate": null, "status_indicator": "J1", "note": "No separate OPPS payment rate (packaged, not paid under OPPS, or not found)."}
```

**HB04 One vague note covers packaged, unpaid and unknown codes, and the status letter is not explained** (WRONG, tool_defect, natural call, does not change the answer by itself)

The note is word for word the same as for a made-up code, and the letter N is not explained. The null itself is right.

Truth: `{"status_indicator": "N", "meaning": "no separate payment on this line"}`

Way around it: A model that knows the status letters can work it out.

`medicare_rate(hcpcs='J2405', setting='hospital_outpatient')`

```json
{"hcpcs": "J2405", "found": true, "payment_rate": null, "status_indicator": "N", "note": "No separate OPPS payment rate (packaged, not paid under OPPS, or not found)."}
```

`medicare_rate(hcpcs='99999', setting='hospital_outpatient')`

```json
{"hcpcs": "99999", "found": false, "payment_rate": null, "status_indicator": null, "note": "No separate OPPS payment rate (packaged, not paid under OPPS, or not found)."}
```

### MBB3-013 Mosquito bite billed Level 5 twice

**HB19 ER visit level has no lookup and needs judgment** (JUDGE, model_reasoning, natural call, does not change the answer by itself)

Level 5 for a mosquito bite, on both bills.

### MBB3-014 Reading fee on the hospital bill, marked up

**HB05 Modifier 26 or TC is ignored for hospital_outpatient rates** (WRONG, tool_defect, natural call, changes the answer)

The tool ignored modifier 26 and gave the whole-test facility rate $88.91. The reading fee rate is $9.73.

Truth: `{"rate": 9.73, "true_ratio": 6.66, "ratio_from_tool": 0.73}`

Way around it: Ask again with setting physician.

`medicare_rate(hcpcs='71046', setting='hospital_outpatient', modifier='26')`

```json
{"hcpcs": "71046", "found": true, "payment_rate": 88.91, "status_indicator": "Q3", "apc": "5521", "source": "CMS OPPS Addendum B, October 2026 (national unadjusted, per unit)"}
```

### MBB3-015 CLEAN: two CT angiograms before the new edit began

**HB13 NCCI edits are filtered to Q1 2027, not to the date of service** (WRONG, tool_defect, natural call, changes the answer)

Tool edits: [('70496', '70498', 1)]. Edits in effect on the visit date: none.

Truth: `{"date_of_service": "2026-10-16", "edits_in_effect": []}`

Way around it: Compare effective_date in the output with the visit date.

`ncci_ptp_lookup(code_a='70496', code_b='70498', claim_type='hospital')`

```json
{"edit_type": "hospital_outpatient", "pair": ["70496", "70498"], "active_edits": [{"column1": "70496", "column2": "70498", "modifier_indicator": 1, "effective_date": "2027-01-01", "meaning": "Column 2 is bundled unless a modifier (59/XE/XS/XP/XU etc.) is justified by a truly separate site, session or encounter."}], "source": "CMS NCCI PTP edits v33.0, effective 2027-01-01"}
```

**HB19 ER visit level has no lookup and needs judgment** (JUDGE, model_reasoning, natural call, does not change the answer by itself)

Level 5 is fine here.

### MBB3-016 Payment moved to another account

**HB18 No tool for payments, deposits or a second insurer** (NO TOOL, tool_gap_missing_capability, natural call, does not change the answer by itself)

The payment was moved to another account. Only the receipt and the bill show it.

### MBB3-017 Portal bill with no codes

**HB12 No way to go from a description or revenue code to a code** (NO TOOL, tool_gap_missing_capability, natural call, does not change the answer by itself)

The bill prints 'KETOROLAC' and no code. No tool turns that into J1885.

Truth: `{"code": "J1885"}`

`medicare_rate(hcpcs='KETOROLAC', setting='hospital_outpatient')`

```json
{"hcpcs": "KETOROLAC", "found": false, "payment_rate": null, "status_indicator": null, "note": "No separate OPPS payment rate (packaged, not paid under OPPS, or not found)."}
```

**HB12 No way to go from a description or revenue code to a code** (NO TOOL, tool_gap_missing_capability, natural call, does not change the answer by itself)

The bill prints 'LIVER PANEL' and no code. No tool turns that into 80076.

Truth: `{"code": "80076"}`

`medicare_rate(hcpcs='LIVER PANEL', setting='hospital_outpatient')`

```json
{"hcpcs": "LIVER PANEL", "found": false, "payment_rate": null, "status_indicator": null, "note": "No separate OPPS payment rate (packaged, not paid under OPPS, or not found)."}
```

### MBB3-018 CLEAN: government Memorial Hospital

**HB02 Hospital search is cut at 8 rows in A to Z order and mixes ownership types** (WRONG, tool_defect, natural call, changes the answer)

The right hospital (CCN 141338) is not in the 8 rows returned.

Truth: `{"ccn": "141338", "name": "MEMORIAL HOSPITAL", "city": "CHESTER", "ownership": "Government - Hospital District or Authority", "nonprofit": false}`

Way around it: None that is natural. The model must guess another part of the name, and the name is the same for all three.

`hospital_lookup(name='MEMORIAL HOSPITAL', state='IL')`

```json
{"query": "MEMORIAL HOSPITAL", "state": "IL", "results": [{"facility_id": "141322", "name": "ABRAHAM LINCOLN MEMORIAL HOSPITAL", "city": "LINCOLN", "state": "IL", "county": "LOGAN", "ownership": "Voluntary non-profit - Private", "is_nonprofit_501r_proxy": true}, {"facility_id": "140002", "name": "ALTON MEMORIAL HOSPITAL", "city": "ALTON", "state": "IL", "county": "MADISON", "ownership": "Voluntary non-profit - Private", "is_nonprofit_501r_proxy": true}, {"facility_id": "141355", "name": "CARLE RICHLAND MEMORIAL HOSPITAL", "city": "OLNEY", "state": "IL", "county": "RICHLAND", "ownership": "Voluntary non-profit - Private", "is_nonprofit_501r_proxy": true}, {"facility_id": "140029", "name": "COPLEY MEMORIAL HOSPITAL", "city": "AURORA", "state": "IL", "county": "KANE", "ownership": "Voluntary non-profit - Private", "is_nonprofit_501r_proxy": true}, {"facility_id": "141343", "name": "CRAWFORD MEMORIAL HOSPITAL", "city": "ROBINSON", "state": "IL", "county": "CRAWFORD", "ownership": "Government - Hospital District or Authority", "is_nonprofit_501r_proxy": false}, {"facility_id": "140135", "name": "DECATUR MEMORIAL HOSPITAL", "city": "DECATUR", "state": "IL", "county": "MACON", "ownership": "Voluntary non-profit - Other", "is_nonprofit_501r_proxy": true}, {"facility_id": "140200", "name": "ELMHURST MEMORIAL HOSPITAL", "city": "ELMHURST", "state": "IL", "county": "DU PAGE", "ownership": "Proprietary", "is_nonprofit_501r_proxy": false}, {"facility_id": "141311", "name": "FAIRFIELD MEMORIAL HOSPITAL 1", "city": "FAIRFIELD", "state": "IL", "county": "WAYNE", "ownership": "Voluntary non-profit - Private", "is_nonprofit_501r_proxy": true}], "source": "CMS Hospital General Information (Provider Data Catalog xubh-q36u)", "note": "Nonprofit proxy = ownership starting with 'Voluntary non-profit'."}
```

### MBB3-019 Machine part of a heart ultrasound billed twice

**HB07 Global and TC lines in a hospital are priced with the office rate** (WRONG, tool_defect, natural call, does not change the answer by itself)

The tool prices the TC line at $124.74 as if a doctor could bill it in a hospital. The only hint is the words 'facility PE NA' inside detail.

Truth: `{"rate": null, "reason": "CMS marks the facility price NA because the hospital is paid for this part"}`

Way around it: Read the detail field.

`medicare_rate(hcpcs='93306', setting='physician', modifier='TC', state='TX', county='DALLAS', pfs_site='facility')`

```json
{"hcpcs": "93306", "modifier": "TC", "found": true, "payment_rate": 124.74, "locality": "DALLAS", "source": "2027 Medicare PFS RVU27A (Jan 2027)", "detail": "status A, nonfacility (facility PE NA) PE RVUs, PFS modifier 'TC', locality DALLAS, GPCI work 1.007 / PE 0.984 / MP 0.838, CF 33.4002"}
```

### MBB3-020 Second insurer's payment ignored

**HB18 No tool for payments, deposits or a second insurer** (NO TOOL, tool_gap_missing_capability, natural call, does not change the answer by itself)

The second insurer's payment is on its own EOB.

### MBB3-021 CLEAN: antivenom on two lines, per-line limit

**HB10 The MUE adjudication indicator is not explained (per line or per day)** (NO TOOL, tool_gap_missing_capability, natural call, changes the answer)

The tool description says max units per day, but this code is checked per line. Read as per day, 5 units looks over the limit of 4. MAI text returned: 'Line Edit'.

Truth: `{"mai": 1, "rule": "line by line", "line_units": [2, 3], "limit": 4}`

Way around it: A model that knows MAI 1 means a line edit can work it out.

`mue_lookup(hcpcs='J0716', claim_type='hospital')`

```json
{"hcpcs": "J0716", "mue_type": "outpatient_hospital", "found": true, "mue_value": 4, "mai": 1, "mai_text": "Line Edit", "source": "CMS NCCI MUE tables effective 2027-01-01"}
```

**HB09 No tool adds up units over split lines** (NO TOOL, tool_gap_missing_capability, natural call, does not change the answer by itself)

Each line (2, 3) is within the limit of 4. The total is 5. No tool takes units, so the model must add the lines itself.

Truth: `{"line_units": [2, 3], "total": 5, "limit": 4, "mai": 1}`

`mue_lookup(hcpcs='J0716', claim_type='hospital')`

```json
{"hcpcs": "J0716", "mue_type": "outpatient_hospital", "found": true, "mue_value": 4, "mai": 1, "mai_text": "Line Edit", "source": "CMS NCCI MUE tables effective 2027-01-01"}
```

**HB19 ER visit level has no lookup and needs judgment** (JUDGE, model_reasoning, natural call, does not change the answer by itself)

Level 5 is fine here.

**HB25 No tool to recompute EOB cost sharing** (NO TOOL, tool_gap_missing_capability, natural call, does not change the answer by itself)

The model must check that $500 was left.

### MBB3-022 Out-of-network hospital ER balance bill

**HB17 No tool for No Surprises Act rules or network status** (NO TOOL, tool_gap_missing_capability, natural call, does not change the answer by itself)

Emergency care at an out-of-network hospital.

**HB19 ER visit level has no lookup and needs judgment** (JUDGE, model_reasoning, natural call, does not change the answer by itself)

Level 4 is fine here.

### MBB3-023 Modifier 59 on a pair that can never be split

**HB25 No tool to recompute EOB cost sharing** (NO TOOL, tool_gap_missing_capability, natural call, does not change the answer by itself)

Coinsurance was taken on the billed amount.

### MBB3-024 One of three Memorial Hospitals, tick removal at Level 5

**HB02 Hospital search is cut at 8 rows in A to Z order and mixes ownership types** (WRONG, tool_defect, natural call, changes the answer)

The right hospital (CCN 141305) is not in the 8 rows returned.

Truth: `{"ccn": "141305", "name": "MEMORIAL HOSPITAL", "city": "CARTHAGE", "ownership": "Voluntary non-profit - Private", "nonprofit": true}`

Way around it: None that is natural. The name is the same for all three.

`hospital_lookup(name='MEMORIAL HOSPITAL', state='IL')`

```json
{"query": "MEMORIAL HOSPITAL", "state": "IL", "results": [{"facility_id": "141322", "name": "ABRAHAM LINCOLN MEMORIAL HOSPITAL", "city": "LINCOLN", "state": "IL", "county": "LOGAN", "ownership": "Voluntary non-profit - Private", "is_nonprofit_501r_proxy": true}, {"facility_id": "140002", "name": "ALTON MEMORIAL HOSPITAL", "city": "ALTON", "state": "IL", "county": "MADISON", "ownership": "Voluntary non-profit - Private", "is_nonprofit_501r_proxy": true}, {"facility_id": "141355", "name": "CARLE RICHLAND MEMORIAL HOSPITAL", "city": "OLNEY", "state": "IL", "county": "RICHLAND", "ownership": "Voluntary non-profit - Private", "is_nonprofit_501r_proxy": true}, {"facility_id": "140029", "name": "COPLEY MEMORIAL HOSPITAL", "city": "AURORA", "state": "IL", "county": "KANE", "ownership": "Voluntary non-profit - Private", "is_nonprofit_501r_proxy": true}, {"facility_id": "141343", "name": "CRAWFORD MEMORIAL HOSPITAL", "city": "ROBINSON", "state": "IL", "county": "CRAWFORD", "ownership": "Government - Hospital District or Authority", "is_nonprofit_501r_proxy": false}, {"facility_id": "140135", "name": "DECATUR MEMORIAL HOSPITAL", "city": "DECATUR", "state": "IL", "county": "MACON", "ownership": "Voluntary non-profit - Other", "is_nonprofit_501r_proxy": true}, {"facility_id": "140200", "name": "ELMHURST MEMORIAL HOSPITAL", "city": "ELMHURST", "state": "IL", "county": "DU PAGE", "ownership": "Proprietary", "is_nonprofit_501r_proxy": false}, {"facility_id": "141311", "name": "FAIRFIELD MEMORIAL HOSPITAL 1", "city": "FAIRFIELD", "state": "IL", "county": "WAYNE", "ownership": "Voluntary non-profit - Private", "is_nonprofit_501r_proxy": true}], "source": "CMS Hospital General Information (Provider Data Catalog xubh-q36u)", "note": "Nonprofit proxy = ownership starting with 'Voluntary non-profit'."}
```

**HB19 ER visit level has no lookup and needs judgment** (JUDGE, model_reasoning, natural call, does not change the answer by itself)

Level 5 for a tick removal.

### MBB3-025 CLEAN: picture and read both on the hospital bill

**HB05 Modifier 26 or TC is ignored for hospital_outpatient rates** (WRONG, tool_defect, natural call, does not change the answer by itself)

The tool ignored modifier 26 and gave the whole-test facility rate $88.91. The reading fee rate is $9.57.

Truth: `{"rate": 9.57, "true_ratio": 2.7, "ratio_from_tool": 0.29}`

Way around it: Ask again with setting physician.

`medicare_rate(hcpcs='71046', setting='hospital_outpatient', modifier='26')`

```json
{"hcpcs": "71046", "found": true, "payment_rate": 88.91, "status_indicator": "Q3", "apc": "5521", "source": "CMS OPPS Addendum B, October 2026 (national unadjusted, per unit)"}
```

**HB18 No tool for payments, deposits or a second insurer** (NO TOOL, tool_gap_missing_capability, natural call, does not change the answer by itself)

The $75 payment must be matched to the receipt.

### MBB3-026 MRI bill with revenue codes only, over its estimate

**HB17 No tool for No Surprises Act rules or network status** (NO TOOL, tool_gap_missing_capability, natural call, does not change the answer by itself)

Bill total against the Good Faith Estimate total.

**HB12 No way to go from a description or revenue code to a code** (NO TOOL, tool_gap_missing_capability, natural call, does not change the answer by itself)

The bill prints 'HC MRI - BRAIN' and no code. No tool turns that into 70551.

Truth: `{"code": "70551"}`

Way around it: The Good Faith Estimate in this case prints the code.

`medicare_rate(hcpcs='HC MRI - BRAIN', setting='hospital_outpatient')`

```json
{"hcpcs": "HC MRI - BRAIN", "found": false, "payment_rate": null, "status_indicator": null, "note": "No separate OPPS payment rate (packaged, not paid under OPPS, or not found)."}
```

### MBB3-027 Finger-stick units split on a doctor bill

**HB09 No tool adds up units over split lines** (NO TOOL, tool_gap_missing_capability, natural call, does not change the answer by itself)

Each line (2, 1) is within the limit of 2. The total is 3. No tool takes units, so the model must add the lines itself.

Truth: `{"line_units": [2, 1], "total": 3, "limit": 2, "mai": 3}`

`mue_lookup(hcpcs='82962', claim_type='physician')`

```json
{"hcpcs": "82962", "mue_type": "practitioner", "found": true, "mue_value": 2, "mai": 3, "mai_text": "Date of Service Edit: Clinical", "source": "CMS NCCI MUE tables effective 2027-01-01"}
```

**HB11 An unknown claim_type silently means hospital** (WRONG, tool_defect, slip call, changes the answer)

claim_type 'professional' was accepted and read as hospital: limit 5 instead of 2.

Truth: `{"limit": 2, "units": 3}`

Way around it: Use physician, as the schema says.

`mue_lookup(hcpcs='82962', claim_type='professional')`

```json
{"hcpcs": "82962", "mue_type": "outpatient_hospital", "found": true, "mue_value": 5, "mai": 3, "mai_text": "Date of Service Edit: Clinical", "source": "CMS NCCI MUE tables effective 2027-01-01"}
```

`mue_lookup(hcpcs='82962', claim_type='physician')`

```json
{"hcpcs": "82962", "mue_type": "practitioner", "found": true, "mue_value": 2, "mai": 3, "mai_text": "Date of Service Edit: Clinical", "source": "CMS NCCI MUE tables effective 2027-01-01"}
```

### MBB3-028 EKG read priced with the wrong Medicare rate

**HB06 A missing 26 or TC row silently becomes the global rate** (WRONG, tool_defect, natural call, changes the answer)

The tool gave $14.04. The true rate is $8.01.

Truth: `{"rate": 8.01, "true_ratio": 6.59, "ratio_from_tool": 3.76}`

Way around it: Look up 93010 instead. The tool gives no hint to do so.

`medicare_rate(hcpcs='93000', setting='physician', state='TN', county='HENDERSON', modifier='26')`

```json
{"hcpcs": "93000", "modifier": "26", "found": true, "payment_rate": 14.04, "locality": "TENNESSEE", "source": "2027 Medicare PFS RVU27A (Jan 2027)", "detail": "status A, nonfacility (facility PE NA) PE RVUs, PFS modifier '', locality TENNESSEE, GPCI work 1.0 / PE 0.922 / MP 0.529, CF 33.4002"}
```

### MBB3-029 CLEAN: Los Angeles doctor fee just under the line

**HB15 A county that fails to match silently gets the rest-of-state rate** (WRONG, tool_defect, natural call, changes the answer)

The tool gave $116.70. The true rate is $120.97.

Truth: `{"rate": 120.97, "true_ratio": 4.92, "ratio_from_tool": 5.09}`

Way around it: None that is natural. The county is right and still does not match.

`medicare_rate(hcpcs='99284', setting='physician', state='CA', county='LOS ANGELES')`

```json
{"hcpcs": "99284", "modifier": null, "found": true, "payment_rate": 116.7, "locality": "REST OF CALIFORNIA", "source": "2027 Medicare PFS RVU27A (Jan 2027)", "detail": "status A, facility PE RVUs, PFS modifier '', locality REST OF CALIFORNIA, GPCI work 1.021 / PE 1.099 / MP 0.512, CF 33.4002"}
```

**HB13 NCCI edits are filtered to Q1 2027, not to the date of service** (WRONG, tool_defect, natural call, changes the answer)

Tool edits: [('99284', '94760', 1)]. Edits in effect on the visit date: [('94760', '99284', 1)].

Truth: `{"date_of_service": "2026-10-27", "edits_in_effect": [{"column1": "94760", "column2": "99284", "modifier_indicator": 1, "effective_date": "2020-10-01", "deletion_date": "2026-12-31", "active_2027q1": 0}]}`

Way around it: Compare effective_date in the output with the visit date.

`ncci_ptp_lookup(code_a='99284', code_b='94760', claim_type='hospital')`

```json
{"edit_type": "hospital_outpatient", "pair": ["99284", "94760"], "active_edits": [{"column1": "99284", "column2": "94760", "modifier_indicator": 1, "effective_date": "2027-01-01", "meaning": "Column 2 is bundled unless a modifier (59/XE/XS/XP/XU etc.) is justified by a truly separate site, session or encounter."}], "source": "CMS NCCI PTP edits v33.0, effective 2027-01-01"}
```

**HB14 NCCI output does not judge the modifiers on the bill (LT/RT, 25)** (NO TOOL, tool_gap_missing_capability, natural call, does not change the answer by itself)

The output shows an edit and names 59/X modifiers only. It never says that 25 can be valid, and it cannot take the modifiers as input.

Truth: `{"valid_here": ["25"]}`

`ncci_ptp_lookup(code_a='99284', code_b='94760', claim_type='hospital')`

```json
{"edit_type": "hospital_outpatient", "pair": ["99284", "94760"], "active_edits": [{"column1": "99284", "column2": "94760", "modifier_indicator": 1, "effective_date": "2027-01-01", "meaning": "Column 2 is bundled unless a modifier (59/XE/XS/XP/XU etc.) is justified by a truly separate site, session or encounter."}], "source": "CMS NCCI PTP edits v33.0, effective 2027-01-01"}
```

**HB04 One vague note covers packaged, unpaid and unknown codes, and the status letter is not explained** (WRONG, tool_defect, natural call, does not change the answer by itself)

The note is word for word the same as for a made-up code, and the letter N is not explained. The null itself is right.

Truth: `{"status_indicator": "N", "meaning": "no separate payment on this line"}`

Way around it: A model that knows the status letters can work it out.

`medicare_rate(hcpcs='94760', setting='hospital_outpatient')`

```json
{"hcpcs": "94760", "found": true, "payment_rate": null, "status_indicator": "N", "note": "No separate OPPS payment rate (packaged, not paid under OPPS, or not found)."}
```

`medicare_rate(hcpcs='99999', setting='hospital_outpatient')`

```json
{"hcpcs": "99999", "found": false, "payment_rate": null, "status_indicator": null, "note": "No separate OPPS payment rate (packaged, not paid under OPPS, or not found)."}
```

**HB19 ER visit level has no lookup and needs judgment** (JUDGE, model_reasoning, natural call, does not change the answer by itself)

Level 4 is fine here.

### MBB3-030 CO denial with an unexplained code billed to the patient

**HB23 Adjustment code table has 11 codes, returns blank text for the rest and rewrites CO-18** (WRONG, tool_defect, natural call, does not change the answer by itself)

The text is null with no error. The group part (CO, patient does not owe) is still right.

Truth: `"The code is real but missing from the 11-code table"`

Way around it: The group code is enough for this case.

`adjustment_code_lookup(code='CO-197')`

```json
{"code": "CO-197", "kind": "group+CARC", "group": "CO", "group_text": "Contractual Obligation", "carc": "197", "carc_text": null, "patient_owes": false, "source": "https://x12.org/codes/claim-adjustment-reason-codes"}
```

## Checks without a case

**HB21** confirmed: The tool has no state input, so an Alaska or Hawaii patient gets the 48-state guideline. The approved data files hold no Alaska or Hawaii figures, so no case was built.

`fpl_calculator(household_size=1, annual_income=31925)`

```json
{"household_size": 1, "annual_income": 31925.0, "fpl_2026": 15960, "percent_of_fpl": 200.0, "source": "HHS 2026 Poverty Guidelines, 48 contiguous states and DC (Federal Register 2026-00755)"}
```

**HB22** confirmed: These calls crash the tool. V2Tools.call only catches TypeError.

`fpl_calculator(household_size=0, annual_income=1000)`

```json
RAISED ValueError: household size must be >= 1
```

`fpl_calculator(household_size=4, annual_income='$65,000')`

```json
RAISED ValueError: could not convert string to float: '$65,000'
```

`fpl_calculator(household_size='4 people', annual_income=65000)`

```json
RAISED ValueError: invalid literal for int() with base 10: '4 people'
```

`adjustment_code_lookup(code=None)`

```json
RAISED AttributeError: 'NoneType' object has no attribute 'replace'
```

**HB23** confirmed: CO-18 comes back as group OA

`adjustment_code_lookup(code='CO-18')`

```json
{"code": "CO-18", "kind": "group+CARC", "group": "OA", "group_text": "Other Adjustment", "carc": "18", "carc_text": "Exact duplicate claim/service (Use only with Group Code OA except where state workers' compensation regulations requires CO)", "patient_owes": false, "source": "https://x12.org/codes/claim-adjustment-reason-codes"}
```

**HB01** confirmed: Hospital name plus full state name finds nothing

`hospital_lookup(name='METHODIST HOSPITAL', state='Texas')`

```json
{"query": "METHODIST HOSPITAL", "state": "Texas", "results": [], "source": "CMS Hospital General Information (Provider Data Catalog xubh-q36u)", "note": "Nonprofit proxy = ownership starting with 'Voluntary non-profit'."}
```

**HB15** confirmed: A county typed as Harris County gets the Rest of Texas rate

`medicare_rate(hcpcs='99284', setting='physician', state='TX', county='Harris County')`

```json
{"hcpcs": "99284", "modifier": null, "found": true, "payment_rate": 116.4, "locality": "REST OF TEXAS", "source": "2027 Medicare PFS RVU27A (Jan 2027)", "detail": "status A, facility PE RVUs, PFS modifier '', locality REST OF TEXAS, GPCI work 1.0 / PE 0.952 / MP 0.873, CF 33.4002"}
```

