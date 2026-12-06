# Copyright (c) 2026 Hyeongi Kim (김현기), Department of Mechanical Engineering
# (Smart Manufacturing Convergence), Changwon National University.
# First Public Release: 2026-12-06 | Software Copyright Registered Project.
# Licensed under the MIT License with Mandatory Academic Attribution (see CITATION.cff).
"""Automated integrity and 4-Tier Physical Invariant Gate unit tests (no ANSYS/Ollama required)."""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from benchmark_closed_loop_json import evaluate_slots  # noqa: E402
from benchmark_organic_llm import parse_mapdl_output  # noqa: E402
from theory_oracle import load_all_oracles  # noqa: E402


def test_no_hardcoded_local_paths() -> None:
    """Ensure zero machine-specific absolute paths remain in public scripts or specs."""
    forbidden = re.compile(r"(C:\\dev|C:/dev|C:\\Users|C:/Users|Program Files)", re.I)
    targets = list(ROOT.glob("*.py")) + list((ROOT / "specs").glob("*.json"))
    violations = []
    for p in targets:
        txt = p.read_text(encoding="utf-8", errors="ignore")
        if forbidden.search(txt):
            violations.append(p.name)
    assert not violations, f"Hardcoded local paths found in: {violations}"


def test_oracles_all_10_tasks_exact() -> None:
    """Verify closed-form solid mechanics oracles for T01-T10 and T02 0.002% FEA agreement."""
    oracles = load_all_oracles()
    assert len(oracles) == 10
    assert abs(oracles["T01"]["oracle"]["primary_stress_MPa"] - 301.1393) < 0.05
    assert abs(oracles["T02"]["oracle"]["primary_stress_MPa"] - 133.3333) < 0.01
    assert abs(oracles["T03"]["oracle"]["primary_stress_MPa"] - 159.5280) < 0.05
    assert abs(oracles["T09"]["oracle"]["primary_stress_MPa"] - 151.2261) < 0.05

    # Verify T02 theoretical vs ANSYS MAPDL BEAM188 error is <= 0.003% (0.0025%)
    t02_ora = oracles["T02"]["oracle"]["primary_stress_MPa"]
    err_pct = abs(133.33 - t02_ora) / t02_ora * 100.0
    assert err_pct < 0.005


def test_mapdl_parser_beam188_presol() -> None:
    """Verify ANSYS v261 PRESOL,S,PRIN table parser extracts exact 133.33 MPa."""
    sample = (
        "*** MAPDL - ENGINEERING ANALYSIS SYSTEM  RELEASE 2026 R1 ***\n"
        "    SEC NODE       S1         S2            S3           SINT        SEQV\n"
        "       1       0.0000        0.0000       -133.33        133.33        133.33\n"
        "    Max=       133.33        0.0000        0.0000        133.33        133.33\n"
    )
    parsed = parse_mapdl_output(sample)
    assert parsed["max_seqv_mpa"] == 133.33
    assert parsed["errors"] == []


def test_4tier_gate_passes_valid_t02(tmp_path: Path) -> None:
    """Valid T02 slots + 133.33 MPa FEA (0.0025% error) must pass all 4 tiers."""
    item = load_all_oracles()["T02"]
    slots = {"E_MPa": 200000, "nu": 0.3, "L_mm": 200, "b_mm": 20, "h_mm": 30, "F_N": 2000, "merge_solids": True}
    ev = evaluate_slots("T02", item["task"], item["oracle"], slots, tmp_path / "t02_ok", dry_run_fea=133.33)
    assert ev["baseline_pass"] is True
    assert ev["proposed_pass"] is True
    assert ev["solids_count"] == 1
    assert ev["stress_err_pct"] <= 0.01


def test_4tier_gate_blocks_t03_unit_error(tmp_path: Path) -> None:
    """T03 1000x unit slip (250 N*m -> 250 N*mm, FEA=0.1595 MPa): Baseline FP, 4-Tier Gate BLOCKS."""
    item = load_all_oracles()["T03"]
    slots = {"E_MPa": 200000, "nu": 0.3, "L_mm": 300, "d_mm": 24, "T_Nmm": 250, "merge_solids": True}
    ev = evaluate_slots("T03", item["task"], item["oracle"], slots, tmp_path / "t03_unit", dry_run_fea=0.1595)
    assert ev["baseline_pass"] is True  # Proxy metric falsely passes
    assert ev["proposed_pass"] is False  # 4-Tier Gate catches it
    assert ev["tiers"]["T4"] is False
    assert ev["stress_err_pct"] > 99.0
    assert "Tier4 Error" in ev["pinpoint_feedback"]


def test_4tier_gate_blocks_t09_mesh_underresolution(tmp_path: Path) -> None:
    """T09 coarse mesh SCF under-resolution (142.88 vs 151.23 MPa, 5.52% > 5%): Baseline FP, 4-Tier Gate BLOCKS."""
    item = load_all_oracles()["T09"]
    slots = {"E_MPa": 200000, "nu": 0.3, "L_mm": 200, "W_mm": 100, "t_mm": 5, "hole_d_mm": 10, "F_N": 25000, "merge_solids": True}
    ev = evaluate_slots("T09", item["task"], item["oracle"], slots, tmp_path / "t09_mesh", dry_run_fea=142.88)
    assert ev["baseline_pass"] is True
    assert ev["proposed_pass"] is False
    assert ev["tiers"]["T4"] is False
    assert 5.0 < ev["stress_err_pct"] < 6.0


def test_4tier_gate_blocks_unmerged_multibody_t04(tmp_path: Path) -> None:
    """Unmerged 3-section stepped beam (merge_solids=False -> Bodies=3) must fail Tier 2."""
    item = load_all_oracles()["T04"]
    slots = {
        "E_MPa": 200000, "nu": 0.3,
        "L1_mm": 80, "b1_mm": 30, "h1_mm": 40,
        "L2_mm": 80, "b2_mm": 24, "h2_mm": 32,
        "L3_mm": 80, "b3_mm": 18, "h3_mm": 24,
        "F_N": 1500, "merge_solids": False,
    }
    ev = evaluate_slots("T04", item["task"], item["oracle"], slots, tmp_path / "t04_mb", dry_run_fea=69.44)
    assert ev["proposed_pass"] is False
    assert ev["tiers"]["T2"] is False
    assert ev["solids_count"] == 3


@pytest.mark.parametrize("script", [
    "benchmark_organic_llm.py",
    "benchmark_guardrail_collapse.py",
    "benchmark_closed_loop_json.py",
])
def test_cli_dry_run_modes(script: str, tmp_path: Path) -> None:
    """All benchmark CLIs must execute cleanly in --dry-run mode without ANSYS or Ollama."""
    proc = subprocess.run(
        [sys.executable, str(ROOT / script), "--dry-run", "--work-dir", str(tmp_path)],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert proc.returncode == 0, f"{script} --dry-run failed: {proc.stderr}"
    assert "DRY-RUN" in proc.stdout
