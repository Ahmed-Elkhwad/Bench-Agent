# Evaluation summary

- date: 2026-11-20T04:20:39.404642+00:00
- git sha: f92589a
- config: {'base_url': 'http://localhost:11434/v1', 'model': 'qwen3:8b', 'api_key_env': None, 'temperature': 0.0, 'seed': 0, 'max_tokens': 8192, 'timeout_s': 600.0, 'max_steps': 15}
- model_digest: 500a1f067a9f782620b40bee6f7b0c89e17ae61f686b92c24933e4ca4b2b8b41
- context_length: [16384]
- prompt version: v1
- prompt sha256: 0f6b950e52210e9708f8a626e357458fe696a76da0975348d61bce6b312d2e10
- tool set: dc
- repeat: 0
- scenario dir: scenarios/generated
- subset file: scenarios/dev-v1.txt
- scenario count: 15
- completed count: 1

| Group | n | scored acc. | exact acc. | tool-call rate | diagnosed rate | mean meas. | mean baseline meas. | meas. ratio | mean completion tokens | mean tok/s | mean wall s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Overall | 1 | 1 | 0 | 1 | 1 | 2 | 2 | 1 | 4035 | 22.25 | 181.4 |
| DC-visible | 1 | 1 | 0 | 1 | 1 | 2 | 2 | 1 | 4035 | 22.25 | 181.4 |
| Non-DC-visible | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| circuit: divider | 1 | 1 | 0 | 1 | 1 | 2 | 2 | 1 | 4035 | 22.25 | 181.4 |
| true_type: short | 1 | 1 | 0 | 1 | 1 | 2 | 2 | 1 | 4035 | 22.25 | 181.4 |

Rates and accuracies are fractions (0–1).

Status counts:
- diagnosed: 1
- no_diagnosis: 0
- max_steps: 0
- llm_error: 0
- scored accuracy Wilson 95% interval: [20.7%, 100.0%]
- exact accuracy Wilson 95% interval: [0.0%, 79.3%]
