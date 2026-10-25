# ACCEPTANCE CONTRACT — ALPHA-C7 DISCOVERY-100
**Project:** AetherMind Universal Reasoning Engine (AM-04 / Meta-Cortex 2077)  
**Root Path:** `F:\AetherMind_Universal_Reasoning_Engine`  
**Protocol Version:** ALPHA-C7.2077.1  
**Transparency Mode:** `SINGLE_AGENT_WITH_TOOLS` + `DUAL_AGENT_ADVERSARIAL_AUDITOR`  
**Date:** 2026-10-25  

---

## 1. Scope Boundaries & Explicit Exclusions
- **In-Scope (Reasoning & Inference Line AM-04):**
  - Epistemic problem formulation & intermediate representation (`ProblemIR`).
  - Thermodynamic test-time compute allocation ($H(p)$, $V(p)$).
  - Formal SMT deduction, assumption tracking & Minimal Unsatisfiable Core (MUS) extraction.
  - Abductive diagnostic reasoning (IBE) with Bayesian ranking.
  - Pearl causal hierarchy (sufficiency, necessity, placebo, structural invariance).
  - Pushdown automata & deterministic CFG grammar AST validation (zero syntax errors).
  - Generative PRM step-level supervision & cryptographic SHA-256 proof certificates.
  - HippoRAG 2 Personalized PageRank associative retrieval.
  - TextGrad computational text graph & natural language backpropagation.
  - Titans TTT fast-weight associative memory with neural surprise gradients.
  - JEPA non-generative latent compatibility energy evaluation.
  - BLT byte-level dynamic entropy stream patching.
  - Scallop differentiable Datalog with provenance semirings.
  - LangGraph durable state-machine time-travel checkpointing & rollback.
  - OpenAI-compatible reverse proxy interceptor (`http://localhost:8000/v1/chat/completions`).
- **Explicit Exclusions:**
  - Physical robotics execution, motor control, kinematics (`AM-06 Ação & Controle`).
  - High-level planning goal assignment (`AM-05 Planejamento & Decisão`).
  - System-wide governance policy mutation (`AM-08 Governança & Metacognição`).

---

## 2. Requirements Specification

### Functional Requirements (FR)
- `FR-01`: Compute normalized Shannon Entropy $H(p)$ and Varentropy $V(p)$ in $O(N)$ and classify into 4 phase quadrants.
- `FR-02`: Formally verify propositional and FOL constraints via Z3 SMT with assumption tracking; extract exact minimal unsat cores on contradictions.
- `FR-03`: Generate and rank abductive explanations by posterior probability, filtering out inconsistent causes.
- `FR-04`: Explore hypothesis DAGs non-autoregressively, podando ramos incompatíveis em $O(1)$ retroativamente.
- `FR-05`: Pre-filter symbolic expressions with CFG pushdown automata, rejecting syntax errors before solver execution.
- `FR-06`: Audit causal claims under Pearl's hierarchy (counterfactual sufficiency, necessity, placebo, invariance).
- `FR-07`: Certify derivation traces with unforgeable SHA-256 proof certificates.
- `FR-08`: Retrieve multi-hop semantic associations via Personalized PageRank over graph nodes.
- `FR-09`: Propagate textual gradients backwards through computational text graphs (`loss.backward()`).
- `FR-10`: Update fast-weights online during inference when surprise exceeds threshold (Titans TTT).
- `FR-11`: Predict latent state transitions in continuous embedding space via JEPA energy metric.
- `FR-12`: Segment raw byte streams into entropy-guided patches (BLT).
- `FR-13`: Propagate exact algebraic provenance semirings over multi-hop relational rules.
- `FR-14`: Rollback and fork reasoning trajectories on deadlock via time-travel checkpoints.
- `FR-15`: Expose OpenAI-compatible `/v1/chat/completions` reverse proxy on localhost.

### Non-Functional Performance & Stress Requirements (NFR)
- `NFR-01`: Varentropy over 128,000 vocab distribution in $< 5.0$ ms.
- `NFR-02`: CFG grammar sieve throughput $> 10,000$ expressions/sec.
- `NFR-03`: SMT 8-Queens combinatorial solve $< 150$ ms; Unsat Core extraction $< 100$ ms.
- `NFR-04`: Deep DAG search (depth 6, 4x branching) $< 500$ ms.
- `NFR-05`: Multi-confounder Pearl causal battery $< 150$ ms.
- `NFR-06`: Peak memory delta $< 25$ MB during stress.
- `NFR-07`: 100% test pass rate with exit code 0 under `AetherMind_Strict_Auditor.py`.

---

## 3. Eliminatory Gates (Hard Invariants)
1. **Gate 1 (Zero Theater):** Code must run physically on disk with measurable wall-clock timing; zero simulated execution.
2. **Gate 2 (Zero Syntax Escapes):** No invalid AST or uncaught exception may crash the engine or proxy.
3. **Gate 3 (Soundness Invariant):** No claim may be marked `PROVED` if Z3 or GenPRM returns inconsistency or open contradiction.
4. **Gate 4 (License Compliance):** Reused components and patterns must be strictly compatible (MIT, Apache-2.0, BSD-3, Python PSF).

---

## 4. Contract Status & Approval
- Status: **FROZEN & RATIFIED**
- Authority: Antigravity Autonomous Orchestrator (Alpha-C7 Protocol)
- Hash: `sha256-contract-am04-c7-20261025`
