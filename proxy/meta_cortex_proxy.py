"""
Meta-Cortex OpenAI-Compatible Reverse Proxy (OptiLLM & Meta-Cognitive Harness)
2077 Pluggable Interceptor for Cline, Roo Code, Codex, and Local LLM Backends
"""

import os
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import time
import uuid
import json
from typing import Dict, List, Optional, Any, Union, Tuple
from fastapi import FastAPI, Request, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field
import httpx

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from gear import UniversalReasoningGear
from core.contracts import ProblemIR, VariableType, PhaseQuadrant
from memory.hippocampal_graph import HippocampalGraphMemory
from optimization.textual_backprop import TextVariable, TextualLoss, TextualOptimizer


class ChatMessage(BaseModel):
    role: str
    content: str
    name: Optional[str] = None


class ChatCompletionRequest(BaseModel):
    model: str = "meta-cortex-2077"
    messages: List[ChatMessage]
    temperature: Optional[float] = 0.7
    top_p: Optional[float] = 1.0
    n: Optional[int] = 1
    stream: Optional[bool] = False
    max_tokens: Optional[int] = None
    presence_penalty: Optional[float] = 0.0
    frequency_penalty: Optional[float] = 0.0
    user: Optional[str] = None
    # Meta-Cortex extended options
    force_reasoning_mode: Optional[bool] = None


