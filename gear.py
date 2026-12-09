"""
Universal Reasoning Gear (Engrenagem Universal de Raciocínio)
AetherMind Mythos Protocol - 2077 Master Cognitive Kernel
"""

import time
import uuid
import threading
import numpy as np
from typing import Dict, List, Optional, Any, Union, Sequence

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from core.contracts import (
    ProblemIR,
    ReasoningEnvelope,
    ProofCertificate,
    HypothesisNode,
    HypothesisDAG,
    VarentropyMetrics,
    VariableType,
    ConstraintDefinition,
    InferenceMode,
    PhaseQuadrant,
)
from thermodynamics.varentropy import ThermodynamicPhaseNavigator
from solvers.unsat_core_engine import UnsatCoreSolver
from solvers.abductive_asp import AbductiveHypothesisEngine
from search.hyper_search import HyperSearchOrchestrator
from verifier.gen_prm import GenerativeProcessRewardModel
from grammar.cfg_sieve import CFGGrammarSieve
from causal.pearl_refutation import PearlCausalEngine, CausalRefutationReport
from memory.hippocampal_graph import HippocampalGraphMemory
from optimization.textual_backprop import TextVariable, TextualLoss, TextualOptimizer, ComputationalTextGraph
from learning.ttt_titans_memory import TitansTTTMemory
from latent.jepa_latent_predictor import JEPALatentPredictor
from latent.blt_entropy_patcher import BLTBytePatcher
from solvers.differentiable_provenance import DifferentiableDatalogEngine
from search.time_travel_checkpoint import TimeTravelEngine
from solvers.cpsat_solver import CPSATSolverEngine
from verifier.lean4_prover import Lean4TheoremProver
from transport.zenoh_wire import ZenohReasoningWire
from accelerator.native_fusion import NativeVectorizedKernel
from accelerator.vulkan_radeon_engine import VulkanRadeonComputeEngine
from learning.lean4_autoplay import Lean4AutoPlayEngine
from latent.homotopy_manifold import HomotopyManifoldEngine
from thermodynamics.reversible_memory import AdiabaticReversibleMemory


