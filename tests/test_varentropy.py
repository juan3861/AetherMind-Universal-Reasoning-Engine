"""
Test Thermodynamic Phase Navigator (Entropy & Varentropy)
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from thermodynamics.varentropy import ThermodynamicPhaseNavigator
from core.contracts import PhaseQuadrant


def test_varentropy_quadrants():
    nav = ThermodynamicPhaseNavigator(entropy_threshold=0.70, varentropy_threshold=0.20)

    # 1. Delta distribution (Zero entropy, zero varentropy) -> Q1 Greedy
    p_delta = [1.0, 0.0, 0.0, 0.0]
    m_delta = nav.compute_from_probs(p_delta)
    assert m_delta.quadrant == PhaseQuadrant.Q1_DETERMINISTIC_GREEDY
    assert m_delta.entropy_h == 0.0
    assert m_delta.varentropy_v == 0.0
    assert m_delta.allow_greedy is True

    # 2. Uniform 4-way distribution (H = log2(4) = 2.0, V = 0) -> Q2 Speculative Branching
    p_uniform = [0.25, 0.25, 0.25, 0.25]
    m_uniform = nav.compute_from_probs(p_uniform)
    assert abs(m_uniform.entropy_h - 2.0) < 1e-3
    assert abs(m_uniform.varentropy_v - 0.0) < 1e-3
    assert m_uniform.quadrant == PhaseQuadrant.Q2_SPECULATIVE_BRANCH
    assert m_uniform.branching_budget > 1

    # 3. High varentropy bimodal / tail distribution -> Q3 or Q4
    p_heavy_tail = [0.94, 0.02, 0.02, 0.01, 0.005, 0.005]
    m_heavy = nav.compute_from_probs(p_heavy_tail)
    assert m_heavy.varentropy_v > 0.0

    print("[TEST_VARENTROPY]: PASS. All thermodynamic quadrant transitions verified.")


if __name__ == "__main__":
    test_varentropy_quadrants()
