# Experiment C: Skeleton + EN JSON Slot-Filling (<1.2KB) + 4-Tier Pinpoint Pass@3 (qwen2.5-coder:3b + ANSYS v261)

- **System Prompt Size:** 430 B (~332 avg prompt tokens, **4.05%** of 8192 ctx) | **Mean Latency:** 95.34 ms/tok

## 3-Way Comparison Summary (Experiment C)
| Agent Configuration | Reported Pass | True Physical Pass (`|ε|≤5%`) | Organic Silent Failure (FPR) | Mean Turns |
|---|---:|---:|---:|---:|
| **1. Unverified Agent (Baseline, Pass@1)** | 10/10 (100.0%) | 8/10 (80.0%) | **2/10 (20.0% of passed, 20.0% overall)** | 1.00 |
| **2. 4-Tier Gate (Pass@1, Detection Only)** | 8/10 (80.0%) | 8/10 (80.0%) | **0/10 (0.0%)** | 1.00 |
| **3. 4-Tier Pinpoint Loop (Pass@3, Self-Repair)** | 8/10 (80.0%) | **8/10 (80.0%)** | **0/10 (0.0%)** | 1.0 |

## Per-Task Closed-Loop Execution Log
| Task | Base@1 | Gate@1 | Loop@3 | Turn | FEA@1 / Oracle (MPa) | FEA@Final / Oracle (MPa) | Pass@1 Diagnostic |
|---|---|---|---|---|---|---|---|
| T01 (crank_arm_combined) | PASS | PASS | PASS | 1 | 301.18 / 301.1393 | 301.18 / 301.1393 | PASS |
| T02 (cantilever_beam) | PASS | PASS | PASS | 1 | 133.33 / 133.3333 | 133.33 / 133.3333 | PASS |
| T03 (torsion_shaft) | PASS | BLOCK | FAIL | - | 0.1595 / 159.528 | 0.1595 / 159.528 | Tier4 Error: Stress 99.9% mismatch (FEA=0.16 vs Oracle=159.53 MPa, ratio=1000.18x) -> |
| T04 (stepped_3section_beam) | PASS | PASS | PASS | 1 | 69.444 / 69.4444 | 69.444 / 69.4444 | PASS |
| T05 (pressure_vessel_hoop) | PASS | PASS | PASS | 1 | 71.025 / 69.282 | 71.025 / 69.282 | PASS |
| T06 (simply_supported_beam) | PASS | PASS | PASS | 1 | 112.5 / 112.5 | 112.5 / 112.5 | PASS |
| T07 (stepped_axial_bar) | PASS | PASS | PASS | 1 | 132.65 / 132.6291 | 132.65 / 132.6291 | PASS |
| T08 (thermal_constrained_bar) | PASS | PASS | PASS | 1 | 192.0 / 192.0 | 192.0 / 192.0 | PASS |
| T09 (plate_circular_hole) | PASS | BLOCK | FAIL | - | 142.88 / 151.2261 | 142.88 / 151.2261 | Tier4 Error: Stress 5.5% mismatch (FEA=142.88 vs Oracle=151.23 MPa, ratio=1.06x) -> c |
| T10 (thick_walled_lame) | PASS | PASS | PASS | 1 | 134.31 / 140.0 | 134.31 / 140.0 | PASS |
