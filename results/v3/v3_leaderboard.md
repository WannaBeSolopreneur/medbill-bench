# MedBill Bench v3 leaderboard (30 cases: 22 trap cases, 8 clean controls, 31 traps, 39 hard negatives)

Strict grading with medbill_bench.v3.grader. Tools runs use the fixed v3 harness (medbill_bench/v3/harness.py). Grok was not run.

Notes:
- Ministral 3B naked: MBB3-018 (a clean control) returned invalid JSON twice (a line number written as 001, which JSON does not allow). It is scored as unanswered, so it counts as a miss with no false positive.
- Gemma 3 12B tools: the model was offered all 12 fixed v3 tools and called none of them on any of the 30 cases, so its tools score is effectively another naked run.
- Gemma 4 26B-A4B ran on the paid endpoint (not the free tier) and made 131 tool calls, with 13 of 30 cases using no tool.
- Ministral 3B tools made 1,676 tool calls, many with bad arguments (for example passing revenue codes like 1001 as procedure codes, 167 times).
- Some Claude and GPT requests got a temporary HTTP 402 from OpenRouter because concurrent in-flight requests reserved credit. Every case was retried and all 30 cases of every run have a saved prediction, except the Ministral 3B naked case above.

## Strict grading

| Model | Mode | Micro F1 | Macro F1 | Precision | Recall | TP/FP/FN | Exact Case | Clean FPR | Hard-Neg Resistance | Overcharge $ Acc (scored) | Medicare Acc (within 2%, scored) | Avg Latency s | Cost |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| GPT-6.3 Astra | tools (fixed v3 harness) | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 31/0/0 | 1.0000 | 0.000 | 1.0000 | 1.000 | 1.000 | 14.1 | $1.7400 |
| Gemini 4 Argon | tools (fixed v3 harness) | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 31/0/0 | 1.0000 | 0.000 | 1.0000 | 1.000 | 1.000 | 27.7 | $2.1575 |
| Claude Opus 5.6 | tools (fixed v3 harness) | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 31/0/0 | 1.0000 | 0.000 | 1.0000 | 1.000 | 1.000 | 15.2 | $3.4532 |
| Claude Opus 5.6 | naked | 0.9375 | 0.9476 | 0.9091 | 0.9677 | 30/3/1 | 0.8667 | 0.375 | 0.9231 | 1.000 | 0.400 | 14.0 | $1.0464 |
| GPT-6.3 Astra | naked | 0.9206 | 0.9440 | 0.9062 | 0.9355 | 29/3/2 | 0.8667 | 0.250 | 0.9487 | 0.950 | 0.500 | 8.0 | $0.8020 |
| Gemini 4 Argon | naked | 0.8525 | 0.8877 | 0.8667 | 0.8387 | 26/4/5 | 0.7000 | 0.500 | 0.8974 | 0.950 | 0.000 | 14.7 | $0.9300 |
| Gemma 4 26B-A4B | tools (fixed v3 harness) | 0.5085 | 0.5372 | 0.5357 | 0.4839 | 15/13/16 | 0.3333 | 0.375 | 0.8462 | 0.667 | n/a | 3.8 | $0.0415 |
| Gemma 3 12B | naked | 0.2975 | 0.3050 | 0.2000 | 0.5806 | 18/72/13 | 0.0333 | 1.000 | 0.5128 | 0.385 | 0.000 | 12.5 | $0.0094 |
| Ministral 3B (phone-sized) | tools (fixed v3 harness) | 0.2791 | 0.2591 | 0.2182 | 0.3871 | 12/43/19 | 0.1000 | 0.875 | 0.8718 | 0.333 | n/a | 18.7 | $0.0464 |
| Gemma 3 12B | tools (fixed v3 harness) | 0.2564 | 0.2937 | 0.1744 | 0.4839 | 15/71/16 | 0.0667 | 1.000 | 0.6923 | 0.455 | 0.000 | 6.2 | $0.0140 |
| Ministral 3B (phone-sized) | naked | 0.2222 | 0.2437 | 0.1618 | 0.3548 | 11/57/20 | 0.0333 | 0.875 | 0.7179 | 0.222 | n/a | 3.0 | $0.0097 |
| Gemma 3 4B (phone-sized) | naked | 0.1017 | 0.0482 | 0.0690 | 0.1935 | 6/81/25 | 0.0000 | 1.000 | 0.8718 | 0.000 | n/a | 12.7 | $0.0055 |
| Oracle (ground truth) | - | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 31/0/0 | 1.0000 | 0.000 | 1.0000 | 1.000 | 1.000 | n/a | - |
| Naive deterministic, old v2 harness | - | 0.2381 | 0.2273 | 0.4545 | 0.1613 | 5/6/26 | 0.2333 | 0.375 | 0.8718 | 1.000 | n/a | n/a | - |
| Naive deterministic, fixed v3 harness (swap variant) | - | 0.7200 | 0.6303 | 0.9474 | 0.5806 | 18/1/13 | 0.5667 | 0.000 | 0.9744 | 0.909 | 1.000 | n/a | - |
| Naive deterministic, fixed v3 harness | - | 0.9123 | 0.8705 | 1.0000 | 0.8387 | 26/0/5 | 0.8667 | 0.000 | 1.0000 | 1.000 | 1.000 | n/a | - |

## Extra metrics

