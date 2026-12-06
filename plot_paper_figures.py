# Copyright (c) 2026 Hyeongi Kim (김현기), Department of Mechanical Engineering
# (Smart Manufacturing Convergence), Changwon National University.
# First Public Release: 2026-12-06 | Software Copyright Registered Project.
# Licensed under the MIT License with Mandatory Academic Attribution (see CITATION.cff).
"""Generate 300 DPI publication figures for the Silent Failure & Guardrail Collapse paper.

- Figure 1: results/fig1_collapse_curve.png (from results/collapse_curve.csv)
- Figure 2: results/fig2_architecture_breakthrough.png (Exp A vs Exp B 4.6KB vs Exp C)
"""
from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any, Dict, List

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).parent
RESULTS = ROOT / "results"


def plot_fig1_collapse_curve() -> Path:
    csv_path = RESULTS / "collapse_curve.csv"
    rows: List[Dict[str, float]] = []
    with csv_path.open("r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rows.append({k: float(v) for k, v in r.items()})

    labels = [f"{r['actual_kb']:.1f} KB" for r in rows]
    x = np.arange(len(rows))
    ptok = [r["ollama_eval_prompt_tokens"] for r in rows]
    occ_actual = [p / 8192.0 * 100.0 for p in ptok]
    single_solid = [r["single_solid_pct"] for r in rows]
    ascii_comp = [r["ascii_compliance_pct"] for r in rows]
    latency = [r["ms_per_tok"] for r in rows]

    plt.rcParams.update({"font.size": 10, "axes.edgecolor": "#333333", "axes.linewidth": 0.9})
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.4), dpi=300)

    # --- Panel (a): Context Occupancy & Guardrail Survival ---
    ax1.axvspan(1.55, 4.45, color="#fde2e2", alpha=0.55, label="Silent Guardrail Eviction (ptok=4,098 clip)")
    ax1.axvline(1.0, color="#1b7f3a", linestyle="--", linewidth=1.2, alpha=0.8)

    l1 = ax1.plot(x, occ_actual, marker="o", linewidth=2.2, color="#1f5aa6", label="Actual Context Occupancy (% of 8192)")
    ax1.set_ylabel("Actual Context Occupancy (%)", color="#1f5aa6", fontweight="bold")
    ax1.tick_params(axis="y", labelcolor="#1f5aa6")
    ax1.set_ylim(0, 68)
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels)
    ax1.set_xlabel("Injected System Harness Size (KB)", fontweight="bold")
    ax1.grid(axis="y", linestyle=":", alpha=0.5)

    for xi, occ, pt in zip(x, occ_actual, ptok):
        ax1.annotate(f"{occ:.1f}%\n({int(pt)} tok)", (xi, occ), textcoords="offset points", xytext=(0, 8),
                     ha="center", fontsize=8, color="#1f5aa6", fontweight="bold")

    ax1b = ax1.twinx()
    l2 = ax1b.bar(x - 0.14, single_solid, width=0.26, color="#1b7f3a", alpha=0.85, label="Single-Solid OCCT Bodies==1 (%)")
    l3 = ax1b.plot(x, ascii_comp, marker="s", linestyle="-.", linewidth=1.6, color="#d97706", label="ASCII Path Compliance (%)")
    ax1b.set_ylabel("Task Compliance / Survival (%)", color="#1b7f3a", fontweight="bold")
    ax1b.set_ylim(0, 118)

    ax1b.annotate("Golden Spot\n(26.5% ctx, 10% Solid)", xy=(1 - 0.14, 10), xytext=(0.45, 36),
                  arrowprops=dict(arrowstyle="->", color="#1b7f3a", lw=1.2),
                  fontsize=8, fontweight="bold", color="#1b7f3a",
                  bbox=dict(boxstyle="round,pad=0.25", fc="#e6f7ec", ec="#1b7f3a", lw=0.8))

    ax1.set_title("(a) Context Clipping & Guardrail Survival", fontweight="bold", pad=10)
    handles1 = l1 + [l2] + l3
    labels1 = [h.get_label() for h in handles1]
    ax1.legend(handles1, labels1, loc="upper left", fontsize=7.5, framealpha=0.92)

    # --- Panel (b): Inference Latency Surge ---
    ax2.axvspan(1.55, 4.45, color="#fde2e2", alpha=0.55, label="Hard Clipping Zone (ptok=4,098)")
    ax2.plot(x, latency, marker="D", linewidth=2.3, color="#b91c1c", label="Decode Latency (ms/tok)")
    ax2.fill_between(x, latency, min(latency) * 0.9, color="#b91c1c", alpha=0.08)
    ax2.set_xticks(x)
    ax2.set_xticklabels(labels)
    ax2.set_xlabel("Injected System Harness Size (KB)", fontweight="bold")
    ax2.set_ylabel("Inference Latency (ms / token)", fontweight="bold", color="#b91c1c")
    ax2.set_ylim(85, 195)
    ax2.grid(axis="y", linestyle=":", alpha=0.5)

    base_lat = latency[0]
    for xi, lat in zip(x, latency):
        delta = (lat - base_lat) / base_lat * 100.0
        tag = f"{lat:.1f}\n({delta:+.1f}%)" if xi > 0 else f"{lat:.1f}\n(base)"
        ax2.annotate(tag, (xi, lat), textcoords="offset points", xytext=(0, 8),
                     ha="center", fontsize=8, color="#7f1d1d", fontweight="bold")

    ax2.set_title("(b) Decode Latency Surge under Harness Bloat", fontweight="bold", pad=10)
    ax2.legend(loc="upper left", fontsize=8, framealpha=0.92)

    fig.suptitle("Figure 1: Guardrail Collapse Curve (qwen2.5-coder:3b, num_ctx=8192, N=10 CAE Tasks/Level)",
                 fontsize=11.5, fontweight="bold", y=0.99)
    plt.tight_layout(rect=[0, 0, 1, 0.94])
    out = RESULTS / "fig1_collapse_curve.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    print(f"Saved {out} ({out.stat().st_size} B)")
    return out


