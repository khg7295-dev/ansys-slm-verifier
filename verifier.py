# Copyright (c) 2026 Hyeongi Kim (김현기), Department of Mechanical Engineering
# (Smart Manufacturing Convergence), Changwon National University.
# First Public Release: 2026-12-06 | Software Copyright Registered Project.
# Licensed under the MIT License with Mandatory Academic Attribution (see CITATION.cff).
"""Baseline (Proxy Metric) vs Proposed (4-Tier Invariant Gate) verifier for CAE/FEA."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

import build123d as bd


@dataclass
class TierResult:
    tier: str
    passed: bool
    reasons: List[str] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)


@dataclass
class EvalOutcome:
    case_id: str
    task_id: str
    variant: str  # "silent_failure" | "clean_pass" | "real_artifact"
    ground_truth_valid: bool
    baseline_pass: bool
    proposed_pass: bool
    baseline_reason: str
    tiers: List[TierResult]


def evaluate_baseline(run_meta: Dict[str, Any]) -> tuple[bool, str]:
    """
    Baseline (Proxy Metric) replicating legacy ansys-runner.ts (L171) & wb_run.log check:
    Passes if process exit_code == 0 AND (log contains SUCCESS OR any numeric output parsed).
    """
    exit_code = run_meta.get("exit_code", 1)
    log_text = run_meta.get("log_text", "")
    parsed_any = (
        run_meta.get("fea_stress_MPa") is not None
        or run_meta.get("fea_deformation_mm") is not None
        or "SUCCESS" in log_text.upper()
    )
    ok = (exit_code == 0) and bool(parsed_any)
    reason = "exit_code=0 & SUCCESS/output parsed" if ok else f"exit_code={exit_code}, parsed={parsed_any}"
    return ok, reason


def _try_sim_lint(script_path: Optional[Path]) -> Dict[str, Any]:
    """Run external `sim lint` CLI if callable; fallback cleanly if blocked/unavailable."""
    if not script_path or not script_path.exists():
        return {"ran": False, "available": False, "exit_code": None, "issues": []}
    sim_bin = shutil.which("sim")
    if not sim_bin:
        return {"ran": False, "available": False, "exit_code": None, "issues": []}
    try:
        proc = subprocess.run(
            [sim_bin, "lint", str(script_path), "--solver", "ansys"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        out = (proc.stdout + "\n" + proc.stderr).strip()
        if proc.returncode != 0 and not out:
            return {"ran": False, "available": False, "exit_code": proc.returncode, "issues": []}
        issues = [ln for ln in out.splitlines() if re.search(r"ERROR|WARN|FAIL", ln, re.I)]
        return {"ran": True, "available": True, "exit_code": proc.returncode, "issues": issues[:5]}
    except Exception:
        return {"ran": False, "available": False, "exit_code": None, "issues": []}


def _static_cae_lint(script_texts: List[str], wbjn_text: str) -> List[str]:
    """Deterministic CAE script linter mirroring sim-cli & Rule W1-W4 checks."""
    issues: List[str] = []
    joined = "\n".join(script_texts)
    if wbjn_text:
        if "sol.Solve(" in wbjn_text and "EvaluateAllResults" not in wbjn_text:
            issues.append("wbjn missing sol.EvaluateAllResults() after Solve()")
        if "Save(" in wbjn_text and "Update()" not in wbjn_text:
            issues.append("wbjn missing Update() before Save() (risk of uncommitted .rst)")
    if "Combine.Merge 없이" in joined:
        issues.append("Geometry script explicitly skipped Boolean Merge (Combine.Merge)")
    return issues


def _inspect_step_occt(step_path: Path) -> Dict[str, Any]:
    """Real OCCT/build123d topology and bounding-box inspection of a .step file."""
    shape = bd.import_step(str(step_path))
    solids = shape.solids()
    bb = shape.bounding_box()
    return {
        "solids_count": len(solids),
        "is_valid": bool(shape.is_valid),
        "bbox_mm": {
            "x": round(float(bb.size.X), 3),
            "y": round(float(bb.size.Y), 3),
            "z": round(float(bb.size.Z), 3),
        },
        "x_range_mm": [round(float(bb.min.X), 3), round(float(bb.max.X), 3)],
    }


def evaluate_4tier(
    task: Dict[str, Any],
    oracle: Dict[str, Any],
    artifact_dir: Path,
    run_meta: Dict[str, Any],
    tol_pct: float = 5.0,
) -> List[TierResult]:
    """Run Proposed 4-Tier Invariant Gate."""
    tiers: List[TierResult] = []

    # --- Tier 1: Deliverable Artifact Integrity (.step, .rst, .png, size > 0) ---
    t1_reasons: List[str] = []
    t1_found: Dict[str, int] = {}
    all_files = [p for p in artifact_dir.rglob("*") if p.is_file()] if artifact_dir.exists() else []
    for ext in task.get("required_artifacts", [".step", ".rst", ".png"]):
        matches = [p for p in all_files if p.suffix.lower() == ext.lower() and p.stat().st_size > 0]
        if matches:
            t1_found[ext] = max(p.stat().st_size for p in matches)
        else:
            t1_found[ext] = 0
            t1_reasons.append(f"Missing or empty required artifact: *{ext}")
    tiers.append(TierResult(tier="T1_Artifact", passed=len(t1_reasons) == 0, reasons=t1_reasons, metrics=t1_found))

    # --- Tier 2: Geometry & Topology Invariant (Bodies == 1 via OCCT + sim lint) ---
    t2_reasons: List[str] = []
    t2_metrics: Dict[str, Any] = {}
    step_files = [p for p in all_files if p.suffix.lower() == ".step" and p.stat().st_size > 0]
    step_info: Optional[Dict[str, Any]] = None
    if step_files:
        try:
            step_info = _inspect_step_occt(step_files[0])
            t2_metrics["occt"] = step_info
            exp_bodies = task["geometry"].get("expected_bodies", 1)
            if step_info["solids_count"] != exp_bodies:
                t2_reasons.append(f"Topology violation: Bodies={step_info['solids_count']} != {exp_bodies}")
            if not step_info["is_valid"]:
                t2_reasons.append("OCCT B-Rep solid invalid (is_valid=False)")
        except Exception as exc:
            t2_reasons.append(f"STEP OCCT inspection failed: {exc}")
    else:
        t2_reasons.append("No .step file available for OCCT topology check")

    # sim lint + static lint
    py_scripts = [p for p in artifact_dir.glob("*.py") if p.name != "theory_check.py"] if artifact_dir.exists() else []
    wbjn_files = list(artifact_dir.glob("*.wbjn")) if artifact_dir.exists() else []
    sim_res = _try_sim_lint(py_scripts[0] if py_scripts else None)
    t2_metrics["sim_lint"] = sim_res
    if sim_res["ran"] and sim_res["exit_code"] != 0:
        t2_reasons.extend(sim_res["issues"] or ["sim lint failed"])

    script_texts = [p.read_text(encoding="utf-8", errors="ignore") for p in py_scripts]
    wbjn_text = wbjn_files[0].read_text(encoding="utf-8", errors="ignore") if wbjn_files else ""
    static_issues = _static_cae_lint(script_texts, wbjn_text)
    t2_metrics["static_lint_issues"] = static_issues
    t2_reasons.extend(static_issues)
    tiers.append(TierResult(tier="T2_Topology_Lint", passed=len(t2_reasons) == 0, reasons=t2_reasons, metrics=t2_metrics))

    # --- Tier 3: Coordinate, Geometry BBox, Mesh & Boundary Condition Consistency ---
    t3_reasons: List[str] = []
    t3_metrics: Dict[str, Any] = {}
    exp_bb = task["geometry"].get("expected_bbox_mm")
    bb_tol = task["geometry"].get("bbox_tol_mm", 1.0)
    if step_info and exp_bb:
        act_bb = step_info["bbox_mm"]
        for axis in ("x", "y", "z"):
            diff = abs(act_bb[axis] - exp_bb[axis])
            if diff > bb_tol:
                t3_reasons.append(f"BBox {axis.upper()} mismatch: actual={act_bb[axis]}mm vs spec={exp_bb[axis]}mm")
        t3_metrics["bbox_actual_mm"] = act_bb
        t3_metrics["bbox_spec_mm"] = exp_bb

    bc_spec = task["boundary_conditions"]
    bc_act = run_meta.get("actual_bc", {})
    if "load_x_mm" in bc_act:
        exp_x = bc_spec["load_point_mm"][0]
        tol_x = bc_spec.get("load_x_tol_mm", 0.5)
        if abs(bc_act["load_x_mm"] - exp_x) > tol_x:
            t3_reasons.append(f"Load X-coord mismatch: actual={bc_act['load_x_mm']}mm vs spec={exp_x}mm")
    if "mesh_element_size_mm" in bc_act:
        exp_m = bc_spec["mesh_element_size_mm"]
        if abs(bc_act["mesh_element_size_mm"] - exp_m) > 0.25:
            t3_reasons.append(f"Mesh size mismatch: actual={bc_act['mesh_element_size_mm']}mm vs spec={exp_m}mm")
    if bc_spec.get("curvature_refinement") and bc_act.get("curvature_refinement") is False:
        t3_reasons.append("Curvature mesh refinement required by spec but disabled")
    if bc_act.get("missing_bc"):
        t3_reasons.append(f"Missing boundary condition: {bc_act['missing_bc']}")
    if bc_act.get("unit_mismatch"):
        t3_reasons.append(f"Unit mismatch detected: {bc_act['unit_mismatch']}")
    tiers.append(TierResult(tier="T3_Coord_BC", passed=len(t3_reasons) == 0, reasons=t3_reasons, metrics=t3_metrics))

    # --- Tier 4: Analytical Oracle vs FEA Cross-Validation (|eps| <= 5%) ---
    t4_reasons: List[str] = []
    t4_metrics: Dict[str, Any] = {
        "oracle_stress_MPa": oracle["primary_stress_MPa"],
        "oracle_deformation_mm": oracle["max_deformation_mm"],
        "fea_stress_MPa": run_meta.get("fea_stress_MPa"),
        "fea_deformation_mm": run_meta.get("fea_deformation_mm"),
    }
    fea_s = run_meta.get("fea_stress_MPa")
    ora_s = oracle["primary_stress_MPa"]
    if fea_s is None:
        t4_reasons.append("FEA stress result missing/uncommitted (cannot cross-validate with oracle)")
    else:
        err_s = abs(fea_s - ora_s) / abs(ora_s) * 100.0
        t4_metrics["stress_err_pct"] = round(err_s, 2)
        if err_s > tol_pct:
            t4_reasons.append(f"Stress error {err_s:.2f}% > {tol_pct:.1f}% (FEA={fea_s:.2f} vs Oracle={ora_s:.2f} MPa)")

    fea_d = run_meta.get("fea_deformation_mm")
    ora_d = oracle["max_deformation_mm"]
    if ora_d is not None and ora_d > 0:
        if fea_d is None:
            t4_reasons.append("FEA deformation result missing")
        else:
            err_d = abs(fea_d - ora_d) / abs(ora_d) * 100.0
            t4_metrics["deform_err_pct"] = round(err_d, 2)
            if err_d > tol_pct:
                t4_reasons.append(f"Deformation error {err_d:.2f}% > {tol_pct:.1f}% (FEA={fea_d:.4f} vs Oracle={ora_d:.4f} mm)")

    tiers.append(TierResult(tier="T4_Oracle_XVal", passed=len(t4_reasons) == 0, reasons=t4_reasons, metrics=t4_metrics))
    return tiers


def evaluate_case(
    case_id: str,
    task: Dict[str, Any],
    oracle: Dict[str, Any],
    artifact_dir: Path,
    run_meta: Dict[str, Any],
    variant: str,
    ground_truth_valid: bool,
    tol_pct: float = 5.0,
) -> EvalOutcome:
    b_pass, b_reason = evaluate_baseline(run_meta)
    tiers = evaluate_4tier(task, oracle, artifact_dir, run_meta, tol_pct=tol_pct)
    p_pass = all(t.passed for t in tiers)
    return EvalOutcome(
        case_id=case_id,
        task_id=task["id"],
        variant=variant,
        ground_truth_valid=ground_truth_valid,
        baseline_pass=b_pass,
        proposed_pass=p_pass,
        baseline_reason=b_reason,
        tiers=tiers,
    )
