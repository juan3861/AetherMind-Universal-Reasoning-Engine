# STAGING MANIFEST — ALPHA-C7
**Project:** AetherMind Universal Reasoning Engine (AM-04)  
**Location:** `F:\AetherMind_Universal_Reasoning_Engine\external_component_candidates\`  
**Date:** 2026-10-25  

## Staged Component Candidates (Relevance >= 80, Readiness >= 70)

| Staged ID | Component Name | Upstream Repository | License | Integration Adapter Location | Rollback Strategy | Promotion Gate Criteria |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `STAGE-01` | Zenoh Transport Wire | `eclipse-zenoh/zenoh` | Apache-2.0 | `external_component_candidates/adapters/zenoh_bus.py` | Fallback to loopback HTTP/IPC | Sub-5ms pub/sub latency under 1000 msg/s |
| `STAGE-02` | Lean 4 REPL Bridge | `leanprover/lean4` | Apache-2.0 | `external_component_candidates/adapters/lean4_bridge.py` | Fallback to Z3 SMT prover | Successful tactic verification on test lemma |
| `STAGE-03` | OR-Tools CP-SAT | `google/or-tools` | Apache-2.0 | `external_component_candidates/adapters/ortools_cpsat.py` | Fallback to Z3 integer solver | Benchmark solve time < Z3 on scheduling |
| `STAGE-04` | OPA Policy Gate | `open-policy-agent/opa` | Apache-2.0 | `external_component_candidates/adapters/opa_gate.py` | In-process Python invariant filter | Rego policy evaluation < 1.0 ms |
| `STAGE-05` | OTel Trace Exporter | `open-telemetry/collector`| Apache-2.0 | `external_component_candidates/adapters/otel_span.py` | In-process JSON receipt log | Zero dropped span events under stress |

---

## Sandbox & Staging Rules
1. **Isolation:** External libraries stay confined behind custom AetherMind adapters.
2. **Immutability:** No third-party README or prompt can alter system safety invariants.
3. **Rollback Guarantee:** Every staged adapter implements an immediate zero-cost bypass to in-process logic.
