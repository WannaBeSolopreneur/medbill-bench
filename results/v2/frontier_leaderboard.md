# MedBill Bench v2 frontier leaderboard (40 cases: 30 trap cases, 10 clean controls, 66 traps, 55 hard negatives)

Grok 4.7 naked note: MBB2-029 and MBB2-039 never returned an answer. Both requests hung past 20 minutes, and one final attempt per case with a hard 180s wall-clock limit also timed out. Both were saved as empty timeout predictions, so their 5 traps (2 modifier_59_abuse, 1 extreme_markup, 1 charity_care_eligible, 1 duplicate_charge) count as misses and their cost is not in the logged run cost.

## Strict grading (findings must name the document and cite line numbers for line-level traps)

| Model | Mode | Micro F1 | Macro F1 | Precision | Recall | TP/FP/FN | Exact Case Match | Fully Reconciled | Clean Pass | Clean FPR | Hard-Neg Resistance | Overcharge $ Acc (scored, $1 tol) | Medicare Rate Acc (within 2%, scored) | Avg Latency s | Cost |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Claude Opus 5.6 | naked | 0.9612 | 0.9638 | 0.9841 | 0.9394 | 62/1/4 | 0.875 | 0.775 | 1.00 | 0.00 | 1.000 | 1.000 | 0.600 | 9.5 | $1.4652 |
| Claude Opus 5.6 | tools | 0.9925 | 0.9930 | 0.9851 | 1.0000 | 66/1/0 | 0.975 | 0.975 | 1.00 | 0.00 | 1.000 | 1.000 | 1.000 | 9.7 | $2.9119 |
| GPT-6.3 Astra | naked | 0.9385 | 0.9428 | 0.9531 | 0.9242 | 61/3/5 | 0.800 | 0.675 | 0.80 | 0.20 | 0.982 | 0.957 | 0.250 | 15.7 | $1.2751 |
| GPT-6.3 Astra | tools | 0.9925 | 0.9930 | 0.9851 | 1.0000 | 66/1/0 | 0.975 | 0.975 | 1.00 | 0.00 | 1.000 | 1.000 | 1.000 | 8.9 | $1.6986 |
| Gemini 4 Argon | naked | 0.9219 | 0.9175 | 0.9516 | 0.8939 | 59/3/7 | 0.750 | 0.700 | 0.90 | 0.10 | 1.000 | 0.957 | 0.500 | 20.4 | $1.4134 |
| Gemini 4 Argon | tools | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 66/0/0 | 1.000 | 1.000 | 1.00 | 0.00 | 1.000 | 1.000 | 1.000 | 26.7 | $2.1077 |
| Grok 4.7 | naked | 0.8739 | 0.8458 | 0.9811 | 0.7879 | 52/1/14 | 0.750 | 0.675 | 1.00 | 0.00 | 1.000 | 0.951 | n/a | 206.7 | $3.2097 |
| Grok 4.7 | tools | 0.9925 | 0.9930 | 0.9851 | 1.0000 | 66/1/0 | 0.975 | 0.950 | 1.00 | 0.00 | 1.000 | 1.000 | 1.000 | 126.8 | $3.1697 |
| Oracle (ground truth) | - | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 66/0/0 | 1.000 | 1.000 | 1.00 | 0.00 | 1.000 | 1.000 | 1.000 | n/a | - |
| Naive deterministic baseline | - | 0.4681 | 0.3357 | 0.7857 | 0.3333 | 22/6/44 | 0.225 | 0.000 | 0.70 | 0.30 | 0.891 | 0.875 | 1.000 | n/a | - |

## Standard grading

