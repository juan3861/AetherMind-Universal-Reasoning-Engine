"""
Test Abductive Hypothesis Generator & Ranking
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from solvers.abductive_asp import AbductiveHypothesisEngine
from core.contracts import VariableType


def test_abductive_diagnosis():
    engine = AbductiveHypothesisEngine()

    variables = {
        "engine_overheated": VariableType.BOOLEAN,
        "coolant_empty": VariableType.BOOLEAN,
        "radiator_blocked": VariableType.BOOLEAN,
        "battery_dead": VariableType.BOOLEAN,
    }

    # Background domain rules
    background = {
        "rule_coolant": "Implies(coolant_empty, engine_overheated)",
        "rule_radiator": "Implies(radiator_blocked, engine_overheated)",
        # battery_dead has no relationship to overheating, but contradicts car running
    }

    # Observed effect: engine is overheated!
    observations = {
        "obs_overheat": "engine_overheated == True",
    }

    # Candidate causes
    candidate_causes = [
        {
            "id": "cause_coolant",
            "statement": "Coolant reservoir is completely empty",
            "expr": "coolant_empty == True",
            "prior": 0.7,
        },
        {
            "id": "cause_radiator",
            "statement": "Radiator airflow is mechanically blocked",
            "expr": "radiator_blocked == True",
            "prior": 0.3,
        },
        {
            "id": "impossible_cause",
            "statement": "Engine is cold (direct contradiction)",
            "expr": "engine_overheated == False",
            "prior": 0.9,
        },
    ]

    ranked = engine.rank_explanations(
        variables=variables,
        background_knowledge=background,
        observed_effects=observations,
        candidate_causes=candidate_causes,
    )

    # 1. The impossible cause must be pruned
    pruned = [r for r in ranked if r.is_pruned]
    assert len(pruned) == 1
    assert pruned[0].node_id == "abductive_impossible_cause"

    # 2. Valid causes must be ordered by posterior probability
    valid = [r for r in ranked if not r.is_pruned]
    assert len(valid) == 2
    assert valid[0].node_id == "abductive_cause_coolant"
    assert valid[0].confidence > valid[1].confidence

    print("[TEST_ABDUCTIVE]: PASS. Diagnostic ranking & contradiction filtering verified.")


if __name__ == "__main__":
    test_abductive_diagnosis()
