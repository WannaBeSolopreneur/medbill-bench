# v3 harness fix report

This report covers the fixed lookup tools in `medbill_bench/v3/harness.py` and `medbill_bench/v3/cms.py`. The old v2 tools are untouched, so both can be run side by side. No model was called.

Every output below is real. Made by `scripts/write_v3_fix_report.py`. Before is `V2Tools` on the old database, kept as `data/cms_reference.v2_original.db`. After is `V3Tools` on the rebuilt one. Long outputs show only the main fields, and lists show three items.

## Results

| | v2 tools, old database | v2 tools, rebuilt database | Fixed v3 tools |
|---|---|---|---|
| Cases with a wrong or misleading output | 18 of 30 | 18 of 30 | 0 of 30 |
| Cases where a natural call changes the answer | 11 | 10 | 0 |

The probe was written with knowledge of the 30 cases. `scripts/verify_v3_harness.py` is the wider check: 19,278 OPPS rates, 5,435 hospitals, 2,328 random NCCI pairs, 72 EOB claims and 4,806 junk calls, with 0 wrong.

### Naive rule baseline on dataset_v3, strict

| Run | Micro F1 | Precision | Recall | False alarms on clean cases |
|---|---|---|---|---|
| Before: old rules, v2 tools, old database | 0.2381 | 0.4545 | 0.1613 | 0.3750 |
| Same rules, fixed lookups only | 0.7200 | 0.9474 | 0.5806 | 0.0000 |
| Same rules, fixed lookups and the new tools | 0.9123 | 1.0000 | 0.8387 | 0.0000 |

How to read this:

* With the old v2 code on the rebuilt database the naive score is 0.2791. So the database fix alone explains little.
* The last row also reads the EOB, receipts, consent form and note, which the old baseline never did. The middle row is the fairer test of the lookups. It still takes codes the bill leaves blank from the EOB or `code_search`, and it knows that a doctor cannot bill the technical part in a hospital.
* The rules were written by someone who had seen the cases, and the EOB parser fits this layout. Treat 0.9123 as proof that the tools carry the needed facts, not as a score to expect on new bills.
* Still missed: three upcoded ER visits (judgment), one modifier 59 case that needs the patient's story, and one MRI whose code the search cannot settle alone.

## Database

* 29881 is now $3,342.87 and 45380 is $1,222.56. Both were empty before.
* 3,896 OPPS rates of $1,000 or more are filled. There were 0.
* No row has a weight but no rate. No other table changed.
* `scripts/verify_cms_db.py` passes, including its scan for AMA text.
* Backups: `data/cms_reference.v2_original.db` and `data/manifest.v2_original.json`.

## Runner

`scripts/run_v3_openrouter_eval.py --harness v2|v3` picks the tools (default v3). Tools runs are saved as `..._tools_v2` and `..._tools_v3`. Dry runs built 270 requests for each harness and sent 0. There is no Grok in the runner.

## Each failure mode

### HB01 Hospital search misses trade names, punctuation, city and CCN

Changed: Search ignores case, punctuation and word order. It accepts a CCN, a city and a full state name. A short alias list, built only from bills whose CCN, address and phone match the CMS row, covers trade names.

`hospital_lookup({"name": "ATRIUM HEALTH WAKE FOREST BAPTIST", "state": "NC"})`

Before:
```json
{"results": [], "note": "Nonprofit proxy = ownership starting with 'Voluntary non-profit'."}
```
After, called with `{"ccn": "340047"}`:
```json
{"total_matches": 1, "returned": 1, "truncated": false, "results": [{"facility_id": "340047", "name": "NORTH CAROLINA BAPTIST HOSPITAL", "city": "WINSTON-SALEM", "is_nonprofit_501r_proxy": true}], "best_match": "340047", "note": "Nonprofit proxy = ownership starting with 'Voluntary non-profit'. It does not prove 501(c)(3) status."}
```

### HB02 Hospital search is cut at 8 rows in A to Z order and mixes ownership types

Changed: Exact names come first, then the rest. Up to 25 rows are shown (100 on request), with the true total and a cut-off flag. If equal matches have different owners, the tool says so and picks none.

`hospital_lookup({"name": "MEMORIAL HOSPITAL", "state": "IL"})`

