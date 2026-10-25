"""
Master Strict Audit Suite for Universal Reasoning Gear
AetherMind Apotheosis Strict Empirical Auditor Standard (Zero Smoke / Exit 0)
"""

import sys
import os
import time

# Ensure package root and test dir are in path
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
ENGINE_ROOT = os.path.abspath(os.path.join(CURRENT_DIR, ".."))
if ENGINE_ROOT not in sys.path:
    sys.path.insert(0, ENGINE_ROOT)
if CURRENT_DIR not in sys.path:
    sys.path.insert(0, CURRENT_DIR)

from gear import UniversalReasoningGear
from core.contracts import ProblemIR, HypothesisNode, VariableType, InferenceMode
from test_varentropy import test_varentropy_quadrants
from test_unsat_core import test_sat_and_unsat_core
from test_abductive import test_abductive_diagnosis
from test_hyper_search import test_hyper_search_pruning
from test_cfg_grammar import test_cfg_grammar_validation
from test_causal_refutation import test_pearl_causal_refutation
from test_meta_cortex_stack import test_hipporag_pagerank, test_textgrad_backpropagation, test_openai_proxy_interceptor
from test_frontier_gears import (
    test_titans_ttt_memory,
    test_jepa_latent_predictor,
    test_blt_byte_patcher,
    test_differentiable_datalog,
    test_time_travel_checkpoint,
)


def run_e2e_gear_audit():
    print("\n--- INITIATING END-TO-END UNIVERSAL REASONING GEAR AUDIT ---")
    gear = UniversalReasoningGear()

    problem = ProblemIR(
        description="Complex resource allocation and safety invariant validation",
        variables={
            "cpu_allocated": VariableType.INTEGER,
            "gpu_allocated": VariableType.INTEGER,
            "power_budget": VariableType.INTEGER,
            "is_emergency_mode": VariableType.BOOLEAN,
        },
        premises=[
            "cpu_allocated >= 4",
            "gpu_allocated >= 1",
            "power_budget == 250",
            # Rule: Total power is cpu*20 + gpu*150. Must not exceed budget unless emergency mode
            "Implies(Not(is_emergency_mode), (cpu_allocated * 20 + gpu_allocated * 150) <= power_budget)",
            "is_emergency_mode == False",
        ],
    )

    # Candidate generator exploring trajectories
    def generator(node: HypothesisNode, prob: ProblemIR):
        if node.depth == 0:
            return [
                HypothesisNode(
                    node_id="plan_safe_low_profile",
                    mode=InferenceMode.DEDUCTIVE,
                    statement="Allocate 4 CPUs and 1 GPU (Power: 4*20 + 1*150 = 230W <= 250W)",
                    formal_expression="And(cpu_allocated == 4, gpu_allocated == 1)",
                    confidence=0.95,
                ),
                HypothesisNode(
                    node_id="plan_overload_violation",
                    mode=InferenceMode.DEDUCTIVE,
                    statement="Allocate 8 CPUs and 1 GPU (Power: 8*20 + 1*150 = 310W > 250W - Invariant Violation)",
                    formal_expression="And(cpu_allocated == 8, gpu_allocated == 1)",
                    confidence=0.85,
                ),
            ]
        elif node.node_id == "plan_safe_low_profile":
            return [
                HypothesisNode(
                    node_id="sub_proof_headroom",
                    mode=InferenceMode.DEDUCTIVE,
                    statement="Confirm 20W power headroom remains",
                    formal_expression="(power_budget - (cpu_allocated * 20 + gpu_allocated * 150)) == 20",
                    confidence=0.99,
                )
            ]
        return []

    envelope = gear.infer_problem(problem, generator)

    print(f"-> Trace ID: {envelope.trace_id}")
    print(f"-> Certificate ID: {envelope.certificate.certificate_id}")
    print(f"-> Certificate Status: {envelope.certificate.status}")
    print(f"-> Solver Backend: {envelope.certificate.solver_backend}")
    print(f"-> Duration: {envelope.policy_context.get('duration_ms')} ms")
    print(f"-> Valid Claims Derived: {envelope.claims}")

    assert envelope.certificate.status == "CERTIFIED_VALID"
    assert envelope.confidence >= 0.95
    assert len(envelope.claims) == 2
    assert "plan_overload_violation" in [h.node_id for h in envelope.hypotheses if h.is_pruned]
    print("[E2E_GEAR_AUDIT]: PASS. Formal proof certificate verified and sound.")


def main():
    t0 = time.perf_counter()
    print("================================================================================")
    print(" [AETHERMIND] UNIVERSAL REASONING GEAR - STRICT EMPIRICAL AUDITOR")
    print(" [DIMENSÃO EXCLUSIVA: LINHA DE RACIOCÍNIO PURA - 7 FASES SUPREMAS]")
    print("================================================================================")

    print("\n[PHASE 1/7]: Testing Thermodynamic Varentropy (Entropix Phase Space)...")
    test_varentropy_quadrants()

    print("\n[PHASE 2/7]: Testing Z3 Unsat-Core & MUS Pruning (Formal SMT)...")
    test_sat_and_unsat_core()

    print("\n[PHASE 3/7]: Testing Abductive Bayesian Diagnostic Engine (IBE)...")
    test_abductive_diagnosis()

    print("\n[PHASE 4/7]: Testing Hyper-Search DAG & O(1) Pruning (Non-Autoregressive)...")
    test_hyper_search_pruning()

    print("\n[PHASE 5/7]: Testing CFG Grammar & Pushdown Automata Sieve (Outlines)...")
    test_cfg_grammar_validation()

    print("\n[PHASE 6/7]: Testing Pearl Causal Hierarchy & Counterfactuals (DoWhy)...")
    test_pearl_causal_refutation()

    print("\n[PHASE 7/8]: Testing End-to-End Gear & Proof Certification...")
    run_e2e_gear_audit()

    print("\n[PHASE 8/9]: Testing Meta-Cortex OpenAI Proxy, HippoRAG 2 & TextGrad...")
    test_hipporag_pagerank()
    test_textgrad_backpropagation()
    test_openai_proxy_interceptor()

    print("\n[PHASE 9/9]: Testing Titans TTT, JEPA Latent Predictor, BLT Byte Patcher, Provenance Datalog & Time-Travel...")
    test_titans_ttt_memory()
    test_jepa_latent_predictor()
    test_blt_byte_patcher()
    test_differentiable_datalog()
    test_time_travel_checkpoint()

    total_time = round((time.perf_counter() - t0) * 1000.0, 2)
    print(f"\n================================================================================")
    print(f" ALL 9 PHASES PASSED WITH ZERO ERRORS in {total_time}ms.")
    print(" VERDICT: EMPIRICALLY AUDITED & APPROVED (STRICT AUDITOR EXIT 0)")
    print("================================================================================")
    sys.exit(0)


if __name__ == "__main__":
    main()
