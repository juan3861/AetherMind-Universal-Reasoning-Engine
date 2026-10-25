"""
Benchmark for IPC Latency & Throughput across Staged Transports
Protocol: ALPHA-C7 DISCOVERY-100
"""

import time
import json

def benchmark_ipc_serialization(payload_size_kb: int = 64, iterations: int = 1000) -> dict:
    data = {"sample_key": "x" * (payload_size_kb * 1024)}
    t0 = time.perf_counter()
    for _ in range(iterations):
        raw = json.dumps(data).encode("utf-8")
        _ = json.loads(raw.decode("utf-8"))
    elapsed = time.perf_counter() - t0
    avg_us = (elapsed / iterations) * 1_000_000
    return {
        "payload_size_kb": payload_size_kb,
        "iterations": iterations,
        "avg_latency_us": round(avg_us, 2),
        "throughput_mb_s": round((payload_size_kb * iterations) / (elapsed * 1024), 2)
    }

if __name__ == "__main__":
    res = benchmark_ipc_serialization(64, 500)
    print("IPC Serialization Benchmark:", res)