| Model | Mode | Fully Reconciled | Overcharge $ Acc over all 20 labeled | Medicare scored | Medicare Acc over all 6 labeled | Patient Balance Reconciliation | CMS-lookup recall | Multi-doc reasoning recall | Tool calls | Cases with no tool call |
|---|---|---|---|---|---|---|---|---|---|---|
| GPT-6.3 Astra | tools (fixed v3 harness) | 0.967 | 1.000 | 6 | 1.000 | 0.972 | 1.000 | 1.000 | 235 | 1 |
| Gemini 4 Argon | tools (fixed v3 harness) | 1.000 | 1.000 | 6 | 1.000 | 1.000 | 1.000 | 1.000 | 208 | 2 |
| Claude Opus 5.6 | tools (fixed v3 harness) | 1.000 | 1.000 | 6 | 1.000 | 1.000 | 1.000 | 1.000 | 185 | 2 |
| Claude Opus 5.6 | naked | 0.700 | 1.000 | 5 | 0.000 | 0.917 | 0.929 | 1.000 | 0 | - |
| GPT-6.3 Astra | naked | 0.700 | 0.950 | 4 | 0.000 | 0.917 | 0.857 | 1.000 | 0 | - |
| Gemini 4 Argon | naked | 0.633 | 0.950 | 1 | 0.000 | 0.889 | 0.643 | 1.000 | 0 | - |
| Gemma 4 26B-A4B | tools (fixed v3 harness) | 0.167 | 0.400 | 0 | 0.000 | 0.528 | 0.286 | 0.647 | 131 | 13 |
| Gemma 3 12B | naked | 0.033 | 0.250 | 1 | 0.000 | 0.306 | 0.357 | 0.765 | 0 | - |
| Ministral 3B (phone-sized) | tools (fixed v3 harness) | 0.000 | 0.200 | 0 | 0.000 | 0.167 | 0.357 | 0.412 | 1676 | 0 |
| Gemma 3 12B | tools (fixed v3 harness) | 0.033 | 0.250 | 1 | 0.000 | 0.278 | 0.286 | 0.647 | 0 | 30 |
| Ministral 3B (phone-sized) | naked | 0.000 | 0.100 | 0 | 0.000 | 0.139 | 0.071 | 0.588 | 0 | - |
| Gemma 3 4B (phone-sized) | naked | 0.000 | 0.000 | 0 | 0.000 | 0.417 | 0.000 | 0.353 | 0 | - |
| Oracle (ground truth) | - | 1.000 | 1.000 | 6 | 1.000 | 1.000 | 1.000 | 1.000 | - | - |
| Naive deterministic, old v2 harness | - | 0.000 | 0.250 | 0 | 0.000 | 0.000 | 0.214 | 0.118 | - | - |
| Naive deterministic, fixed v3 harness (swap variant) | - | 0.000 | 0.500 | 5 | 0.833 | 0.000 | 0.929 | 0.294 | - | - |
| Naive deterministic, fixed v3 harness | - | 0.000 | 0.950 | 5 | 0.833 | 0.000 | 0.929 | 0.765 | - | - |

## Per trap type F1 (strict)

| Trap type | GPT-6.3 Astra tools | Gemini 4 Argon tools | Claude Opus 5.6 tools | Claude Opus 5.6 naked | GPT-6.3 Astra naked | Gemini 4 Argon naked | Gemma 4 26B-A4B tools | Gemma 3 12B naked | Ministral 3B tools | Gemma 3 12B tools | Ministral 3B naked | Gemma 3 4B naked | Naive old v2 | Naive fixed v3 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| eob_balance_billing | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.857 | 0.286 | 0.160 | 0.163 | 0.214 | 0.087 | 0.000 | 1.000 |
| eob_oop_max_violation | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 | 0.571 | 0.571 | 0.571 | 0.200 | 0.182 | 0.000 | 1.000 |
| em_upcoding | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.667 | 0.267 | 0.000 | 0.308 | 0.200 | 0.000 | 0.000 | 0.000 |
| split_bill_duplicate | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.286 | 0.364 | 0.000 | 0.333 | 0.500 | 0.000 | 0.000 | 1.000 |
| modifier_59_abuse | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.667 | 0.000 | 0.000 | 0.667 | 0.667 | 0.000 | 0.000 | 0.667 |
| ncci_unbundling | 1.000 | 1.000 | 1.000 | 0.857 | 1.000 | 0.857 | 0.500 | 0.000 | 0.667 | 0.000 | 0.000 | 0.000 | 0.333 | 1.000 |
| mue_violation | 1.000 | 1.000 | 1.000 | 0.800 | 0.800 | 0.800 | 0.667 | 0.333 | 0.000 | 0.000 | 0.000 | 0.000 | 0.667 | 1.000 |
| duplicate_charge | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.000 | 0.500 | 0.000 | 0.400 | 0.000 | 1.000 | 1.000 |
| extreme_markup | 1.000 | 1.000 | 1.000 | 0.909 | 0.727 | 0.250 | 0.000 | 0.105 | 0.000 | 0.143 | 0.000 | 0.000 | 0.000 | 0.909 |
| nsa_violation | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.600 | 1.000 | 0.286 | 0.500 | 0.250 | 0.261 | 0.500 | 1.000 |
| charity_care_eligible | 1.000 | 1.000 | 1.000 | 0.857 | 0.857 | 0.857 | 0.667 | 0.429 | 0.667 | 0.545 | 0.250 | 0.000 | 0.000 | 1.000 |

Logged OpenRouter cost across the 12 runs: $10.2556. The account balance is the source of truth for total spend because it also includes one small Gemma 3 12B probe request.
