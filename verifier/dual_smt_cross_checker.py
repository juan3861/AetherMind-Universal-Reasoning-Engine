"""
AetherMind SOTA v10 — Dual Independent SMT Cross-Verifier (Z3 + CVC5) & Hypothesis Property Falsifier
====================================================================================================
Combines:
  1. Microsoft Z3 (`z3-solver`)
  2. Stanford/Iowa CVC5 (`cvc5 1.4.2`)
  3. Property-Based Falsification (`hypothesis`)
Agreement across two independent SMT kernels (Z3 == CVC5) eliminates single-solver soundness blind spots.
"""
from __future__ import annotations

import ast
from collections import OrderedDict
import concurrent.futures
import hashlib
import json
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

import cvc5
from cvc5 import Kind
import z3

try:
    from hypothesis import given, settings, strategies as st
    HAS_HYPOTHESIS = True
except Exception:
    HAS_HYPOTHESIS = False


def _ast_to_cvc5(node: ast.AST, slv: cvc5.Solver, env: Dict[str, Any]) -> Any:
    int_sort = slv.getIntegerSort()
    bool_sort = slv.getBooleanSort()
    if isinstance(node, ast.Name):
        if node.id == "True":
            return slv.mkTrue()
        if node.id == "False":
            return slv.mkFalse()
        if node.id not in env:
            raise ValueError(f"Unknown symbol: {node.id}")
        return env[node.id]
    if isinstance(node, ast.Constant):
        if isinstance(node.value, bool):
            return slv.mkTrue() if node.value else slv.mkFalse()
        if isinstance(node.value, int):
            return slv.mkInteger(int(node.value))
        raise ValueError(f"Unsupported constant type: {type(node.value).__name__}")
    if isinstance(node, ast.UnaryOp):
        v = _ast_to_cvc5(node.operand, slv, env)
        if isinstance(node.op, ast.USub):
            return slv.mkTerm(Kind.NEG, v)
        if isinstance(node.op, ast.UAdd):
            return v
        if isinstance(node.op, (ast.Not, ast.Invert)):
            return slv.mkTerm(Kind.NOT, v)
    if isinstance(node, ast.BinOp):
        l = _ast_to_cvc5(node.left, slv, env)
        r = _ast_to_cvc5(node.right, slv, env)
        if isinstance(node.op, ast.Add):
            return slv.mkTerm(Kind.ADD, l, r)
        if isinstance(node.op, ast.Sub):
            return slv.mkTerm(Kind.SUB, l, r)
        if isinstance(node.op, ast.Mult):
            return slv.mkTerm(Kind.MULT, l, r)
        if isinstance(node.op, ast.FloorDiv):
            return slv.mkTerm(Kind.INTS_DIVISION, l, r)
        if isinstance(node.op, ast.Mod):
            return slv.mkTerm(Kind.INTS_MODULUS, l, r)
    if isinstance(node, ast.BoolOp):
        vals = [_ast_to_cvc5(v, slv, env) for v in node.values]
        if isinstance(node.op, ast.And):
            return slv.mkTerm(Kind.AND, *vals)
        if isinstance(node.op, ast.Or):
            return slv.mkTerm(Kind.OR, *vals)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        fn = node.func.id
        args = [_ast_to_cvc5(a, slv, env) for a in node.args]
        if fn == "And":
            return slv.mkTerm(Kind.AND, *args)
        if fn == "Or":
            return slv.mkTerm(Kind.OR, *args)
        if fn == "Not" and len(args) == 1:
            return slv.mkTerm(Kind.NOT, args[0])
        if fn == "Implies" and len(args) == 2:
            return slv.mkTerm(Kind.IMPLIES, args[0], args[1])
    if isinstance(node, ast.Compare):
        terms = []
        left = _ast_to_cvc5(node.left, slv, env)
        for op, rnode in zip(node.ops, node.comparators):
            right = _ast_to_cvc5(rnode, slv, env)
            if isinstance(op, ast.Eq):
                terms.append(slv.mkTerm(Kind.EQUAL, left, right))
            elif isinstance(op, ast.NotEq):
                terms.append(slv.mkTerm(Kind.NOT, slv.mkTerm(Kind.EQUAL, left, right)))
            elif isinstance(op, ast.Lt):
                terms.append(slv.mkTerm(Kind.LT, left, right))
            elif isinstance(op, ast.LtE):
                terms.append(slv.mkTerm(Kind.LEQ, left, right))
            elif isinstance(op, ast.Gt):
                terms.append(slv.mkTerm(Kind.GT, left, right))
            elif isinstance(op, ast.GtE):
                terms.append(slv.mkTerm(Kind.GEQ, left, right))
            else:
                raise ValueError(f"Unsupported compare op: {type(op).__name__}")
            left = right
        return terms[0] if len(terms) == 1 else slv.mkTerm(Kind.AND, *terms)
    raise ValueError(f"Unsupported AST expression for CVC5: {ast.dump(node)}")


