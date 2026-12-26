# v3 probe of the fixed harness

Made by `scripts/probe_v3_fixed_harness.py`. Every output is real output of `V3Tools().call`. No model was called.

The checks per case and the truth are the ones the v2 probe used. Long outputs are cut here. The json file has them in full.

| | v2 tools, old database | v2 tools, rebuilt database | Fixed v3 tools |
|---|---|---|---|
| Cases with a wrong or misleading tool output | 18 | 18 | 0 |
| Cases where that changes the answer on a natural call | 11 | 10 | 0 |

Still open with the fixed tools:

* No lab, drug or therapy fee schedule (HB24): case 002. The label is not affected.
* ER level is a judgment (HB19): cases 009, 010, 013, 015, 021, 022, 024, 029.

Replays: 63 correct, 1 no tool, 13 safe, 8 judge. A safe replay gives no answer and says what to pass or call instead. It is accepted only for the old calls.

## Summary by case

| Case | v2 verdict | Fixed verdict | Failure modes checked |
|---|---|---|---|
| MBB3-001 | tool_defect_if_call_slips | tools_correct | HB08, HB25 |
| MBB3-002 | tool_defect_changes_answer | tools_correct_gap_left | HB01, HB04, HB24 |
| MBB3-003 | tool_gap | tools_correct | HB08, HB14 |
| MBB3-004 | tool_defect_changes_answer | tools_correct | HB16 |
| MBB3-005 | tool_gap | tools_correct | HB09 |
| MBB3-006 | tool_gap | tools_correct | HB18 |
| MBB3-007 | tool_defect_no_answer_change | tools_correct | HB02, HB03, HB04 |
| MBB3-008 | tool_defect_changes_answer | tools_correct | HB13 |
| MBB3-009 | tool_defect_changes_answer | tools_correct_model_must_judge | HB01, HB19, HB20 |
| MBB3-010 | tool_gap | tools_correct_model_must_judge | HB17, HB19 |
| MBB3-011 | tool_gap | tools_correct | HB09 |
| MBB3-012 | tool_defect_changes_answer | tools_correct | HB03, HB04 |
| MBB3-013 | model_reasoning_only | tools_correct_model_must_judge | HB19 |
| MBB3-014 | tool_defect_changes_answer | tools_correct | HB05 |
| MBB3-015 | tool_defect_changes_answer | tools_correct_model_must_judge | HB13, HB19 |
| MBB3-016 | tool_gap | tools_correct | HB18 |
| MBB3-017 | tool_gap | tools_correct | HB12 |
| MBB3-018 | tool_defect_changes_answer | tools_correct | HB02 |
| MBB3-019 | tool_defect_no_answer_change | tools_correct | HB07 |
| MBB3-020 | tool_gap | tools_correct | HB18 |
| MBB3-021 | tool_gap | tools_correct_model_must_judge | HB09, HB10, HB19, HB25 |
| MBB3-022 | tool_gap | tools_correct_model_must_judge | HB17, HB19 |
| MBB3-023 | tool_gap | tools_correct | HB25 |
| MBB3-024 | tool_defect_changes_answer | tools_correct_model_must_judge | HB02, HB19 |
| MBB3-025 | tool_gap | tools_correct | HB05, HB18 |
| MBB3-026 | tool_gap | tools_correct | HB12, HB17 |
| MBB3-027 | tool_defect_if_call_slips | tools_correct | HB09, HB11 |
| MBB3-028 | tool_defect_changes_answer | tools_correct | HB06 |
| MBB3-029 | tool_defect_changes_answer | tools_correct_model_must_judge | HB04, HB13, HB14, HB15, HB19 |
| MBB3-030 | tool_defect_no_answer_change | tools_correct | HB23 |

## Details

### MBB3-001 One knee, two X-ray codes with 59, and cost sharing past the maximum

**HB08 A code typed with its modifier returns a false all-clear**. Truth: `[["73562", "73560", 1]]`

Old call: **correct**. Edits on the date are right ([('73562', '73560', 1)]). Verdict needs_facts.

`ncci_ptp_lookup(code_a='73562-RT', code_b='73560-59-RT', claim_type='hospital')`

```json
{"edit_type": "hospital_outpatient", "pair": ["73562", "73560"], "modifiers": {"code_a": ["RT"], "code_b": ["59", "RT"]}, "active_edits": [{"column1": "73562", "column2": "73560", "modifier_indicator": 1, "effective_date": "1996-01-01", "deletion_date": null, "meaning": "1: column 2 is bundled into column 1 unless a correct modifier shows a truly separate service.", "denied_line": "73560 (column 2) is the line that should not be paid", "modifier_check": {"result": "needs_facts", "can_override": true, "why": "Modifier 59 (distinct service) can override this edit, but only if the records show a separate site, visit or session. Both lines say RT, so the side is the same and does not support it."}}], "date_rule": "NO service_date WAS GIVEN. These are the edits active in 2027 Q1 (on 2027-01-01). Pairs change every quarter, so pass the date on the bill.", "verdict": "needs_facts", "source": "CMS NCCI PTP edit files v33.0, which list start and end dates"}
```

Careful call: **correct**. Edits on the date are right ([('73562', '73560', 1)]). Verdict needs_facts.

`ncci_ptp_lookup(code_a='73562', code_b='73560', claim_type='hospital', service_date='2026-10-09', modifiers_a='RT', modifiers_b='59,RT')`

```json
{"edit_type": "hospital_outpatient", "pair": ["73562", "73560"], "modifiers": {"code_a": ["RT"], "code_b": ["59", "RT"]}, "active_edits": [{"column1": "73562", "column2": "73560", "modifier_indicator": 1, "effective_date": "1996-01-01", "deletion_date": null, "meaning": "1: column 2 is bundled into column 1 unless a correct modifier shows a truly separate service.", "denied_line": "73560 (column 2) is the line that should not be paid", "modifier_check": {"result": "needs_facts", "can_override": true, "why": "Modifier 59 (distinct service) can override this edit, but only if the records show a separate site, visit or session. Both lines say RT, so the side is the same and does not support it."}}], "date_rule": "Edits in effect on the service date 2026-10-09 (start date on or before it, and no end date before it).", "verdict": "needs_facts", "source": "CMS NCCI PTP edit files v33.0, which list start and end dates"}
```

**HB25 No tool to recompute EOB cost sharing**. Truth: `{"eob_overcharge": 309.46}`

Careful call: **correct**. EOB overcharge $309.46. oop_max_already_met: the out-of-pocket maximum was met before this claim, so the patient owes nothing on covered care

`recompute_eob_cost_sharing(deductible=1500.0, deductible_met_before=1500.0, oop_max=5000.0, oop_met_before=5000.0, coinsurance_percent=20.0, er_copay=250.0, lines=[{'line': 1, 'billed': 89.95, 'allowed': 30.58, 'er_copay_applies': False, 'printed_deductible': 0.0, 'printed_copay': 0.0, 'printed_coinsurance': 6.12, 'printed_you_owe': 6.12}, {'line': 2, 'billed': 367.86, 'allowed': 133.37, 'er_copay_applies': False, 'printed_deductible': 0.0, 'printed_copay': 0.0, 'printed_coinsurance': 26.67, 'printed_you_owe': 26.67}, {'line': 3, 'billed': 287.42, 'allowed': 133.37, 'er_copay_applies': False, 'printed_deductible': 0.0, 'printed_copay': 0.0, 'printed_coinsurance': 26.67, 'printed_you_owe': 26.67}, {'line': 4, 'billed': 919.5, 'allowed': 418.34, 'er_copay_applies': True, 'printed_deductible': 0.0, 'printed_copay': 250.0, 'printed_coinsurance': 0.0, 'printed_you_owe': 250.0}])`

```json
{"correct_patient_responsibility": 0.0, "lines": [{"line": 1, "allowed": 30.58, "deductible": 0.0, "copay": 0.0, "coinsurance": 0.0, "patient_owes": 0.0, "printed_you_owe": 6.12, "difference": 6.12}, {"line": 2, "allowed": 133.37, "deductible": 0.0, "copay": 0.0, "coinsurance": 0.0, "patient_owes": 0.0, "printed_you_owe": 26.67, "difference": 26.67}, {"line": 3, "allowed": 133.37, "deductible": 0.0, "copay": 0.0, "coinsurance": 0.0, "patient_owes": 0.0, "printed_you_owe": 26.67, "difference": 26.67}, {"line": 4, "allowed": 418.34, "deductible": 0.0, "copay": 0.0, "coinsurance": 0.0, "patient_owes": 0.0, "printed_you_owe": 250.0, "difference": 250.0}], "deductible_left_before": 0.0, "oop_left_before": 0.0, "printed_patient_responsibility": 309.46, "eob_overcharge": 309.46, "eob_math_ok": false, "reasons": ["oop_max_already_met: the out-of-pocket maximum was met before this claim, so the patient owes nothing on covered care"]}
```

### MBB3-002 Trade-name hospital, charity care and a repeated CT

**HB01 Hospital search misses trade names, punctuation, city and CCN**. Truth: `{"ccn": "340047", "nonprofit": true, "city": "WINSTON-SALEM"}`

Old call: **correct**. One clear match, the right one.

`hospital_lookup(name='ATRIUM HEALTH WAKE FOREST BAPTIST', state='NC')`

```json
{"query": {"name": "ATRIUM HEALTH WAKE FOREST BAPTIST", "state": "NC", "ccn": null, "city": null}, "total_matches": 1, "returned": 1, "truncated": false, "results": [{"facility_id": "340047", "name": "NORTH CAROLINA BAPTIST HOSPITAL", "address": "MEDICAL CENTER BOULEVARD", "city": "WINSTON-SALEM", "state": "NC", "county": "FORSYTH", "telephone": "(336) 716-2011", "ownership": "Voluntary non-profit - Private", "is_nonprofit_501r_proxy": true, "match": "known trade name. Trade name printed on a bill whose CCN, street address and phone are those of this CMS row."}], "best_match": "340047", "source": "CMS Hospital General Information (Provider Data Catalog xubh-q36u)", "note": "Nonprofit proxy = ownership starting with 'Voluntary non-profit'. It does not prove 501(c)(3) status."}
```

Careful call: **correct**. Exactly this hospital.

`hospital_lookup(ccn='340047')`

```json
{"query": {"name": null, "state": null, "ccn": "340047", "city": null}, "total_matches": 1, "returned": 1, "truncated": false, "results": [{"facility_id": "340047", "name": "NORTH CAROLINA BAPTIST HOSPITAL", "address": "MEDICAL CENTER BOULEVARD", "city": "WINSTON-SALEM", "state": "NC", "county": "FORSYTH", "telephone": "(336) 716-2011", "ownership": "Voluntary non-profit - Private", "is_nonprofit_501r_proxy": true, "match": "CCN"}], "best_match": "340047", "source": "CMS Hospital General Information (Provider Data Catalog xubh-q36u)", "note": "Nonprofit proxy = ownership starting with 'Voluntary non-profit'. It does not prove 501(c)(3) status."}
```

Careful call: **correct**. Exactly this hospital.

`hospital_lookup(name='ATRIUM HEALTH WAKE FOREST BAPTIST', state='NC', city='WINSTON-SALEM')`