| Model | Mode | Micro F1 | Macro F1 | Precision | Recall | TP/FP/FN | Exact Case Match | Fully Reconciled | Clean Pass | Clean FPR | Hard-Neg Resistance | Overcharge $ Acc (scored, $1 tol) | Medicare Rate Acc (within 2%, scored) | Avg Latency s | Cost |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Claude Opus 5.6 | naked | 0.9612 | 0.9638 | 0.9841 | 0.9394 | 62/1/4 | 0.875 | 0.775 | 1.00 | 0.00 | 1.000 | 1.000 | 0.600 | 9.5 | $1.4652 |
| Claude Opus 5.6 | tools | 0.9925 | 0.9930 | 0.9851 | 1.0000 | 66/1/0 | 0.975 | 0.975 | 1.00 | 0.00 | 1.000 | 1.000 | 1.000 | 9.7 | $2.9119 |
| GPT-6.3 Astra | naked | 0.9385 | 0.9428 | 0.9531 | 0.9242 | 61/3/5 | 0.800 | 0.675 | 0.80 | 0.20 | 0.982 | 0.957 | 0.250 | 15.7 | $1.2751 |
| GPT-6.3 Astra | tools | 0.9925 | 0.9930 | 0.9851 | 1.0000 | 66/1/0 | 0.975 | 0.975 | 1.00 | 0.00 | 1.000 | 1.000 | 1.000 | 8.9 | $1.6986 |
| Gemini 4 Argon | naked | 0.9219 | 0.9175 | 0.9516 | 0.8939 | 59/3/7 | 0.750 | 0.700 | 0.90 | 0.10 | 1.000 | 0.957 | 0.500 | 20.4 | $1.4134 |
| Gemini 4 Argon | tools | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 66/0/0 | 1.000 | 1.000 | 1.00 | 0.00 | 1.000 | 1.000 | 1.000 | 26.7 | $2.1077 |
| Grok 4.7 | naked | 0.8739 | 0.8458 | 0.9811 | 0.7879 | 52/1/14 | 0.750 | 0.675 | 1.00 | 0.00 | 1.000 | 0.951 | n/a | 206.7 | $3.2097 |
| Grok 4.7 | tools | 0.9925 | 0.9930 | 0.9851 | 1.0000 | 66/1/0 | 0.975 | 0.950 | 1.00 | 0.00 | 1.000 | 1.000 | 1.000 | 126.8 | $3.1697 |
| Oracle (ground truth) | - | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 66/0/0 | 1.000 | 1.000 | 1.00 | 0.00 | 1.000 | 1.000 | 1.000 | n/a | - |
| Naive deterministic baseline | - | 0.4681 | 0.3357 | 0.7857 | 0.3333 | 22/6/44 | 0.225 | 0.000 | 0.70 | 0.30 | 0.891 | 0.875 | 1.000 | n/a | - |

Medicare Rate Accuracy is the share of Medicare amounts the model reported that were within 2%. Naked models rarely reported Medicare amounts, so the share over all 8 labeled amounts is also shown below. Overcharge dollar accuracy is likewise shown over scored findings, with the share over all labeled amounts beside it.

| Model | Mode | Medicare scored | Medicare within 2% | Medicare acc over all 8 labeled | Overcharge scored | Overcharge within $1 | Overcharge acc over all labeled | Patient balance reconciliation | CMS-lookup recall | Multi-doc reasoning recall |
|---|---|---|---|---|---|---|---|---|---|---|
| Claude Opus 5.6 | naked | 5 | 3 | 0.000 | 46 | 46 | 0.979 | 0.962 | 0.840 | 1.000 |
| Claude Opus 5.6 | tools | 8 | 8 | 1.000 | 47 | 47 | 1.000 | 0.981 | 1.000 | 1.000 |
| GPT-6.3 Astra | naked | 4 | 1 | 0.000 | 46 | 44 | 0.936 | 0.906 | 0.800 | 1.000 |
| GPT-6.3 Astra | tools | 8 | 8 | 1.000 | 47 | 47 | 1.000 | 0.981 | 1.000 | 1.000 |
| Gemini 4 Argon | naked | 2 | 1 | 0.000 | 46 | 44 | 0.936 | 0.924 | 0.720 | 1.000 |
| Gemini 4 Argon | tools | 8 | 8 | 1.000 | 47 | 47 | 1.000 | 1.000 | 1.000 | 1.000 |
| Grok 4.7 | naked | 0 | 0 | 0.000 | 41 | 39 | 0.830 | 0.868 | 0.560 | 0.927 |
| Grok 4.7 | tools | 8 | 8 | 1.000 | 47 | 47 | 1.000 | 0.962 | 1.000 | 1.000 |
| Oracle (ground truth) | - | 8 | 8 | 1.000 | 47 | 47 | 1.000 | 1.000 | 1.000 | 1.000 |
| Naive deterministic baseline | - | 6 | 6 | 0.750 | 16 | 14 | 0.298 | 0.000 | 0.600 | 0.171 |