Before:
```json
{"results": [{"facility_id": "141322", "name": "ABRAHAM LINCOLN MEMORIAL HOSPITAL", "city": "LINCOLN", "is_nonprofit_501r_proxy": true}, {"facility_id": "140002", "name": "ALTON MEMORIAL HOSPITAL", "city": "ALTON", "is_nonprofit_501r_proxy": true}, {"facility_id": "141355", "name": "CARLE RICHLAND MEMORIAL HOSPITAL", "city": "OLNEY", "is_nonprofit_501r_proxy": true}, "... 5 more"], "note": "Nonprofit proxy = ownership starting with 'Voluntary non-profit'."}
```
After, called with `{"name": "MEMORIAL HOSPITAL", "state": "IL", "city": "Carthage"}`:
```json
{"total_matches": 1, "returned": 1, "truncated": false, "results": [{"facility_id": "141305", "name": "MEMORIAL HOSPITAL", "city": "CARTHAGE", "is_nonprofit_501r_proxy": true}], "best_match": "141305", "note": "Nonprofit proxy = ownership starting with 'Voluntary non-profit'. It does not prove 501(c)(3) status."}
```

### HB03 Every OPPS rate of $1,000 or more is missing from the database

Changed: `scripts/build_cms_db.py` now reads the quoted amounts, and the build stops if any number cannot be read. The database was rebuilt.

`medicare_rate({"hcpcs": "29881", "setting": "hospital_outpatient"})`

Before:
```json
{"found": true, "payment_rate": null, "status_indicator": "J1", "note": "No separate OPPS payment rate (packaged, not paid under OPPS, or not found)."}
```
After:
```json
{"found": true, "payment_rate": 3342.87, "status_indicator": "J1", "status_meaning": "One payment covers this main service and nearly everything else on the claim."}
```

`medicare_rate({"hcpcs": "45380", "setting": "hospital_outpatient"})`

Before:
```json
{"found": true, "payment_rate": null, "status_indicator": "T", "note": "No separate OPPS payment rate (packaged, not paid under OPPS, or not found)."}
```
After:
```json
{"found": true, "payment_rate": 1222.56, "status_indicator": "T", "status_meaning": "Paid separately, with a cut for the second and later procedures."}
```

### HB04 One vague note covers packaged, unpaid and unknown codes, and the status letter is not explained

Changed: Packaged, unpaid and unknown codes give different answers. The status letter is explained in our own words, from CMS Addendum D1.

`medicare_rate({"hcpcs": "36415", "setting": "hospital_outpatient"})`

Before:
```json
{"found": true, "payment_rate": null, "status_indicator": "Q4", "note": "No separate OPPS payment rate (packaged, not paid under OPPS, or not found)."}
```
After:
```json
{"found": true, "payment_rate": null, "status_indicator": "Q4", "status_meaning": "Lab test. Packaged when other hospital services are on the claim. Otherwise paid under the lab fee schedule, which is not in this database.", "note": "No separate OPPS rate. Lab test. Packaged when other hospital services are on the claim. Otherwise paid under the lab fee schedule, which is not in this database. There is no Medicare rate to compare this line with, so do not call it a markup."}
```

`medicare_rate({"hcpcs": "99999", "setting": "hospital_outpatient"})`

Before:
```json
{"found": false, "payment_rate": null, "status_indicator": null, "note": "No separate OPPS payment rate (packaged, not paid under OPPS, or not found)."}
```
After:
```json
{"found": false, "error": "code 99999 is not in the CMS tables (OPPS Addendum B, PFS, MUE). Check it for a typo. This is not an all-clear."}
```

### HB05 Modifier 26 or TC is ignored for hospital_outpatient rates

Changed: A 26 line on a hospital bill no longer gets the facility rate. The tool says it is a doctor's reading and how to look it up.

`medicare_rate({"hcpcs": "71046", "setting": "hospital_outpatient", "modifier": "26"})`

Before:
```json
{"found": true, "payment_rate": 88.91, "status_indicator": "Q3"}
```
After:
```json
{"found": false, "payment_rate": null, "component_code": null, "note": "Modifier 26 is a doctor's reading fee, not a hospital facility charge, even when it is printed on the hospital bill. The facility rate does not apply. Call medicare_rate again with setting='physician', the state and the county and modifier='26'."}
```