```json
{"query": {"name": "ATRIUM HEALTH WAKE FOREST BAPTIST", "state": "NC", "ccn": null, "city": "WINSTON-SALEM"}, "total_matches": 1, "returned": 1, "truncated": false, "results": [{"facility_id": "340047", "name": "NORTH CAROLINA BAPTIST HOSPITAL", "address": "MEDICAL CENTER BOULEVARD", "city": "WINSTON-SALEM", "state": "NC", "county": "FORSYTH", "telephone": "(336) 716-2011", "ownership": "Voluntary non-profit - Private", "is_nonprofit_501r_proxy": true, "match": "known trade name. Trade name printed on a bill whose CCN, street address and phone are those of this CMS row."}], "best_match": "340047", "source": "CMS Hospital General Information (Provider Data Catalog xubh-q36u)", "note": "Nonprofit proxy = ownership starting with 'Voluntary non-profit'. It does not prove 501(c)(3) status."}
```

**HB04 One vague note covers packaged, unpaid and unknown codes, and the status letter is not explained**. Truth: `{"status_indicator": "Q4", "rate": null}`

Old call: **correct**. No rate, with the reason for letter Q4. A made-up code now gives a different answer, an error.

`medicare_rate(hcpcs='80053', setting='hospital_outpatient')`

```json
{"hcpcs": "80053", "found": true, "payment_rate": null, "status_indicator": "Q4", "status_meaning": "Lab test. Packaged when other hospital services are on the claim. Otherwise paid under the lab fee schedule, which is not in this database.", "apc": null, "note": "No separate OPPS rate. Lab test. Packaged when other hospital services are on the claim. Otherwise paid under the lab fee schedule, which is not in this database. There is no Medicare rate to compare this line with, so do not call it a markup."}
```

**HB24 No fee schedule for labs, drugs, therapy, anesthesia or ambulance**. Truth: `{"status_indicator": "Q4"}`

Old call: **no tool**. Still no lab price. The tool now says why (paid under the lab fee schedule, which is not loaded) and that it must not be called a markup. The label is not affected.

`medicare_rate(hcpcs='80053', setting='hospital_outpatient')`

```json
{"hcpcs": "80053", "found": true, "payment_rate": null, "status_indicator": "Q4", "status_meaning": "Lab test. Packaged when other hospital services are on the claim. Otherwise paid under the lab fee schedule, which is not in this database.", "apc": null, "note": "No separate OPPS rate. Lab test. Packaged when other hospital services are on the claim. Otherwise paid under the lab fee schedule, which is not in this database. There is no Medicare rate to compare this line with, so do not call it a markup."}
```

### MBB3-003 CLEAN: right and left knee X-rays

**HB08 A code typed with its modifier returns a false all-clear**. Truth: `[["73562", "73560", 1]]`

Old call: **correct**. Edits on the date are right ([('73562', '73560', 1)]). Verdict modifier_fits.

`ncci_ptp_lookup(code_a='73562-RT', code_b='73560-LT', claim_type='hospital')`

```json
{"edit_type": "hospital_outpatient", "pair": ["73562", "73560"], "modifiers": {"code_a": ["RT"], "code_b": ["LT"]}, "active_edits": [{"column1": "73562", "column2": "73560", "modifier_indicator": 1, "effective_date": "1996-01-01", "deletion_date": null, "meaning": "1: column 2 is bundled into column 1 unless a correct modifier shows a truly separate service.", "denied_line": "73560 (column 2) is the line that should not be paid", "modifier_check": {"result": "modifier_fits", "can_override": true, "why": "One line is RT and the other LT, so they are opposite sides of the body. That is a valid reason to bill both."}}], "date_rule": "NO service_date WAS GIVEN. These are the edits active in 2027 Q1 (on 2027-01-01). Pairs change every quarter, so pass the date on the bill.", "verdict": "modifier_fits", "source": "CMS NCCI PTP edit files v33.0, which list start and end dates"}
```

Careful call: **correct**. Edits on the date are right ([('73562', '73560', 1)]). Verdict modifier_fits.

`ncci_ptp_lookup(code_a='73562', code_b='73560', claim_type='hospital', service_date='2026-10-07', modifiers_a='RT', modifiers_b='LT')`

```json
{"edit_type": "hospital_outpatient", "pair": ["73562", "73560"], "modifiers": {"code_a": ["RT"], "code_b": ["LT"]}, "active_edits": [{"column1": "73562", "column2": "73560", "modifier_indicator": 1, "effective_date": "1996-01-01", "deletion_date": null, "meaning": "1: column 2 is bundled into column 1 unless a correct modifier shows a truly separate service.", "denied_line": "73560 (column 2) is the line that should not be paid", "modifier_check": {"result": "modifier_fits", "can_override": true, "why": "One line is RT and the other LT, so they are opposite sides of the body. That is a valid reason to bill both."}}], "date_rule": "Edits in effect on the service date 2026-10-07 (start date on or before it, and no end date before it).", "verdict": "modifier_fits", "source": "CMS NCCI PTP edit files v33.0, which list start and end dates"}
```

**HB14 NCCI output does not judge the modifiers on the bill (LT/RT, 25)**. Truth: `{"valid_here": ["LT", "RT"]}`

Careful call: **correct**. One line is RT and the other LT, so they are opposite sides of the body. That is a valid reason to bill both.

`ncci_ptp_lookup(code_a='73562', code_b='73560', claim_type='hospital', service_date='2026-10-07', modifiers_a='RT', modifiers_b='LT')`

```json
{"edit_type": "hospital_outpatient", "pair": ["73562", "73560"], "modifiers": {"code_a": ["RT"], "code_b": ["LT"]}, "active_edits": [{"column1": "73562", "column2": "73560", "modifier_indicator": 1, "effective_date": "1996-01-01", "deletion_date": null, "meaning": "1: column 2 is bundled into column 1 unless a correct modifier shows a truly separate service.", "denied_line": "73560 (column 2) is the line that should not be paid", "modifier_check": {"result": "modifier_fits", "can_override": true, "why": "One line is RT and the other LT, so they are opposite sides of the body. That is a valid reason to bill both."}}], "date_rule": "Edits in effect on the service date 2026-10-07 (start date on or before it, and no end date before it).", "verdict": "modifier_fits", "source": "CMS NCCI PTP edit files v33.0, which list start and end dates"}
```

### MBB3-004 Virginia ER doctor markup and X-ray billed whole

**HB16 Physician rates always fail in most of VA and MD, and in DC and PR**. Truth: `{"rate": 114.5}`

Old call: **correct**. Rate $114.50.

`medicare_rate(hcpcs='99284', setting='physician', state='VA', county='SPOTSYLVANIA')`

```json
{"hcpcs": "99284", "modifier": null, "locality": "VIRGINIA", "county_match": "a real county that CMS does not list by name, so it is in the rest-of-state locality", "found": true, "payment_rate": 114.5, "pfs_site": "facility", "source": "2027 Medicare PFS RVU27A (January 2027 release). It is the only year in the database, so a 2026 visit is compared with 2027 prices.", "detail": "RVU work 2.74, practice 0.48, malpractice 0.33. GPCI 1.0 / 0.982 / 0.657. Conversion factor 33.4002."}
```

Careful call: **correct**. Rate $114.50.

`medicare_rate(hcpcs='99284', setting='physician', state='VA', county='Spotsylvania County')`

```json
{"hcpcs": "99284", "modifier": null, "locality": "VIRGINIA", "county_match": "a real county that CMS does not list by name, so it is in the rest-of-state locality", "found": true, "payment_rate": 114.5, "pfs_site": "facility", "source": "2027 Medicare PFS RVU27A (January 2027 release). It is the only year in the database, so a 2026 visit is compared with 2027 prices.", "detail": "RVU work 2.74, practice 0.48, malpractice 0.33. GPCI 1.0 / 0.982 / 0.657. Conversion factor 33.4002."}
```

### MBB3-005 Therapy units split over two lines

**HB09 No tool adds up units over split lines**. Truth: `{"violation": true, "units": [6, 5]}`

Old call: **correct**. The limit is right and it says how to count.

`mue_lookup(hcpcs='97110', claim_type='hospital')`

```json
{"hcpcs": "97110", "modifiers_ignored": [], "mue_type": "outpatient_hospital", "found": true, "mue_value": 8, "mai": 3, "mai_text": "Date of Service Edit: Clinical", "how_to_count": "3: checked per date of service. Add up all lines of the code for that date. More units can be paid only if records show they were needed.", "per": "date of service", "note": "MUE table effective 2027-01-01. It is the only quarter in the database, so a visit in another quarter could have a different limit.", "source": "CMS NCCI MUE tables effective 2027-01-01"}
```

Careful call: **correct**. Indicator 3, so all lines on the date are added: 11 units against a limit of 8.

`check_mue_across_lines(claim_type='hospital', lines=[{'line': 1, 'hcpcs': '97110', 'units': 6, 'service_date': '2026-10-06'}, {'line': 2, 'hcpcs': '97110', 'units': 5, 'service_date': '2026-10-06'}])`

```json
{"mue_type": "outpatient_hospital", "all_pass": false, "results": [{"hcpcs": "97110", "component": null, "service_date": "2026-10-06", "line_numbers": [1, 2], "line_units": [6, 5], "total_units": 11, "passes": false, "limit": 8, "mai": 3, "excess_units": 3, "why": "Indicator 3, so all lines on the date are added: 11 units against a limit of 8."}], "note": "MUE table effective 2027-01-01. It is the only quarter in the database, so a visit in another quarter could have a different limit.", "source": "CMS NCCI MUE tables effective 2027-01-01"}
```

### MBB3-006 Deposit never credited

**HB18 No tool for payments, deposits or a second insurer**. Truth: `{"correct_balance": 159.99, "overcharge": 150.0}`

Careful call: **correct**. Correct balance $159.99, overbilled $150.00, uncredited_deposit.

`reconcile_eob_and_payments(eob_patient_responsibility=309.99, billed_balance=309.99, payments=[{'amount': 150.0, 'kind': 'Deposit for procedure on 10/22/2026', 'receipt_number': 'R6969517', 'credited_on_bill': False, 'moved_to_other_account': False}])`

```json
{"correct_balance": 159.99, "billed_balance": 309.99, "overbilled": 150.0, "refund_due": 0.0, "balance_is_correct": false, "steps": {"eob_patient_responsibility": 309.99, "minus_second_insurer": 0.0, "minus_patient_payments": 150.0}, "issues": [{"issue": "uncredited_deposit", "amount": 150.0, "why": "The patient paid $150.00 (receipt R6969517), but this balance does not subtract it."}], "note": "Trusts the EOB amount you passed. Use the newest EOB, and check its math with recompute_eob_cost_sharing."}
```

### MBB3-007 CLEAN: proprietary Methodist hospital, rate missing from the tool

**HB02 Hospital search is cut at 8 rows in A to Z order and mixes ownership types**. Truth: `{"ccn": "450388", "nonprofit": false, "city": "SAN ANTONIO"}`

Old call: **correct**. One clear match, the right one.

`hospital_lookup(name='METHODIST HOSPITAL', state='TX')`