class MetaCortexProxy:
    """
    Reverse proxy interceptor implementing the OpenAI Chat Completions API.
    Injects Test-Time Compute (TTC), HippoRAG memory, and formal Z3 verification
    in front of local llama-server, SGLang, vLLM, or external APIs.
    """

    def __init__(
        self,
        upstream_url: str = "http://localhost:8080/v1",
        upstream_api_key: Optional[str] = None,
        enable_hippocampus: bool = True,
        enable_z3_verification: bool = True,
        reasoning_backend: str = "verified_sampling",
        sampler_cfg: Optional[Dict[str, Any]] = None,
    ):
        # "verified_sampling" = real LLM-in-the-loop path; "legacy" = old SMT-only demo path
        self.reasoning_backend = reasoning_backend
        self.sampler_cfg = sampler_cfg or {"n_cot": 6, "n_pot": 0, "repair_rounds": 0, "use_re2": True, "enable_thinking": True}
        self.upstream_url = upstream_url.rstrip("/")
        self.upstream_api_key = upstream_api_key
        self.gear = UniversalReasoningGear()
        self.hippocampus = HippocampalGraphMemory() if enable_hippocampus else None
        self.enable_z3 = enable_z3_verification
        self.app = FastAPI(title="Meta-Cortex 2077 Pluggable Cognitive Proxy", version="2.077.0")
        self._register_routes()

    def _register_routes(self):
        @self.app.get("/health")
        def health_check():
            return {
                "status": "healthy",
                "engine": "AetherMind Universal Reasoning Gear 2077",
                "upstream": self.upstream_url,
                "hippocampus_nodes": len(self.hippocampus.nodes) if self.hippocampus else 0,
            }

        @self.app.get("/v1/models")
        def list_models():
            return {
                "object": "list",
                "data": [
                    {
                        "id": "meta-cortex-2077",
                        "object": "model",
                        "created": int(time.time()),
                        "owned_by": "aethermind",
                        "permission": [],
                        "root": "meta-cortex-2077",
                        "parent": None,
                    },
                    {
                        "id": "meta-cortex-deliberative",
                        "object": "model",
                        "created": int(time.time()),
                        "owned_by": "aethermind",
                        "permission": [],
                        "root": "meta-cortex-deliberative",
                        "parent": None,
                    },
                ],
            }

        @self.app.post("/v1/chat/completions")
        async def chat_completions(req: ChatCompletionRequest):
            return await self.handle_chat_completion(req)

    async def handle_chat_completion(self, req: ChatCompletionRequest) -> JSONResponse:
        """Core interception pipeline."""
        start_ns = time.time_ns()
        user_message = next((m.content for m in reversed(req.messages) if m.role == "user"), "")

        # 1. Classify difficulty / reasoning need
        is_reasoning_task = self._classify_reasoning_need(user_message, req.force_reasoning_mode)

        # 2. Memory Augmentation (HippoRAG 2 Personalized PageRank)
        augmented_context = ""
        if self.hippocampus and len(self.hippocampus.nodes) > 0:
            extracted_entities = self._extract_key_entities(user_message)
            salient_memories = self.hippocampus.retrieve_associative_subgraph(extracted_entities, top_k_nodes=3)
            if salient_memories:
                memory_texts = [f"- {m[2]['text']}" for m in salient_memories]
                augmented_context = "\n[Hippocampal Associative Context]:\n" + "\n".join(memory_texts)

        # 3. Deliberative Path (System 2) vs Fast Path (System 1)
        if is_reasoning_task:
            response_text, reasoning_trace, cert = await self._deliberative_reasoning_pipeline(user_message, augmented_context)
        else:
            response_text, cert = await self._forward_upstream_or_fallback(req, augmented_context)
            reasoning_trace = None

        duration_ms = (time.time_ns() - start_ns) / 1_000_000.0

        # Construct OpenAI-compliant response
        completion_id = f"chatcmpl-cortex-{uuid.uuid4().hex[:12]}"
        choice_msg = {
            "role": "assistant",
            "content": response_text,
        }
        if reasoning_trace:
            choice_msg["reasoning_content"] = reasoning_trace

        custom_headers = {
            "x-reasoning-system": "deliberative" if is_reasoning_task else "fast_path",
            "x-proof-status": cert.status if cert else "NONE",
        }

        return JSONResponse(
            headers=custom_headers,
            content={
                "id": completion_id,
                "object": "chat.completion",
                "created": int(time.time()),
                "model": req.model,
                "choices": [
                    {
                        "index": 0,
                        "message": choice_msg,
                        "finish_reason": "stop",
                    }
                ],
                "usage": {
                    "prompt_tokens": len(user_message.split()),
                    "completion_tokens": len(response_text.split()),
                    "total_tokens": len(user_message.split()) + len(response_text.split()),
                },
                "meta_cortex": {
                    "deliberative_mode": is_reasoning_task,
                    "duration_ms": round(duration_ms, 2),
                    "proof_certificate": cert.model_dump() if cert else None,
                },
            }
        )

    def _classify_reasoning_need(self, prompt: str, force_mode: Optional[bool]) -> bool:
        """Determines if the request requires deliberative MCTS / Z3 / VerifiedSampling reasoning."""
        if force_mode is not None:
            return force_mode

        import re
        reasoning_keywords = [
            "prove", "provar", "derive", "resolver", "solve", "math", "constraint", "restrição",
            "contradiction", "por que", "why", "debug", "refute", "analise", "verify", "lógica",
            "how many", "how much", "what is the", "calculate", "total", "quantos", "quanto",
        ]
        prompt_lower = prompt.lower()
        num_count = len(re.findall(r"\b\d+(?:\.\d+)?\b", prompt))
        if num_count >= 2 and ("?" in prompt or any(kw in prompt_lower for kw in reasoning_keywords)):
            return True
        return any(kw in prompt_lower for kw in reasoning_keywords) or len(prompt) > 200

    def _extract_key_entities(self, text: str) -> List[str]:
        words = text.split()
        return [w.strip(".,;:?!'\"()") for w in words if len(w) > 3][:5]

    async def _verified_sampling_pipeline(self, prompt: str, memory_context: str):
        """Real deliberative path: samples the upstream LLM, verifies every candidate with exact
        arithmetic / AST-sieved execution, repairs with verifier feedback and votes (reasoning/)."""
        import asyncio
        from reasoning.llm import LLM
        from reasoning.verified_sampler import VerifiedSampler
        from core.contracts import ProofCertificate

        question = prompt + (f"\n{memory_context}" if memory_context else "")
        engine = VerifiedSampler(LLM(base_url=self.upstream_url, enable_thinking=bool(self.sampler_cfg.get("enable_thinking", True))), **self.sampler_cfg)
        t0 = time.perf_counter()
        try:
            out = await asyncio.to_thread(engine.solve, question)
        except Exception:  # upstream unreachable -> caller uses the legacy certified path
            return None
        ans = out["answer"]
        if ans is None:
            return None  # caller falls back to a plain forward
        shown = str(int(ans)) if ans.denominator == 1 else f"{float(ans):g}"
        best = next((c for c in out["candidates"] if c.answer == ans and c.kind != "pot"), None)
        body = best.text.strip() if best else ""
        text = (body if body else "") + (f"\n\nAnswer: {shown}" if "Answer:" not in body else "")
        n_clean = sum(1 for c in out["candidates"] if c.answer == ans and c.weight >= 1.0)
        cert = ProofCertificate(
            status="VERIFIED_VOTE" if n_clean else "UNVERIFIED_VOTE",
            solver_backend="EXACT_ARITH+AST_SANDBOX",
            is_sound=bool(n_clean),
            derivation_trace=[f"tally={out['tally']}", *out["trace"]],
            verification_duration_ms=(time.perf_counter() - t0) * 1000.0,
        )
        return text, f"verified_sampling tally={out['tally']}", cert

    async def _deliberative_reasoning_pipeline(self, prompt: str, memory_context: str):
        """Executes deliberative reasoning with Z3 SMT and TextGrad iterative optimization."""
        if self.reasoning_backend == "verified_sampling":
            res = await self._verified_sampling_pipeline(prompt, memory_context)
            if res is not None:
                return res
        # 1. Check thermodynamic varentropy of prompt complexity
        word_lengths = [float(len(w)) for w in prompt.split()]
        priors = [wl / sum(word_lengths) for wl in word_lengths] if word_lengths else [1.0]
        v_metrics = self.gear.compute_varentropy(priors)

        # 2. Setup TextGrad computational text variable
        cand_text = TextVariable(value=prompt, role_description="deliberative_candidate")

        # 3. Iterative Textual Gradient Descent (TGD) loop
        max_tgd_steps = 3
        current_step = 0
        final_cert = None
        envelope = None
        tgd_traces = []

        while current_step < max_tgd_steps:
            current_step += 1
            # Formulate ProblemIR with current candidate
            problem = ProblemIR(
                description=f"{cand_text.value}\n{memory_context}",
                variables={"solution_valid": VariableType.BOOLEAN},
                premises=["solution_valid == True"],
            )

            envelope = self.gear.infer_problem(problem)
            final_cert = envelope.certificate

            def evaluate_solution_loss(text: str) -> Tuple[float, str]:
                if final_cert and final_cert.is_sound and final_cert.status in ("CONSISTENT", "CERTIFIED_VALID", "PROVED"):
                    return 0.0, "Sound derivation certified."
                else:
                    culprits = getattr(final_cert, "unsat_core", []) or ["unknown_conflict"]
                    trace = getattr(final_cert, "derivation_trace", []) or ["Constraint contradiction"]
                    return 0.8, f"Conflict in {culprits}. Correction guidance: {trace[0]}"

            loss_fn = TextualLoss(evaluate_solution_loss)
            scalar_loss, gradient = loss_fn.compute(cand_text)
            tgd_traces.append(f"TGD Step {current_step}: Loss={scalar_loss:.2f} | Grad: {gradient}")

            if scalar_loss == 0.0:
                break

            # Apply textual backpropagation step
            optimizer = TextualOptimizer([cand_text])
            optimizer.step()

        response_text = (
            f"Análise Deliberativa Concluída (Fase: {v_metrics.quadrant.value}, TGD Steps: {current_step}).\n\n"
            f"Conclusões Certificadas:\n"
            + "\n".join([f"- {c}" for c in envelope.claims])
            + f"\n\nCertificado Formal de Prova: {final_cert.status} (Backend: {final_cert.solver_backend})"
        )
        if len(tgd_traces) > 1:
            response_text += f"\n\nHistórico de Otimização TextGrad:\n" + "\n".join([f"- {t}" for t in tgd_traces])

        reasoning_trace = (
            f"Varentropy: H={v_metrics.entropy_h:.3f}, V={v_metrics.varentropy_v:.3f} | "
            f"TGD Steps: {current_step} | Solver: {final_cert.solver_backend}"
        )

        return response_text, reasoning_trace, final_cert

    async def _forward_upstream_or_fallback(self, req: ChatCompletionRequest, memory_context: str):
        """Forwards request to upstream LLM (llama.cpp/SGLang) or provides local fallback."""
        headers = {"Content-Type": "application/json"}
        if self.upstream_api_key:
            headers["Authorization"] = f"Bearer {self.upstream_api_key}"

        payload = req.model_dump(exclude={"force_reasoning_mode"}, exclude_none=True)
        payload.setdefault("chat_template_kwargs", {"enable_thinking": False})
        if memory_context and payload.get("messages"):
            payload["messages"][0]["content"] += f"\n{memory_context}"

        try:
            async with httpx.AsyncClient(timeout=120.0) as client:
                res = await client.post(f"{self.upstream_url}/chat/completions", json=payload, headers=headers)
                if res.status_code == 200:
                    data = res.json()
                    content = data["choices"][0]["message"].get("content") or ""
                    if content:
                        return content, None
        except Exception:
            pass

        # Fallback when local llama-server is not currently running
        last_msg = req.messages[-1].content if req.messages else ""
        fallback_text = f"[Meta-Cortex Fast-Path]: Recebido '{last_msg[:60]}...'. Upstream em standby."
        return fallback_text, None
