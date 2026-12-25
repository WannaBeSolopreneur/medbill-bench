# v3 harness breakage audit

This audit covers the v2 lookup tools: `medbill_bench/v2/harness.py`, `medbill_bench/v2/cms.py` and `medbill_bench/cms_lookup.py`. Every tool output below was copied from a real `V2Tools().call`. No v2 file was changed.

## Short version

* 25 failure modes were found: 16 tool defects, 8 missing tools or missing output, and 1 reasoning gap.
* The worst one is HB03. Every OPPS rate of $1,000 or more is missing, so markup on surgery and scopes cannot be seen.
* HB13, HB15 and HB16 give wrong NCCI edits or wrong doctor rates on normal calls.
* HB01 and HB02 lose the hospital, so charity care checks fail.
* 18 of the 30 v3 cases hit a wrong or unclear tool output. In 11 of them it changes the answer on a natural call, and in 2 more only if the model makes an easy calling mistake.
* A tool gap or a reasoning gap is not a bug. The audit keeps them apart.

## Fix first

1. HB03: parse the quoted amounts and rebuild the database.
2. HB13: filter NCCI edits by date of service.
3. HB15 and HB16: rewrite the county match and never fall back silently.
4. HB01 and HB02: search by CCN and city, with exact matches first.
5. HB05 and HB06: never return a whole-test rate for a 26 line.
6. HB08, HB11 and HB22: return a clear error for bad input.

## All failure modes

Prompt references are to `medbill_bench/v2/prompts.py`.

| Id | Problem | Class | Severity | Code | v3 cases |
|---|---|---|---|---|---|
| HB01 | Hospital search misses trade names, punctuation, city and CCN | tool_defect | High | v2/cms.py:70-78<br>v2/harness.py:78-84 | 002, 009 |
| HB02 | Hospital search is cut at 8 rows in A to Z order and mixes ownership types | tool_defect | High | v2/cms.py:70-78<br>v2/harness.py:79 | 007, 018, 024 |
| HB03 | Every OPPS rate of $1,000 or more is missing from the database | tool_defect | High | build_cms_db.py:297<br>build_cms_db.py:137-144<br>cms_lookup.py:137-147<br>v2/harness.py:36-41 | 007, 012 |
| HB04 | One vague note covers packaged, unpaid and unknown codes, and the status letter is not explained | tool_defect | Medium | v2/harness.py:38-41 | 002, 007, 012, 029 |
| HB05 | Modifier 26 or TC is ignored for hospital_outpatient rates | tool_defect | High | v2/harness.py:35-43 | 014, 025 |
| HB06 | A missing 26 or TC row silently becomes the global rate | tool_defect | High | cms_lookup.py:92-101<br>v2/harness.py:53-54 | 028 |
| HB07 | Global and TC lines in a hospital are priced with the office rate | tool_defect | Medium | cms_lookup.py:111-118<br>v2/harness.py:53-54 | 019 |
| HB08 | A code typed with its modifier returns a false all-clear | tool_defect | Medium | v2/harness.py:57-59<br>v2/harness.py:70-74 | 001, 003 |
| HB09 | No tool adds up units over split lines | tool_gap_missing_capability | High | v2/harness.py:70-76<br>v2/harness.py:137<br>v2/prompts.py:17 | 005, 011, 021, 027 |
| HB10 | The MUE adjudication indicator is not explained (per line or per day) | tool_gap_missing_capability | Medium | v2/harness.py:75<br>v2/harness.py:137 | 021 |
| HB11 | An unknown claim_type silently means hospital | tool_defect | Medium | v2/harness.py:58<br>v2/harness.py:71 | 027 |
| HB12 | No way to go from a description or revenue code to a code | tool_gap_missing_capability | High | no code, missing tool<br>v2/harness.py:130-147 | 017, 026 |
| HB13 | NCCI edits are filtered to Q1 2027, not to the date of service | tool_defect | High | cms_lookup.py:159-160<br>v2/harness.py:67-68<br>v2/prompts.py:16 | 008, 015, 029 |
| HB14 | NCCI output does not judge the modifiers on the bill (LT/RT, 25) | tool_gap_missing_capability | Medium | v2/harness.py:57-68 | 003, 029 |
| HB15 | A county that fails to match silently gets the rest-of-state rate | tool_defect | High | v2/cms.py:38-47 | 029 |
| HB16 | Physician rates always fail in most of VA and MD, and in DC and PR | tool_defect | High | v2/cms.py:38-50<br>v2/harness.py:47-50 | 004 |
| HB17 | No tool for No Surprises Act rules or network status | tool_gap_missing_capability | High | no code, missing tool<br>v2/prompts.py:20 | 010, 022, 026 |
| HB18 | No tool for payments, deposits or a second insurer | tool_gap_missing_capability | High | no code, missing tool<br>v2/prompts.py:11 | 006, 016, 020, 025 |
| HB19 | ER visit level has no lookup and needs judgment | model_reasoning | Reasoning gap | v2/prompts.py:13 | 009, 010, 013, 015, 021, 022, 024, 029 |
| HB20 | Percent of poverty level is rounded before the cutoff is applied | tool_defect | Medium | v2/constants.py:49-50<br>v2/harness.py:94-98 | 009 |
| HB21 | Poverty calculator is wrong for Alaska and Hawaii | tool_defect | Medium | v2/harness.py:94-98<br>v2/constants.py:40-50 | none (see note) |
| HB22 | Common bad arguments raise an exception instead of returning an error | tool_defect | Medium | v2/harness.py:117-127 | none (see note) |
| HB23 | Adjustment code table has 11 codes, returns blank text for the rest and rewrites CO-18 | tool_defect | Medium | v2/constants.py:74-86<br>v2/harness.py:105-109 | 030 |
| HB24 | No fee schedule for labs, drugs, therapy, anesthesia or ambulance | tool_gap_missing_capability | Low | no code, missing tool<br>v2/harness.py:33-55 | 002 |
| HB25 | No tool to recompute EOB cost sharing | tool_gap_missing_capability | Medium | no code, missing tool<br>v2/prompts.py:12 | 001, 021, 023 |

