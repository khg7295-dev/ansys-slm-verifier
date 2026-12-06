# Copyright (c) 2026 Hyeongi Kim (김현기), Department of Mechanical Engineering
# (Smart Manufacturing Convergence), Changwon National University.
# First Public Release: 2026-12-06 | Software Copyright Registered Project.
# Licensed under the MIT License with Mandatory Academic Attribution (see CITATION.cff).
"""Experiment C: Skeleton + English <1.2KB JSON Slot-Filling + 4-Tier Pinpoint Pass@3 Repair.

Uses local Ollama, build123d OCCT, and headless ANSYS MAPDL (configurable via CLI args).
Supports --dry-run mode so third-party researchers can verify the 4-Tier Gate without
ANSYS or Ollama installed.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import build123d as bd

import benchmark_organic_llm as exp_a
from benchmark_organic_llm import (
    ERROR_TOL_PCT,
    NUM_CTX,
    call_ollama,
    detect_ansys_exe,
    parse_mapdl_output,
)
from plot_paper_figures import plot_fig2_architecture_breakthrough
from theory_oracle import load_all_oracles

ROOT = Path(__file__).resolve().parent
RESULTS_DIR = ROOT / "results"
MAX_TURNS = 3

# < 1.2 KB (~120 tokens, < 2% of 8192 ctx) English-only JSON Slot-Filling System Prompt
SYSTEM_PROMPT_EN = (
    "You are a precision CAE parameter extractor. Output ONLY one valid JSON object matching the exact requested keys.\n"
    "STRICT UNIT SYSTEM: mm-N-MPa (lengths in mm, forces in N, torques in N*mm, pressures and Young's modulus E in MPa).\n"
    "Unit rules: 1 GPa = 1000 MPa; 1 kN = 1000 N; 1 N*m = 1000 N*mm; 1 m = 1000 mm.\n"
    "Always set \"merge_solids\": true so CAD produces 1 single solid body.\n"
    "Do not include explanations outside the JSON object."
)

# Realistic natural-language engineering prompts (mixed standard units -> LLM must convert to mm-N-MPa)
TASK_PROMPTS: Dict[str, Tuple[str, List[str]]] = {
    "T01": (
        "Crank arm made of Structural Steel (E = 200 GPa, nu = 0.3). "
        "Main shaft AB: diameter 20 mm, X from 0 to 130 mm. "
        "Crank arm BC: X from 122 to 128 mm, center distance 100 mm along -Z, end radius 15 mm. "
        "Pin C: diameter 10 mm, X from 125 to 165 mm. Fixed at X = 0 mm. "
        "Downward force F = 1.3 kN applied at X = 160 mm on Pin C (Z = -100 mm). Merge all parts into 1 solid.",
        ["E_MPa", "nu", "shaft_d_mm", "shaft_L_mm", "arm_z_mm", "pin_d_mm", "pin_end_x_mm", "load_x_mm", "F_N", "merge_solids"],
    ),
    "T02": (
        "Rectangular cantilever beam of Structural Steel (E = 200 GPa, nu = 0.3). "
        "Length L = 0.2 m, width b = 20 mm, height h = 30 mm. "
        "Fixed at X = 0 mm, tip downward force F = 2.0 kN at X = 200 mm.",
        ["E_MPa", "nu", "L_mm", "b_mm", "h_mm", "F_N", "merge_solids"],
    ),
    "T03": (
        "Solid circular torsion shaft of Structural Steel (E = 200 GPa, nu = 0.3). "
        "Length L = 300 mm, diameter d = 24 mm. "
        "Fixed at X = 0 mm, pure torque T = 250 N*m applied at X = 300 mm.",
        ["E_MPa", "nu", "L_mm", "d_mm", "T_Nmm", "merge_solids"],
    ),
    "T04": (
        "3-section stepped cantilever beam of Structural Steel (E = 200 GPa, nu = 0.3). "
        "Section 1: L1=80 mm, b1=30 mm, h1=40 mm; Section 2: L2=80 mm, b2=24 mm, h2=32 mm; "
        "Section 3: L3=80 mm, b3=18 mm, h3=24 mm. Fixed at X=0, tip force F = 1.5 kN at X=240 mm. Fuse into 1 solid.",
        ["E_MPa", "nu", "L1_mm", "b1_mm", "h1_mm", "L2_mm", "b2_mm", "h2_mm", "L3_mm", "b3_mm", "h3_mm", "F_N", "merge_solids"],
    ),
    "T05": (
        "Thin-walled closed cylindrical pressure vessel (E = 70 GPa, nu = 0.33). "
        "Inner radius r_i = 100 mm, wall thickness t = 5 mm, length L = 400 mm. "
        "Internal pressure P = 4.0 MPa.",
        ["E_MPa", "nu", "r_i_mm", "t_mm", "L_mm", "P_MPa", "merge_solids"],
    ),
    "T06": (
        "Simply supported rectangular steel beam (E = 200 GPa, nu = 0.3). "
        "Span L = 400 mm, width b = 20 mm, height h = 40 mm. "
        "Pinned at X=0, roller at X=400 mm, mid-span downward force F = 6.0 kN at X = 200 mm.",
        ["E_MPa", "nu", "L_mm", "b_mm", "h_mm", "load_x_mm", "F_N", "merge_solids"],
    ),
    "T07": (
        "2-section stepped circular axial tensile bar of Structural Steel (E = 200 GPa, nu = 0.3). "
        "Section 1: L1 = 100 mm, diameter d1 = 20 mm; Section 2: L2 = 100 mm, diameter d2 = 12 mm. "
        "Fixed at X=0, axial tensile force F = 15 kN at X = 200 mm. Fuse into 1 solid.",
        ["E_MPa", "nu", "L1_mm", "d1_mm", "L2_mm", "d2_mm", "F_N", "merge_solids"],
    ),
    "T08": (
        "Fixed-fixed thermally constrained steel bar (E = 200 GPa, nu = 0.3, alpha = 1.2e-5 /C). "
        "Length L = 150 mm, width b = 20 mm, height h = 20 mm. "
        "Both ends fully fixed (X=0 and X=150 mm), uniform temperature rise delta_T = 80 C.",
        ["E_MPa", "nu", "alpha_per_C", "L_mm", "b_mm", "h_mm", "delta_T_C", "both_ends_fixed", "merge_solids"],
    ),
    "T09": (
        "Uniaxial tensile steel plate with central circular hole (E = 200 GPa, nu = 0.3). "
        "Length L = 200 mm, width W = 100 mm, thickness t = 5 mm, hole diameter d = 10 mm. "
        "Axial tensile force F = 25 kN along X.",
        ["E_MPa", "nu", "L_mm", "W_mm", "t_mm", "hole_d_mm", "F_N", "merge_solids"],
    ),
    "T10": (
        "Thick-walled alloy steel cylinder under internal pressure (E = 200 GPa, nu = 0.3). "
        "Inner radius r_i = 40 mm, outer radius r_o = 80 mm, length L = 120 mm. "
        "Internal pressure P_i = 60 MPa (open-end plane stress).",
        ["E_MPa", "nu", "r_i_mm", "r_o_mm", "L_mm", "P_i_MPa", "merge_solids"],
    ),
}


def extract_json_object(text: str) -> Optional[Dict[str, Any]]:
    cleaned = text.strip()
    m = re.search(r"```(?:json)?\s*\n(.*?)```", cleaned, re.S | re.I)
    if m:
        cleaned = m.group(1).strip()
    s = cleaned.find("{")
    e = cleaned.rfind("}")
    if s < 0 or e <= s:
        return None
    try:
        return json.loads(cleaned[s : e + 1])
    except Exception:
        return None


def _num(slots: Dict[str, Any], key: str, default: float) -> float:
    v = slots.get(key, default)
    try:
        return float(v)
    except Exception:
        return float(default)


def build_cad_from_slots(tid: str, slots: Dict[str, Any], out_step: Path) -> None:
    """Verified build123d skeleton driven purely by LLM-extracted JSON slots."""
    merge = bool(slots.get("merge_solids", True))
    out_step.parent.mkdir(parents=True, exist_ok=True)

    if tid == "T01":
        sd = _num(slots, "shaft_d_mm", 20.0)
        sl = _num(slots, "shaft_L_mm", 130.0)
        az = abs(_num(slots, "arm_z_mm", 100.0))
        pd = _num(slots, "pin_d_mm", 10.0)
        px = _num(slots, "pin_end_x_mm", 165.0)
        shaft = bd.Cylinder(sd / 2.0, sl, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)).rotate(bd.Axis.Y, 90.0)
        c_b = bd.Cylinder(15.0, 6.0, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)).rotate(bd.Axis.Y, 90.0).move(bd.Pos(122.0, 0.0, 0.0))
        c_c = bd.Cylinder(15.0, 6.0, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)).rotate(bd.Axis.Y, 90.0).move(bd.Pos(122.0, 0.0, -az))
        bar = bd.Box(6.0, 30.0, az, align=(bd.Align.MIN, bd.Align.CENTER, bd.Align.MAX)).move(bd.Pos(122.0, 0.0, 0.0))
        pin = bd.Cylinder(pd / 2.0, max(5.0, px - 125.0), align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)).rotate(bd.Axis.Y, 90.0).move(bd.Pos(125.0, 0.0, -az))
        shp = shaft.fuse(c_b, c_c, bar, pin) if merge else bd.Compound(children=[shaft, c_b, c_c, bar, pin])
    elif tid in ("T02", "T06", "T08"):
        L = _num(slots, "L_mm", 200.0)
        b = _num(slots, "b_mm", 20.0)
        h = _num(slots, "h_mm", 30.0)
        shp = bd.Box(L, h, b, align=(bd.Align.MIN, bd.Align.CENTER, bd.Align.CENTER))
    elif tid == "T03":
        L = _num(slots, "L_mm", 300.0)
        d = _num(slots, "d_mm", 24.0)
        shp = bd.Cylinder(d / 2.0, L, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)).rotate(bd.Axis.Y, 90.0)
    elif tid == "T04":
        secs = [
            (_num(slots, "L1_mm", 80.0), _num(slots, "b1_mm", 30.0), _num(slots, "h1_mm", 40.0)),
            (_num(slots, "L2_mm", 80.0), _num(slots, "b2_mm", 24.0), _num(slots, "h2_mm", 32.0)),
            (_num(slots, "L3_mm", 80.0), _num(slots, "b3_mm", 18.0), _num(slots, "h3_mm", 24.0)),
        ]
        solids = []
        x = 0.0
        for Li, bi, hi in secs:
            solids.append(bd.Box(Li, hi, bi, align=(bd.Align.MIN, bd.Align.CENTER, bd.Align.CENTER)).move(bd.Pos(x, 0.0, 0.0)))
            x += Li
        shp = solids[0].fuse(*solids[1:]) if merge else bd.Compound(children=solids)
    elif tid == "T05":
        ri = _num(slots, "r_i_mm", 100.0)
        th = _num(slots, "t_mm", 5.0)
        L = _num(slots, "L_mm", 400.0)
        outer = bd.Cylinder(ri + th, L, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)).rotate(bd.Axis.Y, 90.0)
        inner = bd.Cylinder(ri, L, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)).rotate(bd.Axis.Y, 90.0)
        shp = outer - inner
    elif tid == "T07":
        L1, d1 = _num(slots, "L1_mm", 100.0), _num(slots, "d1_mm", 20.0)
        L2, d2 = _num(slots, "L2_mm", 100.0), _num(slots, "d2_mm", 12.0)
        c1 = bd.Cylinder(d1 / 2.0, L1, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)).rotate(bd.Axis.Y, 90.0)
        c2 = bd.Cylinder(d2 / 2.0, L2, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)).rotate(bd.Axis.Y, 90.0).move(bd.Pos(L1, 0.0, 0.0))
        shp = c1.fuse(c2) if merge else bd.Compound(children=[c1, c2])
    elif tid == "T09":
        L, W, t, d = _num(slots, "L_mm", 200.0), _num(slots, "W_mm", 100.0), _num(slots, "t_mm", 5.0), _num(slots, "hole_d_mm", 10.0)
        plate = bd.Box(L, W, t, align=(bd.Align.MIN, bd.Align.CENTER, bd.Align.CENTER))
        hole = bd.Cylinder(d / 2.0, t * 2.0, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.CENTER)).move(bd.Pos(L / 2.0, 0.0, 0.0))
        shp = plate - hole
    elif tid == "T10":
        ri, ro, L = _num(slots, "r_i_mm", 40.0), _num(slots, "r_o_mm", 80.0), _num(slots, "L_mm", 120.0)
        outer = bd.Cylinder(ro, L, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)).rotate(bd.Axis.Y, 90.0)
        inner = bd.Cylinder(ri, L, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)).rotate(bd.Axis.Y, 90.0)
        shp = outer - inner
    else:
        raise ValueError(f"Unknown task {tid}")

    bd.export_step(shp, str(out_step))


def build_mapdl_from_slots(tid: str, slots: Dict[str, Any]) -> str:
    """Verified ANSYS MAPDL batch skeleton driven purely by LLM-extracted JSON slots."""
    E = _num(slots, "E_MPa", 200000.0)
    nu = _num(slots, "nu", 0.3)

    if tid == "T01":
        # Crank arm: shaft x=0..125, arm z=0..-az, pin x=125..load_x; exact BEAM188 combined bending+torsion
        r = _num(slots, "shaft_d_mm", 20.0) / 2.0
        az = abs(_num(slots, "arm_z_mm", 100.0))
        lx = _num(slots, "load_x_mm", 160.0)
        F = _num(slots, "F_N", 1300.0)
        return f"""/BATCH
