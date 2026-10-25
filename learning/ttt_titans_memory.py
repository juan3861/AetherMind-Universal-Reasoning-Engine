"""
Titans & Test-Time Training (TTT) Memory Layer (Google Research & Stanford Paradigm)
2077 Neural Surprise Signal & Adaptive Weight Decay Memory
"""

import time
import math
import numpy as np
from typing import Dict, List, Optional, Tuple, Any


class TitansTTTMemory:
    """
    Test-Time Training (TTT) Memory based on the Titans architecture (Google Research / Stanford).
    Replaces static memory with an online-updatable fast-weight associative matrix.
    Computes a neural 'Surprise Signal':
    - Low surprise -> Memory ignores the proposition (saves compute).
    - High surprise -> Triggers online gradient update with momentum and weight decay.
    """

    def __init__(
        self,
        embedding_dim: int = 64,
        learning_rate: float = 0.05,
        momentum: float = 0.9,
        weight_decay: float = 0.01,
        surprise_threshold: float = 0.40,
    ):
        self.dim = embedding_dim
        self.lr = learning_rate
        self.momentum = momentum
        self.weight_decay = weight_decay
        self.surprise_threshold = surprise_threshold

        # Fast-weights associative memory matrix M in R^{dim x dim}
        self.M = np.zeros((self.dim, self.dim), dtype=np.float32)
        # Momentum velocity buffer
        self.velocity = np.zeros((self.dim, self.dim), dtype=np.float32)

        # Log of consolidated surprise events
        self.surprise_history: List[Dict[str, Any]] = []

    def _hash_to_vector(self, text: str) -> np.ndarray:
        """Deterministic projection of text to a normalized vector in R^{dim}."""
        # Simple high-dispersion hashing for zero external dependency overhead
        vec = np.zeros(self.dim, dtype=np.float32)
        for i, char in enumerate(text):
            idx = (ord(char) * 31 + i * 17) % self.dim
            vec[idx] += 1.0
        norm = np.linalg.norm(vec)
        return vec / (norm if norm > 0 else 1.0)

    def compute_surprise(self, key_text: str, value_text: str) -> Tuple[float, np.ndarray, np.ndarray]:
        """
        Calculates the reconstruction surprise:
        Surprise = || M * k - v ||^2 (squared L2 distance)
        """
        k = self._hash_to_vector(key_text)
        v = self._hash_to_vector(value_text)

        # Associative readout from fast-weight memory
        v_pred = np.dot(self.M, k)
        error = v_pred - v
        surprise_scalar = float(np.sum(error ** 2))

        return surprise_scalar, k, error

    def forward_readout(self, key_text: str) -> np.ndarray:
        """Associative memory query: v_hat = M * k"""
        k = self._hash_to_vector(key_text)
        return np.dot(self.M, k)

    def test_time_training_step(self, key_text: str, value_text: str) -> Dict[str, Any]:
        """
        Executes a single step of Test-Time Training (TTT):
        If surprise exceeds threshold, updates fast-weights M with gradient descent.
        """
        start_ns = time.time_ns()
        surprise, k, error = self.compute_surprise(key_text, value_text)

        is_updated = False
        if surprise >= self.surprise_threshold:
            # Gradient: dL/dM = 2 * (v_pred - v) (outer) k^T
            grad_M = 2.0 * np.outer(error, k)

            # Update momentum velocity: v = momentum * v + lr * grad
            self.velocity = self.momentum * self.velocity + self.lr * grad_M

            # Weight decay (adaptive forgetting of old noise): M = (1 - decay) * M - velocity
            self.M = (1.0 - self.weight_decay) * self.M - self.velocity
            is_updated = True

            self.surprise_history.append({
                "key": key_text[:40],
                "surprise": round(surprise, 4),
                "timestamp_ns": start_ns,
            })

        duration_us = (time.time_ns() - start_ns) / 1000.0

        return {
            "surprise_scalar": round(surprise, 4),
            "updated_fast_weights": is_updated,
            "duration_us": round(duration_us, 2),
            "memory_norm": float(np.linalg.norm(self.M)),
        }