HB21 has no case because the approved data has no Alaska or Hawaii numbers. HB22 has no case because it depends on how a model types its arguments. The probe checks both with plain calls.

## Evidence

### HB01 Hospital search misses trade names, punctuation, city and CCN

Class: tool_defect. Severity: High. Code: `medbill_bench/v2/cms.py:70-78`, `medbill_bench/v2/harness.py:78-84`

The search is a plain text match on the CMS name. Trade names, periods, apostrophes, full state names, city names and CCNs find nothing, and an empty list looks like "not a CMS hospital". The name "%" matches everything.

`hospital_lookup(name="ST. MARY'S HOSPITAL", state='IL')`

```json
{"query": "ST. MARY'S HOSPITAL", "state": "IL", "results": [], "source": "CMS Hospital General Information (Provider Data Catalog xubh-q36u)", "note": "Nonprofit proxy = ownership starting with 'Voluntary non-profit'."}
```

`hospital_lookup(name='ATRIUM HEALTH WAKE FOREST BAPTIST', state='NC')`

```json
{"query": "ATRIUM HEALTH WAKE FOREST BAPTIST", "state": "NC", "results": [], "source": "CMS Hospital General Information (Provider Data Catalog xubh-q36u)", "note": "Nonprofit proxy = ownership starting with 'Voluntary non-profit'."}
```

`hospital_lookup(name='METHODIST HOSPITAL', state='Texas')`

```json
{"query": "METHODIST HOSPITAL", "state": "Texas", "results": [], "source": "CMS Hospital General Information (Provider Data Catalog xubh-q36u)", "note": "Nonprofit proxy = ownership starting with 'Voluntary non-profit'."}
```

Truth: CMS lists them as ST MARYS HOSPITAL (140166) and NORTH CAROLINA BAPTIST HOSPITAL (340047). Both are nonprofit.

Fix: Search by CCN, city and address, strip punctuation, accept state names and add an alias table.

### HB02 Hospital search is cut at 8 rows in A to Z order and mixes ownership types

Class: tool_defect. Severity: High. Code: `medbill_bench/v2/cms.py:70-78`, `medbill_bench/v2/harness.py:79`

Results are sorted by name and cut at 8 with no notice. "MEMORIAL HOSPITAL" in Illinois returns eight other hospitals and none of the three real ones. For 8 hospitals the exact CMS name plus state does not find them. For 29 more the list mixes nonprofit and other owners.

`hospital_lookup(name='MEMORIAL HOSPITAL', state='IL')`

