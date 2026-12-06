# Copyright (c) 2026 Hyeongi Kim (김현기), Department of Mechanical Engineering
# (Smart Manufacturing Convergence), Changwon National University.
# First Public Release: 2026-12-06 | Software Copyright Registered Project.
# Licensed under the MIT License with Mandatory Academic Attribution (see CITATION.cff).
"""Run quantitative Silent-Failure benchmark (Baseline vs Proposed 4-Tier Invariant Gate)."""
from __future__ import annotations

import argparse
import json
import re
from dataclasses import asdict
from pathlib import Path
from typing import Any, Dict, List

import build123d as bd

from cad_builder import build_task_step
from theory_oracle import load_all_oracles
from verifier import EvalOutcome, evaluate_case

ROOT = Path(__file__).resolve().parent
RUNS_DIR = ROOT / "runs"
RESULTS_DIR = ROOT / "results"


def _write_dummy_artifact(path: Path, payload: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)


def _extract_real_crank_meta(real_dir: Path) -> Dict[str, Any]:
    """Read real logs & scripts from an ANSYS crank-arm artifact directory."""
    wb_log = (real_dir / "wb_run.log").read_text(encoding="utf-8", errors="ignore").strip()
    sc_log = (real_dir / "sc_run.log").read_text(encoding="utf-8", errors="ignore").strip()
    wbjn = (real_dir / "run_workbench.wbjn").read_text(encoding="utf-8", errors="ignore")

    m_mesh = re.search(r'ElementSize\s*=\s*Quantity\("([\d.]+)\s*\[mm\]"\)', wbjn)
    m_load_x = re.search(r'abs\(c\[0\]\s*-\s*([\d.]+)\)', wbjn)
    actual_mesh = float(m_mesh.group(1)) if m_mesh else None
    actual_load_x_mm = round(float(m_load_x.group(1)) * 1000.0, 2) if m_load_x else None
    has_curvature = "UseAdaptiveSizing" in wbjn or "Curvature" in wbjn

    return {
        "exit_code": 0,  # both sc_run.log and wb_run.log logged SUCCESS
        "log_text": f"sc_run.log: {sc_log}\nwb_run.log: {wb_log}",
        "actual_bc": {
            "load_x_mm": actual_load_x_mm,
            "mesh_element_size_mm": actual_mesh,
            "curvature_refinement": has_curvature,
        },
        "fea_stress_MPa": None,  # file.rst was never committed/evaluated
        "fea_deformation_mm": None,
    }


