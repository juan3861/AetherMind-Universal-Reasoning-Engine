#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AetherMind Universal Reasoning Proxy Server (v5) — OpenAI-Compatible Stdlib Gateway.

OptiLLM-style `http.server.ThreadingHTTPServer` gateway (100% Python stdlib)
defaulting to `127.0.0.1:8090` and forwarding/augmenting completions via local
OpenAI-compatible backend (`http://127.0.0.1:8088/v1`):

Endpoints:
  - GET  /health               -> service status, backend_url, and active v5 modules
  - GET  /v1/models            -> OpenAI model list (aethermind-reasoning-v5, auto,
                                  entropy_decoding, leap, mcts, autonomy)
  - POST /v1/chat/completions  -> routes by `reasoning_mode`, `model` prefix
                                  (e.g. `entropy_decoding-Qwen3`, `leap-Qwen3`), or
                                  `X-Reasoning-Mode` header; runs LiveLogprobEntropyDecoder
                                  / LEAPPrincipleExtractor / MCTS-Autonomy + forwards to
                                  backend and attaches `"aethermind_meta"` trace.
  - POST /v1/reason/optimize   -> ReasoningModule.optimize(...)
  - POST /v1/reason/verify     -> ReasoningModule.verify_equivalence / verify_consistency / run_adversarial_pvg
  - POST /v1/reason/epistemic  -> ReasoningModule.reason_transepistemic / diagnose_abductive
  - POST /v1/reason/dpo        -> ReasoningModule.score_with_dpo_critic / distill_preferences_dpo
