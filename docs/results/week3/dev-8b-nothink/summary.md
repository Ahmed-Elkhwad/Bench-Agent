# Evaluation summary

- date: 2026-12-03T21:23:55.103263+00:00
- git sha: f16a607
- config: {'base_url': 'http://localhost:11434/v1', 'model': 'qwen3:8b', 'api_key_env': None, 'temperature': 0.0, 'seed': 0, 'max_tokens': 8192, 'timeout_s': 600.0, 'max_steps': 15, 'think': False}
- model_digest: 500a1f067a9f782620b40bee6f7b0c89e17ae61f686b92c24933e4ca4b2b8b41
- context_length: [16384]
- prompt version: v1
- prompt sha256: 0f6b950e52210e9708f8a626e357458fe696a76da0975348d61bce6b312d2e10
- tool set: dc
- repeat: 0
- scenario dir: scenarios/generated
- subset file: scenarios/dev-v1.txt
- scenario count: 15
- completed count: 15

| Group | n | scored acc. | exact acc. | tool-call rate | diagnosed rate | mean meas. | mean baseline meas. | meas. ratio | mean completion tokens | mean tok/s | mean wall s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Overall | 15 | 0.4 | 0.1333 | 1 | 1 | 5.2 | 3.2 | 1.75 | 242.7 | 18.73 | 13.37 |
| DC-visible | 8 | 0.25 | 0.125 | 1 | 1 | 5.375 | 3.375 | 1.833 | 246 | 18.89 | 13.08 |
| Non-DC-visible | 7 | 0.5714 | 0.1429 | 1 | 1 | 5 | 3 | 1.7 | 239 | 18.54 | 13.69 |
| circuit: divider | 3 | 0.6667 | 0.3333 | 1 | 1 | 2 | 2 | 1 | 277.3 | 20.19 | 13.96 |
| circuit: led_driver | 3 | 0 | 0 | 1 | 1 | 5.667 | 5 | n/a | 195.7 | 19.29 | 10.19 |
| circuit: opamp_noninv | 3 | 0.6667 | 0.3333 | 1 | 1 | 8.333 | 4 | 2 | 333 | 18.67 | 17.74 |
| circuit: rc_filter | 3 | 0.6667 | 0 | 1 | 1 | 4 | 2 | 2 | 166.7 | 19.36 | 8.659 |
| circuit: regulator | 3 | 0 | 0 | 1 | 1 | 6 | 3 | n/a | 241 | 16.13 | 16.28 |
| true_type: none | 3 | 0.3333 | 0.3333 | 1 | 1 | 4.667 | 3.333 | 1 | 212.3 | 17.35 | 14.21 |
| true_type: open | 5 | 0.4 | 0 | 1 | 1 | 6.4 | 3.6 | 1.833 | 257.8 | 19.11 | 13.52 |
| true_type: short | 2 | 0.5 | 0 | 1 | 1 | 3 | 2 | 1 | 239 | 19.11 | 12.73 |
| true_type: swapped | 2 | 0 | 0 | 1 | 1 | 5.5 | 4 | n/a | 222.5 | 19.23 | 11.57 |
| true_type: wrong_value | 3 | 0.6667 | 0.3333 | 1 | 1 | 5 | 2.667 | 2.167 | 264 | 18.88 | 13.9 |

Rates and accuracies are fractions (0–1).

Status counts:
- diagnosed: 15
- no_diagnosis: 0
- max_steps: 0
- llm_error: 0
- scored accuracy Wilson 95% interval: [19.8%, 64.3%]
- exact accuracy Wilson 95% interval: [3.7%, 37.9%]
