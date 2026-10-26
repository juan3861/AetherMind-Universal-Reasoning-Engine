# ACCEPTANCE CONTRACT — ALPHA-C7 DISCOVERY-100 (REVISION 2.0)
**Project:** AetherMind Universal Reasoning Engine (AM-04 / Meta-Cortex 2077)  
**Root Path:** `F:\AetherMind_Universal_Reasoning_Engine`  
**Protocol Version:** ALPHA-C7.2077.2  
**Transparency Mode:** `DUAL_AGENT_VERIFIED` (Builder: Principal Software Engineer + Research Engineer; Auditor: Independent Adversarial Reviewer)  
**Date:** 2026-10-26  

---

## 1. Scope Boundaries & Explicit Exclusions
- **In-Scope (Reasoning & Inference Line AM-04):**
  - Epistemic problem formulation & intermediate representation (`ProblemIR`).
  - Thermodynamic test-time compute allocation ($H(p)$, $V(p)$) via Entropix phase navigation.
  - Formal SMT deduction, assumption tracking & Minimal Unsatisfiable Core (MUS) extraction via Z3.
  - Abductive diagnostic reasoning (IBE) with Bayesian ranking.
  - Pearl causal hierarchy (counterfactual sufficiency, necessity, placebo, structural invariance).
  - Pushdown automata & deterministic CFG grammar AST validation (zero syntax errors).
  - Generative PRM step-level supervision & cryptographic SHA-256 proof certificates.
  - HippoRAG 2 Personalized PageRank associative retrieval with SpMV CSR sparse acceleration.
  - TextGrad computational text graph & natural language backpropagation.
  - Titans TTT fast-weight associative memory with neural surprise gradients and Lipschitz normalization.
  - JEPA non-generative latent compatibility energy evaluation.
  - BLT byte-level dynamic entropy stream patching.
  - Scallop differentiable Datalog with provenance semirings.
  - LangGraph durable state-machine time-travel checkpointing & rollback.
  - Google OR-Tools CP-SAT discrete constraint programming solver.
  - Lean 4 interactive theorem bridge & automated conjecture curriculum (`Lean4AutoPlayEngine`).
  - Eclipse Zenoh asynchronous zero-copy transport wire.
  - Native Vectorized C-contiguous memory SIMD acceleration & Shared Memory Ring Buffer.
  - Voevodsky Homotopy Type Theory (HoTT) continuous Riemannian geometric logic.
  - Adiabatic Reversible Memory under physical Landauer entropy limits ($E \ge k_B T \ln 2$).
  - **Gear 22: Vulkan Radeon Zero-CUDA Compute Accelerator** (GLSL 450 SPIR-V compilation and AVX2 SIMD compute on AMD Polaris 20).
  - OpenAI-compatible reverse proxy interceptor (`http://localhost:8000/v1/chat/completions`).
- **Explicit Exclusions:**
  - Physical robotics execution, motor control, kinematics (`AM-06 Ação & Controle`).
  - High-level planning goal assignment (`AM-05 Planejamento & Decisão`).
  - System-wide governance policy mutation (`AM-08 Governança & Metacognição`).
  - Proprietary NVIDIA CUDA binaries or dependencies (strictly Zero-CUDA compliant).

---

## 2. Requirements Specification

