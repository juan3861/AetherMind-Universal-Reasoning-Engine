"""
Thermodynamic Phase-Space Engine (Shannon Entropy & Varentropy)
2077 Inference-Time Compute Scaling & Dynamic Deliberation
"""

import os
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import math
from typing import List, Tuple, Sequence, Optional
import numpy as np

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from core.contracts import VarentropyMetrics, PhaseQuadrant


class ThermodynamicPhaseNavigator:
    """
    Computes thermodynamic statistics (Entropy H and Varentropy V)
    over probability distributions or logits to navigate cognitive phase space.
    """

    def __init__(
        self,
        entropy_threshold: float = 0.70, # Normalized entropy threshold H / log2(N)
        varentropy_threshold: float = 0.25, # Normalized varentropy threshold
    ):
        self.entropy_threshold = entropy_threshold
        self.varentropy_threshold = varentropy_threshold

    def compute_from_probs(self, probs: Sequence[float]) -> VarentropyMetrics:
        """
        Computes H and V from a normalized probability distribution.
        p_i in [0, 1], sum(p_i) == 1.
        """
        arr = np.array(probs, dtype=np.float64)
        arr = arr[arr > 1e-12] # Filter zeros to prevent log2(0)
        n = len(arr)
        if n <= 1:
            return VarentropyMetrics(
                entropy_h=0.0,
                varentropy_v=0.0,
                kurtosis=0.0,
                quadrant=PhaseQuadrant.Q1_DETERMINISTIC_GREEDY,
                temperature_suggested=0.0,
                branching_budget=1,
                allow_greedy=True,
            )

        arr = arr / np.sum(arr) # Renormalize
        log2_p = np.log2(arr)
        surprise = -log2_p

        # Shannon Entropy H(p) = E[surprise]
        h = float(np.sum(arr * surprise))

        # Varentropy V(p) = Var[surprise] = E[(surprise - H)^2]
        delta_sq = (surprise - h) ** 2
        v = float(np.sum(arr * delta_sq))

        # Normalized entropy: h_norm in [0, 1]
        max_h = math.log2(n) if n > 1 else 1.0
        h_norm = h / max_h if max_h > 0 else 0.0
        v_norm = v / (max_h ** 2) if max_h > 0 else 0.0

        # Kurtosis (excess kurtosis of surprise)
        if v > 1e-9:
            fourth_moment = np.sum(arr * ((surprise - h) ** 4))
            kurtosis = float(fourth_moment / (v ** 2) - 3.0)
        else:
            kurtosis = 0.0

        quadrant, temp, branches, allow_greedy = self._classify_phase(h_norm, v_norm)

        return VarentropyMetrics(
            entropy_h=round(h, 4),
            varentropy_v=round(v, 4),
            kurtosis=round(kurtosis, 4),
            quadrant=quadrant,
            temperature_suggested=temp,
            branching_budget=branches,
            allow_greedy=allow_greedy,
        )

    def compute_from_logits(
        self,
        logits: Sequence[float],
        temperature: float = 1.0,
        top_k: Optional[int] = 512,
    ) -> VarentropyMetrics:
        """
        Softmax transformation followed by H & V computation.
        Applies O(N) top-k sparsification for massive vocabs (e.g. 128k) to achieve sub-millisecond compute.
        """
        arr = np.array(logits, dtype=np.float32)
        n = len(arr)

        # High-performance Top-K sparsification for large vocabs
        if top_k is not None and n > top_k:
            # np.argpartition is O(N), much faster than full sorting
            idx = np.argpartition(arr, -top_k)[-top_k:]
            arr = arr[idx]

        if temperature > 0:
            arr = arr / temperature

        # Numerical stability shift
        shift_arr = arr - np.max(arr)
        exp_arr = np.exp(shift_arr)
        sum_exp = np.sum(exp_arr)
        probs = exp_arr / (sum_exp if sum_exp > 0 else 1.0)
        return self.compute_from_probs(probs)

    def _classify_phase(self, h: float, v: float) -> Tuple[PhaseQuadrant, float, int, bool]:
        """
        4-Quadrant classification with control parameters for test-time scaling:
        - Q1: Low H, Low V -> Instant deterministic path.
        - Q2: High H, Low V -> Controlled logical bifurcation (branching search).
        - Q3: Low H, High V -> Confident hallucination trap -> penalize greedy, trigger audit.
        - Q4: High H, High V -> Maximum epistemic fog -> backtrack or request evidence.
        """
        is_high_h = h >= self.entropy_threshold
        is_high_v = v >= self.varentropy_threshold

        if not is_high_h and not is_high_v:
            # Q1: High certainty, low dispersion
            return (PhaseQuadrant.Q1_DETERMINISTIC_GREEDY, 0.0, 1, True)
        elif is_high_h and not is_high_v:
            # Q2: True bifurcation between multiple plausible hypotheses
            return (PhaseQuadrant.Q2_SPECULATIVE_BRANCH, 0.7, 4, False)
        elif not is_high_h and is_high_v:
            # Q3: Bimodal or heavy-tailed tail with high risk of false certainty
            return (PhaseQuadrant.Q3_CONFIDENT_TRAP, 0.85, 2, False)
        else:
            # Q4: High entropy & high varentropy (chaos/fog)
            return (PhaseQuadrant.Q4_COGNITIVE_FOG, 0.4, 1, False)