```json
{"query": "MEMORIAL HOSPITAL", "state": "IL", "results": [{"facility_id": "141322", "name": "ABRAHAM LINCOLN MEMORIAL HOSPITAL", "city": "LINCOLN", "state": "IL", "county": "LOGAN", "ownership": "Voluntary non-profit - Private", "is_nonprofit_501r_proxy": true}, {"facility_id": "140002", "name": "ALTON MEMORIAL HOSPITAL", "city": "ALTON", "state": "IL", "county": "MADISON", "ownership": "Voluntary non-profit - Private", "is_nonprofit_501r_proxy": true}, {"facility_id": "141355", "name": "CARLE RICHLAND MEMORIAL HOSPITAL", "city": "OLNEY", "state": "IL", "county": "RICHLAND", "ownership": "Voluntary non-profit - Private", "is_nonprofit_501r_proxy": true}, {"facility_id": "140029", "name": "COPLEY MEMORIAL HOSPITAL", "city": "AURORA", "state": "IL", "county": "KANE", "ownership": "Voluntary non-profit - Private", "is_nonprofit_501r_proxy": true}, {"facility_id": "141343", "name": "CRAWFORD MEMORIAL HOSPITAL", "city": "ROBINSON", "state": "IL", "county": "CRAWFORD", "ownership": "Government - Hospital District or Authority", "is_nonprofit_501r_proxy": false}, {"facility_id": "140135", "name": "DECATUR MEMORIAL HOSPITAL", "city": "DECATUR", "state": "IL", "county": "MACON", "ownership": "Voluntary non-profit - Other", "is_nonprofit_501r_proxy": true}, {"facility_id": "140200", "name": "ELMHURST MEMORIAL HOSPITAL", "city": "ELMHURST", "state": "IL", "county": "DU PAGE", "ownership": "Proprietary", "is_nonprofit_501r_proxy": false}, {"facility_id": "141311", "name": "FAIRFIELD MEMORIAL HOSPITAL 1", "city": "FAIRFIELD", "state": "IL", "county": "WAYNE", "ownership": "Voluntary non-profit - Private", "is_nonprofit_501r_proxy": true}], "source": "CMS Hospital General Information (Provider Data Catalog xubh-q36u)", "note": "Nonprofit proxy = ownership starting with 'Voluntary non-profit'."}
```

Truth: CCN 141305 in Carthage is nonprofit. CCN 141338 in Chester is a government hospital. Neither is in the list.

Fix: Put exact matches first, add city and CCN inputs, and return the total number of matches.

### HB03 Every OPPS rate of $1,000 or more is missing from the database

Class: tool_defect. Severity: High. Code: `scripts/build_cms_db.py:297`, `scripts/build_cms_db.py:137-144`, `medbill_bench/cms_lookup.py:137-147`, `medbill_bench/v2/harness.py:36-41`

The CMS file puts quotes around amounts with a comma, such as "$3,342.87". The loader splits on tabs and keeps the quotes, so the number fails to parse and is stored as blank. All 3,896 OPPS rates of $1,000 or more are blank. The largest rate in the table is $997.82. The tool then says the code has no separate rate, which is false. v2 has these codes only on insured bills, so no wrong v2 label was found from this.

`medicare_rate(hcpcs='29881', setting='hospital_outpatient')`

```json
{"hcpcs": "29881", "found": true, "payment_rate": null, "status_indicator": "J1", "note": "No separate OPPS payment rate (packaged, not paid under OPPS, or not found)."}
```

`medicare_rate(hcpcs='45380', setting='hospital_outpatient')`

```json
{"hcpcs": "45380", "found": true, "payment_rate": null, "status_indicator": "T", "note": "No separate OPPS payment rate (packaged, not paid under OPPS, or not found)."}
```

Truth: 29881 is $3,342.87 and 45380 is $1,222.56. The relative weight in the same table times the conversion factor gives the same cents, and so does the raw CMS file.

Fix: Read the file with a CSV parser that handles quotes, then rebuild the database.

### HB04 One vague note covers packaged, unpaid and unknown codes, and the status letter is not explained

Class: tool_defect. Severity: Medium. Code: `medbill_bench/v2/harness.py:38-41`

One note covers a packaged item, an item paid another way and a code that does not exist. The status letter is not explained.

`medicare_rate(hcpcs='J2405', setting='hospital_outpatient')`

```json
{"hcpcs": "J2405", "found": true, "payment_rate": null, "status_indicator": "N", "note": "No separate OPPS payment rate (packaged, not paid under OPPS, or not found)."}
```

`medicare_rate(hcpcs='80053', setting='hospital_outpatient')`