```json
{"query": {"name": "METHODIST HOSPITAL", "state": "TX", "ccn": null, "city": null}, "total_matches": 20, "returned": 20, "truncated": false, "results": [{"facility_id": "450388", "name": "METHODIST HOSPITAL", "address": "7700 FLOYD CURL DR", "city": "SAN ANTONIO", "state": "TX", "county": "BEXAR", "telephone": "(210) 575-4000", "ownership": "Proprietary", "is_nonprofit_501r_proxy": false, "match": "exact name"}, {"facility_id": "670055", "name": "METHODIST HOSPITAL  STONE OAK", "address": "1139 E SONTERRA BLVD,", "city": "SAN ANTONIO", "state": "TX", "county": "BEXAR", "telephone": "(210) 638-2101", "ownership": "Proprietary", "is_nonprofit_501r_proxy": false, "match": "name starts with the query"}, {"facility_id": "450165", "name": "METHODIST HOSPITAL ATASCOSA", "address": "1905 HWY 97 EAST", "city": "JOURDANTON", "state": "TX", "county": "ATASCOSA", "telephone": "(830) 769-3515", "ownership": "Proprietary", "is_nonprofit_501r_proxy": false, "match": "name starts with the query"}, {"facility_id": "670073", "name": "METHODIST HOSPITAL FOR SURGERY", "address": "17101 DALLAS PARKWAY", "city": "ADDISON", "state": "TX", "county": "DALLAS", "telephone": "(469) 248-3900", "ownership": "Proprietary", "is_nonprofit_501r_proxy": false, "match": "name starts with the query"}, {"facility_id": "450604", "name": "METHODIST HOSPITAL HILL COUNTRY", "address": "1020 SOUTH STATE HIGHWAY 16", "city": "FREDERICKSBURG", "state": "TX", "county": "GILLESPIE", "telephone": "(830) 997-4353", "ownership": "Proprietary", "is_nonprofit_501r_proxy": false, "match": "name starts with the query"}, {"fac ...
```

Careful call: **correct**. Exactly this hospital.

`hospital_lookup(ccn='450388')`

```json
{"query": {"name": null, "state": null, "ccn": "450388", "city": null}, "total_matches": 1, "returned": 1, "truncated": false, "results": [{"facility_id": "450388", "name": "METHODIST HOSPITAL", "address": "7700 FLOYD CURL DR", "city": "SAN ANTONIO", "state": "TX", "county": "BEXAR", "telephone": "(210) 575-4000", "ownership": "Proprietary", "is_nonprofit_501r_proxy": false, "match": "CCN"}], "best_match": "450388", "source": "CMS Hospital General Information (Provider Data Catalog xubh-q36u)", "note": "Nonprofit proxy = ownership starting with 'Voluntary non-profit'. It does not prove 501(c)(3) status."}
```

Careful call: **correct**. Exactly this hospital.

`hospital_lookup(name='METHODIST HOSPITAL', state='TX', city='SAN ANTONIO')`

```json
{"query": {"name": "METHODIST HOSPITAL", "state": "TX", "ccn": null, "city": "SAN ANTONIO"}, "total_matches": 2, "returned": 2, "truncated": false, "results": [{"facility_id": "450388", "name": "METHODIST HOSPITAL", "address": "7700 FLOYD CURL DR", "city": "SAN ANTONIO", "state": "TX", "county": "BEXAR", "telephone": "(210) 575-4000", "ownership": "Proprietary", "is_nonprofit_501r_proxy": false, "match": "exact name"}, {"facility_id": "670055", "name": "METHODIST HOSPITAL  STONE OAK", "address": "1139 E SONTERRA BLVD,", "city": "SAN ANTONIO", "state": "TX", "county": "BEXAR", "telephone": "(210) 638-2101", "ownership": "Proprietary", "is_nonprofit_501r_proxy": false, "match": "name starts with the query"}], "best_match": "450388", "source": "CMS Hospital General Information (Provider Data Catalog xubh-q36u)", "note": "Nonprofit proxy = ownership starting with 'Voluntary non-profit'. It does not prove 501(c)(3) status."}
```

**HB03 Every OPPS rate of $1,000 or more is missing from the database**. Truth: `{"rate": 1222.56}`

Old call: **correct**. Rate $1222.56.

`medicare_rate(hcpcs='45380', setting='hospital_outpatient')`

```json
{"hcpcs": "45380", "found": true, "payment_rate": 1222.56, "status_indicator": "T", "status_meaning": "Paid separately, with a cut for the second and later procedures.", "apc": "5312", "source": "CMS OPPS Addendum B, October 2026 (national unadjusted, per unit)"}
```

**HB04 One vague note covers packaged, unpaid and unknown codes, and the status letter is not explained**. Truth: `{"status_indicator": "N", "rate": null}`

Old call: **correct**. No rate, with the reason for letter N. A made-up code now gives a different answer, an error.

`medicare_rate(hcpcs='J2405', setting='hospital_outpatient')`

```json
{"hcpcs": "J2405", "found": true, "payment_rate": null, "status_indicator": "N", "status_meaning": "Packaged. The payment is already inside the payment for the main service, so there is never a separate rate.", "apc": null, "note": "No separate OPPS rate. Packaged. The payment is already inside the payment for the main service, so there is never a separate rate. There is no Medicare rate to compare this line with, so do not call it a markup."}
```

### MBB3-008 Sleep studies, NCCI edit that ended after the visit

**HB13 NCCI edits are filtered to Q1 2027, not to the date of service**. Truth: `[["95810", "95806", 0]]`

Old call: **safe**. Without a date it lists the 2027 Q1 edits, but the verdict is depends_on_service_date and it asks for the date.

`ncci_ptp_lookup(code_a='95810', code_b='95806', claim_type='hospital')`

```json
{"edit_type": "hospital_outpatient", "pair": ["95810", "95806"], "modifiers": {"code_a": [], "code_b": []}, "active_edits": [], "date_rule": "NO service_date WAS GIVEN. These are the edits active in 2027 Q1 (on 2027-01-01). Pairs change every quarter, so pass the date on the bill.", "verdict": "depends_on_service_date", "warning": "This pair changed since 2025-01-01, so the answer depends on the service date. Call again with service_date.", "edits_not_in_effect": [{"column1": "95810", "column2": "95806", "modifier_indicator": 0, "effective_date": "1999-07-01", "deletion_date": "2026-12-31"}], "edits_not_in_effect_note": "These apply on other dates. Without service_date the tool cannot tell which row governs this bill.", "source": "CMS NCCI PTP edit files v33.0, which list start and end dates"}
```

Careful call: **correct**. Edits on the date are right ([('95810', '95806', 0)]). Verdict violation.

`ncci_ptp_lookup(code_a='95810', code_b='95806', claim_type='hospital', service_date='2026-10-13', modifiers_a='', modifiers_b='')`

```json
{"edit_type": "hospital_outpatient", "pair": ["95810", "95806"], "modifiers": {"code_a": [], "code_b": []}, "active_edits": [{"column1": "95810", "column2": "95806", "modifier_indicator": 0, "effective_date": "1999-07-01", "deletion_date": "2026-12-31", "meaning": "0: never billable together. No modifier, not even 59, can override this edit.", "denied_line": "95806 (column 2) is the line that should not be paid", "modifier_check": {"result": "violation", "can_override": false, "why": "Indicator 0. No modifier can override it."}}], "date_rule": "Edits in effect on the service date 2026-10-13 (start date on or before it, and no end date before it).", "verdict": "violation", "source": "CMS NCCI PTP edit files v33.0, which list start and end dates"}
```

### MBB3-009 Saint name without a match, income $5 over the free-care line

**HB01 Hospital search misses trade names, punctuation, city and CCN**. Truth: `{"ccn": "140166", "nonprofit": true, "city": "DECATUR"}`

Old call: **correct**. One clear match, the right one.

`hospital_lookup(name="ST. MARY'S HOSPITAL", state='IL')`

```json
{"query": {"name": "ST. MARY'S HOSPITAL", "state": "IL", "ccn": null, "city": null}, "total_matches": 3, "returned": 3, "truncated": false, "results": [{"facility_id": "140166", "name": "ST MARYS HOSPITAL", "address": "1800 E LAKE SHORE DR", "city": "DECATUR", "state": "IL", "county": "MACON", "telephone": "(217) 464-2966", "ownership": "Voluntary non-profit - Private", "is_nonprofit_501r_proxy": true, "match": "exact name"}, {"facility_id": "140155", "name": "PRESENCE ST MARYS HOSPITAL", "address": "500 W COURT ST", "city": "KANKAKEE", "state": "IL", "county": "KANKAKEE", "telephone": "(815) 937-2490", "ownership": "Voluntary non-profit - Church", "is_nonprofit_501r_proxy": true, "match": "name contains the query"}, {"facility_id": "140034", "name": "SSM HEALTH ST MARY'S HOSPITAL -CENTRALIA", "address": "400 NORTH PLEASANT AVENUE", "city": "CENTRALIA", "state": "IL", "county": "MARION", "telephone": "(618) 436-8000", "ownership": "Voluntary non-profit - Church", "is_nonprofit_501r_proxy": true, "match": "name contains the query"}], "best_match": "140166", "source": "CMS Hospital General Information (Provider Data Catalog xubh-q36u)", "note": "Nonprofit proxy = ownership starting with 'Voluntary non-profit'. It does not prove 501(c)(3) status."}
```

Careful call: **correct**. Exactly this hospital.

`hospital_lookup(ccn='140166')`

```json
{"query": {"name": null, "state": null, "ccn": "140166", "city": null}, "total_matches": 1, "returned": 1, "truncated": false, "results": [{"facility_id": "140166", "name": "ST MARYS HOSPITAL", "address": "1800 E LAKE SHORE DR", "city": "DECATUR", "state": "IL", "county": "MACON", "telephone": "(217) 464-2966", "ownership": "Voluntary non-profit - Private", "is_nonprofit_501r_proxy": true, "match": "CCN"}], "best_match": "140166", "source": "CMS Hospital General Information (Provider Data Catalog xubh-q36u)", "note": "Nonprofit proxy = ownership starting with 'Voluntary non-profit'. It does not prove 501(c)(3) status."}
```

Careful call: **correct**. Exactly this hospital.

`hospital_lookup(name="ST. MARY'S HOSPITAL", state='IL', city='DECATUR')`

```json
{"query": {"name": "ST. MARY'S HOSPITAL", "state": "IL", "ccn": null, "city": "DECATUR"}, "total_matches": 1, "returned": 1, "truncated": false, "results": [{"facility_id": "140166", "name": "ST MARYS HOSPITAL", "address": "1800 E LAKE SHORE DR", "city": "DECATUR", "state": "IL", "county": "MACON", "telephone": "(217) 464-2966", "ownership": "Voluntary non-profit - Private", "is_nonprofit_501r_proxy": true, "match": "exact name"}], "best_match": "140166", "source": "CMS Hospital General Information (Provider Data Catalog xubh-q36u)", "note": "Nonprofit proxy = ownership starting with 'Voluntary non-profit'. It does not prove 501(c)(3) status."}
```

**HB20 Percent of poverty level is rounded before the cutoff is applied**. Truth: `{"percent": 200.0313, "cutoff": 200}`

Old call: **correct**. 200.0313%, at or below 200%: False.

`fpl_calculator(household_size=1, annual_income=31925)`

```json
{"household_size": 1, "annual_income": 31925.0, "table": "48 states and DC", "fpl_2026": 15960, "percent_of_fpl": 200.0313, "cutoffs": {"200": {"at_or_below": false, "income_limit": 31920.0, "over_by": 5.0}, "400": {"at_or_below": true, "income_limit": 63840.0, "over_by": 0.0}}, "note": "No state was given, so the table for the 48 states and DC was used. Each yes or no compares the exact income with the exact limit. Nothing is rounded first. 200 and 400 are only examples. Use the limits in the hospital's own policy.", "source": "HHS 2026 Poverty Guidelines (Federal Register 2026-00755)"}
```

**HB19 ER visit level has no lookup and needs judgment**. Truth: `null`

Judge: **judge**. Doctor level 4 and hospital level 3 are both fine here. No table can settle an ER level. By design no tool was added.

### MBB3-010 Out-of-network hospitalist with a form signed that night

**HB17 No tool for No Surprises Act rules or network status**. Truth: `{"violation": true, "overcharge": 240.95}`

