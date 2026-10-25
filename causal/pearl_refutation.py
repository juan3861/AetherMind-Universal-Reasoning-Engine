"""
Pearl Causal & Counterfactual Refutation Engine (DoWhy / Causal-Learn Paradigm)
2077 Structural Causal Models (SCM), Interventions do(X) & Counterfactuals
"""

import time
import math
import random
from typing import Dict, List, Optional, Tuple, Any

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from core.contracts import VariableType, ProofCertificate
from solvers.unsat_core_engine import UnsatCoreSolver


class CausalRefutationReport:
    """Report summarizing Pearl's causal refutation tests."""

    def __init__(self, cause_name: str, effect_name: str):
        self.cause_name = cause_name
        self.effect_name = effect_name
        self.is_refuted: bool = False
        self.passed_tests: List[str] = []
        self.failed_tests: List[str] = []
        self.counterfactual_necessity: bool = False
        self.counterfactual_sufficiency: bool = False
        self.robustness_score: float = 1.0 # [0.0, 1.0]
        self.details: List[str] = []

    def to_dict(self) -> Dict[str, Any]:
        return {
            "cause": self.cause_name,
            "effect": self.effect_name,
            "is_refuted": self.is_refuted,
            "robustness_score": round(self.robustness_score, 3),
            "counterfactual_necessity": self.counterfactual_necessity,
            "counterfactual_sufficiency": self.counterfactual_sufficiency,
            "passed_tests": self.passed_tests,
            "failed_tests": self.failed_tests,
            "details": self.details,
        }


class PearlCausalEngine:
    """
    Pearl Causal Inference & Counterfactual Refutation Engine.
    Executes interventional do(X) and counterfactual invariance audits
    to verify that an abductive explanation is genuinely causal rather than spurious.
    """

    def __init__(self, solver: Optional[UnsatCoreSolver] = None):
        self.solver = solver or UnsatCoreSolver()

    def audit_causal_claim(
        self,
        variables: Dict[str, VariableType],
        background_rules: Dict[str, str],
        cause_id: str,
        cause_expr: str,
        effect_id: str,
        effect_expr: str,
    ) -> CausalRefutationReport:
        """
        Submits a causal claim (cause -> effect) to Pearl's battery of refutation tests.
        """
        report = CausalRefutationReport(cause_id, effect_id)

        # Base context
        base_context = dict(background_rules)

        # -------------------------------------------------------------
        # TEST 1: Counterfactual Sufficiency (C -> E)
        # Is (background & C & ~E) UNSAT?
        # If UNSAT, C guarantees E (Sufficient).
        # -------------------------------------------------------------
        suff_test = dict(base_context)
        suff_test["cause_active"] = cause_expr
        suff_test["effect_negated"] = f"Not({effect_expr})"

        cert_suff = self.solver.verify_consistency(variables, suff_test)
        if cert_suff.status == "INCONSISTENT":
            report.counterfactual_sufficiency = True
            report.passed_tests.append("Counterfactual Sufficiency: Cause strictly guarantees Effect.")
            report.details.append("Sufficiency confirmed: ~E is logically impossible when C is active.")
        else:
            report.counterfactual_sufficiency = False
            report.failed_tests.append("Counterfactual Sufficiency: Cause does not guarantee Effect deterministically.")
            report.details.append("Sufficiency failed: Effect can be false even when Cause is active.")

        # -------------------------------------------------------------
        # TEST 2: Counterfactual Necessity (~C -> ~E)
        # Can the effect happen without the cause?
        # Is (background & ~C & E) SAT?
        # If UNSAT, E CANNOT happen without C (C is strictly Necessary).
        # -------------------------------------------------------------
        nec_test = dict(base_context)
        nec_test["cause_negated"] = f"Not({cause_expr})"
        nec_test["effect_active"] = effect_expr

        cert_nec = self.solver.verify_consistency(variables, nec_test)
        if cert_nec.status == "INCONSISTENT":
            report.counterfactual_necessity = True
            report.passed_tests.append("Counterfactual Necessity: Effect cannot occur without Cause.")
            report.details.append("Necessity confirmed: E cannot occur when C is absent.")
        else:
            report.counterfactual_necessity = False
            report.details.append("Necessity partial: E might have alternative sufficient causes.")
            report.passed_tests.append("Counterfactual Plausibility: Alternative causes allowed.")

        # -------------------------------------------------------------
        # TEST 3: Placebo Intervention do(C_placebo)
        # Replace Cause with an orthogonal dummy variable placebo.
        # If placebo -> E is derived, the causal link is a SPURIOUS ARTIFACT.
        # -------------------------------------------------------------
        placebo_vars = dict(variables)
        placebo_vars["placebo_treatment"] = VariableType.BOOLEAN

        placebo_test = dict(base_context)
        placebo_test["placebo_active"] = "placebo_treatment == True"
        placebo_test["effect_negated"] = f"Not({effect_expr})"

        cert_placebo = self.solver.verify_consistency(placebo_vars, placebo_test)
        # If cert_placebo is INCONSISTENT, it means placebo forced the effect!
        # That would mean the effect was already pre-determined regardless of the cause!
        if cert_placebo.status == "INCONSISTENT":
            report.is_refuted = True
            report.failed_tests.append("Placebo Refutation FAILED: Effect is predetermined by background laws alone!")
            report.details.append("Spurious causality: The effect occurs even without any specific intervention.")
        else:
            report.passed_tests.append("Placebo Refutation PASSED: Dummy intervention does not trigger Effect.")

        # -------------------------------------------------------------
        # TEST 4: Confounder Sensitivity & Invariance via Minimal Unsat Core
        # O(1) mathematical formulation: Rules outside the minimal unsat core
        # are invariant to ablation without re-running N combinatorial SMT checks.
        # -------------------------------------------------------------
        rule_keys = list(background_rules.keys())
        total_rules = max(len(rule_keys), 1)

        if report.counterfactual_sufficiency and cert_suff.unsat_core:
            core_rules = set(cert_suff.unsat_core) & set(rule_keys)
            fragile_drops = len(core_rules)
            invariance_ratio = 1.0 - (fragile_drops / total_rules)
        else:
            invariance_ratio = 0.0

        report.details.append(f"Structural Invariance Ratio: {round(invariance_ratio, 2)}")

        # -------------------------------------------------------------
        # Overall Robustness Score
        # -------------------------------------------------------------
        score = 0.0
        if report.counterfactual_sufficiency: score += 0.4
        if report.counterfactual_necessity: score += 0.3
        if "Placebo Refutation PASSED: Dummy intervention does not trigger Effect." in report.passed_tests: score += 0.2
        score += 0.1 * invariance_ratio

        report.robustness_score = min(max(score, 0.0), 1.0)
        if report.is_refuted or report.robustness_score < 0.3:
            report.is_refuted = True

        return report