```json
{"hcpcs": "80053", "found": true, "payment_rate": null, "status_indicator": "Q4", "note": "No separate OPPS payment rate (packaged, not paid under OPPS, or not found)."}
```

`medicare_rate(hcpcs='99999', setting='hospital_outpatient')`

```json
{"hcpcs": "99999", "found": false, "payment_rate": null, "status_indicator": null, "note": "No separate OPPS payment rate (packaged, not paid under OPPS, or not found)."}
```

Truth: J2405 is status N (packaged). 80053 is Q4 (a lab that is usually packaged). 99999 does not exist. A blank rate is right for all three, but the reason differs.

Fix: Return a plain reason for each status letter.

### HB05 Modifier 26 or TC is ignored for hospital_outpatient rates

Class: tool_defect. Severity: High. Code: `medbill_bench/v2/harness.py:35-43`

For a hospital rate the modifier is dropped without a word. A reading fee (26) gets the full facility rate.

`medicare_rate(hcpcs='71046', setting='hospital_outpatient', modifier='26')`

```json
{"hcpcs": "71046", "found": true, "payment_rate": 88.91, "status_indicator": "Q3", "apc": "5521", "source": "CMS OPPS Addendum B, October 2026 (national unadjusted, per unit)"}
```

Truth: The reading fee is about $10 (physician schedule). In MBB3-014 the line is 6.66x of the true rate, but looks like 0.73x.

Fix: Reject 26 on a hospital rate and point to setting physician.

### HB06 A missing 26 or TC row silently becomes the global rate

Class: tool_defect. Severity: High. Code: `medbill_bench/cms_lookup.py:92-101`, `medbill_bench/v2/harness.py:53-54`

When a code has no 26 or TC row, the code falls back to the whole-test row. The tool still prints modifier 26 in its answer, so the number looks right.

`medicare_rate(hcpcs='93000', setting='physician', modifier='26', state='TN', county='HAMILTON')`

```json
{"hcpcs": "93000", "modifier": "26", "found": true, "payment_rate": 14.04, "locality": "TENNESSEE", "source": "2027 Medicare PFS RVU27A (Jan 2027)", "detail": "status A, nonfacility (facility PE NA) PE RVUs, PFS modifier '', locality TENNESSEE, GPCI work 1.0 / PE 0.922 / MP 0.529, CF 33.4002"}
```

Truth: The read-only code 93010 is the correct price. In MBB3-028 it is $8.01.

Fix: Return found false and name the read-only code.

### HB07 Global and TC lines in a hospital are priced with the office rate

Class: tool_defect. Severity: Medium. Code: `medbill_bench/cms_lookup.py:111-118`, `medbill_bench/v2/harness.py:53-54`

CMS marks the facility price of a TC line as NA because the hospital is paid for that part. The code uses the office price instead. The only hint is inside the detail text. This is partly disclosed, so it is less severe.

`medicare_rate(hcpcs='93306', setting='physician', modifier='TC', state='TX', county='DALLAS', pfs_site='facility')`

```json
{"hcpcs": "93306", "modifier": "TC", "found": true, "payment_rate": 124.74, "locality": "DALLAS", "source": "2027 Medicare PFS RVU27A (Jan 2027)", "detail": "status A, nonfacility (facility PE NA) PE RVUs, PFS modifier 'TC', locality DALLAS, GPCI work 1.007 / PE 0.984 / MP 0.838, CF 33.4002"}
```

Truth: There is no physician rate for this line in a hospital.

Fix: Return no rate and say that the hospital bills this part.

### HB08 A code typed with its modifier returns a false all-clear

Class: tool_defect. Severity: Medium. Code: `medbill_bench/v2/harness.py:57-59`, `medbill_bench/v2/harness.py:70-74`

If the model passes the code as printed, with its modifier, the tool finds nothing and says so as if the pair were clean. No frontier model made this mistake in the v2 logs, so this is a hidden risk. It may matter more for small models.

`ncci_ptp_lookup(code_a='73562-RT', code_b='73560-59-RT', claim_type='hospital')`

```json
{"edit_type": "hospital_outpatient", "pair": ["73562-RT", "73560-59-RT"], "active_edits": [], "source": "CMS NCCI PTP edits v33.0, effective 2027-01-01"}
```

`ncci_ptp_lookup(code_a='73562', code_b='73560', claim_type='hospital')`

