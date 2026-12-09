"""
Multi-Tier Adaptive LLM Router (Tier-0 Local :8088 <-> Tier-1 Ollama / Frontier API)
AetherMind SOTA v6 — Failover & Varentropy-Gated Escalation Engine.

Routes automatically across configured OpenAI-compatible or local endpoints:
  - Tier-0: Local `llama-server` (`http://127.0.0.1:8088/v1`, Qwen3-0.6B)
  - Tier-1 (optional via env): `AETHER_FRONTIER_URL` + `AETHER_FRONTIER_API_KEY`,
    `OPENAI_API_KEY`, `DEEPSEEK_API_KEY`, `OPENROUTER_API_KEY`, or local Ollama (`127.0.0.1:11434`).
Never fabricates external calls: stays 100% deterministic offline on Tier-0 when external
credentials/services are absent, and reports live `tier_used` + failover telemetry.
"""

from __future__ import annotations

import dataclasses
import json
import os
import time
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional


@dataclasses.dataclass
class TierEndpoint:
    tier_id: str
    name: str
    base_url: str
    model: str
    api_key: str = ""
    timeout_s: float = 30.0
    is_local: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return {
            "tier_id": self.tier_id,
            "name": self.name,
            "base_url": self.base_url,
            "model": self.model,
            "has_api_key": bool(self.api_key),
            "timeout_s": self.timeout_s,
            "is_local": self.is_local,
        }


