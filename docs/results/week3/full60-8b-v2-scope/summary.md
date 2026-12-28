# Evaluation summary

- date: 2026-12-16T21:15:35.560455+00:00
- git sha: e992643
- config: {'base_url': 'http://localhost:11434/v1', 'model': 'qwen3:8b', 'api_key_env': None, 'temperature': 0.0, 'seed': 0, 'max_tokens': 8192, 'timeout_s': 600.0, 'max_steps': 15, 'think': None}
- model_digest: 500a1f067a9f782620b40bee6f7b0c89e17ae61f686b92c24933e4ca4b2b8b41
- context_length: [16384]
- prompt version: v2
- prompt sha256: ca35ca0b4a37e52cd37d03b22d1e7895ba0e0e9137829d60eec3440f73d529bf
- tool set: scope
- repeat: 0
- scenario dir: scenarios/generated
- subset file: None
- scenario count: 60
- completed count: 60

| Group | n | scored acc. | tool-aware acc. | exact acc. | tool-call rate | diagnosed rate | mean meas. | mean baseline meas. | meas. ratio | tool-aware meas. ratio vs DC | meas. ratio vs tools | mean voltage | mean waveform | mean current | mean completion tokens | mean tok/s | mean wall s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Overall | 60 | 0.4833 | 0.35 | 0.2667 | 1 | 0.9167 | 2.4 | 3.2 | 0.8315 | 0.8235 | 0.4118 | 2.333 | 0.06667 | 0 | 1.262e+04 | 15.71 | 811.3 |
| DC-visible | 48 | 0.3542 | 0.3333 | 0.2292 | 1 | 0.8958 | 2.458 | 3.271 | 0.8889 | 0.8654 | 0.4327 | 2.375 | 0.08333 | 0 | 1.382e+04 | 15.58 | 892.1 |
| Non-DC-visible | 12 | 1 | 0.4167 | 0.4167 | 1 | 1 | 2.167 | 2.917 | 0.7429 | 0.6875 | 0.3438 | 2.167 | 0 | 0 | 7833 | 16.24 | 488.1 |
| Hidden under DC | 12 | 1 | 0.4167 | 0.4167 | 1 | 1 | 2.167 | 2.917 | 0.7429 | 0.6875 | 0.3438 | 2.167 | 0 | 0 | 7833 | 16.24 | 488.1 |
| circuit: divider | 12 | 0.5 | 0.5 | 0.4167 | 1 | 1 | 1.5 | 2 | 0.75 | 0.75 | 0.375 | 1.5 | 0 | 0 | 8023 | 15.48 | 523.1 |
| circuit: led_driver | 12 | 0.25 | 0.25 | 0.25 | 1 | 0.75 | 2.667 | 5 | 0.7333 | 0.7333 | 0.3667 | 2.667 | 0 | 0 | 2.17e+04 | 15.81 | 1377 |
| circuit: opamp_noninv | 12 | 0.75 | 0.6667 | 0.3333 | 1 | 1 | 3 | 4 | 0.75 | 0.75 | 0.375 | 3 | 0 | 0 | 9678 | 16.41 | 591.9 |
| circuit: rc_filter | 12 | 0.5833 | 0.25 | 0.25 | 1 | 1 | 2.75 | 2 | 1.357 | 1.667 | 0.8333 | 2.417 | 0.3333 | 0 | 1.107e+04 | 16.66 | 669.7 |
| circuit: regulator | 12 | 0.3333 | 0.08333 | 0.08333 | 1 | 0.8333 | 2.083 | 3 | 0.6667 | 0.6667 | 0.3333 | 2.083 | 0 | 0 | 1.264e+04 | 14.2 | 895 |
| true_type: none | 5 | 1 | 1 | 1 | 1 | 1 | 2.2 | 3.2 | 0.6875 | 0.6875 | 0.3438 | 2.2 | 0 | 0 | 9015 | 16.38 | 557.7 |
| true_type: open | 19 | 0.3158 | 0.1579 | 0.05263 | 1 | 0.8947 | 2.316 | 3.158 | 0.9444 | 1 | 0.5 | 2.211 | 0.1053 | 0 | 1.322e+04 | 15.59 | 851.6 |
| true_type: short | 14 | 0.2857 | 0.2857 | 0.2143 | 1 | 0.8571 | 2.571 | 3.286 | 0.8 | 0.8 | 0.4 | 2.5 | 0.07143 | 0 | 1.426e+04 | 15.73 | 928.5 |
| true_type: swapped | 6 | 0.6667 | 0.5 | 0.3333 | 1 | 0.8333 | 2.833 | 3.667 | 0.7333 | 0.75 | 0.375 | 2.833 | 0 | 0 | 1.347e+04 | 15.82 | 858.1 |
| true_type: wrong_value | 16 | 0.625 | 0.375 | 0.3125 | 1 | 1 | 2.25 | 3 | 0.92 | 0.9333 | 0.4667 | 2.188 | 0.0625 | 0 | 1.129e+04 | 15.59 | 722.6 |

Rates and accuracies are fractions (0–1).
The legacy meas. ratio uses D-014-correct runs. Both tool-aware ratios use tool-aware-correct runs, against the DC and tool-matched baselines.

Status counts:
- diagnosed: 55
- no_diagnosis: 4
- max_steps: 0
- llm_error: 1
- scored accuracy Wilson 95% interval: [36.2%, 60.7%]
- tool-aware accuracy Wilson 95% interval: [24.2%, 47.6%]
- exact accuracy Wilson 95% interval: [17.1%, 39.0%]