"""

from __future__ import annotations

import argparse
from collections import OrderedDict
import dataclasses
import hashlib
import http.server
import json
import os
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
import re
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

URE_ROOT = Path(__file__).resolve().parent
if str(URE_ROOT) not in sys.path:
    sys.path.insert(0, str(URE_ROOT))

FORGECORE_ROOT = Path(r"F:\tools\forge_core")
if str(FORGECORE_ROOT) not in sys.path:
    sys.path.insert(0, str(FORGECORE_ROOT))

from cognitive_decoding import (  # noqa: E402
    DEFAULT_TRAJECTORY_PATH,
    LEAPPrincipleExtractor,
    LiveLogprobEntropyDecoder,
)


VIRTUAL_MODELS: Tuple[str, ...] = (
    "aethermind-reasoning-v5",
    "auto",
    "entropy_decoding",
    "leap",
    "mcts",
    "autonomy",
)

ACTIVE_MODULES: Tuple[str, ...] = (
    "ReasoningModule",
    "LiveLogprobEntropyDecoder",
    "LEAPPrincipleExtractor",
    "AdversarialCoevolutionProver",
    "EvaluatorCascade",
    "DiffSearchReplaceEngine",
    "ASTNoveltyJudge",
    "ParetoSpaceTimeSelector",
    "LLVMZ3Prover_v4_SIMD",
    "DPONeuralCritic",
    "PolyglotOptimizer_v2",
    "VerifiedSampler",
    "CPSATSolverEngine",
    "DifferentiableDatalogEngine",
    "TitansTTTMemory",
    "HippocampalGraphMemory_Rustworkx_USearch",
    "ManifestIntegrityGuard",
    "Lean4TheoremProver_PersistentLSP",
    "DualSMTCrossChecker_Z3_CVC5",
    "EgglogEqSatEngine_PersistentPool",
    "PolyglotCSTEngine_Treesitter_LibCST_AstGrep",
    "IndustrialORSolvers_Clingo_HiGHS_Clarabel",
    "DoWhyCausalEngine",
    "SymbolicMCTS_SpeculativeParallel",
    "MerkleTrajectoryStore_SHA256",
    "HTTP11_KeepAlive_DualLane",
)

_MODE_PREFIXES: Tuple[str, ...] = (
    "entropy_decoding",
    "leap",
    "mcts",
    "autonomy",
    "auto",
)


def _is_localhost(url: str) -> bool:
    host = (urllib.parse.urlparse(url).hostname or "").lower()
    return host in ("127.0.0.1", "localhost", "::1")


def _http_json(
    url: str,
    method: str = "GET",
    payload: Optional[Dict[str, Any]] = None,
    headers: Optional[Dict[str, str]] = None,
    timeout: float = 30.0,
) -> Tuple[int, Dict[str, Any]]:
    req_headers = {"Content-Type": "application/json"}
    if headers:
        req_headers.update(headers)
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
    if _is_localhost(url):
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, (json.loads(raw) if raw.strip() else {})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8")
        return resp.status, (json.loads(raw) if raw.strip() else {})


def _normalize_backend_urls(backend_url: str) -> Tuple[str, str, str]:
    base = (backend_url or "http://127.0.0.1:8088/v1").strip().rstrip("/")
    if base.endswith("/chat/completions"):
        v1 = base[: -len("/chat/completions")]
    elif base.endswith("/v1"):
        v1 = base
    else:
        v1 = f"{base}/v1"
    return v1, f"{v1}/chat/completions", f"{v1}/models"


def _resolve_routing(
    payload: Dict[str, Any],
    header_mode: Optional[str],
    backend_models: List[str],
) -> Tuple[str, Optional[str], str]:
    """
    Determines `(reasoning_mode, target_backend_model, effective_model_label)` from
    `X-Reasoning-Mode` header, `reasoning_mode` body field, or `model` prefix.
    """
    raw_model = str(payload.get("model") or "aethermind-reasoning-v5").strip()
    body_mode = str(payload.get("reasoning_mode") or "").strip().lower()
    hdr_mode = str(header_mode or "").strip().lower()

    prefix_mode = ""
    stripped_model = raw_model
    for pref in _MODE_PREFIXES:
        if raw_model.lower() == pref:
            prefix_mode = pref
            stripped_model = ""
            break
        for sep in ("-", "/", ":"):
            token = f"{pref}{sep}"
            if raw_model.lower().startswith(token):
                prefix_mode = pref
                stripped_model = raw_model[len(token):].strip()
                break
        if prefix_mode:
            break

    mode = hdr_mode or body_mode or prefix_mode or "auto"
    if mode not in ("auto", "entropy_decoding", "leap", "mcts", "autonomy", "passthrough"):
        mode = "auto"

    target_model: Optional[str] = None
    if stripped_model and stripped_model not in VIRTUAL_MODELS:
        if not backend_models or stripped_model in backend_models:
            target_model = stripped_model
        else:
            matches = [m for m in backend_models if stripped_model.lower() in m.lower()]
            target_model = matches[0] if matches else None

    return mode, target_model, raw_model


def _extract_code_snippet(messages: List[Dict[str, Any]]) -> Tuple[Optional[str], str]:
    """Extracts a fenced code block (and inferred language) from the latest user message."""
    last_user = ""
    for m in reversed(messages):
        if m.get("role") == "user":
            last_user = str(m.get("content") or "")
            break
    match = re.search(r"```([a-zA-Z0-9_+#-]*)\s*\r?\n(.*?)```", last_user, flags=re.DOTALL)
    if match:
        lang = (match.group(1) or "python").strip().lower()
        lang_map = {"py": "python", "python3": "python", "javascript": "js", "c++": "cpp"}
        return match.group(2).strip(), lang_map.get(lang, lang or "python")
    if "def " in last_user and "return " in last_user:
        return last_user.strip(), "python"
    return None, "python"


def _looks_like_code_task(messages: List[Dict[str, Any]]) -> bool:
    joined = " ".join(str(m.get("content") or "") for m in messages).lower()
    cues = ("```", "def ", "function ", "optimize", "algorithm", "complexity", "bug", "python", "c++", "loop")
    return any(c in joined for c in cues)


@dataclasses.dataclass
class ProxyState:
    backend_v1_url: str
    chat_url: str
    models_url: str
    api_key: str = ""
    proxy_auth_token: str = ""
    entropy_threshold: float = 0.70
    varentropy_threshold: float = 0.25
    best_of_k: int = 3
    timeout_s: float = 45.0
    _module: Any = None
    _backend_models: List[str] = dataclasses.field(default_factory=list)
    _lock: threading.Lock = dataclasses.field(default_factory=threading.Lock)
    _requests_total: int = 0
    _errors_total: int = 0
    _sse_streams_total: int = 0
    _rejected_backpressure_total: int = 0
    _active_heavy_requests: int = 0
    _max_heavy_concurrency: int = dataclasses.field(
        default_factory=lambda: max(1, int(os.environ.get("AETHER_MAX_HEAVY_CONCURRENCY", "8")))
    )
    _heavy_sem: threading.BoundedSemaphore = dataclasses.field(
        default_factory=lambda: threading.BoundedSemaphore(max(1, int(os.environ.get("AETHER_MAX_HEAVY_CONCURRENCY", "8"))))
    )
    _max_fast_concurrency: int = dataclasses.field(
        default_factory=lambda: max(4, int(os.environ.get("AETHER_MAX_FAST_CONCURRENCY", "64")))
    )
    _fast_sem: threading.BoundedSemaphore = dataclasses.field(
        default_factory=lambda: threading.BoundedSemaphore(max(4, int(os.environ.get("AETHER_MAX_FAST_CONCURRENCY", "64"))))
    )
    _fast_cache: "OrderedDict[str, Dict[str, Any]]" = dataclasses.field(default_factory=OrderedDict)
    _fast_cache_max: int = 1024
    _latencies_ms: List[float] = dataclasses.field(default_factory=list)
    _mode_counts: Dict[str, int] = dataclasses.field(default_factory=dict)

    def acquire_heavy(self) -> bool:
        if not self._heavy_sem.acquire(blocking=False):
            with self._lock:
                self._rejected_backpressure_total += 1
            return False
        with self._lock:
            self._active_heavy_requests += 1
        return True

    def release_heavy(self) -> None:
        with self._lock:
            self._active_heavy_requests = max(0, self._active_heavy_requests - 1)
        try:
            self._heavy_sem.release()
        except ValueError:
            pass

    def acquire_fast(self) -> bool:
        if not self._fast_sem.acquire(blocking=True, timeout=0.5):
            with self._lock:
                self._rejected_backpressure_total += 1
            return False
        return True

    def release_fast(self) -> None:
        try:
            self._fast_sem.release()
        except ValueError:
            pass

    def get_fast_cache(self, cache_key: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            hit = self._fast_cache.get(cache_key)
            if hit is not None:
                self._fast_cache.move_to_end(cache_key)
                return dict(hit)
            return None

    def put_fast_cache(self, cache_key: str, value: Dict[str, Any]) -> None:
        with self._lock:
            self._fast_cache[cache_key] = dict(value)
            if len(self._fast_cache) > self._fast_cache_max:
                self._fast_cache.popitem(last=False)

    def record_metric(self, mode: str, elapsed_ms: float, ok: bool = True, sse: bool = False) -> None:
        with self._lock:
            self._requests_total += 1
            if not ok:
                self._errors_total += 1
            if sse:
                self._sse_streams_total += 1
            self._mode_counts[mode] = self._mode_counts.get(mode, 0) + 1
            self._latencies_ms.append(round(float(elapsed_ms), 2))
            if len(self._latencies_ms) > 500:
                self._latencies_ms = self._latencies_ms[-500:]

    def metrics_snapshot(self) -> Dict[str, Any]:
        with self._lock:
            lats = sorted(self._latencies_ms)
            p50 = round(lats[len(lats) // 2], 2) if lats else 0.0
            p95 = round(lats[min(len(lats) - 1, int(len(lats) * 0.95))], 2) if lats else 0.0
            p99 = round(lats[min(len(lats) - 1, int(len(lats) * 0.99))], 2) if lats else 0.0
            router_status = {}
            try:
                from multi_tier_router import MultiTierLLMRouter

                router_status = MultiTierLLMRouter(local_url=self.backend_v1_url).status()
            except Exception:
                pass
            return {
                "ok": True,
                "service": "aethermind-reasoning-proxy-v5",
                "protocol_version": "v6",
                "sota_version": "v11.0.0",
                "requests_total": self._requests_total,
                "errors_total": self._errors_total,
                "sse_streams_total": self._sse_streams_total,
                "active_heavy_requests": self._active_heavy_requests,
                "max_heavy_concurrency": self._max_heavy_concurrency,
                "rejected_backpressure_total": self._rejected_backpressure_total,
                "latency_ms_p50": p50,
                "latency_ms_p95": p95,
                "latency_ms_p99": p99,
                "mode_counts": dict(self._mode_counts),
                "multi_tier_router": router_status,
            }

    def format_prometheus_metrics(self) -> str:
        snap = self.metrics_snapshot()
        lines = [
            "# HELP aethermind_requests_total Total HTTP requests handled by AetherMind Proxy.",
            "# TYPE aethermind_requests_total counter",
            f"aethermind_requests_total {snap['requests_total']}",
            "# HELP aethermind_errors_total Total failed HTTP requests.",
            "# TYPE aethermind_errors_total counter",
            f"aethermind_errors_total {snap['errors_total']}",
            "# HELP aethermind_sse_streams_total Total SSE streaming completions served.",
            "# TYPE aethermind_sse_streams_total counter",
            f"aethermind_sse_streams_total {snap['sse_streams_total']}",
            "# HELP aethermind_active_heavy_requests Currently running heavy reasoning/verification tasks.",
            "# TYPE aethermind_active_heavy_requests gauge",
            f"aethermind_active_heavy_requests {snap['active_heavy_requests']}",
            "# HELP aethermind_rejected_backpressure_total Requests rejected with HTTP 429 due to saturation.",
            "# TYPE aethermind_rejected_backpressure_total counter",
            f"aethermind_rejected_backpressure_total {snap['rejected_backpressure_total']}",
            "# HELP aethermind_request_latency_ms Summary quantiles of request latency in milliseconds.",
            "# TYPE aethermind_request_latency_ms summary",
            f'aethermind_request_latency_ms{{quantile="0.5"}} {snap["latency_ms_p50"]}',
            f'aethermind_request_latency_ms{{quantile="0.95"}} {snap["latency_ms_p95"]}',
            f'aethermind_request_latency_ms{{quantile="0.99"}} {snap["latency_ms_p99"]}',
        ]
        return "\n".join(lines) + "\n"

    def get_reasoning_module(self):
        with self._lock:
            if self._module is None:
                from reasoning_api import ReasoningModule

                self._module = ReasoningModule(llm_url=self.backend_v1_url, api_key=self.api_key or None)
            return self._module

    def discover_backend_models(self, refresh: bool = False) -> List[str]:
        if self._backend_models and not refresh:
            return list(self._backend_models)
        try:
            headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else None
            status, body = _http_json(self.models_url, method="GET", headers=headers, timeout=2.5)
            if 200 <= status < 300:
                items = body.get("data") or body.get("models") or []
                found = [
                    str(it.get("id") or it.get("model"))
                    for it in items
                    if isinstance(it, dict) and (it.get("id") or it.get("model"))
                ]
                if found:
                    self._backend_models = found
        except Exception:
            pass
        return list(self._backend_models)


class AetherMindProxyHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "AetherMindProxy/5.0"

    def log_message(self, format: str, *args: Any) -> None:
        if getattr(self.server, "quiet", False):
            return
        super().log_message(format, *args)

    @property
    def state(self) -> ProxyState:
        return self.server.proxy_state  # type: ignore[attr-defined]

    def _send_json(self, status: int, payload: Dict[str, Any]) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Access-Control-Allow-Origin", "*")
        conn_hdr = (self.headers.get("Connection") or "").lower()
        if conn_hdr == "close":
            self.send_header("Connection", "close")
            self.close_connection = True
        else:
            self.send_header("Connection", "keep-alive")
            self.close_connection = False
        self.end_headers()
        self.wfile.write(raw)

    def _read_json_body(self) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return None, "Invalid Content-Length header"
        if length <= 0:
            return {}, None
        raw = self.rfile.read(length)
        try:
            parsed = json.loads(raw.decode("utf-8"))
        except Exception as exc:
            return None, f"Invalid JSON payload: {exc}"
        if not isinstance(parsed, dict):
            return None, "JSON payload must be an object"
        return parsed, None

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization, X-Reasoning-Mode")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _send_sse_completion(
        self,
        model_label: str,
        content: str,
        comp_id: Optional[str] = None,
        aethermind_meta: Optional[Dict[str, Any]] = None,
    ) -> None:
        cid = comp_id or f"chatcmpl-{uuid.uuid4().hex[:16]}"
        created = int(time.time())
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Connection", "close")
        self.end_headers()

        def _emit(obj: Any) -> None:
            line = f"data: {obj if isinstance(obj, str) else json.dumps(obj, ensure_ascii=False)}\n\n"
            self.wfile.write(line.encode("utf-8"))
            self.wfile.flush()

        # Role delta chunk
        _emit({
            "id": cid,
            "object": "chat.completion.chunk",
            "created": created,
            "model": model_label,
            "choices": [{"index": 0, "delta": {"role": "assistant"}, "finish_reason": None}],
        })
        # Stream content in bounded chunks for responsive OpenAI SDK/IDE clients
        chunk_sz = 96
        for i in range(0, max(1, len(content)), chunk_sz):
            piece = content[i:i + chunk_sz]
            _emit({
                "id": cid,
                "object": "chat.completion.chunk",
                "created": created,
                "model": model_label,
                "choices": [{"index": 0, "delta": {"content": piece}, "finish_reason": None}],
            })
        final_chunk: Dict[str, Any] = {
            "id": cid,
            "object": "chat.completion.chunk",
            "created": created,
            "model": model_label,
            "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
        }
        if aethermind_meta is not None:
            final_chunk["aethermind_meta"] = aethermind_meta
        _emit(final_chunk)
        _emit("[DONE]")

    def _check_auth(self) -> bool:
        expected = self.state.proxy_auth_token or os.environ.get("AETHER_PROXY_API_KEY", "").strip()
        if not expected:
            return True
        auth_hdr = (self.headers.get("Authorization") or "").strip()
        if auth_hdr == f"Bearer {expected}":
            return True
        self._send_json(401, {"ok": False, "error": "Unauthorized: invalid Bearer token"})
        return False

    def do_GET(self) -> None:
        path = urllib.parse.urlparse(self.path).path
        if path == "/health":
            backend_models = self.state.discover_backend_models()
            self._send_json(
                200,
                {
                    "ok": True,
                    "service": "aethermind-reasoning-proxy-v5",
                    "protocol_version": "v6",
                    "backend_url": self.state.backend_v1_url,
                    "backend_reachable": bool(backend_models),
                    "backend_models": backend_models,
                    "capabilities": [
                        "sse_streaming",
                        "metrics",
                        "prometheus_metrics",
                        "backpressure_429",
                        "circuit_breaker",
                        "multi_file_repo_optimize",
                        "deliberative_verified",
                        "cpsat_combinatorial",
                        "differentiable_datalog",
                        "cryptographic_governance_ed25519_jcs",
                        "lean4_live_kernel",
                        "dual_smt_z3_cvc5",
                        "egglog_equality_saturation",
                        "polyglot_cst_treesitter_libcst_astgrep",
                        "clingo_highs_clarabel",
                        "dowhy_causal_refutation",
                        "speculative_parallel_mcts",
                        "merkle_trajectory_store_sha256",
                        "http11_keepalive_dual_lane",
                    ],
                    "sota_version": "v11.0.0",
                    "modules": list(ACTIVE_MODULES),
                },
            )
            return

        if path == "/metrics":
            parsed = urllib.parse.urlparse(self.path)
            qs = urllib.parse.parse_qs(parsed.query)
            accept_hdr = (self.headers.get("Accept") or "").lower()
            want_prom = (
                "prometheus" in [x.lower() for x in qs.get("format", [])]
                or ("text/plain" in accept_hdr and "application/json" not in accept_hdr)
            )
            if want_prom:
                raw_prom = self.state.format_prometheus_metrics().encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/plain; version=0.0.4; charset=utf-8")
                self.send_header("Content-Length", str(len(raw_prom)))
                self.send_header("Connection", "close")
                self.end_headers()
                self.wfile.write(raw_prom)
                return
            self._send_json(200, self.state.metrics_snapshot())
            return

        if path == "/v1/models":
            created = int(time.time())
            backend_models = self.state.discover_backend_models()
            seen = set()
            data = []
            for mid in list(VIRTUAL_MODELS) + backend_models:
                if mid and mid not in seen:
                    seen.add(mid)
                    data.append(
                        {
                            "id": mid,
                            "object": "model",
                            "created": created,
                            "owned_by": "aethermind" if mid in VIRTUAL_MODELS else "backend",
                        }
                    )
            self._send_json(200, {"object": "list", "data": data})
            return

        self._send_json(404, {"ok": False, "error": f"Unknown GET endpoint: {path}"})

    def do_POST(self) -> None:
        if not self._check_auth():
            return
        path = urllib.parse.urlparse(self.path).path
        payload, err = self._read_json_body()
        if err is not None or payload is None:
            self._send_json(400, {"ok": False, "error": err or "Bad request"})
            return

        try:
            if path == "/v1/chat/completions":
                self._handle_chat_completions(payload)
                return
            if path == "/v1/reason/optimize":
                if not self.state.acquire_heavy():
                    self.send_response(429)
                    self.send_header("Retry-After", "2")
                    self.send_header("Content-Type", "application/json; charset=utf-8")
                    body = json.dumps({"ok": False, "error": "Backpressure: heavy worker pool saturated"}).encode("utf-8")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return
                try:
                    self._handle_reason_optimize(payload)
                finally:
                    self.state.release_heavy()
                return
            if path == "/v1/reason/verify":
                if not self.state.acquire_heavy():
                    self.send_response(429)
                    self.send_header("Retry-After", "2")
                    self.send_header("Content-Type", "application/json; charset=utf-8")
                    body = json.dumps({"ok": False, "error": "Backpressure: heavy worker pool saturated"}).encode("utf-8")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return
                try:
                    self._handle_reason_verify(payload)
                finally:
                    self.state.release_heavy()
                return
            if path == "/v1/reason/epistemic":
                self._handle_reason_epistemic(payload)
                return
            if path == "/v1/reason/dpo":
                self._handle_reason_dpo(payload)
                return
            if path == "/v1/reason/deliberate":
                mode = str(payload.get("mode") or "deliberative_verified").lower()
                is_fast_analytical = (
                    mode in ("cpsat", "datalog", "governance", "dual_smt", "eqsat", "asp", "milp", "qp", "lean4", "cst", "merkle_audit")
                    or "cost_matrix" in payload
                    or ("facts" in payload and "rules" in payload)
                    or "governance_payload" in payload
                    or "expr" in payload
                )
                if is_fast_analytical:
                    if not self.state.acquire_fast():
                        self.send_response(429)
                        self.send_header("Retry-After", "1")
                        self.send_header("Content-Type", "application/json; charset=utf-8")
                        body = json.dumps({"ok": False, "error": "Backpressure: analytical worker pool saturated"}).encode("utf-8")
                        self.send_header("Content-Length", str(len(body)))
                        self.end_headers()
                        self.wfile.write(body)
                        return
                    try:
                        self._handle_reason_deliberate(payload)
                    finally:
                        self.state.release_fast()
                    return
                if not self.state.acquire_heavy():
                    self.send_response(429)
                    self.send_header("Retry-After", "2")
                    self.send_header("Content-Type", "application/json; charset=utf-8")
                    body = json.dumps({"ok": False, "error": "Backpressure: heavy worker pool saturated"}).encode("utf-8")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return
                try:
                    self._handle_reason_deliberate(payload)
                finally:
                    self.state.release_heavy()
                return
            self._send_json(404, {"ok": False, "error": f"Unknown POST endpoint: {path}"})
        except urllib.error.URLError as exc:
            self.state.record_metric(path, 0.0, ok=False)
            self._send_json(502, {"ok": False, "error": f"Backend unreachable: {exc}"})
        except Exception as exc:
            self.state.record_metric(path, 0.0, ok=False)
            self._send_json(500, {"ok": False, "error": f"{type(exc).__name__}: {exc}"})

    def _handle_chat_completions(self, payload: Dict[str, Any]) -> None:
        t0 = time.perf_counter()
        messages = payload.get("messages")
        if not isinstance(messages, list) or not messages:
            self._send_json(400, {"ok": False, "error": "`messages` must be a non-empty list"})
            return

        stream_requested = bool(payload.get("stream", False))
        backend_models = self.state.discover_backend_models()
        hdr_mode = self.headers.get("X-Reasoning-Mode")
        mode, target_model, model_label = _resolve_routing(payload, hdr_mode, backend_models)

        temperature = float(payload.get("temperature", 0.2))
        max_tokens = int(payload.get("max_tokens", 128))
        best_of_k = payload.get("best_of_k")
        enable_thinking = payload.get("enable_thinking")
        force_resample = bool(payload.get("force_resample", False))

        # Optional MCTS / Autonomy direct optimization path when code block is provided
        if mode in ("mcts", "autonomy"):
            code_snippet, code_lang = _extract_code_snippet(messages)
            if code_snippet:
                mod = self.state.get_reasoning_module()
                opt_res = mod.optimize(
                    code_snippet,
                    lang=code_lang,
                    auto_escalate=(mode == "autonomy"),
                )
                content = (
                    f"```{code_lang}\n{opt_res.get('optimized_code', code_snippet)}\n```"
                )
                elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                toks = int(opt_res.get("tokens_used", 0))
                meta = {
                    "reasoning_mode": mode,
                    "backend_url": self.state.backend_v1_url,
                    "optimize_result": {
                        "ok": opt_res.get("ok"),
                        "stage": opt_res.get("stage"),
                        "strategy": opt_res.get("strategy"),
                        "speedup": opt_res.get("speedup"),
                        "stages_executed": opt_res.get("stages_executed", []),
                    },
                    "elapsed_ms": elapsed_ms,
                }
                self.state.record_metric(mode, elapsed_ms, ok=True, sse=stream_requested)
                if stream_requested:
                    self._send_sse_completion(model_label=model_label, content=content, aethermind_meta=meta)
                    return
                self._send_json(
                    200,
                    {
                        "id": f"chatcmpl-{uuid.uuid4().hex[:16]}",
                        "object": "chat.completion",
                        "created": int(time.time()),
                        "model": model_label,
                        "choices": [
                            {
                                "index": 0,
                                "message": {"role": "assistant", "content": content},
                                "finish_reason": "stop",
                            }
                        ],
                        "usage": {
                            "prompt_tokens": 0,
                            "completion_tokens": toks,
                            "total_tokens": toks,
                        },
                        "aethermind_meta": meta,
                    },
                )
                return

        # LEAP principle augmentation for `leap` or code-related `auto` requests
        leap_trace: Optional[Dict[str, Any]] = None
        routed_messages = [dict(m) for m in messages]
        apply_leap = (mode == "leap") or (mode == "auto" and _looks_like_code_task(routed_messages))
        if apply_leap:
            leap_lang = str(payload.get("lang") or "python")
            leap_tags = payload.get("tags")
            extractor = LEAPPrincipleExtractor(trajectory_path=DEFAULT_TRAJECTORY_PATH)
            leap_res = extractor.extract_principles(lang=leap_lang, tags=leap_tags, max_principles=6)
            leap_trace = {
                "trajectories_harvested": leap_res.trajectories_harvested,
                "wins_count": leap_res.wins_count,
                "failures_count": leap_res.failures_count,
                "low_level_count": len(leap_res.low_level_principles),
                "high_level_count": len(leap_res.high_level_principles),
            }
            if routed_messages and routed_messages[0].get("role") == "system":
                routed_messages[0]["content"] = (
                    f"{leap_res.principles_block}\n\n{routed_messages[0].get('content', '')}"
                )
            else:
                routed_messages.insert(
                    0,
                    {"role": "system", "content": leap_res.principles_block},
                )

        if mode == "passthrough":
            fwd_payload = dict(payload)
            fwd_payload.pop("reasoning_mode", None)
            if target_model:
                fwd_payload["model"] = target_model
            elif backend_models:
                fwd_payload["model"] = backend_models[0]
            headers = {"Authorization": f"Bearer {self.state.api_key}"} if self.state.api_key else None
            _, raw_resp = _http_json(
                self.state.chat_url,
                method="POST",
                payload=fwd_payload,
                headers=headers,
                timeout=self.state.timeout_s,
            )
            raw_resp["aethermind_meta"] = {
                "reasoning_mode": "passthrough",
                "backend_url": self.state.backend_v1_url,
                "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            }
            self._send_json(200, raw_resp)
            return

        decoder = LiveLogprobEntropyDecoder(
            base_url=self.state.chat_url,
            model=target_model,
            api_key=self.state.api_key,
            entropy_threshold=self.state.entropy_threshold,
            varentropy_threshold=self.state.varentropy_threshold,
            best_of_k=int(best_of_k) if best_of_k is not None else self.state.best_of_k,
            timeout_s=self.state.timeout_s,
        )
        dec_res = decoder.decode(
            messages=routed_messages,
            temperature=temperature,
            max_tokens=max_tokens,
            best_of_k=best_of_k,
            enable_thinking=enable_thinking,
            force_resample=force_resample,
        )
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        prompt_toks = sum(len(str(m.get("content") or "").split()) for m in routed_messages)
        comp_toks = int(dec_res.tokens_used)

        aethermind_meta = {
            "reasoning_mode": mode,
            "backend_url": self.state.backend_v1_url,
            "backend_model": decoder.model,
            "entropy_trace": {
                "mean_entropy": dec_res.mean_entropy,
                "mean_varentropy": dec_res.mean_varentropy,
                "max_varentropy": dec_res.max_varentropy,
                "high_varentropy_tokens": dec_res.high_varentropy_tokens,
                "phase_quadrant": dec_res.phase_quadrant,
                "resamples_triggered": dec_res.resamples_triggered,
                "branches_evaluated": dec_res.branches_evaluated,
                "perplexity": dec_res.perplexity,
            },
            "leap_trace": leap_trace,
            "elapsed_ms": elapsed_ms,
        }
        self.state.record_metric(mode, elapsed_ms, ok=True, sse=stream_requested)
        if stream_requested:
            self._send_sse_completion(model_label=model_label, content=dec_res.content, aethermind_meta=aethermind_meta)
            return

        response = {
            "id": f"chatcmpl-{uuid.uuid4().hex[:16]}",
            "object": "chat.completion",
            "created": int(time.time()),
            "model": model_label,
            "choices": [
                {
                    "index": 0,
                    "message": {
                        "role": "assistant",
                        "content": dec_res.content,
                    },
                    "finish_reason": "stop",
                }
            ],
            "usage": {
                "prompt_tokens": prompt_toks,
                "completion_tokens": comp_toks,
                "total_tokens": prompt_toks + comp_toks,
            },
            "aethermind_meta": aethermind_meta,
        }
        self._send_json(200, response)

    def _handle_reason_optimize(self, payload: Dict[str, Any]) -> None:
        t0 = time.perf_counter()
        code = payload.get("code") or ""
        files = payload.get("files")
        if not files and (not code or not isinstance(code, str)):
            self._send_json(400, {"ok": False, "error": "`code` string or `files` mapping is required"})
            return
        mod = self.state.get_reasoning_module()
        res = mod.optimize(
            code=str(code),
            lang=str(payload.get("lang", "python")),
            target_file=payload.get("target_file"),
            measure_ram=bool(payload.get("measure_ram", True)),
            measure_hw_cycles=bool(payload.get("measure_hw_cycles", True)),
            min_speedup=float(payload.get("min_speedup", 1.15)),
            enable_plansearch=payload.get("enable_plansearch"),
            mcts_generations=payload.get("mcts_generations"),
            auto_escalate=bool(payload.get("auto_escalate", True)),
            initial_candidates=payload.get("initial_candidates"),
            files=files if isinstance(files, dict) else None,
            diff_patch=payload.get("diff_patch"),
            pytest_cmd=payload.get("pytest_cmd"),
        )
        self.state.record_metric("reason_optimize", (time.perf_counter() - t0) * 1000.0, ok=bool(res.get("ok")))
        self._send_json(200, res)

    def _handle_reason_verify(self, payload: Dict[str, Any]) -> None:
        mod = self.state.get_reasoning_module()
        if "base_code" in payload and "cand_code" in payload:
            mode = str(payload.get("mode", "equivalence")).lower()
            if mode == "pvg":
                res = mod.run_adversarial_pvg(
                    base_code=str(payload["base_code"]),
                    cand_code=str(payload["cand_code"]),
                    func_name=payload.get("func_name"),
                    helper_sources=str(payload.get("helper_sources", "")),
                    rounds=int(payload.get("rounds", 3)),
                    timeout_s=float(payload.get("timeout_s", 10.0)),
                )
            else:
                res = mod.verify_equivalence(
                    base_code=str(payload["base_code"]),
                    cand_code=str(payload["cand_code"]),
                    lang=str(payload.get("lang", "python")),
                    helper_sources=str(payload.get("helper_sources", "")),
                    func_name=payload.get("func_name"),
                    timeout_ms=int(payload.get("timeout_ms", 3000)),
                )
            self._send_json(200, res)
            return

        if "variables" in payload and "premises" in payload:
            res = mod.verify_consistency(
                variables=payload["variables"],
                premises=payload["premises"],
                hypotheses=payload.get("hypotheses"),
            )
            self._send_json(200, res)
            return

        self._send_json(
            400,
            {
                "ok": False,
                "error": "Provide (`base_code`, `cand_code`) or (`variables`, `premises`)",
            },
        )

    def _handle_reason_epistemic(self, payload: Dict[str, Any]) -> None:
        mod = self.state.get_reasoning_module()
        if "candidate_causes" in payload and "variables" in payload:
            res = mod.diagnose_abductive(
                variables=payload["variables"],
                background_rules=payload.get("background_rules", {}),
                observations=payload.get("observations", {}),
                candidate_causes=payload["candidate_causes"],
                apply_causal_refutation=bool(payload.get("apply_causal_refutation", True)),
            )
            self._send_json(200, res)
            return

        res = mod.reason_transepistemic(
            query_claim=payload.get("query_claim"),
            source_domain=payload.get("source_domain"),
            target_domain=payload.get("target_domain"),
            cause_node=payload.get("cause_node"),
            effect_node=payload.get("effect_node"),
            graph_spec=payload.get("graph_spec"),
        )
        self._send_json(200, res)

    def _handle_reason_dpo(self, payload: Dict[str, Any]) -> None:
        mod = self.state.get_reasoning_module()
        action = str(payload.get("action") or "").lower()
        if action == "distill" or ("steps" in payload and "candidate_code" not in payload):
            res = mod.distill_preferences_dpo(
                steps=int(payload.get("steps", 20)),
                scratch_dir=payload.get("scratch_dir"),
                extra_pairs=payload.get("extra_pairs"),
                jsonl_path=payload.get("jsonl_path"),
                weights_path=payload.get("weights_path"),
                beta=float(payload.get("beta", 0.1)),
                lr=float(payload.get("lr", 2e-3)),
            )
            self._send_json(200, res)
            return

        prompt = str(payload.get("prompt") or "")
        cand = str(payload.get("candidate_code") or payload.get("chosen") or "")
        base = payload.get("base_code") or payload.get("rejected")
        if not prompt or not cand:
            self._send_json(
                400,
                {
                    "ok": False,
                    "error": "Provide (`prompt`, `candidate_code`) or `action='distill'`",
                },
            )
            return
        res = mod.score_with_dpo_critic(
            prompt=prompt,
            candidate_code=cand,
            base_code=str(base) if base is not None else None,
            weights_path=payload.get("weights_path"),
            beta=payload.get("beta"),
        )
        self._send_json(200, res)

    def _handle_reason_deliberate(self, payload: Dict[str, Any]) -> None:
        t0 = time.perf_counter_ns()
        mod = self.state.get_reasoning_module()
        mode = str(payload.get("mode") or "deliberative_verified").lower()
        cacheable = (
            mode in ("dual_smt", "eqsat", "asp", "milp", "qp", "lean4", "cst")
            or ("expr" in payload and mode == "deliberative_verified")
        )
        cache_key = None
        if cacheable and not payload.get("no_cache"):
            cache_key = hashlib.sha256(
                json.dumps({"mode": mode, "p": payload}, sort_keys=True, ensure_ascii=False).encode("utf-8")
            ).hexdigest()
            cached = self.state.get_fast_cache(cache_key)
            if cached is not None:
                cached["proxy_cache_hit"] = True
                elapsed_ms = (time.perf_counter_ns() - t0) / 1e6
                self.state.record_metric(f"/v1/reason/deliberate:{mode}", elapsed_ms, ok=bool(cached.get("ok", True)))
                self._send_json(200, cached)
                return

        if mode == "cpsat" or "cost_matrix" in payload:
            res = mod.solve_combinatorial_cpsat(payload.get("cost_matrix") or [])
        elif mode == "datalog" or ("facts" in payload and "rules" in payload):
            res = mod.infer_probabilistic_datalog(
                facts=payload.get("facts") or [],
                rules=payload.get("rules") or [],
                semiring=str(payload.get("semiring") or "probabilistic"),
            )
        elif mode == "governance" or "governance_payload" in payload:
            res = mod.sign_and_verify_governance(
                payload=payload.get("governance_payload") or payload,
                priv_seed_hex=payload.get("priv_seed_hex"),
            )
        elif mode == "dual_smt":
            res = mod.prove_dual_smt(
                variables=dict(payload.get("variables") or {}),
                premises=list(payload.get("premises") or []),
                conclusion=str(payload.get("conclusion") or "True"),
            )
        elif mode == "eqsat" or "expr" in payload:
            res = mod.eqsat_simplify(
                expr=str(payload.get("expr") or "0"),
                target_expr=payload.get("target_expr"),
            )
        elif mode == "asp":
            res = mod.solve_asp_clingo(str(payload.get("program") or ""))
        elif mode == "milp":
            res = mod.solve_milp_highs(
                c=list(payload.get("c") or []),
                A_ub=list(payload.get("A_ub") or []),
                b_ub=list(payload.get("b_ub") or []),
                integrality=payload.get("integrality"),
                maximize=bool(payload.get("maximize", False)),
            )
        elif mode == "qp":
            res = mod.solve_qp_clarabel(
                P_dense=list(payload.get("P_dense") or []),
                q=list(payload.get("q") or []),
                A_dense=list(payload.get("A_dense") or []),
                b=list(payload.get("b") or []),
                num_eq=int(payload.get("num_eq", 0)),
            )
        elif mode == "lean4":
            res = mod.verify_lean4_theorem(
                theorem_name=str(payload.get("theorem_name") or "ad_hoc_thm"),
                premises=list(payload.get("premises") or []),
                conclusion=str(payload.get("conclusion") or "True"),
                tactics=payload.get("tactics"),
                binders=payload.get("binders"),
            )
        elif mode == "cst":
            res = mod.analyze_polyglot_cst(
                code=str(payload.get("code") or ""),
                lang=str(payload.get("lang") or "python"),
            )
        elif mode == "merkle_audit":
            res = mod.audit_merkle_trajectories(storage_dir=payload.get("storage_dir"))
        else:
            question = str(payload.get("question") or payload.get("prompt") or "")
            if not question:
                self._send_json(400, {"ok": False, "error": "Missing `question` for deliberative reasoning"})
                return
            res = mod.solve_deliberative(
                question=question,
                n_cot=int(payload.get("n_cot", 4)),
                n_pot=int(payload.get("n_pot", 2)),
                repair_rounds=int(payload.get("repair_rounds", 1)),
                use_deepconf=bool(payload.get("use_deepconf", True)),
                use_hippocampus=bool(payload.get("use_hippocampus", True)),
                max_tokens=int(payload.get("max_tokens", 1024)),
                enable_thinking=bool(payload.get("enable_thinking", True)),
            )

        elapsed_ms = (time.perf_counter_ns() - t0) / 1e6
        if cache_key is not None and isinstance(res, dict) and (res.get("ok") or "verified" in res):
            self.state.put_fast_cache(cache_key, res)
        self.state.record_metric(f"/v1/reason/deliberate:{mode}", elapsed_ms, ok=bool(res.get("ok", True)))
        self._send_json(200, res)


class AetherMindThreadingHTTPServer(http.server.ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True
    request_queue_size = 256

    def __init__(
        self,
        server_address: Tuple[str, int],
        proxy_state: ProxyState,
        quiet: bool = False,
    ) -> None:
        self.proxy_state = proxy_state
        self.quiet = quiet
        super().__init__(server_address, AetherMindProxyHandler)


def create_proxy_server(
    host: str = "127.0.0.1",
    port: int = 8090,
    backend_url: str = "http://127.0.0.1:8088/v1",
    api_key: str = "",
    quiet: bool = False,
) -> AetherMindThreadingHTTPServer:
    v1_url, chat_url, models_url = _normalize_backend_urls(backend_url)
    state = ProxyState(
        backend_v1_url=v1_url,
        chat_url=chat_url,
        models_url=models_url,
        api_key=api_key,
    )
    return AetherMindThreadingHTTPServer((host, int(port)), state, quiet=quiet)


def run_smoke_test(backend_url: str = "http://127.0.0.1:8088/v1") -> Dict[str, Any]:
    """Spins up the proxy on an ephemeral port, exercises all core endpoints, and shuts down."""
    server = create_proxy_server(host="127.0.0.1", port=0, backend_url=backend_url, quiet=True)
    port = server.server_address[1]
    base = f"http://127.0.0.1:{port}"
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    try:
        st_h, health = _http_json(f"{base}/health", method="GET", timeout=10.0)
        assert st_h == 200 and health.get("ok") is True, health
        assert health.get("service") == "aethermind-reasoning-proxy-v5", health

        st_m, models = _http_json(f"{base}/v1/models", method="GET", timeout=10.0)
        assert st_m == 200 and models.get("object") == "list", models
        model_ids = [m["id"] for m in models.get("data", [])]
        for req_id in ("aethermind-reasoning-v5", "auto", "entropy_decoding", "leap", "mcts", "autonomy"):
            assert req_id in model_ids, f"Missing {req_id} in {model_ids}"

        st_c, chat = _http_json(
            f"{base}/v1/chat/completions",
            method="POST",
            payload={
                "model": "entropy_decoding-Qwen3",
                "messages": [{"role": "user", "content": "Reply with just the number 42."}],
                "temperature": 0.1,
                "max_tokens": 24,
            },
            timeout=30.0,
        )
        assert st_c == 200 and chat.get("choices"), chat
        assert "aethermind_meta" in chat and "entropy_trace" in chat["aethermind_meta"], chat
        assert chat["aethermind_meta"]["reasoning_mode"] == "entropy_decoding", chat

        st_v, ver = _http_json(
            f"{base}/v1/reason/verify",
            method="POST",
            payload={
                "lang": "python",
                "base_code": "def run_benchmark():\n    s = 0\n    for i in range(1, 100):\n        s += i\n    return s\n",
                "cand_code": "def run_benchmark():\n    return 99 * 100 // 2\n",
            },
            timeout=30.0,
        )
        assert st_v == 200 and ver.get("passed") is True and ver.get("formal_status") == "PROVED", ver

        return {
            "ok": True,
            "port": port,
            "health_service": health["service"],
            "models_count": len(model_ids),
            "chat_mode": chat["aethermind_meta"]["reasoning_mode"],
            "chat_quadrant": chat["aethermind_meta"]["entropy_trace"]["phase_quadrant"],
            "verify_status": ver["formal_status"],
        }
    finally:
        server.shutdown()
        server.server_close()
        t.join(timeout=5.0)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="AetherMind Reasoning Proxy Server v5")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8090)
    parser.add_argument("--backend-url", default="http://127.0.0.1:8088/v1")
    parser.add_argument("--api-key", default="")
    parser.add_argument("--quiet", action="store_true")
    parser.add_argument("--smoke-test", action="store_true")
    args = parser.parse_args(argv)

    if args.smoke_test:
        res = run_smoke_test(backend_url=args.backend_url)
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0 if res.get("ok") else 1

    server = create_proxy_server(
        host=args.host,
        port=args.port,
        backend_url=args.backend_url,
        api_key=args.api_key,
        quiet=args.quiet,
    )
    print(
        f"[AetherMind Proxy v5] Listening on http://{args.host}:{server.server_address[1]} "
        f"-> backend {server.proxy_state.backend_v1_url}",
        flush=True,
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.shutdown()
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