def _ast_to_z3(node: ast.AST, env: Dict[str, Any], ctx: z3.Context) -> Any:
    if isinstance(node, ast.Name):
        if node.id == "True":
            return z3.BoolVal(True, ctx=ctx)
        if node.id == "False":
            return z3.BoolVal(False, ctx=ctx)
        if node.id not in env:
            raise ValueError(f"Unknown symbol: {node.id}")
        return env[node.id]
    if isinstance(node, ast.Constant):
        if isinstance(node.value, bool):
            return z3.BoolVal(node.value, ctx=ctx)
        if isinstance(node.value, int):
            return z3.IntVal(int(node.value), ctx=ctx)
        raise ValueError(f"Unsupported constant: {node.value!r}")
    if isinstance(node, ast.UnaryOp):
        v = _ast_to_z3(node.operand, env, ctx)
        if isinstance(node.op, ast.USub):
            return -v
        if isinstance(node.op, ast.UAdd):
            return v
        if isinstance(node.op, (ast.Not, ast.Invert)):
            return z3.Not(v, ctx)
    if isinstance(node, ast.BinOp):
        l = _ast_to_z3(node.left, env, ctx)
        r = _ast_to_z3(node.right, env, ctx)
        if isinstance(node.op, ast.Add):
            return l + r
        if isinstance(node.op, ast.Sub):
            return l - r
        if isinstance(node.op, ast.Mult):
            return l * r
        if isinstance(node.op, ast.FloorDiv):
            return l / r
        if isinstance(node.op, ast.Mod):
            return l % r
    if isinstance(node, ast.BoolOp):
        vals = [_ast_to_z3(v, env, ctx) for v in node.values]
        return z3.And(*vals, ctx) if isinstance(node.op, ast.And) else z3.Or(*vals, ctx)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        fn = node.func.id
        args = [_ast_to_z3(a, env, ctx) for a in node.args]
        if fn == "And":
            return z3.And(*args, ctx)
        if fn == "Or":
            return z3.Or(*args, ctx)
        if fn == "Not" and len(args) == 1:
            return z3.Not(args[0], ctx)
        if fn == "Implies" and len(args) == 2:
            return z3.Implies(args[0], args[1], ctx)
    if isinstance(node, ast.Compare):
        terms = []
        left = _ast_to_z3(node.left, env, ctx)
        for op, rnode in zip(node.ops, node.comparators):
            right = _ast_to_z3(rnode, env, ctx)
            if isinstance(op, ast.Eq):
                terms.append(left == right)
            elif isinstance(op, ast.NotEq):
                terms.append(left != right)
            elif isinstance(op, ast.Lt):
                terms.append(left < right)
            elif isinstance(op, ast.LtE):
                terms.append(left <= right)
            elif isinstance(op, ast.Gt):
                terms.append(left > right)
            elif isinstance(op, ast.GtE):
                terms.append(left >= right)
            else:
                raise ValueError(f"Unsupported compare op: {type(op).__name__}")
            left = right
        return terms[0] if len(terms) == 1 else z3.And(*terms, ctx)
    raise ValueError(f"Unsupported AST expression for Z3: {ast.dump(node)}")


