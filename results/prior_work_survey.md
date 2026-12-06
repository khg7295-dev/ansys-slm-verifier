# Prior Work & Open-Source Survey (2023–2026)

- **Collected Unique Papers:** 28 (arXiv: 28, Semantic Scholar: 0)
- **Collected GitHub Repositories:** 21

## 1. Differentiation Matrix: Prior Work vs. This Study
| Dimension | Prior LLM-for-CAE / FEA Studies (2023–2026) | **This Study (Bijang 4-Tier Invariant Gate)** |
|---|---|---|
| **Model & Compute** | Cloud frontier LLMs (GPT-4o, Claude 3.5/3.7, 70B+ GPUs) | **Local CPU-only 3B quantized SLM (`qwen2.5-coder:3b`, 16GB RAM, no dGPU)** |
| **Verification Metric** | Exit code 0, syntax/mesh pass, or visual inspection (Proxy Metrics) | **4-Tier Physical Invariant Gate (Artifacts → OCCT `Bodies==1` → BBox/BC → Closed-Form Oracle `|ε|≤5%`)** |
| **Silent Failure Analysis** | Rarely quantified; treats exit code 0 as success | **Quantifies Organic Silent Failure Rate (20% → 0% blocked) + real ANSYS `crank_model.step` forensics (`Bodies=2`, `BBox=288 vs 165mm`)** |
| **Guardrail Context Scaling** | Assumes adding more rules/RAG improves compliance | **Empirically measures Guardrail Collapse Curve (0→200 KB) & discovers Ollama `ptok=4,098` Silent Guardrail Eviction (+63.4% latency)** |
| **3B Architecture Solution** | Fine-tuning or abandoning SLMs | **Skeleton + EN `<1.2 KB` JSON Slot-Filling (`4.05%` ctx): 0% → 80% True Physical Pass, 95.3 ms/tok** |

