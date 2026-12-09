"""
AetherMind SOTA v10 — Industrial Operations Research & Answer Set Programming Solvers
=====================================================================================
Unifies high-maturity C++/Rust industrial solvers already verified on host:
  1. Clingo (`clingo 5.8.2`, Potassco Answer Set Programming) for non-monotonic logic/planning.
  2. HiGHS (`highspy 1.14.0`, ERGO/University of Edinburgh) for large-scale LP / MILP.
  3. Clarabel (`clarabel 0.11.1`, Oxford/Stanford Rust interior-point) for Quadratic / Conic QP.
"""
from __future__ import annotations

import time
from typing import Any, Dict, List, Optional

import clingo
import highspy
import clarabel
import numpy as np
from scipy import sparse


class IndustrialORSolvers:
    """Unified wrapper over Clingo ASP, HiGHS LP/MILP, and Clarabel Conic/QP solvers."""

    @staticmethod
    def solve_asp(program: str, max_models: int = 5) -> Dict[str, Any]:
        """Solves Answer Set Programming (ASP) rules/constraints via Potassco Clingo."""
        t0 = time.perf_counter_ns()
        ctl = clingo.Control([f"--models={max(0, int(max_models))}"])
        ctl.add("base", [], program)
        ctl.ground([("base", [])])
        models: List[List[str]] = []

        def _on_model(m: clingo.Model) -> None:
            atoms = sorted(str(sym) for sym in m.symbols(shown=True))
            models.append(atoms)

        res = ctl.solve(on_model=_on_model)
        elapsed_ms = (time.perf_counter_ns() - t0) / 1e6
        return {
            "ok": bool(res.satisfiable),
            "satisfiable": bool(res.satisfiable),
            "models": models,
            "model_count": len(models),
            "engine": f"clingo-{clingo.__version__}",
            "elapsed_ms": round(elapsed_ms, 3),
        }

    @staticmethod
    def solve_milp_highs(
        c: List[float],
        A_ub: List[List[float]],
        b_ub: List[float],
        integrality: Optional[List[int]] = None,
        lb: Optional[List[float]] = None,
        ub: Optional[List[float]] = None,
        maximize: bool = False,
    ) -> Dict[str, Any]:
        """Solves linear or mixed-integer linear optimization via C++ HiGHS."""
        t0 = time.perf_counter_ns()
        h = highspy.Highs()
        h.silent()
        n = len(c)
        # Prevent OpenMP thread oversubscription under concurrent callers
        h.setOptionValue("threads", 1 if n < 400 else 4)
        inf = highspy.kHighsInf
        lower = np.asarray(lb if lb is not None else [0.0] * n, dtype=np.float64)
        upper = np.asarray(ub if ub is not None else [inf] * n, dtype=np.float64)
        costs = np.asarray(c, dtype=np.float64)
        integ = np.asarray(integrality if integrality is not None else [0] * n, dtype=np.int32)

        for i in range(n):
            h.addVar(float(lower[i]), float(upper[i]))
            h.changeColCost(i, float(costs[i]))
            if int(integ[i]) != 0:
                h.changeColIntegrality(i, highspy.HighsVarType.kInteger)

        if maximize:
            h.changeObjectiveSense(highspy.ObjSense.kMaximize)

        for row, rhs in zip(A_ub, b_ub):
            nz_idx = np.asarray([j for j, v in enumerate(row) if v != 0.0], dtype=np.int32)
            nz_val = np.asarray([float(row[j]) for j in nz_idx], dtype=np.float64)
            h.addRow(-inf, float(rhs), len(nz_idx), nz_idx, nz_val)

        h.run()
        info = h.getModelStatus()
        sol = h.getSolution()
        obj_val = float(h.getInfo().objective_function_value)
        elapsed_ms = (time.perf_counter_ns() - t0) / 1e6
        return {
            "ok": info == highspy.HighsModelStatus.kOptimal,
            "status": str(info),
            "objective_value": round(obj_val, 6),
            "solution": [round(float(v), 6) for v in sol.col_value[:n]],
            "engine": "HiGHS_C++",
            "elapsed_ms": round(elapsed_ms, 3),
        }

    @staticmethod
    def solve_qp_clarabel(
        P_dense: List[List[float]],
        q: List[float],
        A_dense: List[List[float]],
        b: List[float],
        num_eq: int = 0,
    ) -> Dict[str, Any]:
        """Solves convex quadratic program min 0.5 x'Px + q'x s.t. Ax=b (top num_eq) and Ax<=b (rest) in Rust Clarabel."""
        t0 = time.perf_counter_ns()
        P = sparse.csc_matrix(np.asarray(P_dense, dtype=np.float64))
        P_triu = sparse.triu(P).tocsc()
        A = sparse.csc_matrix(np.asarray(A_dense, dtype=np.float64))
        q_arr = np.asarray(q, dtype=np.float64)
        b_arr = np.asarray(b, dtype=np.float64)

        m = len(b)
        cones: List[Any] = []
        if num_eq > 0:
            cones.append(clarabel.ZeroConeT(num_eq))
        if m - num_eq > 0:
            cones.append(clarabel.NonnegativeConeT(m - num_eq))

        settings = clarabel.DefaultSettings()
        settings.verbose = False
        solver = clarabel.DefaultSolver(P_triu, q_arr, A, b_arr, cones, settings)
        sol = solver.solve()
        elapsed_ms = (time.perf_counter_ns() - t0) / 1e6
        return {
            "ok": str(sol.status) == "Solved",
            "status": str(sol.status),
            "objective_value": round(float(sol.obj_val), 6),
            "solution": [round(float(v), 6) for v in sol.x],
            "engine": "Clarabel_Rust",
            "elapsed_ms": round(elapsed_ms, 3),
        }

    @staticmethod
    def backend_capability() -> Dict[str, Any]:
        return {
            "module": "IndustrialORSolvers",
            "clingo_version": clingo.__version__,
            "highs_available": True,
            "clarabel_available": True,
            "mode": "clingo_highs_clarabel_native",
        }
