"""
AetherMind SOTA v10 — E-Graph Equality Saturation Engine (`egraphs-good/egglog` 14.0.0)
======================================================================================
Closes `GAP-07` in `TECHNOLOGY_GAP_MAP.md`: executes algebraic/compiler equality
saturation using Rust `egglog 14.0.0` (`EGraph` + rewrite rulesets + cost-guided
extraction). Runs directly in-process when `egglog` is available in current Python, or
cleanly bridges to the local Python 3.13 worker (`C:\\...\\Python313\\python.exe`)
when called from Python 3.11.
"""
from __future__ import annotations

import atexit
from collections import OrderedDict
import concurrent.futures
import json
import os
import queue
import subprocess
import sys
import threading
import time
from typing import Any, Dict, List, Optional, Tuple


_PY313_DEFAULT = r"C:\Users\juanp\AppData\Local\Programs\Python\Python313\python.exe"

_WORKER_DAEMON_SCRIPT = r'''
import ast, json, sys, time
from egglog import EGraph, Expr, i64Like, StringLike, rewrite, ruleset, vars_, eq

class MExpr(Expr):
    def __init__(self, v: i64Like) -> None: ...
    @classmethod
    def var(cls, name: StringLike) -> "MExpr": ...
    def __add__(self, o: "MExpr") -> "MExpr": ...
    def __sub__(self, o: "MExpr") -> "MExpr": ...
    def __mul__(self, o: "MExpr") -> "MExpr": ...
    def __lshift__(self, o: "MExpr") -> "MExpr": ...
    def __rshift__(self, o: "MExpr") -> "MExpr": ...
    def __and__(self, o: "MExpr") -> "MExpr": ...
    def __or__(self, o: "MExpr") -> "MExpr": ...
    def __xor__(self, o: "MExpr") -> "MExpr": ...

x, y, z = vars_("x y z", MExpr)
rs = ruleset(
    rewrite(x + MExpr(0)).to(x),
    rewrite(MExpr(0) + x).to(x),
    rewrite(x - MExpr(0)).to(x),
    rewrite(x - x).to(MExpr(0)),
    rewrite(x * MExpr(0)).to(MExpr(0)),
    rewrite(MExpr(0) * x).to(MExpr(0)),
    rewrite(x * MExpr(1)).to(x),
    rewrite(MExpr(1) * x).to(x),
    rewrite(x ^ x).to(MExpr(0)),
    rewrite(x & x).to(x),
    rewrite(x | x).to(x),
    rewrite(x + y).to(y + x),
    rewrite(x * y).to(y * x),
    rewrite((x + y) - y).to(x),
    rewrite((x - y) + y).to(x),
    rewrite(x + x).to(x * MExpr(2)),
    rewrite(x * MExpr(2)).to(x << MExpr(1)),
    rewrite(x * MExpr(4)).to(x << MExpr(2)),
    rewrite(x * MExpr(8)).to(x << MExpr(3)),
    rewrite((x << MExpr(1)) + (x << MExpr(1))).to(x << MExpr(2)),
    rewrite((x << MExpr(2)) + (x << MExpr(2))).to(x << MExpr(3)),
    rewrite(x * MExpr(7)).to((x << MExpr(3)) - x),
    rewrite((x * MExpr(2)) + x).to(x * MExpr(3)),
)

def _ast_to_mexpr(node):
    if isinstance(node, ast.Expression):
        return _ast_to_mexpr(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, int) and not isinstance(node.value, bool):
        return MExpr(int(node.value))
    if isinstance(node, ast.Name):
        return MExpr.var(node.id)
    if isinstance(node, ast.BinOp):
        l = _ast_to_mexpr(node.left)
        r = _ast_to_mexpr(node.right)
        if isinstance(node.op, ast.Add): return l + r
        if isinstance(node.op, ast.Sub): return l - r
        if isinstance(node.op, ast.Mult): return l * r
        if isinstance(node.op, ast.LShift): return l << r
        if isinstance(node.op, ast.RShift): return l >> r
        if isinstance(node.op, ast.BitAnd): return l & r
        if isinstance(node.op, ast.BitOr): return l | r
        if isinstance(node.op, ast.BitXor): return l ^ r
    raise ValueError(f"Unsupported AST node: {ast.dump(node)}")

while True:
    line = sys.stdin.readline()
    if not line:
        break
    line = line.strip()
    if not line:
        continue
    req = {}
    try:
        req = json.loads(line)
        t0 = time.perf_counter_ns()
        eg = EGraph()
        e1 = eg.let("lhs", _ast_to_mexpr(ast.parse(req["expr"], mode="eval")))
        rhs_ref = None
        if req.get("target_expr"):
            rhs_ref = eg.let("rhs", _ast_to_mexpr(ast.parse(req["target_expr"], mode="eval")))
        eg.run(rs.saturate())
        best = str(eg.extract(e1))
        equivalent = False
        if rhs_ref is not None:
            try:
                eg.check(eq(e1).to(rhs_ref))
                equivalent = True
            except Exception:
                equivalent = False
        elapsed_ms = (time.perf_counter_ns() - t0) / 1e6
        print(json.dumps({
            "ok": True,
            "expr": req["expr"],
            "extracted_expr": best,
            "target_expr": req.get("target_expr"),
            "equivalent": equivalent if rhs_ref is not None else None,
            "engine": "egraphs_good_egglog_14",
            "elapsed_ms": round(elapsed_ms, 3),
        }), flush=True)
    except Exception as exc:
        print(json.dumps({
            "ok": False,
            "expr": req.get("expr", ""),
            "error": repr(exc),
            "engine": "egglog_error",
        }), flush=True)
'''


