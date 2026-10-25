"""
Test Hyper-Search Orchestrator with O(1) Unsat-Core Pruning
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from search.hyper_search import HyperSearchOrchestrator
from core.contracts import ProblemIR, HypothesisNode, VariableType, InferenceMode


def test_hyper_search_pruning():
    searcher = HyperSearchOrchestrator(max_depth=4)

    problem = ProblemIR(
        description="Search with logical branch conflict",
        variables={
            "capacity": VariableType.INTEGER,
            "demand": VariableType.INTEGER,
        },
        premises=[
            "capacity == 100",
        ],
    )

    # Simulated candidate generator: creates 3 parallel branches at root
    # Branch 1 (Valid): demand == 80 (capacity >= demand)
    # Branch 2 (Valid continuation): demand == 50
    # Branch 3 (Contradiction): demand == 200 and demand < 50
    def candidate_gen(node: HypothesisNode, prob: ProblemIR):
        if node.depth == 0:
            return [
                HypothesisNode(
                    node_id="hyp_valid_1",
                    mode=InferenceMode.DEDUCTIVE,
                    statement="Demand is within capacity",
                    formal_expression="demand <= capacity",
                    confidence=0.8,
                ),
                HypothesisNode(
                    node_id="hyp_invalid_contradiction",
                    mode=InferenceMode.DEDUCTIVE,
                    statement="Demand exceeds capacity but is simultaneously zero",
                    formal_expression="And(demand > capacity, demand == 0)", # Contradicts capacity == 100
                    confidence=0.6,
                ),
            ]
        elif node.node_id == "hyp_valid_1":
            return [
                HypothesisNode(
                    node_id="hyp_valid_step2",
                    mode=InferenceMode.DEDUCTIVE,
                    statement="Demand is strictly positive",
                    formal_expression="demand > 0",
                    confidence=0.9,
                )
            ]
        return []

    dag = searcher.search_dag(problem, candidate_gen)

    # Assertions
    assert "hyp_valid_1" in dag.nodes
    assert dag.nodes["hyp_valid_1"].is_pruned is False

    assert "hyp_invalid_contradiction" in dag.nodes
    assert dag.nodes["hyp_invalid_contradiction"].is_pruned is True
    assert len(dag.unsat_cores_detected) > 0

    assert "hyp_valid_step2" in dag.nodes
    assert dag.nodes["hyp_valid_step2"].is_pruned is False

    # Best trajectory should follow valid steps
    assert "hyp_valid_step2" in dag.best_trajectory

    print(f"[TEST_HYPER_SEARCH]: PASS. Best trajectory: {dag.best_trajectory}, Pruned nodes: {dag.pruned_count}")


if __name__ == "__main__":
    test_hyper_search_pruning()
