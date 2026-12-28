# Evaluation summary

- date: 2026-12-15T18:21:58.441346+00:00
- git sha: e992643
- config: {'base_url': 'http://localhost:11434/v1', 'model': 'qwen3:8b', 'api_key_env': None, 'temperature': 0.0, 'seed': 0, 'max_tokens': 8192, 'timeout_s': 600.0, 'max_steps': 15, 'think': None}
- model_digest: 500a1f067a9f782620b40bee6f7b0c89e17ae61f686b92c24933e4ca4b2b8b41
- context_length: [16384]
- prompt version: v2
- prompt sha256: ca35ca0b4a37e52cd37d03b22d1e7895ba0e0e9137829d60eec3440f73d529bf
- tool set: dc
- repeat: 0
- scenario dir: scenarios/generated
- subset file: None
- scenario count: 60
- completed count: 60

| Group | n | scored acc. | tool-aware acc. | exact acc. | tool-call rate | diagnosed rate | mean meas. | mean baseline meas. | meas. ratio | tool-aware meas. ratio vs DC | meas. ratio vs tools | mean voltage | mean waveform | mean current | mean completion tokens | mean tok/s | mean wall s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Overall | 60 | 0.6667 | 0.6667 | 0.4167 | 1 | 0.9833 | 2.183 | 3.2 | 0.6991 | 0.6991 | 0.6991 | 2.183 | 0 | 0 | 1.369e+04 | 17.48 | 811.1 |
| DC-visible | 48 | 0.5833 | 0.5833 | 0.4167 | 1 | 0.9792 | 2.271 | 3.271 | 0.7308 | 0.7308 | 0.7308 | 2.271 | 0 | 0 | 1.482e+04 | 17.49 | 874.7 |
| Non-DC-visible | 12 | 1 | 1 | 0.4167 | 1 | 1 | 1.833 | 2.917 | 0.6286 | 0.6286 | 0.6286 | 1.833 | 0 | 0 | 9170 | 17.42 | 556.6 |
| Hidden under DC | 12 | 1 | 1 | 0.4167 | 1 | 1 | 1.833 | 2.917 | 0.6286 | 0.6286 | 0.6286 | 1.833 | 0 | 0 | 9170 | 17.42 | 556.6 |
| circuit: divider | 12 | 0.9167 | 0.9167 | 0.6667 | 1 | 1 | 1.167 | 2 | 0.5455 | 0.5455 | 0.5455 | 1.167 | 0 | 0 | 5457 | 19.52 | 293.4 |
| circuit: led_driver | 12 | 0.3333 | 0.3333 | 0.3333 | 1 | 0.9167 | 2.917 | 5 | 0.6 | 0.6 | 0.6 | 2.917 | 0 | 0 | 2.382e+04 | 17.11 | 1399 |
| circuit: opamp_noninv | 12 | 0.5833 | 0.5833 | 0.3333 | 1 | 1 | 3 | 4 | 0.75 | 0.75 | 0.75 | 3 | 0 | 0 | 7383 | 17.7 | 425.4 |
| circuit: rc_filter | 12 | 0.9167 | 0.9167 | 0.4167 | 1 | 1 | 1.667 | 2 | 0.8182 | 0.8182 | 0.8182 | 1.667 | 0 | 0 | 1.558e+04 | 17.05 | 914.4 |
| circuit: regulator | 12 | 0.5833 | 0.5833 | 0.3333 | 1 | 1 | 2.167 | 3 | 0.7619 | 0.7619 | 0.7619 | 2.167 | 0 | 0 | 1.621e+04 | 16 | 1024 |
| true_type: none | 5 | 1 | 1 | 1 | 1 | 1 | 2 | 3.2 | 0.625 | 0.625 | 0.625 | 2 | 0 | 0 | 8069 | 18.31 | 490.2 |
| true_type: open | 19 | 0.6842 | 0.6842 | 0.4211 | 1 | 0.9474 | 2 | 3.158 | 0.6757 | 0.6757 | 0.6757 | 2 | 0 | 0 | 1.437e+04 | 17.24 | 847.6 |
| true_type: short | 14 | 0.5 | 0.5 | 0.2143 | 1 | 1 | 2.714 | 3.286 | 0.9 | 0.9 | 0.9 | 2.714 | 0 | 0 | 1.667e+04 | 17.46 | 988.5 |
| true_type: swapped | 6 | 0.5 | 0.5 | 0.3333 | 1 | 1 | 2.333 | 3.667 | 0.6667 | 0.6667 | 0.6667 | 2.333 | 0 | 0 | 1.215e+04 | 17.12 | 717.2 |
| true_type: wrong_value | 16 | 0.75 | 0.75 | 0.4375 | 1 | 1 | 1.938 | 3 | 0.6452 | 0.6452 | 0.6452 | 1.938 | 0 | 0 | 1.261e+04 | 17.64 | 748 |

Rates and accuracies are fractions (0–1).
The legacy meas. ratio uses D-014-correct runs. Both tool-aware ratios use tool-aware-correct runs, against the DC and tool-matched baselines.

Status counts:
- diagnosed: 59
- no_diagnosis: 1
- max_steps: 0
- llm_error: 0
- scored accuracy Wilson 95% interval: [54.1%, 77.3%]
- tool-aware accuracy Wilson 95% interval: [54.1%, 77.3%]
- exact accuracy Wilson 95% interval: [30.1%, 54.3%]
