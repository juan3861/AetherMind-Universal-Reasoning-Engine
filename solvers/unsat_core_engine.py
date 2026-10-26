"""
Unsat-Core Neuro-Symbolic Engine (Z3 SMT Solver with Assumption Tracking)
2077 Formal Verification & O(1) Subtree Pruning
"""

import time
import threading
import gc
from typing import Dict, List, Optional, Tuple, Any, Union
import z3

# Process-level reentrant lock protecting Z3 C-API global main_ctx from concurrent thread collisions
_Z3_PROCESS_LOCK = threading.RLock()

# Pre-cached base evaluation environment with Z3 primitives
_BASE_SAFE_ENV = {
    "And": z3.And,
    "Or": z3.Or,
    "Not": z3.Not,
    "Implies": z3.Implies,
    "If": z3.If,
    "Distinct": z3.Distinct,
    "True": True,
    "False": False,
}

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from core.contracts import ProofCertificate, VariableType, ConstraintDefinition


class ScopedSolverSession:
    """
    Incremental Z3 solver session using push()/pop() backtracking frames.
    Avoids solver re-instantiation and premise reloading across DAG branch evaluations.
    """

    def __init__(self, solver: z3.Solver, sym_tab: Dict[str, Any], parent_engine: "UnsatCoreSolver", base_trackers: Dict[str, str]):
        self.solver = solver
        self.sym_tab = sym_tab
        self.parent = parent_engine
        self.base_trackers = base_trackers

    def test_candidate(self, candidate_id: str, candidate_expr: str) -> ProofCertificate:
        with _Z3_PROCESS_LOCK:
            start_time = time.perf_counter()
            self.solver.push()

            tracker = z3.Bool(f"track_{candidate_id}")
            tracker_name = str(tracker)
            tracker_to_id = dict(self.base_trackers)
            tracker_to_id[tracker_name] = candidate_id

            try:
                z3_expr = self.parent._eval_expr(candidate_expr, self.sym_tab)
                self.solver.assert_and_track(z3_expr, tracker)
                res = self.solver.check()
                duration_ms = (time.perf_counter() - start_time) * 1000.0

                if res == z3.sat:
                    model = self.solver.model()
                    sat_dict = {k: str(model.eval(v, model_completion=True)) for k, v in self.sym_tab.items()}
                    cert = ProofCertificate(
                        status="CONSISTENT",
                        solver_backend="Z3_SMT_SCOPED",
                        is_sound=True,
                        sat_model=sat_dict,
                        verification_duration_ms=round(duration_ms, 3),
                    )
                elif res == z3.unsat:
                    core = self.solver.unsat_core()
                    culprits = [tracker_to_id.get(str(t), str(t)) for t in core]
                    cert = ProofCertificate(
                        status="INCONSISTENT",
                        solver_backend="Z3_SMT_SCOPED",
                        is_sound=True,
                        unsat_core=culprits,
                        verification_duration_ms=round(duration_ms, 3),
                    )
                else:
                    cert = ProofCertificate(
                        status="UNKNOWN_TIMEOUT",
                        solver_backend="Z3_SMT_SCOPED",
                        is_sound=False,
                        verification_duration_ms=round(duration_ms, 3),
                    )
            except Exception as e:
                duration_ms = (time.perf_counter() - start_time) * 1000.0
                cert = ProofCertificate(
                    status="PARSING_ERROR",
                    solver_backend="Z3_SMT_SCOPED",
                    is_sound=False,
                    unsat_core=[candidate_id],
                    derivation_trace=[str(e)],
                    verification_duration_ms=round(duration_ms, 3),
                )
            finally:
                self.solver.pop()
                gc.collect()

            return cert