class MultiTierLLMRouter:
    """
    Varentropy & complexity-aware LLM router with automatic circuit-breaker failover.
    """

    def __init__(
        self,
        local_url: str = "http://127.0.0.1:8088/v1",
        local_model: str = "Qwen3-0.6B-Q8_0.gguf",
    ):
        self.local_url = local_url.rstrip("/")
        self.local_model = local_model
        self._failures: Dict[str, int] = {}
        self._cooldown_until: Dict[str, float] = {}
        self.tiers: List[TierEndpoint] = self._discover_tiers()

    def _discover_tiers(self) -> List[TierEndpoint]:
        tiers: List[TierEndpoint] = [
            TierEndpoint(
                tier_id="tier0_local",
                name="local_llama_server",
                base_url=self.local_url,
                model=os.environ.get("AETHER_LOCAL_MODEL", self.local_model),
                api_key=os.environ.get("AETHER_LOCAL_API_KEY", ""),
                timeout_s=float(os.environ.get("AETHER_LOCAL_TIMEOUT", "30")),
                is_local=True,
            )
        ]

        # Optional custom frontier / OpenAI-compatible tier from env
        f_url = os.environ.get("AETHER_FRONTIER_URL", "").strip()
        f_key = os.environ.get("AETHER_FRONTIER_API_KEY", "").strip()
        if f_url:
            tiers.append(
                TierEndpoint(
                    tier_id="tier1_frontier",
                    name="custom_frontier",
                    base_url=f_url.rstrip("/"),
                    model=os.environ.get("AETHER_FRONTIER_MODEL", "gpt-4o-mini"),
                    api_key=f_key,
                    timeout_s=45.0,
                    is_local=("127.0.0.1" in f_url or "localhost" in f_url),
                )
            )
        elif os.environ.get("DEEPSEEK_API_KEY", "").strip():
            tiers.append(
                TierEndpoint(
                    tier_id="tier1_frontier",
                    name="deepseek",
                    base_url="https://api.deepseek.com/v1",
                    model=os.environ.get("DEEPSEEK_MODEL", "deepseek-chat"),
                    api_key=os.environ["DEEPSEEK_API_KEY"].strip(),
                    timeout_s=45.0,
                    is_local=False,
                )
            )
        elif os.environ.get("OPENROUTER_API_KEY", "").strip():
            tiers.append(
                TierEndpoint(
                    tier_id="tier1_frontier",
                    name="openrouter",
                    base_url="https://openrouter.ai/api/v1",
                    model=os.environ.get("OPENROUTER_MODEL", "deepseek/deepseek-chat"),
                    api_key=os.environ["OPENROUTER_API_KEY"].strip(),
                    timeout_s=45.0,
                    is_local=False,
                )
            )
        elif os.environ.get("OPENAI_API_KEY", "").strip():
            tiers.append(
                TierEndpoint(
                    tier_id="tier1_frontier",
                    name="openai",
                    base_url="https://api.openai.com/v1",
                    model=os.environ.get("OPENAI_MODEL", "gpt-4o-mini"),
                    api_key=os.environ["OPENAI_API_KEY"].strip(),
                    timeout_s=45.0,
                    is_local=False,
                )
            )
        elif os.environ.get("AETHER_OLLAMA_URL", "").strip():
            tiers.append(
                TierEndpoint(
                    tier_id="tier1_ollama",
                    name="ollama_local",
                    base_url=os.environ["AETHER_OLLAMA_URL"].rstrip("/"),
                    model=os.environ.get("AETHER_OLLAMA_MODEL", "qwen2.5-coder:7b"),
                    api_key="",
                    timeout_s=45.0,
                    is_local=True,
                )
            )
        return tiers

    def is_tier_open(self, tier_id: str) -> bool:
        return time.monotonic() < self._cooldown_until.get(tier_id, 0.0)

    def record_success(self, tier_id: str) -> None:
        self._failures[tier_id] = 0
        self._cooldown_until[tier_id] = 0.0

    def record_failure(self, tier_id: str, cooldown_s: float = 15.0) -> None:
        cnt = self._failures.get(tier_id, 0) + 1
        self._failures[tier_id] = cnt
        if cnt >= 2:
            self._cooldown_until[tier_id] = time.monotonic() + cooldown_s

    def select_tier_order(
        self,
        quadrant: str = "Q1",
        code_chars: int = 0,
        prefer_frontier: bool = False,
    ) -> List[TierEndpoint]:
        """Returns ordered failover list based on Varentropy quadrant and payload size."""
        need_frontier = (
            prefer_frontier
            or "Q3" in (quadrant or "")
            or "Q4" in (quadrant or "")
            or code_chars >= 2200
        )
        local = [t for t in self.tiers if t.tier_id == "tier0_local"]
        higher = [t for t in self.tiers if t.tier_id != "tier0_local"]
        ordered = (higher + local) if (need_frontier and higher) else (local + higher)
        healthy = [t for t in ordered if not self.is_tier_open(t.tier_id)]
        return healthy if healthy else ordered

    def status(self) -> Dict[str, Any]:
        return {
            "tiers_configured": [t.to_dict() for t in self.tiers],
            "has_frontier_tier": any(t.tier_id != "tier0_local" for t in self.tiers),
            "circuit_open": {t.tier_id: self.is_tier_open(t.tier_id) for t in self.tiers},
        }

    def chat_completion(
        self,
        messages: List[Dict[str, str]],
        quadrant: str = "Q1",
        code_chars: int = 0,
        temperature: float = 0.2,
        max_tokens: int = 512,
        extra_params: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Calls best healthy tier with automatic failover on error/timeout."""
        order = self.select_tier_order(quadrant=quadrant, code_chars=code_chars)
        errors: List[str] = []
        for ep in order:
            url = f"{ep.base_url}/chat/completions"
            body: Dict[str, Any] = {
                "model": ep.model,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens,
            }
            if extra_params:
                body.update(extra_params)
            headers = {"Content-Type": "application/json"}
            if ep.api_key:
                headers["Authorization"] = f"Bearer {ep.api_key}"
            req = urllib.request.Request(
                url,
                data=json.dumps(body).encode("utf-8"),
                headers=headers,
                method="POST",
            )
            try:
                opener = urllib.request.build_opener(urllib.request.ProxyHandler({})) if ep.is_local else None
                ctx_open = opener.open(req, timeout=ep.timeout_s) if opener else urllib.request.urlopen(req, timeout=ep.timeout_s)
                with ctx_open as resp:
                    parsed = json.loads(resp.read().decode("utf-8"))
                self.record_success(ep.tier_id)
                parsed["_aether_tier_used"] = ep.to_dict()
                return parsed
            except Exception as exc:
                self.record_failure(ep.tier_id)
                errors.append(f"{ep.tier_id}({ep.base_url}): {type(exc).__name__}: {exc}")
        raise RuntimeError("All LLM router tiers failed: " + " | ".join(errors))