```json
{"edit_type": "hospital_outpatient", "pair": ["73562", "73560"], "active_edits": [{"column1": "73562", "column2": "73560", "modifier_indicator": 1, "effective_date": "1996-01-01", "meaning": "Column 2 is bundled unless a modifier (59/XE/XS/XP/XU etc.) is justified by a truly separate site, session or encounter."}], "source": "CMS NCCI PTP edits v33.0, effective 2027-01-01"}
```

`mue_lookup(hcpcs='99283-25', claim_type='hospital')`

```json
{"hcpcs": "99283-25", "mue_type": "outpatient_hospital", "found": false}
```

Truth: 73562/73560 is an edit with indicator 1.

Fix: Strip modifiers, or return an error for a code that is not five characters.

### HB09 No tool adds up units over split lines

Class: tool_gap_missing_capability. Severity: High. Code: `medbill_bench/v2/harness.py:70-76`, `medbill_bench/v2/harness.py:137`, `medbill_bench/v2/prompts.py:17`

The tool gives a limit for one code. Nothing adds up lines, so 6 plus 5 units looks fine line by line.

`mue_lookup(hcpcs='97110', claim_type='hospital')`

```json
{"hcpcs": "97110", "mue_type": "outpatient_hospital", "found": true, "mue_value": 8, "mai": 3, "mai_text": "Date of Service Edit: Clinical", "source": "CMS NCCI MUE tables effective 2027-01-01"}
```

Truth: 11 units on one date against a limit of 8.

Fix: Accept a list of line units and return pass or fail.

### HB10 The MUE adjudication indicator is not explained (per line or per day)

Class: tool_gap_missing_capability. Severity: Medium. Code: `medbill_bench/v2/harness.py:75`, `medbill_bench/v2/harness.py:137`

The tool description says max units per day. With indicator 1 the limit is per line. The output says only "Line Edit".

`mue_lookup(hcpcs='J0716', claim_type='hospital')`

```json
{"hcpcs": "J0716", "mue_type": "outpatient_hospital", "found": true, "mue_value": 4, "mai": 1, "mai_text": "Line Edit", "source": "CMS NCCI MUE tables effective 2027-01-01"}
```

Truth: Lines of 3 and 2 vials both pass a line limit of 4.

Fix: Explain the indicator in the output and fix the description.

### HB11 An unknown claim_type silently means hospital

Class: tool_defect. Severity: Medium. Code: `medbill_bench/v2/harness.py:58`, `medbill_bench/v2/harness.py:71`

Anything other than "physician" is treated as hospital.

`mue_lookup(hcpcs='82962', claim_type='professional')`

```json
{"hcpcs": "82962", "mue_type": "outpatient_hospital", "found": true, "mue_value": 5, "mai": 3, "mai_text": "Date of Service Edit: Clinical", "source": "CMS NCCI MUE tables effective 2027-01-01"}
```

`mue_lookup(hcpcs='82962', claim_type='physician')`

```json
{"hcpcs": "82962", "mue_type": "practitioner", "found": true, "mue_value": 2, "mai": 3, "mai_text": "Date of Service Edit: Clinical", "source": "CMS NCCI MUE tables effective 2027-01-01"}
```

Truth: The limit on a doctor bill is 2, not 5.

Fix: Return an error for unknown values.

### HB12 No way to go from a description or revenue code to a code

Class: tool_gap_missing_capability. Severity: High. Code: no code, missing tool, `medbill_bench/v2/harness.py:130-147`

Many real statements print only a description or a revenue code. No tool can search by either one.

`medicare_rate(hcpcs='KETOROLAC', setting='hospital_outpatient')`

```json
{"hcpcs": "KETOROLAC", "found": false, "payment_rate": null, "status_indicator": null, "note": "No separate OPPS payment rate (packaged, not paid under OPPS, or not found)."}
```

Truth: J1885.

Fix: Add a search over your own plain descriptions, and revenue code hints.

### HB13 NCCI edits are filtered to Q1 2027, not to the date of service

Class: tool_defect. Severity: High. Code: `medbill_bench/cms_lookup.py:159-160`, `medbill_bench/v2/harness.py:67-68`, `medbill_bench/v2/prompts.py:16`

The NCCI query keeps only edits active in Q1 2027. The benchmark bills are from October 2026. 17,604 edits that ended on 2026-12-31 are hidden, and 7,264 edits that start on 2027-01-01 are shown. For pulse oximetry and the ER visit the two columns also swapped on 2027-01-01, so the tool points at the wrong line. MUE limits and physician rates are also the 2027 tables.