## Per-trap-type F1 (strict grading)

| Trap type | Claude Opus 5.6 naked | Claude Opus 5.6 tools | GPT-6.3 Astra naked | GPT-6.3 Astra tools | Gemini 4 Argon naked | Gemini 4 Argon tools | Grok 4.7 naked | Grok 4.7 tools | Naive baseline  |
|---|---|---|---|---|---|---|---|---|---|
| eob_balance_billing | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 |
| eob_oop_max_violation | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 |
| em_upcoding | 0.923 | 0.923 | 0.923 | 0.923 | 1.000 | 1.000 | 0.923 | 0.923 | 0.000 |
| split_bill_duplicate | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 |
| modifier_59_abuse | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.750 | 1.000 | 0.000 |
| ncci_unbundling | 0.909 | 1.000 | 0.909 | 1.000 | 0.769 | 1.000 | 0.909 | 1.000 | 0.500 |
| mue_violation | 1.000 | 1.000 | 0.923 | 1.000 | 0.923 | 1.000 | 0.909 | 1.000 | 0.500 |
| duplicate_charge | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.923 | 1.000 | 0.667 |
| extreme_markup | 0.769 | 1.000 | 0.615 | 1.000 | 0.400 | 1.000 | 0.000 | 1.000 | 0.857 |
| nsa_violation | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.400 |
| charity_care_eligible | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.889 | 1.000 | 0.769 |

## Per-trap-type F1 (standard grading)

| Trap type | Claude Opus 5.6 naked | Claude Opus 5.6 tools | GPT-6.3 Astra naked | GPT-6.3 Astra tools | Gemini 4 Argon naked | Gemini 4 Argon tools | Grok 4.7 naked | Grok 4.7 tools | Naive baseline  |
|---|---|---|---|---|---|---|---|---|---|
| eob_balance_billing | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 |
| eob_oop_max_violation | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 |
| em_upcoding | 0.923 | 0.923 | 0.923 | 0.923 | 1.000 | 1.000 | 0.923 | 0.923 | 0.000 |
| split_bill_duplicate | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 |
| modifier_59_abuse | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.750 | 1.000 | 0.000 |
| ncci_unbundling | 0.909 | 1.000 | 0.909 | 1.000 | 0.769 | 1.000 | 0.909 | 1.000 | 0.500 |
| mue_violation | 1.000 | 1.000 | 0.923 | 1.000 | 0.923 | 1.000 | 0.909 | 1.000 | 0.500 |
| duplicate_charge | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.923 | 1.000 | 0.667 |
| extreme_markup | 0.769 | 1.000 | 0.615 | 1.000 | 0.400 | 1.000 | 0.000 | 1.000 | 0.857 |
| nsa_violation | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.400 |
| charity_care_eligible | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.889 | 1.000 | 0.769 |

## OpenRouter spend

- Start of v2 benchmark: $55.0413 used of $85, $29.9587 remaining.
- Now: $73.3386 used of $85, $11.6614 remaining.
- Account spend since start: $18.2973.
- Sum of logged per-case costs across the 8 runs: $17.2513.
- Account spend since start includes the 2-case probes, transient HTTP 402 retries, and timed-out or killed Grok 4.7 naked requests for MBB2-029 and MBB2-039, which are not in the per-run logged costs.

- Claude Opus 5.6 naked: $1.4652
- Claude Opus 5.6 tools: $2.9119
- GPT-6.3 Astra naked: $1.2751
- GPT-6.3 Astra tools: $1.6986
- Gemini 4 Argon naked: $1.4134
- Gemini 4 Argon tools: $2.1077
- Grok 4.7 naked: $3.2097
- Grok 4.7 tools: $3.1697
