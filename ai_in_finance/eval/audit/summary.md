# Auditor run

Model: anthropic/claude-haiku-5.5 · sentences per report: 40 · seed 612

| Report | claims | supported | supported_derived | partial | contradicted | not_found | unproven | opinion | error | supported_share | cost |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| AMZN_2025_claude-haiku-5.5_eval | 40 | 15 | 3 | 0 | 0 | 17 | 1 | 4 | 0 | 0.5 | 0.0263 |
| AMZN_2025_claude-haiku-5.5_eval_nosc | 40 | 14 | 4 | 1 | 0 | 15 | 1 | 5 | 0 | 0.5143 | 0.0281 |
| GOOG_2025_claude-haiku-5.5_eval | 40 | 15 | 4 | 0 | 0 | 16 | 1 | 4 | 0 | 0.5278 | 0.0292 |
| GOOG_2025_claude-haiku-5.5_eval_nosc | 40 | 9 | 4 | 1 | 0 | 16 | 2 | 8 | 0 | 0.4062 | 0.0251 |
| MA_2025_claude-haiku-5.5_eval | 40 | 18 | 3 | 1 | 0 | 8 | 2 | 8 | 0 | 0.6562 | 0.0286 |
| MA_2025_claude-haiku-5.5_eval_nosc | 40 | 14 | 3 | 0 | 1 | 16 | 1 | 5 | 0 | 0.4857 | 0.0293 |
| **Total** | 240 | 85 | 21 | 3 | 1 | 88 | 8 | 34 | 0 | 0.5146 | 0.1666 |

Falsified sentences: 46 of 49 caught (94%), of which 45 by the model's own verdict and the rest by the code check. Verdicts: {'contradicted': 36, 'not_found': 7, 'partial': 1, 'supported': 3, 'unproven': 2}