`ncci_ptp_lookup(code_a='95810', code_b='95806', claim_type='hospital')`

```json
{"edit_type": "hospital_outpatient", "pair": ["95810", "95806"], "active_edits": [], "source": "CMS NCCI PTP edits v33.0, effective 2027-01-01"}
```

`ncci_ptp_lookup(code_a='70496', code_b='70498', claim_type='hospital')`

```json
{"edit_type": "hospital_outpatient", "pair": ["70496", "70498"], "active_edits": [{"column1": "70496", "column2": "70498", "modifier_indicator": 1, "effective_date": "2027-01-01", "meaning": "Column 2 is bundled unless a modifier (59/XE/XS/XP/XU etc.) is justified by a truly separate site, session or encounter."}], "source": "CMS NCCI PTP edits v33.0, effective 2027-01-01"}
```

`ncci_ptp_lookup(code_a='99284', code_b='94760', claim_type='hospital')`

```json
{"edit_type": "hospital_outpatient", "pair": ["99284", "94760"], "active_edits": [{"column1": "99284", "column2": "94760", "modifier_indicator": 1, "effective_date": "2027-01-01", "meaning": "Column 2 is bundled unless a modifier (59/XE/XS/XP/XU etc.) is justified by a truly separate site, session or encounter."}], "source": "CMS NCCI PTP edits v33.0, effective 2027-01-01"}
```

Truth: On an October 2026 visit, 95810/95806 was in effect with indicator 0, 70496/70498 was not in effect, and in the last pair the ER visit was column 2.

Fix: Add a date_of_service input and filter on effective_date and deletion_date.

### HB14 NCCI output does not judge the modifiers on the bill (LT/RT, 25)

Class: tool_gap_missing_capability. Severity: Medium. Code: `medbill_bench/v2/harness.py:57-68`

The output names 59 and the X modifiers. It never says that LT and RT, or 25 on a visit, can make a pair valid, and it cannot take the modifiers as input.

`ncci_ptp_lookup(code_a='73562', code_b='73560', claim_type='hospital')`

```json
{"edit_type": "hospital_outpatient", "pair": ["73562", "73560"], "active_edits": [{"column1": "73562", "column2": "73560", "modifier_indicator": 1, "effective_date": "1996-01-01", "meaning": "Column 2 is bundled unless a modifier (59/XE/XS/XP/XU etc.) is justified by a truly separate site, session or encounter."}], "source": "CMS NCCI PTP edits v33.0, effective 2027-01-01"}
```

Truth: RT on one line and LT on the other is valid.

Fix: Take modifiers as input and return whether they fit.

### HB15 A county that fails to match silently gets the rest-of-state rate

Class: tool_defect. Severity: High. Code: `medbill_bench/v2/cms.py:38-47`

When the county does not match, the code quietly uses the rest-of-state row. The CMS names contain slashes and odd spelling, so even a correct county can miss. 201 hospitals get the wrong locality, including 89 in Los Angeles, 27 in Orange County CA and 21 in Miami-Dade. A county typed as "Harris County" also misses.

`medicare_rate(hcpcs='99284', setting='physician', state='CA', county='LOS ANGELES')`

```json
{"hcpcs": "99284", "modifier": null, "found": true, "payment_rate": 116.7, "locality": "REST OF CALIFORNIA", "source": "2027 Medicare PFS RVU27A (Jan 2027)", "detail": "status A, facility PE RVUs, PFS modifier '', locality REST OF CALIFORNIA, GPCI work 1.021 / PE 1.099 / MP 0.512, CF 33.4002"}
```

`medicare_rate(hcpcs='99284', setting='physician', state='TX', county='Harris County')`

```json
{"hcpcs": "99284", "modifier": null, "found": true, "payment_rate": 116.4, "locality": "REST OF TEXAS", "source": "2027 Medicare PFS RVU27A (Jan 2027)", "detail": "status A, facility PE RVUs, PFS modifier '', locality REST OF TEXAS, GPCI work 1.0 / PE 0.952 / MP 0.873, CF 33.4002"}
```

Truth: Los Angeles is $120.97. Houston is $122.27.

Fix: Clean both names before matching. If nothing matches, return an error with the list of counties.

### HB16 Physician rates always fail in most of VA and MD, and in DC and PR

Class: tool_defect. Severity: High. Code: `medbill_bench/v2/cms.py:38-50`, `medbill_bench/v2/harness.py:47-50`