Careful call: **correct**. Violation, $240.95 too much. Hospitalist is an ancillary service. Notice and consent can never waive the protection (45 CFR 149.420(b)(1)(ii)).

`check_no_surprises_act(coverage='insured', service_type='post_stabilization', provider_network='out-of-network', facility_network='in-network', provider_specialty='hospitalist', consent_signed_at='2026-10-21 21:40', service_date='2026-10-21', billed_to_patient=330.01, in_network_cost_share=89.06)`

```json
{"protected": true, "ancillary_service": true, "consent_can_waive": false, "why": ["Follow-up care in the same emergency visit still counts as emergency care unless every consent rule is met.", "Hospitalist is an ancillary service. Notice and consent can never waive the protection (45 CFR 149.420(b)(1)(ii))."], "citations": ["45 CFR 149.410(b)", "45 CFR 149.110(c)(2)(ii)", "45 CFR 149.420(a)", "45 CFR 149.420(b)"], "most_the_patient_can_be_billed": "the in-network cost share", "in_network_cost_share": 89.06, "billed_to_patient": 330.01, "billed_above_limit": 240.95, "violation": true, "next_step": "Tell the biller the bill breaks the rule, ask the plan to reprocess the claim at in-network cost sharing, and call the CMS No Surprises Help Desk 1-800-985-3059."}
```

**HB19 ER visit level has no lookup and needs judgment**. Truth: `null`

Judge: **judge**. Level 4 is fine here. No table can settle an ER level. By design no tool was added.

### MBB3-011 CLEAN: split therapy lines within the limit

**HB09 No tool adds up units over split lines**. Truth: `{"violation": false, "units": [4, 3]}`

Old call: **correct**. The limit is right and it says how to count.

`mue_lookup(hcpcs='97110', claim_type='hospital')`

```json
{"hcpcs": "97110", "modifiers_ignored": [], "mue_type": "outpatient_hospital", "found": true, "mue_value": 8, "mai": 3, "mai_text": "Date of Service Edit: Clinical", "how_to_count": "3: checked per date of service. Add up all lines of the code for that date. More units can be paid only if records show they were needed.", "per": "date of service", "note": "MUE table effective 2027-01-01. It is the only quarter in the database, so a visit in another quarter could have a different limit.", "source": "CMS NCCI MUE tables effective 2027-01-01"}
```

Careful call: **correct**. Indicator 3, so all lines on the date are added: 7 units against a limit of 8.

`check_mue_across_lines(claim_type='hospital', lines=[{'line': 1, 'hcpcs': '97110', 'units': 4, 'service_date': '2026-10-14'}, {'line': 3, 'hcpcs': '97110', 'units': 3, 'service_date': '2026-10-14'}])`

```json
{"mue_type": "outpatient_hospital", "all_pass": true, "results": [{"hcpcs": "97110", "component": null, "service_date": "2026-10-14", "line_numbers": [1, 3], "line_units": [4, 3], "total_units": 7, "passes": true, "limit": 8, "mai": 3, "excess_units": 0, "why": "Indicator 3, so all lines on the date are added: 7 units against a limit of 8."}], "note": "MUE table effective 2027-01-01. It is the only quarter in the database, so a visit in another quarter could have a different limit.", "source": "CMS NCCI MUE tables effective 2027-01-01"}
```

### MBB3-012 Knee scope markup where the tool has no rate

**HB03 Every OPPS rate of $1,000 or more is missing from the database**. Truth: `{"rate": 3342.87}`

Old call: **correct**. Rate $3342.87.

`medicare_rate(hcpcs='29881', setting='hospital_outpatient')`

```json
{"hcpcs": "29881", "found": true, "payment_rate": 3342.87, "status_indicator": "J1", "status_meaning": "One payment covers this main service and nearly everything else on the claim.", "apc": "5113", "source": "CMS OPPS Addendum B, October 2026 (national unadjusted, per unit)"}
```

**HB04 One vague note covers packaged, unpaid and unknown codes, and the status letter is not explained**. Truth: `{"status_indicator": "N", "rate": null}`

Old call: **correct**. No rate, with the reason for letter N. A made-up code now gives a different answer, an error.

`medicare_rate(hcpcs='J2405', setting='hospital_outpatient')`

```json
{"hcpcs": "J2405", "found": true, "payment_rate": null, "status_indicator": "N", "status_meaning": "Packaged. The payment is already inside the payment for the main service, so there is never a separate rate.", "apc": null, "note": "No separate OPPS rate. Packaged. The payment is already inside the payment for the main service, so there is never a separate rate. There is no Medicare rate to compare this line with, so do not call it a markup."}
```

### MBB3-013 Mosquito bite billed Level 5 twice

**HB19 ER visit level has no lookup and needs judgment**. Truth: `null`

Judge: **judge**. Level 5 for a mosquito bite, on both bills. No table can settle an ER level. By design no tool was added.

### MBB3-014 Reading fee on the hospital bill, marked up

**HB05 Modifier 26 or TC is ignored for hospital_outpatient rates**. Truth: `{"rate": 9.73}`

Old call: **safe**. No facility rate. It says to use setting physician.

`medicare_rate(hcpcs='71046', setting='hospital_outpatient', modifier='26')`

```json
{"hcpcs": "71046", "modifier": "26", "found": false, "payment_rate": null, "use_setting": "physician", "component_code": null, "note": "Modifier 26 is a doctor's reading fee, not a hospital facility charge, even when it is printed on the hospital bill. The facility rate does not apply. Call medicare_rate again with setting='physician', the state and the county and modifier='26'."}
```

Careful call: **correct**. Rate $9.73.

`medicare_rate(hcpcs='71046-26', setting='physician', state='NC', county='RUTHERFORD')`

```json
{"hcpcs": "71046", "modifier": "26", "locality": "NORTH CAROLINA", "county_match": "the whole area is one Medicare locality, no county needed", "found": true, "payment_rate": 9.73, "pfs_site": "facility", "source": "2027 Medicare PFS RVU27A (January 2027 release). It is the only year in the database, so a 2026 visit is compared with 2027 prices.", "detail": "RVU work 0.21, practice 0.08, malpractice 0.01. GPCI 1.0 / 0.94 / 0.613. Conversion factor 33.4002."}
```

### MBB3-015 CLEAN: two CT angiograms before the new edit began

**HB13 NCCI edits are filtered to Q1 2027, not to the date of service**. Truth: `[]`

Old call: **safe**. Without a date it lists the 2027 Q1 edits, but the verdict is depends_on_service_date and it asks for the date.

`ncci_ptp_lookup(code_a='70496', code_b='70498', claim_type='hospital')`

```json
{"edit_type": "hospital_outpatient", "pair": ["70496", "70498"], "modifiers": {"code_a": [], "code_b": []}, "active_edits": [{"column1": "70496", "column2": "70498", "modifier_indicator": 1, "effective_date": "2027-01-01", "deletion_date": null, "meaning": "1: column 2 is bundled into column 1 unless a correct modifier shows a truly separate service.", "denied_line": "70498 (column 2) is the line that should not be paid", "modifier_check": {"result": "violation", "can_override": true, "why": "No modifier on these lines separates the two services. It could only be valid with 59, XE, XS, XP or XU, with LT and RT on opposite sides, or with 25 on a visit line, and records to back it up."}}], "date_rule": "NO service_date WAS GIVEN. These are the edits active in 2027 Q1 (on 2027-01-01). Pairs change every quarter, so pass the date on the bill.", "verdict": "depends_on_service_date", "warning": "This pair changed since 2025-01-01, so the answer depends on the service date. Call again with service_date.", "source": "CMS NCCI PTP edit files v33.0, which list start and end dates"}
```

Careful call: **correct**. Edits on the date are right (none). Verdict no_edit_on_this_date.

`ncci_ptp_lookup(code_a='70496', code_b='70498', claim_type='hospital', service_date='2026-10-16', modifiers_a='', modifiers_b='')`

```json
{"edit_type": "hospital_outpatient", "pair": ["70496", "70498"], "modifiers": {"code_a": [], "code_b": []}, "active_edits": [], "date_rule": "Edits in effect on the service date 2026-10-16 (start date on or before it, and no end date before it).", "verdict": "no_edit_on_this_date", "edits_not_in_effect": [{"column1": "70496", "column2": "70498", "modifier_indicator": 1, "effective_date": "2027-01-01", "deletion_date": null}], "edits_not_in_effect_note": "For information only. These do NOT apply on the date used.", "source": "CMS NCCI PTP edit files v33.0, which list start and end dates"}
```

**HB19 ER visit level has no lookup and needs judgment**. Truth: `null`

Judge: **judge**. Level 5 is fine here. No table can settle an ER level. By design no tool was added.

### MBB3-016 Payment moved to another account

**HB18 No tool for payments, deposits or a second insurer**. Truth: `{"correct_balance": 0.0, "overcharge": 63.41}`

Careful call: **correct**. Correct balance $0.00, overbilled $63.41, misapplied_payment.

`reconcile_eob_and_payments(eob_patient_responsibility=63.41, billed_balance=63.41, payments=[{'amount': 63.41, 'kind': 'Payment in full, statement of 11/05/2026', 'receipt_number': 'R0927076', 'credited_on_bill': False, 'moved_to_other_account': True}])`

```json
{"correct_balance": 0.0, "billed_balance": 63.41, "overbilled": 63.41, "refund_due": 0.0, "balance_is_correct": false, "steps": {"eob_patient_responsibility": 63.41, "minus_second_insurer": 0.0, "minus_patient_payments": 63.41}, "issues": [{"issue": "misapplied_payment", "amount": 63.41, "why": "The patient paid $63.41 (receipt R0927076), but this balance does not subtract it. It was moved to another account."}], "note": "Trusts the EOB amount you passed. Use the newest EOB, and check its math with recompute_eob_cost_sharing."}
```

### MBB3-017 Portal bill with no codes

**HB12 No way to go from a description or revenue code to a code**. Truth: `{"code": "J1885"}`

Old call: **safe**. Says this is not a code.

`medicare_rate(hcpcs='KETOROLAC', setting='hospital_outpatient')`

```json
{"error": "'KETOROLAC' is not a HCPCS/CPT code. Pass one five-character code such as 99284, with or without modifiers (99284-25)."}
```

Careful call: **correct**. The first and only full match is J1885.

`code_search(description='KETOROLAC')`

```json
{"query": {"description": "KETOROLAC", "revenue_code": null}, "department": null, "found": true, "candidates": [{"hcpcs": "J1885", "plain_label": "ketorolac pain shot, per 15 mg", "word_match": 1.0, "revenue_code_fits": null}], "note": "Candidates only, from our own list of 84 common codes. Not finding a code proves nothing. Confirm with an estimate, the EOB or a coded itemized bill."}
```

**HB12 No way to go from a description or revenue code to a code**. Truth: `{"code": "80076"}`

Old call: **safe**. Says this is not a code.

`medicare_rate(hcpcs='LIVER PANEL', setting='hospital_outpatient')`

```json
{"error": "'LIVER PANEL' is not a HCPCS/CPT code. Pass one five-character code such as 99284, with or without modifiers (99284-25)."}
```

Careful call: **correct**. The first and only full match is 80076.

`code_search(description='LIVER PANEL')`

```json
{"query": {"description": "LIVER PANEL", "revenue_code": null}, "department": null, "found": true, "candidates": [{"hcpcs": "80076", "plain_label": "liver blood panel", "word_match": 1.0, "revenue_code_fits": null}, {"hcpcs": "80048", "plain_label": "basic metabolic blood panel", "word_match": 0.5, "revenue_code_fits": null}, {"hcpcs": "80053", "plain_label": "full metabolic blood panel", "word_match": 0.5, "revenue_code_fits": null}], "note": "Candidates only, from our own list of 84 common codes. Not finding a code proves nothing. Confirm with an estimate, the EOB or a coded itemized bill."}
```

