# EXISTING CAPABILITY MAP — ALPHA-C7
**Project:** AetherMind Universal Reasoning Engine (AM-04)  
**Date:** 2026-10-25  

| ID | Capability Module | File Location | Key Class / Method | Operational Status | Verified Latency |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `CAP-01` | Cognitive Envelope & IR | `core/contracts.py` | `ProblemIR`, `ReasoningEnvelope` | ACTIVE / TESTED | < 0.1 ms |
| `CAP-02` | Thermodynamic Phase Navigator | `thermodynamics/varentropy.py` | `ThermodynamicPhaseNavigator` | ACTIVE / TESTED | 1.8 - 3.7 ms (128k) |
| `CAP-03` | Z3 SMT Assertion Tracker & MUS | `solvers/unsat_core_engine.py` | `UnsatCoreSolver`, `ScopedSolverSession` | ACTIVE / TESTED | 49 ms SAT / 29 ms MUS |
| `CAP-04` | Abductive Hypothesis Engine | `solvers/abductive_asp.py` | `AbductiveHypothesisEngine` | ACTIVE / TESTED | ~12 ms |
| `CAP-05` | CFG Pushdown Automata Sieve | `grammar/cfg_sieve.py` | `CFGGrammarSieve` | ACTIVE / TESTED | 34.3 us/expr |
| `CAP-06` | Pearl Causal Refutation Battery | `causal/pearl_refutation.py` | `PearlCausalEngine` | ACTIVE / TESTED | 46.3 ms |
| `CAP-07` | Non-Autoregressive DAG Search | `search/hyper_search.py` | `HyperSearchOrchestrator` | ACTIVE / TESTED | 118 ms (depth 6) |
| `CAP-08` | GenPRM & Proof Certifier | `verifier/gen_prm.py` | `GenerativeProcessRewardModel` | ACTIVE / TESTED | ~15 ms |
| `CAP-09` | HippoRAG 2 Memory | `memory/hippocampal_graph.py` | `HippocampalGraphMemory` | ACTIVE / TESTED | ~2.5 ms |
| `CAP-10` | TextGrad Natural Backpropagation | `optimization/textual_backprop.py` | `TextVariable`, `TextualOptimizer` | ACTIVE / TESTED | < 1.0 ms |
| `CAP-11` | Titans TTT Memory Layer | `learning/ttt_titans_memory.py` | `TitansTTTMemory` | ACTIVE / TESTED | 0.8 ms |
| `CAP-12` | JEPA Latent World Predictor | `latent/jepa_latent_predictor.py` | `JEPALatentPredictor` | ACTIVE / TESTED | 0.5 ms |
| `CAP-13` | BLT Dynamic Byte Entropy Patcher | `latent/blt_entropy_patcher.py` | `BLTBytePatcher` | ACTIVE / TESTED | 1.2 ms |
| `CAP-14` | Differentiable Datalog & Semirings | `solvers/differentiable_provenance.py`| `DifferentiableDatalogEngine` | ACTIVE / TESTED | 0.9 ms |
| `CAP-15` | Time-Travel Checkpoint & Rollback | `search/time_travel_checkpoint.py` | `TimeTravelEngine` | ACTIVE / TESTED | < 0.1 ms |
| `CAP-16` | OpenAI Reverse Proxy Server | `proxy/meta_cortex_proxy.py` | `MetaCortexProxy` (FastAPI) | ACTIVE / TESTED | ~18 ms overhead |
| `CAP-17` | Apotheosis V1 Cognitive Bridge | `src/.../engine_bridge.py` | `UniversalReasoningGear` | ACTIVE / TESTED | Direct Import |
