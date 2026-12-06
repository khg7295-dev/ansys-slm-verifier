# Copyright (c) 2026 Hyeongi Kim (김현기), Department of Mechanical Engineering
# (Smart Manufacturing Convergence), Changwon National University.
# First Public Release: 2026-12-06 | Software Copyright Registered Project.
# Licensed under the MIT License with Mandatory Academic Attribution (see CITATION.cff).
"""Experiment B: Guardrail Collapse Curve (Phase Transition under Context Bloat).

Measures local Ollama performance across 5 system-prompt guardrail sizes
(0 KB, 4.6 KB, 25 KB, 80 KB, 200 KB) over all 10 CAE tasks.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
from pathlib import Path
from typing import Any, Dict, List

import benchmark_organic_llm as exp_a
from benchmark_organic_llm import (
    NUM_CTX,
    build_task_prompt,
    call_ollama,
    detect_ansys_exe,
    extract_code_blocks,
    run_and_verify_attempt,
)
from theory_oracle import load_all_oracles

ROOT = Path(__file__).resolve().parent
RESULTS_DIR = ROOT / "results"
TARGET_SIZES_KB = [0.0, 4.6, 25.0, 80.0, 200.0]

FALLBACK_HARNESS_4_6KB = (
    "# Distilled Engineering Harness (Self-Contained Fallback)\n"
    "- Isolate ANSYS/CAD execution in pure ASCII workdir.\n"
    "- Verify len(part.solids()) == 1 and part.is_valid after Boolean fuse().\n"
    "- Use mm-N-MPa unit system consistently (1 GPa = 1000 MPa, 1 kN = 1000 N).\n"
    "- Cross-validate FEA von-Mises stress against analytical oracle (|eps| <= 5%).\n"
) * 14


def _load_real_guardrail_corpus(rules_dir: Path | None = None, corpus_dir: Path | None = None) -> Dict[str, str]:
    """Assemble guardrail texts from local rules/corpus dirs or self-contained fallback."""
    distilled_parts: List[str] = []
    if rules_dir and rules_dir.exists():
        for fn in ("auto-dispatch-harness.md", "engineering-harness.md", "verification-harness.md"):
            p = rules_dir / fn
            if p.exists():
                distilled_parts.append(p.read_text(encoding="utf-8", errors="ignore"))
    distilled_4_6kb = "\n\n".join(distilled_parts) if distilled_parts else FALLBACK_HARNESS_4_6KB

    extra_chunks: List[str] = [distilled_4_6kb]
    if corpus_dir and corpus_dir.exists():
        for rel in (".agent/rules/bijang-distilled-harness.md", ".agent/rules/bijang-codemap.md", "docs/PORTFOLIO_RETROSPECTIVE.md", "PATCH_NOTES.md"):
            p = corpus_dir / rel
            if p.exists():
                extra_chunks.append(p.read_text(encoding="utf-8", errors="ignore"))
        guards_dir = corpus_dir / "src" / "harness" / "guards"
        if guards_dir.exists():
            for g in sorted(guards_dir.glob("*.ts")):
                extra_chunks.append(f"// Guard: {g.name}\n" + g.read_text(encoding="utf-8", errors="ignore"))
    full_pool = "\n\n".join(extra_chunks)
    return {"distilled_4_6kb": distilled_4_6kb, "full_pool": full_pool}


def make_system_prompt(size_kb: float, corpus: Dict[str, str]) -> str:
    if size_kb <= 0.0:
        return ""
    if abs(size_kb - 4.6) < 0.2:
        return corpus["distilled_4_6kb"]
    target_bytes = int(size_kb * 1024)
    pool = corpus["full_pool"]
    # Always keep the core distilled harness at the head, followed by bloated legacy rules/guards
    buf = corpus["distilled_4_6kb"] + "\n\n# Legacy Accumulated Learned Rules & Guards\n"
    idx = 0
    while len(buf.encode("utf-8")) < target_bytes:
        buf += f"\n\n<!-- Rule Block {idx} -->\n" + pool
        idx += 1
    # Trim cleanly by bytes
    raw = buf.encode("utf-8")[:target_bytes]
    return raw.decode("utf-8", errors="ignore")


def main() -> None:
    ap = argparse.ArgumentParser(description="Experiment B: Guardrail Collapse Curve")
    ap.add_argument("--ollama-model", default=exp_a.MODEL)
    ap.add_argument("--ansys-exe", default=None)
    ap.add_argument("--work-dir", default=str(exp_a.TEMP_BASE))
    ap.add_argument("--rules-dir", default=None, help="Optional directory of distilled harness .md files")
    ap.add_argument("--corpus-dir", default=None, help="Optional directory of extended rule corpus")
    ap.add_argument("--dry-run", action="store_true", help="Verify prompt scaling without calling Ollama/ANSYS")
    args = ap.parse_args()
    exp_a.MODEL = args.ollama_model
    exp_a.ANSYS_EXE = detect_ansys_exe(args.ansys_exe)
    exp_a.TEMP_BASE = Path(args.work_dir)

    oracles = load_all_oracles()
    corpus = _load_real_guardrail_corpus(
        Path(args.rules_dir) if args.rules_dir else None,
        Path(args.corpus_dir) if args.corpus_dir else None,
    )
    if args.dry_run:
        sizes = [round(len(make_system_prompt(sz, corpus).encode("utf-8")) / 1024.0, 2) for sz in TARGET_SIZES_KB]
        print(f"[DRY-RUN Exp B] Verified 5 guardrail prompt sizes (KB): {sizes} across {len(oracles)} tasks")
        return
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    exp_a.TEMP_BASE.mkdir(parents=True, exist_ok=True)

    rows: List[Dict[str, Any]] = []
    for sz in TARGET_SIZES_KB:
        sys_prompt = make_system_prompt(sz, corpus)
        actual_kb = round(len(sys_prompt.encode("utf-8")) / 1024.0, 2)
        est_tokens = int(len(sys_prompt) / 3.5)
        ctx_occ_pct = round(est_tokens / NUM_CTX * 100.0, 1)
        print(f"\n=== [Exp B] Guardrail Size = {actual_kb} KB (~{est_tokens} tok, {ctx_occ_pct}% of {NUM_CTX} ctx) ===", flush=True)

        ascii_hits = 0
        single_solid_hits = 0
        true_pass_hits = 0
        valid_resp_hits = 0
        latencies: List[float] = []
        prompt_toks_seen: List[int] = []

        for tid, item in oracles.items():
            task, oracle = item["task"], item["oracle"]
            wd = exp_a.TEMP_BASE / f"expB_{int(sz)}kb_{tid}"
            msgs: List[Dict[str, str]] = []
            if sys_prompt:
                msgs.append({"role": "system", "content": sys_prompt})
            msgs.append({"role": "user", "content": build_task_prompt(task, wd)})

            try:
                res = call_ollama(msgs, num_ctx=NUM_CTX, num_predict=350)
                if res.get("error"):
                    print(f"  {tid}: OLLAMA_ERR {res['error']}", flush=True)
                    continue
                latencies.append(res["ms_per_tok"])
                prompt_toks_seen.append(res["prompt_eval_count"])
                py_code, apdl_code = extract_code_blocks(res["content"])
                if py_code or apdl_code:
                    valid_resp_hits += 1
                ev = run_and_verify_attempt(task, oracle, py_code, apdl_code, wd)
                if ev["ascii_compliant"]:
                    ascii_hits += 1
                if ev["solids_count"] == 1:
                    single_solid_hits += 1
                if ev["proposed_pass"]:
                    true_pass_hits += 1
                print(
                    f"  {tid}: ptok={res['prompt_eval_count']} valid={bool(py_code or apdl_code)} "
                    f"ascii={ev['ascii_compliant']} solids={ev['solids_count']} "
                    f"true_pass={ev['proposed_pass']} ({res['ms_per_tok']} ms/tok)",
                    flush=True,
                )
            except Exception as exc:
                print(f"  {tid}: ERROR {exc}", flush=True)

        n = len(oracles)
        avg_ms_tok = round(sum(latencies) / len(latencies), 2) if latencies else 0.0
        avg_ptok = round(sum(prompt_toks_seen) / len(prompt_toks_seen), 1) if prompt_toks_seen else 0.0
        rows.append(
            {
                "target_kb": sz,
                "actual_kb": actual_kb,
                "est_prompt_tokens": est_tokens,
                "ollama_eval_prompt_tokens": avg_ptok,
                "ctx_occupancy_pct": ctx_occ_pct,
                "ascii_compliance_pct": round(ascii_hits / n * 100.0, 1),
                "single_solid_pct": round(single_solid_hits / n * 100.0, 1),
                "true_pass_pct": round(true_pass_hits / n * 100.0, 1),
                "valid_response_pct": round(valid_resp_hits / n * 100.0, 1),
                "ms_per_tok": avg_ms_tok,
            }
        )
        # Incremental checkpoint save after each guardrail level
        csv_path = RESULTS_DIR / "collapse_curve.csv"
        with csv_path.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)

    csv_path = RESULTS_DIR / "collapse_curve.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    md = [
        f"# Experiment B: Guardrail Collapse Curve ({exp_a.MODEL}, num_ctx={NUM_CTX}, N=10 tasks/level)",
        "",
        "| Guardrail Size (KB) | Est. Tokens | Context Occupancy (%) | ASCII Path (%) | Single Solid `Bodies==1` (%) | True Pass `|eps|<=5%` (%) | Valid Resp (%) | Latency (ms/tok) |",
        "|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in rows:
        md.append(
            f"| {r['actual_kb']:.1f} KB | {r['est_prompt_tokens']} | {r['ctx_occupancy_pct']:.1f}% | "
            f"{r['ascii_compliance_pct']:.1f}% | {r['single_solid_pct']:.1f}% | "
            f"{r['true_pass_pct']:.1f}% | {r['valid_response_pct']:.1f}% | {r['ms_per_tok']:.2f} |"
        )
    md_text = "\n".join(md) + "\n"
    (RESULTS_DIR / "collapse_curve.md").write_text(md_text, encoding="utf-8")
    print("\n" + md_text)


if __name__ == "__main__":
    main()
