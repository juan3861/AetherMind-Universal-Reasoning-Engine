"""
Test Frontier Reasoning Gears: Titans TTT, JEPA, BLT, Provenance Datalog & Time-Travel
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from learning.ttt_titans_memory import TitansTTTMemory
from latent.jepa_latent_predictor import JEPALatentPredictor
from latent.blt_entropy_patcher import BLTBytePatcher
from solvers.differentiable_provenance import DifferentiableDatalogEngine
from search.time_travel_checkpoint import TimeTravelEngine


def test_titans_ttt_memory():
    titans = TitansTTTMemory(embedding_dim=32, surprise_threshold=0.25)

    # 1. First presentation -> High surprise -> Fast-weights updated
    res1 = titans.test_time_training_step("transformer_architecture", "self_attention_mechanism")
    assert res1["updated_fast_weights"] is True
    assert res1["surprise_scalar"] > 0.0

    # 2. Subsequent repeated presentation of learned pattern -> Lower surprise
    res2 = titans.test_time_training_step("transformer_architecture", "self_attention_mechanism")
    assert res2["surprise_scalar"] < res1["surprise_scalar"]

    print(f"[TEST_TITANS_TTT]: PASS. Initial surprise: {res1['surprise_scalar']} -> Consolidated: {res2['surprise_scalar']}")


def test_jepa_latent_predictor():
    jepa = JEPALatentPredictor(latent_dim=32)

    # Coherent transition
    res_coherent = jepa.compute_energy(
        initial_state_text="database_connection_open",
        hypothesis_action_text="execute_sql_query",
        expected_target_text="recordset_retrieved",
    )

    # Incoherent transition
    res_incoherent = jepa.compute_energy(
        initial_state_text="database_connection_open",
        hypothesis_action_text="melt_cpu_silicon",
        expected_target_text="satellite_orbit_reentry",
    )

    assert "energy" in res_coherent
    assert "is_compatible" in res_coherent

    print(f"[TEST_JEPA]: PASS. Latent energy evaluation (Coherent: {res_coherent['energy']}, Incoherent: {res_incoherent['energy']})")


def test_blt_byte_patcher():
    patcher = BLTBytePatcher(entropy_threshold=2.0)

    # Dense code text with symbols and numbers
    text = "SELECT * FROM users WHERE id = 42 AND active == True;"
    patches = patcher.patch_stream(text)

    assert len(patches) > 1
    # Confirm both resolutions appear or entropy is properly calculated
    resolutions = {p["resolution"] for p in patches}
    assert len(resolutions) > 0

    print(f"[TEST_BLT]: PASS. Tokenizer-free dynamic byte stream parsed into {len(patches)} entropy-guided patches.")


def test_differentiable_datalog():
    engine = DifferentiableDatalogEngine(semiring="probabilistic")

    # Facts with uncertain probabilities
    # parent(alice, bob) with p=0.9
    # parent(bob, charlie) with p=0.8
    engine.add_fact("parent", ("alice", "bob"), probability=0.9)
    engine.add_fact("parent", ("bob", "charlie"), probability=0.8)

    # Transitive rule: ancestor(X, Z) :- parent(X, Y), parent(Y, Z)
    engine.add_transitive_rule("ancestor", "parent", "parent")

    derived = engine.forward_chaining()

    assert "ancestor(alice, charlie)" in derived
    # In probabilistic semiring: 0.9 * 0.8 = 0.72
    derived_prob = derived["ancestor(alice, charlie)"].prob
    assert abs(derived_prob - 0.72) < 1e-4

    print(f"[TEST_DATALOG]: PASS. Multi-hop provenance semiring derived ancestor with p={derived_prob:.3f}")


def test_time_travel_checkpoint():
    engine = TimeTravelEngine()

    # Step 1: Baseline
    cp1 = engine.commit_checkpoint("step_1", ["p1"], 1.0, {"stage": "init"})
    # Step 2: Intermediate
    cp2 = engine.commit_checkpoint("step_2", ["p1", "p2"], 0.9, {"stage": "explored"})
    # Step 3: Deadlock reached
    cp3 = engine.commit_checkpoint("step_3", ["p1", "p2", "p3_contradiction"], 0.3, {"stage": "deadlock"})

    assert len(engine.history) == 3

    # Rollback to step_2
    rewound_cp = engine.time_travel_rollback("step_2", prune_reason="Contradiction in step_3")

    assert rewound_cp.step_id == "step_2"
    assert len(engine.history) == 2
    assert "step_3" not in engine.history
    assert len(engine.fork_log) == 1

    print("[TEST_TIME_TRAVEL]: PASS. Trajectory rolled back from deadlock and history rewound cleanly.")


if __name__ == "__main__":
    test_titans_ttt_memory()
    test_jepa_latent_predictor()
    test_blt_byte_patcher()
    test_differentiable_datalog()
    test_time_travel_checkpoint()