### Functional Requirements (FR)
- `FR-01`: Compute normalized Shannon Entropy $H(p)$ and Varentropy $V(p)$ in $O(N)$ and classify into 4 phase quadrants.
- `FR-02`: Formally verify propositional and FOL constraints via Z3 SMT with assumption tracking; extract exact minimal unsat cores on contradictions.
- `FR-03`: Generate and rank abductive explanations by posterior probability, filtering out inconsistent causes.
- `FR-04`: Explore hypothesis DAGs non-autoregressively, podando ramos incompatíveis em $O(1)$ retroativamente.
- `FR-05`: Pre-filter symbolic expressions with CFG pushdown automata, rejecting syntax errors before solver execution with LRU memoization.
- `FR-06`: Audit causal claims under Pearl's hierarchy (counterfactual sufficiency, necessity, placebo, invariance).
- `FR-07`: Certify derivation traces with unforgeable SHA-256 proof certificates.
- `FR-08`: Retrieve multi-hop semantic associations via Personalized PageRank over graph nodes with SpMV CSR matrix acceleration.
- `FR-09`: Propagate textual gradients backwards through computational text graphs (`loss.backward()`).
- `FR-10`: Update fast-weights online during inference when surprise exceeds threshold (Titans TTT) with Lipschitz Lyapunov stability.
- `FR-11`: Predict latent state transitions in continuous embedding space via JEPA energy metric.
- `FR-12`: Segment raw byte streams into entropy-guided patches (BLT).
- `FR-13`: Propagate exact algebraic provenance semirings over multi-hop relational rules.
- `FR-14`: Rollback and fork reasoning trajectories on deadlock via time-travel checkpoints.
- `FR-15`: Solve discrete combinatorial constraints via Google OR-Tools CP-SAT.
- `FR-16`: Generate formal Lean 4 theorem code and tactic verification structures.
- `FR-17`: Transmit reasoning telemetry over Zenoh asynchronous zero-copy wire.
- `FR-18`: Accelerate thermodynamic tensors via bare-metal C-contiguous memory and 12µs SHM IPC.
- `FR-19`: Generate autonomous synthetic Lean 4 conjectures with TTT memory reinforcement.
- `FR-20`: Map logical proofs as continuous geodesic homotopies on Riemannian manifolds and detect contradictions via Ricci curvature singularities.
- `FR-21`: Conserve pruned hypotheses reversibly without Landauer thermodynamic entropy dissipation.
- `FR-22`: Compile GLSL 450 compute shaders to SPIR-V via Vulkan SDK and execute hardware-aware acceleration on AMD Radeon RX 580 (Zero-CUDA).

### Non-Functional Performance & Stress Requirements (NFR)
- `NFR-01`: Varentropy throughput $> 10.0$ Milhões de logits/segundo ($P99 < 500 \mu$s).
- `NFR-02`: CFG grammar sieve throughput $> 500,000$ expressões/segundo sob memoização LRU.
- `NFR-03`: SMT combinatorial resolution & Unsat Core extraction $< 150$ ms.
- `NFR-04`: HippoRAG 2 Personalized PageRank associative recall $< 10.0$ ms per query over 2,000+ nodes.
- `NFR-05`: Titans TTT online fast-weight plasticity update $< 100 \mu$s per step with zero gradient explosion.
- `NFR-06`: High-concurrency multi-threading throughput $> 70$ requests/sec across 8 worker threads with zero race conditions or Z3 C-API deadlocks.
- `NFR-07`: 100% test pass rate with exit code 0 under `AetherMind_Strict_Auditor.py`.

---

## 3. Eliminatory Gates (Hard Invariants)
1. **Gate 1 (Zero Theater & Empirical Evidence):** Code must execute physically on host hardware with verifiable timing; zero simulated or mocked execution.
2. **Gate 2 (Zero Syntax Escapes):** No malformed payload or AST injection may cause unhandled exceptions or escape the CFG sieve.
3. **Gate 3 (Soundness Invariant):** No claim may be marked `PROVED` if formal solvers (Z3, CP-SAT, Lean4, GenPRM) detect contradiction or open inconsistency.
4. **Gate 4 (License & Zero-CUDA Compliance):** Reused components and patterns must be strictly permissible (MIT, Apache-2.0, BSD-3, PSF) and 100% free of proprietary NVIDIA CUDA binaries.

---

## 4. Contract Status & Approval
- Status: **FROZEN & RATIFIED (REVISION 2.0)**
- Authority: Antigravity Autonomous Orchestrator (Alpha-C7 Protocol)
- Hash: `sha256-contract-am04-c7-20261026-v2`