### HB06 A missing 26 or TC row silently becomes the global rate

Changed: No silent change to the whole-test rate. The tool names the reading-only code when the RVU table proves it.

`medicare_rate({"hcpcs": "93000", "setting": "physician", "modifier": "26", "state": "TN", "county": "HENDERSON"})`

Before:
```json
{"found": true, "payment_rate": 14.04, "locality": "TENNESSEE"}
```
After:
```json
{"locality": "TENNESSEE", "county_match": "the whole area is one Medicare locality, no county needed", "found": false, "payment_rate": null, "component_code": "93010", "note": "93000 is a whole-test code and has no 26 row. The separate code for that part is 93010. Look that up. The whole-test rate was not used."}
```

### HB07 Global and TC lines in a hospital are priced with the office rate

Changed: In a hospital the technical part has no doctor price. The tool says so and gives the price of the reading alone.

`medicare_rate({"hcpcs": "93306", "setting": "physician", "modifier": "TC", "state": "TX", "county": "DALLAS"})`

Before:
```json
{"found": true, "payment_rate": 124.74, "locality": "DALLAS"}
```
After:
```json
{"locality": "DALLAS", "county_match": "county named in the CMS locality file", "found": false, "payment_rate": null, "note": "No physician rate. In a hospital the technical part (machine and staff) is paid to the hospital, so a doctor cannot also bill it. If the hospital billed this test too, it is billed twice."}
```

### HB08 A code typed with its modifier returns a false all-clear

Changed: Codes are split from their modifiers. A code that is not in any CMS table is an error, not an all-clear.

`ncci_ptp_lookup({"code_a": "73562-RT", "code_b": "73560-59-RT", "claim_type": "hospital"})`

Before:
```json
{"active_edits": []}
```
After:
```json
{"active_edits": [{"column1": "73562", "column2": "73560", "modifier_indicator": 1, "effective_date": "1996-01-01", "deletion_date": null, "modifier_check": "needs_facts"}], "verdict": "needs_facts"}
```

### HB09 No tool adds up units over split lines

Changed: New tool `check_mue_across_lines` adds units per code and date, and lists the lines.

`check_mue_across_lines({"claim_type": "hospital", "service_date": "2026-10-05", "lines": [{"line": 1, "hcpcs": "97110", "units": 6}, {"line": 2, "hcpcs": "97110", "units": 5}]})`

Before:
```json
{"error": "unknown tool check_mue_across_lines"}
```
After:
```json
{"all_pass": false, "results": [{"hcpcs": "97110", "component": null, "service_date": "2026-10-05", "line_numbers": [1, 2], "line_units": [6, 5], "total_units": 11, "passes": false, "limit": 8, "mai": 3, "excess_units": 3, "why": "Indicator 3, so all lines on the date are added: 11 units against a limit of 8."}], "note": "MUE table effective 2027-01-01. It is the only quarter in the database, so a visit in another quarter could have a different limit."}
```

### HB10 The MUE adjudication indicator is not explained (per line or per day)

Changed: `mue_lookup` says if the limit is per line (indicator 1) or per date (2 and 3).

`mue_lookup({"hcpcs": "97110", "claim_type": "hospital"})`

Before:
```json
{"found": true, "mue_value": 8, "mai": 3, "mai_text": "Date of Service Edit: Clinical"}
```
After:
```json
{"found": true, "mue_value": 8, "mai": 3, "mai_text": "Date of Service Edit: Clinical", "how_to_count": "3: checked per date of service. Add up all lines of the code for that date. More units can be paid only if records show they were needed.", "note": "MUE table effective 2027-01-01. It is the only quarter in the database, so a visit in another quarter could have a different limit."}
```

### HB11 An unknown claim_type silently means hospital

Changed: Unknown claim types are errors. Common names such as professional and CMS-1500 are accepted.

`mue_lookup({"hcpcs": "82962", "claim_type": "professional"})`

Before:
```json
{"found": true, "mue_value": 5, "mai": 3, "mai_text": "Date of Service Edit: Clinical"}
```
After:
```json
{"found": true, "mue_value": 2, "mai": 3, "mai_text": "Date of Service Edit: Clinical", "how_to_count": "3: checked per date of service. Add up all lines of the code for that date. More units can be paid only if records show they were needed.", "note": "MUE table effective 2027-01-01. It is the only quarter in the database, so a visit in another quarter could have a different limit."}
```

