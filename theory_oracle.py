# Copyright (c) 2026 Hyeongi Kim (김현기), Department of Mechanical Engineering
# (Smart Manufacturing Convergence), Changwon National University.
# First Public Release: 2026-12-06 | Software Copyright Registered Project.
# Licensed under the MIT License with Mandatory Academic Attribution (see CITATION.cff).
"""Closed-form analytical mechanics oracle for the 10 CAE benchmark tasks."""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Dict


def compute_oracle(task: Dict[str, Any]) -> Dict[str, Any]:
    """Compute exact closed-form analytical stress (MPa) and deformation (mm)."""
    name = task["name"]
    p = task["oracle_params"]

    if name == "crank_arm_combined":
        F, d, x_l, z_a = p["F_N"], p["d_mm"], p["x_load_mm"], p["z_arm_mm"]
        M = F * x_l
        T = F * z_a
        sigma_b = (32.0 * M) / (math.pi * d ** 3)
        tau = (16.0 * T) / (math.pi * d ** 3)
        sigma_vm = math.sqrt(sigma_b ** 2 + 3.0 * tau ** 2)
        return {
            "primary_stress_MPa": round(sigma_vm, 4),
            "bending_stress_MPa": round(sigma_b, 4),
            "shear_stress_MPa": round(tau, 4),
            "max_deformation_mm": None,
            "formula": "sigma_vm = sqrt((32*F*x/(pi*d^3))^2 + 3*(16*F*z/(pi*d^3))^2)",
        }

    if name == "cantilever_beam":
        F, L, b, h, E = p["F_N"], p["L_mm"], p["b_mm"], p["h_mm"], p["E_MPa"]
        I = b * (h ** 3) / 12.0
        sigma = (F * L * (h / 2.0)) / I
        delta = (F * (L ** 3)) / (3.0 * E * I)
        return {
            "primary_stress_MPa": round(sigma, 4),
            "max_deformation_mm": round(delta, 6),
            "formula": "sigma = M*y/I, delta = F*L^3/(3*E*I)",
        }

    if name == "torsion_shaft":
        T, L, d, E, nu = p["T_Nmm"], p["L_mm"], p["d_mm"], p["E_MPa"], p["nu"]
        G = E / (2.0 * (1.0 + nu))
        J = math.pi * (d ** 4) / 32.0
        tau = (16.0 * T) / (math.pi * d ** 3)
        sigma_vm = math.sqrt(3.0) * tau
        theta_rad = (T * L) / (G * J)
        arc_disp_mm = (d / 2.0) * theta_rad
        return {
            "primary_stress_MPa": round(sigma_vm, 4),
            "shear_stress_MPa": round(tau, 4),
            "max_deformation_mm": round(arc_disp_mm, 6),
            "twist_rad": round(theta_rad, 6),
            "formula": "tau = T*r/J, sigma_vm = sqrt(3)*tau, theta = T*L/(G*J)",
        }

    if name == "stepped_3section_beam":
        F, E, secs = p["F_N"], p["E_MPa"], p["sections"]
        L_tot = sum(s["L_mm"] for s in secs)
        x0 = 0.0
        max_sigma = 0.0
        delta = 0.0
        for s in secs:
            Li, bi, hi = s["L_mm"], s["b_mm"], s["h_mm"]
            Ii = bi * (hi ** 3) / 12.0
            M_root = F * (L_tot - x0)
            sigma_i = (M_root * (hi / 2.0)) / Ii
            max_sigma = max(max_sigma, sigma_i)
            # Castigliano: integral_{x0}^{x0+Li} F*(L_tot - x)^2 / (E*Ii) dx
            u1 = L_tot - x0
            u2 = L_tot - (x0 + Li)
            delta += (F / (3.0 * E * Ii)) * (u1 ** 3 - u2 ** 3)
            x0 += Li
        return {
            "primary_stress_MPa": round(max_sigma, 4),
            "max_deformation_mm": round(delta, 6),
            "formula": "max_i(M_i*y_i/I_i), delta = sum(F/(3*E*I_i)*(u1^3 - u2^3))",
        }

    if name == "pressure_vessel_hoop":
        P, r_i, t, E, nu = p["P_MPa"], p["r_i_mm"], p["t_mm"], p["E_MPa"], p["nu"]
        sigma_h = (P * r_i) / t
        sigma_a = (P * r_i) / (2.0 * t)
        sigma_vm = math.sqrt(sigma_h ** 2 - sigma_h * sigma_a + sigma_a ** 2)
        dr = (P * (r_i ** 2)) / (E * t) * (1.0 - nu / 2.0)
        return {
            "primary_stress_MPa": round(sigma_vm, 4),
            "hoop_stress_MPa": round(sigma_h, 4),
            "axial_stress_MPa": round(sigma_a, 4),
            "max_deformation_mm": round(dr, 6),
            "formula": "sigma_h = P*r/t, sigma_a = P*r/(2*t), dr = P*r^2/(E*t)*(1-nu/2)",
        }

    if name == "simply_supported_beam":
        F, L, b, h, E = p["F_N"], p["L_mm"], p["b_mm"], p["h_mm"], p["E_MPa"]
        I = b * (h ** 3) / 12.0
        M_max = F * L / 4.0
        sigma = (M_max * (h / 2.0)) / I
        delta = (F * (L ** 3)) / (48.0 * E * I)
        return {
            "primary_stress_MPa": round(sigma, 4),
            "max_deformation_mm": round(delta, 6),
            "formula": "sigma = (F*L/4)*(h/2)/I, delta = F*L^3/(48*E*I)",
        }

    if name == "stepped_axial_bar":
        F, L1, d1, L2, d2, E = p["F_N"], p["L1_mm"], p["d1_mm"], p["L2_mm"], p["d2_mm"], p["E_MPa"]
        A1 = math.pi * (d1 ** 2) / 4.0
        A2 = math.pi * (d2 ** 2) / 4.0
        sigma_max = F / min(A1, A2)
        delta = F * (L1 / (E * A1) + L2 / (E * A2))
        return {
            "primary_stress_MPa": round(sigma_max, 4),
            "max_deformation_mm": round(delta, 6),
            "formula": "sigma = F/A_min, delta = F*(L1/(E*A1) + L2/(E*A2))",
        }

    if name == "thermal_constrained_bar":
        E, alpha, dT, b, h = p["E_MPa"], p["alpha_per_C"], p["delta_T_C"], p["b_mm"], p["h_mm"]
        sigma_th = E * alpha * dT
        reaction_N = sigma_th * b * h
        return {
            "primary_stress_MPa": round(sigma_th, 4),
            "reaction_force_N": round(reaction_N, 2),
            "max_deformation_mm": 0.0,
            "formula": "sigma_th = E * alpha * delta_T",
        }

    if name == "plate_circular_hole":
        F, W, t, d, E, L = p["F_N"], p["W_mm"], p["t_mm"], p["hole_d_mm"], p["E_MPa"], p["L_mm"]
        r = d / W
        # Peterson's exact polynomial fit for finite-width plate with central hole
        Kt = 3.00 - 3.13 * r + 3.66 * (r ** 2) - 1.53 * (r ** 3)
        sigma_net = F / ((W - d) * t)
        sigma_max = Kt * sigma_net
        delta_nom = (F * L) / (E * W * t)
        return {
            "primary_stress_MPa": round(sigma_max, 4),
            "Kt": round(Kt, 4),
            "sigma_net_MPa": round(sigma_net, 4),
            "max_deformation_mm": round(delta_nom, 6),
            "formula": "sigma_max = Kt * F / ((W - d) * t)",
        }

    if name == "thick_walled_lame":
        Pi, ri, ro, E, nu = p["P_i_MPa"], p["r_i_mm"], p["r_o_mm"], p["E_MPa"], p["nu"]
        k = (ro ** 2 + ri ** 2) / (ro ** 2 - ri ** 2)
        sigma_t = Pi * k
        sigma_r = -Pi
        sigma_vm = math.sqrt(sigma_t ** 2 - sigma_t * sigma_r + sigma_r ** 2)
        dr_i = (Pi * ri / E) * (k + nu)
        return {
            "primary_stress_MPa": round(sigma_vm, 4),
            "hoop_stress_MPa": round(sigma_t, 4),
            "radial_stress_MPa": round(sigma_r, 4),
            "max_deformation_mm": round(dr_i, 6),
            "formula": "Lame: sigma_t = Pi*(ro^2+ri^2)/(ro^2-ri^2), sigma_r = -Pi",
        }

    raise ValueError(f"Unknown benchmark task: {name}")


def load_all_oracles(spec_path: Path | None = None) -> Dict[str, Dict[str, Any]]:
    path = spec_path or (Path(__file__).parent / "specs" / "tasks_10.json")
    data = json.loads(path.read_text(encoding="utf-8"))
    return {t["id"]: {"task": t, "oracle": compute_oracle(t)} for t in data["tasks"]}


if __name__ == "__main__":
    oracles = load_all_oracles()
    print(f"{'ID':<4} {'Task':<24} {'Stress (MPa)':>13} {'Deform (mm)':>13}")
    print("-" * 58)
    for tid, item in oracles.items():
        o = item["oracle"]
        d_str = f"{o['max_deformation_mm']:.4f}" if o["max_deformation_mm"] is not None else "N/A"
        print(f"{tid:<4} {item['task']['name']:<24} {o['primary_stress_MPa']:>13.2f} {d_str:>13}")
