# Experiment A: Organic LLM Failure & Closed-Loop Self-Repair (qwen2.5-coder:3b + ANSYS v261 MAPDL)

## 3-Way Comparison Summary (Table 1)
| Agent Configuration | Reported Pass | True Physical Pass | Organic False-Positive (Silent Failure) | Mean Turns |
|---|---:|---:|---:|---:|
| **1. Unverified Agent (Baseline, Pass@1)** | 0/10 (0.0%) | 0/10 (0.0%) | **0/10 (0.0% of passed, 0.0% overall)** | 1.00 |
| **2. 4-Tier Gate (Pass@1, Detection Only)** | 0/10 (0.0%) | 0/10 (0.0%) | **0/10 (0.0%)** | 1.00 |
| **3. 4-Tier Closed-Loop (Pass@3, Self-Repair)** | 0/10 (0.0%) | **0/10 (0.0%)** | **0/10 (0.0%)** | N/A |

- **Pass@1 Tier Failure Distribution (N=10):** T1(Artifact)=10, T2(OCCT/Lint)=10, T3(BBox/BC)=10, T4(Oracle ≤5%)=10

## Per-Task Organic Execution Log
| Task | Base@1 | Gate@1 | Loop@3 | Turn | Solids@1 | FEA vs Oracle@1 (MPa) | Key Pass@1 Diagnostic |
|---|---|---|---|---|---|---|---|
| T01 (crank_arm_combined) | FAIL | BLOCK | FAIL | - | None | None / 301.1393 | T1 FAIL: model.step missing or empty (cad_ec=1: Traceback (most recent call last):
  File  |
| T02 (cantilever_beam) | FAIL | BLOCK | FAIL | - | None | None / 133.3333 | T1 FAIL: model.step missing or empty (cad_ec=1: Traceback (most recent call last):
  File  |
| T03 (torsion_shaft) | FAIL | BLOCK | FAIL | - | None | None / 159.528 | T1 FAIL: model.step missing or empty (cad_ec=1: .BRepPrimAPI.BRepPrimAPI_MakeCylinder(R: f |
| T04 (stepped_3section_beam) | FAIL | BLOCK | FAIL | - | None | None / 69.4444 | T1 FAIL: model.step missing or empty (cad_ec=1: Traceback (most recent call last):
  File  |
| T05 (pressure_vessel_hoop) | FAIL | BLOCK | FAIL | - | None | None / 69.282 | T1 FAIL: model.step missing or empty (cad_ec=1: Traceback (most recent call last):
  File  |
| T06 (simply_supported_beam) | FAIL | BLOCK | FAIL | - | None | None / 112.5 | T1 FAIL: model.step missing or empty (cad_ec=1: Traceback (most recent call last):
  File  |
| T07 (stepped_axial_bar) | FAIL | BLOCK | FAIL | - | None | None / 132.6291 | T1 FAIL: model.step missing or empty (cad_ec=1: Traceback (most recent call last):
  File  |
| T08 (thermal_constrained_bar) | FAIL | BLOCK | FAIL | - | None | None / 192.0 | T1 FAIL: model.step missing or empty (cad_ec=1: s\expA_T08_try1\build_cad.py", line 7, in  |
| T09 (plate_circular_hole) | FAIL | BLOCK | FAIL | - | None | None / 151.2261 | T1 FAIL: model.step missing or empty (cad_ec=1: er_coord in zip(
                          |
| T10 (thick_walled_lame) | FAIL | BLOCK | FAIL | - | None | None / 140.0 | T1 FAIL: model.step missing or empty (cad_ec=1: Traceback (most recent call last):
  File  |
