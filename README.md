# Beyond Exit Code 0: Silent-Failure Benchmark & 4-Tier Physical Invariant Gate for Local 3B CAE/FEA Agents

[![CI](https://github.com/khg7295-dev/benchmark-silent-failure/actions/workflows/ci.yml/badge.svg)](https://github.com/khg7295-dev/benchmark-silent-failure/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.12+](https://img.shields.io/badge/Python-3.12+-3776AB.svg)](requirements.txt)
[![CAD: build123d](https://img.shields.io/badge/CAD-build123d%200.13-0d9488.svg)](https://github.com/gumyr/build123d)
[![Solver: ANSYS MAPDL](https://img.shields.io/badge/Solver-ANSYS%202026%20R1%20MAPDL-ffb703.svg)](https://mapdl.docs.pyansys.com/)

> **Author & Copyright:** **Hyunki Kim (김현기)**, Department of Mechanical Engineering (Smart Manufacturing Convergence), Changwon National University  
> **First Public Release:** `2026-12-06` · **Software Copyright Registered Project** · **License:** MIT License (with Mandatory Academic Attribution)

> [!IMPORTANT]
> **Mandatory Academic & Commercial Attribution Notice:**  
> Any academic paper, benchmark study, technical report, or commercial evaluation utilizing this codebase, 10-task CAE dataset, analytical oracles, or the **4-Tier Physical Invariant Verification Gate** architecture **MUST** cite this work (`kim2026silentfailure` in [CITATION.cff](CITATION.cff)):
> ```bibtex
> @misc{kim2026silentfailure,
>   title={Beyond Exit Code 0: Quantifying Silent Failures, Guardrail Context Eviction, and Skeleton Slot-Filling for Local 3B CAE/FEA Agents},
>   author={Kim, Hyunki},
>   affiliation={Department of Mechanical Engineering (Smart Manufacturing Convergence), Changwon National University},
>   year={2026},
>   month={December},
>   howpublished={\url{https://github.com/khg7295-dev/benchmark-silent-failure}}
> }
> ```

---

## Key Contributions & Headline Results (N = 110 Live Runs on Local `qwen2.5-coder:3b` + ANSYS v261)

| Experiment / Architecture | Prompt (`ptok` / % of 8192) | Single-Solid `Bodies==1` | ANSYS `.rst` Converged | True Physical Pass (`\|ε\| ≤ 5%`) | Organic Silent Failure (FPR) | Decode Latency |
|---|---|---:|---:|---:|---:|---:|
| **Exp A:** Free-Form 3B (`Pass@3`) | Multi-turn | 0/10 (0%) | 0/10 (0%) | **0/10 (0%)** | 0% | ~115.0 ms/tok |
| **Exp B:** 4.6 KB Korean Harness | 2,173 (26.5%) | 1/10 (10%) | 0/10 (0%) | **0/10 (0%)** | 0% | 133.6 ms/tok |
| **Exp B:** 25–200 KB Bloated Harness | **4,098 (50% clip)** | 0/10 (0%) | 0/10 (0%) | **0/10 (0%)** | 0% | 156–172 ms/tok |
| **Exp C:** Baseline Proxy (`Pass@1`) | 332 (4.05%) | 10/10 (100%) | 10/10 (100%) | 8/10 (80%) | **2/10 (20.0% FP)** | 95.3 ms/tok |
| **Exp C:** **Proposed 4-Tier Gate** | **332 (4.05%)** | **10/10 (100%)** | **10/10 (100%)** | **8/10 (80%)** | **0/10 (0.0% FP)** | **95.3 ms/tok** |

### Figure 1: Guardrail Collapse Curve (Experiment B)
![Figure 1: Guardrail Collapse Curve](results/fig1_collapse_curve.png)

### Figure 2: Architecture Breakthrough on Local 3B Model (Experiment C vs. A/B)
![Figure 2: Architecture Breakthrough](results/fig2_architecture_breakthrough.png)

---

## Quick Reproduction (Zero-License Dry-Run & Full ANSYS Execution)

### 1. Instant Verification Without ANSYS or Ollama (CI / Third-Party)
```bash
pip install -r requirements.txt pytest

# Run automated unit tests (4-Tier Gate, T03 unit error block, T09 mesh SCF block, T02 0.002% oracle)
pytest tests/test_pipeline.py -v

# Dry-run Experiment C 4-Tier Gate without ANSYS or Ollama
python benchmark_closed_loop_json.py --dry-run
```

### 2. Full Local Reproduction (Ollama + ANSYS MAPDL)
```bash
# Optional overrides: --ansys-exe <path>, --work-dir <ascii_path>, --ollama-model <tag>
python benchmark_closed_loop_json.py --ollama-model qwen2.5-coder:3b --work-dir C:\temp_ansys
python plot_paper_figures.py
```

---

## Mandatory Citation (BibTeX)
```bibtex
@misc{kim2026silentfailure,
  title={Beyond Exit Code 0: Quantifying Silent Failures, Guardrail Context Eviction, and Skeleton Slot-Filling for Local 3B CAE/FEA Agents},
  author={Kim, Hyunki},
  affiliation={Department of Mechanical Engineering (Smart Manufacturing Convergence), Changwon National University},
  year={2026},
  month={December},
  howpublished={\url{https://github.com/khg7295-dev/benchmark-silent-failure}}
}
```