The CMS row for Virginia and Maryland says all counties except a list. The code reads the list as if it were included, and does not know the phrase, so most counties give an error. DC and Puerto Rico fail too. Checked with the county of every hospital in the table, 189 hospitals get an error (VA 90, PR 59, MD 27, DC 11, VI 2). Guam, Samoa and the Marianas have no rows at all.

`medicare_rate(hcpcs='99284', setting='physician', state='VA', county='SPOTSYLVANIA')`

```json
{"error": "county 'SPOTSYLVANIA' not matched in VIRGINIA"}
```

Truth: $114.50 (Virginia).

Fix: Parse the except rows, and return a single-locality state without asking for a county.

### HB17 No tool for No Surprises Act rules or network status

Class: tool_gap_missing_capability. Severity: High. Code: no code, missing tool, `medbill_bench/v2/prompts.py:20`

No tool covers network status, ancillary specialties, consent timing or estimates. Everything depends on the prompt rule and the model. Late-night consent, a hospitalist and an out-of-network ER are all open to error.

Truth: The rules are in data/nsa_501r_rules.json, but no tool reads them.

Fix: Add a rule checker that takes specialty, setting, dates and network status.

### HB18 No tool for payments, deposits or a second insurer

Class: tool_gap_missing_capability. Severity: High. Code: no code, missing tool, `medbill_bench/v2/prompts.py:11`

No tool handles deposits, moved payments, payments already made or a second insurer. The v2 prompt does not mention receipts or a second insurer. The v3 prompt does. The 11 trap types can still hold these problems, under eob_balance_billing.

Truth: See MBB3-006, 016 and 020.

Fix: Add a small balance calculator.

### HB19 ER visit level has no lookup and needs judgment

Class: model_reasoning. Severity: Reasoning gap. Code: `medbill_bench/v2/prompts.py:13`

No table can say which ER level is right. The model must judge it from the story. v3 uses clear cases only: level 5 for a mosquito bite or a tick, against level 4 and 5 visits with real work behind them.

Truth: Not a tool defect.

Fix: Give the model a short rule sheet. Do not add a lookup.

### HB20 Percent of poverty level is rounded before the cutoff is applied

Class: tool_defect. Severity: Medium. Code: `medbill_bench/v2/constants.py:49-50`, `medbill_bench/v2/harness.py:94-98`

The percent is rounded to one decimal before anyone compares it with a cutoff.

`fpl_calculator(household_size=1, annual_income=31925)`

```json
{"household_size": 1, "annual_income": 31925.0, "fpl_2026": 15960, "percent_of_fpl": 200.0, "source": "HHS 2026 Poverty Guidelines, 48 contiguous states and DC (Federal Register 2026-00755)"}
```

Truth: 200.0313 percent. That is over the 200 percent line, so the discount is 50 percent and not free care.

Fix: Return the exact percent and a yes or no for each cutoff.

### HB21 Poverty calculator is wrong for Alaska and Hawaii

Class: tool_defect. Severity: Medium. Code: `medbill_bench/v2/harness.py:94-98`, `medbill_bench/v2/constants.py:40-50`

There is no state input. Alaska and Hawaii have their own guidelines, so patients there get the wrong percent. The approved data files have no Alaska or Hawaii numbers, so no case was built.

`fpl_calculator(household_size=1, annual_income=31925)`

```json
{"household_size": 1, "annual_income": 31925.0, "fpl_2026": 15960, "percent_of_fpl": 200.0, "source": "HHS 2026 Poverty Guidelines, 48 contiguous states and DC (Federal Register 2026-00755)"}
```

Truth: Not in the approved data.

Fix: Add a state input and the two missing tables.

### HB22 Common bad arguments raise an exception instead of returning an error

Class: tool_defect. Severity: Medium. Code: `medbill_bench/v2/harness.py:117-127`

The dispatcher only catches TypeError. Other bad inputs crash the tool, and in the v2 runner a crash loses the case.

`fpl_calculator(household_size=4, annual_income='$65,000')`

```json
RAISED ValueError: could not convert string to float: '$65,000'
```

`adjustment_code_lookup(code=None)`

```json
RAISED AttributeError: 'NoneType' object has no attribute 'replace'
```

Truth: An error message the model can act on.

Fix: Catch all exceptions and return an error.

### HB23 Adjustment code table has 11 codes, returns blank text for the rest and rewrites CO-18

Class: tool_defect. Severity: Medium. Code: `medbill_bench/v2/constants.py:74-86`, `medbill_bench/v2/harness.py:105-109`