class _PersistentEgglogWorker:
    """Long-lived Python 3.13 process holding pre-imported Rust `egglog` and compiled ruleset."""

    def __init__(self, python_exe: str):
        self.python_exe = python_exe
        self.proc = subprocess.Popen(
            [python_exe, "-u", "-c", _WORKER_DAEMON_SCRIPT],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
        )

    def alive(self) -> bool:
        return self.proc.poll() is None and self.proc.stdin is not None and self.proc.stdout is not None

    def call(self, payload_line: str, timeout_s: int) -> Dict[str, Any]:
        if not self.alive():
            raise RuntimeError("Egglog worker dead")
        timer = threading.Timer(float(timeout_s), self.close)
        timer.daemon = True
        timer.start()
        try:
            assert self.proc.stdin is not None and self.proc.stdout is not None
            self.proc.stdin.write(payload_line + "\n")
            self.proc.stdin.flush()
            resp_line = self.proc.stdout.readline()
            if not resp_line:
                err = ""
                try:
                    if self.proc.stderr is not None:
                        err = self.proc.stderr.read()[:300]
                except Exception:
                    pass
                raise RuntimeError(f"Egglog EOF ({err})")
            return json.loads(resp_line)
        finally:
            timer.cancel()

    def close(self) -> None:
        try:
            if self.proc.poll() is None:
                self.proc.kill()
                self.proc.wait(timeout=2)
        except Exception:
            pass


_POOL_LOCK = threading.Lock()
_WORKER_POOLS: Dict[str, "queue.LifoQueue[_PersistentEgglogWorker]"] = {}
_POOL_ALL_WORKERS: List[_PersistentEgglogWorker] = []
_POOL_MAX_SIZE = 4

_EGSAT_CACHE_LOCK = threading.Lock()
_EGSAT_CACHE: "OrderedDict[Tuple[str, Optional[str]], Dict[str, Any]]" = OrderedDict()
_EGSAT_CACHE_MAX = 2048


def _shutdown_egglog_pools() -> None:
    with _POOL_LOCK:
        for w in list(_POOL_ALL_WORKERS):
            w.close()
        _POOL_ALL_WORKERS.clear()
        _WORKER_POOLS.clear()


atexit.register(_shutdown_egglog_pools)


def _acquire_worker(python_exe: str) -> _PersistentEgglogWorker:
    with _POOL_LOCK:
        q = _WORKER_POOLS.setdefault(python_exe, queue.LifoQueue(maxsize=_POOL_MAX_SIZE))
    try:
        w = q.get_nowait()
        if w.alive():
            return w
        w.close()
    except queue.Empty:
        pass
    w = _PersistentEgglogWorker(python_exe)
    with _POOL_LOCK:
        _POOL_ALL_WORKERS.append(w)
    return w


def _release_worker(python_exe: str, w: _PersistentEgglogWorker) -> None:
    if not w.alive():
        w.close()
        return
    with _POOL_LOCK:
        q = _WORKER_POOLS.get(python_exe)
    if q is None:
        w.close()
        return
    try:
        q.put_nowait(w)
    except queue.Full:
        w.close()


class EgglogEqSatEngine:
    """E-Graph Equality Saturation engine wrapping `egraphs-good/egglog` with persistent daemon pool & LRU cache."""

    def __init__(self, worker_python: Optional[str] = None):
        if worker_python and os.path.isfile(worker_python):
            self.worker_python = worker_python
        else:
            try:
                import egglog  # noqa: F401
                self.worker_python = sys.executable
            except ImportError:
                self.worker_python = _PY313_DEFAULT if os.path.isfile(_PY313_DEFAULT) else sys.executable

    def saturate_and_prove(self, expr: str, target_expr: Optional[str] = None, timeout_s: int = 20, use_cache: bool = True) -> Dict[str, Any]:
        t0 = time.perf_counter_ns()
        ck = (expr, target_expr)
        if use_cache:
            with _EGSAT_CACHE_LOCK:
                hit = _EGSAT_CACHE.get(ck)
                if hit is not None:
                    _EGSAT_CACHE.move_to_end(ck)
                    out = dict(hit)
                    out["cache_hit"] = True
                    out["elapsed_ms"] = round((time.perf_counter_ns() - t0) / 1e6, 3)
                    return out

        payload = json.dumps({"expr": expr, "target_expr": target_expr})
        last_err = ""
        for _attempt in range(2):
            w = _acquire_worker(self.worker_python)
            try:
                res = w.call(payload, timeout_s=timeout_s)
                _release_worker(self.worker_python, w)
                res.setdefault("cache_hit", False)
                if use_cache and res.get("ok"):
                    with _EGSAT_CACHE_LOCK:
                        _EGSAT_CACHE[ck] = dict(res)
                        if len(_EGSAT_CACHE) > _EGSAT_CACHE_MAX:
                            _EGSAT_CACHE.popitem(last=False)
                return res
            except Exception as exc:
                last_err = repr(exc)
                w.close()

        return {
            "ok": False,
            "expr": expr,
            "error": last_err[:400],
            "engine": "egglog_error",
            "cache_hit": False,
        }

    def backend_capability(self) -> Dict[str, Any]:
        return {
            "module": "EgglogEqSatEngine",
            "mode": "egraphs_good_egglog_rust_persistent_pool",
            "worker_python": self.worker_python,
            "available": os.path.isfile(self.worker_python),
            "pool_max_workers": _POOL_MAX_SIZE,
        }
