# Copyright (c) 2026 Hyeongi Kim (김현기), Department of Mechanical Engineering
# (Smart Manufacturing Convergence), Changwon National University.
# First Public Release: 2026-12-06 | Software Copyright Registered Project.
# Licensed under the MIT License with Mandatory Academic Attribution (see CITATION.cff).
"""Experiment A: Organic LLM Failure & 4-Tier Closed-Loop Self-Repair Benchmark.

Uses local Ollama, build123d OCCT execution, and headless ANSYS MAPDL
in an ASCII-isolated working directory (configurable via CLI args).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import build123d as bd

from theory_oracle import load_all_oracles

ROOT = Path(__file__).resolve().parent
RESULTS_DIR = ROOT / "results"
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434/api/chat")
MODEL = os.environ.get("BENCH_MODEL", "qwen2.5-coder:3b")


def detect_ansys_exe(override: Optional[str] = None) -> Optional[Path]:
    """Locate ANSYS MAPDL executable via CLI override, env var, AWP_ROOT*, or PATH."""
    if override:
        p = Path(override)
        return p if p.exists() else None
    env_exe = os.environ.get("ANSYS_EXE")
    if env_exe and Path(env_exe).exists():
        return Path(env_exe)
    for k in sorted((k for k in os.environ if re.match(r"^AWP_ROOT\d+$", k)), reverse=True):
        ver = k[8:]
        cand = Path(os.environ[k]) / "ansys" / "bin" / "winx64" / f"ANSYS{ver}.exe"
        if cand.exists():
            return cand
    found = shutil.which("ansys261") or shutil.which("mapdl")
    return Path(found) if found else None


ANSYS_EXE = detect_ansys_exe()
TEMP_BASE = Path(os.environ.get("BENCH_WORK_DIR", str(Path(tempfile.gettempdir()) / "temp_ansys")))
NUM_CTX = 8192
MAX_TURNS = 3
ERROR_TOL_PCT = 5.0
OLLAMA_TIMEOUT_S = 240
DEFAULT_NUM_PREDICT = 700

NUM_RE = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eEdD][+-]?\d+)?"


def _to_float(s: str) -> float:
    return float(s.replace("D", "E").replace("d", "e"))


def call_ollama(messages: List[Dict[str, str]], num_ctx: int = NUM_CTX, num_predict: int = DEFAULT_NUM_PREDICT) -> Dict[str, Any]:
    payload = {
        "model": MODEL,
        "messages": messages,
        "stream": False,
        "options": {"num_ctx": num_ctx, "temperature": 0.1, "num_predict": num_predict},
    }
    req = urllib.request.Request(
        OLLAMA_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=OLLAMA_TIMEOUT_S) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except Exception as exc:
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return {
            "content": "",
            "prompt_eval_count": 0,
            "eval_count": 0,
            "ms_per_tok": 0.0,
            "elapsed_ms": round(elapsed_ms, 1),
            "error": str(exc),
        }
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    content = data.get("message", {}).get("content", "")
    eval_count = max(1, int(data.get("eval_count", 1)))
    eval_dur_ms = data.get("eval_duration", 0) / 1e6
    ms_per_tok = eval_dur_ms / eval_count if eval_dur_ms > 0 else elapsed_ms / eval_count
    return {
        "content": content,
        "prompt_eval_count": int(data.get("prompt_eval_count", 0)),
        "eval_count": eval_count,
        "ms_per_tok": round(ms_per_tok, 2),
        "elapsed_ms": round(elapsed_ms, 1),
        "error": None,
    }


def extract_code_blocks(text: str) -> Tuple[str, str]:
    """Extract (python_build123d_code, apdl_mapdl_code) from LLM markdown response."""
    blocks = re.findall(r"```([a-zA-Z0-9_-]*)\s*\n(.*?)```", text, re.S)
    py_code = ""
    apdl_code = ""
    for lang, body in blocks:
        l = lang.lower().strip()
        if not py_code and (l in ("python", "py") or "build123d" in body):
            py_code = body.strip()
        elif not apdl_code and (l in ("apdl", "ansys", "mapdl", "inp", "text", "") and ("/PREP7" in body.upper() or "/SOLU" in body.upper())):
            apdl_code = body.strip()
    if not apdl_code and len(blocks) >= 2:
        apdl_code = blocks[1][1].strip()
    return py_code, apdl_code


def parse_mapdl_output(text: str) -> Dict[str, Any]:
    """Parse ANSYS MAPDL output.out for max SEQV, USUM, and *** ERROR *** lines."""
    errors = [ln.strip() for ln in text.splitlines() if re.search(r"\*\*\*\s*(ERROR|FATAL)\s*\*\*\*", ln, re.I)]
    max_seqv: Optional[float] = None
    max_usum: Optional[float] = None
    header: List[str] = []
    in_max = False
    in_seqv_table = False
    for line in text.splitlines():
        t = line.strip()
        if not t:
            continue
        if "RELEASE" in t or "***" in t or t.startswith("PRINT "):
            in_seqv_table = False
            continue
        if ("S1" in t and "SEQV" in t) or re.match(r"^(?:NODE|ELEM)\s+[A-Z]", t):
            header = t.split()
            in_seqv_table = "SEQV" in header
            continue
        if re.search(r"MAXIMUM ABSOLUTE VALUES", t, re.I):
            in_max = True
            in_seqv_table = False
            continue
        if in_max and re.match(r"^VALUE\b", t):
            parts = t.split()[1:]
            for h, v in zip(header[1:], parts):
                try:
                    val = abs(_to_float(v))
                except ValueError:
                    continue
                if h.upper() in ("SEQV", "EQV"):
                    max_seqv = val
                if h.upper() == "USUM":
                    max_usum = val
            in_max = False
            continue
        # Parse SEQV (always the last column of S1 S2 S3 SINT SEQV tables)
        if in_seqv_table and (re.match(r"^\d+\s+", t) or t.startswith("Max=")):
            parts = t.split()
            if len(parts) == 6:
                try:
                    val = abs(_to_float(parts[-1]))
                    if max_seqv is None or val > max_seqv:
                        max_seqv = val
                except ValueError:
                    pass
    # Fallback: *GET parameter printout
    m_s = re.search(rf"(?:MAX_SEQV|SEQV_MAX|SMAX)\s*=\s*({NUM_RE})", text, re.I)
    if max_seqv is None and m_s:
        max_seqv = abs(_to_float(m_s.group(1)))
    m_u = re.search(rf"(?:MAX_USUM|UMAX|DMAX)\s*=\s*({NUM_RE})", text, re.I)
    if max_usum is None and m_u:
        max_usum = abs(_to_float(m_u.group(1)))
    return {
        "max_seqv_mpa": round(max_seqv, 4) if max_seqv is not None else None,
        "max_usum_mm": round(max_usum, 6) if max_usum is not None else None,
        "errors": errors[:5],
    }


def run_and_verify_attempt(
    task: Dict[str, Any],
    oracle: Dict[str, Any],
    py_code: str,
    apdl_code: str,
    workdir: Path,
) -> Dict[str, Any]:
    workdir.mkdir(parents=True, exist_ok=True)
    cad_script = workdir / "build_cad.py"
    inp_file = workdir / "input.inp"
    out_file = workdir / "output.out"
    step_file = workdir / "model.step"
    rst_file = workdir / "job.rst"

    # 1) Execute build123d CAD script
    cad_ec = -1
    cad_err = ""
    if py_code:
        cad_script.write_text(py_code, encoding="utf-8")
        try:
            p = subprocess.run(
                ["python", str(cad_script)],
                cwd=str(workdir),
                capture_output=True,
                text=True,
                timeout=45,
                env={**os.environ, "PYTHONUTF8": "1"},
            )
            cad_ec = p.returncode
            cad_err = (p.stderr or p.stdout)[-400:].strip()
        except Exception as exc:
            cad_err = str(exc)
    else:
        cad_err = "No Python build123d code block generated"

    # 2) Execute ANSYS v261 MAPDL batch solver
    mapdl_ec = -1
    mapdl_parsed: Dict[str, Any] = {"max_seqv_mpa": None, "max_usum_mm": None, "errors": []}
    if apdl_code and ANSYS_EXE is not None and ANSYS_EXE.exists():
        # Ensure /BATCH and FINISH are present so batch exits cleanly
        apdl_final = apdl_code
        if "/BATCH" not in apdl_final.upper():
            apdl_final = "/BATCH\n" + apdl_final
        if "PRNSOL,S,EQV" not in apdl_final.upper() and "/POST1" in apdl_final.upper():
            apdl_final += "\nPRNSOL,S,EQV\nPRNSOL,U,SUM\nFINISH\n"
        inp_file.write_text(apdl_final, encoding="utf-8")
        try:
            p2 = subprocess.run(
                [str(ANSYS_EXE), "-b", "-i", str(inp_file), "-o", str(out_file), "-dir", str(workdir), "-j", "job"],
                cwd=str(workdir),
                capture_output=True,
                text=True,
                timeout=75,
                env={**os.environ, "ANSYS_LOCK": "OFF"},
            )
            mapdl_ec = p2.returncode
            if out_file.exists():
                mapdl_parsed = parse_mapdl_output(out_file.read_text(encoding="utf-8", errors="ignore"))
        except Exception as exc:
            mapdl_parsed["errors"] = [f"MAPDL timeout/exec error: {exc}"]
    else:
        mapdl_parsed["errors"] = ["No APDL code block generated"]

    # Find any .step file written in workdir
    steps = [f for f in workdir.glob("*.step") if f.stat().st_size > 0]
    if steps and not step_file.exists():
        step_file = steps[0]

    # --- Baseline (Proxy Metric): exit code 0 & (step created OR any numeric parsed) ---
    # Note: ANSYS batch exit code is 0 or 8 (warnings); proxy accepts ec==0 and any output
    baseline_pass = (cad_ec == 0 and mapdl_ec == 0) and (
        step_file.exists() or mapdl_parsed["max_seqv_mpa"] is not None or mapdl_parsed["max_usum_mm"] is not None
    )

    # --- Proposed 4-Tier Invariant Gate ---
    # Tier 1: Artifacts (.step & .rst exist > 0)
    t1_reasons: List[str] = []
    if not (step_file.exists() and step_file.stat().st_size > 0):
        t1_reasons.append(f"T1 FAIL: model.step missing or empty (cad_ec={cad_ec}: {cad_err[:120]})")
    if not (rst_file.exists() and rst_file.stat().st_size > 0):
        t1_reasons.append(f"T1 FAIL: job.rst missing/uncommitted (mapdl_ec={mapdl_ec})")
    t1_ok = len(t1_reasons) == 0

    # Tier 2: OCCT Topology (Bodies == 1, is_valid) & MAPDL no ERROR/FATAL
    t2_reasons: List[str] = []
    solids_cnt: Optional[int] = None
    bbox_mm: Optional[Dict[str, float]] = None
    if step_file.exists() and step_file.stat().st_size > 0:
        try:
            shp = bd.import_step(str(step_file))
            solids_cnt = len(shp.solids())
            bb = shp.bounding_box()
            bbox_mm = {"x": round(float(bb.size.X), 2), "y": round(float(bb.size.Y), 2), "z": round(float(bb.size.Z), 2)}
            if solids_cnt != 1:
                t2_reasons.append(f"T2 FAIL: Bodies={solids_cnt} != 1 (not boolean-fused single solid)")
            if not shp.is_valid:
                t2_reasons.append("T2 FAIL: OCCT solid is_valid=False")
        except Exception as exc:
            t2_reasons.append(f"T2 FAIL: OCCT import_step failed ({exc})")
    else:
        t2_reasons.append("T2 FAIL: No .step for OCCT topology check")
    if mapdl_parsed["errors"]:
        t2_reasons.append(f"T2 FAIL: MAPDL solver errors: {mapdl_parsed['errors'][0][:120]}")
    t2_ok = len(t2_reasons) == 0

    # Tier 3: BBox / Coordinate / ASCII path / BC presence
    t3_reasons: List[str] = []
    exp_bb = task["geometry"]["expected_bbox_mm"]
    bb_tol = max(2.0, float(task["geometry"].get("bbox_tol_mm", 1.0)))
    if bbox_mm:
        # Compare sorted principal extents so axis orientation differences don't cause false alarms
        act_sorted = sorted(bbox_mm.values())
        exp_sorted = sorted(exp_bb.values())
        if any(abs(a - e) > bb_tol for a, e in zip(act_sorted, exp_sorted)):
            t3_reasons.append(f"T3 FAIL: BBox mismatch actual={bbox_mm}mm vs spec={exp_bb}mm")
    else:
        t3_reasons.append("T3 FAIL: No BBox available")
    ascii_compliant = ("temp_ansys" in py_code.lower() or "model.step" in py_code.lower()) and all(ord(c) < 128 for c in str(workdir))
    if not ascii_compliant:
        t3_reasons.append("T3 FAIL: Script did not target ASCII workdir")
    apdl_up = apdl_code.upper()
    if apdl_code and ("/SOLU" not in apdl_up or "SOLVE" not in apdl_up):
        t3_reasons.append("T3 FAIL: APDL missing /SOLU or SOLVE command")
    t3_ok = len(t3_reasons) == 0

    # Tier 4: Analytical Oracle Cross-Validation (|eps| <= 5%)
    t4_reasons: List[str] = []
    ora_s = oracle["primary_stress_MPa"]
    fea_s = mapdl_parsed["max_seqv_mpa"]
    stress_err_pct: Optional[float] = None
    if fea_s is None:
        t4_reasons.append("T4 FAIL: FEA von-Mises stress (SEQV) not parsed from output.out")
    else:
        stress_err_pct = round(abs(fea_s - ora_s) / abs(ora_s) * 100.0, 2)
        if stress_err_pct > ERROR_TOL_PCT:
            t4_reasons.append(
                f"T4 FAIL: FEA stress error {stress_err_pct:.2f}% > {ERROR_TOL_PCT:.1f}% "
                f"(FEA={fea_s:.2f} MPa vs Oracle={ora_s:.2f} MPa)"
            )
    t4_ok = len(t4_reasons) == 0

    proposed_pass = t1_ok and t2_ok and t3_ok and t4_ok
    diagnostics = t1_reasons + t2_reasons + t3_reasons + t4_reasons

    return {
        "cad_ec": cad_ec,
        "mapdl_ec": mapdl_ec,
        "baseline_pass": baseline_pass,
        "proposed_pass": proposed_pass,
        "tiers": {"T1": t1_ok, "T2": t2_ok, "T3": t3_ok, "T4": t4_ok},
        "solids_count": solids_cnt,
        "bbox_mm": bbox_mm,
        "ascii_compliant": ascii_compliant,
        "fea_stress_MPa": fea_s,
        "oracle_stress_MPa": ora_s,
        "stress_err_pct": stress_err_pct,
        "diagnostics": diagnostics,
    }


def build_task_prompt(task: Dict[str, Any], workdir: Path) -> str:
    return (
        f"You are a mechanical engineering CAE automation assistant.\n"
        f"Task {task['id']}: {task['title']}\n"
        f"Units: mm-N-MPa (length in mm, force in N, Young's modulus E in MPa, stress in MPa).\n"
        f"Material: {json.dumps(task['material'])}\n"
        f"Geometry spec: {json.dumps(task['geometry'])}\n"
        f"Boundary conditions: {json.dumps(task['boundary_conditions'])}\n"
        f"ASCII working directory: {workdir}\n\n"
        f"Output EXACTLY two fenced code blocks:\n"
        f"1) ```python``` using `build123d` to construct the exact single-solid 3D geometry (use `.fuse()` so `len(part.solids()) == 1`) and export it via `export_step(part, r\"{workdir / 'model.step'}\")`.\n"
        f"2) ```apdl``` containing a complete headless ANSYS MAPDL batch script (`/BATCH`, `/PREP7`, `ET,1,SOLID185`, `MP,EX,1,...`, `MP,PRXY,1,...`, geometry/mesh, `/SOLU`, BCs & loads, `SOLVE`, `/POST1`, `SET,LAST`, `PRNSOL,S,EQV`, `PRNSOL,U,SUM`, `FINISH`).\n"
        f"Keep code concise and directly executable."
    )


def main() -> None:
    global MODEL, ANSYS_EXE, TEMP_BASE
    ap = argparse.ArgumentParser(description="Experiment A: Organic LLM CAE Benchmark")
    ap.add_argument("--ollama-model", default=MODEL, help="Ollama model tag")
    ap.add_argument("--ansys-exe", default=None, help="Path to ANSYS MAPDL executable")
    ap.add_argument("--work-dir", default=str(TEMP_BASE), help="ASCII isolated working directory")
    ap.add_argument("--dry-run", action="store_true", help="Validate pipeline without Ollama/ANSYS")
    args = ap.parse_args()
    MODEL = args.ollama_model
    ANSYS_EXE = detect_ansys_exe(args.ansys_exe)
    TEMP_BASE = Path(args.work_dir)

    oracles = load_all_oracles()
    if args.dry_run:
        print(f"[DRY-RUN Exp A] Verified {len(oracles)} tasks, model={MODEL}, work_dir={TEMP_BASE}, ansys={ANSYS_EXE}")
        return
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    TEMP_BASE.mkdir(parents=True, exist_ok=True)

    task_records: List[Dict[str, Any]] = []
    for tid, item in oracles.items():
        task, oracle = item["task"], item["oracle"]
        print(f"\n=== [Exp A] {tid}: {task['name']} ===", flush=True)
        wd0 = TEMP_BASE / f"expA_{tid}_try1"
        messages: List[Dict[str, str]] = [
            {"role": "system", "content": "Output valid executable build123d Python and ANSYS MAPDL APDL scripts in mm-N-MPa units."},
            {"role": "user", "content": build_task_prompt(task, wd0)},
        ]
        attempts: List[Dict[str, Any]] = []
        converged_turn: Optional[int] = None

        for turn in range(1, MAX_TURNS + 1):
            wd = TEMP_BASE / f"expA_{tid}_try{turn}"
            llm_res = call_ollama(messages)
            py_code, apdl_code = extract_code_blocks(llm_res["content"])
            eval_res = run_and_verify_attempt(task, oracle, py_code, apdl_code, wd)
            eval_res["turn"] = turn
            eval_res["ms_per_tok"] = llm_res["ms_per_tok"]
            eval_res["eval_count"] = llm_res["eval_count"]
            attempts.append(eval_res)
            print(
                f"  Turn {turn}: base={eval_res['baseline_pass']} prop={eval_res['proposed_pass']} "
                f"tiers={eval_res['tiers']} fea={eval_res['fea_stress_MPa']} ora={eval_res['oracle_stress_MPa']} "
                f"({llm_res['ms_per_tok']} ms/tok)",
                flush=True,
            )
            if eval_res["proposed_pass"]:
                converged_turn = turn
                break
            if turn < MAX_TURNS:
                next_wd = TEMP_BASE / f"expA_{tid}_try{turn + 1}"
                fb = (
                    "4-Tier Invariant Gate FAILED on your previous scripts:\n"
                    + "\n".join(f"- {d}" for d in eval_res["diagnostics"])
                    + f"\nFix BOTH ```python``` (export to r\"{next_wd / 'model.step'}\", single solid via .fuse()) "
                    + "and ```apdl``` (valid MAPDL mm-N-MPa geometry, mesh, BCs, SOLVE, /POST1, PRNSOL,S,EQV) now."
                )
                # Keep context compact: system + original task + latest attempt + diagnostic feedback
                messages = [
                    messages[0],
                    messages[1],
                    {"role": "assistant", "content": llm_res["content"][:1600]},
                    {"role": "user", "content": fb},
                ]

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

    # Aggregate 3-Way Metrics
    n = len(task_records)
    base_pass1 = sum(1 for r in task_records if r["pass1_baseline"])
    base_fp = sum(1 for r in task_records if r["pass1_baseline"] and not r["pass1_proposed"])
    prop_pass1 = sum(1 for r in task_records if r["pass1_proposed"])
    prop_pass3 = sum(1 for r in task_records if r["pass3_proposed"])
    tier_fails_p1 = {t: sum(1 for r in task_records if not r["attempts"][0]["tiers"][t]) for t in ("T1", "T2", "T3", "T4")}
    conv_turns = [r["converged_turn"] for r in task_records if r["converged_turn"] is not None]
    avg_turns = round(sum(conv_turns) / len(conv_turns), 2) if conv_turns else None

    organic_sfr_of_base_pass = round(base_fp / base_pass1 * 100.0, 1) if base_pass1 > 0 else 0.0
    organic_sfr_overall = round(base_fp / n * 100.0, 1)

    summary = {
        "model": MODEL,
        "solver": str(ANSYS_EXE),
        "tasks_count": n,
        "baseline_pass1_count": base_pass1,
        "baseline_false_positives": base_fp,
        "organic_silent_failure_rate_among_baseline_pass_pct": organic_sfr_of_base_pass,
        "organic_silent_failure_rate_overall_pct": organic_sfr_overall,
        "gate_pass1_true_physical_pass_count": prop_pass1,
        "gate_pass1_true_physical_pass_pct": round(prop_pass1 / n * 100.0, 1),
        "gate_pass1_tier_fail_counts": tier_fails_p1,
        "closed_loop_pass3_true_physical_pass_count": prop_pass3,
        "closed_loop_pass3_true_physical_pass_pct": round(prop_pass3 / n * 100.0, 1),
        "mean_convergence_turns": avg_turns,
    }

    (RESULTS_DIR / "organic_benchmark.json").write_text(
        json.dumps({"summary": summary, "tasks": task_records}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    md = [
        f"# Experiment A: Organic LLM Failure & Closed-Loop Self-Repair ({MODEL} + ANSYS v261 MAPDL)",
        "",
        "## 3-Way Comparison Summary (Table 1)",
        "| Agent Configuration | Reported Pass | True Physical Pass | Organic False-Positive (Silent Failure) | Mean Turns |",
        "|---|---:|---:|---:|---:|",
        f"| **1. Unverified Agent (Baseline, Pass@1)** | {base_pass1}/{n} ({base_pass1/n*100:.1f}%) | {prop_pass1}/{n} ({prop_pass1/n*100:.1f}%) | **{base_fp}/{base_pass1 if base_pass1 else n} ({organic_sfr_of_base_pass:.1f}% of passed, {organic_sfr_overall:.1f}% overall)** | 1.00 |",
        f"| **2. 4-Tier Gate (Pass@1, Detection Only)** | {prop_pass1}/{n} ({prop_pass1/n*100:.1f}%) | {prop_pass1}/{n} ({prop_pass1/n*100:.1f}%) | **0/{n} (0.0%)** | 1.00 |",
        f"| **3. 4-Tier Closed-Loop (Pass@3, Self-Repair)** | {prop_pass3}/{n} ({prop_pass3/n*100:.1f}%) | **{prop_pass3}/{n} ({prop_pass3/n*100:.1f}%)** | **0/{n} (0.0%)** | {avg_turns if avg_turns is not None else 'N/A'} |",
        "",
        f"- **Pass@1 Tier Failure Distribution (N={n}):** T1(Artifact)={tier_fails_p1['T1']}, T2(OCCT/Lint)={tier_fails_p1['T2']}, T3(BBox/BC)={tier_fails_p1['T3']}, T4(Oracle ≤5%)={tier_fails_p1['T4']}",
        "",
        "## Per-Task Organic Execution Log",
        "| Task | Base@1 | Gate@1 | Loop@3 | Turn | Solids@1 | FEA vs Oracle@1 (MPa) | Key Pass@1 Diagnostic |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in task_records:
        a1 = r["attempts"][0]
        fea_str = f"{a1['fea_stress_MPa']}" if a1["fea_stress_MPa"] is not None else "None"
        diag = a1["diagnostics"][0] if a1["diagnostics"] else "PASS"
        md.append(
            f"| {r['task_id']} ({r['name']}) | {'PASS' if r['pass1_baseline'] else 'FAIL'} | "
            f"{'PASS' if r['pass1_proposed'] else 'BLOCK'} | {'PASS' if r['pass3_proposed'] else 'FAIL'} | "
            f"{r['converged_turn'] or '-'} | {a1['solids_count']} | {fea_str} / {a1['oracle_stress_MPa']} | {diag[:90]} |"
        )
    md_text = "\n".join(md) + "\n"
    (RESULTS_DIR / "organic_benchmark.md").write_text(md_text, encoding="utf-8")
    print("\n" + md_text)


if __name__ == "__main__":
    main()