`mue_lookup({"hcpcs": "82962", "claim_type": "banana"})`

Before:
```json
{"found": true, "mue_value": 5, "mai": 3, "mai_text": "Date of Service Edit: Clinical"}
```
After:
```json
{"error": "claim_type must be 'hospital' or 'physician', got 'banana'. Nothing was assumed."}
```

### HB12 No way to go from a description or revenue code to a code

Changed: New tool `code_search` goes from a description or revenue code to candidate codes, from our own list of 84 common codes in plain words.

`code_search({"description": "CT ABD + PELVIS WITH CONTRAST", "revenue_code": "0352"})`

Before:
```json
{"error": "unknown tool code_search"}
```
After:
```json
{"found": true, "candidates": [{"hcpcs": "74177", "plain_label": "CT scan of the belly and pelvis with contrast dye", "word_match": 1.0, "revenue_code_fits": true}, {"hcpcs": "74176", "plain_label": "CT scan of the belly and pelvis without contrast dye", "word_match": 0.8, "revenue_code_fits": true}], "note": "Candidates only, from our own list of 84 common codes. Not finding a code proves nothing. Confirm with an estimate, the EOB or a coded itemized bill."}
```

### HB13 NCCI edits are filtered to Q1 2027, not to the date of service

Changed: `service_date` picks the edits in force that day. With no date, a pair that changed since 2025 gives `depends_on_service_date`.

`ncci_ptp_lookup({"code_a": "95810", "code_b": "95806", "claim_type": "hospital"})`

Before:
```json
{"active_edits": []}
```
After, called with `{"code_a": "95810", "code_b": "95806", "claim_type": "hospital", "service_date": "2026-10-14"}`:
```json
{"active_edits": [{"column1": "95810", "column2": "95806", "modifier_indicator": 0, "effective_date": "1999-07-01", "deletion_date": "2026-12-31", "modifier_check": "violation"}], "verdict": "violation"}
```

### HB14 NCCI output does not judge the modifiers on the bill (LT/RT, 25)

Changed: Pass both lines' modifiers and the tool judges them. Opposite sides pass. The same side does not. Indicator 0 can never be overridden. 59 always needs facts from the records.

`ncci_ptp_lookup({"code_a": "73562", "code_b": "73560", "claim_type": "hospital"})`

Before:
```json
{"active_edits": [{"column1": "73562", "column2": "73560", "modifier_indicator": 1, "effective_date": "1996-01-01"}]}
```
After, called with `{"code_a": "73562", "code_b": "73560", "claim_type": "hospital", "modifiers_a": "RT", "modifiers_b": "59,LT", "service_date": "2026-10-09"}`:
```json
{"active_edits": [{"column1": "73562", "column2": "73560", "modifier_indicator": 1, "effective_date": "1996-01-01", "deletion_date": null, "modifier_check": "modifier_fits"}], "verdict": "modifier_fits"}
```

### HB15 A county that fails to match silently gets the rest-of-state rate

Changed: Counties are matched after removing words such as County and Parish. A county that does not exist in the state is an error.

`medicare_rate({"hcpcs": "99284", "setting": "physician", "state": "TX", "county": "Harris County"})`

Before:
```json
{"found": true, "payment_rate": 116.4, "locality": "REST OF TEXAS"}
```
After:
```json
{"locality": "HOUSTON", "county_match": "county named in the CMS locality file", "found": true, "payment_rate": 122.27}
```

`medicare_rate({"hcpcs": "99284", "setting": "physician", "state": "TX", "county": "Nowhere"})`

Before:
```json
{"found": true, "payment_rate": 116.4, "locality": "REST OF TEXAS"}
```
After:
```json
{"error": "county 'Nowhere' was not found in TX. No rate was guessed."}
```

### HB16 Physician rates always fail in most of VA and MD, and in DC and PR

Changed: Localities for VA, MD, DC and PR resolve.

`medicare_rate({"hcpcs": "99284", "setting": "physician", "state": "VA", "county": "SPOTSYLVANIA"})`

