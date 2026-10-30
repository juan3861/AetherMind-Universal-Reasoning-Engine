# ACCEPTANCE CONTRACT — PROTOCOL ALPHA-C10
**Project:** AetherMind Universal Reasoning Engine (AM-04 / Meta-Cortex)  
**Root Path:** `F:\AetherMind_Universal_Reasoning_Engine`  
**Protocol Version:** ALPHA-C10.1 (Evidence-Optimal Engineering)  
**Authority Hierarchy:** Platform Security > Scope Authorization > Acceptance Contract > Critical Gates > Empirical Evidence > Optimization > Style  
**Active Mode:** `SINGLE_AGENT_WITH_EXECUTION` (Autonomous Builder) + `REAL_MULTI_AGENT` (Isolated Hostile Subagent Auditor)  
**Source Commit Baseline:** `d0437da`  
**Date:** 2026-10-30  

---

## 1. Scope Boundaries & Prohibited Operations

### In-Scope (Reasoning & Inference Line AM-04):
1. **Core Neuro-Symbolic Engine (22 Gears):** SMT assumption tracking (Z3), Minimal Unsat Core (MUS) pruning, Entropix varentropy phase navigation, abductive IBE, Pearl causal counterfactuals, CFG pushdown automata (Outlines), GenPRM verification, HippoRAG 2 memory, TextGrad textual backprop, Titans TTT plasticity, JEPA energy, BLT byte patching, Scallop differentiable Datalog, LangGraph time-travel, OR-Tools CP-SAT, Lean 4 theorem prover & AutoPlay curriculum, Zenoh zero-copy wire, AVX2 SIMD kernel & SHM IPC, HoTT manifold, Landauer reversible memory, and Vulkan Radeon Zero-CUDA compute accelerator.
2. **Native Model Context Protocol (MCP) Server:** Standard JSON-RPC stdio MCP server exposing HippoRAG 2 associative memory tools (`hippo_ingest_proposition`, `hippo_query_associations`, `hippo_get_subgraph_stats`) for pluggable IDE integration (Cline, Roo Code, Codex).
3. **Meta-Cortex Proxy Deliberative Loop:** Iterative TextGrad textual gradient descent (TGD) in `proxy/meta_cortex_proxy.py` driven by SMT and GenPRM feedback.
4. **Four-Tier Dynamic Evaluation:** DEV, VALIDATION, SEALED FINAL, and DYNAMIC CANARY evaluations with verified benchmark discrimination (mutants must fail, reference must pass).
5. **Trace Verification & Pareto Frontier:** Evaluation of $Q$ (Quality), $F$ (Failures), $C$ (Compute/Memory), $L$ (Latency), $K$ (Operational Complexity), $P$ (Prompt/Payload size).

### Explicitly Prohibited Operations:
- Prohibited: Inclusion of proprietary NVIDIA CUDA binaries or dependencies (Strict Zero-CUDA mandate).
- Prohibited: Triumphalist claims without verifiable artifacts ("100%", "teto absoluto global", "AGI real", "exaustão da internet").
- Prohibited: Open-loop unverified RPA or simulated execution (No technical theater).
- Prohibited: Reclassifying UNKNOWN as PASS without physical test receipts.
- Prohibited: Reusing final sealed holdouts in DEV or validation prompts.

---

## 2. Requirements Specification with Unique Identifiers

### Functional Requirements (FR-C10)
- `FR-C10-01`: **HippoRAG Native MCP Server:** Provide standard MCP JSON-RPC protocol over stdio for associative semantic memory.
- `FR-C10-02`: **TextGrad Proxy Deliberative Loop:** Iteratively refine reasoning and code solutions using natural language error gradients until formal consistency is reached or max steps are exhausted.
- `FR-C10-03`: **Benchmark Discrimination (Harness Validity):** The evaluation harness must fail on deliberately injected logical/AST mutants and pass on correct reference solutions, preventing `INVALID_EVAL`.
- `FR-C10-04`: **Four-Tier Evaluation Separation:** Strict isolation between DEV, VALIDATION, SEALED FINAL, and DYNAMIC CANARY test cases.
- `FR-C10-05`: **Trace Verification:** Record and verify execution trajectories (tool calls, state transitions, loop avoidance, error recovery).
- `FR-C10-06`: **Pareto Frontier & Non-Inferiority:** Document trade-offs across $(Q, F, C, L, K, P)$ with pre-registered non-inferiority margins ($\epsilon_Q = 0.05$).
- `FR-C10-07`: **Prompt & Module Ablation:** Verify that non-critical components can be ablated without violating safety or exceeding $\epsilon_Q$.

### Non-Functional Requirements (NFR-C10)
- `NFR-C10-01`: MCP server tool execution latency $< 20.0$ ms per associative query on 2,000-node graphs.
- `NFR-C10-02`: Deliberative TextGrad loop convergence in $\le 3$ iterations for correctable syntactic/semantic errors.
- `NFR-C10-03`: Zero race conditions or AST leaks in multi-threaded SMT solver invocations.
- `NFR-C10-04`: Strict physical test pass rate = 100% under `AetherMind_Strict_Auditor.py` (Exit Code 0).

---

## 3. Eliminatory Quality Gates (Hard Invariants)

1. **Gate G1 (Physical Execution & No Theater):** Every test and tool must physically execute on host hardware (AMD Radeon RX 580 / AVX2 x64, Windows, Python 3.11).
2. **Gate G2 (Benchmark Discrimination):** Negative mutant tests MUST fail with non-zero exit code or assertion error; reference tests MUST pass.
3. **Gate G3 (Soundness & Zero Syntax Escape):** Zero malicious AST escapes allowed through the CFG sieve; zero false proofs allowed when SMT detects contradiction.
4. **Gate G4 (Zero-CUDA Invariant):** 100% compliance with Vulkan SPIR-V and AVX2 CPU SIMD compute; zero CUDA DLLs imported.

---

## 4. Complexity Triage & Orchestration Budget

- **Task Classification:** `HIGH` (Crosses HTTP proxy, JSON-RPC MCP, SMT solver, graph memory, and iterative optimization).
- **Orchestration Architecture:** Minimal sufficient pipeline.
  - Builder: In-process implementation and local verification.
  - Evaluation: Automated 4-tier harness with mutant discrimination.
  - Hostile Auditor: Isolated subagent invocation for adversarial challenge.
- **Stop Condition:** Convergence of all 4 Quality Gates with pre-registered Pareto non-inferiority.