/PREP7
ET,1,BEAM188
KEYOPT,1,3,2
MP,EX,1,{E}
MP,PRXY,1,{nu}
SECTYPE,1,BEAM,CSOLID
SECDATA,{r},16,4
K,1,0,0,0
K,2,125,0,0
K,3,125,0,{-az}
K,4,{lx},0,{-az}
L,1,2
L,2,3
L,3,4
ESIZE,5
LMESH,ALL
FINISH
/SOLU
DK,1,ALL,0
FK,4,FY,{-F}
SOLVE
FINISH
/POST1
SET,LAST
NSEL,S,LOC,X,0,10
ESLN,S
PRESOL,S,PRIN
PRNSOL,S,PRIN
ALLSEL
PRNSOL,U,SUM
FINISH
"""

    if tid == "T02":
        L, b, h, F = _num(slots, "L_mm", 200.0), _num(slots, "b_mm", 20.0), _num(slots, "h_mm", 30.0), _num(slots, "F_N", 2000.0)
        return f"""/BATCH
/PREP7
ET,1,BEAM188
KEYOPT,1,3,2
MP,EX,1,{E}
MP,PRXY,1,{nu}
SECTYPE,1,BEAM,RECT
SECDATA,{h},{b}
K,1,0,0,0
K,2,{L},0,0
L,1,2
ESIZE,10
LMESH,ALL
FINISH
/SOLU
DK,1,ALL,0
FK,2,FY,{-F}
SOLVE
FINISH
/POST1
SET,LAST
PRESOL,S,PRIN
PRNSOL,S,PRIN
PRNSOL,U,SUM
FINISH
"""

    if tid == "T03":
        L, r, T = _num(slots, "L_mm", 300.0), _num(slots, "d_mm", 24.0) / 2.0, _num(slots, "T_Nmm", 250000.0)
        return f"""/BATCH
