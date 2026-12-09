"""Minimal OpenAI-compatible chat client for llama-server (parallel-safe, usage/latency logging)."""

from __future__ import annotations

import math
import time
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

import httpx


@dataclass
class Completion:
    text: str
    prompt_tokens: int
    completion_tokens: int
    latency_s: float
    finish_reason: str
    conf: Optional[Dict[str, float]] = None
    reasoning: str = ""


def _deepconf_stats(lp_content: List[Dict[str, Any]], window: int = 16) -> Dict[str, float]:
    """
    Confidence metrics adapted from Meta DeepConf / optillm (Apache-2.0):
    token confidence C_t = -(1/k) * sum_{j=1..k} log P_t(j) over top-k tokens.
    """
    if not lp_content:
        return {}
    chosen_lps: List[float] = []
    tok_confs: List[float] = []
    for item in lp_content:
        chosen_lps.append(float(item.get("logprob", 0.0)))
        tops = item.get("top_logprobs") or []
        if tops:
            tok_confs.append(-sum(float(t["logprob"]) for t in tops) / len(tops))
        else:
            tok_confs.append(-float(item.get("logprob", 0.0)))
    n = len(tok_confs)
    mean_conf = sum(tok_confs) / n
    tail_k = max(8, n // 5)
    tail_conf = sum(tok_confs[-tail_k:]) / min(n, tail_k)
    if n >= window:
        # sliding window minimum confidence catches mid-trace guessing
        win_sum = sum(tok_confs[:window])
        min_win = win_sum / window
        for i in range(window, n):
            win_sum += tok_confs[i] - tok_confs[i - window]
            if win_sum / window < min_win:
                min_win = win_sum / window
    else:
        min_win = mean_conf
    sorted_c = sorted(tok_confs)
    b10_n = max(1, n // 10)
    b10_conf = sum(sorted_c[:b10_n]) / b10_n
    return {
        "mean_lp": round(sum(chosen_lps) / n, 4),
        "mean_conf": round(mean_conf, 4),
        "tail_conf": round(tail_conf, 4),
        "min_win_conf": round(min_win, 4),
        "b10_conf": round(b10_conf, 4),
    }


class LLM:
    def __init__(self, base_url: str = "http://127.0.0.1:8088/v1", model: str = "local",
                 timeout: float = 360.0, enable_thinking: bool = False):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.enable_thinking = enable_thinking
        self._client = httpx.Client(timeout=timeout, limits=httpx.Limits(max_connections=32))

    def chat(self, messages: List[Dict[str, str]], temperature: float = 0.0, max_tokens: int = 512,
             top_p: float = 0.95, seed: Optional[int] = None, top_logprobs: int = 0,
             presence_penalty: float = 0.0, top_k: int = 0) -> Completion:
        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "top_p": top_p,
            "max_tokens": max_tokens,
            "chat_template_kwargs": {"enable_thinking": self.enable_thinking},
        }
        if presence_penalty != 0.0:
            payload["presence_penalty"] = presence_penalty
        if top_k > 0:
            payload["top_k"] = top_k
        if seed is not None:
            payload["seed"] = seed
        if top_logprobs > 0:
            payload["logprobs"] = True
            payload["top_logprobs"] = top_logprobs
        t0 = time.perf_counter()
        last_err: Optional[Exception] = None
        for attempt in range(20):
            try:
                r = self._client.post(f"{self.base_url}/chat/completions", json=payload)
                if r.status_code in (502, 503, 504) and attempt < 19:
                    time.sleep(3.0)
                    continue
                r.raise_for_status()
                break
            except (httpx.TransportError, httpx.HTTPError) as e:
                last_err = e
                if attempt == 19:
                    raise
                time.sleep(3.0)
        dt = time.perf_counter() - t0
        d = r.json()
        ch = d["choices"][0]
        u = d.get("usage", {})
        lp = (ch.get("logprobs") or {}).get("content") or []
        return Completion(
            text=ch["message"].get("content") or "",
            prompt_tokens=int(u.get("prompt_tokens", 0)),
            completion_tokens=int(u.get("completion_tokens", 0)),
            latency_s=dt,
            finish_reason=ch.get("finish_reason", ""),
            conf=_deepconf_stats(lp) if lp else None,
            reasoning=ch["message"].get("reasoning_content") or "",
        )

    def force_close_think(self, messages: List[Dict[str, str]], reasoning_text: str,
                          max_tokens: int = 256, temperature: float = 0.2) -> Completion:
        """
        s1-style budget forcing (simplescaling/s1 + thinkbooster/strategy_extended_thinking):
        When a thinking trace hits length inside <think>, close it with </think> and force
        the final answer continuation via /apply-template + /v1/completions.
        """
        server_root = self.base_url[:-3] if self.base_url.endswith("/v1") else self.base_url
        t0 = time.perf_counter()
        tpl_res = self._client.post(f"{server_root}/apply-template", json={"messages": messages})
        tpl_res.raise_for_status()
        base_prompt = tpl_res.json()["prompt"]
        # Keep the tail of reasoning so prompt + max_tokens fits comfortably inside per-slot context
        trimmed = reasoning_text[-4500:] if len(reasoning_text) > 4500 else reasoning_text
        if "<think>" in base_prompt[-32:]:
            full_prompt = f"{base_prompt}\n{trimmed}\n</think>\nBased on the above reasoning, the final numeric answer is:\n"
        else:
            full_prompt = f"{base_prompt}<think>\n{trimmed}\n</think>\nBased on the above reasoning, the final numeric answer is:\n"
        payload = {
            "prompt": full_prompt,
            "temperature": temperature,
            "top_p": 0.95,
            "max_tokens": max_tokens,
            "stop": ["<|im_end|>", "<|endoftext|>"],
        }
        try:
            r = self._client.post(f"{self.base_url}/completions", json=payload)
            r.raise_for_status()
        except httpx.HTTPStatusError:
            return Completion(text="", prompt_tokens=0, completion_tokens=0,
                              latency_s=time.perf_counter() - t0, finish_reason="error", reasoning=reasoning_text)
        dt = time.perf_counter() - t0
        d = r.json()
        ch = d["choices"][0]
        u = d.get("usage", {})
        return Completion(
            text=ch.get("text") or "",
            prompt_tokens=int(u.get("prompt_tokens", 0)),
            completion_tokens=int(u.get("completion_tokens", 0)),
            latency_s=dt,
            finish_reason=ch.get("finish_reason", ""),
            reasoning=reasoning_text,
        )
