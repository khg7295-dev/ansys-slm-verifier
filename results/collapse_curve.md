# Experiment B: Guardrail Collapse Curve (qwen2.5-coder:3b, num_ctx=8192, N=10 tasks/level)

| Guardrail Size (KB) | Est. Tokens | Context Occupancy (%) | ASCII Path (%) | Single Solid `Bodies==1` (%) | True Pass `|eps|<=5%` (%) | Valid Resp (%) | Latency (ms/tok) |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.0 KB | 0 | 0.0% | 100.0% | 0.0% | 0.0% | 100.0% | 105.30 |
| 4.6 KB | 973 | 11.9% | 60.0% | 10.0% | 0.0% | 60.0% | 133.61 |
| 25.0 KB | 6428 | 78.5% | 90.0% | 0.0% | 0.0% | 90.0% | 172.01 |
| 80.0 KB | 18809 | 229.6% | 70.0% | 0.0% | 0.0% | 70.0% | 156.22 |
| 200.0 KB | 49489 | 604.1% | 100.0% | 0.0% | 0.0% | 100.0% | 156.86 |
