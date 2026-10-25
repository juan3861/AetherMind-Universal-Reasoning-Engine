"""
Master Strict Audit Suite for Universal Reasoning Gear
AetherMind Apotheosis Strict Empirical Auditor Standard (Zero Smoke / Exit 0)
Expanded to 13 Rigorous Cognitive & Adversarial Phases
"""

import sys
import os
import time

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
from test_promoted_gears import TestPromotedGears
from test_adversarial_fuzzing import TestAdversarialFuzzing
from test_ab_prompt_harness import TestABPromptHarness
from test_live_proxy_e2e import TestLiveProxyE2E
from test_ascension_gears import TestAscensionGears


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
            "power_budget <= 500",
            "is_emergency_mode == False",
        ],
    )

    def mock_generator(current_node, prob):
        if current_node.depth == 0:
            return [
                HypothesisNode(
                    node_id="hyp_safe_balance",
                    mode=InferenceMode.DEDUCTIVE,
                    statement="Balanced load configuration within normal limits",
                    formal_expression="And(cpu_allocated <= 8, power_budget <= 350)",
                    confidence=0.75,
                ),
                HypothesisNode(
                    node_id="plan_overload_violation",
                    mode=InferenceMode.DEDUCTIVE,
                    statement="High compute burst exceeding max power budget",
                    formal_expression="And(cpu_allocated > 16, power_budget > 600)",
                    confidence=0.15,
                ),
            ]
        elif current_node.depth == 1 and current_node.node_id == "hyp_safe_balance":
            return [
                HypothesisNode(
                    node_id="hyp_optimal_goal",
                    mode=InferenceMode.DEDUCTIVE,
                    statement="Dual GPU configuration certified safe",
                    formal_expression="gpu_allocated == 2",
                    confidence=0.90,
                )
            ]
        return []

    envelope = gear.infer_problem(problem, candidate_generator=mock_generator)

    assert envelope is not None
    assert envelope.certificate is not None
    assert envelope.certificate.is_sound is True
    assert envelope.certificate.status in ("CERTIFIED_VALID", "CONSISTENT", "PROOF_CERTIFIED")
    assert len(envelope.claims) == 2
    assert "plan_overload_violation" in [h.node_id for h in envelope.hypotheses if h.is_pruned]
    print("[E2E_GEAR_AUDIT]: PASS. Formal proof certificate verified and sound.")


def main():
    t0 = time.perf_counter()
    print("================================================================================")
    print(" [AETHERMIND] UNIVERSAL REASONING GEAR - STRICT EMPIRICAL AUDITOR")
    print(" [DIMENSÃO EXCLUSIVA: LINHA DE RACIOCÍNIO PURA - 14 FASES SUPREMAS]")
    print("================================================================================")

    print("\n[PHASE 1/13]: Testing Thermodynamic Varentropy (Entropix Phase Space)...")
    test_varentropy_quadrants()

    print("\n[PHASE 2/13]: Testing Z3 Unsat-Core & MUS Pruning (Formal SMT)...")
    test_sat_and_unsat_core()

    print("\n[PHASE 3/13]: Testing Abductive Bayesian Diagnostic Engine (IBE)...")
    test_abductive_diagnosis()

    print("\n[PHASE 4/13]: Testing Hyper-Search DAG & O(1) Pruning (Non-Autoregressive)...")
    test_hyper_search_pruning()

    print("\n[PHASE 5/13]: Testing CFG Grammar & Pushdown Automata Sieve (Outlines)...")
    test_cfg_grammar_validation()

    print("\n[PHASE 6/13]: Testing Pearl Causal Hierarchy & Counterfactuals (DoWhy)...")
    test_pearl_causal_refutation()

    print("\n[PHASE 7/13]: Testing End-to-End Gear & Proof Certification...")
    run_e2e_gear_audit()

    print("\n[PHASE 8/13]: Testing Meta-Cortex OpenAI Proxy, HippoRAG 2 & TextGrad...")
    test_hipporag_pagerank()
    test_textgrad_backpropagation()
    test_openai_proxy_interceptor()

    print("\n[PHASE 9/13]: Testing Titans TTT, JEPA Latent Predictor, BLT Byte Patcher, Provenance Datalog & Time-Travel...")
    test_titans_ttt_memory()
    test_jepa_latent_predictor()
    test_blt_byte_patcher()
    test_differentiable_datalog()
    test_time_travel_checkpoint()

    print("\n[PHASE 10/13]: Testing Promoted Gears 15-17 (CP-SAT Solver, Lean 4 Prover, Zenoh Wire)...")
    suite_promoted = TestPromotedGears()
    suite_promoted.test_gear15_cpsat_solver()
    suite_promoted.test_gear16_lean4_theorem_bridge()
    suite_promoted.test_gear17_zenoh_wire_pubsub()
    suite_promoted.test_universal_gear_all_17_gears_instantiated()
    print("Promoted Gears 15-17: PASS")

    print("\n[PHASE 11/13]: Testing Adversarial Invariants & AST Injection Fuzzing...")
    suite_fuzz = TestAdversarialFuzzing()
    suite_fuzz.setUp()
    suite_fuzz.test_varentropy_adversarial_invariants()
    suite_fuzz.test_cfg_grammar_adversarial_injection()
    suite_fuzz.test_smt_mus_contradiction_fuzzing()
    suite_fuzz.test_blt_byte_stream_fuzzing()
    print("Adversarial Fuzzing: PASS")

    print("\n[PHASE 12/13]: Testing Protocol A/B Prompt Benchmark Matrix...")
    suite_ab = TestABPromptHarness()
    suite_ab.setUp()
    suite_ab.test_ab_comparative_matrix()
    print("A/B Prompt Matrix: PASS")

    print("\n[PHASE 13/14]: Testing Live OpenAI Proxy End-to-End Verification...")
    suite_live = TestLiveProxyE2E()
    suite_live.setUp()
    suite_live.test_proxy_health_endpoint()
    suite_live.test_proxy_v1_models_endpoint()
    suite_live.test_proxy_chat_completions_deliberative_flow()
    print("Live Proxy E2E: PASS")

    print("\n[PHASE 14/15]: Testing 2077 Ascension Gears (Gears 18-21: Native Vector, Lean4 AutoPlay, HoTT, Landauer)...")
    suite_ascension = TestAscensionGears()
    suite_ascension.test_gear18_native_vectorized_kernel()
    suite_ascension.test_gear19_lean4_autoplay_engine()
    suite_ascension.test_gear20_homotopy_manifold()
    suite_ascension.test_gear21_adiabatic_reversible_memory()
    print("2077 Ascension Gears 18-21: PASS")

    print("\n[PHASE 15/15]: Testing Gear 22 (Vulkan Radeon Zero-CUDA Compute Accelerator)...")
    suite_ascension.test_gear22_vulkan_radeon_engine()
    suite_ascension.test_universal_gear_all_21_gears_unified()
    print("Gear 22 Vulkan Radeon Accelerator: PASS")

    total_time = round((time.perf_counter() - t0) * 1000.0, 2)
    print(f"\n================================================================================")
    print(f" ALL 15 PHASES (22 GEARS) PASSED WITH ZERO ERRORS in {total_time}ms.")
    print(" VERDICT: EMPIRICALLY AUDITED & APPROVED (STRICT AUDITOR EXIT 0)")
    print("================================================================================")
    sys.exit(0)


if __name__ == "__main__":
    main()