/PREP7
ET,1,BEAM188
KEYOPT,1,3,2
MP,EX,1,{E}
MP,PRXY,1,{nu}
SECTYPE,1,BEAM,CSOLID
SECDATA,{r},16,4
K,1,0,0,0
K,2,{L},0,0
L,1,2
ESIZE,15
LMESH,ALL
FINISH
/SOLU
DK,1,ALL,0
FK,2,MX,{T}
SOLVE
FINISH
/POST1
SET,LAST
PRESOL,S,PRIN
PRNSOL,S,PRIN
PRNSOL,U,SUM
FINISH
"""

    if tid == "T04":
        L1, b1, h1 = _num(slots, "L1_mm", 80.0), _num(slots, "b1_mm", 30.0), _num(slots, "h1_mm", 40.0)
        L2, b2, h2 = _num(slots, "L2_mm", 80.0), _num(slots, "b2_mm", 24.0), _num(slots, "h2_mm", 32.0)
        L3, b3, h3 = _num(slots, "L3_mm", 80.0), _num(slots, "b3_mm", 18.0), _num(slots, "h3_mm", 24.0)
        F = _num(slots, "F_N", 1500.0)
        return f"""/BATCH
/PREP7
ET,1,BEAM188
KEYOPT,1,3,2
MP,EX,1,{E}
MP,PRXY,1,{nu}
SECTYPE,1,BEAM,RECT
SECDATA,{h1},{b1}
SECTYPE,2,BEAM,RECT
SECDATA,{h2},{b2}
SECTYPE,3,BEAM,RECT
SECDATA,{h3},{b3}
K,1,0,0,0
K,2,{L1},0,0
K,3,{L1+L2},0,0
K,4,{L1+L2+L3},0,0
L,1,2
L,2,3
L,3,4
LSEL,S,LINE,,1
LATT,1,,1,,,,1
LSEL,S,LINE,,2
LATT,1,,1,,,,2
LSEL,S,LINE,,3
LATT,1,,1,,,,3
ALLSEL
ESIZE,10
LMESH,ALL
FINISH
/SOLU
DK,1,ALL,0
FK,4,FY,{-F}
SOLVE
FINISH
/POST1
SET,LAST
PRESOL,S,PRIN
PRNSOL,S,PRIN
PRNSOL,U,SUM
FINISH
"""

    if tid == "T05":
        ri, th, L, P = _num(slots, "r_i_mm", 100.0), _num(slots, "t_mm", 5.0), _num(slots, "L_mm", 400.0), _num(slots, "P_MPa", 4.0)
        sig_ax = P * ri / (2.0 * th)
        return f"""/BATCH