Before:
```json
{"error": "county 'SPOTSYLVANIA' not matched in VIRGINIA"}
```
After:
```json
{"locality": "VIRGINIA", "county_match": "a real county that CMS does not list by name, so it is in the rest-of-state locality", "found": true, "payment_rate": 114.5}
```

`medicare_rate({"hcpcs": "99284", "setting": "physician", "state": "DC"})`

Before:
```json
{"error": "county None not matched in DISTRICT OF COLUMBIA"}
```
After:
```json
{"locality": "DC + MD/VA SUBURBS", "county_match": "the whole area is one Medicare locality, no county needed", "found": true, "payment_rate": 126.4}
```

### HB17 No tool for No Surprises Act rules or network status

Changed: New tool `check_no_surprises_act` applies 45 CFR Part 149 to facts the caller supplies, and cites the section. Network status still has to come from the EOB.

`check_no_surprises_act({"coverage": "insured", "service_type": "emergency", "provider_network": "out", "facility_network": "out", "billed_to_patient": 1416.25, "in_network_cost_share": 349.42})`

Before:
```json
{"error": "unknown tool check_no_surprises_act"}
```
After:
```json
{"protected": true, "why": ["Emergency care. An out-of-network hospital or doctor may only bill the in-network cost share. No form can waive this for the emergency care itself."], "in_network_cost_share": 349.42, "billed_above_limit": 1066.83, "violation": true}
```

### HB18 No tool for payments, deposits or a second insurer

Changed: New tool `reconcile_eob_and_payments` works out the true balance and says why the bill differs.

`reconcile_eob_and_payments({"eob_patient_responsibility": 309.99, "billed_balance": 309.99, "payments": [{"amount": 150, "kind": "deposit", "receipt_number": "R6969517", "credited_on_bill": false}]})`

Before:
```json
{"error": "unknown tool reconcile_eob_and_payments"}
```
After:
```json
{"correct_balance": 159.99, "overbilled": 150.0, "issues": [{"issue": "uncredited_deposit", "amount": 150.0, "why": "The patient paid $150.00 (receipt R6969517), but this balance does not subtract it."}], "note": "Trusts the EOB amount you passed. Use the newest EOB, and check its math with recompute_eob_cost_sharing."}
```

### HB19 ER visit level has no lookup and needs judgment

Not fixed, on purpose. The right ER level depends on what was done, and no CMS table settles it. A tool that guessed would look like proof. The model must judge from the bill and the patient's note.

### HB20 Percent of poverty level is rounded before the cutoff is applied

Changed: The cutoff test uses exact income and exact limits. Rounding is only for display.

`fpl_calculator({"household_size": 1, "annual_income": 31925})`

Before:
```json
{"fpl_2026": 15960, "percent_of_fpl": 200.0}
```
After:
```json
{"fpl_2026": 15960, "percent_of_fpl": 200.0313, "cutoffs": {"200": {"at_or_below": false, "income_limit": 31920.0, "over_by": 5.0}, "400": {"at_or_below": true, "income_limit": 63840.0, "over_by": 0.0}}, "note": "No state was given, so the table for the 48 states and DC was used. Each yes or no compares the exact income with the exact limit. Nothing is rounded first. 200 and 400 are only examples. Use the limits in the hospital's own policy."}
```

### HB21 Poverty calculator is wrong for Alaska and Hawaii

Changed: The official Alaska and Hawaii tables were added. Territories with no guideline give an error.

`fpl_calculator({"household_size": 1, "annual_income": 31925})`

Before:
```json
{"fpl_2026": 15960, "percent_of_fpl": 200.0}
```
After, called with `{"household_size": 1, "annual_income": 31925, "state": "AK"}`:
```json
{"fpl_2026": 19950, "percent_of_fpl": 160.0251, "cutoffs": {"200": {"at_or_below": true, "income_limit": 39900.0, "over_by": 0.0}, "400": {"at_or_below": true, "income_limit": 79800.0, "over_by": 0.0}}, "note": "Each yes or no compares the exact income with the exact limit. Nothing is rounded first. 200 and 400 are only examples. Use the limits in the hospital's own policy."}
```

### HB22 Common bad arguments raise an exception instead of returning an error

Changed: Bad arguments return a clear error. `V3Tools.call` never raised in 4,806 junk calls.

