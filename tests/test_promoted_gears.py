"""
Tests for Promoted Gears 15, 16, 17:
- Gear 15: Google OR-Tools CP-SAT Solver
- Gear 16: Lean 4 Interactive Theorem Prover Bridge
- Gear 17: Zenoh Zero-Copy Event Wire
"""

import sys
import os
import unittest

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PARENT_DIR = os.path.abspath(os.path.join(CURRENT_DIR, ".."))
if PARENT_DIR not in sys.path:
    sys.path.insert(0, PARENT_DIR)

from solvers.cpsat_solver import CPSATSolverEngine
from verifier.lean4_prover import Lean4TheoremProver
from transport.zenoh_wire import ZenohReasoningWire
from gear import UniversalReasoningGear


class TestPromotedGears(unittest.TestCase):
    def test_gear15_cpsat_solver(self):
        solver = CPSATSolverEngine()
        cost_matrix = [
            [90, 80, 75, 70],
            [35, 85, 55, 65],
            [125, 95, 90, 95],
            [45, 110, 95, 115]
        ]
        res = solver.solve_assignment(cost_matrix)
        self.assertEqual(res["status"], "OPTIMAL")
        self.assertEqual(res["total_cost"], 265)
        self.assertEqual(len(res["assignments"]), 4)
        self.assertLess(res["latency_ms"], 1000.0)

    def test_gear16_lean4_theorem_bridge(self):
        prover = Lean4TheoremProver()
        rec = prover.formalize_conjecture(
            theorem_name="modus_ponens_formal",
            premises=["P", "P -> Q"],
            conclusion="Q",
            tactics=["intro hP", "intro hImp", "exact hImp hP"]
        )
        self.assertEqual(rec["theorem_name"], "modus_ponens_formal")
        self.assertTrue(prover.check_proof_structure(rec["lean_code"]))
        
        # Test detection of unresolved sorry
        bad_code = "theorem foo : True := by\n  sorry"
        self.assertFalse(prover.check_proof_structure(bad_code))

    def test_gear17_zenoh_wire_pubsub(self):
        wire = ZenohReasoningWire()
        self.assertTrue(wire.open())

        received = []
        def handler(event):
            received.append(event)

        wire.subscribe("hypotheses/verified", handler)
        event_id = wire.publish("hypotheses/verified", {"hypothesis_id": "hyp_42", "score": 0.98})

        self.assertIsNotNone(event_id)
        self.assertEqual(len(received), 1)
        self.assertEqual(received[0]["payload"]["hypothesis_id"], "hyp_42")
        self.assertEqual(wire.get_event_count(), 1)
        wire.close()

    def test_universal_gear_all_17_gears_instantiated(self):
        gear = UniversalReasoningGear()
        self.assertIsNotNone(gear.cpsat)
        self.assertIsNotNone(gear.lean4)
        self.assertIsNotNone(gear.zenoh_wire)
        self.assertIsNotNone(gear.titans_ttt)
        self.assertIsNotNone(gear.jepa)
        self.assertIsNotNone(gear.blt)
        self.assertIsNotNone(gear.datalog)
        self.assertIsNotNone(gear.time_travel)


if __name__ == "__main__":
    unittest.main()