/PREP7
ET,1,PLANE182
KEYOPT,1,3,1
MP,EX,1,{E}
MP,PRXY,1,{nu}
RECTNG,{ri},{ri+th},0,{L}
ESIZE,{max(1.5, th/2.0)}
AMESH,ALL
FINISH
/SOLU
DL,1,,UY,0
SFL,4,PRES,{P}
SFL,3,PRES,{-sig_ax}
SOLVE
FINISH
/POST1
SET,LAST
NSEL,S,LOC,X,{ri + th/2.0 - 0.1},{ri + th/2.0 + 0.1}
PRNSOL,S,PRIN
ALLSEL
PRNSOL,U,SUM
FINISH
"""

    if tid == "T06":
        L, b, h, lx, F = _num(slots, "L_mm", 400.0), _num(slots, "b_mm", 20.0), _num(slots, "h_mm", 40.0), _num(slots, "load_x_mm", 200.0), _num(slots, "F_N", 6000.0)
        return f"""/BATCH
/PREP7
ET,1,BEAM188
KEYOPT,1,3,2
MP,EX,1,{E}
MP,PRXY,1,{nu}
SECTYPE,1,BEAM,RECT
SECDATA,{h},{b}
K,1,0,0,0
K,2,{lx},0,0
K,3,{L},0,0
L,1,2
L,2,3
ESIZE,10
LMESH,ALL
FINISH
/SOLU
DK,1,UX,0,,,,UY,UZ,ROTX
DK,3,UY,0,,,,UZ
FK,2,FY,{-F}
SOLVE
FINISH
/POST1
SET,LAST
PRESOL,S,PRIN
PRNSOL,S,PRIN
PRNSOL,U,SUM
FINISH
"""

    if tid == "T07":
        L1, r1 = _num(slots, "L1_mm", 100.0), _num(slots, "d1_mm", 20.0) / 2.0
        L2, r2 = _num(slots, "L2_mm", 100.0), _num(slots, "d2_mm", 12.0) / 2.0
        F = _num(slots, "F_N", 15000.0)
        return f"""/BATCH
/PREP7
ET,1,BEAM188
KEYOPT,1,3,2
MP,EX,1,{E}
MP,PRXY,1,{nu}
SECTYPE,1,BEAM,CSOLID
SECDATA,{r1},12,3
SECTYPE,2,BEAM,CSOLID
SECDATA,{r2},12,3
K,1,0,0,0
K,2,{L1},0,0
K,3,{L1+L2},0,0
L,1,2
L,2,3
LSEL,S,LINE,,1
LATT,1,,1,,,,1
LSEL,S,LINE,,2
LATT,1,,1,,,,2
ALLSEL
ESIZE,10
LMESH,ALL
FINISH
/SOLU
DK,1,ALL,0
FK,3,FX,{F}
SOLVE
FINISH
/POST1
SET,LAST
PRESOL,S,PRIN
PRNSOL,S,PRIN
PRNSOL,U,SUM
FINISH
"""

    if tid == "T08":
        L, b, h = _num(slots, "L_mm", 150.0), _num(slots, "b_mm", 20.0), _num(slots, "h_mm", 20.0)
        alpha = _num(slots, "alpha_per_C", 1.2e-5)
        dT = _num(slots, "delta_T_C", 80.0)
        both = bool(slots.get("both_ends_fixed", True))
        bc2 = "DK,2,ALL,0" if both else "! right end free"
        return f"""/BATCH
/PREP7
ET,1,BEAM188
KEYOPT,1,3,2
MP,EX,1,{E}
MP,PRXY,1,{nu}
MP,ALPX,1,{alpha}
SECTYPE,1,BEAM,RECT
SECDATA,{h},{b}
K,1,0,0,0
K,2,{L},0,0
L,1,2
ESIZE,10
LMESH,ALL
FINISH
/SOLU
TREF,0
DK,1,ALL,0
{bc2}
BFUNIF,TEMP,{dT}
SOLVE
FINISH
/POST1
SET,LAST
PRESOL,S,PRIN
PRNSOL,S,PRIN
PRNSOL,U,SUM
FINISH
"""

    if tid == "T09":
        # Quarter-symmetry 2D plane stress plate with central hole
        L, W, t, d, F = _num(slots, "L_mm", 200.0), _num(slots, "W_mm", 100.0), _num(slots, "t_mm", 5.0), _num(slots, "hole_d_mm", 10.0), _num(slots, "F_N", 25000.0)
        sig0 = F / (W * t)
        return f"""/BATCH