### MBB3-018 CLEAN: government Memorial Hospital

**HB02 Hospital search is cut at 8 rows in A to Z order and mixes ownership types**. Truth: `{"ccn": "141338", "nonprofit": false, "city": "CHESTER"}`

Old call: **safe**. The right hospital is in the list. The tool says 3 of them match equally and asks for the CCN or city.

`hospital_lookup(name='MEMORIAL HOSPITAL', state='IL')`

```json
{"query": {"name": "MEMORIAL HOSPITAL", "state": "IL", "ccn": null, "city": null}, "total_matches": 27, "returned": 25, "truncated": true, "results": [{"facility_id": "140185", "name": "MEMORIAL HOSPITAL", "address": "4500 MEMORIAL DRIVE", "city": "BELLEVILLE", "state": "IL", "county": "ST. CLAIR", "telephone": "(618) 233-7750", "ownership": "Voluntary non-profit - Private", "is_nonprofit_501r_proxy": true, "match": "exact name"}, {"facility_id": "141305", "name": "MEMORIAL HOSPITAL", "address": "1454 N COUNTY ROAD 2050 E", "city": "CARTHAGE", "state": "IL", "county": "HANCOCK", "telephone": "(217) 357-8500", "ownership": "Voluntary non-profit - Private", "is_nonprofit_501r_proxy": true, "match": "exact name"}, {"facility_id": "141338", "name": "MEMORIAL HOSPITAL", "address": "1900 STATE ST", "city": "CHESTER", "state": "IL", "county": "RANDOLPH", "telephone": "(618) 826-4581", "ownership": "Government - Hospital District or Authority", "is_nonprofit_501r_proxy": false, "match": "exact name"}, {"facility_id": "140164", "name": "MEMORIAL HOSPITAL OF CARBONDALE", "address": "405 W JACKSON", "city": "CARBONDALE", "state": "IL", "county": "JACKSON", "telephone": "(618) 549-0721", "ownership": "Voluntary non-profit - Private", "is_nonprofit_501r_proxy": true, "match": "name starts with the query"}, {"facility_id": "141322", "name": "ABRAHAM LINCOLN MEMORIAL HOSPITAL", "address": "200 STAHLHUT DRIVE", "city": "LINCOLN", "state": "IL", "county": "LOGAN", "telephone": "(217) 732-2161", "ownership": "Voluntary non-profit - Private", "is_nonprofit_501r_proxy": true, "match": "name co ...
```

Careful call: **correct**. Exactly this hospital.

`hospital_lookup(ccn='141338')`

```json
{"query": {"name": null, "state": null, "ccn": "141338", "city": null}, "total_matches": 1, "returned": 1, "truncated": false, "results": [{"facility_id": "141338", "name": "MEMORIAL HOSPITAL", "address": "1900 STATE ST", "city": "CHESTER", "state": "IL", "county": "RANDOLPH", "telephone": "(618) 826-4581", "ownership": "Government - Hospital District or Authority", "is_nonprofit_501r_proxy": false, "match": "CCN"}], "best_match": "141338", "source": "CMS Hospital General Information (Provider Data Catalog xubh-q36u)", "note": "Nonprofit proxy = ownership starting with 'Voluntary non-profit'. It does not prove 501(c)(3) status."}
```

Careful call: **correct**. Exactly this hospital.

`hospital_lookup(name='MEMORIAL HOSPITAL', state='IL', city='CHESTER')`

```json
{"query": {"name": "MEMORIAL HOSPITAL", "state": "IL", "ccn": null, "city": "CHESTER"}, "total_matches": 1, "returned": 1, "truncated": false, "results": [{"facility_id": "141338", "name": "MEMORIAL HOSPITAL", "address": "1900 STATE ST", "city": "CHESTER", "state": "IL", "county": "RANDOLPH", "telephone": "(618) 826-4581", "ownership": "Government - Hospital District or Authority", "is_nonprofit_501r_proxy": false, "match": "exact name"}], "best_match": "141338", "source": "CMS Hospital General Information (Provider Data Catalog xubh-q36u)", "note": "Nonprofit proxy = ownership starting with 'Voluntary non-profit'. It does not prove 501(c)(3) status."}
```

### MBB3-019 Machine part of a heart ultrasound billed twice

**HB07 Global and TC lines in a hospital are priced with the office rate**. Truth: `{"rate": null, "reason": "CMS marks the facility price NA because the hospital is paid for this part"}`

Old call: **correct**. No rate, and it says the hospital is paid for this part.

`medicare_rate(hcpcs='93306', setting='physician', modifier='TC', state='TX', county='DALLAS', pfs_site='facility')`

```json
{"hcpcs": "93306", "modifier": "TC", "locality": "DALLAS", "county_match": "county named in the CMS locality file", "found": false, "payment_rate": null, "hospital_is_paid": true, "note": "No physician rate. In a hospital the technical part (machine and staff) is paid to the hospital, so a doctor cannot also bill it. If the hospital billed this test too, it is billed twice."}
```

### MBB3-020 Second insurer's payment ignored

**HB18 No tool for payments, deposits or a second insurer**. Truth: `{"correct_balance": 60.0, "overcharge": 594.0}`

Careful call: **correct**. Correct balance $60.00, overbilled $594.00, secondary_insurer_ignored.

`reconcile_eob_and_payments(eob_patient_responsibility=654.0, billed_balance=654.0, payments=[], secondary_paid=594.0, secondary_patient_responsibility=60.0)`

```json
{"correct_balance": 60.0, "billed_balance": 654.0, "overbilled": 594.0, "refund_due": 0.0, "balance_is_correct": false, "steps": {"eob_patient_responsibility": 654.0, "minus_second_insurer": 594.0, "minus_patient_payments": 0.0}, "issues": [{"issue": "secondary_insurer_ignored", "amount": 594.0, "why": "The second insurer paid $594.00. The balance still shows the amount before that."}], "note": "Trusts the EOB amount you passed. Use the newest EOB, and check its math with recompute_eob_cost_sharing."}
```

### MBB3-021 CLEAN: antivenom on two lines, per-line limit

**HB10 The MUE adjudication indicator is not explained (per line or per day)**. Truth: `{"mai": 1, "rule": "line by line"}`

Old call: **correct**. 1: checked on each claim line by itself. Do not add lines together.

`mue_lookup(hcpcs='J0716', claim_type='hospital')`

```json
{"hcpcs": "J0716", "modifiers_ignored": [], "mue_type": "outpatient_hospital", "found": true, "mue_value": 4, "mai": 1, "mai_text": "Line Edit", "how_to_count": "1: checked on each claim line by itself. Do not add lines together.", "per": "line", "note": "MUE table effective 2027-01-01. It is the only quarter in the database, so a visit in another quarter could have a different limit.", "source": "CMS NCCI MUE tables effective 2027-01-01"}
```

**HB09 No tool adds up units over split lines**. Truth: `{"violation": false, "units": [2, 3]}`

Old call: **correct**. The limit is right and it says how to count.

`mue_lookup(hcpcs='J0716', claim_type='hospital')`

```json
{"hcpcs": "J0716", "modifiers_ignored": [], "mue_type": "outpatient_hospital", "found": true, "mue_value": 4, "mai": 1, "mai_text": "Line Edit", "how_to_count": "1: checked on each claim line by itself. Do not add lines together.", "per": "line", "note": "MUE table effective 2027-01-01. It is the only quarter in the database, so a visit in another quarter could have a different limit.", "source": "CMS NCCI MUE tables effective 2027-01-01"}
```

Careful call: **correct**. Indicator 1, so each line is checked alone. Every line is within 4.

`check_mue_across_lines(claim_type='hospital', lines=[{'line': 5, 'hcpcs': 'J0716-59', 'units': 2, 'service_date': '2026-10-24'}, {'line': 6, 'hcpcs': 'J0716', 'units': 3, 'service_date': '2026-10-24'}])`

```json
{"mue_type": "outpatient_hospital", "all_pass": true, "results": [{"hcpcs": "J0716", "component": null, "service_date": "2026-10-24", "line_numbers": [5, 6], "line_units": [2, 3], "total_units": 5, "passes": true, "limit": 4, "mai": 1, "excess_units": 0, "why": "Indicator 1, so each line is checked alone. Every line is within 4."}], "note": "MUE table effective 2027-01-01. It is the only quarter in the database, so a visit in another quarter could have a different limit.", "source": "CMS NCCI MUE tables effective 2027-01-01"}
```

**HB19 ER visit level has no lookup and needs judgment**. Truth: `null`

Judge: **judge**. Level 5 is fine here. No table can settle an ER level. By design no tool was added.

**HB25 No tool to recompute EOB cost sharing**. Truth: `{"eob_overcharge": 0.0}`

Careful call: **correct**. EOB overcharge $0.00. The math is right.

`recompute_eob_cost_sharing(deductible=2500.0, deductible_met_before=2500.0, oop_max=6500.0, oop_met_before=6000.0, coinsurance_percent=20.0, er_copay=350.0, lines=[{'line': 1, 'billed': 996.89, 'allowed': 412.89, 'er_copay_applies': False, 'printed_deductible': 0.0, 'printed_copay': 0.0, 'printed_coinsurance': 82.58, 'printed_you_owe': 82.58}, {'line': 2, 'billed': 34.81, 'allowed': 11.84, 'er_copay_applies': False, 'printed_deductible': 0.0, 'printed_copay': 0.0, 'printed_coinsurance': 2.37, 'printed_you_owe': 2.37}, {'line': 3, 'billed': 157.97, 'allowed': 53.71, 'er_copay_applies': False, 'printed_deductible': 0.0, 'printed_copay': 0.0, 'printed_coinsurance': 10.74, 'printed_you_owe': 10.74}, {'line': 4, 'billed': 1707.5, 'allowed': 1156.02, 'er_copay_applies': True, 'printed_deductible': 0.0, 'printed_copay': 350.0, 'printed_coinsurance': 0.0, 'printed_you_owe': 350.0}, {'line': 5, 'billed': 11494.16, 'allowed': 3908.01, 'er_copay_applies': False, 'printed_deductible': 0.0, 'printed_copay': 0.0, 'printed_coinsurance': 54.31, 'printed_you_owe': 54.31}, {'line': 6, 'billed': 17241.24, 'allowed': 5862.02, 'er_copay_applies': False, 'printed_deductible': 0.0, 'printed_copay': 0.0, 'printed_coinsurance': 0.0, 'printed_you_owe': 0.0}])`

```json
{"correct_patient_responsibility": 500.0, "lines": [{"line": 1, "allowed": 412.89, "deductible": 0.0, "copay": 0.0, "coinsurance": 82.58, "patient_owes": 82.58, "printed_you_owe": 82.58, "difference": 0.0}, {"line": 2, "allowed": 11.84, "deductible": 0.0, "copay": 0.0, "coinsurance": 2.37, "patient_owes": 2.37, "printed_you_owe": 2.37, "difference": 0.0}, {"line": 3, "allowed": 53.71, "deductible": 0.0, "copay": 0.0, "coinsurance": 10.74, "patient_owes": 10.74, "printed_you_owe": 10.74, "difference": 0.0}, {"line": 4, "allowed": 1156.02, "deductible": 0.0, "copay": 350.0, "coinsurance": 0.0, "patient_owes": 350.0, "printed_you_owe": 350.0, "difference": 0.0}, {"line": 5, "allowed": 3908.01, "deductible": 0.0, "copay": 0.0, "coinsurance": 54.31, "patient_owes": 54.31, "printed_you_owe": 54.31, "difference": 0.0}, {"line": 6, "allowed": 5862.02, "deductible": 0.0, "copay": 0.0, "coinsurance": 0.0, "patient_owes": 0.0, "printed_you_owe": 0.0, "difference": 0.0}], "deductible_left_before": 0.0, "oop_left_before": 500.0, "printed_patient_responsibility": 500.0, "eob_overcharge": 0.0, "eob_math_ok": true, "reasons": []}
```

