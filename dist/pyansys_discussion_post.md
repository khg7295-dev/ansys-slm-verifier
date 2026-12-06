# [Show and Tell] Beyond Exit Code 0: 4-Tier Physical Invariant Gate & 80% True Physical Pass on a CPU-Only Local 3B Model + Headless ANSYS MAPDL

Hi PyAnsys community! 👋

I am sharing an open-source benchmark suite and verification architecture built around **ANSYS Mechanical APDL (2026 R1)** + **`build123d` (OCCT)** + **local CPU-only 3B Ollama (`qwen2.5-coder:3b`)**:  
🔗 **Repository:** https://github.com/khg7295-dev/ansys-slm-verifier  
📦 **Code & Benchmark DOI (Zenodo):** https://doi.org/10.5281/zenodo.24886015  
📄 **Preprint Paper DOI (Zenodo):** https://doi.org/10.5281/zenodo.24886029  
👤 **Author:** Hyeongi Kim, Dept. of Mechanical Engineering (Smart Manufacturing Convergence), Changwon National University (Released: 2026-12-06)

---

### Why We Built This: The "Exit Code 0" Silent Failure Trap in LLM-Driven FEA

When evaluating LLM agents on ANSYS MAPDL / Workbench workflows, checking `exit_code == 0` or `"SUCCESS"` in logs misses catastrophic engineering errors. In a real ANSYS 2026 R1 crank-arm run, both SpaceClaim and Workbench logged `SUCCESS`, yet direct OCCT inspection revealed:
- **Unmerged multi-body CAD (`Bodies = 2`)** instead of 1 fused solid
- **Reversed shaft extrusion (`BBox.X = 288.0 mm` vs. spec `165.0 mm`, +74.5% error)**
- **Missing `Update()` / `EvaluateAllResults()`**, leaving **zero `file.rst`** results on disk

We also discovered two critical bottlenecks when running local 3B models via Ollama (`num_ctx=8192`):
1. **Free-form script generation fails at the API floor** (`0/30` executable CAD/MAPDL runs across 10 tasks × 3 turns).
2. **Guardrail Context Eviction:** Scaling system-prompt rules from `0 KB -> 200 KB` hits Ollama's hard `ptok = 4,098` token clipping ceiling at `>= 25 KB`, silently evicting engineering guardrails while increasing decode latency by **+63.4% (`105.3 -> 172.0 ms/tok`)**.

---

### Our Solution: Skeleton + 430 B EN JSON Slot-Filling + 4-Tier Physical Invariant Gate

1. **Deterministic `build123d` + ANSYS MAPDL Skeletons:** Keep validated APDL/CAD API templates in Python (e.g., `PRESOL,S,PRIN` / `PRNSOL,S,PRIN`, `BEAM188` section axis alignment) and restrict the 3B model to a **430 B English JSON slot-filling schema (`4.05%` context occupancy)**.
2. **4-Tier Physical Invariant Gate:**
   - **T1:** `.step` & `.rst` artifact existence (`size > 0`)
   - **T2:** OCCT B-Rep topology (`len(solids()) == 1`, `is_valid`) + zero MAPDL `*** ERROR ***`
   - **T3:** Bounding-box & ASCII workdir / BC consistency
   - **T4:** Closed-form solid mechanics oracle cross-validation (`|ε| <= 5%` across 10 canonical tasks: crank arm, cantilever, torsion shaft, 3-section stepped beam, thin/thick Lamé vessels, thermal bar, plate with circular hole)

### Empirical Results (110 Live Runs on CPU-Only i7-1165G7 / 16GB RAM)

| Architecture | Prompt (`ptok`) | `Bodies==1` | ANSYS `.rst` | True Physical Pass (`\|ε\| ≤ 5%`) | Organic Silent Failure (FPR) | Latency |
|---|---:|---:|---:|---:|---:|---:|
| Exp A: Free-Form 3B (`Pass@3`) | Multi-turn | 0% | 0% | **0/10 (0%)** | 0% | ~115 ms/tok |
| Exp B: 4.6 KB Korean Harness | 2,173 (26.5%) | 10% | 0% | **0/10 (0%)** | 0% | 133.6 ms/tok |
| Exp C: Baseline Proxy (`Pass@1`) | 332 (4.05%) | 100% | 100% | 8/10 (80%) | **20.0% FP** | 95.3 ms/tok |
| **Exp C: 4-Tier Gate (Ours)** | **332 (4.05%)** | **100%** | **100%** | **8/10 (80%)** | **0.0% FP** | **95.3 ms/tok** |

- Even on the 2 organic failures (`T03`: `250 N·m -> 250` 1000x unit-conversion anchoring; `T09`: `5.52%` circular-hole $K_t$ mesh under-resolution), the Baseline falsely passed both (**20% Organic SFR**) while the 4-Tier Gate blocked **100%** of them.
- Includes `--dry-run` mode and `pytest tests/test_pipeline.py` so anyone can verify the 4-Tier Gate without an ANSYS license!

Feedback from PyMAPDL / `pymapdl-mcp` maintainers and CAE automation researchers is very welcome!
