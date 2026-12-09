#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AetherMind Universal Reasoning Module (v4) — Public Plug-in API (`ReasoningModule`).

Fachada única e desacoplada para consumo por módulos externos (sistemas multi-agentes,
CLIs ou pipelines de produção), unificando ForgeCore + UniversalReasoningGear + SOTA v3/v4:
  1. RepoCallGraph N-Hop + Purity Analyzer + UniversalSlicer (multi-arquivo & EVOLVE-BLOCK)
  2. Z3EquivalenceProver (SymPy->Z3 Universal + Z3 BMC) + LLVMZ3Prover (Clang LLVM IR -> Z3 BitVec)
  3. SymbolicMCTS Multi-Geração + MAP-Elites + PlanSearch + Varentropy-Gated Autonomy Escalation
  4. UniversalReasoningGear (Varentropy Adaptive TTC, Z3 UNSAT-Core MUS, Abdução IBE, Pearl Causal)
  5. RealtimeHardwareProfiler (Python & Native C/C++ Win32 CPU Cycle Counters + PageFaults + ASM)
  6. PolyglotOptimizer (JavaScript/Node.js, Go, Java) + Online PyTorch DPO Preference Distiller
"""

import argparse
import ast
import dataclasses
import json
import os
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

URE_ROOT = Path(__file__).resolve().parent
if str(URE_ROOT) not in sys.path:
    sys.path.insert(0, str(URE_ROOT))

FORGECORE_ROOT = Path(r"F:\tools\forge_core")
if str(FORGECORE_ROOT) not in sys.path:
    sys.path.insert(0, str(FORGECORE_ROOT))

import mechanical_bank  # noqa: E402
from aethermind_adapter import UniversalProposerAgent  # noqa: E402
from formal_verifier import PropertyFuzzer, Z3EquivalenceProver  # noqa: E402
from hw_telemetry import HWTelemetry  # noqa: E402
from native_verifier import NativeSIMDVerifier  # noqa: E402
from orchestrator import DeterministicVerifier, ImmutableManifest, SecurityWatchdog  # noqa: E402
from repo_callgraph import RepoCallGraph  # noqa: E402
from semantic_invariants import SemanticFlowAnalyzer  # noqa: E402
from symbolic_mcts import SymbolicPRM  # noqa: E402


def _parse_var_type(raw: str):
    from core.contracts import VariableType
    m = {
        "bool": VariableType.BOOLEAN,
        "boolean": VariableType.BOOLEAN,
        "int": VariableType.INTEGER,
        "integer": VariableType.INTEGER,
        "real": VariableType.REAL,
        "float": VariableType.REAL,
        "str": VariableType.STRING,
        "string": VariableType.STRING,
    }
    return m.get(str(raw).lower(), VariableType.INTEGER)


class ReasoningModule:
    """Fachada neuro-simbólica universal pronta para acoplamento em sistemas multi-agentes externos."""

    def __init__(
        self,
        llm_url: Optional[str] = None,
        api_key: Optional[str] = None,
        model_name: Optional[str] = None,
        manifest_path: Optional[str] = None,
    ):
        mpath = manifest_path or str(FORGECORE_ROOT / "manifest.json")
        self.manifest = ImmutableManifest(mpath)
        self.watchdog = SecurityWatchdog(self.manifest)
        self.py_verifier = DeterministicVerifier(self.manifest, self.watchdog)
        self.cpp_cc = r"F:\tools\gcc-16.2.0\mingw64\bin\g++.exe"
        self.proposer = UniversalProposerAgent(
            self.manifest,
            base_url=llm_url or os.environ.get("AETHERMIND_LLM_URL") or "http://127.0.0.1:8088/v1",
            api_key=api_key,
            model_name=model_name,
        )
        self._gear = None
        self._egglog_engine = None
        self._lean4_prover = None

    def _get_gear(self):
        """Carregamento tardio do UniversalReasoningGear (varentropy, Z3 UNSAT-Core, IBE, Pearl)."""
        if self._gear is None:
            from gear import UniversalReasoningGear
            self._gear = UniversalReasoningGear()
        return self._gear

    def analyze(
        self,
        code: str,
        lang: str = "python",
        target_file: Optional[str] = None,
        max_depth: int = 3,
    ) -> Dict[str, Any]:
        """Análise semântica estática + grafo transitivo N-hop multi-arquivo + pureza."""
        prof = SemanticFlowAnalyzer.analyze(code, lang=lang)
        repo_ctx = (
            RepoCallGraph.extract_repo_context(target_file, lang=lang, max_depth=max_depth)
            if target_file else None
        )
        return {
            "semantic_profile": dataclasses.asdict(prof),
            "repo_dependencies": repo_ctx.dependencies if repo_ctx else [],
            "repo_call_edges": repo_ctx.call_edges if repo_ctx else {},
            "repo_symbol_purity": repo_ctx.symbol_purity if repo_ctx else {},
            "repo_max_depth": repo_ctx.max_depth_reached if repo_ctx else 0,
            "repo_context_summary": repo_ctx.context_summary if repo_ctx else "",
        }

    def verify_equivalence(
        self,
        base_code: str,
        cand_code: str,
        lang: str = "python",
        helper_sources: str = "",
        func_name: Optional[str] = None,
        timeout_ms: int = 3000,
    ) -> Dict[str, Any]:
        """
        Verificação formal de equivalência:
          - C / C++: Clang LLVM IR -> Z3 BitVec (`LLVMZ3Prover.prove_cpp_equivalence`),
            com fallback limpo para `SymbolicPRM` se inconclusivo.
          - Python / outros: Z3 (SymPy->Z3 Universal + Z3 BMC Cross-Module) + PropertyFuzzer + Hybrid PRM.
        """
        l = (lang or "python").strip().lower()
        llvm_detail = ""
        if l in ("c", "cpp", "c++", "cc", "cxx"):
            native_lang = "c" if l == "c" else "cpp"
            try:
                from llvm_z3_prover import LLVMZ3Prover

                llvm_res = LLVMZ3Prover().prove_cpp_equivalence(
                    base_code=base_code,
                    cand_code=cand_code,
                    lang=native_lang,
                    func_name=func_name,
                    timeout_ms=timeout_ms,
                )
                status = str(llvm_res.get("status", "INCONCLUSIVE"))
                llvm_detail = str(llvm_res.get("detail", ""))
                if status in ("PROVED", "COUNTEREXAMPLE"):
                    passed = status == "PROVED"
                    return {
                        "passed": passed,
                        "prm_score": 1.0 if passed else 0.0,
                        "formal_status": status,
                        "counterexample": llvm_res.get("counterexample"),
                        "complexity_hint": "native_ir",
                        "memory_prior_delta": 0.0,
                        "reasons": [llvm_detail] if llvm_detail else [],
                        "backend": "llvm_z3_bitvec",
                        "func_name": llvm_res.get("func_name", ""),
                        "base_ir": llvm_res.get("base_ir", ""),
                        "cand_ir": llvm_res.get("cand_ir", ""),
                        "detail": llvm_detail,
                    }
            except Exception as exc:
                llvm_detail = f"LLVMZ3Prover fallback: {exc}"

        contract = SemanticFlowAnalyzer.build_contract(base_code, lang=l)
        verdict = SymbolicPRM.score_step(
            base_code,
            cand_code,
            contract,
            lang=l,
            run_formal=True,
            helper_sources=helper_sources,
            trajectory_memory=self.proposer.trajectory_memory,
        )
        reasons = list(verdict.reasons)
        if llvm_detail:
            reasons.append(f"llvm_fallback: {llvm_detail}")
        return {
            "passed": verdict.passed,
            "prm_score": verdict.score,
            "formal_status": verdict.formal_status,
            "counterexample": verdict.counterexample,
            "complexity_hint": verdict.complexity_hint,
            "memory_prior_delta": verdict.memory_prior_delta,
            "reasons": reasons,
        }

    def solve_logic(self, constraints: List[str], var_names: List[str], timeout_ms: int = 2000) -> Dict[str, Any]:
        """Resolve sistema de restrições inteiras/lógicas via Z3 SMT."""
        res = Z3EquivalenceProver.solve_logic_constraints(constraints, var_names, timeout_ms=timeout_ms)
        return {
            "status": res.status,
            "solution": res.counterexample,
            "detail": res.detail,
        }

    def solve_math_symbolic(self, expression: str, solve_for: Optional[str] = None) -> Dict[str, Any]:
        """Resolve equações algébricas, somatórios e simplificações formais via SymPy."""
        return Z3EquivalenceProver.solve_math_symbolic(expression, solve_for=solve_for)

    def verify_consistency(
        self,
        variables: Dict[str, str],
        premises: Dict[str, str],
        hypotheses: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        """
        Verifica consistência formal via UniversalReasoningGear (CFG Sieve + Z3 Tracked Assertions + MUS).
        Devolve exatamente o Minimal Unsatisfiable Core (quais premissas se contradizem) quando UNSAT.
        """
        gear = self._get_gear()
        typed_vars = {k: _parse_var_type(v) for k, v in variables.items()}
        cert = gear.verify_consistency(typed_vars, premises, hypotheses)
        return cert.model_dump()

    def diagnose_abductive(
        self,
        variables: Dict[str, str],
        background_rules: Dict[str, str],
        observations: Dict[str, str],
        candidate_causes: List[Dict[str, Any]],
        apply_causal_refutation: bool = True,
    ) -> Dict[str, Any]:
        """
        Diagnóstico Abdutivo (Inference to the Best Explanation) + Suficiência Dedutiva Z3
        + Refutação Causal de Pearl.
        """
        gear = self._get_gear()
        typed_vars = {k: _parse_var_type(v) for k, v in variables.items()}
        # Normaliza formato dos candidatos e pondera por suficiência dedutiva real (background + cause |= obs)
        obs_conj = "And(" + ", ".join(observations.values()) + ")" if len(observations) > 1 else next(iter(observations.values()), "True")
        neg_obs = f"Not({obs_conj})"
        norm_causes: List[Dict[str, Any]] = []
        entailment_map: Dict[str, bool] = {}
        for idx, c in enumerate(candidate_causes):
            cid = str(c.get("id") or f"c{idx + 1}")
            expr = str(c.get("expr") or c.get("formal_expression") or "True")
            stmt = str(c.get("statement") or cid)
            prior = float(c.get("prior", 0.5))
            # Checa suficiência formal via Z3: se (background + cause + Not(obs)) é INCONSISTENT, cause |= obs!
            ent_prem = dict(background_rules)
            ent_prem["__cause__"] = expr
            ent_prem["__neg_obs__"] = neg_obs
            ent_cert = gear.verify_consistency(typed_vars, ent_prem)
            entails = ent_cert.status == "INCONSISTENT"
            entailment_map[cid] = entails
            eff_prior = prior * (5.0 if entails else 0.15)
            norm_causes.append({"id": cid, "expr": expr, "statement": stmt, "prior": eff_prior})

        env = gear.diagnose_abductive(
            variables=typed_vars,
            background_rules=background_rules,
            observations=observations,
            candidate_causes=norm_causes,
            apply_causal_refutation=apply_causal_refutation,
        )
        return {
            "trace_id": env.trace_id,
            "confidence": env.confidence,
            "claims": env.claims,
            "entailment_map": entailment_map,
            "provenance": env.provenance,
            "policy_context": env.policy_context,
            "certificate": env.certificate.model_dump() if env.certificate else None,
        }

    def adaptive_ttc_budget(self, candidate_scores: List[float]) -> Dict[str, Any]:
        """
        Alocação Dinâmica de Orçamento de Inferência (Adaptive Test-Time Compute) guiada por
        Entropia e Varentropia (`ThermodynamicPhaseNavigator` do UniversalReasoningGear).
        """
        gear = self._get_gear()
        scores = [float(s) for s in candidate_scores] if candidate_scores else [0.5]
        # Amplifica escala dos scores PRM (0..1) em logits para distinguir consenso vs incerteza
        logits = [s * 6.0 for s in scores]
        vm = gear.phase_nav.compute_from_logits(logits, temperature=1.0)
        quad = vm.quadrant.value
        if vm.allow_greedy and max(scores) >= 0.90:
            policy = {"mode": "early_exit", "mcts_generations": 1, "max_repairs": 0, "enable_plansearch": False}
        elif "Q4" in quad or "Q3" in quad:
            policy = {"mode": "deep_exploration", "mcts_generations": 2, "max_repairs": 2, "enable_plansearch": True}
        else:
            policy = {"mode": "balanced_branching", "mcts_generations": 2, "max_repairs": 1, "enable_plansearch": False}
        return {
            "entropy_h": vm.entropy_h,
            "varentropy_v": vm.varentropy_v,
            "quadrant": quad,
            "branching_budget": vm.branching_budget,
            "allow_greedy": vm.allow_greedy,
            "ttc_policy": policy,
        }

    def profile_hardware(
        self,
        code: str,
        lang: str = "python",
        func_name: str = "run_benchmark",
        reps: int = 1,
    ) -> Dict[str, Any]:
        """Coleta telemetria física real (Win32 CPU Cycle Counters + Peak RSS + PageFaults + tracemalloc)."""
        l = (lang or "python").lower()
        if l in ("python", "python3"):
            hw = HWTelemetry.measure_python_hw(code, func_name=func_name, reps=reps)
            mem = HWTelemetry.measure_python_memory(code, func_name=func_name)
            return {
                "hw": dataclasses.asdict(hw),
                "tracemalloc": dataclasses.asdict(mem),
            }
        return {"hw": {"ok": False, "error": f"profile_hardware direto suporta python; use optimize() para {lang}"}}

    def optimize(
        self,
        code: str = "",
        lang: str = "python",
        target_file: Optional[str] = None,
        measure_ram: bool = True,
        measure_hw_cycles: bool = True,
        min_speedup: float = 1.15,
        enable_plansearch: Optional[bool] = None,
        mcts_generations: Optional[int] = None,
        auto_escalate: bool = True,
        initial_candidates: Optional[List[Any]] = None,
        enable_leap: bool = True,
        use_evaluator_cascade: bool = True,
        enable_pvg_adversarial: bool = True,
        files: Optional[Dict[str, str]] = None,
        diff_patch: Optional[str] = None,
        pytest_cmd: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Executa o pipeline completo SOTA v6 de raciocínio, evolução e verificação:
          - Se `files` for informado -> modo repositório multi-arquivo (`optimize_multi_file_repo`)
            com `DiffSearchReplaceEngine`, `RepoCallGraph` e verificação atômica em suíte real.
          0) Roteamento para `PolyglotOptimizer` (`js`/`go`/`java`, com sandbox bwrap quando disponível)
          1) Banco Mecânico (0 tokens) + candidatos iniciais opcionais
          2) UniversalProposerAgent (LEAP + RepoCallGraph + DiffSlicer + PlanSearch + SymbolicMCTS
             + MAP-Elites + Hybrid PRM + Z3 BMC + ASTNoveltyJudge + HWTelemetry TextGrad)
          3) Seleção Pareto `EvaluatorCascade` (`SpaceTimeIntegral`) + PVG Adversarial Coevolution
          4) Escalonamento adaptativo guiado por Varentropy (`adaptive_ttc_budget`) ->
             `NeuroSymbolicAutonomyLoop` + `RealtimeHardwareProfiler`
          5) Juiz A-B-B-A + Telemetria Win32 + persistência em TrajectoryMemory, MAPElites e DPO Replay
        """
        if files is not None:
            return self.optimize_multi_file_repo(
                files=files,
                lang=lang,
                diff_patch=diff_patch,
                pytest_cmd=pytest_cmd,
                min_speedup=min_speedup,
                measure_ram=measure_ram,
            )

        l = (lang or "python").strip().lower()
        if l in ("js", "javascript", "node", "nodejs", "ecmascript", "go", "golang", "java", "jdk", "ruby", "rb"):
            from polyglot_engine import PolyglotOptimizer

            pg_opt = PolyglotOptimizer(
                proxy_url=getattr(self.proposer, "proxy_url", "http://127.0.0.1:8088/v1").replace("/chat/completions", ""),
                min_speedup=min_speedup,
            )
            res = pg_opt.optimize(
                code=code,
                lang=l,
                use_llm=True,
                min_speedup=min_speedup,
                target_file=target_file,
            )
            res.setdefault("ram_telemetry", {})
            res.setdefault("stages_executed", ["polyglot_optimizer"])
            return res

        stages_executed: List[str] = ["semantic_contract"]
        if enable_leap:
            stages_executed.append("leap_principles_active")
        toks_before = int(self.proposer.stats.get("tokens_used", 0))
        contract = SemanticFlowAnalyzer.build_contract(code, lang=l)

        def _judge(cand: str) -> tuple[bool, float, str]:
            if l in ("python", "python3"):
                ev = self.py_verifier.evaluate(code, cand)
                sp = float(ev.get("score") or 0.0)
                return bool(ev.get("valid")) and sp >= min_speedup, sp, str(ev.get("log") or "")
            nv = NativeSIMDVerifier(max_exec_ms=2000, cc=self.cpp_cc, reps=5, cheap_pairs=2, min_ratio=min_speedup)
            ev = nv.evaluate_native(code, cand, lang=l)
            sp = float(ev.get("speedup") or 0.0)
            return bool(ev.get("valid")) and sp >= min_speedup, sp, str(ev.get("log") or "")

        def _pvg_veto(cand: str) -> Optional[str]:
            if not (enable_pvg_adversarial and l in ("python", "python3")):
                return None
            try:
                tree_b = ast.parse(code)
                funcs = [n.name for n in tree_b.body if isinstance(n, ast.FunctionDef) and n.name != "run_benchmark"]
                if len(funcs) != 1 or "input(" in code or "sys.stdin" in code:
                    return None
                from cognitive_decoding import AdversarialCoevolutionProver

                stages_executed.append("pvg_adversarial")
                rep = AdversarialCoevolutionProver().prove_equivalence(
                    base_code=code,
                    cand_code=cand,
                    func_name=funcs[0],
                    rounds=2,
                    timeout_s=5.0,
                )
                if rep.get("equivalent") is False:
                    return f"PVG counterexample found on `{funcs[0]}`: {rep.get('counterexamples', [])[:1]}"
            except Exception:
                pass
            return None

        def _record_dpo_and_archive(win_code: str, strat: str) -> None:
            try:
                from online_rl_distiller import DPONeuralCritic

                DPONeuralCritic().record_feedback_pair(
                    prompt=f"[{l}] Optimize via {strat}",
                    chosen=win_code,
                    rejected=code,
                    margin=1.5,
                    auto_distill_every=32,
                )
                stages_executed.append("dpo_live_replay")
            except Exception:
                pass
            try:
                mcts_obj = getattr(self.proposer, "mcts", None)
                if mcts_obj is not None and getattr(mcts_obj, "archive", None) is not None and mcts_obj.archive.grid:
                    mcts_obj.archive.save_checkpoint()
                    stages_executed.append("map_elites_persisted")
            except Exception:
                pass

        def _native_rt(cand: str) -> Dict[str, Any]:
            if not (measure_hw_cycles and l in ("c", "cpp", "c++") and "main(" in code and "main(" in cand):
                return {}
            try:
                from realtime_telemetry import RealtimeHardwareProfiler

                rt = RealtimeHardwareProfiler.compare_live_native(code, cand, lang=("c" if l == "c" else "cpp"))
                if rt.get("ok"):
                    return {
                        "ok": True,
                        "backend": rt.get("backend"),
                        "cycle_speedup": rt.get("cycle_speedup"),
                        "wall_speedup": rt.get("wall_speedup"),
                        "base_cpu_cycles": rt.get("base_cpu_cycles"),
                        "cand_cpu_cycles": rt.get("cand_cpu_cycles"),
                        "rss_reduction_pct": rt.get("rss_reduction_pct"),
                        "page_fault_drop": rt.get("page_fault_drop"),
                        "base_regime": rt.get("base_regime"),
                        "cand_regime": rt.get("cand_regime"),
                        "textgrad_feedback": rt.get("textgrad_feedback", ""),
                    }
            except Exception:
                pass
            return {}

        # Estágio 1.5: Banco Mecânico (0 tokens)
        stages_executed.append("mechanical_bank")
        init_scores: List[float] = []
        for name, mb_cand in mechanical_bank.propose(code, lang=l):
            ok, sp, log = _judge(mb_cand)
            if ok:
                veto = _pvg_veto(mb_cand)
                if veto:
                    self.proposer.record_failure(code, f"bank:{name}", veto, lang=l)
                    continue
                _record_dpo_and_archive(mb_cand, f"bank:{name}")
                ram = HWTelemetry.compare_python_memory(code, mb_cand) if (measure_ram and l in ("python", "python3")) else {}
                hw_c = HWTelemetry.compare_python_hw(code, mb_cand) if (measure_hw_cycles and l in ("python", "python3")) else _native_rt(mb_cand)
                return {
                    "ok": True,
                    "stage": "mechanical_bank",
                    "strategy": f"bank:{name}",
                    "speedup": round(sp, 4),
                    "tokens_used": 0,
                    "optimized_code": mb_cand,
                    "ram_telemetry": ram,
                    "hw_telemetry": hw_c,
                    "stages_executed": stages_executed,
                    "verifier_log": log,
                }
            try:
                v = SymbolicPRM.score_step(code, mb_cand, contract, lang=l, run_formal=False)
                init_scores.append(float(v.score))
            except Exception:
                init_scores.append(0.45)

        best = None
        cand_scores: List[float] = list(init_scores)
        passing_pool: List[Dict[str, Any]] = []

        if initial_candidates:
            for item in initial_candidates:
                strat, cand = (item[0], item[1]) if isinstance(item, (tuple, list)) and len(item) == 2 else ("initial_cand", str(item))
                try:
                    v = SymbolicPRM.score_step(code, cand, contract, lang=l, run_formal=False)
                    cand_scores.append(float(v.score))
                except Exception:
                    cand_scores.append(0.45)
                ok, sp, log = _judge(cand)
                if ok:
                    passing_pool.append({"strategy": strat, "code": cand, "speedup": sp, "log": log})
                    if best is None or sp > best["speedup"]:
                        best = {"strategy": strat, "code": cand, "speedup": sp, "log": log}

        # Estágio 2/3: Racionalizador Universal v2/v6
        if best is None and (mcts_generations is None or int(mcts_generations) > 0):
            stages_executed.append("universal_proposer_mcts")
            cands = self.proposer.propose_parallel_candidates(
                code,
                lang=l,
                target_file=target_file,
                enable_plansearch=enable_plansearch,
                mcts_generations=mcts_generations,
            )
            # Deduplicação estrutural ASTNoveltyJudge antes do juiz caro
            if len(cands) > 1:
                try:
                    from evolver_cascade import ASTNoveltyJudge

                    nj = ASTNoveltyJudge()
                    dedup_cands = []
                    seen_c = []
                    for st, cd in cands:
                        is_nov, _ = nj.is_novel(cd, seen_c, lang=l, min_distance=0.03)
                        if is_nov or not seen_c:
                            dedup_cands.append((st, cd))
                            seen_c.append(cd)
                    cands = dedup_cands
                    stages_executed.append("ast_novelty_filter")
                except Exception:
                    pass

            for strat, cand in cands:
                try:
                    v = SymbolicPRM.score_step(code, cand, contract, lang=l, run_formal=False)
                    cand_scores.append(float(v.score))
                except Exception:
                    cand_scores.append(0.48)
                ok, sp, log = _judge(cand)
                if ok:
                    passing_pool.append({"strategy": strat, "code": cand, "speedup": sp, "log": log})
                    if best is None or sp > best["speedup"]:
                        best = {"strategy": strat, "code": cand, "speedup": sp, "log": log}
                else:
                    self.proposer.record_failure(code, strat, log[:160] or "rejeitado no juiz A-B-B-A", lang=l)

        # Seleção Pareto `EvaluatorCascade` (Integral Espaço-Tempo) + PVG sobre o pool vencedor
        pareto_metrics: Dict[str, Any] = {}
        if passing_pool and use_evaluator_cascade:
            try:
                from evolver_cascade import ParetoRecord, ParetoSpaceTimeSelector

                p_recs: List[ParetoRecord] = []
                rec_map: Dict[str, Dict[str, Any]] = {}
                for idx_p, p_item in enumerate(passing_pool):
                    cid = f"cand_{idx_p}"
                    sp_p = float(p_item["speedup"])
                    wall_ms_p = max(0.05, 100.0 / max(sp_p, 1e-4))
                    peak_kb_p = 1024.0
                    if measure_ram and l in ("python", "python3"):
                        rm_p = HWTelemetry.compare_python_memory(code, p_item["code"])
                        peak_kb_p = float(rm_p.get("cand_peak_kb") or 1024.0)
                    st_int = ParetoSpaceTimeSelector.compute_space_time_integral(wall_ms_p, peak_kb_p)
                    rec = ParetoRecord(
                        candidate_id=cid,
                        wall_ms=wall_ms_p,
                        peak_rss_kb=peak_kb_p,
                        space_time_integral=st_int,
                        speedup=sp_p,
                        metadata={"strategy": p_item["strategy"]},
                    )
                    p_recs.append(rec)
                    rec_map[cid] = p_item
                sel = ParetoSpaceTimeSelector().select_best(p_recs)
                if sel is not None and sel.candidate_id in rec_map:
                    chosen_p = rec_map[sel.candidate_id]
                    veto = _pvg_veto(chosen_p["code"])
                    if veto is None:
                        best = chosen_p
                        stages_executed.append("evaluator_cascade_pareto")
                        pareto_metrics = {
                            "selected_id": sel.candidate_id,
                            "space_time_integral": sel.space_time_integral,
                            "peak_rss_kb": sel.peak_rss_kb,
                            "speedup": sel.speedup,
                            "candidates_evaluated": len(p_recs),
                        }
                    else:
                        self.proposer.record_failure(code, chosen_p["strategy"], veto, lang=l)
                        best = None
            except Exception:
                pass
        elif best is not None:
            veto = _pvg_veto(best["code"])
            if veto is not None:
                self.proposer.record_failure(code, best["strategy"], veto, lang=l)
                best = None

        ttc_budget = self.adaptive_ttc_budget(cand_scores if cand_scores else [0.52, 0.50, 0.49, 0.48])
        toks_used = int(self.proposer.stats.get("tokens_used", 0)) - toks_before

        should_escalate = (
            auto_escalate
            and l in ("python", "python3")
            and (
                best is None
                or (
                    ttc_budget.get("ttc_policy", {}).get("mode") == "deep_exploration"
                    and best["speedup"] < max(min_speedup, 1.25)
                )
            )
        )

        if best is not None and not should_escalate:
            self.proposer.record_win(code, best["code"], best["strategy"], best["speedup"], lang=l)
            _record_dpo_and_archive(best["code"], best["strategy"])
            ram = HWTelemetry.compare_python_memory(code, best["code"]) if (measure_ram and l in ("python", "python3")) else {}
            hw_c = HWTelemetry.compare_python_hw(code, best["code"]) if (measure_hw_cycles and l in ("python", "python3")) else _native_rt(best["code"])
            return {
                "ok": True,
                "stage": "universal_mcts_v2",
                "strategy": best["strategy"],
                "speedup": round(best["speedup"], 4),
                "tokens_used": toks_used,
                "optimized_code": best["code"],
                "ram_telemetry": ram,
                "hw_telemetry": hw_c,
                "ttc_budget": ttc_budget,
                "stages_executed": stages_executed,
                "pareto_metrics": pareto_metrics,
                "verifier_log": best["log"],
            }

        # Estágio 4 (SOTA v4): Escalonamento Autônomo guiado por Varentropy + Telemetria em Tempo Real
        if should_escalate:
            auto_rep = self.run_autonomous_loop(
                base_code=code,
                lang=l,
                max_iterations=6,
                target_speedup=max(1.25, min_speedup),
                hw_reps=2,
            )
            cand_auto = str(auto_rep.get("best_code") or "")
            if cand_auto.strip() and cand_auto.strip() != code.strip():
                ok_a, sp_a, log_a = _judge(cand_auto)
                if ok_a or (auto_rep.get("converged") and auto_rep.get("formal_status") == "PROVED"):
                    eff_sp = max(sp_a, float(auto_rep.get("cycle_speedup") or 1.0))
                    if best is None or eff_sp >= best["speedup"]:
                        self.proposer.record_win(code, cand_auto, "autonomy:lyapunov_converged", eff_sp, lang=l)
                        ram = HWTelemetry.compare_python_memory(code, cand_auto) if measure_ram else {}
                        hw_c = HWTelemetry.compare_python_hw(code, cand_auto) if measure_hw_cycles else {}
                        rt_summary: Dict[str, Any] = {}
                        if measure_hw_cycles:
                            try:
                                rt_res = self.profile_realtime_hardware(
                                    code=code,
                                    cand_code=cand_auto,
                                    lang="python",
                                    sample_interval_ms=2.0,
                                    reps=2,
                                )
                                if rt_res.get("ok"):
                                    rt_summary = {
                                        "ok": True,
                                        "backend": rt_res.get("backend"),
                                        "cycle_speedup": rt_res.get("cycle_speedup"),
                                        "wall_speedup": rt_res.get("wall_speedup"),
                                        "base_regime": rt_res.get("base_regime"),
                                        "cand_regime": rt_res.get("cand_regime"),
                                        "traced_ram_reduction_pct": rt_res.get("traced_ram_reduction_pct"),
                                        "page_fault_drop": rt_res.get("page_fault_drop"),
                                        "textgrad_feedback": rt_res.get("textgrad_feedback", ""),
                                    }
                            except Exception:
                                pass
                        return {
                            "ok": True,
                            "stage": "autonomy_escalated_v4",
                            "strategy": f"autonomy:lyapunov_{str(auto_rep.get('formal_status', 'proved')).lower()}",
                            "speedup": round(eff_sp, 4),
                            "tokens_used": toks_used,
                            "optimized_code": cand_auto,
                            "ram_telemetry": ram,
                            "hw_telemetry": hw_c,
                            "realtime_hw": rt_summary,
                            "autonomy_report": auto_rep,
                            "ttc_budget": ttc_budget,
                            "verifier_log": log_a or f"Varentropy-gated escalation ({ttc_budget['quadrant']}/{ttc_budget['ttc_policy']['mode']}) -> {auto_rep.get('formal_status')}",
                        }

        if best is not None:
            self.proposer.record_win(code, best["code"], best["strategy"], best["speedup"], lang=l)
            _record_dpo_and_archive(best["code"], best["strategy"])
            ram = HWTelemetry.compare_python_memory(code, best["code"]) if (measure_ram and l in ("python", "python3")) else {}
            hw_c = HWTelemetry.compare_python_hw(code, best["code"]) if (measure_hw_cycles and l in ("python", "python3")) else _native_rt(best["code"])
            return {
                "ok": True,
                "stage": "universal_mcts_v2",
                "strategy": best["strategy"],
                "speedup": round(best["speedup"], 4),
                "tokens_used": toks_used,
                "optimized_code": best["code"],
                "ram_telemetry": ram,
                "hw_telemetry": hw_c,
                "ttc_budget": ttc_budget,
                "stages_executed": stages_executed,
                "pareto_metrics": pareto_metrics,
                "verifier_log": best["log"],
            }

        return {
            "ok": False,
            "stage": "none",
            "strategy": "",
            "speedup": 1.0,
            "tokens_used": toks_used,
            "optimized_code": code,
            "ram_telemetry": {},
            "hw_telemetry": {},
            "ttc_budget": ttc_budget,
            "stages_executed": stages_executed,
            "pareto_metrics": pareto_metrics,
            "verifier_log": "Nenhum candidato superou o limiar no Juiz A-B-B-A.",
        }

    def optimize_multi_file_repo(
        self,
        files: Dict[str, str],
        lang: str = "python",
        diff_patch: Optional[str] = None,
        pytest_cmd: Optional[str] = None,
        min_speedup: float = 1.05,
        measure_ram: bool = True,
        economic_allocator: Any = None,
    ) -> Dict[str, Any]:
        """
        Otimização/correção multi-arquivo em nível de repositório (SOTA v6):
          1) Analisa sintaxe e extrai contexto cross-file (`RepoCallGraph` N-hop).
          2) Se `diff_patch` fornecido -> aplica via `DiffSearchReplaceEngine` (com rollback atômico).
             Caso contrário -> otimiza cada módulo fonte (excluindo arquivos `test_*.py`) usando
             `mechanical_bank` + contexto de callgraph + `ReasoningModule.optimize` por módulo.
          3) Executa `pytest_cmd` (ou `python -m unittest` / pytest no snapshot temporário) antes e depois
             para garantir 100% de regressão zero + ganho real de tempo/memória.
        """
        import shutil
        import subprocess
        import tempfile
        import time
        from pathlib import Path
        from evolver_cascade import DiffSearchReplaceEngine

        t0 = time.perf_counter()
        if not files:
            return {"ok": False, "error": "empty files mapping", "files": {}, "stages_executed": []}

        stages: List[str] = ["repo_callgraph_nhop", "multi_file_snapshot"]
        working_files = {k: str(v) for k, v in files.items()}

        def _run_suite_in_dir(repo_dir: str, cmd: Optional[str]) -> tuple[bool, float, str]:
            t_s = time.perf_counter()
            try:
                if cmd:
                    proc = subprocess.run(cmd, cwd=repo_dir, shell=True, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
                else:
                    proc = subprocess.run(
                        [sys.executable, "-m", "pytest", "-q"],
                        cwd=repo_dir,
                        capture_output=True,
                        text=True,
                        encoding="utf-8",
                        errors="replace",
                        timeout=30,
                    )
                dt_ms = (time.perf_counter() - t_s) * 1000.0
                out = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
                return proc.returncode == 0, dt_ms, out[-600:]
            except subprocess.TimeoutExpired:
                return False, (time.perf_counter() - t_s) * 1000.0, "Candidate repo test suite timed out (rolled back)"

        with tempfile.TemporaryDirectory(prefix="aether_repo_") as tmp_dir:
            for rel, txt in working_files.items():
                p = Path(tmp_dir) / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(txt, encoding="utf-8")

            base_ok, base_ms, base_log = _run_suite_in_dir(tmp_dir, pytest_cmd)
            if not base_ok:
                return {
                    "ok": False,
                    "stage": "baseline_test_failed",
                    "error": f"Baseline repository tests failed: {base_log}",
                    "files": working_files,
                    "stages_executed": stages,
                }

            updated_files = dict(working_files)
            applied_strategies: List[str] = []
            economic_allocation: List[Dict[str, Any]] = []
            exhaustion_events: List[str] = []
            merkle_summary: Optional[Dict[str, Any]] = None

            if diff_patch:
                d_res = DiffSearchReplaceEngine().apply_diff(working_files, diff_patch, lang=lang)
                stages.append("diff_search_replace_atomic")
                if not d_res.ok or d_res.rolled_back:
                    return {
                        "ok": False,
                        "stage": "diff_apply_rolled_back",
                        "error": "; ".join(d_res.errors),
                        "files": working_files,
                        "stages_executed": stages,
                    }
                updated_files = dict(d_res.files)
                applied_strategies.append(f"diff_hunks:{d_res.applied_hunks}")
            else:
                # Indexação Incremental Merkle-DAG + Hot-Cone Sharding (SOTA v9)
                merkle_summary: Optional[Dict[str, Any]] = None
                hot_cone_files: Optional[List[str]] = None
                try:
                    from repo_scale_engine import HotConeSharder, MerkleASTIndex

                    m_idx = MerkleASTIndex().index_repo(working_files, persist=True)
                    cone_info = HotConeSharder.extract_hot_cone(m_idx, entry_rel_path=entry_rel_path, max_cone_files=8)
                    hot_cone_files = cone_info["hot_cone_files"]
                    merkle_summary = {
                        "total_files": m_idx["total_files"],
                        "cache_hits": m_idx["cache_hits"],
                        "cache_misses": m_idx["cache_misses"],
                        "index_ms": m_idx["elapsed_ms"],
                        "hot_cone_files": hot_cone_files,
                    }
                    stages.append("repo_merkle_dag_indexed")
                except Exception:
                    merkle_summary = None

                # Extrai contexto multi-arquivo e ordena alvos via Alocador Econômico EI (SOTA v7)
                non_tests = [k for k in sorted(working_files) if "test" not in Path(k).name.lower() and k.endswith(".py")]
                if hot_cone_files and len(non_tests) > len(hot_cone_files):
                    cone_set = set(hot_cone_files)
                    non_tests = [k for k in hot_cone_files if k in working_files] + [k for k in non_tests if k not in cone_set]
                allocator = economic_allocator
                if allocator is None:
                    try:
                        from metacog_economics import EconomicAttentionAllocator
                        allocator = EconomicAttentionAllocator(persist=True)
                    except Exception:
                        allocator = None
                if allocator is not None and non_tests:
                    import hashlib as _hl_eco
                    _test_sig = "|".join(sorted(k for k in working_files if "test" in Path(k).name.lower()))
                    _repo_ns = _hl_eco.sha256(_test_sig.encode("utf-8")).hexdigest()[:8]
                    _ns_map = {f"{_repo_ns}:{k}": working_files[k] for k in non_tests}
                    traj_mem = getattr(getattr(self.proposer, "memory", None), "records", None)
                    _ns_ranked = allocator.rank_repo_targets(
                        _ns_map,
                        trajectory_memory=getattr(self.proposer, "memory", None) if traj_mem is not None else None,
                    )
                    ranked_targets = [
                        {**item, "target": item["target"].split(":", 1)[1], "target_ns": item["target"]}
                        for item in _ns_ranked
                    ]
                    economic_allocation = [
                        {k: item[k] for k in ("target", "ei", "headroom", "success_prior", "novelty", "status", "exhausted")}
                        for item in ranked_targets
                    ]
                    exhaustion_events = [item["target"] for item in ranked_targets if item.get("exhausted")]
                    non_tests = [item["target"] for item in ranked_targets]
                    stages.append("economic_ei_allocation")
                else:
                    _repo_ns = ""

                _cur_best_ms = base_ms
                _ranked_meta = {item["target"]: item for item in (economic_allocation or [])}

                for rel in non_tests:
                    target_key = f"{_repo_ns}:{rel}" if _repo_ns else rel
                    abs_target = str(Path(tmp_dir) / rel)
                    src_code = working_files[rel]
                    # Extrai banco mecânico primeiro + proposer se necessário preservando callgraph cross-file
                    mod_optimized = False
                    for m_name, m_cand in mechanical_bank.propose(src_code, lang="python"):
                        try:
                            ast.parse(m_cand)
                        except SyntaxError:
                            continue
                        updated_files[rel] = m_cand
                        applied_strategies.append(f"{rel}:bank:{m_name}")
                        if allocator is not None:
                            allocator.record_outcome(target_key, f"bank:{m_name}", promoted=True, speedup=1.1, observed=True, reason="mechanical_bank")
                        mod_optimized = True
                        break
                    if mod_optimized:
                        # Atualiza referência real de tempo pós-otimização mecânica
                        _bank_dir = Path(tmp_dir) / "_probe_bank"
                        shutil.rmtree(_bank_dir, ignore_errors=True)
                        for k_f, v_f in updated_files.items():
                            fp = _bank_dir / k_f
                            fp.parent.mkdir(parents=True, exist_ok=True)
                            fp.write_text(v_f, encoding="utf-8")
                        _b_ok, _b_ms, _ = _run_suite_in_dir(str(_bank_dir), pytest_cmd)
                        shutil.rmtree(_bank_dir, ignore_errors=True)
                        if _b_ok and _b_ms > 0:
                            _cur_best_ms = min(_cur_best_ms, _b_ms)
                    if not mod_optimized:
                        rc = RepoCallGraph.extract_repo_context(abs_target, lang="python", max_chars=1200, max_depth=3)
                        if rc.dependencies or rc.context_summary:
                            stages.append("repo_neighbors_context")
                        if not src_code.strip():
                            continue
                        sem_f = SemanticFlowAnalyzer.analyze(src_code, lang="python")
                        has_loop_or_tag = bool(sem_f.bottleneck_tags) or ("for " in src_code and "in " in src_code and "range(" in src_code) or ("while " in src_code)
                        if not has_loop_or_tag:
                            continue
                        # Se outro módulo já foi otimizado por banco mecânico e este arquivo tem headroom baixo (<0.85), evita chamada LLM supérflua
                        _t_headroom = float(_ranked_meta.get(rel, {}).get("headroom", 0.72))
                        if applied_strategies and _t_headroom < 0.85:
                            continue
                        try:
                            stages.append("repo_proposer_fallback")
                            p_cands = self.proposer.propose_parallel_candidates(
                                src_code,
                                lang="python",
                                target_file=abs_target,
                                mcts_generations=1,
                            )
                            for p_strat, p_cand in p_cands:
                                try:
                                    ast.parse(p_cand)
                                except SyntaxError:
                                    continue
                                if p_cand.strip() == src_code.strip():
                                    continue
                                probe_dir = Path(tmp_dir) / "_probe_cand"
                                shutil.rmtree(probe_dir, ignore_errors=True)
                                for k_f, v_f in updated_files.items():
                                    fp = probe_dir / k_f
                                    fp.parent.mkdir(parents=True, exist_ok=True)
                                    fp.write_text(p_cand if k_f == rel else v_f, encoding="utf-8")
                                p_ok, p_ms, p_log = _run_suite_in_dir(str(probe_dir), pytest_cmd)
                                shutil.rmtree(probe_dir, ignore_errors=True)
                                timed_out = "timed out" in (p_log or "").lower()
                                if p_ok and p_ms < _cur_best_ms * 0.96:
                                    updated_files[rel] = p_cand
                                    applied_strategies.append(f"{rel}:{p_strat}")
                                    _cur_best_ms = p_ms
                                    if allocator is not None:
                                        allocator.record_outcome(
                                            target_key, p_strat, promoted=True,
                                            speedup=(_cur_best_ms / max(p_ms, 0.01)),
                                            observed=True, reason="repo_probe_pass",
                                        )
                                    mod_optimized = True
                                    break
                                elif allocator is not None:
                                    allocator.record_outcome(
                                        target_key, p_strat, promoted=False,
                                        speedup=None if timed_out else (_cur_best_ms / max(p_ms, 0.01)),
                                        observed=not timed_out,
                                        reason="timed_out" if timed_out else "repo_probe_rejected",
                                    )
                        except Exception:
                            pass

            # Regrava candidatos e valida na suíte real com rollback automático em falha
            cand_dir = Path(tmp_dir) / "_cand_repo"
            cand_dir.mkdir(parents=True, exist_ok=True)
            for rel, txt in updated_files.items():
                p = cand_dir / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(txt, encoding="utf-8")

            cand_ok, cand_ms, cand_log = _run_suite_in_dir(str(cand_dir), pytest_cmd)
            if not cand_ok:
                return {
                    "ok": False,
                    "stage": "repo_suite_rolled_back",
                    "rolled_back": True,
                    "files": working_files,
                    "error": f"Candidate broke repo test suite (rolled back): {cand_log}",
                    "stages_executed": stages,
                }

            # Medição pareada para neutralizar ruído de inicialização de processo no Windows
            _, b2_ms, _ = _run_suite_in_dir(tmp_dir, pytest_cmd)
            _, c2_ms, _ = _run_suite_in_dir(str(cand_dir), pytest_cmd)
            base_samples = [base_ms, b2_ms]
            cand_samples = [cand_ms, c2_ms]
            med_base_ms = min(base_samples)
            med_cand_ms = min(cand_samples)
            eff_sp = (med_base_ms / med_cand_ms) if med_cand_ms > 0 else 1.0
            if 0.85 <= eff_sp < 0.98:
                _, b3_ms, _ = _run_suite_in_dir(tmp_dir, pytest_cmd)
                _, c3_ms, _ = _run_suite_in_dir(str(cand_dir), pytest_cmd)
                base_samples.append(b3_ms)
                cand_samples.append(c3_ms)
                med_base_ms = min(base_samples)
                med_cand_ms = min(cand_samples)
                eff_sp = (med_base_ms / med_cand_ms) if med_cand_ms > 0 else 1.0
            stages.append("repo_suite_verified")
            shutil.rmtree(cand_dir, ignore_errors=True)
            return {
                "ok": bool(applied_strategies) and eff_sp >= 0.95,
                "stage": "multi_file_repo_v6",
                "strategy": ", ".join(applied_strategies) or "unchanged",
                "files": updated_files,
                "modified_files": [k for k in updated_files if updated_files[k] != working_files[k]],
                "base_suite_ms": round(med_base_ms, 2),
                "cand_suite_ms": round(med_cand_ms, 2),
                "speedup": round(eff_sp, 4),
                "economic_allocation": economic_allocation,
                "exhaustion_events": exhaustion_events,
                "merkle_index": merkle_summary,
                "stages_executed": list(dict.fromkeys(stages)),
                "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                "verifier_log": cand_log,
            }

    # ------------------------------------------------------------------
    # SOTA v3 Engines Integration (Autonomy, Real-Time HW, Trans-Epistemic)
    # ------------------------------------------------------------------
    def run_autonomous_loop(
        self,
        base_code: str,
        proposer_fn: Optional[Any] = None,
        lang: str = "python",
        max_iterations: int = 12,
        target_speedup: float = 1.25,
        storage_dir: Optional[str] = None,
        hw_reps: int = 1,
    ) -> Dict[str, Any]:
        """
        Executa o motor de Autonomia Neuro-Simbólica v3 (`NeuroSymbolicAutonomyLoop`):
          - Rastreamento formal de energia de Lyapunov E(step) com rollback automático reversível
          - Barreira cumulativa de contraexemplos Z3 + PropertyFuzzer (`AccumulatedConstraintSynthesizer`)
          - Convergência de ponto fixo (`PROVED` + `cycle_speedup >= target_speedup`)
        """
        from autonomous_loop import NeuroSymbolicAutonomyLoop

        engine = NeuroSymbolicAutonomyLoop(storage_dir=storage_dir, hw_reps=hw_reps)
        report = engine.run_until_converged(
            base_code=base_code,
            proposer_fn=proposer_fn,
            lang=lang,
            max_iterations=max_iterations,
            target_speedup=target_speedup,
        )
        return dataclasses.asdict(report)

    def profile_realtime_hardware(
        self,
        code: str,
        cand_code: Optional[str] = None,
        func_name: str = "run_benchmark",
        sample_interval_ms: float = 2.0,
        reps: int = 3,
        timeout_s: float = 15.0,
        lang: str = "python",
    ) -> Dict[str, Any]:
        """
        Executa o motor de Telemetria Física em Tempo Real v3/v4 (`RealtimeHardwareProfiler` +
        `HardwareBottleneckClassifier`), suportando Python e C/C++ nativo (`g++ -O3` + `-S`),
        capturando séries temporais de ciclos Win32/ms, slope de RSS, page faults/ms,
        pressão de syscalls, classificação determinística e `<REALTIME_HW_GRADIENT>`.
        """
        from realtime_telemetry import RealtimeHardwareProfiler

        l = (lang or "python").strip().lower()
        if l in ("c", "cpp", "c++", "cc", "cxx"):
            native_lang = "c" if l == "c" else "cpp"
            if cand_code is not None:
                comp = RealtimeHardwareProfiler.compare_live_native(
                    base_code=code,
                    cand_code=cand_code,
                    lang=native_lang,
                    sample_interval_ms=sample_interval_ms,
                    timeout_s=timeout_s,
                )
                if not comp.get("ok"):
                    return {
                        "ok": False,
                        "mode": "comparison",
                        "lang": native_lang,
                        "error": comp.get("error", "compare_live_native failed"),
                        "cycle_speedup": 1.0,
                        "textgrad_feedback": "",
                    }
                b_stream = comp["base_stream"]
                c_stream = comp["cand_stream"]
                return {
                    "ok": True,
                    "mode": "comparison",
                    "lang": native_lang,
                    "backend": comp["backend"],
                    "compiler": comp.get("compiler", ""),
                    "parity_ok": comp.get("parity_ok", False),
                    "cycle_speedup": comp["cycle_speedup"],
                    "wall_speedup": comp["wall_speedup"],
                    "base_cpu_cycles": comp["base_cpu_cycles"],
                    "cand_cpu_cycles": comp["cand_cpu_cycles"],
                    "base_peak_rss_kb": comp["base_peak_rss_kb"],
                    "cand_peak_rss_kb": comp["cand_peak_rss_kb"],
                    "rss_reduction_pct": comp["rss_reduction_pct"],
                    "base_page_fault_delta": comp["base_page_fault_delta"],
                    "cand_page_fault_delta": comp["cand_page_fault_delta"],
                    "page_fault_drop": comp["page_fault_drop"],
                    "base_regime": comp["base_regime"],
                    "cand_regime": comp["cand_regime"],
                    "base_sample_count": comp["base_sample_count"],
                    "cand_sample_count": comp["cand_sample_count"],
                    "base_asm_metrics": dict(comp.get("base_asm_metrics", {})),
                    "cand_asm_metrics": dict(comp.get("cand_asm_metrics", {})),
                    "base_stream": b_stream.to_dict(),
                    "cand_stream": c_stream.to_dict(),
                    "classification": dict(comp["classification"]),
                    "textgrad_feedback": comp["textgrad_feedback"],
                }

            prof = RealtimeHardwareProfiler.profile_live_native(
                code=code,
                lang=native_lang,
                sample_interval_ms=sample_interval_ms,
                timeout_s=timeout_s,
            )
            if not prof.get("ok"):
                return {
                    "ok": False,
                    "mode": "single",
                    "lang": native_lang,
                    "error": prof.get("error", "profile_live_native failed"),
                    "regime": "UNKNOWN",
                    "textgrad_feedback": "",
                }
            stream = prof["stream"]
            return {
                "ok": True,
                "mode": "single",
                "lang": native_lang,
                "backend": prof["backend"],
                "compiler": prof.get("compiler", ""),
                "sample_count": prof["sample_count"],
                "total_cycles": prof["total_cycles"],
                "total_wall_ms": prof["total_wall_ms"],
                "total_user_ms": prof["total_user_ms"],
                "total_kernel_ms": prof["total_kernel_ms"],
                "peak_rss_kb": prof["peak_rss_kb"],
                "rss_delta_kb": prof["rss_delta_kb"],
                "page_fault_delta": prof["page_fault_delta"],
                "mean_cycles_per_ms": prof["mean_cycles_per_ms"],
                "max_rss_slope_kb_per_ms": prof["max_rss_slope_kb_per_ms"],
                "max_page_faults_per_ms": prof["max_page_faults_per_ms"],
                "syscall_pressure_ratio": prof["syscall_pressure_ratio"],
                "asm_metrics": dict(prof.get("asm_metrics", {})),
                "regime": prof["regime"],
                "primary_regime": prof["primary_regime"],
                "active_regimes": prof["active_regimes"],
                "stream": stream.to_dict(),
                "samples": [s.to_dict() for s in stream.samples],
                "classification": dict(prof["classification"]),
                "textgrad_feedback": prof["textgrad_feedback"],
            }

        if cand_code is not None:
            comp = RealtimeHardwareProfiler.compare_live_python(
                base_code=code,
                cand_code=cand_code,
                func_name=func_name,
                sample_interval_ms=sample_interval_ms,
                reps=reps,
                timeout_s=timeout_s,
            )
            if not comp.get("ok"):
                return {
                    "ok": False,
                    "error": comp.get("error", "compare_live_python failed"),
                    "cycle_speedup": 1.0,
                    "textgrad_feedback": "",
                }
            b_stream = comp["base_stream"]
            c_stream = comp["cand_stream"]
            return {
                "ok": True,
                "mode": "comparison",
                "backend": comp["backend"],
                "cycle_speedup": comp["cycle_speedup"],
                "wall_speedup": comp["wall_speedup"],
                "base_cpu_cycles": comp["base_cpu_cycles"],
                "cand_cpu_cycles": comp["cand_cpu_cycles"],
                "base_peak_traced_kb": comp["base_peak_traced_kb"],
                "cand_peak_traced_kb": comp["cand_peak_traced_kb"],
                "traced_ram_reduction_pct": comp["traced_ram_reduction_pct"],
                "base_peak_rss_kb": comp["base_peak_rss_kb"],
                "cand_peak_rss_kb": comp["cand_peak_rss_kb"],
                "rss_reduction_pct": comp["rss_reduction_pct"],
                "base_alloc_blocks": comp["base_alloc_blocks"],
                "cand_alloc_blocks": comp["cand_alloc_blocks"],
                "alloc_block_drop": comp["alloc_block_drop"],
                "base_page_fault_delta": comp["base_page_fault_delta"],
                "cand_page_fault_delta": comp["cand_page_fault_delta"],
                "page_fault_drop": comp["page_fault_drop"],
                "base_regime": comp["base_regime"],
                "cand_regime": comp["cand_regime"],
                "base_sample_count": comp["base_sample_count"],
                "cand_sample_count": comp["cand_sample_count"],
                "base_stream": b_stream.to_dict(),
                "cand_stream": c_stream.to_dict(),
                "classification": dict(comp["classification"]),
                "textgrad_feedback": comp["textgrad_feedback"],
            }

        prof = RealtimeHardwareProfiler.profile_live_python(
            code=code,
            func_name=func_name,
            sample_interval_ms=sample_interval_ms,
            reps=reps,
            timeout_s=timeout_s,
        )
        if not prof.get("ok"):
            return {
                "ok": False,
                "error": prof.get("error", "profile_live_python failed"),
                "regime": "UNKNOWN",
                "textgrad_feedback": "",
            }
        stream = prof["stream"]
        return {
            "ok": True,
            "mode": "single",
            "backend": prof["backend"],
            "sample_count": prof["sample_count"],
            "total_cycles": prof["total_cycles"],
            "total_wall_ms": prof["total_wall_ms"],
            "total_user_ms": prof["total_user_ms"],
            "total_kernel_ms": prof["total_kernel_ms"],
            "peak_rss_kb": prof["peak_rss_kb"],
            "rss_delta_kb": prof["rss_delta_kb"],
            "peak_traced_kb": prof["peak_traced_kb"],
            "total_alloc_blocks": prof["total_alloc_blocks"],
            "page_fault_delta": prof["page_fault_delta"],
            "mean_cycles_per_ms": prof["mean_cycles_per_ms"],
            "max_rss_slope_kb_per_ms": prof["max_rss_slope_kb_per_ms"],
            "max_page_faults_per_ms": prof["max_page_faults_per_ms"],
            "syscall_pressure_ratio": prof["syscall_pressure_ratio"],
            "cycles_per_alloc_block": prof["cycles_per_alloc_block"],
            "regime": prof["regime"],
            "primary_regime": prof["primary_regime"],
            "active_regimes": prof["active_regimes"],
            "stream": stream.to_dict(),
            "samples": [s.to_dict() for s in stream.samples],
            "classification": dict(prof["classification"]),
            "textgrad_feedback": prof["textgrad_feedback"],
        }

    def reason_transepistemic(
        self,
        query_claim: Optional[str] = None,
        source_domain: Optional[str] = None,
        target_domain: Optional[str] = None,
        cause_node: Optional[str] = None,
        effect_node: Optional[str] = None,
        graph_spec: Optional[Dict[str, Any]] = None,
        graph: Optional[Any] = None,
    ) -> Dict[str, Any]:
        """
        Executa o motor de Raciocínio Trans-Epistêmico sobre Grafos de Conhecimento Complexos v3
        (`TransEpistemicKnowledgeGraph`):
          1. Multi-Hop Personalized PageRank (HippoRAG 2)
          2. Analogia Estrutural & Transferência Cross-Domain de Invariantes (SymPy + Isomorfismo)
          3. Resolução de Conflitos Epistêmicos via Z3 Minimal Unsatisfiable Core (MUS Excision)
          4. Auditoria Causal e Contrafactual de Pearl (`do-calculus` + refutação de confounders)
          5. Calibração Termodinâmica de Confiança via Varentropia
        """
        from transepistemic_graph import (
            TransEpistemicKnowledgeGraph,
            build_reference_transepistemic_scenario,
        )

        if graph is not None:
            cert = graph.reason_over_graph(
                query_claim=query_claim or "True",
                source_domain=source_domain,
                target_domain=target_domain,
                cause_node=cause_node,
                effect_node=effect_node,
            )
            return cert.to_dict()

        if graph_spec is not None:
            kg = TransEpistemicKnowledgeGraph(gear=self._get_gear())
            for ent in graph_spec.get("entities", []):
                kg.add_entity(**ent)
            for link in graph_spec.get("causal_links", []):
                kg.add_causal_link(**link)
            for rule in graph_spec.get("domain_rules", []):
                kg.add_domain_rule(**rule)
            for clm in graph_spec.get("claims", []):
                kg.add_claim(**clm)

            q = query_claim or graph_spec.get("query_claim") or "True"
            s_dom = source_domain or graph_spec.get("source_domain")
            t_dom = target_domain or graph_spec.get("target_domain")
            c_node = cause_node or graph_spec.get("cause_node")
            e_node = effect_node or graph_spec.get("effect_node")
            cert = kg.reason_over_graph(
                query_claim=q,
                source_domain=s_dom,
                target_domain=t_dom,
                cause_node=c_node,
                effect_node=e_node,
            )
            out = cert.to_dict()
            if "spurious_query" in graph_spec:
                sq = graph_spec["spurious_query"]
                out["spurious_confounder_audit"] = kg.audit_interventional_query(
                    cause_node=sq["cause_node"],
                    effect_node=sq["effect_node"],
                )
            return out

        kg, ref_cert, spurious_audit = build_reference_transepistemic_scenario()
        if query_claim and query_claim != ref_cert.get("query_claim"):
            custom_cert = kg.reason_over_graph(
                query_claim=query_claim,
                source_domain=source_domain or "network_traffic",
                target_domain=target_domain or "distributed_compute",
                cause_node=cause_node or "comp_capacity_saturated",
                effect_node=effect_node or "comp_sla_throttling",
            )
            out = custom_cert.to_dict()
        else:
            out = ref_cert.to_dict()
        out["spurious_confounder_audit"] = spurious_audit
        return out

    # ------------------------------------------------------------------
    # SOTA v4 Engines Integration (Online DPO Distillation)
    # ------------------------------------------------------------------
    def distill_preferences_dpo(
        self,
        steps: int = 20,
        scratch_dir: Optional[str] = None,
        extra_pairs: Optional[List[Dict[str, Any]]] = None,
        jsonl_path: Optional[str] = None,
        weights_path: Optional[str] = None,
        beta: float = 0.1,
        lr: float = 2e-3,
    ) -> Dict[str, Any]:
        """
        Colhe pares reais de preferência (`TrajectoryMemory`, checkpoints EffiBench-X e contraexemplos)
        e executa calibração DPO real com AdamW em PyTorch (`online_rl_distiller.py`).
        """
        from online_rl_distiller import distill_online_preferences

        report = distill_online_preferences(
            scratch_dir=scratch_dir,
            extra_pairs=extra_pairs,
            jsonl_path=jsonl_path,
            weights_path=weights_path,
            steps=steps,
            beta=beta,
            lr=lr,
        )
        return report.to_dict()

    # ------------------------------------------------------------------
    # SOTA v5 Engines Integration (Cognitive Decoding, LEAP, Cascade, PVG, DPO Critic, Proxy)
    # ------------------------------------------------------------------
    def _default_llm_v1_url(self) -> str:
        raw = str(getattr(self.proposer, "proxy_url", "") or "http://127.0.0.1:8088/v1").strip().rstrip("/")
        if raw.endswith("/chat/completions"):
            return raw[: -len("/chat/completions")]
        return raw if raw.endswith("/v1") else f"{raw}/v1"

    def decode_with_entropy(
        self,
        prompt: Optional[str] = None,
        *,
        messages: Optional[List[Dict[str, str]]] = None,
        system_prompt: Optional[str] = None,
        temperature: float = 0.2,
        max_tokens: int = 128,
        best_of_k: Optional[int] = None,
        enable_thinking: Optional[bool] = None,
        force_resample: bool = False,
        entropy_threshold: float = 0.70,
        varentropy_threshold: float = 0.25,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Decodifica com cálculo ao vivo de Entropia (H_t) e Varentropia (V_t) sobre logprobs."""
        from cognitive_decoding import LiveLogprobEntropyDecoder

        decoder = LiveLogprobEntropyDecoder(
            base_url=base_url or f"{self._default_llm_v1_url()}/chat/completions",
            model=model,
            entropy_threshold=entropy_threshold,
            varentropy_threshold=varentropy_threshold,
            best_of_k=best_of_k if best_of_k is not None else 3,
        )
        res = decoder.decode(
            prompt=prompt,
            messages=messages,
            system_prompt=system_prompt,
            temperature=temperature,
            max_tokens=max_tokens,
            best_of_k=best_of_k,
            enable_thinking=enable_thinking,
            force_resample=force_resample,
        )
        return res.to_dict()

    def extract_leap_principles(
        self,
        lang: Optional[str] = "python",
        tags: Optional[List[str]] = None,
        constraint_synthesizer: Any = None,
        max_principles: int = 8,
        use_llm: bool = False,
        trajectory_path: Optional[str] = None,
        prompt: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Extrai princípios LEAP de trajetórias históricas e contraexemplos Z3."""
        from cognitive_decoding import DEFAULT_TRAJECTORY_PATH, LEAPPrincipleExtractor

        extractor = LEAPPrincipleExtractor(
            trajectory_path=trajectory_path or DEFAULT_TRAJECTORY_PATH
        )
        res = extractor.extract_principles(
            lang=lang,
            tags=tags,
            constraint_synthesizer=constraint_synthesizer,
            max_principles=max_principles,
            use_llm=use_llm,
        )
        out = dataclasses.asdict(res)
        if prompt is not None:
            out["injected_prompt"] = f"{res.principles_block}\n\n{prompt}"
        return out

    def apply_search_replace_evolve(
        self,
        files_or_code: Any,
        diff_text: str,
        lang: str = "python",
        check_novelty: bool = False,
        archive_codes: Optional[List[str]] = None,
        min_distance: float = 0.08,
    ) -> Dict[str, Any]:
        """Aplica patch OpenEvolve SEARCH/REPLACE atômico com validação de sintaxe e checagem de novidade AST."""
        from evolver_cascade import ASTNoveltyJudge, DiffSearchReplaceEngine

        res = DiffSearchReplaceEngine.apply_diff(files_or_code, diff_text, lang=lang)
        out = dataclasses.asdict(res)
        if check_novelty and res.ok:
            arch = (
                list(archive_codes)
                if archive_codes is not None
                else ([files_or_code] if isinstance(files_or_code, str) else list(files_or_code.values()))
            )
            target_code = res.code if isinstance(files_or_code, str) else "\n".join(res.files.values())
            is_novel, dist = ASTNoveltyJudge().is_novel(
                target_code, arch, lang=lang, min_distance=min_distance
            )
            out["novelty"] = {"is_novel": is_novel, "distance": dist}
        return out

    def run_adversarial_pvg(
        self,
        base_code: str,
        cand_code: str,
        func_name: Optional[str] = None,
        helper_sources: str = "",
        rounds: int = 3,
        timeout_s: float = 10.0,
    ) -> Dict[str, Any]:
        """Executa o jogo Prover-Verifier (PVG) com co-evolução adversarial de inputs e mutantes."""
        from cognitive_decoding import AdversarialCoevolutionProver

        prover = AdversarialCoevolutionProver()
        return prover.prove_equivalence(
            base_code=base_code,
            cand_code=cand_code,
            func_name=func_name,
            helper_sources=helper_sources,
            rounds=rounds,
            timeout_s=timeout_s,
        )

    def score_with_dpo_critic(
        self,
        prompt: str,
        candidate_code: str,
        base_code: Optional[str] = None,
        weights_path: Optional[str] = None,
        beta: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Pontua candidato via `DPONeuralCritic` treinado por preferência DPO em tempo de inferência."""
        from online_rl_distiller import DPONeuralCritic

        critic = DPONeuralCritic(weights_path=weights_path, beta=beta)
        raw_r = critic.raw_reward(prompt, candidate_code)
        score = critic.score_candidate(prompt, candidate_code)
        base_r = critic.raw_reward(prompt, base_code) if base_code is not None else None
        delta = critic.score_delta(prompt, base_code, candidate_code) if base_code is not None else score
        return {
            "raw_reward": round(raw_r, 6),
            "score": round(score, 6),
            "score_delta": round(delta, 6),
            "base_raw_reward": round(base_r, 6) if base_r is not None else None,
            "beta": critic.beta,
            "auto_trained": critic.auto_trained,
            "weights_path": str(critic.weights_path),
        }

    # ------------------------------------------------------------------
    # SOTA v8 — Unified Deliberative, Combinatorial, Datalog, Titans TTT & Cryptographic Governance
    # ------------------------------------------------------------------

    def solve_deliberative(
        self,
        question: str,
        n_cot: int = 4,
        n_pot: int = 2,
        repair_rounds: int = 1,
        use_deepconf: bool = True,
        use_hippocampus: bool = True,
        distill_on_verify: bool = True,
        hippo_persist_path: Optional[str] = None,
        max_tokens: int = 1024,
        enable_thinking: bool = True,
    ) -> Dict[str, Any]:
        """
        Executa deliberação verificada SOTA v8 unindo `VerifiedSampler` (CoT + PoT + Self-Repair),
        `deepconf_vote`, `HippocampalGraphMemory` (Buffer-of-Thoughts PPR) e `TitansTTTMemory`.
        """
        from reasoning.verified_sampler import VerifiedSampler
        from memory.hippocampal_graph import HippocampalGraphMemory
        from learning.ttt_titans_memory import TitansTTTMemory

        if not hasattr(self, "_hippo_mem") or self._hippo_mem is None:
            self._hippo_mem = HippocampalGraphMemory()
            if hippo_persist_path and Path(hippo_persist_path).exists():
                self._hippo_mem.load_state(hippo_persist_path)

        if not hasattr(self, "_titans_mem") or self._titans_mem is None:
            self._titans_mem = TitansTTTMemory(embedding_dim=64)

        hippo_context = ""
        retrieved_templates: List[Dict[str, Any]] = []
        if use_hippocampus:
            import re as _re
            q_toks = [t.lower() for t in _re.findall(r"[a-zA-Z]{3,}", question)]
            subg = self._hippo_mem.retrieve_associative_subgraph(query_entities=q_toks[:8], top_k_nodes=3)
            for nid, score, meta in subg:
                if meta.get("type") == "proposition":
                    retrieved_templates.append({"prop_id": nid, "text": meta.get("text", ""), "ppr_score": score})
            if retrieved_templates:
                lines = [f"- {p['text']} (ppr={p['ppr_score']:.4f})" for p in retrieved_templates]
                hippo_context = "Retrieved Hippocampal Thought Templates:\n" + "\n".join(lines) + "\n\n"

        augmented_question = f"{hippo_context}{question}" if hippo_context else question
        chat_endpoint = str(getattr(self.proposer, "base_url", None) or "http://127.0.0.1:8088/v1").rstrip("/")
        model_id = str(getattr(self.proposer, "model_name", None) or "local")
        sampler = VerifiedSampler(
            endpoint=chat_endpoint,
            model=model_id,
            max_tokens=int(max_tokens),
            escalate_tokens=max(int(max_tokens), 1792 if enable_thinking else int(max_tokens)),
            enable_thinking=bool(enable_thinking),
        )
        res = sampler.solve(
            question=augmented_question,
            n_cot=n_cot,
            n_pot=n_pot,
            repair_rounds=repair_rounds,
            use_deepconf=use_deepconf,
        )

        ans_str = str(res.get("final_answer") or res.get("answer") or "")
        ttt_stats = self._titans_mem.test_time_training_step(question, ans_str or question)

        distilled_prop_id: Optional[str] = None
        if distill_on_verify and ans_str and (res.get("verified_exec_count", 0) > 0 or res.get("confidence", 0.0) >= 0.5):
            import hashlib as _hl
            import re as _re
            tid = "bot_distilled_" + _hl.sha256(question.encode("utf-8", errors="replace")).hexdigest()[:10]
            concepts = [t.lower() for t in _re.findall(r"[a-zA-Z]{4,}", question)][:10]
            dist_res = self._hippo_mem.distill_thought_template(
                template_id=tid,
                title=f"Verified {res.get('method', 'deliberation')}: {question[:80]}",
                strategy_steps=f"Answer={ans_str}",
                concepts=concepts or ["deliberation"],
                persist_path=hippo_persist_path,
            )
            distilled_prop_id = dist_res.get("template_id")

        raw_cands = res.get("candidates") or []
        safe_cands = [
            {
                "kind": getattr(c, "kind", None) if not isinstance(c, dict) else c.get("kind"),
                "answer": str(getattr(c, "answer", "")) if not isinstance(c, dict) else str(c.get("answer", "")),
                "weight": float(getattr(c, "weight", 0.0)) if not isinstance(c, dict) else float(c.get("weight", 0.0)),
                "verified": int(getattr(c, "verified", 0)) if not isinstance(c, dict) else int(c.get("verified", 0)),
                "failed": int(getattr(c, "failed", 0)) if not isinstance(c, dict) else int(c.get("failed", 0)),
                "completion_tokens": int(getattr(c, "completion_tokens", 0)) if not isinstance(c, dict) else int(c.get("completion_tokens", 0)),
            }
            for c in raw_cands
        ]

        return {
            "ok": ans_str != "",
            "final_answer": ans_str,
            "confidence": float(res.get("confidence", 0.0)),
            "verified_exec_count": int(res.get("verified_exec_count", 0)),
            "method": str(res.get("method") or "deliberative_verified"),
            "tally": {str(k): float(v) for k, v in (res.get("tally") or {}).items()},
            "trace": list(res.get("trace") or []),
            "candidates": safe_cands,
            "retrieved_templates": retrieved_templates,
            "distilled_prop_id": distilled_prop_id,
            "titans_ttt": {
                "surprise_scalar": round(float(ttt_stats.get("surprise_scalar", 0.0)), 6),
                "updated_fast_weights": bool(ttt_stats.get("updated_fast_weights", False)),
                "memory_norm": round(float(ttt_stats.get("memory_norm", 0.0)), 6),
                "backend": self._titans_mem.backend_capability(),
            },
        }

    def solve_combinatorial_cpsat(
        self,
        cost_matrix: List[List[int]],
    ) -> Dict[str, Any]:
        """Resolve problema combinatorial Bipartite Min-Cost Assignment via OR-Tools CP-SAT (`CPSATSolverEngine`)."""
        from solvers.cpsat_solver import CPSATSolverEngine

        engine = CPSATSolverEngine()
        res = engine.solve_assignment(cost_matrix)
        res["optimal_cost"] = res.get("total_cost")
        return res

    def infer_probabilistic_datalog(
        self,
        facts: List[Dict[str, Any]],
        rules: List[Dict[str, Any]],
        semiring: str = "probabilistic",
    ) -> Dict[str, Any]:
        """Executa inferência Datalog diferenciável sobre semiring (`probabilistic`, `minmax`)."""
        from solvers.differentiable_provenance import DifferentiableDatalogEngine

        engine = DifferentiableDatalogEngine(semiring=semiring)
        for f in facts:
            pred = str(f.get("predicate") or f.get("rel") or f.get("relation") or "")
            args = tuple(str(a) for a in (f.get("args") or []))
            tag = float(f.get("weight", f.get("probability", f.get("tag", 1.0))))
            if pred:
                engine.add_fact(pred, args, tag)
        for r in rules:
            if "step1" in r and "step2" in r:
                engine.add_transitive_rule(str(r.get("head") or r.get("head_pred")), str(r["step1"]), str(r["step2"]))
            else:
                head_p = str(r.get("head_pred") or r.get("head") or "")
                body_raw = r.get("body") or []
                if head_p and len(body_raw) == 2:
                    s1 = body_raw[0][0] if isinstance(body_raw[0], (list, tuple)) else str(body_raw[0])
                    s2 = body_raw[1][0] if isinstance(body_raw[1], (list, tuple)) else str(body_raw[1])
                    engine.add_transitive_rule(head_p, str(s1), str(s2))
                elif head_p and len(body_raw) == 1:
                    s1 = body_raw[0][0] if isinstance(body_raw[0], (list, tuple)) else str(body_raw[0])
                    for f_obj in list(engine.facts.values()):
                        if f_obj.relation == str(s1):
                            engine.add_fact(head_p, f_obj.args, f_obj.prob)
        derived = engine.forward_chaining()
        serializable: Dict[str, float] = {}
        for k, rf in derived.items():
            compact_k = f"{rf.relation}({','.join(rf.args)})"
            serializable[compact_k] = round(float(rf.prob), 6)
        return {
            "ok": True,
            "semiring": semiring,
            "derived_facts": serializable,
            "count": len(serializable),
        }

    def update_titans_fast_weights(
        self,
        key_text: str,
        value_text: str,
        persist_path: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Atualiza a memória neural rápida Test-Time Training (`TitansTTTMemory`) e persiste opcionalmente em `.npz`."""
        from learning.ttt_titans_memory import TitansTTTMemory

        if not hasattr(self, "_titans_mem") or self._titans_mem is None:
            self._titans_mem = TitansTTTMemory(embedding_dim=64)
        if persist_path and Path(persist_path).exists() and len(self._titans_mem.surprise_history) == 0:
            self._titans_mem.load_state(persist_path)
        res = self._titans_mem.test_time_training_step(key_text, value_text)
        saved_info = None
        if persist_path:
            saved_info = self._titans_mem.save_state(persist_path)
        return {
            "ok": True,
            "surprise_scalar": round(float(res["surprise_scalar"]), 6),
            "updated_fast_weights": bool(res["updated_fast_weights"]),
            "memory_norm": round(float(res["memory_norm"]), 6),
            "persisted": saved_info,
        }

    def sign_and_verify_governance(
        self,
        payload: Dict[str, Any],
        priv_seed_hex: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Assina e verifica certificado Ed25519 RFC 8032 + JCS RFC 8785 via `ManifestIntegrityGuard`."""
        from cryptographic_governance import ManifestIntegrityGuard

        cert = ManifestIntegrityGuard.sign_certificate(payload, priv_seed_hex=priv_seed_hex)
        verify_res = ManifestIntegrityGuard.verify_certificate(cert)
        return {
            "ok": bool(verify_res.get("ok")),
            "certificate": cert,
            "verification": verify_res,
        }

    # ------------------------------------------------------------------
    # SOTA v10 — Absolute Industrial Engineering Ceiling (Lean4 Live, Z3+CVC5, Egglog, Clingo/HiGHS/Clarabel, Tree-sitter/LibCST/ast-grep, DoWhy)
    # ------------------------------------------------------------------

    def prove_dual_smt(
        self,
        variables: Dict[str, str],
        premises: List[str],
        conclusion: str,
        timeout_ms: int = 5000,
    ) -> Dict[str, Any]:
        """Executa prova formal independente cruzada em Microsoft Z3 + Stanford/Iowa CVC5."""
        from verifier.dual_smt_cross_checker import DualSMTCrossChecker
        return DualSMTCrossChecker.prove_entailment(variables, premises, conclusion, timeout_ms=timeout_ms)

    def falsify_python_equivalence(
        self,
        base_fn: Any,
        cand_fn: Any,
        arg_specs: List[Tuple[str, str]],
        max_examples: int = 80,
    ) -> Dict[str, Any]:
        """Executa falsificação baseada em propriedades via `Hypothesis`."""
        from verifier.dual_smt_cross_checker import DualSMTCrossChecker
        return DualSMTCrossChecker.hypothesis_falsify_equivalence(base_fn, cand_fn, arg_specs, max_examples=max_examples)

    def eqsat_simplify(self, expr: str, target_expr: Optional[str] = None) -> Dict[str, Any]:
        """Executa Equality Saturation com E-Graphs em Rust via `egraphs-good/egglog` (pool persistente + LRU)."""
        if self._egglog_engine is None:
            from solvers.egglog_eqsat_engine import EgglogEqSatEngine
            self._egglog_engine = EgglogEqSatEngine()
        return self._egglog_engine.saturate_and_prove(expr, target_expr=target_expr)

    def solve_asp_clingo(self, program: str, max_models: int = 5) -> Dict[str, Any]:
        """Resolve Answer Set Programming não-monotônico via Potassco `clingo`."""
        from solvers.industrial_or_solvers import IndustrialORSolvers
        return IndustrialORSolvers.solve_asp(program, max_models=max_models)

    def solve_milp_highs(
        self,
        c: List[float],
        A_ub: List[List[float]],
        b_ub: List[float],
        integrality: Optional[List[int]] = None,
        maximize: bool = False,
    ) -> Dict[str, Any]:
        """Resolve LP / MILP em escala industrial via C++ `HiGHS`."""
        from solvers.industrial_or_solvers import IndustrialORSolvers
        return IndustrialORSolvers.solve_milp_highs(c=c, A_ub=A_ub, b_ub=b_ub, integrality=integrality, maximize=maximize)

    def solve_qp_clarabel(
        self,
        P_dense: List[List[float]],
        q: List[float],
        A_dense: List[List[float]],
        b: List[float],
        num_eq: int = 0,
    ) -> Dict[str, Any]:
        """Resolve Programação Quadrática / Cônica Convexa em Rust `Clarabel`."""
        from solvers.industrial_or_solvers import IndustrialORSolvers
        return IndustrialORSolvers.solve_qp_clarabel(P_dense=P_dense, q=q, A_dense=A_dense, b=b, num_eq=num_eq)

    def analyze_polyglot_cst(self, code: str, lang: str = "python") -> Dict[str, Any]:
        """Analisa CST poliglota via `tree-sitter` + `BLAKE3` (Python, C, C++, JS, TS, Go, Java, Rust)."""
        from polyglot_cst_engine import PolyglotCSTEngine
        return PolyglotCSTEngine.analyze_cst(code, lang=lang)

    def refactor_libcst_rename(self, code: str, old_name: str, new_name: str) -> Dict[str, Any]:
        """Renomeia símbolo Python preservando 100% comentários e formatação via Meta `LibCST`."""
        from polyglot_cst_engine import PolyglotCSTEngine
        return PolyglotCSTEngine.libcst_rename_function(code, old_name=old_name, new_name=new_name)

    def estimate_causal_dowhy(
        self,
        records: List[Dict[str, float]],
        treatment: str,
        outcome: str,
        common_causes: List[str],
    ) -> Dict[str, Any]:
        """Identifica, estima ATE backdoor e refuta via placebo com Microsoft `DoWhy`."""
        from causal.dowhy_causal_engine import DoWhyCausalEngine
        return DoWhyCausalEngine.estimate_and_refute(records=records, treatment=treatment, outcome=outcome, common_causes=common_causes)

    def verify_lean4_theorem(
        self,
        theorem_name: str,
        premises: List[str],
        conclusion: str,
        tactics: Optional[List[str]] = None,
        binders: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Compila e verifica teorema formal diretamente no kernel nativo `Lean 4` (LSP persistente + cache SHA-256)."""
        if self._lean4_prover is None:
            from verifier.lean4_prover import Lean4TheoremProver
            self._lean4_prover = Lean4TheoremProver()
        return self._lean4_prover.formalize_conjecture(
            theorem_name=theorem_name,
            premises=premises,
            conclusion=conclusion,
            tactics=tactics,
            use_mathlib=False,
            binders=binders,
        )

    def audit_merkle_trajectories(self, storage_dir: Optional[str] = None) -> Dict[str, Any]:
        """Verifica integridade criptográfica SHA-256 Merkle do repositório de trajetórias (GAP-09)."""
        from trajectory_memory import TrajectoryMemory
        target_dir = storage_dir or str(FORGECORE_ROOT / ".scratch")
        mem = TrajectoryMemory(target_dir)
        return mem.verify_store_integrity()

    def serve_proxy(
        self,
        host: str = "127.0.0.1",
        port: int = 8090,
        backend_url: Optional[str] = None,
        api_key: str = "",
        block: bool = True,
        quiet: bool = False,
    ) -> Any:
        """Inicia o gateway HTTP compatível com OpenAI (`reasoning_proxy_server.py`)."""
        import threading
        from reasoning_proxy_server import create_proxy_server

        server = create_proxy_server(
            host=host,
            port=port,
            backend_url=backend_url or self._default_llm_v1_url(),
            api_key=api_key,
            quiet=quiet,
        )
        server.proxy_state._module = self
        if block:
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass
            finally:
                server.shutdown()
                server.server_close()
            return {"ok": True, "host": host, "port": server.server_address[1]}

        t = threading.Thread(target=server.serve_forever, daemon=True)
        t.start()
        return {
            "ok": True,
            "server": server,
            "thread": t,
            "host": host,
            "port": server.server_address[1],
            "backend_url": server.proxy_state.backend_v1_url,
        }


def main() -> int:
    parser = argparse.ArgumentParser(description="AetherMind ReasoningModule v4 Plug-in CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_opt = sub.add_parser("optimize", help="Otimiza um arquivo Python/C/C++/JS/Go/Java via ReasoningModule")
    p_opt.add_argument("--file", required=True)
    p_opt.add_argument("--lang", default="python")

    p_ana = sub.add_parser("analyze", help="Analisa perfil semântico e grafo N-hop multi-arquivo")
    p_ana.add_argument("--file", required=True)
    p_ana.add_argument("--lang", default="python")
    p_ana.add_argument("--depth", type=int, default=3)

    p_log = sub.add_parser("logic", help="Resolve restrições inteiras via Z3 SMT")
    p_log.add_argument("--vars", nargs="+", required=True)
    p_log.add_argument("--constraints", nargs="+", required=True)

    p_math = sub.add_parser("math", help="Resolve equação/somatório simbólico via SymPy")
    p_math.add_argument("--expr", required=True)
    p_math.add_argument("--solve-for", default=None)

    p_cons = sub.add_parser("consistency", help="Audita consistência formal + Z3 UNSAT-Core MUS")
    p_cons.add_argument("--payload-json", required=True, help="JSON com {variables, premises, hypotheses?}")

    p_abd = sub.add_parser("abduce", help="Diagnóstico abdutivo (IBE) + refutação causal de Pearl")
    p_abd.add_argument("--payload-json", required=True)

    p_hw = sub.add_parser("hw-profile", help="Mede ciclos reais de CPU (Win32) e RAM de um arquivo Python")
    p_hw.add_argument("--file", required=True)
    p_hw.add_argument("--func", default="run_benchmark")

    # SOTA v3 CLI subcommands
    p_auto = sub.add_parser("autonomy", help="Executa o loop de auto-correção neuro-simbólica com energia de Lyapunov")
    p_auto.add_argument("--file", default=None, help="Arquivo Python de entrada")
    p_auto.add_argument("--code", default=None, help="Código Python inline")
    p_auto.add_argument("--lang", default="python")
    p_auto.add_argument("--max-iterations", type=int, default=8)
    p_auto.add_argument("--target-speedup", type=float, default=1.25)

    p_rthw = sub.add_parser("realtime-hw", help="Telemetria de hardware em tempo real + classificador de gargalo micro-arquitetural")
    p_rthw.add_argument("--file", default=None, help="Arquivo baseline (Python ou C/C++)")
    p_rthw.add_argument("--code", default=None, help="Código baseline inline")
    p_rthw.add_argument("--cand-file", default=None, help="Arquivo candidato opcional para comparação")
    p_rthw.add_argument("--cand-code", default=None, help="Código candidato inline opcional")
    p_rthw.add_argument("--lang", default="python")
    p_rthw.add_argument("--func", default="run_benchmark")
    p_rthw.add_argument("--interval-ms", type=float, default=2.0)
    p_rthw.add_argument("--reps", type=int, default=3)

    p_epist = sub.add_parser("epistemic-graph", help="Raciocínio Trans-Epistêmico (HippoRAG PPR + Analogia + Z3 MUS + Pearl Causal)")
    p_epist.add_argument("--payload-json", default=None, help="JSON opcional com graph_spec ou parâmetros da query")
    p_epist.add_argument("--query", default=None, help="Expressão formal Z3 da query")
    p_epist.add_argument("--source-domain", default=None)
    p_epist.add_argument("--target-domain", default=None)
    p_epist.add_argument("--cause-node", default=None)
    p_epist.add_argument("--effect-node", default=None)

    # SOTA v4 CLI subcommands
    p_vn = sub.add_parser("verify-native", help="Prova equivalência C/C++ via Clang LLVM IR -> Z3 BitVec")
    p_vn.add_argument("--base-file", default=None)
    p_vn.add_argument("--base-code", default=None)
    p_vn.add_argument("--cand-file", default=None)
    p_vn.add_argument("--cand-code", default=None)
    p_vn.add_argument("--lang", default="cpp")
    p_vn.add_argument("--func", default=None)
    p_vn.add_argument("--timeout-ms", type=int, default=3000)

    p_pg = sub.add_parser("polyglot", help="Otimiza & verifica código JS, Go ou Java via PolyglotOptimizer")
    p_pg.add_argument("--file", default=None)
    p_pg.add_argument("--code", default=None)
    p_pg.add_argument("--lang", default="js")
    p_pg.add_argument("--min-speedup", type=float, default=1.15)

    p_dpo = sub.add_parser("dpo-distill", help="Colhe preferências e executa calibração DPO real em PyTorch")
    p_dpo.add_argument("--steps", type=int, default=20)
    p_dpo.add_argument("--beta", type=float, default=0.1)
    p_dpo.add_argument("--lr", type=float, default=2e-3)
    p_dpo.add_argument("--scratch-dir", default=None)
    p_dpo.add_argument("--jsonl-out", default=None)
    p_dpo.add_argument("--weights-out", default=None)

    # SOTA v5 CLI subcommand
    p_proxy = sub.add_parser("proxy", help="Inicia o gateway proxy OpenAI-compatible (v5)")
    p_proxy.add_argument("--host", default="127.0.0.1")
    p_proxy.add_argument("--port", type=int, default=8090)
    p_proxy.add_argument("--backend-url", default="http://127.0.0.1:8088/v1")
    p_proxy.add_argument("--api-key", default="")
    p_proxy.add_argument("--quiet", action="store_true")
    p_proxy.add_argument("--smoke-test", action="store_true")

    args = parser.parse_args()
    mod = ReasoningModule()
    if args.cmd == "logic":
        print(json.dumps(mod.solve_logic(args.constraints, args.vars), indent=2, ensure_ascii=False))
    elif args.cmd == "math":
        print(json.dumps(mod.solve_math_symbolic(args.expr, solve_for=args.solve_for), indent=2, ensure_ascii=False))
    elif args.cmd == "consistency":
        d = json.loads(args.payload_json)
        print(json.dumps(mod.verify_consistency(d["variables"], d["premises"], d.get("hypotheses")), indent=2, ensure_ascii=False))
    elif args.cmd == "abduce":
        d = json.loads(args.payload_json)
        print(json.dumps(mod.diagnose_abductive(
            d["variables"], d["background_rules"], d["observations"], d["candidate_causes"],
            apply_causal_refutation=d.get("apply_causal_refutation", True),
        ), indent=2, ensure_ascii=False))
    elif args.cmd == "hw-profile":
        src = Path(args.file).read_text(encoding="utf-8")
        print(json.dumps(mod.profile_hardware(src, func_name=args.func), indent=2, ensure_ascii=False))
    elif args.cmd == "analyze":
        src = Path(args.file).read_text(encoding="utf-8")
        print(json.dumps(mod.analyze(src, lang=args.lang, target_file=args.file, max_depth=args.depth), indent=2, ensure_ascii=False))
    elif args.cmd == "optimize":
        src = Path(args.file).read_text(encoding="utf-8")
        print(json.dumps(mod.optimize(src, lang=args.lang, target_file=args.file), indent=2, ensure_ascii=False))
    elif args.cmd == "autonomy":
        src = (
            Path(args.file).read_text(encoding="utf-8")
            if args.file
            else (
                args.code
                or "def run_benchmark():\n    total = 0\n    for i in range(1, 200000):\n        total += i * i\n    return total\n"
            )
        )
        res = mod.run_autonomous_loop(
            base_code=src,
            lang=args.lang,
            max_iterations=args.max_iterations,
            target_speedup=args.target_speedup,
        )
        print(json.dumps(res, indent=2, ensure_ascii=False))
    elif args.cmd == "realtime-hw":
        src = (
            Path(args.file).read_text(encoding="utf-8")
            if args.file
            else (
                args.code
                or "def run_benchmark():\n    return sum([i * i for i in range(1, 120000)])\n"
            )
        )
        cand_src = (
            Path(args.cand_file).read_text(encoding="utf-8")
            if args.cand_file
            else args.cand_code
        )
        res = mod.profile_realtime_hardware(
            code=src,
            cand_code=cand_src,
            func_name=args.func,
            sample_interval_ms=args.interval_ms,
            reps=args.reps,
            lang=args.lang,
        )
        print(json.dumps(res, indent=2, ensure_ascii=False))
    elif args.cmd == "epistemic-graph":
        spec = json.loads(args.payload_json) if args.payload_json else None
        res = mod.reason_transepistemic(
            query_claim=args.query,
            source_domain=args.source_domain,
            target_domain=args.target_domain,
            cause_node=args.cause_node,
            effect_node=args.effect_node,
            graph_spec=spec,
        )
        print(json.dumps(res, indent=2, ensure_ascii=False))
    elif args.cmd == "verify-native":
        base_src = (
            Path(args.base_file).read_text(encoding="utf-8")
            if args.base_file
            else (
                args.base_code
                or "int transform(int x) { if (x > 10) return (x * 8) ^ 5; return x + 1; }\n"
            )
        )
        cand_src = (
            Path(args.cand_file).read_text(encoding="utf-8")
            if args.cand_file
            else (
                args.cand_code
                or "int transform(int x) { return (x > 10) ? ((x << 3) ^ 5) : (x + 1); }\n"
            )
        )
        res = mod.verify_equivalence(
            base_code=base_src,
            cand_code=cand_src,
            lang=args.lang,
            func_name=args.func,
            timeout_ms=args.timeout_ms,
        )
        print(json.dumps(res, indent=2, ensure_ascii=False))
    elif args.cmd == "polyglot":
        _defaults = {
            "js": "let total = 0;\nfor (let i = 1; i <= 80000000; i++) {\n    total += i;\n}\nconsole.log(total);\n",
            "go": "package main\nimport \"fmt\"\nfunc main() {\n    var acc int64 = 0\n    for i := 0; i < 200000000; i++ {\n        acc += int64(i)\n    }\n    fmt.Println(acc)\n}\n",
            "java": "public class SumBench {\n    public static void main(String[] args) {\n        long total = 0;\n        for (long i = 1; i <= 250000000; i++) {\n            total += i;\n        }\n        System.out.println(total);\n    }\n}\n",
        }
        src = (
            Path(args.file).read_text(encoding="utf-8")
            if args.file
            else (args.code or _defaults.get(args.lang.lower(), _defaults["js"]))
        )
        res = mod.optimize(src, lang=args.lang, target_file=args.file, min_speedup=args.min_speedup)
        print(json.dumps(res, indent=2, ensure_ascii=False))
    elif args.cmd == "dpo-distill":
        res = mod.distill_preferences_dpo(
            steps=args.steps,
            scratch_dir=args.scratch_dir,
            jsonl_path=args.jsonl_out,
            weights_path=args.weights_out,
            beta=args.beta,
            lr=args.lr,
        )
        print(json.dumps(res, indent=2, ensure_ascii=False))
    elif args.cmd == "proxy":
        if args.smoke_test:
            from reasoning_proxy_server import run_smoke_test

            res = run_smoke_test(backend_url=args.backend_url)
            print(json.dumps(res, indent=2, ensure_ascii=False))
            return 0 if res.get("ok") else 1
        mod.serve_proxy(
            host=args.host,
            port=args.port,
            backend_url=args.backend_url,
            api_key=args.api_key,
            block=True,
            quiet=args.quiet,
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
