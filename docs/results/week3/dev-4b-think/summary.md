# Evaluation summary

- date: 2026-12-03T21:15:45.628311+00:00
- git sha: f16a607
- config: {'base_url': 'http://localhost:11434/v1', 'model': 'qwen3:4b', 'api_key_env': None, 'temperature': 0.0, 'seed': 0, 'max_tokens': 8192, 'timeout_s': 600.0, 'max_steps': 15, 'think': None}
- model_digest: 359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7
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
| Overall | 15 | 0.7333 | 0.3333 | 1 | 0.9333 | 1.467 | 3.2 | 0.4848 | 9603 | 23.19 | 549.2 |
| DC-visible | 8 | 0.625 | 0.375 | 1 | 0.875 | 1.5 | 3.375 | 0.5 | 9602 | 21.54 | 636.5 |
| Non-DC-visible | 7 | 0.8571 | 0.2857 | 1 | 1 | 1.429 | 3 | 0.4737 | 9605 | 25.08 | 449.4 |
| circuit: divider | 3 | 0.6667 | 0.3333 | 1 | 1 | 1 | 2 | 0.5 | 5711 | 33.19 | 172.2 |
| circuit: led_driver | 3 | 0.3333 | 0.3333 | 1 | 1 | 1.333 | 5 | 0.2 | 1.125e+04 | 31.63 | 356.3 |
| circuit: opamp_noninv | 3 | 1 | 0.3333 | 1 | 1 | 2 | 4 | 0.5 | 1.346e+04 | 15.77 | 919.2 |
| circuit: rc_filter | 3 | 1 | 0.3333 | 1 | 1 | 1 | 2 | 0.5 | 7985 | 11.71 | 682.5 |
| circuit: regulator | 3 | 0.6667 | 0.3333 | 1 | 0.6667 | 2 | 3 | 0.6667 | 9609 | 23.65 | 615.5 |
| true_type: none | 3 | 0.6667 | 0.6667 | 1 | 1 | 1.333 | 3.333 | 0.375 | 8990 | 34.42 | 261 |
| true_type: open | 5 | 0.6 | 0 | 1 | 0.8 | 1.8 | 3.6 | 0.5 | 1.068e+04 | 16.29 | 779 |
| true_type: short | 2 | 1 | 0.5 | 1 | 1 | 1 | 2 | 0.5 | 6889 | 22.58 | 433.1 |
| true_type: swapped | 2 | 0.5 | 0 | 1 | 1 | 1.5 | 4 | 0.6667 | 1.106e+04 | 29.79 | 377.1 |
| true_type: wrong_value | 3 | 1 | 0.6667 | 1 | 1 | 1.333 | 2.667 | 0.5 | 9259 | 19.46 | 646.3 |

Rates and accuracies are fractions (0–1).

Status counts:
- diagnosed: 14
- no_diagnosis: 0
- max_steps: 0
- llm_error: 1
- scored accuracy Wilson 95% interval: [48.0%, 89.1%]
- exact accuracy Wilson 95% interval: [15.2%, 58.3%]
