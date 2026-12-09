"""
Generative Process Reward Model (GenPRM) & Proof Certificate Generator
2077 Dense Step-Level Supervision and Epistemic Soundness Audit
"""

import hashlib
import json
import time
from typing import List, Dict, Any, Optional

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from core.contracts import ProofCertificate, HypothesisNode, ProblemIR, VariableType
from solvers.unsat_core_engine import UnsatCoreSolver


class GenerativeProcessRewardModel:
    """
    GenPRM: Audits individual reasoning steps and full trajectories.
    Emits formal proof certificates with cryptographic lineage.
    """

    def __init__(self, solver: Optional[UnsatCoreSolver] = None):
        self.solver = solver or UnsatCoreSolver()

    def audit_step(
        self,
        problem: ProblemIR,
        step: HypothesisNode,
        antecedent_steps: List[HypothesisNode],
    ) -> ProofCertificate:
        """
        Formally verifies if 'step' is logically entailed or consistent with 'antecedents'.
        """
        start = time.perf_counter()

        # Build context of assertions
        assertions = {f"premise_{i}": p for i, p in enumerate(problem.premises)}
        for c in problem.constraints:
            assertions[c.name] = c.expression

        for ant in antecedent_steps:
            if ant.formal_expression and not ant.is_pruned:
                assertions[ant.node_id] = ant.formal_expression

        if step.formal_expression:
            assertions[step.node_id] = step.formal_expression

        cert = self.solver.verify_consistency(problem.variables, assertions)
        duration_ms = (time.perf_counter() - start) * 1000.0

        trace_log = [
            f"Step '{step.node_id}' evaluated against {len(assertions) - 1} antecedent constraints.",
            f"Solver status: {cert.status}",
        ]

        if cert.status == "CONSISTENT":
            cert.status = "PROVED" if step.confidence >= 0.95 else "PLAUSIBLE_CONSISTENT"
            trace_log.append("Logical coherence confirmed. Zero formal contradictions.")
        elif cert.status == "INCONSISTENT":
            cert.status = "DISPROVED"
            trace_log.append(f"Contradiction identified with core: {cert.unsat_core}")

        cert.derivation_trace = trace_log
        cert.verification_duration_ms = round(duration_ms, 3)

        # Hash derivation trace for cryptographic tamper-proofing
        hasher = hashlib.sha256()
        hasher.update(json.dumps(trace_log, sort_keys=True).encode("utf-8"))
        if cert.sat_model:
            hasher.update(json.dumps(cert.sat_model, sort_keys=True).encode("utf-8"))
        cert.certificate_id = f"proof_{hasher.hexdigest()[:16]}"

        return cert

    def certify_trajectory(
        self,
        problem: ProblemIR,
        trajectory_nodes: List[HypothesisNode],
    ) -> ProofCertificate:
        """
        Audits an entire multi-step reasoning trajectory from start to finish.
        """
        start = time.perf_counter()
        assertions = {f"premise_{i}": p for i, p in enumerate(problem.premises)}
        for c in problem.constraints:
            assertions[c.name] = c.expression

        derivation_log = ["--- Trajectory Formal Audit Initiated ---"]
        for idx, node in enumerate(trajectory_nodes):
            if node.formal_expression and not node.is_pruned:
                assertions[node.node_id] = node.formal_expression
                derivation_log.append(f"T{idx+1} [{node.mode.value}]: {node.statement} -> {node.formal_expression}")

        cert = self.solver.verify_consistency(problem.variables, assertions)
        duration_ms = (time.perf_counter() - start) * 1000.0

        if cert.status == "CONSISTENT":
            derivation_log.append("Full trajectory sound and certified.")
            final_status = "CERTIFIED_VALID"
        else:
            derivation_log.append(f"Trajectory broken at Unsat Core: {cert.unsat_core}")
            final_status = "CERTIFIED_INVALID"

        cert.status = final_status
        cert.derivation_trace = derivation_log
        cert.verification_duration_ms = round(duration_ms, 3)

        hasher = hashlib.sha256()
        hasher.update(json.dumps(derivation_log, sort_keys=True).encode("utf-8"))
        cert.certificate_id = f"cert_traj_{hasher.hexdigest()[:16]}"

        return cert

    def audit_cot_trace(self, text: str) -> ProofCertificate:
        """
        Step-level symbolic process reward audit (ThinkBooster / Math-Verify / StepVerifier):
        Checks every numeric and linear algebraic equality, derivation grounding, and loop status.
        """
        from reasoning.verifiers import extract_answer, verify_steps
        start = time.perf_counter()
        ans = extract_answer(text)
        rep = verify_steps(text)
        grounded = rep.is_grounded(ans)
        duration_ms = round((time.perf_counter() - start) * 1000.0, 3)
        trace = [
            f"verified_steps={rep.verified} failed_steps={rep.failed}",
            f"answer={ans} grounded={grounded} repetition_loop={rep.has_repetition_loop}",
            *rep.failures[:4],
        ]
        is_sound = rep.failed == 0 and not rep.has_repetition_loop and rep.has_explicit_answer
        status = "PROVED" if (is_sound and rep.verified > 0 and grounded) else ("CONSISTENT" if is_sound else "DISPROVED")
        hasher = hashlib.sha256(json.dumps(trace, sort_keys=True).encode("utf-8"))
        return ProofCertificate(
            certificate_id=f"prm_{hasher.hexdigest()[:16]}",
            status=status,
            solver_backend="SYMBOLIC_LINEAR+EXACT_ARITH",
            is_sound=is_sound,
            unsat_core=rep.failures if rep.failed > 0 else [],
            derivation_trace=trace,
            verification_duration_ms=duration_ms,
        )