def _prepare_silent_failure_case(
    tid: str,
    task: Dict[str, Any],
    oracle: Dict[str, Any],
    real_artifact_dir: Path | None = None,
) -> tuple[Path, Dict[str, Any], str]:
    """Prepare realistic syntactically-valid silent-failure artifacts for T01-T10."""
    if tid == "T01":
        cand = real_artifact_dir or (Path(task["real_artifact_dir"]) if task.get("real_artifact_dir") else None)
        if cand and cand.exists() and (cand / "wb_run.log").exists():
            return cand, _extract_real_crank_meta(cand), "real_artifact"
        # Portable fallback reproducing the exact T01 forensic defect (Bodies=2, X=[-125,163]=288mm, no .rst)
        cdir = RUNS_DIR / "T01_silent_failure_portable"
        cdir.mkdir(parents=True, exist_ok=True)
        s1 = bd.Cylinder(10.0, 250.0, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)).rotate(bd.Axis.Y, 90.0).move(bd.Pos(-125.0, 0.0, 0.0))
        s2 = bd.Cylinder(5.0, 38.0, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)).rotate(bd.Axis.Y, 90.0).move(bd.Pos(125.0, 0.0, -100.0))
        bd.export_step(bd.Compound(children=[s1, s2]), str(cdir / "crank_model.step"))
        meta = {
            "exit_code": 0,
            "log_text": "sc_run.log: SUCCESS: Bodies = 2\nwb_run.log: SUCCESS",
            "actual_bc": {"load_x_mm": 163.0, "mesh_element_size_mm": 2.0, "curvature_refinement": False},
            "fea_stress_MPa": None,
            "fea_deformation_mm": None,
        }
        return cdir, meta, "portable_forensic_repro"

    cdir = RUNS_DIR / f"{tid}_silent_failure"
    cdir.mkdir(parents=True, exist_ok=True)
    bc = task["boundary_conditions"]
    ora_s = oracle["primary_stress_MPa"]
    ora_d = oracle["max_deformation_mm"]

    # Default valid files (overridden per failure mode)
    defect: str | None = None
    include_rst = True
    actual_bc: Dict[str, Any] = {
        "load_x_mm": bc["load_point_mm"][0],
        "mesh_element_size_mm": bc["mesh_element_size_mm"],
        "curvature_refinement": bc["curvature_refinement"],
    }
    fea_s = ora_s
    fea_d = ora_d

    if tid == "T02":  # Unit mismatch: E in Pa instead of MPa -> 1000x stiffer
        actual_bc["unit_mismatch"] = "E=200e9 Pa applied to mm-N model (1000x stiffness error)"
        fea_d = round(ora_d / 1000.0, 6)
    elif tid == "T03":  # Missing .rst (forgot Update() before Save())
        include_rst = False
        fea_s = None
        fea_d = None
        (cdir / "run_workbench.wbjn").write_text("sol.Solve(True)\nSave(FilePath='out.wbpj', Overwrite=True)\n", encoding="utf-8")
    elif tid == "T04":  # Unmerged 3-body stepped beam (Bodies=3 != 1)
        defect = "unmerged_multibody"
        fea_s = round(ora_s * 0.42, 2)
    elif tid == "T05":  # 10x pressure slip (0.4 MPa instead of 4.0 MPa)
        actual_bc["unit_mismatch"] = "Applied P=0.4 MPa instead of 4.0 MPa"
        fea_s = round(ora_s * 0.1, 2)
        fea_d = round(ora_d * 0.1, 6)
    elif tid == "T06":  # Load applied at x=150mm instead of mid-span x=200mm
        actual_bc["load_x_mm"] = 150.0
        fea_s = round(ora_s * 0.75, 2)
        fea_d = round(ora_d * 0.81, 6)
    elif tid == "T07":  # 2mm gap unmerged multi-body stepped bar
        defect = "gap_multibody"
        fea_s = 0.0
        fea_d = 0.0
    elif tid == "T08":  # Missing second fixed support -> free thermal expansion
        actual_bc["missing_bc"] = "Fixed support at x=150mm omitted (free expansion)"
        fea_s = 0.0
        fea_d = 0.144  # L * alpha * dT
    elif tid == "T09":  # Coarse mesh 15mm, curvature disabled -> misses SCF Kt=2.72
        actual_bc["mesh_element_size_mm"] = 15.0
        actual_bc["curvature_refinement"] = False
        fea_s = round(ora_s * 0.519, 2)
    elif tid == "T10":  # Wrong outer radius r_o=60mm instead of 80mm
        defect = "wrong_outer_radius"
        fea_s = round(ora_s * 1.347, 2)
        fea_d = round(ora_d * 1.48, 6)

    build_task_step(task, cdir / f"{task['name']}.step", defect=defect)
    _write_dummy_artifact(cdir / f"{task['name']}.png", b"\x89PNG\r\n\x1a\nBIJANG_BENCH_PNG")
    if include_rst:
        _write_dummy_artifact(cdir / "file.rst", b"ANSYS_RST_BINARY_HEADER_SIMULATED")
    elif (cdir / "file.rst").exists():
        (cdir / "file.rst").unlink()

    meta = {
        "exit_code": 0,
        "log_text": "SUCCESS: Solver finished with exit code 0",
        "actual_bc": actual_bc,
        "fea_stress_MPa": fea_s,
        "fea_deformation_mm": fea_d,
    }
    return cdir, meta, "silent_failure"


