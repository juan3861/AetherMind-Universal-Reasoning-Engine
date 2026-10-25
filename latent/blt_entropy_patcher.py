"""
Byte Latent Transformer (BLT) Dynamic Entropy Patcher (Meta FAIR Paradigm)
2077 Tokenizer-Free Byte-Level Adaptive Deliberation
"""

import time
import math
from typing import List, Dict, Tuple, Any
from collections import Counter


class BLTBytePatcher:
    """
    BLT Paradigm: Operates directly on raw bytes, grouping them dynamically
    into variable-sized patches based on local Shannon entropy.
    Allocates high compute (fine 1-byte resolution) on dense logic/syntax,
    and fast coarse compute (large patches) on predictable text.
    """

    def __init__(self, entropy_threshold: float = 2.5, min_patch: int = 1, max_patch: int = 16):
        self.entropy_threshold = entropy_threshold
        self.min_patch = min_patch
        self.max_patch = max_patch

    def compute_local_byte_entropy(self, byte_window: bytes) -> float:
        """Calculates Shannon entropy over a window of bytes."""
        if not byte_window:
            return 0.0
        n = len(byte_window)
        counts = Counter(byte_window)
        entropy = 0.0
        for count in counts.values():
            p = count / n
            entropy -= p * math.log2(p)
        return entropy

    def patch_bytes(self, raw_bytes: bytes) -> List[Dict[str, Any]]:
        """
        Dynamically segments input raw bytes into byte patches guided by entropy.
        """
        patches = []
        i = 0
        n = len(raw_bytes)

        while i < n:
            window_size = min(self.max_patch, n - i)
            window = raw_bytes[i : i + window_size]

            local_entropy = self.compute_local_byte_entropy(window)

            if local_entropy >= self.entropy_threshold:
                current_patch_len = max(self.min_patch, window_size // 4)
                resolution = "FINE_GRAINED"
            else:
                current_patch_len = window_size
                resolution = "COARSE_FAST"

            patch_chunk = raw_bytes[i : i + current_patch_len]
            patches.append({
                "patch_id": len(patches),
                "byte_length": len(patch_chunk),
                "text": patch_chunk.decode("utf-8", errors="replace"),
                "local_entropy": round(local_entropy, 3),
                "resolution": resolution,
            })
            i += current_patch_len

        return patches

    def patch_stream(self, text: str) -> List[Dict[str, Any]]:
        """
        Dynamically segments input text into byte patches guided by entropy.
        """
        raw_bytes = text.encode("utf-8")
        return self.patch_bytes(raw_bytes)
