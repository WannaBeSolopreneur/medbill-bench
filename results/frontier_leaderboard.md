# MedBill Bench frontier leaderboard (OpenRouter)

15-bill balanced subset (11 trap bills + 4 clean controls, 22 planted traps), PDF text input, temperature 0. Naked = model knowledge only with the SCHEMA.md trap definitions. Harness = model extracts the bill JSON, deterministic CMS/NCCI auditor decides.

| Model | Mode | Bills | Precision | Recall | F1 | Clean bill FPR | Medicare rate acc | Avg latency | Cost |
|---|---|---|---|---|---|---|---|---|---|
| anthropic/claude-opus-5.6 (OpenRouter) | naked | 15 | 0.7333 | 1.0000 | 0.8462 | 0.0000 (0/4) | 0.3333 (1/3) | 9.5 s | $0.4137 |
| anthropic/claude-opus-5.6 (OpenRouter) | harness | 15 | 1.0000 | 1.0000 | 1.0000 | 0.0000 (0/4) | 1.0000 (3/3) | 3.6 s | $0.1956 |
| openai/gpt-6.3-astra (OpenRouter) | naked | 15 | 0.9091 | 0.9091 | 0.9091 | 0.2500 (1/4) | 0.0000 (0/3) | 8.8 s | $0.3971 |
| openai/gpt-6.3-astra (OpenRouter) | harness | 15 | 1.0000 | 1.0000 | 1.0000 | 0.0000 (0/4) | 1.0000 (3/3) | 5.4 s | $0.3230 |
| google/gemini-4-argon (OpenRouter) | naked | 15 | 0.7391 | 0.7727 | 0.7556 | 0.0000 (0/4) | 0.3333 (1/3) | 15.1 s | $0.3689 |
| google/gemini-4-argon (OpenRouter) | harness | 15 | 1.0000 | 1.0000 | 1.0000 | 0.0000 (0/4) | 1.0000 (3/3) | 9.3 s | $0.2252 |
| x-ai/grok-4.7 (OpenRouter) | naked | 15 | 0.4545 | 0.9091 | 0.6061 | 1.0000 (4/4) | 0.3333 (1/3) | 387.0 s | $1.8849 |
| x-ai/grok-4.7 (OpenRouter) | harness | 15 | 1.0000 | 1.0000 | 1.0000 | 0.0000 (0/4) | 1.0000 (3/3) | 10.3 s | $0.1173 |
| Grok 4.7 Cloud Agent (blind repo, model knowledge only) | naked | 15 | 0.4884 | 0.9545 | 0.6462 | 0.5000 (2/4) | 0.0000 (0/3) | n/a | $0.0000 |
| Qwen2.5-1.5B local (CPU) | naked | 15 | 0.0000 | 0.0000 | 0.0000 | 1.0000 (4/4) | 0.0000 (0/3) | 21.9 s | $0.0000 |
| Qwen2.5-1.5B local (CPU) + CMS harness | harness | 15 | 0.8333 | 0.9091 | 0.8696 | 0.2500 (1/4) | 1.0000 (3/3) | 20.5 s | $0.0000 |
| pdftotext + deterministic parser + CMS harness | harness | 15 | 1.0000 | 1.0000 | 1.0000 | 0.0000 (0/4) | 1.0000 (3/3) | 0.0 s | $0.0000 |

## Per trap type (TP/FP/FN)

| System | duplicate | ncci | mue | markup | math | charity | nsa |
|---|---|---|---|---|---|---|---|
| anthropic/claude-opus-5.6 (OpenRouter) naked | 4/0/0 | 3/1/0 | 2/1/0 | 3/5/0 | 3/0/0 | 5/1/0 | 2/0/0 |
| anthropic/claude-opus-5.6 (OpenRouter) harness | 4/0/0 | 3/0/0 | 2/0/0 | 3/0/0 | 3/0/0 | 5/0/0 | 2/0/0 |
| openai/gpt-6.3-astra (OpenRouter) naked | 4/0/0 | 2/1/1 | 2/1/0 | 3/0/0 | 3/0/0 | 4/0/1 | 2/0/0 |
| openai/gpt-6.3-astra (OpenRouter) harness | 4/0/0 | 3/0/0 | 2/0/0 | 3/0/0 | 3/0/0 | 5/0/0 | 2/0/0 |
| google/gemini-4-argon (OpenRouter) naked | 4/0/0 | 2/3/1 | 2/1/0 | 2/1/1 | 3/0/0 | 2/1/3 | 2/0/0 |
| google/gemini-4-argon (OpenRouter) harness | 4/0/0 | 3/0/0 | 2/0/0 | 3/0/0 | 3/0/0 | 5/0/0 | 2/0/0 |
| x-ai/grok-4.7 (OpenRouter) naked | 4/0/0 | 3/2/0 | 2/4/0 | 3/17/0 | 3/0/0 | 3/1/2 | 2/0/0 |
| x-ai/grok-4.7 (OpenRouter) harness | 4/0/0 | 3/0/0 | 2/0/0 | 3/0/0 | 3/0/0 | 5/0/0 | 2/0/0 |
| Grok 4.7 Cloud Agent (blind repo, model knowledge only) naked | 4/0/0 | 2/8/1 | 2/0/0 | 3/13/0 | 3/0/0 | 5/1/0 | 2/0/0 |
| Qwen2.5-1.5B local (CPU) naked | 0/10/4 | 0/0/3 | 0/0/2 | 0/2/3 | 0/1/3 | 0/0/5 | 0/0/2 |
| Qwen2.5-1.5B local (CPU) + CMS harness harness | 3/1/1 | 3/0/0 | 2/0/0 | 3/0/0 | 2/3/1 | 5/0/0 | 2/0/0 |
| pdftotext + deterministic parser + CMS harness harness | 4/0/0 | 3/0/0 | 2/0/0 | 3/0/0 | 3/0/0 | 5/0/0 | 2/0/0 |

## Spend

Saved run costs total $3.9257. Account usage rose by $5.2610 during this session. The $1.3353 difference comes from the first launch, where a SQLite thread error broke the harness step after the API had already answered, so those paid responses were lost and called again.