_CACHE_LOCK = threading.Lock()
_PROOF_CACHE: "OrderedDict[str, Dict[str, Any]]" = OrderedDict()
_PROOF_CACHE_MAX = 2048
_SOLVER_POOL = concurrent.futures.ThreadPoolExecutor(max_workers=4, thread_name_prefix="dual_smt")


class DualSMTCrossChecker:
    """Executes independent formal proofs across Microsoft Z3 and Stanford/Iowa CVC5."""

    @staticmethod
    def _solve_z3_isolated(
        variables: Dict[str, str],
        prem_asts: List[ast.AST],
        conc_ast: ast.AST,
        timeout_ms: int,
    ) -> Tuple[str, Optional[Dict[str, Any]]]:
        ctx = z3.Context()
        zs = z3.Solver(ctx=ctx)
        zs.set("timeout", int(timeout_ms))
        z3_env: Dict[str, Any] = {}
        for vname, vty in variables.items():
            tl = vty.strip().lower()
            if tl == "bool":
                z3_env[vname] = z3.Bool(vname, ctx=ctx)
            else:
                sym = z3.Int(vname, ctx=ctx)
                z3_env[vname] = sym
                if tl in ("nat", "uint"):
                    zs.add(sym >= 0)
        for p_ast in prem_asts:
            zs.add(_ast_to_z3(p_ast, z3_env, ctx))
        zs.add(z3.Not(_ast_to_z3(conc_ast, z3_env, ctx), ctx))
        z_chk = zs.check()
        if z_chk == z3.unsat:
            return "PROVED", None
        if z_chk == z3.sat:
            zm = zs.model()
            return "COUNTEREXAMPLE", {k: str(zm.eval(sym, model_completion=True)) for k, sym in z3_env.items()}
        return "INCONCLUSIVE", None

    @staticmethod
    def _solve_cvc5_isolated(
        variables: Dict[str, str],
        prem_asts: List[ast.AST],
        conc_ast: ast.AST,
        timeout_ms: int,
        logic: str = "QF_LIA",
    ) -> Tuple[str, Optional[Dict[str, Any]]]:
        slv = cvc5.Solver()
        slv.setLogic(logic)
        slv.setOption("produce-models", "true")
        slv.setOption("tlimit-per", str(int(timeout_ms)))
        c_env: Dict[str, Any] = {}
        for vname, vty in variables.items():
            tl = vty.strip().lower()
            if tl == "bool":
                c_env[vname] = slv.mkConst(slv.getBooleanSort(), vname)
            else:
                sym = slv.mkConst(slv.getIntegerSort(), vname)
                c_env[vname] = sym
                if tl in ("nat", "uint"):
                    slv.assertFormula(slv.mkTerm(Kind.GEQ, sym, slv.mkInteger(0)))
        for p_ast in prem_asts:
            slv.assertFormula(_ast_to_cvc5(p_ast, slv, c_env))
        conc_term = _ast_to_cvc5(conc_ast, slv, c_env)
        slv.assertFormula(slv.mkTerm(Kind.NOT, conc_term))
        c_res = slv.checkSat()
        if c_res.isUnsat():
            return "PROVED", None
        if c_res.isSat():
            return "COUNTEREXAMPLE", {k: str(slv.getValue(sym)) for k, sym in c_env.items()}
        return "INCONCLUSIVE", None

    @staticmethod
    def prove_entailment(
        variables: Dict[str, str],
        premises: List[str],
        conclusion: str,
        timeout_ms: int = 5000,
    ) -> Dict[str, Any]:
        t0 = time.perf_counter_ns()
        cache_key = hashlib.sha256(
            json.dumps({"v": variables, "p": premises, "c": conclusion}, sort_keys=True).encode("utf-8")
        ).hexdigest()
        with _CACHE_LOCK:
            cached = _PROOF_CACHE.get(cache_key)
            if cached is not None:
                _PROOF_CACHE.move_to_end(cache_key)
                out = dict(cached)
                out["cache_hit"] = True
                out["elapsed_ms"] = round((time.perf_counter_ns() - t0) / 1e6, 3)
                return out

        prem_asts = [ast.parse(p, mode="eval").body for p in premises]
        conc_ast = ast.parse(conclusion, mode="eval").body

        fut_cvc = _SOLVER_POOL.submit(
            DualSMTCrossChecker._solve_cvc5_isolated, variables, prem_asts, conc_ast, timeout_ms, "QF_NIA"
        )
        z3_status, z3_cex = DualSMTCrossChecker._solve_z3_isolated(variables, prem_asts, conc_ast, timeout_ms)
        cvc5_status, cvc5_cex = fut_cvc.result()

        agreed = (z3_status == cvc5_status) and z3_status in ("PROVED", "COUNTEREXAMPLE")
        elapsed_ms = (time.perf_counter_ns() - t0) / 1e6
        res = {
            "ok": agreed,
            "consensus": f"{z3_status}_DUAL_SMT" if agreed else "SOLVER_DISAGREEMENT",
            "z3_status": z3_status,
            "cvc5_status": cvc5_status,
            "z3_counterexample": z3_cex,
            "cvc5_counterexample": cvc5_cex,
            "cache_hit": False,
            "elapsed_ms": round(elapsed_ms, 3),
        }
        with _CACHE_LOCK:
            _PROOF_CACHE[cache_key] = dict(res)
            if len(_PROOF_CACHE) > _PROOF_CACHE_MAX:
                _PROOF_CACHE.popitem(last=False)
        return res

    @staticmethod
    def hypothesis_falsify_equivalence(
        base_fn: Callable[..., Any],
        cand_fn: Callable[..., Any],
        arg_specs: List[Tuple[str, str]],
        max_examples: int = 80,
    ) -> Dict[str, Any]:
        """Runs coverage/shrinking Hypothesis property tests to falsify subtle Python bugs."""
        if not HAS_HYPOTHESIS:
            return {"ok": False, "error": "hypothesis_not_installed"}

        strats = []
        for _, ty in arg_specs:
            tl = ty.strip().lower()
            if tl == "bool":
                strats.append(st.booleans())
            elif tl in ("nat", "uint"):
                strats.append(st.integers(min_value=0, max_value=10000))
            elif tl == "float":
                strats.append(st.floats(min_value=-1e4, max_value=1e4, allow_nan=False, allow_infinity=False))
            else:
                strats.append(st.integers(min_value=-10000, max_value=10000))

        tested = 0
        counterexample: Optional[Dict[str, Any]] = None

        @settings(max_examples=max_examples, deadline=None, database=None)
        @given(st.tuples(*strats))
        def _prop(vals: Tuple[Any, ...]) -> None:
            nonlocal tested, counterexample
            tested += 1
            b_val = base_fn(*vals)
            c_val = cand_fn(*vals)
            if b_val != c_val:
                counterexample = {
                    name: val for (name, _), val in zip(arg_specs, vals)
                }
                counterexample["expected"] = str(b_val)
                counterexample["got"] = str(c_val)
                raise AssertionError(f"Mismatch at {counterexample}")

        try:
            _prop()
            return {
                "ok": True,
                "status": "NO_COUNTEREXAMPLE_FOUND",
                "examples_tested": tested,
                "counterexample": None,
                "engine": "hypothesis",
            }
        except AssertionError:
            return {
                "ok": False,
                "status": "FALSIFIED",
                "examples_tested": tested,
                "counterexample": counterexample,
                "engine": "hypothesis",
            }

    @staticmethod
    def backend_capability() -> Dict[str, Any]:
        return {
            "module": "DualSMTCrossChecker",
            "z3_version": z3.get_version_string(),
            "cvc5_available": True,
            "hypothesis_available": HAS_HYPOTHESIS,
            "mode": "dual_smt_z3_plus_cvc5",
        }