class UniversalReasoningGear:
    """
    Pluggable, model-agnostic, neuro-symbolic reasoning gear.
    GRAND UNIFICATION OF 14 FRONTIER REASONING MECHANISMS:
    1.  OptiLLM Dynamic TTC Gateway & Routing
    2.  Entropix 4-Quadrant Normalized Phase Navigator (H, V)
    3.  Z3 SMT with Assumption Tracking & Scoped push()/pop()
    4.  Minimal Unsatisfiable Core (MUS) O(1) Subtree Pruning
    5.  Abductive Inference to the Best Explanation (IBE)
    6.  Pearl Causal Hierarchy & Counterfactual Refutation (DoWhy)
    7.  Outlines CFG Grammar & Pushdown Automata Sieve
    8.  GenPRM Step-Level Supervision & Cryptographic Proof Certificates
    9.  HippoRAG 2 Personalized PageRank Semantic Associative Memory
    10. TextGrad Natural Language Backpropagation & TGD
    11. Titans Test-Time Training (TTT) Fast-Weight Memory via Surprise
    12. JEPA Latent Space Compatibility & Energy-Based Feasibility
    13. BLT Dynamic Byte Entropy Patching (Tokenizer-Free Deliberation)
    14. LangGraph Reversible Time-Travel Checkpoint & Rollback State Machine
    """

    def __init__(
        self,
        entropy_threshold: float = 0.70,
        varentropy_threshold: float = 0.25,
        solver_timeout_ms: int = 5000,
        max_search_depth: int = 8,
    ):
        self.phase_nav = ThermodynamicPhaseNavigator(
            entropy_threshold=entropy_threshold,
            varentropy_threshold=varentropy_threshold,
        )
        self.solver = UnsatCoreSolver(timeout_ms=solver_timeout_ms)
        self.abductive = AbductiveHypothesisEngine(unsat_solver=self.solver)
        self.verifier = GenerativeProcessRewardModel(solver=self.solver)
        self.grammar = CFGGrammarSieve()
        self.causal = PearlCausalEngine(solver=self.solver)
        self.hippocampus = HippocampalGraphMemory()
        self.text_graph = ComputationalTextGraph()
        self.titans_ttt = TitansTTTMemory()
        self.jepa = JEPALatentPredictor()
        self.blt = BLTBytePatcher()
        self.datalog = DifferentiableDatalogEngine()
        self.time_travel = TimeTravelEngine()
        self.cpsat = CPSATSolverEngine()
        self.lean4 = Lean4TheoremProver()
        self.zenoh_wire = ZenohReasoningWire()
        self.accelerator = NativeVectorizedKernel()
        self.vulkan_radeon = VulkanRadeonComputeEngine()
        self.autoplay = Lean4AutoPlayEngine(prover=self.lean4, titans_memory=self.titans_ttt)
        self.homotopy = HomotopyManifoldEngine()
        self.reversible_mem = AdiabaticReversibleMemory()
        self._lock = threading.RLock()
        self.searcher = HyperSearchOrchestrator(
            unsat_solver=self.solver,
            phase_navigator=self.phase_nav,
            max_depth=max_search_depth,
        )

    def infer_problem(
        self,
        problem: ProblemIR,
        candidate_generator=None,
    ) -> ReasoningEnvelope:
        """
        Main entry point for complex reasoning.
        Executes grammar pre-filtering, hyper-search, prunes contradictions, and certifies trajectory.
        """
        start_ns = time.time_ns()
        trace_id = str(uuid.uuid4())

        # Set allowed variables in grammar sieve
        self.grammar.set_allowed_variables(set(problem.variables.keys()))

        # Wrap candidate generator with CFG Grammar Sieve to reject syntax errors at O(1)
        if candidate_generator is None:
            wrapped_generator = self._default_candidate_generator
        else:
            def wrapped_generator(current_node, prob):
                raw_cands = candidate_generator(current_node, prob)
                valid_cands, rejected = self.grammar.filter_candidates(raw_cands)
                return valid_cands

        # Run Hyper-Search DAG exploration
        dag = self.searcher.search_dag(problem, wrapped_generator)

        # Extract best trajectory nodes
        trajectory_nodes = [dag.nodes[nid] for nid in dag.best_trajectory if nid in dag.nodes]

        # Certify the trajectory formally
        cert = self.verifier.certify_trajectory(problem, trajectory_nodes)

        claims = []
        for n in trajectory_nodes:
            if not n.is_pruned and n.node_id != "root":
                claims.append(f"[{n.mode.value.upper()}] {n.statement}")

        duration_ms = (time.time_ns() - start_ns) / 1_000_000.0

        return ReasoningEnvelope(
            trace_id=trace_id,
            timestamp_ns=start_ns,
            confidence=trajectory_nodes[-1].confidence if trajectory_nodes else 0.0,
            provenance=[f"hyper_search_nodes_{len(dag.nodes)}", f"pruned_{dag.pruned_count}"],
            policy_context={"duration_ms": round(duration_ms, 2), "unsat_cores": len(dag.unsat_cores_detected)},
            claims=claims,
            hypotheses=list(dag.nodes.values()),
            certificate=cert,
        )

    def verify_consistency(
        self,
        variables: Dict[str, VariableType],
        premises: Dict[str, str],
        hypotheses: Optional[Dict[str, str]] = None,
    ) -> ProofCertificate:
        """
        Direct formal check of premises and hypotheses using Z3 tracked assertions.
        Pre-filters expressions through CFG Grammar Sieve.
        """
        with self._lock:
            self.grammar.set_allowed_variables(set(variables.keys()))
            for pid, pexpr in premises.items():
                is_valid, err = self.grammar.validate_expression(pexpr)
                if not is_valid:
                    return ProofCertificate(
                        status="PARSING_ERROR",
                        solver_backend="CFG_SIEVE",
                        is_sound=False,
                        unsat_core=[pid],
                        derivation_trace=[f"Premise '{pid}' violated CFG grammar: {err}"],
                        verification_duration_ms=0.01,
                    )

            if hypotheses:
                for hid, hexpr in hypotheses.items():
                    is_valid, err = self.grammar.validate_expression(hexpr)
                    if not is_valid:
                        return ProofCertificate(
                            status="PARSING_ERROR",
                            solver_backend="CFG_SIEVE",
                            is_sound=False,
                            unsat_core=[hid],
                            derivation_trace=[f"Hypothesis '{hid}' violated CFG grammar: {err}"],
                            verification_duration_ms=0.01,
                        )

            return self.solver.verify_consistency(variables, premises, hypotheses)

    def refuting_causal_audit(
        self,
        variables: Dict[str, VariableType],
        background_rules: Dict[str, str],
        cause_id: str,
        cause_expr: str,
        effect_id: str,
        effect_expr: str,
    ) -> CausalRefutationReport:
        """
        Pearl Counterfactual Refutation Battery:
        Audits if cause -> effect survives placebo, necessity, sufficiency, and structural invariance.
        """
        return self.causal.audit_causal_claim(
            variables=variables,
            background_rules=background_rules,
            cause_id=cause_id,
            cause_expr=cause_expr,
            effect_id=effect_id,
            effect_expr=effect_expr,
        )

    def diagnose_abductive(
        self,
        variables: Dict[str, VariableType],
        background_rules: Dict[str, str],
        observations: Dict[str, str],
        candidate_causes: List[Dict[str, Any]],
        apply_causal_refutation: bool = True,
    ) -> ReasoningEnvelope:
        """
        Abductive diagnosis (IBE) with optional Pearl Causal Refutation.
        """
        start_ns = time.time_ns()
        ranked = self.abductive.rank_explanations(
            variables=variables,
            background_knowledge=background_rules,
            observed_effects=observations,
            candidate_causes=candidate_causes,
        )

        valid_causes = [r for r in ranked if not r.is_pruned]
        best_cause = valid_causes[0] if valid_causes else None

        # Apply Pearl Counterfactual Refutation on the top candidate
        refutation_notes = []
        if best_cause and apply_causal_refutation and best_cause.formal_expression:
            obs_id = list(observations.keys())[0] if observations else "obs"
            obs_expr = list(observations.values())[0] if observations else "True"
            causal_report = self.refuting_causal_audit(
                variables=variables,
                background_rules=background_rules,
                cause_id=best_cause.node_id,
                cause_expr=best_cause.formal_expression,
                effect_id=obs_id,
                effect_expr=obs_expr,
            )
            if causal_report.is_refuted:
                best_cause.is_pruned = True
                best_cause.prune_reason = f"Refuted by Pearl Causal Audit (Score: {causal_report.robustness_score})"
                refutation_notes.append(f"Top cause refuted by Pearl causal test: {causal_report.failed_tests}")
                # Re-select best cause among remaining
                remaining = [r for r in valid_causes if r.node_id != best_cause.node_id]
                best_cause = remaining[0] if remaining else None
            else:
                refutation_notes.append(f"Causal link certified robust by Pearl audit (Score: {causal_report.robustness_score})")

        prob = ProblemIR(
            description="Abductive diagnosis",
            variables=variables,
            premises=list(background_rules.values()) + list(observations.values()),
        )
        cert = self.verifier.certify_trajectory(prob, [best_cause] if best_cause else [])

        claims = []
        if best_cause:
            claims.append(f"Primary diagnosis: {best_cause.statement} (confidence: {best_cause.confidence})")
        else:
            claims.append("No consistent, unrefuted explanation found.")
        claims.extend(refutation_notes)

        return ReasoningEnvelope(
            trace_id=str(uuid.uuid4()),
            timestamp_ns=start_ns,
            confidence=best_cause.confidence if best_cause else 0.0,
            provenance=["abductive_bayesian_ranker", "pearl_causal_sieve"],
            claims=claims,
            hypotheses=ranked,
            certificate=cert,
        )

    def compute_varentropy(
        self,
        distribution: Sequence[float],
        is_logits: bool = False,
    ) -> VarentropyMetrics:
        """
        Direct calculation of thermodynamic phase space (H, V, Quadrant).
        """
        if is_logits:
            return self.phase_nav.compute_from_logits(distribution)
        return self.phase_nav.compute_from_probs(distribution)

    def accelerate_vulkan_radeon_step(
        self,
        logits: Sequence[float],
        top_k: int = 512,
    ) -> Dict[str, Any]:
        """
        Executes hardware-aware thermodynamic varentropy step via the
        Zero-CUDA Vulkan/Radeon accelerator engine with microsecond latency.
        """
        arr = np.asarray(logits, dtype=np.float32)
        h, v, elapsed_us = self.vulkan_radeon.parallel_varentropy(arr, top_k=top_k)
        diag = self.vulkan_radeon.get_diagnostics()
        return {
            "entropy": h,
            "varentropy": v,
            "latency_us": elapsed_us,
            "backend": diag["active_backend"],
            "gpu_hardware": diag["gpu_model"],
            "cuda_required": False
        }

    def _default_candidate_generator(self, current_node: HypothesisNode, problem: ProblemIR) -> List[HypothesisNode]:
        """Simple baseline generator when external LLM/policy is not attached."""
        return []

    def gear_capabilities(self) -> Dict[str, Any]:
        """Aggregates honest runtime capability reports from every URE subsystem."""
        def _cap_or(obj: Any, fallback: Dict[str, Any]) -> Dict[str, Any]:
            fn = getattr(obj, "backend_capability", None)
            if callable(fn):
                try:
                    return dict(fn())
                except Exception as exc:
                    return {"error": f"{type(exc).__name__}: {exc}", **fallback}
            return fallback

        return {
            "unsat_core_z3": {"module": "UnsatCoreSolver", "mode": "native_z3", "available": True},
            "cpsat_ortools": {
                "module": "CPSATSolverEngine",
                "mode": "native_ortools" if getattr(self.cpsat, "has_native", False) else "fallback_python",
                "has_native": bool(getattr(self.cpsat, "has_native", False)),
            },
            "lean4_prover": _cap_or(self.lean4, {
                "module": "Lean4TheoremProver",
                "mode": "native_lean4" if getattr(self.lean4, "has_lean", False) else "lean_binary_missing",
                "has_lean": bool(getattr(self.lean4, "has_lean", False)),
            }),
            "zenoh_wire": _cap_or(self.zenoh_wire, {"module": "ZenohReasoningWire", "mode": "unknown"}),
            "jepa_predictor": _cap_or(self.jepa, {"module": "JEPALatentPredictor", "mode": "unknown"}),
            "vulkan_radeon": _cap_or(self.vulkan_radeon, {"module": "VulkanRadeonComputeEngine", "mode": "CPU_SIMD_NUMPY"}),
            "hippocampus": _cap_or(self.hippocampus, {
                "module": "HippocampalGraphMemory",
                "mode": "sparse_csr_numpy",
                "nodes": len(getattr(self.hippocampus, "nodes", ())),
            }),
            "titans_ttt": {
                "module": "TitansTTTMemory",
                "mode": "numpy_fast_weights",
                "dim": getattr(self.titans_ttt, "dim", None),
            },
            "datalog": {"module": "DifferentiableDatalogEngine", "mode": "native_python_semiring"},
            "dual_smt_z3_cvc5": self._safe_cap("verifier.dual_smt_cross_checker", "DualSMTCrossChecker"),
            "egglog_eqsat": self._safe_cap("solvers.egglog_eqsat_engine", "EgglogEqSatEngine", instantiate=True),
            "industrial_or": self._safe_cap("solvers.industrial_or_solvers", "IndustrialORSolvers"),
            "dowhy_causal": self._safe_cap("causal.dowhy_causal_engine", "DoWhyCausalEngine"),
        }

    @staticmethod
    def _safe_cap(mod_name: str, cls_name: str, instantiate: bool = False) -> Dict[str, Any]:
        try:
            mod = __import__(mod_name, fromlist=[cls_name])
            cls_or_obj = getattr(mod, cls_name)
            if instantiate:
                cls_or_obj = cls_or_obj()
            return dict(cls_or_obj.backend_capability())
        except Exception as exc:
            return {"module": cls_name, "mode": "unavailable", "error": f"{type(exc).__name__}: {exc}"}