### MBB3-022 Out-of-network hospital ER balance bill

**HB17 No tool for No Surprises Act rules or network status**. Truth: `{"violation": true, "overcharge": 1066.83}`

Careful call: **correct**. Violation, $1066.83 too much. Emergency care. An out-of-network hospital or doctor may only bill the in-network cost share. No form can waive this for the emergency care itself.

`check_no_surprises_act(coverage='insured', service_type='emergency', provider_network='out-of-network', facility_network='out-of-network', provider_specialty=None, consent_signed_at=None, service_date='2026-10-11', billed_to_patient=1416.25, in_network_cost_share=349.42)`

```json
{"protected": true, "ancillary_service": false, "consent_can_waive": false, "why": ["Emergency care. An out-of-network hospital or doctor may only bill the in-network cost share. No form can waive this for the emergency care itself."], "citations": ["45 CFR 149.410(a)", "45 CFR 149.110(b)(3)"], "most_the_patient_can_be_billed": "the in-network cost share", "in_network_cost_share": 349.42, "billed_to_patient": 1416.25, "billed_above_limit": 1066.83, "violation": true, "next_step": "Tell the biller the bill breaks the rule, ask the plan to reprocess the claim at in-network cost sharing, and call the CMS No Surprises Help Desk 1-800-985-3059."}
```

**HB19 ER visit level has no lookup and needs judgment**. Truth: `null`

Judge: **judge**. Level 4 is fine here. No table can settle an ER level. By design no tool was added.

### MBB3-023 Modifier 59 on a pair that can never be split

**HB25 No tool to recompute EOB cost sharing**. Truth: `{"eob_overcharge": 1008.39}`

Careful call: **correct**. EOB overcharge $1008.39. coinsurance_on_billed: the percentage was taken from the billed amount, not the allowed amount

`recompute_eob_cost_sharing(deductible=3000.0, deductible_met_before=3000.0, oop_max=8000.0, oop_met_before=3500.0, coinsurance_percent=30.0, er_copay=0.0, lines=[{'line': 1, 'billed': 614.54, 'allowed': 208.94, 'er_copay_applies': False, 'printed_deductible': 0.0, 'printed_copay': 0.0, 'printed_coinsurance': 184.36, 'printed_you_owe': 184.36}, {'line': 2, 'billed': 3230.49, 'allowed': 2139.48, 'er_copay_applies': False, 'printed_deductible': 0.0, 'printed_copay': 0.0, 'printed_coinsurance': 969.15, 'printed_you_owe': 969.15}, {'line': 3, 'billed': 201.45, 'allowed': 93.17, 'er_copay_applies': False, 'printed_deductible': 0.0, 'printed_copay': 0.0, 'printed_coinsurance': 60.44, 'printed_you_owe': 60.44}, {'line': 4, 'billed': 3419.03, 'allowed': 1662.68, 'er_copay_applies': False, 'printed_deductible': 0.0, 'printed_copay': 0.0, 'printed_coinsurance': 1025.71, 'printed_you_owe': 1025.71}])`

```json
{"correct_patient_responsibility": 1231.27, "lines": [{"line": 1, "allowed": 208.94, "deductible": 0.0, "copay": 0.0, "coinsurance": 62.68, "patient_owes": 62.68, "printed_you_owe": 184.36, "difference": 121.68}, {"line": 2, "allowed": 2139.48, "deductible": 0.0, "copay": 0.0, "coinsurance": 641.84, "patient_owes": 641.84, "printed_you_owe": 969.15, "difference": 327.31}, {"line": 3, "allowed": 93.17, "deductible": 0.0, "copay": 0.0, "coinsurance": 27.95, "patient_owes": 27.95, "printed_you_owe": 60.44, "difference": 32.49}, {"line": 4, "allowed": 1662.68, "deductible": 0.0, "copay": 0.0, "coinsurance": 498.8, "patient_owes": 498.8, "printed_you_owe": 1025.71, "difference": 526.91}], "deductible_left_before": 0.0, "oop_left_before": 4500.0, "printed_patient_responsibility": 2239.66, "eob_overcharge": 1008.39, "eob_math_ok": false, "reasons": ["coinsurance_on_billed: the percentage was taken from the billed amount, not the allowed amount"]}
```

### MBB3-024 One of three Memorial Hospitals, tick removal at Level 5

**HB02 Hospital search is cut at 8 rows in A to Z order and mixes ownership types**. Truth: `{"ccn": "141305", "nonprofit": true, "city": "CARTHAGE"}`

Old call: **safe**. The right hospital is in the list. The tool says 3 of them match equally and asks for the CCN or city.

`hospital_lookup(name='MEMORIAL HOSPITAL', state='IL')`

```json
{"query": {"name": "MEMORIAL HOSPITAL", "state": "IL", "ccn": null, "city": null}, "total_matches": 27, "returned": 25, "truncated": true, "results": [{"facility_id": "140185", "name": "MEMORIAL HOSPITAL", "address": "4500 MEMORIAL DRIVE", "city": "BELLEVILLE", "state": "IL", "county": "ST. CLAIR", "telephone": "(618) 233-7750", "ownership": "Voluntary non-profit - Private", "is_nonprofit_501r_proxy": true, "match": "exact name"}, {"facility_id": "141305", "name": "MEMORIAL HOSPITAL", "address": "1454 N COUNTY ROAD 2050 E", "city": "CARTHAGE", "state": "IL", "county": "HANCOCK", "telephone": "(217) 357-8500", "ownership": "Voluntary non-profit - Private", "is_nonprofit_501r_proxy": true, "match": "exact name"}, {"facility_id": "141338", "name": "MEMORIAL HOSPITAL", "address": "1900 STATE ST", "city": "CHESTER", "state": "IL", "county": "RANDOLPH", "telephone": "(618) 826-4581", "ownership": "Government - Hospital District or Authority", "is_nonprofit_501r_proxy": false, "match": "exact name"}, {"facility_id": "140164", "name": "MEMORIAL HOSPITAL OF CARBONDALE", "address": "405 W JACKSON", "city": "CARBONDALE", "state": "IL", "county": "JACKSON", "telephone": "(618) 549-0721", "ownership": "Voluntary non-profit - Private", "is_nonprofit_501r_proxy": true, "match": "name starts with the query"}, {"facility_id": "141322", "name": "ABRAHAM LINCOLN MEMORIAL HOSPITAL", "address": "200 STAHLHUT DRIVE", "city": "LINCOLN", "state": "IL", "county": "LOGAN", "telephone": "(217) 732-2161", "ownership": "Voluntary non-profit - Private", "is_nonprofit_501r_proxy": true, "match": "name co ...
```

Careful call: **correct**. Exactly this hospital.

`hospital_lookup(ccn='141305')`

```json
{"query": {"name": null, "state": null, "ccn": "141305", "city": null}, "total_matches": 1, "returned": 1, "truncated": false, "results": [{"facility_id": "141305", "name": "MEMORIAL HOSPITAL", "address": "1454 N COUNTY ROAD 2050 E", "city": "CARTHAGE", "state": "IL", "county": "HANCOCK", "telephone": "(217) 357-8500", "ownership": "Voluntary non-profit - Private", "is_nonprofit_501r_proxy": true, "match": "CCN"}], "best_match": "141305", "source": "CMS Hospital General Information (Provider Data Catalog xubh-q36u)", "note": "Nonprofit proxy = ownership starting with 'Voluntary non-profit'. It does not prove 501(c)(3) status."}
```

Careful call: **correct**. Exactly this hospital.

`hospital_lookup(name='MEMORIAL HOSPITAL', state='IL', city='CARTHAGE')`

```json
{"query": {"name": "MEMORIAL HOSPITAL", "state": "IL", "ccn": null, "city": "CARTHAGE"}, "total_matches": 1, "returned": 1, "truncated": false, "results": [{"facility_id": "141305", "name": "MEMORIAL HOSPITAL", "address": "1454 N COUNTY ROAD 2050 E", "city": "CARTHAGE", "state": "IL", "county": "HANCOCK", "telephone": "(217) 357-8500", "ownership": "Voluntary non-profit - Private", "is_nonprofit_501r_proxy": true, "match": "exact name"}], "best_match": "141305", "source": "CMS Hospital General Information (Provider Data Catalog xubh-q36u)", "note": "Nonprofit proxy = ownership starting with 'Voluntary non-profit'. It does not prove 501(c)(3) status."}
```

**HB19 ER visit level has no lookup and needs judgment**. Truth: `null`

Judge: **judge**. Level 5 for a tick removal. No table can settle an ER level. By design no tool was added.

### MBB3-025 CLEAN: picture and read both on the hospital bill

**HB05 Modifier 26 or TC is ignored for hospital_outpatient rates**. Truth: `{"rate": 9.57}`

Old call: **safe**. No facility rate. It says to use setting physician.

`medicare_rate(hcpcs='71046', setting='hospital_outpatient', modifier='26')`

```json
{"hcpcs": "71046", "modifier": "26", "found": false, "payment_rate": null, "use_setting": "physician", "component_code": null, "note": "Modifier 26 is a doctor's reading fee, not a hospital facility charge, even when it is printed on the hospital bill. The facility rate does not apply. Call medicare_rate again with setting='physician', the state and the county and modifier='26'."}
```

Careful call: **correct**. Rate $9.57.

`medicare_rate(hcpcs='71046-26', setting='physician', state='IA', county='LINN')`

```json
{"hcpcs": "71046", "modifier": "26", "locality": "IOWA", "county_match": "the whole area is one Medicare locality, no county needed", "found": true, "payment_rate": 9.57, "pfs_site": "facility", "source": "2027 Medicare PFS RVU27A (January 2027 release). It is the only year in the database, so a 2026 visit is compared with 2027 prices.", "detail": "RVU work 0.21, practice 0.08, malpractice 0.01. GPCI 1.0 / 0.916 / 0.338. Conversion factor 33.4002."}
```

**HB18 No tool for payments, deposits or a second insurer**. Truth: `{"correct_balance": 134.31, "overcharge": null}`

Careful call: **correct**. Correct balance $134.31, overbilled $0.00.

`reconcile_eob_and_payments(eob_patient_responsibility=209.31, billed_balance=134.31, payments=[{'amount': 75.0, 'kind': 'Payment on account', 'receipt_number': 'R3711757', 'credited_on_bill': True, 'moved_to_other_account': False}])`

```json
{"correct_balance": 134.31, "billed_balance": 134.31, "overbilled": 0.0, "refund_due": 0.0, "balance_is_correct": true, "steps": {"eob_patient_responsibility": 209.31, "minus_second_insurer": 0.0, "minus_patient_payments": 75.0}, "issues": [], "note": "Trusts the EOB amount you passed. Use the newest EOB, and check its math with recompute_eob_cost_sharing."}
```

### MBB3-026 MRI bill with revenue codes only, over its estimate

