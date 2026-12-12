# Evaluation summary

- date: 2026-12-03T21:20:09.103967+00:00
- git sha: f16a607
- config: {'base_url': 'http://localhost:11434/v1', 'model': 'qwen3:4b-instruct', 'api_key_env': None, 'temperature': 0.0, 'seed': 0, 'max_tokens': 8192, 'timeout_s': 600.0, 'max_steps': 15, 'think': None}
- model_digest: 0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0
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
| Overall | 15 | 0.5333 | 0.2 | 1 | 1 | 2.467 | 3.2 | 0.7826 | 561.5 | 38.88 | 14.74 |
| DC-visible | 8 | 0.125 | 0 | 1 | 1 | 2.5 | 3.375 | 0.5 | 573.1 | 38.51 | 14.94 |
| Non-DC-visible | 7 | 1 | 0.4286 | 1 | 1 | 2.429 | 3 | 0.8095 | 548.1 | 39.29 | 14.52 |
| circuit: divider | 3 | 0.6667 | 0.3333 | 1 | 1 | 1 | 2 | 0.5 | 346.7 | 38.67 | 9.597 |
| circuit: led_driver | 3 | 0.3333 | 0.3333 | 1 | 1 | 3 | 5 | 0.6 | 968 | 38.3 | 25.74 |
| circuit: opamp_noninv | 3 | 0.3333 | 0 | 1 | 1 | 3.333 | 4 | 0.75 | 530 | 40.13 | 13.32 |
| circuit: rc_filter | 3 | 0.6667 | 0 | 1 | 1 | 2 | 2 | 1 | 477.7 | 39.06 | 12.28 |
| circuit: regulator | 3 | 0.6667 | 0.3333 | 1 | 1 | 3 | 3 | 1 | 485 | 38.22 | 12.78 |
| true_type: none | 3 | 1 | 1 | 1 | 1 | 2.333 | 3.333 | 0.7 | 706.7 | 39.17 | 19.25 |
| true_type: open | 5 | 0.4 | 0 | 1 | 1 | 2.8 | 3.6 | 0.8333 | 579.4 | 39.56 | 14.66 |
| true_type: short | 2 | 0.5 | 0 | 1 | 1 | 1.5 | 2 | 0.5 | 452.5 | 33.51 | 13.63 |
| true_type: swapped | 2 | 0.5 | 0 | 1 | 1 | 3 | 4 | 1 | 435.5 | 38.33 | 11.4 |
| true_type: wrong_value | 3 | 0.3333 | 0 | 1 | 1 | 2.333 | 2.667 | 1 | 543 | 41.38 | 13.33 |

Rates and accuracies are fractions (0–1).

Status counts:
- diagnosed: 15
- no_diagnosis: 0
- max_steps: 0
- llm_error: 0
- scored accuracy Wilson 95% interval: [30.1%, 75.2%]
- exact accuracy Wilson 95% interval: [7.0%, 45.2%]
