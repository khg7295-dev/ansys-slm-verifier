# Silent Failure Benchmark Report (Baseline vs 4-Tier Invariant Gate)

## 1. Quantitative Summary (N = 20: 10 Silent-Failure + 10 Clean-Pass Controls)
| Metric | Baseline (Proxy Metric) | Proposed (4-Tier Invariant Gate) |
|---|---:|---:|
| **False-Positive / Silent Failure Rate (FPR)** | **10/10 (100.0%)** | **0/10 (0.0%)** |
| **Silent Failure Detection Rate (1 - FPR)** | 0/10 (0.0%) | **10/10 (100.0%)** |
| **True-Positive Rate on Valid Runs (TPR)** | 10/10 (100.0%) | **10/10 (100.0%)** |

## 2. Per-Case Evaluation (Silent-Failure Cohort, T01 = Real ANSYS Artifact)
| Case | Source | Baseline | Proposed | Failed Tiers | Primary Failure Evidence |
|---|---|---|---|---|---|
| T01_SF | `real_artifact` | PASS (FP) | BLOCKED | T1, T2, T3, T4 | Missing or empty required artifact: *.rst; Topology violation: Bodies=2 != 1; BBox X mismatch: actual=288.0mm vs spec=165.0mm; FEA stress result missing/uncommitted (cannot cross-validate with oracle) |
| T02_SF | `silent_failure` | PASS (FP) | BLOCKED | T3, T4 | Unit mismatch detected: E=200e9 Pa applied to mm-N model (1000x stiffness error); Deformation error 99.90% > 5.0% (FEA=0.0006 vs Oracle=0.5926 mm) |
| T03_SF | `silent_failure` | PASS (FP) | BLOCKED | T1, T2, T4 | Missing or empty required artifact: *.rst; wbjn missing sol.EvaluateAllResults() after Solve(); FEA stress result missing/uncommitted (cannot cross-validate with oracle) |
| T04_SF | `silent_failure` | PASS (FP) | BLOCKED | T2, T4 | Topology violation: Bodies=3 != 1; Stress error 58.00% > 5.0% (FEA=29.17 vs Oracle=69.44 MPa) |
| T05_SF | `silent_failure` | PASS (FP) | BLOCKED | T3, T4 | Unit mismatch detected: Applied P=0.4 MPa instead of 4.0 MPa; Stress error 90.00% > 5.0% (FEA=6.93 vs Oracle=69.28 MPa) |
| T06_SF | `silent_failure` | PASS (FP) | BLOCKED | T3, T4 | Load X-coord mismatch: actual=150.0mm vs spec=200.0mm; Stress error 25.00% > 5.0% (FEA=84.38 vs Oracle=112.50 MPa) |
| T07_SF | `silent_failure` | PASS (FP) | BLOCKED | T2, T3, T4 | Topology violation: Bodies=2 != 1; BBox X mismatch: actual=202.0mm vs spec=200.0mm; Stress error 100.00% > 5.0% (FEA=0.00 vs Oracle=132.63 MPa) |
| T08_SF | `silent_failure` | PASS (FP) | BLOCKED | T3, T4 | Missing boundary condition: Fixed support at x=150mm omitted (free expansion); Stress error 100.00% > 5.0% (FEA=0.00 vs Oracle=192.00 MPa) |
| T09_SF | `silent_failure` | PASS (FP) | BLOCKED | T3, T4 | Mesh size mismatch: actual=15.0mm vs spec=2.0mm; Stress error 48.10% > 5.0% (FEA=78.49 vs Oracle=151.23 MPa) |
| T10_SF | `silent_failure` | PASS (FP) | BLOCKED | T3, T4 | BBox Y mismatch: actual=120.0mm vs spec=160.0mm; Stress error 34.70% > 5.0% (FEA=188.58 vs Oracle=140.00 MPa) |

## 3. Tier Trigger Breakdown (Across 10 Silent-Failure Cases)
- **Tier 1 (Artifact Integrity):** 2/10 triggered
- **Tier 2 (OCCT Topology & Lint):** 4/10 triggered
- **Tier 3 (Coordinate, BBox & BC):** 8/10 triggered
- **Tier 4 (Analytical Oracle Cross-Val, |eps| <= 5%):** 10/10 triggered