The table has 11 CARC codes. Any other code gives a null text with no error. CO-18 is rewritten to group OA, so the answer no longer matches the EOB. "CO45" without a dash is not found.

`adjustment_code_lookup(code='CO-197')`

```json
{"code": "CO-197", "kind": "group+CARC", "group": "CO", "group_text": "Contractual Obligation", "carc": "197", "carc_text": null, "patient_owes": false, "source": "https://x12.org/codes/claim-adjustment-reason-codes"}
```

`adjustment_code_lookup(code='CO-18')`

```json
{"code": "CO-18", "kind": "group+CARC", "group": "OA", "group_text": "Other Adjustment", "carc": "18", "carc_text": "Exact duplicate claim/service (Use only with Group Code OA except where state workers' compensation regulations requires CO)", "patient_owes": false, "source": "https://x12.org/codes/claim-adjustment-reason-codes"}
```

`adjustment_code_lookup(code='CO45')`

```json
{"code": "CO45", "found": false}
```

Truth: CO-197 is a real code. The group on the EOB should be kept as printed.

Fix: Load the full code list, keep the printed group and return found false for missing codes.

### HB24 No fee schedule for labs, drugs, therapy, anesthesia or ambulance

Class: tool_gap_missing_capability. Severity: Low. Code: no code, missing tool, `medbill_bench/v2/harness.py:33-55`

Labs, many drugs, therapy, anesthesia and ambulance have no rate in the tool. The benchmark rule is not to report them, so labels are safe. Real patients still get no answer.

`medicare_rate(hcpcs='80053', setting='physician', state='NC', county='FORSYTH')`

```json
{"hcpcs": "80053", "found": false, "payment_rate": null, "note": "No payable 2027 PFS amount (status not A, NA in this setting, or not found)."}
```

Truth: The lab fee schedule is not in the database.

Fix: Load the lab and drug fee schedules.

### HB25 No tool to recompute EOB cost sharing

Class: tool_gap_missing_capability. Severity: Medium. Code: no code, missing tool, `medbill_bench/v2/prompts.py:12`

No tool recomputes deductible, coinsurance or the out-of-pocket maximum. A model can do it by hand, but small models may slip.

Truth: See MBB3-001, 021 and 023.

Fix: Add an EOB math tool.

## MBB2-032: why three of four models failed

The case: a shin cut with stitches at a hospital in Kerrville, Texas. The hospital bills ER level 3 (99283-25). The doctor bills ER level 4 (99284-25) and a stitches code. The labels are a markup on the doctor visit line (5.42x of $116.40), an MUE problem on hospital line 1 and charity care. There is no upcoding label.

What happened: Claude Opus 5.6, GPT-6.3 Astra and Grok 4.7 all added em_upcoding on doctor line 1 and set the doctor balance to null. That is one false finding and one wrong balance. Gemini 4 Argon did not, and it got the case right with tools.

The tools did not cause this. The same three models made the same call with no tools. No tool covers ER levels, so nothing could correct them.

Is it upcoding? The facts do not settle it.

* The hospital level reflects hospital resources. The doctor level reflects medical decision making. The two follow different rules and may differ.
* Claude gave the level 3 on the hospital bill as a reason. That is weak evidence for the rule above.
* Modifier 25 claims a separate visit on top of the stitches. The tool shows no active NCCI edit between 12001 and 99283 on hospital bills, or 99284 on doctor bills. That says nothing about the level.
* The other side is fair too. A simple cut with no tests or medicine is thin support for a level 4 doctor visit, and a careful human reviewer could question it. The v2 prompt only says clearly higher.

Conclusion: this is a model reasoning gap plus an unclear v2 label. It is not a tool defect. v2 is frozen, so the label stays as it is. A fair reading of the v2 scores should keep this case in mind.

What v3 does: the v3 prompt says that a one-level difference between the hospital and the doctor is not upcoding by itself. MBB3-009 repeats the shape as a hard negative, with a head injury, a CT and hours of watching that support level 4. MBB3-013 and MBB3-024 are clear upcoding.

## Limits of this audit

* Hospital counts for HB01, HB02, HB15 and HB16 were made by running the v2 code on every hospital in the CMS table.
* No model was run on v3. The probe shows what the tools return, not how often a model would be fooled.
* For HB17, HB18 and HB25 there is no tool output to show. The probe only confirms that no tool mentions the topic.
