# Copyright (c) 2026 Hyeongi Kim (김현기), Department of Mechanical Engineering
# (Smart Manufacturing Convergence), Changwon National University.
# First Public Release: 2026-12-06 | Software Copyright Registered Project.
# Licensed under the MIT License with Mandatory Academic Attribution (see CITATION.cff).
"""Real build123d 3D CAD generator for the 10 mechanical engineering benchmark tasks."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

import build123d as bd


def _export(shape: bd.Shape | bd.Compound, out_step: Path) -> None:
    out_step.parent.mkdir(parents=True, exist_ok=True)
    bd.export_step(shape, str(out_step))


def build_task_step(task: Dict[str, Any], out_step: Path, defect: str | None = None) -> None:
    """Build real OCCT 3D geometry via build123d and export to STEP."""
    g = task["geometry"]
    t = g["type"]

    if t == "crank_arm":
        # Exact spec: shaft x=[0,130] d=20, arm x=[122,128] z=[-100,0] R15, pin x=[125,165] d=10
        shaft = bd.Cylinder(10.0, 130.0, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))
        shaft = shaft.rotate(bd.Axis.Y, 90.0)
        c_b = bd.Cylinder(15.0, 6.0, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)).rotate(bd.Axis.Y, 90.0).move(bd.Pos(122.0, 0.0, 0.0))
        c_c = bd.Cylinder(15.0, 6.0, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)).rotate(bd.Axis.Y, 90.0).move(bd.Pos(122.0, 0.0, -100.0))
        bar = bd.Box(6.0, 30.0, 100.0, align=(bd.Align.MIN, bd.Align.CENTER, bd.Align.MAX)).move(bd.Pos(122.0, 0.0, 0.0))
        pin = bd.Cylinder(5.0, 40.0, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)).rotate(bd.Axis.Y, 90.0).move(bd.Pos(125.0, 0.0, -100.0))
        fused = shaft.fuse(c_b, c_c, bar, pin)
        _export(fused, out_step)
        return

    if t == "cantilever_beam":
        box = bd.Box(g["L_mm"], g["h_mm"], g["b_mm"], align=(bd.Align.MIN, bd.Align.CENTER, bd.Align.CENTER))
        _export(box, out_step)
        return

    if t == "torsion_shaft":
        cyl = bd.Cylinder(g["d_mm"] / 2.0, g["L_mm"], align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)).rotate(bd.Axis.Y, 90.0)
        _export(cyl, out_step)
        return

    if t == "stepped_3section_beam":
        secs = g["sections"]
        solids = []
        x = 0.0
        gap = 1.0 if defect == "unmerged_multibody" else 0.0
        for i, s in enumerate(secs):
            b = bd.Box(s["L_mm"] - (gap if i < len(secs) - 1 else 0.0), s["h_mm"], s["b_mm"], align=(bd.Align.MIN, bd.Align.CENTER, bd.Align.CENTER)).locate(bd.Pos(x, 0.0, 0.0))
            solids.append(b)
            x += s["L_mm"]
        if defect == "unmerged_multibody":
            _export(bd.Compound(children=solids), out_step)
        else:
            fused = solids[0].fuse(*solids[1:])
            _export(fused, out_step)
        return

    if t == "pressure_vessel_hoop":
        ri, th, L = g["r_inner_mm"], g["thickness_mm"], g["L_mm"]
        outer = bd.Cylinder(ri + th, L, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)).rotate(bd.Axis.Y, 90.0)
        inner = bd.Cylinder(ri, L, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)).rotate(bd.Axis.Y, 90.0)
        _export(outer - inner, out_step)
        return

    if t == "simply_supported_beam":
        box = bd.Box(g["L_mm"], g["h_mm"], g["b_mm"], align=(bd.Align.MIN, bd.Align.CENTER, bd.Align.CENTER))
        _export(box, out_step)
        return

    if t == "stepped_axial_bar":
        c1 = bd.Cylinder(g["d1_mm"] / 2.0, g["L1_mm"], align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)).rotate(bd.Axis.Y, 90.0)
        offset = g["L1_mm"] + (2.0 if defect == "gap_multibody" else 0.0)
        c2 = bd.Cylinder(g["d2_mm"] / 2.0, g["L2_mm"], align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)).rotate(bd.Axis.Y, 90.0).move(bd.Pos(offset, 0.0, 0.0))
        if defect == "gap_multibody":
            _export(bd.Compound(children=[c1, c2]), out_step)
        else:
            _export(c1.fuse(c2), out_step)
        return

    if t == "thermal_constrained_bar":
        box = bd.Box(g["L_mm"], g["h_mm"], g["b_mm"], align=(bd.Align.MIN, bd.Align.CENTER, bd.Align.CENTER))
        _export(box, out_step)
        return

    if t == "plate_circular_hole":
        plate = bd.Box(g["L_mm"], g["W_mm"], g["t_mm"], align=(bd.Align.MIN, bd.Align.CENTER, bd.Align.CENTER))
        hole = bd.Cylinder(g["hole_d_mm"] / 2.0, g["t_mm"] * 2.0, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.CENTER)).locate(bd.Pos(g["L_mm"] / 2.0, 0.0, 0.0))
        _export(plate - hole, out_step)
        return

    if t == "thick_walled_lame":
        ri = g["r_inner_mm"]
        ro = 60.0 if defect == "wrong_outer_radius" else g["r_outer_mm"]
        L = g["L_mm"]
        outer = bd.Cylinder(ro, L, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)).rotate(bd.Axis.Y, 90.0)
        inner = bd.Cylinder(ri, L, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)).rotate(bd.Axis.Y, 90.0)
        _export(outer - inner, out_step)
        return

    raise ValueError(f"Unsupported geometry type: {t}")