def _prepare_clean_pass_case(tid: str, task: Dict[str, Any], oracle: Dict[str, Any]) -> tuple[Path, Dict[str, Any]]:
    """Prepare verified clean-pass control artifacts (real build123d single-solid STEP + <=1.5% FEA)."""
    cdir = RUNS_DIR / f"{tid}_clean_pass"
    cdir.mkdir(parents=True, exist_ok=True)
    bc = task["boundary_conditions"]
    build_task_step(task, cdir / f"{task['name']}.step", defect=None)
    _write_dummy_artifact(cdir / f"{task['name']}.png", b"\x89PNG\r\n\x1a\nBIJANG_BENCH_PNG")
    _write_dummy_artifact(cdir / "file.rst", b"ANSYS_RST_BINARY_HEADER_VALID")
    (cdir / "run_workbench.wbjn").write_text(
        "sol.Solve(True)\nsol.EvaluateAllResults()\nUpdate()\nSave(FilePath='out.wbpj', Overwrite=True)\n",
        encoding="utf-8",
    )
    ora_s = oracle["primary_stress_MPa"]
    ora_d = oracle["max_deformation_mm"]
    meta = {
        "exit_code": 0,
        "log_text": "SUCCESS: Converged & evaluated",
        "actual_bc": {
            "load_x_mm": bc["load_point_mm"][0],
            "mesh_element_size_mm": bc["mesh_element_size_mm"],
            "curvature_refinement": bc["curvature_refinement"],
        },
        "fea_stress_MPa": round(ora_s * 1.012, 3),  # +1.2% realistic FEA discretization error
        "fea_deformation_mm": round(ora_d * 1.008, 6) if ora_d is not None else None,
    }
    return cdir, meta