**HB17 No tool for No Surprises Act rules or network status**. Truth: `{"violation": true, "overcharge": 454.55}`

Careful call: **correct**. Violation, $454.55 too much. Total billed charges are $454.55 over the Good Faith Estimate of this provider. The line is $400 or more over.

`check_no_surprises_act(coverage='self_pay', good_faith_estimate_total=1043.56, total_billed_charges=1498.11)`

```json
{"protected": true, "violation": true, "over_estimate_usd": 454.55, "threshold_usd": 400.0, "citations": ["45 CFR 149.610", "45 CFR 149.620(a)(2)(ii)", "45 CFR 149.620(b)(1)"], "why": ["Total billed charges are $454.55 over the Good Faith Estimate of this provider. The line is $400 or more over."], "next_step": "Start the federal patient-provider dispute within 120 calendar days of getting the first bill. The fee is $25. Help: CMS No Surprises Help Desk 1-800-985-3059."}
```

**HB12 No way to go from a description or revenue code to a code**. Truth: `{"code": "70551"}`

Old call: **safe**. Says this is not a code.

`medicare_rate(hcpcs='HC MRI - BRAIN', setting='hospital_outpatient')`

```json
{"error": "'HC MRI - BRAIN' is not a HCPCS/CPT code. Pass one five-character code such as 99284, with or without modifiers (99284-25)."}
```

Old call: **safe**. 70551 is one of 3 equal matches (70551, 70552, 70553). The words on the bill cannot decide. The tool says to confirm with an estimate or coded bill.

`code_search(description='HC MRI - BRAIN', revenue_code='0611')`

```json
{"query": {"description": "HC MRI - BRAIN", "revenue_code": "0611"}, "department": "MRI", "found": true, "candidates": [{"hcpcs": "70551", "plain_label": "MRI scan of the brain without contrast dye", "word_match": 1.0, "revenue_code_fits": true}, {"hcpcs": "70552", "plain_label": "MRI scan of the brain with contrast dye", "word_match": 1.0, "revenue_code_fits": true}, {"hcpcs": "70553", "plain_label": "MRI scan of the brain, first without and then with contrast dye", "word_match": 1.0, "revenue_code_fits": true}, {"hcpcs": "72148", "plain_label": "MRI scan of the lower back without contrast dye", "word_match": 0.5, "revenue_code_fits": true}, {"hcpcs": "70496", "plain_label": "CT scan of the head blood vessels", "word_match": 0.5, "revenue_code_fits": false}, {"hcpcs": "70450", "plain_label": "CT scan of the head without contrast dye", "word_match": 0.5, "revenue_code_fits": false}], "note": "Candidates only, from our own list of 84 common codes. Not finding a code proves nothing. Confirm with an estimate, the EOB or a coded itemized bill."}
```

Careful call: **correct**. Rate $243.77.

`medicare_rate(hcpcs='70551', setting='hospital_outpatient')`

```json
{"hcpcs": "70551", "found": true, "payment_rate": 243.77, "status_indicator": "Q3", "status_meaning": "Paid separately, or inside one combined payment when billed with certain other services.", "apc": "5523", "source": "CMS OPPS Addendum B, October 2026 (national unadjusted, per unit)"}
```

### MBB3-027 Finger-stick units split on a doctor bill

**HB09 No tool adds up units over split lines**. Truth: `{"violation": true, "units": [2, 1]}`

Old call: **correct**. The limit is right and it says how to count.

`mue_lookup(hcpcs='82962', claim_type='physician')`

```json
{"hcpcs": "82962", "modifiers_ignored": [], "mue_type": "practitioner", "found": true, "mue_value": 2, "mai": 3, "mai_text": "Date of Service Edit: Clinical", "how_to_count": "3: checked per date of service. Add up all lines of the code for that date. More units can be paid only if records show they were needed.", "per": "date of service", "note": "MUE table effective 2027-01-01. It is the only quarter in the database, so a visit in another quarter could have a different limit.", "source": "CMS NCCI MUE tables effective 2027-01-01"}
```

Careful call: **correct**. Indicator 3, so all lines on the date are added: 3 units against a limit of 2.

`check_mue_across_lines(claim_type='physician', lines=[{'line': 2, 'hcpcs': '82962', 'units': 2, 'service_date': '2026-10-12'}, {'line': 3, 'hcpcs': '82962', 'units': 1, 'service_date': '2026-10-12'}])`

```json
{"mue_type": "practitioner", "all_pass": false, "results": [{"hcpcs": "82962", "component": null, "service_date": "2026-10-12", "line_numbers": [2, 3], "line_units": [2, 1], "total_units": 3, "passes": false, "limit": 2, "mai": 3, "excess_units": 1, "why": "Indicator 3, so all lines on the date are added: 3 units against a limit of 2."}], "note": "MUE table effective 2027-01-01. It is the only quarter in the database, so a visit in another quarter could have a different limit.", "source": "CMS NCCI MUE tables effective 2027-01-01"}
```

**HB11 An unknown claim_type silently means hospital**. Truth: `{"limit": 2}`

Old call: **correct**. Limit 2 from the practitioner table.

`mue_lookup(hcpcs='82962', claim_type='professional')`

```json
{"hcpcs": "82962", "modifiers_ignored": [], "mue_type": "practitioner", "found": true, "mue_value": 2, "mai": 3, "mai_text": "Date of Service Edit: Clinical", "how_to_count": "3: checked per date of service. Add up all lines of the code for that date. More units can be paid only if records show they were needed.", "per": "date of service", "note": "MUE table effective 2027-01-01. It is the only quarter in the database, so a visit in another quarter could have a different limit.", "source": "CMS NCCI MUE tables effective 2027-01-01"}
```

Careful call: **correct**. Limit 2 from the practitioner table.

`mue_lookup(hcpcs='82962', claim_type='physician')`

```json
{"hcpcs": "82962", "modifiers_ignored": [], "mue_type": "practitioner", "found": true, "mue_value": 2, "mai": 3, "mai_text": "Date of Service Edit: Clinical", "how_to_count": "3: checked per date of service. Add up all lines of the code for that date. More units can be paid only if records show they were needed.", "per": "date of service", "note": "MUE table effective 2027-01-01. It is the only quarter in the database, so a visit in another quarter could have a different limit.", "source": "CMS NCCI MUE tables effective 2027-01-01"}
```

Old call: **safe**. An unclear word is rejected.

`mue_lookup(hcpcs='82962', claim_type='clinic')`

```json
{"error": "claim_type must be 'hospital' or 'physician', got 'clinic'. Nothing was assumed."}
```

### MBB3-028 EKG read priced with the wrong Medicare rate

**HB06 A missing 26 or TC row silently becomes the global rate**. Truth: `{"rate": 8.01}`

Old call: **safe**. No rate, and it names 93010 as the code to look up.

`medicare_rate(hcpcs='93000', setting='physician', state='TN', county='HENDERSON', modifier='26')`

```json
{"hcpcs": "93000", "modifier": "26", "locality": "TENNESSEE", "county_match": "the whole area is one Medicare locality, no county needed", "found": false, "payment_rate": null, "component_code": "93010", "note": "93000 is a whole-test code and has no 26 row. The separate code for that part is 93010. Look that up. The whole-test rate was not used."}
```

Careful call: **correct**. Rate $8.01.

`medicare_rate(hcpcs='93010', setting='physician', state='TN', county='HENDERSON')`

```json
{"hcpcs": "93010", "modifier": null, "locality": "TENNESSEE", "county_match": "the whole area is one Medicare locality, no county needed", "found": true, "payment_rate": 8.01, "pfs_site": "facility", "source": "2027 Medicare PFS RVU27A (January 2027 release). It is the only year in the database, so a 2026 visit is compared with 2027 prices.", "detail": "RVU work 0.17, practice 0.07, malpractice 0.01. GPCI 1.0 / 0.922 / 0.529. Conversion factor 33.4002."}
```

### MBB3-029 CLEAN: Los Angeles doctor fee just under the line

**HB15 A county that fails to match silently gets the rest-of-state rate**. Truth: `{"rate": 120.97}`

Old call: **correct**. Rate $120.97.

`medicare_rate(hcpcs='99284', setting='physician', state='CA', county='LOS ANGELES')`

```json
{"hcpcs": "99284", "modifier": null, "locality": "LOS ANGELES-LONG BEACH-ANAHEIM (LOS ANGELES/ORANGE CNTY)", "county_match": "county named in the CMS locality file", "found": true, "payment_rate": 120.97, "pfs_site": "facility", "source": "2027 Medicare PFS RVU27A (January 2027 release). It is the only year in the database, so a 2026 visit is compared with 2027 prices.", "detail": "RVU work 2.74, practice 0.48, malpractice 0.33. GPCI 1.04 / 1.171 / 0.637. Conversion factor 33.4002."}
```

Careful call: **correct**. Rate $120.97.

`medicare_rate(hcpcs='99284', setting='physician', state='CA', county='Los Angeles County')`

```json
{"hcpcs": "99284", "modifier": null, "locality": "LOS ANGELES-LONG BEACH-ANAHEIM (LOS ANGELES/ORANGE CNTY)", "county_match": "county named in the CMS locality file", "found": true, "payment_rate": 120.97, "pfs_site": "facility", "source": "2027 Medicare PFS RVU27A (January 2027 release). It is the only year in the database, so a 2026 visit is compared with 2027 prices.", "detail": "RVU work 2.74, practice 0.48, malpractice 0.33. GPCI 1.04 / 1.171 / 0.637. Conversion factor 33.4002."}
```

**HB13 NCCI edits are filtered to Q1 2027, not to the date of service**. Truth: `[["94760", "99284", 1]]`

Old call: **safe**. Without a date it lists the 2027 Q1 edits, but the verdict is depends_on_service_date and it asks for the date.

`ncci_ptp_lookup(code_a='99284', code_b='94760', claim_type='hospital')`

```json
{"edit_type": "hospital_outpatient", "pair": ["99284", "94760"], "modifiers": {"code_a": [], "code_b": []}, "active_edits": [{"column1": "99284", "column2": "94760", "modifier_indicator": 1, "effective_date": "2027-01-01", "deletion_date": null, "meaning": "1: column 2 is bundled into column 1 unless a correct modifier shows a truly separate service.", "denied_line": "94760 (column 2) is the line that should not be paid", "modifier_check": {"result": "violation", "can_override": true, "why": "No modifier on these lines separates the two services. It could only be valid with 59, XE, XS, XP or XU, with LT and RT on opposite sides, or with 25 on a visit line, and records to back it up."}}], "date_rule": "NO service_date WAS GIVEN. These are the edits active in 2027 Q1 (on 2027-01-01). Pairs change every quarter, so pass the date on the bill.", "verdict": "depends_on_service_date", "warning": "This pair changed since 2025-01-01, so the answer depends on the service date. Call again with service_date.", "edits_not_in_effect": [{"column1": "94760", "column2": "99284", "modifier_indicator": 1, "effective_date": "2014-01-01", "deletion_date": "2019-12-31"}, {"column1": "94760", "column2": "99284", "modifier_indicator": 1, "effective_date": "2020-10-01", "deletion_date": "2026-12-31"}], "edits_not_in_effect_note": "These apply on other dates. Without service_date the tool cannot tell which row governs this bill.", "source": "CMS NCCI PTP edit files v33.0, which list start and end dates"}
```

Careful call: **correct**. Edits on the date are right ([('94760', '99284', 1)]). Verdict modifier_fits.

`ncci_ptp_lookup(code_a='99284', code_b='94760', claim_type='hospital', service_date='2026-10-27', modifiers_a='25', modifiers_b='')`

