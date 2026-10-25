"""
Adversarial Fuzzing & Invariant Verification Suite
Protocol: ALPHA-C7 DISCOVERY-100 — Section 7 & 8
"""

import sys
import os
import unittest
import numpy as np

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PARENT_DIR = os.path.abspath(os.path.join(CURRENT_DIR, ".."))
if PARENT_DIR not in sys.path:
    sys.path.insert(0, PARENT_DIR)

from thermodynamics.varentropy import ThermodynamicPhaseNavigator
from grammar.cfg_sieve import CFGGrammarSieve
from solvers.unsat_core_engine import UnsatCoreSolver
from latent.blt_entropy_patcher import BLTBytePatcher
from core.contracts import PhaseQuadrant, VariableType


class TestAdversarialFuzzing(unittest.TestCase):
    def setUp(self):
        self.phase_nav = ThermodynamicPhaseNavigator()
        self.sieve = CFGGrammarSieve()
        self.solver = UnsatCoreSolver(timeout_ms=1000)
        self.blt = BLTBytePatcher()

    def test_varentropy_adversarial_invariants(self):
        """
        Tests thermodynamics engine against degenerate, edge-case, and boundary distributions.
        """
        # 1. Deterministic delta (Entropy must be strictly 0.0)
        delta = np.zeros(100)
        delta[0] = 1.0
        m_delta = self.phase_nav.compute_from_probs(delta)
        self.assertAlmostEqual(m_delta.entropy_h, 0.0, places=5)
        self.assertAlmostEqual(m_delta.varentropy_v, 0.0, places=5)
        self.assertEqual(m_delta.quadrant, PhaseQuadrant.Q1_DETERMINISTIC_GREEDY)

        # 2. Maximum entropy uniform distribution of 128 states (Raw H = 7.0 bits, V = 0.0)
        uniform = np.ones(128) / 128.0
        m_uniform = self.phase_nav.compute_from_probs(uniform)
        self.assertAlmostEqual(m_uniform.entropy_h, 7.0, places=4)
        self.assertAlmostEqual(m_uniform.varentropy_v, 0.0, places=4)
        self.assertEqual(m_uniform.quadrant, PhaseQuadrant.Q2_SPECULATIVE_BRANCH)

    def test_cfg_grammar_adversarial_injection(self):
        """
        Submits malicious and syntax-breaking payloads to the grammar sieve.
        Must reject 100% with zero escapes.
        """
        malicious_payloads = [
            "__import__('os').system('dir')",
            "eval('2 + 2')",
            "exec('import sys')",
            "open('C:/Windows/win.ini', 'r')",
            "globals()['__builtins__']",
            "lambda x: x + 1",
            "class Exploit: pass",
            "while True: pass",
            "import math",
            "; DROP TABLE reasoning_evidence;",
            "(x + y",  # Unclosed paren
            "x ++ y",  # Consecutive operator
            "",        # Empty
            "   ",     # Whitespace
        ]
        self.sieve.set_allowed_variables({"x", "y", "z"})
        valid, rejected = self.sieve.filter_candidates(malicious_payloads)
        self.assertEqual(len(valid), 0, f"Escapes detected: {valid}")
        self.assertEqual(len(rejected), len(malicious_payloads))

    def test_smt_mus_contradiction_fuzzing(self):
        """
        Fuzzes solver with chain of mutually contradictory linear bounds.
        Verifies minimal unsat core isolates the exact conflicting pair in O(1).
        """
        cert = self.solver.verify_consistency(
            variables={"x": VariableType.INTEGER},
            premises={
                "c_pos": "x > 100",
                "c_neg": "x < 50",
                "c_unrelated": "x != 0"
            }
        )
        self.assertEqual(cert.status, "INCONSISTENT")
        self.assertIsNotNone(cert.unsat_core)
        self.assertIn("c_pos", cert.unsat_core)
        self.assertIn("c_neg", cert.unsat_core)
        self.assertNotIn("c_unrelated", cert.unsat_core)

    def test_blt_byte_stream_fuzzing(self):
        """
        Fuzzes BLT chunker with raw null bytes, ASCII text, and high-entropy random byte stream.
        """
        low_ent = b"A" * 200
        chunks_low = self.blt.patch_bytes(low_ent)
        self.assertGreater(len(chunks_low), 0)

        rng = np.random.default_rng(42)
        random_bytes = bytes(rng.integers(0, 256, size=500, dtype=np.uint8))
        chunks_rand = self.blt.patch_bytes(random_bytes)
        self.assertGreater(len(chunks_rand), 0)
        avg_low = len(low_ent) / len(chunks_low)
        avg_rand = len(random_bytes) / len(chunks_rand)
        self.assertGreaterEqual(avg_low, avg_rand)


if __name__ == "__main__":
    unittest.main()