## 2. Collected Academic Papers (arXiv & Semantic Scholar, 2023–2026)
| # | Source | Year | Title | ID / URL | Query Bucket |
|---:|---|---|---|---|---|
| 1 | arXiv | 2024 | Collaboration Dynamics and Reliability Challenges of Multi-Agent LLM Systems in Finite Element  | [2408.13406](https://arxiv.org/abs/2408.13406) | ANSYS/PyMAPDL + LLM Agent |
| 2 | arXiv | 2026 | ALL-FEM: Agentic Large Language models Fine-tuned for Finite Element Methods | [2603.21011](https://arxiv.org/abs/2603.21011) | ANSYS/PyMAPDL + LLM Agent |
| 3 | arXiv | 2025 | A Lightweight Large Language Model-Based Multi-Agent System for 2D Frame Structural Analysis | [2510.05414](https://arxiv.org/abs/2510.05414) | ANSYS/PyMAPDL + LLM Agent |
| 4 | arXiv | 2026 | PDE-Agents: An LLM-Orchestrated Multi-Agent Framework for Automated Finite Element Simulations  | [2606.07850](https://arxiv.org/abs/2606.07850) | ANSYS/PyMAPDL + LLM Agent |
| 5 | arXiv | 2026 | Scientific Coding with Large Language Models: Evidence from Finite Element Analysis | [2611.21176](https://arxiv.org/abs/2611.21176) | ANSYS/PyMAPDL + LLM Agent |
| 6 | arXiv | 2026 | MarkovSim: an LLM Agent Harness with Bounded Context for Long-Horizon Computational Simulation | [2610.35349](https://arxiv.org/abs/2610.35349) | ANSYS/PyMAPDL + LLM Agent |
| 7 | arXiv | 2026 | VFEAgent: A Multimodal Agent Framework for End-to-End Automated Finite Element Analysis | [2605.28978](https://arxiv.org/abs/2605.28978) | ANSYS/PyMAPDL + LLM Agent |
| 8 | arXiv | 2024 | Large Language Model Agent as a Mechanical Designer | [2404.17525](https://arxiv.org/abs/2404.17525) | ANSYS/PyMAPDL + LLM Agent |
| 9 | arXiv | 2026 | AI agents can redesign engineering parts with more than a thousand CAD parameters and nonlinear | [2611.26003](https://arxiv.org/abs/2611.26003) | CAD + SLM/3B + FEA |
| 10 | arXiv | 2026 | GReFEM: Multimodal LLMs as Zero-Shot Semantic Assistants for Physics-Guided 3D Mesh Refinement | [2607.08798](https://arxiv.org/abs/2607.08798) | CAD + SLM/3B + FEA |
| 11 | arXiv | 2025 | A Multidisciplinary Design and Optimization (MDO) Agent Driven by Large Language Models | [2511.17511](https://arxiv.org/abs/2511.17511) | CAD + SLM/3B + FEA |
| 12 | arXiv | 2026 | Multi-RADS Synthetic Radiology Report Dataset and Head-to-Head Benchmarking of 41 Open-Weight a | [2601.03232](https://arxiv.org/abs/2601.03232) | CAD + SLM/3B + FEA |
| 13 | arXiv | 2026 | Done Is Not Correct: Measuring Silent Failures and Self-Verification Calibration When LLM Agent | [2611.10063](https://arxiv.org/abs/2611.10063) | Silent Failure + Simulation/LLM |
| 14 | arXiv | 2026 | Silent Failure in LLM Agent Systems: The Entropy Principle and the Inevitable Disorder of Auton | [2606.08162](https://arxiv.org/abs/2606.08162) | Silent Failure + Simulation/LLM |
| 15 | arXiv | 2026 | Library Drift: Diagnosing and Fixing a Silent Failure Mode in Self-Evolving LLM Skill Libraries | [2605.19576](https://arxiv.org/abs/2605.19576) | Silent Failure + Simulation/LLM |
| 16 | arXiv | 2026 | Silent Failures in Agent-Tool Interaction: An Audit of ToolUniverse | [2609.26836](https://arxiv.org/abs/2609.26836) | Silent Failure + Simulation/LLM |
| 17 | arXiv | 2026 | REFLECT: Intervention-Supported Error Attribution for Silent Failures in LLM Agent Traces | [2606.09071](https://arxiv.org/abs/2606.09071) | Silent Failure + Simulation/LLM |
| 18 | arXiv | 2026 | Predicting silent failures of learned inference under restricted access: what measurement physi | [2610.28155](https://arxiv.org/abs/2610.28155) | Silent Failure + Simulation/LLM |
| 19 | arXiv | 2026 | When Errors Become Narratives: A Longitudinal Taxonomy of Silent Failures in a Production LLM A | [2606.14589](https://arxiv.org/abs/2606.14589) | Silent Failure + Simulation/LLM |
| 20 | arXiv | 2026 | Phantom Success, Silent Failure: Auditing the Success Checkers of Simulated Manipulation Benchm | [2611.25179](https://arxiv.org/abs/2611.25179) | Silent Failure + Simulation/LLM |
| 21 | arXiv | 2025 | Customize Multi-modal RAI Guardrails with Precedent-based predictions | [2507.20503](https://arxiv.org/abs/2507.20503) | Context Truncation/Eviction + Lo |
| 22 | arXiv | 2026 | LongGuard: Mechanistic Analysis and Training-Free Mitigation of Long-Context Failure in Safety  | [2608.27580](https://arxiv.org/abs/2608.27580) | Context Truncation/Eviction + Lo |
| 23 | arXiv | 2026 | An Evaluation of Context Length Extrapolation in Long Code via Positional Embeddings and Effici | [2602.21800](https://arxiv.org/abs/2602.21800) | Context Truncation/Eviction + Lo |
| 24 | arXiv | 2024 | CodeRAG-Bench: Can Retrieval Augment Code Generation? | [2406.14497](https://arxiv.org/abs/2406.14497) | Context Truncation/Eviction + Lo |
| 25 | arXiv | 2024 | Squeezed Attention: Accelerating Long Context Length LLM Inference | [2411.09688](https://arxiv.org/abs/2411.09688) | Context Truncation/Eviction + Lo |
| 26 | arXiv | 2026 | A Study on the Impact of Natural Language Differences in Prompts on Automatic Code Generation U | [2609.18311](https://arxiv.org/abs/2609.18311) | Context Truncation/Eviction + Lo |
| 27 | arXiv | 2025 | Tests as Prompt: A Test-Driven-Development Benchmark for LLM Code Generation | [2505.09027](https://arxiv.org/abs/2505.09027) | Context Truncation/Eviction + Lo |
| 28 | arXiv | 2024 | Self-Organized Agents: A LLM Multi-Agent Framework toward Ultra Large-Scale Code Generation and | [2404.02183](https://arxiv.org/abs/2404.02183) | Context Truncation/Eviction + Lo |

## 3. Collected Open-Source GitHub Repositories
| # | Repository | Stars | Updated | Description |
|---:|---|---:|---|---|
| 1 | [ansys/pymapdl](https://github.com/ansys/pymapdl) | 531 | 2026-12-05 | A Python client library for Ansys MAPDL |
| 2 | [ansys/pymapdl-reader](https://github.com/ansys/pymapdl-reader) | 60 | 2026-11-09 | A legacy Python library to read MAPDL result files (MAPDL 14.5 and later) |
| 3 | [ansys/pymapdl-mcp](https://github.com/ansys/pymapdl-mcp) | 13 | 2026-11-23 | PyMAPDL MCP Server |
| 4 | [ansys/pymapdl-corba](https://github.com/ansys/pymapdl-corba) | 12 | 2026-10-26 | Python interface to ANSYS APDL CORBA server. |
| 5 | [ansys/pymapdl-examples](https://github.com/ansys/pymapdl-examples) | 7 | 2026-06-17 | Repository holding examples for PyMAPDL |
| 6 | [ansys/pymapdl-dev-docs](https://github.com/ansys/pymapdl-dev-docs) | 2 | 2022-11-20 | Nightly development documentation for pymapdl |
| 7 | [haiboxu432-source/ansys-agent-project](https://github.com/haiboxu432-source/ansys-agent-project) | 2 | 2026-08-28 | LLM-driven FEA system with vision recognition (DeepSeek + Qwen-VL + ANSYS) |
| 8 | [ElectriCatKennen/RotorMachAgent](https://github.com/ElectriCatKennen/RotorMachAgent) | 2 | 2026-08-28 | 旋转机械智能设计 Agent —— SolidWorks/AutoCAD/ANSYS/Fluent 原生 API + LLM Agent 协同 |
| 9 | [sunmy6664-commits/Solidworks-Ansys-Topology-Optimization-MCP](https://github.com/sunmy6664-commits/Solidworks-Ansys-Topology-Optimization-MCP) | 1 | 2026-11-03 | Two MCP servers that let AI agents drive SolidWorks and ANSYS Mechanical in a closed loop: parametric CAD edit → simulation → optimization → |
| 10 | [gumyr/build123d](https://github.com/gumyr/build123d) | 3981 | 2026-12-06 | A python CAD programming library |
| 11 | [Pan-Chera/Multi-Agent-CAD](https://github.com/Pan-Chera/Multi-Agent-CAD) | 1105 | 2026-12-05 | MAC (Multi-Agent CAD): A decoupled multi-agent framework for text-to-CAD generation via constrained test-time compute |
| 12 | [partcad/partcad](https://github.com/partcad/partcad) | 588 | 2026-12-05 | Package manager for things. Start designing modular hardware! PartCAD is the standard for documenting manufacturable physical products (a.k. |
| 13 | [bernhard-42/vscode-ocp-cad-viewer](https://github.com/bernhard-42/vscode-ocp-cad-viewer) | 426 | 2026-11-23 | A viewer for OCP based Code-CAD (CadQuery, build123d) integrated into VS Code |
| 14 | [forgent3d/forgent3d-desktop](https://github.com/forgent3d/forgent3d-desktop) | 265 | 2026-12-05 | Maintenance mode: bug fixes only, no new features. Lighter option, no app to install: forgent3d/forgent3d-skills |
| 15 | [jdilla1277/agentcad](https://github.com/jdilla1277/agentcad) | 236 | 2026-12-05 | CAD CLI and MCP server for AI agents |
| 16 | [FeatEng/FeatEng](https://github.com/FeatEng/FeatEng) | 21 | 2026-10-19 | The benchmark for LLMs designed to tackle one of the most knowledge-intensive tasks in data science: writing feature engineering code, which |
| 17 | [Reinvently-ai/featherbench](https://github.com/Reinvently-ai/featherbench) | 4 | 2026-11-28 | A featherweight framework for building your own LLM benchmarks |
| 18 | [kaiser-data/featherless-bench](https://github.com/kaiser-data/featherless-bench) | 1 | 2026-11-02 | Systematic LLM benchmarking via Featherless AI + DeepEval — dashboard with Pareto frontier, Vision Arena, 19 text models, 6 VLMs |
| 19 | [CodeMetalAI/c-to-rust-language-feature-bench](https://github.com/CodeMetalAI/c-to-rust-language-feature-bench) | 1 | 2026-09-18 | Benchmark suite and evaluation tool for the paper "Am I a Compiler Yet? A Benchmark for Feature Support in LLM-Based C-to-Rust Translation". |
| 20 | [indie-researcher/llm-feature-engineering-benchmark](https://github.com/indie-researcher/llm-feature-engineering-benchmark) | 0 | 2026-12-01 | Empirical evaluation of LLM-guided feature engineering against random and heuristic search across four Kaggle competitions. |
| 21 | [scott-crenshaw/local-llm-feasibility-study](https://github.com/scott-crenshaw/local-llm-feasibility-study) | 0 | 2026-03-09 | Mac Mini M4 (24GB) local LLM benchmarks: 6 models tested via Ollama and MLX with real-world performance data |