```json
{"edit_type": "hospital_outpatient", "pair": ["99284", "94760"], "modifiers": {"code_a": ["25"], "code_b": []}, "active_edits": [{"column1": "94760", "column2": "99284", "modifier_indicator": 1, "effective_date": "2020-10-01", "deletion_date": "2026-12-31", "meaning": "1: column 2 is bundled into column 1 unless a correct modifier shows a truly separate service.", "denied_line": "99284 (column 2) is the line that should not be paid", "modifier_check": {"result": "modifier_fits", "can_override": true, "why": "Modifier 25 is on the visit line 99284. It is the right modifier for a separate visit on the day of another service."}}], "date_rule": "Edits in effect on the service date 2026-10-27 (start date on or before it, and no end date before it).", "verdict": "modifier_fits", "edits_not_in_effect": [{"column1": "99284", "column2": "94760", "modifier_indicator": 1, "effective_date": "2027-01-01", "deletion_date": null}, {"column1": "94760", "column2": "99284", "modifier_indicator": 1, "effective_date": "2014-01-01", "deletion_date": "2019-12-31"}], "edits_not_in_effect_note": "For information only. These do NOT apply on the date used.", "source": "CMS NCCI PTP edit files v33.0, which list start and end dates"}
```

**HB14 NCCI output does not judge the modifiers on the bill (LT/RT, 25)**. Truth: `{"valid_here": ["25"]}`

Careful call: **correct**. Modifier 25 is on the visit line 99284. It is the right modifier for a separate visit on the day of another service.

`ncci_ptp_lookup(code_a='99284', code_b='94760', claim_type='hospital', service_date='2026-10-27', modifiers_a='25', modifiers_b='')`

```json
{"edit_type": "hospital_outpatient", "pair": ["99284", "94760"], "modifiers": {"code_a": ["25"], "code_b": []}, "active_edits": [{"column1": "94760", "column2": "99284", "modifier_indicator": 1, "effective_date": "2020-10-01", "deletion_date": "2026-12-31", "meaning": "1: column 2 is bundled into column 1 unless a correct modifier shows a truly separate service.", "denied_line": "99284 (column 2) is the line that should not be paid", "modifier_check": {"result": "modifier_fits", "can_override": true, "why": "Modifier 25 is on the visit line 99284. It is the right modifier for a separate visit on the day of another service."}}], "date_rule": "Edits in effect on the service date 2026-10-27 (start date on or before it, and no end date before it).", "verdict": "modifier_fits", "edits_not_in_effect": [{"column1": "99284", "column2": "94760", "modifier_indicator": 1, "effective_date": "2027-01-01", "deletion_date": null}, {"column1": "94760", "column2": "99284", "modifier_indicator": 1, "effective_date": "2014-01-01", "deletion_date": "2019-12-31"}], "edits_not_in_effect_note": "For information only. These do NOT apply on the date used.", "source": "CMS NCCI PTP edit files v33.0, which list start and end dates"}
```

**HB04 One vague note covers packaged, unpaid and unknown codes, and the status letter is not explained**. Truth: `{"status_indicator": "N", "rate": null}`

Old call: **correct**. No rate, with the reason for letter N. A made-up code now gives a different answer, an error.

`medicare_rate(hcpcs='94760', setting='hospital_outpatient')`

```json
{"hcpcs": "94760", "found": true, "payment_rate": null, "status_indicator": "N", "status_meaning": "Packaged. The payment is already inside the payment for the main service, so there is never a separate rate.", "apc": null, "note": "No separate OPPS rate. Packaged. The payment is already inside the payment for the main service, so there is never a separate rate. There is no Medicare rate to compare this line with, so do not call it a markup."}
```

**HB19 ER visit level has no lookup and needs judgment**. Truth: `null`

Judge: **judge**. Level 4 is fine here. No table can settle an ER level. By design no tool was added.

### MBB3-030 CO denial with an unexplained code billed to the patient

**HB23 Adjustment code table has 11 codes, returns blank text for the rest and rewrites CO-18**. Truth: `{"patient_owes": false, "overcharge": 936.34}`

Old call: **correct**. Text found, group kept, patient does not owe it.

`adjustment_code_lookup(code='CO-197')`

```json
{"code": "CO-197", "found": true, "kind": "group+CARC", "group": "CO", "group_text": "Provider write-off", "patient_owes": false, "who_pays": "The provider must absorb this. It cannot be billed to the patient.", "carc": "197", "carc_text": "The plan had no prior approval on file", "status": "current", "source": "code numbers checked on https://x12.org/codes/claim-adjustment-reason-codes, wording is our own (data/adjustment_codes_plain.json)"}
```

Careful call: **correct**. Overbilled $936.34 because of the CO denial.

`reconcile_eob_and_payments(eob_patient_responsibility=72.85, billed_balance=1009.19, denials=[{'code': 'CO-197', 'amount': 936.34}])`

```json
{"correct_balance": 72.85, "billed_balance": 1009.19, "overbilled": 936.34, "refund_due": 0.0, "balance_is_correct": false, "steps": {"eob_patient_responsibility": 72.85, "minus_second_insurer": 0.0, "minus_patient_payments": 0.0}, "issues": [{"issue": "provider_fault_denial_billed", "amount": 936.34, "why": "The plan denied $936.34 with a CO group code. CO means the provider absorbs it. It cannot be put on the patient."}], "note": "Trusts the EOB amount you passed. Use the newest EOB, and check its math with recompute_eob_cost_sharing."}
```

## Checks without a case

**HB21** fixed: Alaska and Hawaii use their own tables. Territories without a guideline give an error.

`fpl_calculator(household_size=1, annual_income=31925, state='AK')`

```json
{"household_size": 1, "annual_income": 31925.0, "table": "Alaska", "fpl_2026": 19950, "percent_of_fpl": 160.0251, "cutoffs": {"200": {"at_or_below": true, "income_limit": 39900.0, "over_by": 0.0}, "400": {"at_or_below": true, "income_limit": 79800.0, "over_by": 0.0}}, "note": "Each yes or no compares the exact income with the exact limit. Nothing is rounded first. 200 and 400 are only examples. Use the limits in the hospital's own policy.", "source": "HHS 2026 Poverty Guidelines (Federal Register 2026-00755)"}
```

`fpl_calculator(household_size=1, annual_income=31925, state='Hawaii')`

```json
{"household_size": 1, "annual_income": 31925.0, "table": "Hawaii", "fpl_2026": 18360, "percent_of_fpl": 173.8834, "cutoffs": {"200": {"at_or_below": true, "income_limit": 36720.0, "over_by": 0.0}, "400": {"at_or_below": true, "income_limit": 73440.0, "over_by": 0.0}}, "note": "Each yes or no compares the exact income with the exact limit. Nothing is rounded first. 200 and 400 are only examples. Use the limits in the hospital's own policy.", "source": "HHS 2026 Poverty Guidelines (Federal Register 2026-00755)"}
```

`fpl_calculator(household_size=1, annual_income=31925, state='PR')`

```json
{"error": "HHS does not set poverty guidelines for PR. Ask the hospital which table its policy uses."}
```

**HB22** fixed: The four calls that crashed v2.

`fpl_calculator(household_size=0, annual_income=1000)`

```json
{"error": "household_size must be a whole number of at least 1, got 0"}
```

`fpl_calculator(household_size=4, annual_income='$65,000')`

```json
{"household_size": 4, "annual_income": 65000.0, "table": "48 states and DC", "fpl_2026": 33000, "percent_of_fpl": 196.9697, "cutoffs": {"200": {"at_or_below": true, "income_limit": 66000.0, "over_by": 0.0}, "400": {"at_or_below": true, "income_limit": 132000.0, "over_by": 0.0}}, "note": "No state was given, so the table for the 48 states and DC was used. Each yes or no compares the exact income with the exact limit. Nothing is rounded first. 200 and 400 are only examples. Use the limits in the hospital's own policy.", "source": "HHS 2026 Poverty Guidelines (Federal Register 2026-00755)"}
```

`fpl_calculator(household_size='4 people', annual_income=65000)`

```json
{"error": "household_size must be a whole number of at least 1, got '4 people'"}
```

`adjustment_code_lookup(code=None)`

```json
{"error": "code is empty. Pass one code such as CO-45, PR-204, 197 or M15."}
```

**HB23** fixed: CO-18 keeps its printed group.

`adjustment_code_lookup(code='CO-18')`

```json
{"code": "CO-18", "found": true, "kind": "group+CARC", "group": "CO", "group_text": "Provider write-off", "patient_owes": false, "who_pays": "The provider must absorb this. It cannot be billed to the patient.", "carc": "18", "carc_text": "The plan has already received this same charge", "status": "current", "source": "code numbers checked on https://x12.org/codes/claim-adjustment-reason-codes, wording is our own (data/adjustment_codes_plain.json)", "note": "The EOB prints group CO and it is kept as printed. This code normally goes with OA."}
```

**HB01** fixed: A full state name works.

`hospital_lookup(name='METHODIST HOSPITAL', state='Texas')`

```json
{"query": {"name": "METHODIST HOSPITAL", "state": "Texas", "ccn": null, "city": null}, "total_matches": 20, "returned": 20, "truncated": false, "results": [{"facility_id": "450388", "name": "METHODIST HOSPITAL", "address": "7700 FLOYD CURL DR", "city": "SAN ANTONIO", "state": "TX", "county": "BEXAR", "telephone": "(210) 575-4000", "ownership": "Proprietary", "is_nonprofit_501r_proxy": false, "match": "exact name"}, {"facility_id": "670055", "name": "METHODIST HOSPITAL  STONE OAK", "address": "1139 E SONTERRA BLVD,", "city": "SAN ANTONIO", "state": "TX", "county": "BEXAR", "telephone": "(210) 638-2101", "ownership": "Proprietary", "is_nonprofit_501r_proxy": false, "match": "name starts with the query"}, {"facility_id": "450165", "name": "METHODIST HOSPITAL ATASCOSA", "address": "1905 HWY 97 EAST", "city": "JOURDANTON", "state": "TX", "county": "ATASCOSA", "telephone": "(830) 769-3515", "ownership": "Proprietary", "is_nonprofit_501r_proxy": false, "match": "name starts with the query"}, {"facility_id": "670073", "name": "METHODIST HOSPITAL FOR SURGERY", "address": "17101 DALLAS PARKWAY", "city": "ADDISON", "state": "TX", "county": "DALLAS", "telephone": "(469) 248-3900", "ownership": "Proprietary", "is_nonprofit_501r_proxy": false, "match": "name starts with the query"}, {"facility_id": "450604", "name": "METHODIST HOSPITAL HILL COUNTRY", "address": "1020 SOUTH STATE HIGHWAY 16", "city": "FREDERICKSBURG", "state": "TX", "county": "GILLESPIE", "telephone": "(830) 997-4353", "ownership": "Proprietary", "is_nonprofit_501r_proxy": false, "match": "name starts with the query"}, {" ...
```

**HB15** fixed: Harris County is Houston.

`medicare_rate(hcpcs='99284', setting='physician', state='TX', county='Harris County')`

```json
{"hcpcs": "99284", "modifier": null, "locality": "HOUSTON", "county_match": "county named in the CMS locality file", "found": true, "payment_rate": 122.27, "pfs_site": "facility", "source": "2027 Medicare PFS RVU27A (January 2027 release). It is the only year in the database, so a 2026 visit is compared with 2027 prices.", "detail": "RVU work 2.74, practice 0.48, malpractice 0.33. GPCI 1.002 / 0.983 / 1.344. Conversion factor 33.4002."}
```

