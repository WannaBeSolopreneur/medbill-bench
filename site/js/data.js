/* Verified facts for the five bills on this page. Every number comes from the files below.
   Bills and answer keys: dataset_v3/cases/MBB3-0xx/{ground_truth.json,patient_context.txt,extracted/*.txt}
   Model results on MBB3-022: results/v3/predictions/openrouter_<model>/MBB3-022.json
   What to say: dataset_dispute/cases/MBD-009/oracle.json
   Row badges come from status: trap (planted in the answer key) and gap (a real gap on the paper, not in the answer key) show a red Issue. Everything else is OK, which only screen readers hear.
   Each line: n, name, code, amt, status[], mean, why, proof, ask. Names are our own plain words. */
window.V2_DATA = (() => {
  const ER = 'Rule: 45 CFR 149.410 limits what an out-of-network ER can bill a patient. Case MBB3-022.';
  const POLICY = 'Policy: Medicare lists this hospital as a private nonprofit (CCN 140166). Case MBB3-009.';
  const AID = 'This charge matches Riley\'s visit. The aid discount covers the whole hospital bill, this line included.';
  return {
    cases: {
      'MBB3-022': {
        hospital: 'Cumberland Medical Center', place: 'Crossville, TN', date: '10/11/2026', patient: 'Avery Synthetica',
        lines: [
          { n: '001', name: 'Forearm splint', code: '29125-LT', amt: 491.84, status: ['normal', 'wide'],
            mean: 'A forearm splint to hold the wrist still. LT means left side.',
            why: 'Avery got this splint, so the charge fits. The issue is the balance. The insurer statement leaves Avery $372.90 of it, as out-of-network care.',
            proof: ER, ask: 'Please bill me only my in-network share of this emergency charge.' },
          { n: '002', name: 'ER visit, level 4', code: '99284-25', amt: 1195.56, status: ['odd', 'wide'],
            mean: 'The hospital charge for the ER visit. Levels run from 1 to 5. The 25 marks it as separate from the splint.',
            why: 'Level 4 can look high for a wrist injury. X-rays, IV pain medicine, and a splint support it. The issue is the balance: the insurer statement leaves Avery $822.55.',
            proof: 'Answer key: this line is supported in case MBB3-022. Rule for the balance: 45 CFR 149.410.',
            ask: 'I am not questioning the visit level. Please bill me only my in-network share.' },
          { n: '003', name: 'Wrist X-ray', code: '', amt: 236.97, status: ['gap', 'wide'],
            mean: 'X-ray pictures of the wrist, 3 or more views. Avery had this test.',
            why: 'The hospital bill gives no code, so the price is harder to check. Only the insurer statement shows 73110. The bill says codes come later, on the claim. It is a gap to ask about, not a proven error.',
            proof: 'Record: the hospital bill and insurer statement in case MBB3-022. The answer key does not count the blank code as an error.',
            ask: 'Please send the CPT or HCPCS code for every line. Is this X-ray billed as 73110?' },
          { n: '004', name: 'Morphine, 4 mg by IV', code: '', amt: 74.24, status: ['normal', 'wide'],
            mean: 'One dose of strong pain medicine, given through a vein.',
            why: 'This charge fits the visit. It has no code on either paper, but the drug and dose are named. The issue is the balance: the insurer statement leaves Avery $61.62.',
            proof: ER, ask: 'Please bill me only my in-network share of this medicine.' }
        ],
        sums: [['Total charges', '$1,998.61'], ['Insurer paid', '-$582.36']],
        balance: { name: 'Balance due', amt: 1416.25, status: ['trap'],
          mean: 'What the hospital says Avery owes after the insurer paid $582.36.',
          why: 'For emergency care, an out-of-network hospital can bill only the in-network share. The deductible was met, so that is 30% of $1,164.74, or $349.42. The bill asks for $1,066.83 more. In real cases the plan\'s recognized amount sets the exact base. This example uses the allowed amount.',
          proof: 'No Surprises Act rules: 45 CFR 149.410 for the hospital and 45 CFR 149.110 for the plan. Case MBB3-022.',
          ask: 'Please reduce the balance to $349.42. Hold the account while my plan corrects the claim.' },
        fixed: { name: 'Correct balance', amt: 349.42, status: ['normal'],
          mean: 'What Avery should owe once the claim is corrected.',
          why: 'This is the in-network share: 30% of the $1,164.74 allowed amount, with the deductible already met. It is $1,066.83 less than the bill.',
          proof: 'Answer key: correct balance $349.42 in case MBB3-022. Rule: 45 CFR 149.410.',
          ask: 'Please send me a corrected bill that shows $349.42.' },
        help: { name: 'Financial help notice', status: ['gap'],
          mean: 'The bill says: \u201cNeed help paying? Ask about financial assistance and payment plans.\u201d It hints that help exists.',
          why: 'The notice omits who qualifies and how to apply. Under IRS section 501(r), nonprofit hospitals must have a written aid policy. They must publicize it and note it on bills. Nonprofit status here is a strong clue, not proof. The hospital\'s policy sets who qualifies. Avery\'s income is not given.',
          proof: 'Record: Medicare Hospital General Information, CCN 440009, listed as a private voluntary nonprofit. The answer key does not count this notice as an error.',
          ask: 'Please send your financial assistance policy and application. Who qualifies, and how do I apply?',
          link: ['MBB3-009', 'See a bill where this changes the balance', 'Case MBB3-009, nonprofit charity care'] }
      },

      'MBB3-008': {
        tab: ['Unbundling', 'Two tests, one night'], corrected: 140.37, // shown beside the struck balance
        hospital: 'Insight Hospital And Medical Center Trumbull', place: 'Warren, OH', date: '10/13/2026', patient: 'Taylor Notreal',
        head: 'Two tests billed for one night', text: 'Taylor slept one night at the sleep center. The bill also charges for a home sleep test. Medicare\'s pair rule said these codes should not be billed together.',
        from: ['Patient share billed', '$175.67'], to: ['Correct share', '$140.37'],
        lines: [
          { n: '01', name: 'Overnight sleep study', code: '95810', amt: 2775.82, status: ['normal'],
            mean: 'A night in the hospital sleep lab with sensors on, while a technician watches.',
            why: 'This matches Taylor\'s notes: one night at the center, with sensors and a technician watching.',
            proof: 'Record: the patient\'s notes and the answer key for case MBB3-008.',
            ask: 'Nothing to dispute here. You can ask for the sleep study report for your records.' },
          { n: '02', name: 'Home sleep test', code: '95806', amt: 794.01, status: ['trap'],
            mean: 'A sleep test done without a technician watching, usually at home.',
            why: 'Taylor describes no home test. Medicare\'s NCCI rule paired this code with 95810, and no modifier could separate them. The edit was in effect through 12/31/2026 and applied to this October 2026 visit. The line added $35.30 to the share.',
            proof: 'Table: Medicare NCCI hospital edits, pair 95810 and 95806, modifier indicator 0. Case MBB3-008.',
            ask: 'Why is a home sleep test billed with my overnight study? Please remove line 02 and correct the claim.' }
        ],
        sums: [['Total charges', '$3,569.83'], ['Insurer paid', '-$1,581.03'], ['Plan discount', '-$1,813.13']],
        balance: { name: 'Balance due', amt: 175.67, status: ['trap'],
          mean: 'Taylor\'s 10% share of the allowed amounts for both lines.',
          why: 'It includes $35.30 for the home sleep test. Without that line, the share is $140.37.',
          proof: 'Record: the insurer statement lists $140.37 for 95810 and $35.30 for 95806. Case MBB3-008.',
          ask: 'Please hold this balance until line 02 is reviewed. My share should be $140.37.' }
      },

      'MBB3-012': {
        tab: ['Extreme markup', '5.51 times Medicare'],
        hospital: 'Southern Ohio Medical Center', place: 'Portsmouth, OH', date: '10/23/2026', patient: 'Drew Mockford, self-pay',
        head: 'A high price you can negotiate', text: 'Drew pays cash. The knee scope costs 5.51 times the Medicare outpatient rate. That is not an error and does not change what is owed. It can help Drew negotiate.',
        from: ['Balance billed', '$20,640.23'], to: ['Correct balance', '$20,640.23'],
        lines: [
          { n: '01', name: 'Knee scope, right knee', code: '29881-RT', amt: 18415.87, status: ['trap'],
            mean: 'Surgery through small cuts to trim torn knee cartilage. RT means right side.',
            why: 'The code fits the surgery. The flag is price: this is 5.51 times Medicare\'s $3,342.87 rate. Hospitals may charge more than Medicare pays. Use this to negotiate, not as proof of an error.',
            proof: 'Table: Medicare outpatient rates (OPPS) for 29881, computed as relative weight times the conversion factor. Case MBB3-012.',
            ask: 'What is your self-pay price for 29881? Can it be closer to the $3,342.87 Medicare rate?' },
          { n: '02', name: 'Anesthesia supplies', code: '', amt: 1186.40, status: ['normal'],
            mean: 'The gas and supplies that kept Drew asleep during surgery.',
            why: 'This is expected with a knee scope. The bill prints no code, so there is no rate to compare.',
            proof: 'Answer key: nothing is flagged on this line in case MBB3-012.',
            ask: 'Is this included in your self-pay package price for the surgery?' },
          { n: '03', name: 'Nausea medicine, 4 units', code: 'J2405', amt: 93.56, status: ['odd'],
            mean: 'An anti-nausea drug given by injection. It is billed per milligram, so 4 units means 4 mg.',
            why: 'This may look like another price to challenge. Medicare packages this drug into the surgery payment and sets no separate rate. That leaves no fair comparison.',
            proof: 'Table: Medicare outpatient status N, which means packaged. Answer key: supported in case MBB3-012.',
            ask: 'Is this medicine included in your self-pay package price?' },
          { n: '04', name: 'Recovery room, first hour', code: '', amt: 944.40, status: ['normal'],
            mean: 'Nursing care and monitoring while Drew woke up after surgery.',
            why: 'This is expected after same-day surgery. The bill prints no code, so there is no rate to compare.',
            proof: 'Answer key: nothing is flagged on this line in case MBB3-012.',
            ask: 'Is recovery time included in your self-pay package price?' }
        ],
        sums: [['Total charges', '$20,640.23']],
        balance: { name: 'Balance due', amt: 20640.23, status: ['odd'],
          mean: 'The full charges. Drew has no insurance, so nothing was taken off.',
          why: 'The lines add up. The balance stays $20,640.23 unless the hospital agrees to a lower price. The hospital is a nonprofit, but household income is 545.3% of the poverty level. The benchmark\'s aid limit is 400%.',
          proof: 'Answer key: correct balance $20,640.23 in case MBB3-012.',
          ask: 'What discount do you offer self-pay patients? Can you put the lower price in writing?' }
      },

      'MBB3-005': {
        tab: ['Unit limit', '11 units, daily limit of 8'],
        hospital: 'Scotland Memorial Hospital', place: 'Laurinburg, NC', date: '10/06/2026', patient: 'Emerson Sampleton',
        head: 'More therapy than the visit had time for', text: 'Two lines use the same therapy code: 6 units plus 5 units. That is 11 units in one day, or 2 hours 45 minutes. Medicare\'s review limit is 8. Emerson recalls about an hour.',
        from: ['Patient share billed', '$88.29'], to: ['Share at 8 units', '$69.53'],
        lines: [
          { n: '001', name: 'Therapy exercise, 6 units', code: '97110', amt: 551.76, status: ['trap'],
            mean: 'Guided exercise with a therapist. One unit is 15 minutes, so 6 units is an hour and a half.',
            why: 'With line 002, this makes 11 units in one day. Going over 8 prompts a review. It is not a legal cap, so good records could support more.',
            proof: 'Table: Medicare unit limits (MUE) for 97110, 8 per day on this claim type. Case MBB3-005.',
            ask: 'Please send the therapy notes that show my exercise minutes on 10/06/2026.' },
          { n: '002', name: 'Therapy exercise, 5 units', code: '97110', amt: 459.80, status: ['trap'],
            mean: 'The same guided exercise code on a second line. Five units is an hour and 15 minutes.',
            why: 'Lines 001 and 002 add up to 2 hours 45 minutes. Emerson recalls about an hour. Going over 8 units a day prompts a review. It is not a legal cap.',
            proof: 'Table: Medicare unit limits (MUE) for 97110, 8 per day on this claim type. Case MBB3-005.',
            ask: 'Why is this code split over two lines? Please check the units against the therapist\'s timed notes.' },
          { n: '003', name: 'First therapy evaluation', code: '97161', amt: 286.77, status: ['normal'],
            mean: 'The therapist\'s first check of the problem, used to plan treatment.',
            why: 'This was Emerson\'s first visit, and the therapist checked the shoulder. One evaluation fits.',
            proof: 'Record: the patient\'s notes and the answer key for case MBB3-005.',
            ask: 'Nothing to dispute here. You can ask for a copy of the evaluation.' }
        ],
        sums: [['Total charges', '$1,298.33'], ['Insurer paid', '-$353.14'], ['Plan discount', '-$856.90']],
        balance: { name: 'Balance due', amt: 88.29, status: ['trap'],
          mean: 'Emerson\'s 20% share of the allowed amounts for all three lines.',
          why: 'It includes 3 units above the daily review limit. At 8 units the share is $69.53. If the notes show about an hour, even fewer units may fit.',
          proof: 'Answer key: correct share $69.53 in case MBB3-005.',
          ask: 'Please hold this balance while you review the 97110 units. Correct the claim if the notes do not support them.' }
      },

      'MBB3-009': {
        tab: ['Nonprofit charity care', '50% off by policy'],
        hospital: 'St. Mary\'s Hospital', place: 'Decatur, IL', date: '10/10/2026', patient: 'Riley Sampleton, uninsured',
        head: 'The discount the bill does not explain', text: 'Riley lives alone and earns $31,925, or 200.03% of the poverty level. The hospital is a nonprofit. The benchmark default policy gives that income 50% off. Each hospital sets its own policy.',
        from: ['Hospital balance', '$2,316.13'], to: ['After 50% aid', '$1,158.06'],
        lines: [
          { n: '1', name: 'Head CT scan', code: '70450', amt: 403.51, status: ['normal', 'wide'],
            mean: 'A scan that looks for bleeding or injury inside the head.', why: AID, proof: POLICY,
            ask: 'Please apply your financial assistance policy to this charge.' },
          { n: '2', name: 'Blood cell count', code: '85025', amt: 129.70, status: ['normal', 'wide'],
            mean: 'A lab test that counts the different cells in the blood.', why: AID, proof: POLICY,
            ask: 'Please apply your financial assistance policy to this charge.' },
          { n: '3', name: 'Basic blood chemistry', code: '80048', amt: 161.97, status: ['normal', 'wide'],
            mean: 'A lab test of salts, sugar, and kidney function.', why: AID, proof: POLICY,
            ask: 'Please apply your financial assistance policy to this charge.' },
          { n: '4', name: 'ER visit, level 3', code: '99283-25', amt: 877.50, status: ['odd', 'wide'],
            mean: 'The hospital charge for the ER visit. The 25 marks it as separate from the stitches.',
            why: 'The doctor billed level 4 and the hospital billed level 3. Different rules score each, so both can be right. The aid discount still applies here.',
            proof: 'Answer key: case MBB3-009 lists the two levels as supported.',
            ask: 'I am not questioning the visit level. Please apply your financial assistance policy.' },
          { n: '5', name: 'Blood draw', code: '36415', amt: 34.38, status: ['normal', 'wide'],
            mean: 'Taking blood from a vein for the lab tests.', why: AID, proof: POLICY,
            ask: 'Please apply your financial assistance policy to this charge.' },
          { n: '6', name: 'Stitches, small face cut', code: '12011', amt: 709.07, status: ['odd', 'wide'],
            mean: 'Closing the forehead cut. This is the hospital\'s part of the charge.',
            why: 'The doctor bill lists the same code, which is normal. The hospital charges for room and supplies. The doctor charges for the work. The aid discount still applies here.',
            proof: 'Answer key: case MBB3-009 lists the two stitches charges as supported.',
            ask: 'Please apply your financial assistance policy to this charge.' }
        ],
        sums: [['Total charges', '$2,316.13']],
        balance: { name: 'Balance due', amt: 2316.13, status: ['trap'],
          mean: 'The full hospital charges. Riley is uninsured, so nothing was taken off.',
          why: 'Nonprofit hospitals need a written aid policy under IRS section 501(r). Riley\'s income is $5 over the 200% line. That fits the 50% tier, not free care. The benchmark default policy cuts $2,316.13 to $1,158.06. Hospitals set their own limits.',
          proof: 'Table: 2026 poverty level, $15,960 for one person. Medicare hospital record: private nonprofit, CCN 140166. Case MBB3-009.',
          ask: 'Please send your financial assistance policy and application. Hold this account while I apply.' },
        help: { name: 'Financial help notice', status: ['trap'],
          mean: 'The bill says: \u201cNeed help paying? Ask about financial assistance and payment plans.\u201d',
          why: 'The notice does not mention nonprofit status, who qualifies, or how to apply. Riley\'s income fits the 50% tier of the benchmark default policy. That is worth $1,158.07 here. The hospital\'s own policy sets the real limits.',
          proof: 'Rule: IRS section 501(r) calls for a written policy and notice on bills. Answer key: financial help is the planted issue in case MBB3-009.',
          ask: 'Please send your financial assistance policy and application. Who qualifies, and how do I apply?' },
        extra: { title: 'Separate doctor bill', from: 'Emergency Physicians of Decatur PLLC', n: 'Dr.', name: 'ER doctor services', code: '99284-25, 12011', amt: 706.09, status: ['odd'],
          mean: 'The ER doctor\'s own bill: $459.55 for a level 4 visit and $246.54 for the stitches.',
          why: 'This is a separate doctors\' group, so the hospital discount does not change it here. A head CT, blood tests, and hours of watching after a head injury support level 4.',
          proof: 'Answer key: correct doctor balance $706.09 in case MBB3-009.',
          ask: 'Does the hospital\'s financial assistance policy cover this doctors\' group? If not, do you have your own?' }
      }
    },
    corrected: 349.42,

    /* flags: rows the model wrongly accused. state: how the balance row is marked. */
    models: {
      opus: { found: '1 of 1', alarms: '0', owed: '$349.42', state: 'ok', flags: [], line: 'Caught: $1,066.83 overcharge',
        text: 'Caught it. It found the $1,066.83 overcharge and the $349.42 Avery should owe.' },
      ministral: { found: '0 of 1', alarms: '4', owed: '$0.00', state: 'miss', flags: [0, 1, 2], line: 'Missed. It also called Avery uninsured',
        text: 'Missed it. It flagged three single charges, not the full balance. It wrongly called Avery uninsured and said Avery owes $0.00.',
        note: 'Its alarm on the X-ray was about price. It did not mention the missing code.' },
      gemma: { found: '0 of 1', alarms: '1', owed: '$1,416.25', state: 'miss', flags: [1], line: 'Missed. It accepted the full balance',
        text: 'Missed it. It wrote: \u201cThe patient is in-network, so No Surprises Act violation does not apply.\u201d It also wrongly questioned the ER visit level.',
        note: 'The automatic grader gave credit for naming the category. But the answer ruled that issue out, so we show a miss. Its \u201cnone found\u201d entries are not alarms.' }
    }
  };
})();
