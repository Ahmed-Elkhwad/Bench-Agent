# Evaluation summary

- date: 2026-12-28T23:26:32.840808+00:00
- git sha: e992643
- config: {'base_url': 'http://localhost:11434/v1', 'model': 'qwen3:8b', 'api_key_env': None, 'temperature': 0.0, 'seed': 0, 'max_tokens': 8192, 'timeout_s': 600.0, 'max_steps': 15, 'think': None}
- model_digest: 500a1f067a9f782620b40bee6f7b0c89e17ae61f686b92c24933e4ca4b2b8b41
- context_length: [16384]
- prompt version: v2
- prompt sha256: ca35ca0b4a37e52cd37d03b22d1e7895ba0e0e9137829d60eec3440f73d529bf
- tool set: full
- repeat: 0
- scenario dir: scenarios/generated
- subset file: None
- scenario count: 60
- completed count: 60

| Group | n | scored acc. | tool-aware acc. | exact acc. | tool-call rate | diagnosed rate | mean meas. | mean baseline meas. | meas. ratio | tool-aware meas. ratio vs DC | meas. ratio vs tools | mean voltage | mean waveform | mean current | mean completion tokens | mean tok/s | mean wall s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Overall | 60 | 0.55 | 0.4333 | 0.4333 | 1 | 0.9 | 2.733 | 3.2 | 0.8646 | 0.8974 | 0.2593 | 1.767 | 0 | 0.9667 | 1.374e+04 | 15.26 | 924.1 |
| DC-visible | 48 | 0.4583 | 0.4375 | 0.4375 | 1 | 0.875 | 2.833 | 3.271 | 0.9375 | 0.9355 | 0.271 | 1.792 | 0 | 1.042 | 1.439e+04 | 14.96 | 992.9 |
| Non-DC-visible | 12 | 0.9167 | 0.4167 | 0.4167 | 1 | 1 | 2.333 | 2.917 | 0.7188 | 0.75 | 0.2143 | 1.667 | 0 | 0.6667 | 1.114e+04 | 16.47 | 648.8 |
| Hidden under DC | 12 | 0.9167 | 0.4167 | 0.4167 | 1 | 1 | 2.333 | 2.917 | 0.7188 | 0.75 | 0.2143 | 1.667 | 0 | 0.6667 | 1.114e+04 | 16.47 | 648.8 |
| circuit: divider | 12 | 0.8333 | 0.75 | 0.75 | 1 | 1 | 2.167 | 2 | 1 | 1 | 0.2857 | 1.25 | 0 | 0.9167 | 5192 | 16.14 | 330 |
| circuit: led_driver | 12 | 0.25 | 0.25 | 0.25 | 1 | 0.75 | 3.167 | 5 | 0.7333 | 0.7333 | 0.2292 | 2.083 | 0 | 1.083 | 2.516e+04 | 14.31 | 1753 |
| circuit: opamp_noninv | 12 | 0.6667 | 0.5833 | 0.5833 | 1 | 1 | 3.167 | 4 | 0.7812 | 0.8214 | 0.2527 | 2.167 | 0 | 1 | 9881 | 14.93 | 666 |
| circuit: rc_filter | 12 | 0.5833 | 0.3333 | 0.3333 | 1 | 0.9167 | 2.083 | 2 | 0.8571 | 1 | 0.25 | 1.25 | 0 | 0.8333 | 9728 | 14.27 | 717.2 |
| circuit: regulator | 12 | 0.4167 | 0.25 | 0.25 | 1 | 0.8333 | 3.083 | 3 | 1 | 1.111 | 0.2778 | 2.083 | 0 | 1 | 1.872e+04 | 16.67 | 1154 |
| true_type: none | 5 | 1 | 1 | 1 | 1 | 1 | 2.4 | 3.2 | 0.75 | 0.75 | 0.2143 | 1.8 | 0 | 0.6 | 9721 | 16.59 | 590.8 |
| true_type: open | 19 | 0.4211 | 0.2632 | 0.2632 | 1 | 0.8421 | 2.579 | 3.158 | 0.8182 | 0.9286 | 0.26 | 1.737 | 0 | 0.8421 | 1.482e+04 | 15.26 | 988.1 |
| true_type: short | 14 | 0.2857 | 0.2857 | 0.2857 | 1 | 0.9286 | 2.857 | 3.286 | 0.9 | 0.9 | 0.2571 | 1.786 | 0 | 1.071 | 1.553e+04 | 15.1 | 1062 |
| true_type: swapped | 6 | 0.6667 | 0.5 | 0.5 | 1 | 0.8333 | 2.833 | 3.667 | 0.8 | 0.8333 | 0.2564 | 2 | 0 | 0.8333 | 1.117e+04 | 14.1 | 848.3 |
| true_type: wrong_value | 16 | 0.75 | 0.5625 | 0.5625 | 1 | 0.9375 | 2.875 | 3 | 0.9697 | 1 | 0.2889 | 1.688 | 0 | 1.188 | 1.31e+04 | 15.43 | 859.7 |

Rates and accuracies are fractions (0–1).
The legacy meas. ratio uses D-014-correct runs. Both tool-aware ratios use tool-aware-correct runs, against the DC and tool-matched baselines.

Status counts:
- diagnosed: 54
- no_diagnosis: 2
- max_steps: 0
- llm_error: 4
- scored accuracy Wilson 95% interval: [42.5%, 66.9%]
- tool-aware accuracy Wilson 95% interval: [31.6%, 55.9%]
- exact accuracy Wilson 95% interval: [31.6%, 55.9%]
