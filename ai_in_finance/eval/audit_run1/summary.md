# Auditor run

Model: anthropic/claude-haiku-5.5 · sentences per report: 40 · seed 612

| Report | claims | supported | supported_derived | partial | contradicted | not_found | unproven | opinion | error | supported_share | cost |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| AMZN_2025_claude-haiku-5.5_eval | 40 | 15 | 3 | 0 | 1 | 16 | 2 | 3 | 0 | 0.4865 | 0.0283 |
| AMZN_2025_claude-haiku-5.5_eval_nosc | 40 | 11 | 4 | 1 | 0 | 18 | 2 | 4 | 0 | 0.4167 | 0.0312 |
| GOOG_2025_claude-haiku-5.5_eval | 40 | 10 | 1 | 2 | 1 | 20 | 1 | 5 | 0 | 0.3143 | 0.027 |
| GOOG_2025_claude-haiku-5.5_eval_nosc | 40 | 7 | 3 | 0 | 1 | 22 | 1 | 5 | 1 | 0.2941 | 0.0263 |
| MA_2025_claude-haiku-5.5_eval | 40 | 10 | 1 | 0 | 1 | 25 | 1 | 2 | 0 | 0.2895 | 0.0276 |
| MA_2025_claude-haiku-5.5_eval_nosc | 40 | 15 | 0 | 1 | 0 | 19 | 3 | 2 | 0 | 0.3947 | 0.0253 |
| **Total** | 240 | 68 | 12 | 4 | 4 | 120 | 10 | 21 | 1 | 0.367 | 0.1657 |

Falsified sentences: 40 of 40 caught (100%), of which 39 by the model's own verdict and the rest by the code check. Verdicts: {'contradicted': 30, 'not_found': 8, 'partial': 1, 'unproven': 1}