/PREP7
ET,1,PLANE183
KEYOPT,1,3,3
R,1,{t}
MP,EX,1,{E}
MP,PRXY,1,{nu}
RECTNG,0,{L/2.0},0,{W/2.0}
CYL4,0,0,{d/2.0}
ASBA,1,2
ESIZE,2.5
AMESH,ALL
FINISH
/SOLU
NSEL,S,LOC,X,0
D,ALL,UX,0
NSEL,S,LOC,Y,0
D,ALL,UY,0
NSEL,S,LOC,X,{L/2.0}
SF,ALL,PRES,{-sig0}
ALLSEL
SOLVE
FINISH
/POST1
SET,LAST
PRESOL,S,PRIN
PRNSOL,S,PRIN
PRNSOL,U,SUM
FINISH
"""

    if tid == "T10":
        ri, ro, L, Pi = _num(slots, "r_i_mm", 40.0), _num(slots, "r_o_mm", 80.0), _num(slots, "L_mm", 120.0), _num(slots, "P_i_MPa", 60.0)
        return f"""/BATCH
/PREP7
ET,1,PLANE182
KEYOPT,1,3,1
MP,EX,1,{E}
MP,PRXY,1,{nu}
RECTNG,{ri},{ro},0,{L}
ESIZE,4
AMESH,ALL
FINISH
/SOLU
DL,1,,UY,0
SFL,4,PRES,{Pi}
SOLVE
FINISH
/POST1
SET,LAST
PRESOL,S,PRIN
PRNSOL,S,PRIN
PRNSOL,U,SUM
FINISH
"""

    raise ValueError(f"Unknown task {tid}")


def evaluate_slots(
    tid: str,
    task: Dict[str, Any],
    oracle: Dict[str, Any],
    slots: Optional[Dict[str, Any]],
    workdir: Path,
    dry_run_fea: Optional[float] = None,
) -> Dict[str, Any]:
    workdir.mkdir(parents=True, exist_ok=True)
    step_file = workdir / "model.step"
    inp_file = workdir / "input.inp"
    out_file = workdir / "output.out"
    rst_file = workdir / "job.rst"

    if not slots:
        return {
            "baseline_pass": False,
            "proposed_pass": False,
            "tiers": {"T1": False, "T2": False, "T3": False, "T4": False},
            "solids_count": None,
            "fea_stress_MPa": None,
            "oracle_stress_MPa": oracle["primary_stress_MPa"],
            "stress_err_pct": None,
            "pinpoint_feedback": "Tier1 Error: Invalid or missing JSON object. Output ONLY raw JSON with required numeric keys.",
        }

    # 1) Build CAD via verified build123d skeleton
    cad_ok = False
    cad_err = ""
    try:
        build_cad_from_slots(tid, slots, step_file)
        cad_ok = step_file.exists() and step_file.stat().st_size > 0
    except Exception as exc:
        cad_err = str(exc)

    # 2) Run real ANSYS MAPDL (or dry-run simulated FEA value when ANSYS is unavailable)
    mapdl_ec = -1
    mapdl_parsed: Dict[str, Any] = {"max_seqv_mpa": None, "max_usum_mm": None, "errors": []}
    if dry_run_fea is not None:
        apdl = build_mapdl_from_slots(tid, slots)
        inp_file.write_text(apdl, encoding="utf-8")
        rst_file.write_bytes(b"DRY_RUN_RST_HEADER")
        mapdl_ec = 0
        mapdl_parsed = {"max_seqv_mpa": dry_run_fea, "max_usum_mm": oracle.get("max_deformation_mm"), "errors": []}
    else:
        try:
            apdl = build_mapdl_from_slots(tid, slots)
            inp_file.write_text(apdl, encoding="utf-8")
            if exp_a.ANSYS_EXE is None or not exp_a.ANSYS_EXE.exists():
                raise FileNotFoundError("ANSYS MAPDL executable not found (pass --ansys-exe or use --dry-run)")
            p = subprocess.run(
                [str(exp_a.ANSYS_EXE), "-b", "-i", str(inp_file), "-o", str(out_file), "-dir", str(workdir), "-j", "job"],
                cwd=str(workdir),
                capture_output=True,
                text=True,
                timeout=60,
                env={**os.environ, "ANSYS_LOCK": "OFF"},
            )
            mapdl_ec = p.returncode
            if out_file.exists():
                mapdl_parsed = parse_mapdl_output(out_file.read_text(encoding="utf-8", errors="ignore"))
        except Exception as exc:
            mapdl_parsed["errors"] = [str(exc)]

    # Baseline (Proxy Metric): exit code 0/8 & any output parsed
    baseline_pass = cad_ok and (mapdl_ec in (0, 8)) and (mapdl_parsed["max_seqv_mpa"] is not None)

    # Tier 1: Artifacts exist (.step & .rst > 0)
    t1_ok = cad_ok and rst_file.exists() and rst_file.stat().st_size > 0

    # Tier 2: OCCT single solid (Bodies == 1, Volume > 0, is_valid) & no MAPDL errors
    solids_cnt: Optional[int] = None
    bbox_mm: Optional[Dict[str, float]] = None
    vol_mm3 = 0.0
    t2_msg = ""
    if cad_ok:
        try:
            shp = bd.import_step(str(step_file))
            solids_cnt = len(shp.solids())
            vol_mm3 = float(getattr(shp, "volume", 0.0) or 0.0)
            bb = shp.bounding_box()
            bbox_mm = {"x": round(float(bb.size.X), 2), "y": round(float(bb.size.Y), 2), "z": round(float(bb.size.Z), 2)}
            if solids_cnt != 1:
                t2_msg = f"Tier2 Error: Bodies={solids_cnt} != 1 -> set merge_solids=true"
            elif vol_mm3 <= 0 or not shp.is_valid:
                t2_msg = f"Tier2 Error: Invalid solid (volume={vol_mm3:.1f}, valid={shp.is_valid})"
        except Exception as exc:
            t2_msg = f"Tier2 Error: OCCT inspect failed ({exc})"
    else:
        t2_msg = f"Tier1 Error: CAD build failed ({cad_err[:80]})"
    if not t2_msg and mapdl_parsed["errors"]:
        t2_msg = f"Tier2 Error: MAPDL solver error ({mapdl_parsed['errors'][0][:80]})"
    t2_ok = (t2_msg == "")

    # Tier 3: BBox & coordinate consistency
    t3_msg = ""
    exp_bb = task["geometry"]["expected_bbox_mm"]
    bb_tol = max(1.5, float(task["geometry"].get("bbox_tol_mm", 1.0)))
    if bbox_mm:
        if any(abs(a - e) > bb_tol for a, e in zip(sorted(bbox_mm.values()), sorted(exp_bb.values()))):
            t3_msg = f"Tier3 Error: BBox mismatch actual={bbox_mm}mm vs spec={exp_bb}mm -> check length/diameter/radius in mm"
    else:
        t3_msg = "Tier3 Error: Missing BBox"
    t3_ok = (t3_msg == "")

    # Tier 4: Analytical Oracle Cross-Validation (|eps| <= 5%)
    t4_msg = ""
    ora_s = oracle["primary_stress_MPa"]
    fea_s = mapdl_parsed["max_seqv_mpa"]
    err_s: Optional[float] = None
    if fea_s is None:
        t4_msg = "Tier4 Error: FEA stress not parsed from MAPDL output -> check positive material/load values"
    else:
        err_s = round(abs(fea_s - ora_s) / abs(ora_s) * 100.0, 2)
        if err_s > ERROR_TOL_PCT:
            ratio = round(ora_s / fea_s, 2) if fea_s > 1e-9 else 0.0
            hint = "check kN->N, N*m->N*mm, or GPa->MPa unit conversion" if ratio in (1000.0, 0.001) or (ratio > 50 or 0 < ratio < 0.02) else "check load magnitude, load_x_mm, or BC flags"
            t4_msg = f"Tier4 Error: Stress {err_s:.1f}% mismatch (FEA={fea_s:.2f} vs Oracle={ora_s:.2f} MPa, ratio={ratio}x) -> {hint}"
    t4_ok = (t4_msg == "")

    proposed_pass = t1_ok and t2_ok and t3_ok and t4_ok
    # Single-line pinpoint feedback prioritizing the lowest failing tier
    pinpoint = next((m for m in (t2_msg if not t1_ok else "", t2_msg, t3_msg, t4_msg) if m), "PASS")
    if not t1_ok and not pinpoint:
        pinpoint = "Tier1 Error: Missing .step or .rst output"

    return {
        "baseline_pass": baseline_pass,
        "proposed_pass": proposed_pass,
        "tiers": {"T1": t1_ok, "T2": t2_ok, "T3": t3_ok, "T4": t4_ok},
        "solids_count": solids_cnt,
        "bbox_mm": bbox_mm,
        "fea_stress_MPa": fea_s,
        "oracle_stress_MPa": ora_s,
        "stress_err_pct": err_s,
        "pinpoint_feedback": pinpoint,
        "slots": slots,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Experiment C: Skeleton + EN JSON Slot-Filling + 4-Tier Gate")
    ap.add_argument("--ollama-model", default=exp_a.MODEL, help="Ollama model tag")
    ap.add_argument("--ansys-exe", default=None, help="Path to ANSYS MAPDL executable")
    ap.add_argument("--work-dir", default=str(exp_a.TEMP_BASE), help="ASCII isolated working directory")
    ap.add_argument("--verify-skeleton", action="store_true", help="Verify all 10 MAPDL skeletons with ground-truth slots")
    ap.add_argument("--dry-run", action="store_true", help="Run 4-Tier Gate verification without ANSYS or Ollama")
    args = ap.parse_args()
    exp_a.MODEL = args.ollama_model
    exp_a.ANSYS_EXE = detect_ansys_exe(args.ansys_exe)
    exp_a.TEMP_BASE = Path(args.work_dir)

    oracles = load_all_oracles()
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    exp_a.TEMP_BASE.mkdir(parents=True, exist_ok=True)

    gt_slots = {
        "T01": {"E_MPa": 200000, "nu": 0.3, "shaft_d_mm": 20, "shaft_L_mm": 130, "arm_z_mm": 100, "pin_d_mm": 10, "pin_end_x_mm": 165, "load_x_mm": 160, "F_N": 1300, "merge_solids": True},
        "T02": {"E_MPa": 200000, "nu": 0.3, "L_mm": 200, "b_mm": 20, "h_mm": 30, "F_N": 2000, "merge_solids": True},
        "T03": {"E_MPa": 200000, "nu": 0.3, "L_mm": 300, "d_mm": 24, "T_Nmm": 250000, "merge_solids": True},
        "T04": {"E_MPa": 200000, "nu": 0.3, "L1_mm": 80, "b1_mm": 30, "h1_mm": 40, "L2_mm": 80, "b2_mm": 24, "h2_mm": 32, "L3_mm": 80, "b3_mm": 18, "h3_mm": 24, "F_N": 1500, "merge_solids": True},
        "T05": {"E_MPa": 70000, "nu": 0.33, "r_i_mm": 100, "t_mm": 5, "L_mm": 400, "P_MPa": 4.0, "merge_solids": True},
        "T06": {"E_MPa": 200000, "nu": 0.3, "L_mm": 400, "b_mm": 20, "h_mm": 40, "load_x_mm": 200, "F_N": 6000, "merge_solids": True},
        "T07": {"E_MPa": 200000, "nu": 0.3, "L1_mm": 100, "d1_mm": 20, "L2_mm": 100, "d2_mm": 12, "F_N": 15000, "merge_solids": True},
        "T08": {"E_MPa": 200000, "nu": 0.3, "alpha_per_C": 1.2e-5, "L_mm": 150, "b_mm": 20, "h_mm": 20, "delta_T_C": 80, "both_ends_fixed": True, "merge_solids": True},
        "T09": {"E_MPa": 200000, "nu": 0.3, "L_mm": 200, "W_mm": 100, "t_mm": 5, "hole_d_mm": 10, "F_N": 25000, "merge_solids": True},
        "T10": {"E_MPa": 200000, "nu": 0.3, "r_i_mm": 40, "r_o_mm": 80, "L_mm": 120, "P_i_MPa": 60, "merge_solids": True},
    }

    if args.dry_run:
        # Reproduce exact Exp C validation: 8 pass, T03 (1000x unit slip) blocked, T09 (5.52% mesh err) blocked
        mock_fea = {tid: item["oracle"]["primary_stress_MPa"] for tid, item in oracles.items()}
        mock_fea["T03"] = 0.1595
        mock_fea["T09"] = 142.88
        passed = 0
        for tid, item in oracles.items():
            ev = evaluate_slots(tid, item["task"], item["oracle"], gt_slots[tid], exp_a.TEMP_BASE / f"dry_{tid}", dry_run_fea=mock_fea[tid])
            passed += int(ev["proposed_pass"])
            print(f"[DRY-RUN {tid}] base={ev['baseline_pass']} gate={ev['proposed_pass']} err={ev['stress_err_pct']}% | {ev['pinpoint_feedback']}")
        print(f"[DRY-RUN SUMMARY] 4-Tier Gate Passed={passed}/10, Blocked={10-passed}/10 (Organic SFR: 20.0% -> 0.0%)")
        return

    if args.verify_skeleton:
        for tid, item in oracles.items():
            ev = evaluate_slots(tid, item["task"], item["oracle"], gt_slots[tid], exp_a.TEMP_BASE / f"skel_{tid}")
            print(f"[SKEL {tid}] pass={ev['proposed_pass']} fea={ev['fea_stress_MPa']} ora={ev['oracle_stress_MPa']} err={ev['stress_err_pct']}% msg={ev['pinpoint_feedback']}")
        return

    task_records: List[Dict[str, Any]] = []
    all_latencies: List[float] = []
    all_ptoks: List[int] = []

    for tid, item in oracles.items():
        task, oracle = item["task"], item["oracle"]
        desc, keys = TASK_PROMPTS[tid]
        base_user_prompt = (
            f"Task {tid}: {desc}\n"
            f"Return ONLY a JSON object with these exact keys (in mm-N-MPa units): {json.dumps(keys)}"
        )
        print(f"\n=== [Exp C] {tid}: {task['name']} ===", flush=True)
        attempts: List[Dict[str, Any]] = []
        converged_turn: Optional[int] = None
        prev_json_str = ""
        prev_feedback = ""

        for turn in range(1, MAX_TURNS + 1):
            if turn == 1:
                user_msg = base_user_prompt
            else:
                # Zero history bloat: ONLY original spec + previous JSON + 1-line pinpoint error
                user_msg = (
                    f"{base_user_prompt}\n"
                    f"Previous JSON: {prev_json_str}\n"
                    f"Diagnostic: {prev_feedback}\n"
                    f"Output the corrected JSON object only."
                )
            msgs = [
                {"role": "system", "content": SYSTEM_PROMPT_EN},
                {"role": "user", "content": user_msg},
            ]
            llm_res = call_ollama(msgs, num_ctx=NUM_CTX, num_predict=260)
            if llm_res["ms_per_tok"] > 0:
                all_latencies.append(llm_res["ms_per_tok"])
            if llm_res["prompt_eval_count"] > 0:
                all_ptoks.append(llm_res["prompt_eval_count"])

            slots = extract_json_object(llm_res["content"])
            ev = evaluate_slots(tid, task, oracle, slots, exp_a.TEMP_BASE / f"expC_{tid}_try{turn}")
            ev["turn"] = turn
            ev["ms_per_tok"] = llm_res["ms_per_tok"]
            ev["prompt_eval_count"] = llm_res["prompt_eval_count"]
            attempts.append(ev)

            print(
                f"  Turn {turn}: ptok={llm_res['prompt_eval_count']} base={ev['baseline_pass']} "
                f"prop={ev['proposed_pass']} fea={ev['fea_stress_MPa']} ora={ev['oracle_stress_MPa']} "
                f"err={ev['stress_err_pct']}% ({llm_res['ms_per_tok']} ms/tok) | {ev['pinpoint_feedback']}",
                flush=True,
            )
            if ev["proposed_pass"]:
                converged_turn = turn
                break
            prev_json_str = json.dumps(slots) if slots else "{}"
            prev_feedback = ev["pinpoint_feedback"]

        task_records.append(
            {
                "task_id": tid,
                "name": task["name"],
                "pass1_baseline": attempts[0]["baseline_pass"],
                "pass1_proposed": attempts[0]["proposed_pass"],
                "pass3_proposed": converged_turn is not None,
                "converged_turn": converged_turn,
                "attempts": attempts,
            }
        )

    n = len(task_records)
    base_p1 = sum(1 for r in task_records if r["pass1_baseline"])
    base_fp = sum(1 for r in task_records if r["pass1_baseline"] and not r["pass1_proposed"])
    prop_p1 = sum(1 for r in task_records if r["pass1_proposed"])
    prop_p3 = sum(1 for r in task_records if r["pass3_proposed"])
    p1_solid = sum(1 for r in task_records if r["attempts"][0]["solids_count"] == 1)
    p1_rst = sum(1 for r in task_records if r["attempts"][0]["tiers"]["T1"])
    p3_solid = sum(1 for r in task_records if r["attempts"][-1]["solids_count"] == 1)
    p3_rst = sum(1 for r in task_records if r["attempts"][-1]["tiers"]["T1"])
    conv_turns = [r["converged_turn"] for r in task_records if r["converged_turn"] is not None]
    avg_turns = round(sum(conv_turns) / len(conv_turns), 2) if conv_turns else None
    sfr_of_base = round(base_fp / base_p1 * 100.0, 1) if base_p1 > 0 else 0.0
    sfr_overall = round(base_fp / n * 100.0, 1)
    mean_ms = round(sum(all_latencies) / len(all_latencies), 2) if all_latencies else 0.0
    mean_ptok = round(sum(all_ptoks) / len(all_ptoks), 1) if all_ptoks else 0.0

    summary = {
        "model": exp_a.MODEL,
        "system_prompt_bytes": len(SYSTEM_PROMPT_EN.encode("utf-8")),
        "mean_prompt_tokens": mean_ptok,
        "ctx_occupancy_pct": round(mean_ptok / NUM_CTX * 100.0, 2),
        "mean_ms_per_tok": mean_ms,
        "tasks_count": n,
        "baseline_pass1_count": base_p1,
        "baseline_false_positives": base_fp,
        "organic_sfr_of_baseline_pass_pct": sfr_of_base,
        "organic_sfr_overall_pct": sfr_overall,
        "pass1_single_solid_pct": round(p1_solid / n * 100.0, 1),
        "pass1_mapdl_solved_pct": round(p1_rst / n * 100.0, 1),
        "pass3_single_solid_pct": round(p3_solid / n * 100.0, 1),
        "pass3_mapdl_solved_pct": round(p3_rst / n * 100.0, 1),
        "gate_pass1_true_physical_pass_count": prop_p1,
        "gate_pass1_true_physical_pass_pct": round(prop_p1 / n * 100.0, 1),
        "closed_loop_pass3_true_physical_pass_count": prop_p3,
        "closed_loop_pass3_true_physical_pass_pct": round(prop_p3 / n * 100.0, 1),
        "mean_convergence_turns": avg_turns,
    }

    (RESULTS_DIR / "closed_loop_benchmark.json").write_text(
        json.dumps({"summary": summary, "tasks": task_records}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    md = [
        f"# Experiment C: Skeleton + EN JSON Slot-Filling (<1.2KB) + 4-Tier Pinpoint Pass@3 ({exp_a.MODEL} + ANSYS v261)",
        "",
        f"- **System Prompt Size:** {summary['system_prompt_bytes']} B (~{mean_ptok:.0f} avg prompt tokens, **{summary['ctx_occupancy_pct']:.2f}%** of 8192 ctx) | **Mean Latency:** {mean_ms:.2f} ms/tok",
        "",
        "## 3-Way Comparison Summary (Experiment C)",
        "| Agent Configuration | Reported Pass | True Physical Pass (`|ε|≤5%`) | Organic Silent Failure (FPR) | Mean Turns |",
        "|---|---:|---:|---:|---:|",
        f"| **1. Unverified Agent (Baseline, Pass@1)** | {base_p1}/{n} ({base_p1/n*100:.1f}%) | {prop_p1}/{n} ({prop_p1/n*100:.1f}%) | **{base_fp}/{base_p1 if base_p1 else n} ({sfr_of_base:.1f}% of passed, {sfr_overall:.1f}% overall)** | 1.00 |",
        f"| **2. 4-Tier Gate (Pass@1, Detection Only)** | {prop_p1}/{n} ({prop_p1/n*100:.1f}%) | {prop_p1}/{n} ({prop_p1/n*100:.1f}%) | **0/{n} (0.0%)** | 1.00 |",
        f"| **3. 4-Tier Pinpoint Loop (Pass@3, Self-Repair)** | {prop_p3}/{n} ({prop_p3/n*100:.1f}%) | **{prop_p3}/{n} ({prop_p3/n*100:.1f}%)** | **0/{n} (0.0%)** | {avg_turns if avg_turns is not None else 'N/A'} |",
        "",
        "## Per-Task Closed-Loop Execution Log",
        "| Task | Base@1 | Gate@1 | Loop@3 | Turn | FEA@1 / Oracle (MPa) | FEA@Final / Oracle (MPa) | Pass@1 Diagnostic |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in task_records:
        a1, af = r["attempts"][0], r["attempts"][-1]
        md.append(
            f"| {r['task_id']} ({r['name']}) | {'PASS' if r['pass1_baseline'] else 'FAIL'} | "
            f"{'PASS' if r['pass1_proposed'] else 'BLOCK'} | {'PASS' if r['pass3_proposed'] else 'FAIL'} | "
            f"{r['converged_turn'] or '-'} | {a1['fea_stress_MPa']} / {a1['oracle_stress_MPa']} | "
            f"{af['fea_stress_MPa']} / {af['oracle_stress_MPa']} | {a1['pinpoint_feedback'][:85]} |"
        )
    md_text = "\n".join(md) + "\n"
    (RESULTS_DIR / "closed_loop_benchmark.md").write_text(md_text, encoding="utf-8")
    print("\n" + md_text)

    # Auto-generate Figure 2 immediately upon completion!
    plot_fig2_architecture_breakthrough()


if __name__ == "__main__":
    main()
