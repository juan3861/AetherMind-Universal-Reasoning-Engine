#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AetherMind Universal Reasoning Client SDK (`reasoning_client.py`) — Zero-Dependency Stdlib Plug-in.

Drop-in client for external multi-agent frameworks, IDEs, and pipelines connecting to:
  1) Live HTTP OpenAI/SSE/Reasoning Gateway (`http://127.0.0.1:8090`), OR
  2) Direct embedded `ReasoningModule` when running in-process without HTTP.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any, Dict, Iterator, List, Optional


class ReasoningClient:
    """Lightweight stdlib-only client for the AetherMind Reasoning Proxy Gateway (:8090)."""

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:8090",
        api_key: str = "",
        timeout_s: float = 60.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.timeout_s = float(timeout_s)

    def _headers(self) -> Dict[str, str]:
        h = {"Content-Type": "application/json"}
        if self.api_key:
            h["Authorization"] = f"Bearer {self.api_key}"
        return h

    def _request_json(
        self,
        path: str,
        method: str = "GET",
        payload: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        url = f"{self.base_url}{path}"
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        req = urllib.request.Request(url, data=data, headers=self._headers(), method=method)
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(req, timeout=self.timeout_s) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def health(self) -> Dict[str, Any]:
        return self._request_json("/health", method="GET")

    def metrics(self) -> Dict[str, Any]:
        return self._request_json("/metrics", method="GET")

    def chat(
        self,
        messages: List[Dict[str, str]],
        mode: str = "auto",
        temperature: float = 0.2,
        max_tokens: int = 256,
        **extra: Any,
    ) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "model": mode,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            **extra,
        }
        return self._request_json("/v1/chat/completions", method="POST", payload=payload)

    def stream_chat(
        self,
        messages: List[Dict[str, str]],
        mode: str = "auto",
        temperature: float = 0.2,
        max_tokens: int = 256,
    ) -> Iterator[Dict[str, Any]]:
        payload = {
            "model": mode,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": True,
        }
        req = urllib.request.Request(
            f"{self.base_url}/v1/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers=self._headers(),
            method="POST",
        )
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(req, timeout=self.timeout_s) as resp:
            for raw_line in resp:
                line = raw_line.decode("utf-8", errors="replace").strip()
                if not line.startswith("data:"):
                    continue
                body = line[5:].strip()
                if body == "[DONE]":
                    break
                if body:
                    yield json.loads(body)

    def optimize(
        self,
        code: str = "",
        lang: str = "python",
        files: Optional[Dict[str, str]] = None,
        diff_patch: Optional[str] = None,
        pytest_cmd: Optional[str] = None,
        **kwargs: Any,
    ) -> Dict[str, Any]:
        payload: Dict[str, Any] = {"code": code, "lang": lang, **kwargs}
        if files is not None:
            payload["files"] = files
        if diff_patch is not None:
            payload["diff_patch"] = diff_patch
        if pytest_cmd is not None:
            payload["pytest_cmd"] = pytest_cmd
        return self._request_json("/v1/reason/optimize", method="POST", payload=payload)

    def verify(
        self,
        base_code: str,
        cand_code: str,
        lang: str = "python",
        mode: str = "equivalence",
        func_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        return self._request_json(
            "/v1/reason/verify",
            method="POST",
            payload={
                "base_code": base_code,
                "cand_code": cand_code,
                "lang": lang,
                "mode": mode,
                "func_name": func_name,
            },
        )

    def reason_epistemic(self, **kwargs: Any) -> Dict[str, Any]:
        return self._request_json("/v1/reason/epistemic", method="POST", payload=kwargs)
