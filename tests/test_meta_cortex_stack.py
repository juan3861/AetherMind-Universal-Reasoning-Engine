"""
Test Meta-Cortex Stack: HippoRAG 2, TextGrad Backpropagation & OpenAI Reverse Proxy
"""

import sys
import os
import asyncio
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from memory.hippocampal_graph import HippocampalGraphMemory
from optimization.textual_backprop import TextVariable, TextualLoss, TextualOptimizer, ComputationalTextGraph
from proxy.meta_cortex_proxy import MetaCortexProxy, ChatCompletionRequest, ChatMessage


def test_hipporag_pagerank():
    hippo = HippocampalGraphMemory()

    # Ingest propositions with entity bindings
    hippo.ingest_proposition("prop_1", "DeepSeek-V4 uses MoE architecture with 9B active parameters", ["DeepSeek", "MoE", "Architecture"])
    hippo.ingest_proposition("prop_2", "MoE routing requires high memory bandwidth to avoid LDS serialization", ["MoE", "Memory", "LDS", "Bandwidth"])
    hippo.ingest_proposition("prop_3", "Polaris RX 580 has 248 GB/s bandwidth under tRFC 168 straps", ["Polaris", "Bandwidth", "VRAM", "Timing"])

    # Query: Starting from "DeepSeek", can PageRank reach "Bandwidth" and "prop_2" via 2-3 hops?
    results = hippo.retrieve_associative_subgraph(["DeepSeek"], top_k_nodes=6)

    retrieved_ids = [r[0] for r in results]
    assert "prop_1" in retrieved_ids
    assert "MoE" in retrieved_ids
    # Multi-hop retrieval bubbles up prop_2 because it's connected through MoE!
    assert "prop_2" in retrieved_ids

    print(f"[TEST_HIPPORAG]: PASS. Multi-hop associative retrieval verified: {retrieved_ids}")


def test_textgrad_backpropagation():
    graph = ComputationalTextGraph()

    # Forward: create text variable
    system_prompt = TextVariable("You are a concise reasoning assistant.", role_description="system_prompt")
    reasoning_step = TextVariable("The power total is 4*20 + 2*150 = 380W.", role_description="math_derivation")
    reasoning_step.parents.append(system_prompt)

    # Loss evaluator: checks power budget limit
    def power_limit_evaluator(text: str):
        if "380W" in text:
            return 1.0, "Critical constraint violation: 380W exceeds hard budget limit of 250W. Reduce GPU allocation."
        return 0.0, ""

    loss = TextualLoss(evaluator_fn=power_limit_evaluator)
    scalar_loss, grad = loss.compute(reasoning_step)

    assert scalar_loss == 1.0
    assert "exceeds hard budget" in grad

    # Backward pass through computational text graph
    graph.backward(reasoning_step, grad)

    # Verify that textual gradient propagated to parent system prompt
    assert len(reasoning_step.gradients) > 0
    assert len(system_prompt.gradients) > 0
    assert "Feedback propagated" in system_prompt.gradients[0]

    # Optimizer step
    optimizer = TextualOptimizer([reasoning_step, system_prompt])
    optimizer.step()

    assert "[Self-Correction Applied]" in reasoning_step.value
    assert len(reasoning_step.gradients) == 0 # Cleared after step

    print("[TEST_TEXTGRAD]: PASS. Textual gradient backpropagation & parameter update verified.")


def test_openai_proxy_interceptor():
    proxy = MetaCortexProxy(upstream_url="http://localhost:8080/v1")
    client = TestClient(proxy.app)

    # Test GET /health
    res_health = client.get("/health")
    assert res_health.status_code == 200
    assert res_health.json()["status"] == "healthy"

    # Test GET /v1/models
    res_models = client.get("/v1/models")
    assert res_models.status_code == 200
    model_ids = [m["id"] for m in res_models.json()["data"]]
    assert "meta-cortex-2077" in model_ids

    # Test POST /v1/chat/completions (Deliberative reasoning path)
    payload = {
        "model": "meta-cortex-2077",
        "messages": [
            {"role": "user", "content": "Prove that the constraint system is logically consistent."}
        ],
        "temperature": 0.0,
    }

    res_chat = client.post("/v1/chat/completions", json=payload)
    assert res_chat.status_code == 200
    data = res_chat.json()

    assert data["object"] == "chat.completion"
    assert "choices" in data and len(data["choices"]) > 0
    message = data["choices"][0]["message"]
    assert message["role"] == "assistant"
    assert "Análise Deliberativa Concluída" in message["content"]
    assert "proof_certificate" in data["meta_cortex"]
    assert data["meta_cortex"]["deliberative_mode"] is True

    print("[TEST_OPENAI_PROXY]: PASS. Full OpenAI-compatible proxy interceptor verified.")


if __name__ == "__main__":
    test_hipporag_pagerank()
    test_textgrad_backpropagation()
    test_openai_proxy_interceptor()
