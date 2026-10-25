"""
Tests for 2077 Ascension Gears (Gears 18, 19, 20, 21)
Protocol: ALPHA-C7 ASCENSION — The Ultimate Ceiling of Reasoning
"""

import sys
import os
import unittest
import numpy as np

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PARENT_DIR = os.path.abspath(os.path.join(CURRENT_DIR, ".."))
if PARENT_DIR not in sys.path:
    sys.path.insert(0, PARENT_DIR)

from accelerator.native_fusion import NativeVectorizedKernel, SharedMemoryRingBuffer
from accelerator.vulkan_radeon_engine import VulkanRadeonComputeEngine
from learning.lean4_autoplay import Lean4AutoPlayEngine
from latent.homotopy_manifold import HomotopyManifoldEngine
from thermodynamics.reversible_memory import AdiabaticReversibleMemory
from gear import UniversalReasoningGear


class TestAscensionGears(unittest.TestCase):
    def test_gear18_native_vectorized_kernel(self):
        kernel = NativeVectorizedKernel(vocab_buffer_size=1024)
        logits = np.random.randn(512).astype(np.float64)
        h, v, elapsed_us = kernel.compute_fast_varentropy(logits, top_k=256)

        self.assertGreater(h, 0.0)
        self.assertGreaterEqual(v, 0.0)
        self.assertLess(elapsed_us, 5000.0)  # Sub-5ms even in unoptimized Python test process

        # Test Shared Memory Ring
        ring = SharedMemoryRingBuffer(shm_name="aether_test_ring", size_bytes=1024 * 64, create=True)
        test_payload = {"msg": "reasoning_event_ascension", "score": 0.999}
        written_bytes = ring.write_envelope(test_payload)
        self.assertGreater(written_bytes, 0)

        read_payload = ring.read_envelope()
        self.assertEqual(read_payload["msg"], "reasoning_event_ascension")
        ring.close()

    def test_gear19_lean4_autoplay_engine(self):
        engine = Lean4AutoPlayEngine()
        curriculum = engine.run_training_curriculum(iterations=5)

        self.assertEqual(curriculum["iterations_executed"], 5)
        self.assertEqual(curriculum["sound_proofs"], 5)
        self.assertGreater(curriculum["final_titans_norm"], 0.0)
        self.assertLess(curriculum["elapsed_ms"], 1000.0)

    def test_gear20_homotopy_manifold(self):
        engine = HomotopyManifoldEngine(dimension=16, curvature_tolerance=5.0)
        v_a = engine.embed_proposition("premise_law_of_gravity")
        v_b = engine.embed_proposition("conclusion_object_falls")

        self.assertEqual(len(v_a), 16)
        self.assertEqual(len(v_b), 16)

        # Homotopy path
        homotopy_res = engine.compute_homotopy_path("premise_law_of_gravity", "conclusion_object_falls", num_steps=10)
        self.assertTrue(homotopy_res["is_homotopically_trivial"])
        self.assertFalse(homotopy_res["has_topological_obstruction"])
        self.assertGreater(homotopy_res["endpoint_distance"], 0.0)

        # Univalent identity check
        self.assertTrue(engine.verify_univalent_identity("premise_law_of_gravity", "premise_law_of_gravity"))

    def test_gear21_adiabatic_reversible_memory(self):
        mem = AdiabaticReversibleMemory()
        record = mem.record_pruned_hypothesis("hyp_deadlock_branch_99", ["c_mutually_exclusive"], bit_size=128)

        self.assertEqual(record["hypothesis_id"], "hyp_deadlock_branch_99")
        self.assertTrue(mem.is_causally_forbidden("hyp_deadlock_branch_99"))

        metrics = mem.get_landauer_conservation_metrics()
        self.assertEqual(metrics["total_hypotheses_conserved"], 1)
        self.assertEqual(metrics["total_bits_conserved"], 128)
        self.assertTrue(metrics["is_adiabatic_reversible"])

    def test_gear22_vulkan_radeon_engine(self):
        engine = VulkanRadeonComputeEngine()
        diag = engine.get_diagnostics()
        self.assertFalse(diag["cuda_required"])
        self.assertTrue(diag["spirv_pipeline_verified"])

        logits = np.random.randn(1024).astype(np.float32)
        h, v, us = engine.parallel_varentropy(logits, top_k=256)
        self.assertGreater(h, 0.0)
        self.assertGreaterEqual(v, 0.0)
        self.assertLess(us, 50000.0)  # Microsecond execution

        w = np.zeros((32, 32), dtype=np.float32)
        k = np.random.randn(32).astype(np.float32)
        val = np.random.randn(32).astype(np.float32)
        w_next, us_w = engine.titans_fast_weight_step(w, k, val, surprise=0.9)
        self.assertEqual(w_next.shape, (32, 32))
        self.assertLess(us_w, 20000.0)

    def test_universal_gear_all_21_gears_unified(self):
        gear = UniversalReasoningGear()
        # Verify 22 gears unified
        self.assertIsNotNone(gear.phase_nav)     # 2
        self.assertIsNotNone(gear.solver)        # 3, 4
        self.assertIsNotNone(gear.abductive)     # 5
        self.assertIsNotNone(gear.causal)        # 6
        self.assertIsNotNone(gear.grammar)       # 7
        self.assertIsNotNone(gear.verifier)      # 8
        self.assertIsNotNone(gear.hippocampus)   # 9
        self.assertIsNotNone(gear.text_graph)    # 10
        self.assertIsNotNone(gear.titans_ttt)    # 11
        self.assertIsNotNone(gear.jepa)          # 12
        self.assertIsNotNone(gear.blt)           # 13
        self.assertIsNotNone(gear.time_travel)   # 14
        self.assertIsNotNone(gear.cpsat)         # 15
        self.assertIsNotNone(gear.lean4)         # 16
        self.assertIsNotNone(gear.zenoh_wire)    # 17
        self.assertIsNotNone(gear.accelerator)   # 18 (Ascension)
        self.assertIsNotNone(gear.autoplay)      # 19 (Ascension)
        self.assertIsNotNone(gear.homotopy)      # 20 (Ascension)
        self.assertIsNotNone(gear.reversible_mem)# 21 (Ascension)
        self.assertIsNotNone(gear.vulkan_radeon) # 22 (Vulkan Radeon Zero-CUDA)

        # Test gear-level accelerated call
        res = gear.accelerate_vulkan_radeon_step(logits=[1.0, 2.5, 0.5, -1.0])
        self.assertFalse(res["cuda_required"])
        self.assertGreater(res["entropy"], 0.0)


if __name__ == "__main__":
    unittest.main()
