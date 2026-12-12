# Evaluation summary

- date: 2026-12-03T17:31:07.855522+00:00
- git sha: f16a607
- config: {'base_url': 'http://localhost:11434/v1', 'model': 'qwen3:8b', 'api_key_env': None, 'temperature': 0.0, 'seed': 0, 'max_tokens': 8192, 'timeout_s': 600.0, 'max_steps': 15, 'think': None}
- model_digest: 500a1f067a9f782620b40bee6f7b0c89e17ae61f686b92c24933e4ca4b2b8b41
- context_length: [16384]
- prompt version: v1
- prompt sha256: 0f6b950e52210e9708f8a626e357458fe696a76da0975348d61bce6b312d2e10
- tool set: dc
- repeat: 1
- scenario dir: scenarios/generated
- subset file: scenarios/dev-v1.txt
- scenario count: 15
- completed count: 15

| Group | n | scored acc. | exact acc. | tool-call rate | diagnosed rate | mean meas. | mean baseline meas. | meas. ratio | mean completion tokens | mean tok/s | mean wall s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Overall | 15 | 0.6667 | 0.2 | 1 | 0.9333 | 2.333 | 3.2 | 0.8148 | 1.215e+04 | 18.38 | 678 |
| DC-visible | 8 | 0.625 | 0.25 | 1 | 0.875 | 2.5 | 3.375 | 0.8571 | 1.392e+04 | 17.68 | 785.8 |
| Non-DC-visible | 7 | 0.7143 | 0.1429 | 1 | 1 | 2.143 | 3 | 0.7692 | 1.014e+04 | 19.18 | 554.8 |
| circuit: divider | 3 | 1 | 0.3333 | 1 | 1 | 2.333 | 2 | 1.167 | 4556 | 18.59 | 270.7 |
| circuit: led_driver | 3 | 0 | 0 | 1 | 0.6667 | 2.333 | 5 | n/a | 3.011e+04 | 17.9 | 1683 |
| circuit: opamp_noninv | 3 | 1 | 0.3333 | 1 | 1 | 2.333 | 4 | 0.5833 | 4281 | 19.18 | 227.8 |
| circuit: rc_filter | 3 | 1 | 0.3333 | 1 | 1 | 2 | 2 | 1 | 8160 | 18.34 | 444.6 |
| circuit: regulator | 3 | 0.3333 | 0 | 1 | 1 | 2.667 | 3 | 0.6667 | 1.366e+04 | 17.92 | 764.6 |
| true_type: none | 3 | 0.3333 | 0.3333 | 1 | 1 | 2.333 | 3.333 | 1 | 1.455e+04 | 19.53 | 803.7 |
| true_type: open | 5 | 0.6 | 0 | 1 | 0.8 | 2.6 | 3.6 | 0.7 | 1.413e+04 | 18.68 | 776.1 |
| true_type: short | 2 | 1 | 0.5 | 1 | 1 | 2 | 2 | 1 | 5501 | 14.18 | 387.5 |
| true_type: swapped | 2 | 0.5 | 0 | 1 | 1 | 2 | 4 | 0.6667 | 1.909e+04 | 17.85 | 1081 |
| true_type: wrong_value | 3 | 1 | 0.3333 | 1 | 1 | 2.333 | 2.667 | 0.875 | 6277 | 19.91 | 313.9 |

Rates and accuracies are fractions (0–1).

Status counts:
- diagnosed: 14
- no_diagnosis: 1
- max_steps: 0
- llm_error: 0
- scored accuracy Wilson 95% interval: [41.7%, 84.8%]
- exact accuracy Wilson 95% interval: [7.0%, 45.2%]