`fpl_calculator({"household_size": 4, "annual_income": "$65,000"})`

Before:
```json
CRASH, ValueError: could not convert string to float: '$65,000'
```
After:
```json
{"fpl_2026": 33000, "percent_of_fpl": 196.9697, "cutoffs": {"200": {"at_or_below": true, "income_limit": 66000.0, "over_by": 0.0}, "400": {"at_or_below": true, "income_limit": 132000.0, "over_by": 0.0}}, "note": "No state was given, so the table for the 48 states and DC was used. Each yes or no compares the exact income with the exact limit. Nothing is rounded first. 200 and 400 are only examples. Use the limits in the hospital's own policy."}
```

`fpl_calculator({"household_size": 0, "annual_income": 1000})`

Before:
```json
CRASH, ValueError: household size must be >= 1
```
After:
```json
{"error": "household_size must be a whole number of at least 1, got 0"}
```

### HB23 Adjustment code table has 11 codes, returns blank text for the rest and rewrites CO-18

Changed: The full X12 lists were added (408 CARC, 1,225 RARC, all groups). The printed group is kept.

`adjustment_code_lookup({"code": "CO-197"})`

Before:
```json
{"group": "CO", "carc_text": null, "patient_owes": false}
```
After:
```json
{"found": true, "group": "CO", "patient_owes": false, "carc_text": "Precertification/authorization/notification/pre-treatment absent."}
```

`adjustment_code_lookup({"code": "CO-18"})`

Before:
```json
{"group": "OA", "carc_text": "Exact duplicate claim/service (Use only with Group Code OA except where state workers' compensation regulations requires CO)", "patient_owes": false}
```
After:
```json
{"found": true, "group": "CO", "patient_owes": false, "carc_text": "Exact duplicate claim/service (Use only with Group Code OA except where state workers' compensation regulations requires CO)", "note": "The EOB prints group CO and it is kept as printed. X12 says this code normally goes with OA."}
```

### HB24 No fee schedule for labs, drugs, therapy, anesthesia or ambulance

Partly open. Lab, drug, therapy, anesthesia and ambulance fee schedules were not added. The tool now says plainly that there is no rate here and that a missing rate is not proof of a high price. One case is touched (MBB3-002) and its label does not change.

After, `medicare_rate` for 80053: `{"found": true, "payment_rate": null, "status_indicator": "Q4", "status_meaning": "Lab test. Packaged when other hospital services are on the claim. Otherwise paid under the lab fee schedule, which is not in this database.", "note": "No separate OPPS rate. Lab test. Packaged when other hospital services are on the claim. Otherwise paid under the lab fee schedule, which is not in this database. There is no Medicare rate to compare this line with, so do not call it a markup."}`

### HB25 No tool to recompute EOB cost sharing

Changed: New tool `recompute_eob_cost_sharing` redoes deductible, copay, coinsurance and out-of-pocket limit line by line.

`recompute_eob_cost_sharing({"deductible": 1500, "deductible_met_before": 1500, "oop_max": 5000, "oop_met_before": 5000, "coinsurance_percent": 20, "er_copay": 250, "lines": [{"line": 1, "allowed": 30.58, "printed_you_owe": 6.12}, {"line": 2, "allowed": 133.37, "printed_you_owe": 26.67}, {"line": 3, "allowed": 133.37, "printed_you_owe": 26.67}, {"line": 4, "allowed": 418.34, "er_copay_applies": true, "printed_you_owe": 250}]})`

Before:
```json
{"error": "unknown tool recompute_eob_cost_sharing"}
```
After:
```json
{"correct_patient_responsibility": 0.0, "printed_patient_responsibility": 309.46, "eob_overcharge": 309.46, "reasons": ["oop_max_already_met: the out-of-pocket maximum was met before this claim, so the patient owes nothing on covered care"]}
```

## Known limits

* The MUE and physician fee tables are for 2027, while the visits are in late 2026. The tools say so in their output.
* The nonprofit flag from CMS is a stand-in. It does not prove 501(c)(3) status.
* The rule tools trust the facts they are given. A wrong EOB number in gives a wrong balance out.
* `code_search` knows 84 codes. No match proves nothing.
* American Samoa and the Northern Marianas have no locality rows, so physician rates there return an error.
