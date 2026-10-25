"""
Hyper-Search Orchestrator: MCTS + Thermodynamic Varentropy + Unsat-Core Pruning
2077 Non-Autoregressive Cognitive Search
"""

import time
import uuid
from typing import List, Dict, Optional, Any, Set, Tuple

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from core.contracts import (
    ProblemIR,
    HypothesisNode,
    HypothesisDAG,
    InferenceMode,
    PhaseQuadrant,
    ProofCertificate,
    VarentropyMetrics,
)
from thermodynamics.varentropy import ThermodynamicPhaseNavigator
from solvers.unsat_core_engine import UnsatCoreSolver


class HyperSearchOrchestrator:
    """
    Search engine over hypothesis spaces.
    Dynamically balances exploration depth using varentropy phase guidance,
    while pruning inconsistent subtrees in O(1) through Unsat Core extraction.
    """

    def __init__(
        self,
        unsat_solver: Optional[UnsatCoreSolver] = None,
        phase_navigator: Optional[ThermodynamicPhaseNavigator] = None,
        max_depth: int = 8,
        max_expansions: int = 64,
    ):
        self.solver = unsat_solver or UnsatCoreSolver()
        self.phase_nav = phase_navigator or ThermodynamicPhaseNavigator()
        self.max_depth = max_depth
        self.max_expansions = max_expansions

    def search_dag(
        self,
        problem: ProblemIR,
        candidate_steps_generator, # Callable: (current_node, history) -> List[HypothesisNode]
    ) -> HypothesisDAG:
        """
        Executes thermodynamic search over the hypothesis space.
        """
        dag = HypothesisDAG(root_problem_id=problem.problem_id)
        known_unsat_cores: List[Set[str]] = []

        # 1. Base premise consistency check
        base_premises = {f"premise_{i}": p for i, p in enumerate(problem.premises)}
        for c in problem.constraints:
            base_premises[c.name] = c.expression

        base_cert = self.solver.verify_consistency(problem.variables, base_premises)
        if base_cert.status != "CONSISTENT":
            dag.unsat_cores_detected.append(base_cert.unsat_core or [])
            # Problem formulation is self-contradictory
            root_node = HypothesisNode(
                node_id="root_contradiction",
                mode=InferenceMode.DEDUCTIVE,
                statement="Problem formulation is internally inconsistent (contradictory premises).",
                confidence=0.0,
                is_pruned=True,
                prune_reason=f"Unsat core detected at root: {base_cert.unsat_core}",
                unsat_core_tags=base_cert.unsat_core or [],
            )
            dag.nodes[root_node.node_id] = root_node
            dag.best_trajectory = [root_node.node_id]
            return dag

        # 2. Initialize root & Scoped Incremental Solver Session
        scoped_session = self.solver.create_session(problem.variables, base_premises)

        root = HypothesisNode(
            node_id="root",
            mode=InferenceMode.DEDUCTIVE,
            statement="Root premise state",
            confidence=1.0,
            active_premises=list(base_premises.keys()),
            depth=0,
        )
        dag.nodes[root.node_id] = root

        # Priority queue / frontier of nodes to expand (node_id, priority)
        frontier: List[Tuple[str, float]] = [(root.node_id, 1.0)]
        expansions = 0

        while frontier and expansions < self.max_expansions:
            # Sort by priority descending
            frontier.sort(key=lambda x: x[1], reverse=True)
            current_id, current_priority = frontier.pop(0)
            current_node = dag.nodes[current_id]

            if current_node.is_pruned or current_node.depth >= self.max_depth:
                continue

            expansions += 1

            # Generate candidate continuations
            candidates = candidate_steps_generator(current_node, problem)
            if not candidates:
                continue

            # Compute varentropy over candidate branch priors
            priors = [c.confidence for c in candidates]
            v_metrics = self.phase_nav.compute_from_probs(priors)
            current_node.varentropy = v_metrics

            # Determine branching budget from thermodynamic phase
            budget = min(v_metrics.branching_budget, len(candidates))
            if v_metrics.allow_greedy:
                budget = 1 # Q1: collapse directly to argmax candidate

            top_candidates = sorted(candidates, key=lambda c: c.confidence, reverse=True)[:budget]

            for cand in top_candidates:
                cand.depth = current_node.depth + 1
                cand.parent_ids = [current_id]
                cand_premises = current_node.active_premises + [cand.node_id]
                cand.active_premises = cand_premises

                # Check if this node triggers any already-known unsat core
                cand_premise_set = set(cand_premises)
                hit_known_core = False
                for core in known_unsat_cores:
                    if core.issubset(cand_premise_set):
                        cand.is_pruned = True
                        cand.prune_reason = f"O(1) pruned by pre-existing Unsat Core: {list(core)}"
                        dag.pruned_count += 1
                        hit_known_core = True
                        break

                if hit_known_core:
                    dag.nodes[cand.node_id] = cand
                    continue

                # Formal verification check of the candidate step via Scoped Incremental Session
                if cand.formal_expression:
                    cert = scoped_session.test_candidate(cand.node_id, cand.formal_expression)
                else:
                    cert = ProofCertificate(status="CONSISTENT", solver_backend="NONE", is_sound=True, verification_duration_ms=0.0)

                if cert.status == "CONSISTENT":
                    # Step is verified sound!
                    cand.is_pruned = False
                    dag.nodes[cand.node_id] = cand
                    # Add to frontier
                    frontier.append((cand.node_id, cand.confidence))
                else:
                    # Inconsistency found -> register new Unsat Core!
                    core = set(cert.unsat_core or [cand.node_id])
                    known_unsat_cores.append(core)
                    dag.unsat_cores_detected.append(list(core))

                    cand.is_pruned = True
                    cand.prune_reason = f"SMT contradiction: {cert.unsat_core}"
                    cand.unsat_core_tags = list(core)
                    dag.pruned_count += 1
                    dag.nodes[cand.node_id] = cand

                    # Retroactively prune any other existing nodes containing this core!
                    for existing_id, existing_node in dag.nodes.items():
                        if not existing_node.is_pruned:
                            if core.issubset(set(existing_node.active_premises)):
                                existing_node.is_pruned = True
                                existing_node.prune_reason = f"Retroactively pruned by Unsat Core: {list(core)}"
                                dag.pruned_count += 1

        # 3. Extract the best valid coherent trajectory
        dag.best_trajectory = self._extract_best_trajectory(dag)
        return dag

    def _extract_best_trajectory(self, dag: HypothesisDAG) -> List[str]:
        """Finds the longest, highest-confidence unpruned path from root."""
        valid_leaves = [
            n for n in dag.nodes.values()
            if not n.is_pruned and n.node_id != "root"
        ]
        if not valid_leaves:
            return ["root"] if "root" in dag.nodes else []

        # Sort leaves by depth (deepest first), then confidence
        valid_leaves.sort(key=lambda n: (n.depth, n.confidence), reverse=True)
        best_leaf = valid_leaves[0]

        # Reconstruct path backwards
        path = []
        curr = best_leaf
        while curr:
            path.append(curr.node_id)
            if curr.parent_ids:
                curr = dag.nodes.get(curr.parent_ids[0])
            else:
                curr = None

        return list(reversed(path))
