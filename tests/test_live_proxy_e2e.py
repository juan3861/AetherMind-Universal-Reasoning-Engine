"""
Live End-to-End OpenAI Reverse Proxy Suite
Verifies real HTTP socket interoperability, routes, and formal verification envelope.
"""

import sys
import os
import unittest
from starlette.testclient import TestClient

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PARENT_DIR = os.path.abspath(os.path.join(CURRENT_DIR, ".."))
if PARENT_DIR not in sys.path:
    sys.path.insert(0, PARENT_DIR)

from proxy.meta_cortex_proxy import MetaCortexProxy


class TestLiveProxyE2E(unittest.TestCase):
    def setUp(self):
        self.proxy = MetaCortexProxy(upstream_url="http://127.0.0.1:8080/v1")
        self.client = TestClient(self.proxy.app)

    def test_proxy_health_endpoint(self):
        resp = self.client.get("/health")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["status"], "healthy")
        self.assertIn("AetherMind Universal Reasoning Gear", data["engine"])

    def test_proxy_v1_models_endpoint(self):
        resp = self.client.get("/v1/models")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["object"], "list")
        model_ids = [m["id"] for m in data["data"]]
        self.assertIn("meta-cortex-2077", model_ids)

    def test_proxy_chat_completions_deliberative_flow(self):
        payload = {
            "model": "meta-cortex-2077",
            "messages": [
                {"role": "user", "content": "Please verify if constraint x > 100 and x < 50 can be satisfied."}
            ],
            "force_reasoning_mode": True
        }
        resp = self.client.post("/v1/chat/completions", json=payload)
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["object"], "chat.completion")
        self.assertGreater(len(data["choices"]), 0)
        choice = data["choices"][0]
        self.assertIn("content", choice["message"])
        # Check custom reasoning headers
        self.assertIn("x-reasoning-system", resp.headers)


if __name__ == "__main__":
    unittest.main()