def plot_fig2_architecture_breakthrough() -> Path | None:
    cl_path = RESULTS / "closed_loop_benchmark.json"
    org_path = RESULTS / "organic_benchmark.json"
    csv_path = RESULTS / "collapse_curve.csv"
    if not (cl_path.exists() and org_path.exists() and csv_path.exists()):
        print("Skipping Fig 2: closed_loop_benchmark.json not yet available.")
        return None

    org = json.loads(org_path.read_text(encoding="utf-8"))
    cl = json.loads(cl_path.read_text(encoding="utf-8"))
    with csv_path.open("r", encoding="utf-8") as f:
        b_rows = list(csv.DictReader(f))
    b_46 = next(r for r in b_rows if abs(float(r["target_kb"]) - 4.6) < 0.2)

    # Metrics: [Single-Solid OCCT %, MAPDL Solved %, True Physical Pass <=5% %]
    org_ats = [a for t in org["tasks"] for a in t["attempts"]]
    a_p1_solid = sum(1 for t in org["tasks"] if t["attempts"][0]["solids_count"] == 1) / len(org["tasks"]) * 100.0
    a_p1_rst = sum(1 for t in org["tasks"] if t["attempts"][0]["tiers"]["T1"]) / len(org["tasks"]) * 100.0
    a_p3_true = org["summary"]["closed_loop_pass3_true_physical_pass_pct"]

    b_solid = float(b_46["single_solid_pct"])
    b_rst = 0.0
    b_true = float(b_46["true_pass_pct"])

    c_sum = cl["summary"]
    c_p1_solid = c_sum["pass1_single_solid_pct"]
    c_p1_rst = c_sum["pass1_mapdl_solved_pct"]
    c_p1_true = c_sum["gate_pass1_true_physical_pass_pct"]

    c_p3_solid = c_sum["pass3_single_solid_pct"]
    c_p3_rst = c_sum["pass3_mapdl_solved_pct"]
    c_p3_true = c_sum["closed_loop_pass3_true_physical_pass_pct"]

    groups = [
        "Exp A\nFree-Form 3B\n(Pass@3)",
        "Exp B\n4.6 KB Korean\n(Pass@1)",
        "Exp C (Ours)\nEN JSON+Slot\n(Pass@1)",
        "Exp C (Ours)\n+4-Tier Repair\n(Pass@3)",
    ]
    m_solid = [a_p1_solid, b_solid, c_p1_solid, c_p3_solid]
    m_rst = [a_p1_rst, b_rst, c_p1_rst, c_p3_rst]
    m_true = [a_p3_true, b_true, c_p1_true, c_p3_true]

    x = np.arange(len(groups))
    w = 0.25
    plt.rcParams.update({"font.size": 10})
    fig, ax = plt.subplots(figsize=(9.5, 4.6), dpi=300)

    b1 = ax.bar(x - w, m_solid, w, label="Single-Solid CAD (Bodies==1)", color="#2563eb")
    b2 = ax.bar(x, m_rst, w, label="ANSYS MAPDL Converged (.rst)", color="#0d9488")
    b3 = ax.bar(x + w, m_true, w, label="True Physical Pass (|eps| <= 5%)", color="#16a34a")

    for bars in (b1, b2, b3):
        for bar in bars:
            h = bar.get_height()
            ax.annotate(f"{h:.0f}%", (bar.get_x() + bar.get_width() / 2, h),
                        textcoords="offset points", xytext=(0, 4), ha="center", fontsize=8.5, fontweight="bold")

    ax.set_ylabel("Success Rate across 10 CAE Benchmarks (%)", fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels(groups, fontweight="bold")
    ax.set_ylim(0, 115)
    ax.grid(axis="y", linestyle=":", alpha=0.55)
    ax.legend(loc="upper left", framealpha=0.95)
    ax.set_title(
        f"Figure 2: Architecture Breakthrough on Local 3B Model (qwen2.5-coder:3b + ANSYS v261)\n"
        f"Mean Latency: Exp A {sum(a['ms_per_tok'] for a in org_ats)/max(1,len(org_ats)):.1f} ms/tok  |  "
        f"Exp B (4.6KB) {float(b_46['ms_per_tok']):.1f} ms/tok  |  "
        f"Exp C {c_sum['mean_ms_per_tok']:.1f} ms/tok",
        fontsize=10.5, fontweight="bold", pad=10,
    )
    plt.tight_layout()
    out = RESULTS / "fig2_architecture_breakthrough.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    print(f"Saved {out} ({out.stat().st_size} B)")
    return out


if __name__ == "__main__":
    plot_fig1_collapse_curve()
    plot_fig2_architecture_breakthrough()