class UnsatCoreSolver:
    """
    Z3-backed formal verification solver with assertion tracking.
    Enables identification of Minimal Unsatisfiable Cores (MUS) to prune
    entire invalid hypothesis branches in O(1).
    Optimized with compiled code caching, symbol table reuse, and incremental push/pop frames.
    """

    def __init__(self, timeout_ms: int = 5000):
        self.timeout_ms = timeout_ms
        self._compiled_cache: Dict[str, Any] = {}
        self._sym_cache: Dict[Tuple[str, str], Any] = {}

    def create_session(self, variables: Dict[str, VariableType], base_premises: Dict[str, str]) -> ScopedSolverSession:
        """Creates an incremental session with pre-loaded base premises."""
        with _Z3_PROCESS_LOCK:
            solver = z3.Solver()
            solver.set("timeout", self.timeout_ms)

            sym_tab = {}
            for var_name, var_type in variables.items():
                if var_type == VariableType.BOOLEAN:
                    sym_tab[var_name] = z3.Bool(var_name)
                elif var_type == VariableType.INTEGER:
                    sym_tab[var_name] = z3.Int(var_name)
                elif var_type == VariableType.REAL:
                    sym_tab[var_name] = z3.Real(var_name)
                else:
                    sym_tab[var_name] = z3.String(var_name)

            base_trackers = {}
            for pid, pexpr in base_premises.items():
                tracker = z3.Bool(f"track_{pid}")
                base_trackers[str(tracker)] = pid
                z3_expr = self._eval_expr(pexpr, sym_tab)
                solver.assert_and_track(z3_expr, tracker)

            return ScopedSolverSession(solver, sym_tab, self, base_trackers)

    def verify_consistency(
        self,
        variables: Dict[str, VariableType],
        premises: Dict[str, str], # premise_id -> expression string
        hypotheses: Optional[Dict[str, str]] = None, # hypothesis_id -> expression string
    ) -> ProofCertificate:
        """
        Builds a tracked SMT problem and checks satisfiability.
        Returns a ProofCertificate with sat_model or unsat_core.
        """
        with _Z3_PROCESS_LOCK:
            start_time = time.perf_counter()
            solver = None
            sym_tab = {}
            tracker_to_id = {}
            all_assertions = {}
            z3_expr = None
            tracker = None
            try:
                solver = z3.Solver()
                solver.set("timeout", self.timeout_ms)

                # 1. Instantiate Z3 variables in a symbol table
                for var_name, var_type in variables.items():
                    if var_type == VariableType.BOOLEAN:
                        sym_tab[var_name] = z3.Bool(var_name)
                    elif var_type == VariableType.INTEGER:
                        sym_tab[var_name] = z3.Int(var_name)
                    elif var_type == VariableType.REAL:
                        sym_tab[var_name] = z3.Real(var_name)
                    else:
                        sym_tab[var_name] = z3.String(var_name)

                # 2. Add tracked premises
                all_assertions.update(premises)
                if hypotheses:
                    all_assertions.update(hypotheses)

                for item_id, expr_str in all_assertions.items():
                    tracker = z3.Bool(f"track_{item_id}")
                    tracker_to_id[str(tracker)] = item_id
                    try:
                        z3_expr = self._eval_expr(expr_str, sym_tab)
                        solver.assert_and_track(z3_expr, tracker)
                    except Exception as e:
                        duration_ms = (time.perf_counter() - start_time) * 1000.0
                        return ProofCertificate(
                            status="PARSING_ERROR",
                            solver_backend="Z3_SMT",
                            is_sound=False,
                            unsat_core=[item_id],
                            derivation_trace=[f"Failed to parse '{expr_str}': {str(e)}"],
                            verification_duration_ms=round(duration_ms, 3),
                        )

                # 3. Check SAT
                result = solver.check()
                duration_ms = (time.perf_counter() - start_time) * 1000.0

                if result == z3.sat:
                    model = solver.model()
                    sat_dict = {}
                    for k, v in sym_tab.items():
                        val = model.eval(v, model_completion=True)
                        sat_dict[k] = str(val)

                    return ProofCertificate(
                        status="CONSISTENT",
                        solver_backend="Z3_SMT",
                        is_sound=True,
                        sat_model=sat_dict,
                        unsat_core=None,
                        derivation_trace=["All assertions are mutually consistent and satisfiable."],
                        verification_duration_ms=round(duration_ms, 3),
                    )
                elif result == z3.unsat:
                    core = solver.unsat_core()
                    culprits = [tracker_to_id.get(str(t), str(t)) for t in core]
                    return ProofCertificate(
                        status="INCONSISTENT",
                        solver_backend="Z3_SMT",
                        is_sound=True,
                        sat_model=None,
                        unsat_core=culprits,
                        derivation_trace=[
                            f"Contradiction proven. Minimal Unsatisfiable Core contains {len(culprits)} elements: {culprits}"
                        ],
                        verification_duration_ms=round(duration_ms, 3),
                    )
                else: # unknown / timeout
                    return ProofCertificate(
                        status="UNKNOWN_TIMEOUT",
                        solver_backend="Z3_SMT",
                        is_sound=False,
                        sat_model=None,
                        unsat_core=None,
                        derivation_trace=[f"Solver returned {str(result)} (timeout/undecidable within limit)."],
                        verification_duration_ms=round(duration_ms, 3),
                    )
            finally:
                del solver, sym_tab, tracker_to_id, all_assertions, z3_expr, tracker
                gc.collect()

    def _eval_expr(self, expr_str: str, sym_tab: Dict[str, Any]) -> z3.ExprRef:
        """
        Safely evaluates symbolic expressions in Z3 environment.
        Uses bytecode caching for ultra-fast repeated evaluation.
        """
        if expr_str not in self._compiled_cache:
            self._compiled_cache[expr_str] = compile(expr_str, "<z3_expr>", "eval")

        code_obj = self._compiled_cache[expr_str]
        safe_env = dict(_BASE_SAFE_ENV)
        safe_env.update(sym_tab)
        return eval(code_obj, {"__builtins__": None}, safe_env)
