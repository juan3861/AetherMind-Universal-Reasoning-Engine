"""
Abductive Hypothesis Generator & Ranking Engine
2077 Inference to the Best Explanation (IBE) & Diagnostic Reasoning
"""

from typing import List, Dict, Any, Optional, Tuple
import math

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from core.contracts import InferenceMode, HypothesisNode, VariableType
from solvers.unsat_core_engine import UnsatCoreSolver


class AbductiveHypothesisEngine:
    """
    Abductive reasoning engine (Inference to the Best Explanation).
    Given observations and causal rules, generates and ranks explanation candidates.
    """

    def __init__(self, unsat_solver: Optional[UnsatCoreSolver] = None):
        self.unsat_solver = unsat_solver or UnsatCoreSolver()

    def rank_explanations(
        self,
        variables: Dict[str, VariableType],
        background_knowledge: Dict[str, str], # Rule set
        observed_effects: Dict[str, str],    # What was observed
        candidate_causes: List[Dict[str, Any]], # List of dicts with 'id', 'statement', 'expr', 'prior'
    ) -> List[HypothesisNode]:
        """
        Tests candidate explanations against background knowledge and observations.
        Prunes inconsistent causes, computes Bayesian posterior, and returns ranked HypothesisNodes.
        """
        valid_nodes: List[HypothesisNode] = []

        # Base premises = background knowledge + observed effects
        base_premises = {}
        base_premises.update(background_knowledge)
        base_premises.update(observed_effects)

        # First verify if base premises are self-consistent
        base_cert = self.unsat_solver.verify_consistency(variables, base_premises)
        if not base_cert.is_sound or base_cert.status != "CONSISTENT":
            # Observations conflict with background knowledge!
            return [
                HypothesisNode(
                    mode=InferenceMode.ABDUCTIVE,
                    statement="Contradiction in baseline observations and background knowledge",
                    confidence=0.0,
                    is_pruned=True,
                    prune_reason=f"Baseline inconsistent: {base_cert.unsat_core}",
                    unsat_core_tags=base_cert.unsat_core or [],
                )
            ]

        # Evaluate each candidate cause
        scored_candidates = []
        for cand in candidate_causes:
            cid = cand["id"]
            cexpr = cand["expr"]
            cprior = float(cand.get("prior", 0.5))

            # Test consistency of: background + cause -> does it explain effect without contradiction?
            test_hyp = {cid: cexpr}
            cert = self.unsat_solver.verify_consistency(variables, base_premises, test_hyp)

            if cert.status == "CONSISTENT":
                # Compute likelihood score
                # Simplicity penalty + prior
                complexity = len(cexpr) / 100.0
                score = cprior * math.exp(-complexity)
                scored_candidates.append((cand, score, cert))
            else:
                # Contradiction detected with this cause
                node = HypothesisNode(
                    node_id=f"abductive_{cid}",
                    mode=InferenceMode.ABDUCTIVE,
                    statement=cand["statement"],
                    formal_expression=cexpr,
                    confidence=0.0,
                    is_pruned=True,
                    prune_reason="Inconsistent with observed evidence or background rules",
                    unsat_core_tags=cert.unsat_core or [],
                )
                valid_nodes.append(node)

        # Normalize posterior probabilities of valid candidates
        total_score = sum(s for _, s, _ in scored_candidates)
        if total_score > 0:
            for cand, score, cert in scored_candidates:
                posterior = score / total_score
                node = HypothesisNode(
                    node_id=f"abductive_{cand['id']}",
                    mode=InferenceMode.ABDUCTIVE,
                    statement=cand["statement"],
                    formal_expression=cand["expr"],
                    confidence=round(posterior, 4),
                    epistemic_uncertainty=round(1.0 - posterior, 4),
                    active_premises=list(base_premises.keys()) + [cand["id"]],
                    is_pruned=False,
                )
                valid_nodes.append(node)

        # Sort valid non-pruned first, by confidence descending
        valid_nodes.sort(key=lambda n: (not n.is_pruned, n.confidence), reverse=True)
        return valid_nodes