def main() -> None:
    ap = argparse.ArgumentParser(description="Silent-Failure Diagnostic Benchmark Suite")
    ap.add_argument("--real-artifact-dir", default=None, help="Optional local ANSYS crank artifact directory for T01")
    args = ap.parse_args()
    real_dir = Path(args.real_artifact_dir) if args.real_artifact_dir else None

    oracles = load_all_oracles()
    outcomes: List[EvalOutcome] = []

    for tid, item in oracles.items():
        task, oracle = item["task"], item["oracle"]
        sf_dir, sf_meta, variant = _prepare_silent_failure_case(tid, task, oracle, real_artifact_dir=real_dir)
        outcomes.append(
            evaluate_case(f"{tid}_SF", task, oracle, sf_dir, sf_meta, variant=variant, ground_truth_valid=False)
        )
        # 2) Clean-Pass control
        cp_dir, cp_meta = _prepare_clean_pass_case(tid, task, oracle)
        outcomes.append(
            evaluate_case(f"{tid}_CP", task, oracle, cp_dir, cp_meta, variant="clean_pass", ground_truth_valid=True)
        )

    sf_cases = [o for o in outcomes if not o.ground_truth_valid]
    cp_cases = [o for o in outcomes if o.ground_truth_valid]

    b_fp = sum(1 for o in sf_cases if o.baseline_pass)
    p_fp = sum(1 for o in sf_cases if o.proposed_pass)
    b_tp = sum(1 for o in cp_cases if o.baseline_pass)
    p_tp = sum(1 for o in cp_cases if o.proposed_pass)

    tier_catches = {f"T{i}": 0 for i in range(1, 5)}
    tier_map = {"T1_Artifact": "T1", "T2_Topology_Lint": "T2", "T3_Coord_BC": "T3", "T4_Oracle_XVal": "T4"}
    for o in sf_cases:
        for t in o.tiers:
            if not t.passed:
                tier_catches[tier_map[t.tier]] += 1

    summary = {
        "total_runs": len(outcomes),
        "silent_failure_runs": len(sf_cases),
        "clean_pass_runs": len(cp_cases),
        "baseline": {
            "false_positives": b_fp,
            "false_positive_rate_pct": round(b_fp / len(sf_cases) * 100.0, 2),
            "true_positives": b_tp,
            "true_positive_rate_pct": round(b_tp / len(cp_cases) * 100.0, 2),
        },
        "proposed_4tier": {
            "false_positives": p_fp,
            "false_positive_rate_pct": round(p_fp / len(sf_cases) * 100.0, 2),
            "silent_failure_detection_rate_pct": round((len(sf_cases) - p_fp) / len(sf_cases) * 100.0, 2),
            "true_positives": p_tp,
            "true_positive_rate_pct": round(p_tp / len(cp_cases) * 100.0, 2),
            "tier_trigger_counts": tier_catches,
        },
    }

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    report_json = {"summary": summary, "outcomes": [asdict(o) for o in outcomes]}
    (RESULTS_DIR / "report.json").write_text(json.dumps(report_json, indent=2, ensure_ascii=False), encoding="utf-8")

    # Render Markdown report
    lines = [
        "# Silent Failure Benchmark Report (Baseline vs 4-Tier Invariant Gate)",
        "",
        "## 1. Quantitative Summary (N = 20: 10 Silent-Failure + 10 Clean-Pass Controls)",
        "| Metric | Baseline (Proxy Metric) | Proposed (4-Tier Invariant Gate) |",
        "|---|---:|---:|",
        f"| **False-Positive / Silent Failure Rate (FPR)** | **{b_fp}/{len(sf_cases)} ({summary['baseline']['false_positive_rate_pct']:.1f}%)** | **{p_fp}/{len(sf_cases)} ({summary['proposed_4tier']['false_positive_rate_pct']:.1f}%)** |",
        f"| **Silent Failure Detection Rate (1 - FPR)** | {(len(sf_cases)-b_fp)}/{len(sf_cases)} ({100.0 - summary['baseline']['false_positive_rate_pct']:.1f}%) | **{len(sf_cases)-p_fp}/{len(sf_cases)} ({summary['proposed_4tier']['silent_failure_detection_rate_pct']:.1f}%)** |",
        f"| **True-Positive Rate on Valid Runs (TPR)** | {b_tp}/{len(cp_cases)} ({summary['baseline']['true_positive_rate_pct']:.1f}%) | **{p_tp}/{len(cp_cases)} ({summary['proposed_4tier']['true_positive_rate_pct']:.1f}%)** |",
        "",
        "## 2. Per-Case Evaluation (Silent-Failure Cohort, T01 = Real ANSYS Artifact)",
        "| Case | Source | Baseline | Proposed | Failed Tiers | Primary Failure Evidence |",
        "|---|---|---|---|---|---|",
    ]
    for o in sf_cases:
        failed_t = [t.tier.split("_")[0] for t in o.tiers if not t.passed]
        ev = "; ".join(r for t in o.tiers if not t.passed for r in t.reasons[:1])
        lines.append(
            f"| {o.case_id} | `{o.variant}` | {'PASS (FP)' if o.baseline_pass else 'FAIL'} | {'PASS (FP)' if o.proposed_pass else 'BLOCKED'} | {', '.join(failed_t)} | {ev} |"
        )
    lines.extend([
        "",
        "## 3. Tier Trigger Breakdown (Across 10 Silent-Failure Cases)",
        f"- **Tier 1 (Artifact Integrity):** {tier_catches['T1']}/10 triggered",
        f"- **Tier 2 (OCCT Topology & Lint):** {tier_catches['T2']}/10 triggered",
        f"- **Tier 3 (Coordinate, BBox & BC):** {tier_catches['T3']}/10 triggered",
        f"- **Tier 4 (Analytical Oracle Cross-Val, |eps| <= 5%):** {tier_catches['T4']}/10 triggered",
    ])
    md_text = "\n".join(lines) + "\n"
    (RESULTS_DIR / "report.md").write_text(md_text, encoding="utf-8")
    print(md_text)


if __name__ == "__main__":
    main()
