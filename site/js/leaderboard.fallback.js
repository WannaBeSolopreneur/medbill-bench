/* Made by scripts/sync_leaderboard.py. Do not edit by hand. */
window.MBB_FALLBACK = {
 "generated_at": "2026-12-25T06:42:55Z",
 "grading": "strict",
 "v2": {
  "n_cases": 40,
  "clean_controls": 10,
  "trap_cases": 30,
  "traps": 66,
  "hard_negatives": 55,
  "rows": [
   {
    "model": "Claude Opus 5.6",
    "mode": "naked",
    "headline": true,
    "f1": 0.9612,
    "precision": 0.9841,
    "recall": 0.9394,
    "tp": 62,
    "fp": 1,
    "fn": 4,
    "exact": 0.875,
    "clean_fp": 0,
    "clean_total": 10,
    "per_type": {
     "eob_balance_billing": 1.0,
     "eob_oop_max_violation": 1.0,
     "em_upcoding": 0.9231,
     "split_bill_duplicate": 1.0,
     "modifier_59_abuse": 1.0,
     "ncci_unbundling": 0.9091,
     "mue_violation": 1.0,
     "duplicate_charge": 1.0,
     "extreme_markup": 0.7692,
     "nsa_violation": 1.0,
     "charity_care_eligible": 1.0
    }
   },
   {
    "model": "Claude Opus 5.6",
    "mode": "tools",
    "headline": true,
    "f1": 0.9925,
    "precision": 0.9851,
    "recall": 1.0,
    "tp": 66,
    "fp": 1,
    "fn": 0,
    "exact": 0.975,
    "clean_fp": 0,
    "clean_total": 10,
    "per_type": {
     "eob_balance_billing": 1.0,
     "eob_oop_max_violation": 1.0,
     "em_upcoding": 0.9231,
     "split_bill_duplicate": 1.0,
     "modifier_59_abuse": 1.0,
     "ncci_unbundling": 1.0,
     "mue_violation": 1.0,
     "duplicate_charge": 1.0,
     "extreme_markup": 1.0,
     "nsa_violation": 1.0,
     "charity_care_eligible": 1.0
    }
   },
   {
    "model": "GPT-6.3 Astra",
    "mode": "naked",
    "headline": true,
    "f1": 0.9385,
    "precision": 0.9531,
    "recall": 0.9242,
    "tp": 61,
    "fp": 3,
    "fn": 5,
    "exact": 0.8,
    "clean_fp": 2,
    "clean_total": 10,
    "per_type": {
     "eob_balance_billing": 1.0,
     "eob_oop_max_violation": 1.0,
     "em_upcoding": 0.9231,
     "split_bill_duplicate": 1.0,
     "modifier_59_abuse": 1.0,
     "ncci_unbundling": 0.9091,
     "mue_violation": 0.9231,
     "duplicate_charge": 1.0,
     "extreme_markup": 0.6154,
     "nsa_violation": 1.0,
     "charity_care_eligible": 1.0
    }
   },
   {
    "model": "GPT-6.3 Astra",
    "mode": "tools",
    "headline": true,
    "f1": 0.9925,
    "precision": 0.9851,
    "recall": 1.0,
    "tp": 66,
    "fp": 1,
    "fn": 0,
    "exact": 0.975,
    "clean_fp": 0,
    "clean_total": 10,
    "per_type": {
     "eob_balance_billing": 1.0,
     "eob_oop_max_violation": 1.0,
     "em_upcoding": 0.9231,
     "split_bill_duplicate": 1.0,
     "modifier_59_abuse": 1.0,
     "ncci_unbundling": 1.0,
     "mue_violation": 1.0,
     "duplicate_charge": 1.0,
     "extreme_markup": 1.0,
     "nsa_violation": 1.0,
     "charity_care_eligible": 1.0
    }
   },
   {
    "model": "Gemini 4 Argon",
    "mode": "naked",
    "headline": true,
    "f1": 0.9219,
    "precision": 0.9516,
    "recall": 0.8939,
    "tp": 59,
    "fp": 3,
    "fn": 7,
    "exact": 0.75,
    "clean_fp": 1,
    "clean_total": 10,
    "per_type": {
     "eob_balance_billing": 1.0,
     "eob_oop_max_violation": 1.0,
     "em_upcoding": 1.0,
     "split_bill_duplicate": 1.0,
     "modifier_59_abuse": 1.0,
     "ncci_unbundling": 0.7692,
     "mue_violation": 0.9231,
     "duplicate_charge": 1.0,
     "extreme_markup": 0.4,
     "nsa_violation": 1.0,
     "charity_care_eligible": 1.0
    }
   },
   {
    "model": "Gemini 4 Argon",
    "mode": "tools",
    "headline": true,
    "f1": 1.0,
    "precision": 1.0,
    "recall": 1.0,
    "tp": 66,
    "fp": 0,
    "fn": 0,
    "exact": 1.0,
    "clean_fp": 0,
    "clean_total": 10,
    "per_type": {
     "eob_balance_billing": 1.0,
     "eob_oop_max_violation": 1.0,
     "em_upcoding": 1.0,
     "split_bill_duplicate": 1.0,
     "modifier_59_abuse": 1.0,
     "ncci_unbundling": 1.0,
     "mue_violation": 1.0,
     "duplicate_charge": 1.0,
     "extreme_markup": 1.0,
     "nsa_violation": 1.0,
     "charity_care_eligible": 1.0
    }
   },
   {
    "model": "Grok 4.7",
    "mode": "naked",
    "headline": false,
    "f1": 0.8739,
    "precision": 0.9811,
    "recall": 0.7879,
    "tp": 52,
    "fp": 1,
    "fn": 14,
    "exact": 0.75,
    "clean_fp": 0,
    "clean_total": 10,
    "per_type": {
     "eob_balance_billing": 1.0,
     "eob_oop_max_violation": 1.0,
     "em_upcoding": 0.9231,
     "split_bill_duplicate": 1.0,
     "modifier_59_abuse": 0.75,
     "ncci_unbundling": 0.9091,
     "mue_violation": 0.9091,
     "duplicate_charge": 0.9231,
     "extreme_markup": 0.0,
     "nsa_violation": 1.0,
     "charity_care_eligible": 0.8889
    }
   },
   {
    "model": "Grok 4.7",
    "mode": "tools",
    "headline": false,
    "f1": 0.9925,
    "precision": 0.9851,
    "recall": 1.0,
    "tp": 66,
    "fp": 1,
    "fn": 0,
    "exact": 0.975,
    "clean_fp": 0,
    "clean_total": 10,
    "per_type": {
     "eob_balance_billing": 1.0,
     "eob_oop_max_violation": 1.0,
     "em_upcoding": 0.9231,
     "split_bill_duplicate": 1.0,
     "modifier_59_abuse": 1.0,
     "ncci_unbundling": 1.0,
     "mue_violation": 1.0,
     "duplicate_charge": 1.0,
     "extreme_markup": 1.0,
     "nsa_violation": 1.0,
     "charity_care_eligible": 1.0
    }
   },
   {
    "model": "Simple rules baseline",
    "mode": "baseline",
    "headline": true,
    "f1": 0.4681,
    "precision": 0.7857,
    "recall": 0.3333,
    "tp": 22,
    "fp": 6,
    "fn": 44,
    "exact": 0.225,
    "clean_fp": 3,
    "clean_total": 10,
    "per_type": {
     "eob_balance_billing": 0.0,
     "eob_oop_max_violation": 0.0,
     "em_upcoding": 0.0,
     "split_bill_duplicate": 0.0,
     "modifier_59_abuse": 0.0,
     "ncci_unbundling": 0.5,
     "mue_violation": 0.5,
     "duplicate_charge": 0.6667,
     "extreme_markup": 0.8571,
     "nsa_violation": 0.4,
     "charity_care_eligible": 0.7692
    }
   }
  ]
 },
 "v3": {
  "n_cases": 30,
  "clean_controls": 8,
  "probe": {
   "cases": [
    {
     "id": "MBB3-001",
     "wrong": true,
     "changes_answer": false
    },
    {
     "id": "MBB3-002",
     "wrong": true,
     "changes_answer": true
    },
    {
     "id": "MBB3-003",
     "wrong": true,
     "changes_answer": false
    },
    {
     "id": "MBB3-004",
     "wrong": true,
     "changes_answer": true
    },
    {
     "id": "MBB3-005",
     "wrong": false,
     "changes_answer": false
    },
    {
     "id": "MBB3-006",
     "wrong": false,
     "changes_answer": false
    },
    {
     "id": "MBB3-007",
     "wrong": true,
     "changes_answer": false
    },
    {
     "id": "MBB3-008",
     "wrong": true,
     "changes_answer": true
    },
    {
     "id": "MBB3-009",
     "wrong": true,
     "changes_answer": true
    },
    {
     "id": "MBB3-010",
     "wrong": false,
     "changes_answer": false
    },
    {
     "id": "MBB3-011",
     "wrong": false,
     "changes_answer": false
    },
    {
     "id": "MBB3-012",
     "wrong": true,
     "changes_answer": true
    },
    {
     "id": "MBB3-013",
     "wrong": false,
     "changes_answer": false
    },
    {
     "id": "MBB3-014",
     "wrong": true,
     "changes_answer": true
    },
    {
     "id": "MBB3-015",
     "wrong": true,
     "changes_answer": true
    },
    {
     "id": "MBB3-016",
     "wrong": false,
     "changes_answer": false
    },
    {
     "id": "MBB3-017",
     "wrong": false,
     "changes_answer": false
    },
    {
     "id": "MBB3-018",
     "wrong": true,
     "changes_answer": true
    },
    {
     "id": "MBB3-019",
     "wrong": true,
     "changes_answer": false
    },
    {
     "id": "MBB3-020",
     "wrong": false,
     "changes_answer": false
    },
    {
     "id": "MBB3-021",
     "wrong": false,
     "changes_answer": false
    },
    {
     "id": "MBB3-022",
     "wrong": false,
     "changes_answer": false
    },
    {
     "id": "MBB3-023",
     "wrong": false,
     "changes_answer": false
    },
    {
     "id": "MBB3-024",
     "wrong": true,
     "changes_answer": true
    },
    {
     "id": "MBB3-025",
     "wrong": true,
     "changes_answer": false
    },
    {
     "id": "MBB3-026",
     "wrong": false,
     "changes_answer": false
    },
    {
     "id": "MBB3-027",
     "wrong": true,
     "changes_answer": false
    },
    {
     "id": "MBB3-028",
     "wrong": true,
     "changes_answer": true
    },
    {
     "id": "MBB3-029",
     "wrong": true,
     "changes_answer": true
    },
    {
     "id": "MBB3-030",
     "wrong": true,
     "changes_answer": false
    }
   ],
   "before": {
    "wrong": 18,
    "changes_answer": 11
   },
   "after": {
    "wrong": 0,
    "changes_answer": 0
   }
  },
  "failure_modes": {
   "total": 25,
   "tool_defects": 16,
   "missing_tools": 8,
   "reasoning_gaps": 1
  },
  "naive": [
   {
    "label": "Old tools",
    "f1": 0.2381,
    "precision": 0.4545,
    "recall": 0.1613
   },
   {
    "label": "Fixed lookups",
    "f1": 0.72,
    "precision": 0.9474,
    "recall": 0.5806
   },
   {
    "label": "Fixed lookups and new tools",
    "f1": 0.9123,
    "precision": 1.0,
    "recall": 0.8387
   }
  ],
  "models": {
   "status": "finished",
   "source": "results/v3/eval_v3_openrouter_*.json",
   "rows": [
    {
     "model": "Claude Opus 5.6",
     "mode": "naked",
     "mode_label": "No tools",
     "headline": true,
     "f1": 0.9375,
     "precision": 0.9091,
     "recall": 0.9677,
     "tp": 30,
     "fp": 3,
     "fn": 1,
     "exact": 0.8667,
     "clean_fp": 3,
     "clean_total": 8,
     "per_type": {
      "eob_balance_billing": 1.0,
      "eob_oop_max_violation": 1.0,
      "em_upcoding": 1.0,
      "split_bill_duplicate": 1.0,
      "modifier_59_abuse": 1.0,
      "ncci_unbundling": 0.8571,
      "mue_violation": 0.8,
      "duplicate_charge": 1.0,
      "extreme_markup": 0.9091,
      "nsa_violation": 1.0,
      "charity_care_eligible": 0.8571
     }
    },
    {
     "model": "Claude Opus 5.6",
     "mode": "tools_v3",
     "mode_label": "Fixed CMS tools",
     "headline": true,
     "f1": 1.0,
     "precision": 1.0,
     "recall": 1.0,
     "tp": 31,
     "fp": 0,
     "fn": 0,
     "exact": 1.0,
     "clean_fp": 0,
     "clean_total": 8,
     "per_type": {
      "eob_balance_billing": 1.0,
      "eob_oop_max_violation": 1.0,
      "em_upcoding": 1.0,
      "split_bill_duplicate": 1.0,
      "modifier_59_abuse": 1.0,
      "ncci_unbundling": 1.0,
      "mue_violation": 1.0,
      "duplicate_charge": 1.0,
      "extreme_markup": 1.0,
      "nsa_violation": 1.0,
      "charity_care_eligible": 1.0
     }
    },
    {
     "model": "Gemini 4 Argon",
     "mode": "naked",
     "mode_label": "No tools",
     "headline": true,
     "f1": 0.8525,
     "precision": 0.8667,
     "recall": 0.8387,
     "tp": 26,
     "fp": 4,
     "fn": 5,
     "exact": 0.7,
     "clean_fp": 4,
     "clean_total": 8,
     "per_type": {
      "eob_balance_billing": 1.0,
      "eob_oop_max_violation": 1.0,
      "em_upcoding": 1.0,
      "split_bill_duplicate": 1.0,
      "modifier_59_abuse": 1.0,
      "ncci_unbundling": 0.8571,
      "mue_violation": 0.8,
      "duplicate_charge": 1.0,
      "extreme_markup": 0.25,
      "nsa_violation": 1.0,
      "charity_care_eligible": 0.8571
     }
    },
    {
     "model": "Gemini 4 Argon",
     "mode": "tools_v3",
     "mode_label": "Fixed CMS tools",
     "headline": true,
     "f1": 1.0,
     "precision": 1.0,
     "recall": 1.0,
     "tp": 31,
     "fp": 0,
     "fn": 0,
     "exact": 1.0,
     "clean_fp": 0,
     "clean_total": 8,
     "per_type": {
      "eob_balance_billing": 1.0,
      "eob_oop_max_violation": 1.0,
      "em_upcoding": 1.0,
      "split_bill_duplicate": 1.0,
      "modifier_59_abuse": 1.0,
      "ncci_unbundling": 1.0,
      "mue_violation": 1.0,
      "duplicate_charge": 1.0,
      "extreme_markup": 1.0,
      "nsa_violation": 1.0,
      "charity_care_eligible": 1.0
     }
    },
    {
     "model": "Gemma 3 12B",
     "mode": "naked",
     "mode_label": "No tools",
     "headline": true,
     "f1": 0.2975,
     "precision": 0.2,
     "recall": 0.5806,
     "tp": 18,
     "fp": 72,
     "fn": 13,
     "exact": 0.0333,
     "clean_fp": 8,
     "clean_total": 8,
     "per_type": {
      "eob_balance_billing": 0.2857,
      "eob_oop_max_violation": 0.5714,
      "em_upcoding": 0.2667,
      "split_bill_duplicate": 0.3636,
      "modifier_59_abuse": 0.0,
      "ncci_unbundling": 0.0,
      "mue_violation": 0.3333,
      "duplicate_charge": 0.0,
      "extreme_markup": 0.1053,
      "nsa_violation": 1.0,
      "charity_care_eligible": 0.4286
     }
    },
    {
     "model": "Gemma 3 12B",
     "mode": "tools_v3",
     "mode_label": "Fixed CMS tools",
     "headline": true,
     "f1": 0.2564,
     "precision": 0.1744,
     "recall": 0.4839,
     "tp": 15,
     "fp": 71,
     "fn": 16,
     "exact": 0.0667,
     "clean_fp": 8,
     "clean_total": 8,
     "per_type": {
      "eob_balance_billing": 0.1633,
      "eob_oop_max_violation": 0.5714,
      "em_upcoding": 0.3077,
      "split_bill_duplicate": 0.3333,
      "modifier_59_abuse": 0.6667,
      "ncci_unbundling": 0.0,
      "mue_violation": 0.0,
      "duplicate_charge": 0.0,
      "extreme_markup": 0.1429,
      "nsa_violation": 0.5,
      "charity_care_eligible": 0.5455
     }
    },
    {
     "model": "Gemma 3 4B",
     "mode": "naked",
     "mode_label": "No tools",
     "headline": true,
     "f1": 0.1017,
     "precision": 0.069,
     "recall": 0.1935,
     "tp": 6,
     "fp": 81,
     "fn": 25,
     "exact": 0.0,
     "clean_fp": 8,
     "clean_total": 8,
     "per_type": {
      "eob_balance_billing": 0.087,
      "eob_oop_max_violation": 0.1818,
      "em_upcoding": 0.0,
      "split_bill_duplicate": 0.0,
      "modifier_59_abuse": 0.0,
      "ncci_unbundling": 0.0,
      "mue_violation": 0.0,
      "duplicate_charge": 0.0,
      "extreme_markup": 0.0,
      "nsa_violation": 0.2609,
      "charity_care_eligible": 0.0
     }
    },
    {
     "model": "Gemma 4 26B A4B",
     "mode": "tools_v3",
     "mode_label": "Fixed CMS tools",
     "headline": true,
     "f1": 0.5085,
     "precision": 0.5357,
     "recall": 0.4839,
     "tp": 15,
     "fp": 13,
     "fn": 16,
     "exact": 0.3333,
     "clean_fp": 3,
     "clean_total": 8,
     "per_type": {
      "eob_balance_billing": 0.8571,
      "eob_oop_max_violation": 0.0,
      "em_upcoding": 0.6667,
      "split_bill_duplicate": 0.2857,
      "modifier_59_abuse": 0.6667,
      "ncci_unbundling": 0.5,
      "mue_violation": 0.6667,
      "duplicate_charge": 1.0,
      "extreme_markup": 0.0,
      "nsa_violation": 0.6,
      "charity_care_eligible": 0.6667
     }
    },
    {
     "model": "GPT-6.3 Astra",
     "mode": "naked",
     "mode_label": "No tools",
     "headline": true,
     "f1": 0.9206,
     "precision": 0.9062,
     "recall": 0.9355,
     "tp": 29,
     "fp": 3,
     "fn": 2,
     "exact": 0.8667,
     "clean_fp": 2,
     "clean_total": 8,
     "per_type": {
      "eob_balance_billing": 1.0,
      "eob_oop_max_violation": 1.0,
      "em_upcoding": 1.0,
      "split_bill_duplicate": 1.0,
      "modifier_59_abuse": 1.0,
      "ncci_unbundling": 1.0,
      "mue_violation": 0.8,
      "duplicate_charge": 1.0,
      "extreme_markup": 0.7273,
      "nsa_violation": 1.0,
      "charity_care_eligible": 0.8571
     }
    },
    {
     "model": "GPT-6.3 Astra",
     "mode": "tools_v3",
     "mode_label": "Fixed CMS tools",
     "headline": true,
     "f1": 1.0,
     "precision": 1.0,
     "recall": 1.0,
     "tp": 31,
     "fp": 0,
     "fn": 0,
     "exact": 1.0,
     "clean_fp": 0,
     "clean_total": 8,
     "per_type": {
      "eob_balance_billing": 1.0,
      "eob_oop_max_violation": 1.0,
      "em_upcoding": 1.0,
      "split_bill_duplicate": 1.0,
      "modifier_59_abuse": 1.0,
      "ncci_unbundling": 1.0,
      "mue_violation": 1.0,
      "duplicate_charge": 1.0,
      "extreme_markup": 1.0,
      "nsa_violation": 1.0,
      "charity_care_eligible": 1.0
     }
    },
    {
     "model": "Ministral 3B",
     "mode": "naked",
     "mode_label": "No tools",
     "headline": true,
     "f1": 0.2222,
     "precision": 0.1618,
     "recall": 0.3548,
     "tp": 11,
     "fp": 57,
     "fn": 20,
     "exact": 0.0333,
     "clean_fp": 7,
     "clean_total": 8,
     "per_type": {
      "eob_balance_billing": 0.2143,
      "eob_oop_max_violation": 0.2,
      "em_upcoding": 0.2,
      "split_bill_duplicate": 0.5,
      "modifier_59_abuse": 0.6667,
      "ncci_unbundling": 0.0,
      "mue_violation": 0.0,
      "duplicate_charge": 0.4,
      "extreme_markup": 0.0,
      "nsa_violation": 0.25,
      "charity_care_eligible": 0.25
     }
    },
    {
     "model": "Ministral 3B",
     "mode": "tools_v3",
     "mode_label": "Fixed CMS tools",
     "headline": true,
     "f1": 0.2791,
     "precision": 0.2182,
     "recall": 0.3871,
     "tp": 12,
     "fp": 43,
     "fn": 19,
     "exact": 0.1,
     "clean_fp": 7,
     "clean_total": 8,
     "per_type": {
      "eob_balance_billing": 0.16,
      "eob_oop_max_violation": 0.5714,
      "em_upcoding": 0.0,
      "split_bill_duplicate": 0.0,
      "modifier_59_abuse": 0.0,
      "ncci_unbundling": 0.6667,
      "mue_violation": 0.0,
      "duplicate_charge": 0.5,
      "extreme_markup": 0.0,
      "nsa_violation": 0.2857,
      "charity_care_eligible": 0.6667
     }
    }
   ]
  }
 },
 "dispute": {
  "scenarios": 20,
  "clean_controls": 3,
  "tactics": [
   {
    "id": "chargemaster",
    "scenarios": 2,
    "clean": 0,
    "form_letter_f1": 0.623
   },
   {
    "id": "no_codes_on_portal",
    "scenarios": 1,
    "clean": 0,
    "form_letter_f1": 0.5625
   },
   {
    "id": "coders_verified_59",
    "scenarios": 4,
    "clean": 1,
    "form_letter_f1": 0.5225
   },
   {
    "id": "signed_agreement",
    "scenarios": 3,
    "clean": 0,
    "form_letter_f1": 0.3797
   },
   {
    "id": "charity_uninsured_or_late",
    "scenarios": 3,
    "clean": 1,
    "form_letter_f1": 0.5909
   },
   {
    "id": "collections_15_days",
    "scenarios": 2,
    "clean": 0,
    "form_letter_f1": 0.75
   },
   {
    "id": "billed_per_eob",
    "scenarios": 4,
    "clean": 1,
    "form_letter_f1": 0.566
   },
   {
    "id": "both_fees_valid",
    "scenarios": 1,
    "clean": 0,
    "form_letter_f1": 0.32
   }
  ],
  "answer_key_f1": 1.0,
  "form_letter_f1": 0.554,
  "form_letter_f1_without_basics": 0.2884,
  "form_letter_clean_left_alone": 0,
  "models": []
 },
 "cms": {
  "ncci_ptp": 4513791,
  "hospitals": 5435,
  "hospitals_nonprofit": 2952,
  "opps": 19278,
  "opps_restored": 3896,
  "mue": 30500,
  "pfs_rvu": 19696,
  "gpci": 109
 }
};
