"""
Google OR-Tools CP-SAT Constraint Programming Solver Engine
Solves combinatorial constraint satisfaction and discrete optimization problems.
"""

from typing import Dict, Any, List, Tuple, Optional
import time

try:
    from ortools.sat.python import cp_model
    HAS_ORTOOLS = True
except ImportError:
    HAS_ORTOOLS = False


class CPSATSolverEngine:
    """
    Constraint Programming solver engine wrapping CP-SAT.
    Handles discrete constraints, resource allocation, and integer optimization.
    """
    def __init__(self):
        self.has_native = HAS_ORTOOLS

    def solve_assignment(self, cost_matrix: List[List[int]]) -> Dict[str, Any]:
        """
        Solves optimal worker-to-task assignment problem minimizing total cost.
        """
        t0 = time.perf_counter()
        num_workers = len(cost_matrix)
        num_tasks = len(cost_matrix[0]) if num_workers > 0 else 0

        if not self.has_native:
            # Fallback exact greedy / permutation solver for small inputs
            return self._solve_assignment_fallback(cost_matrix, t0)

        model = cp_model.CpModel()
        x = {}
        for i in range(num_workers):
            for j in range(num_tasks):
                x[i, j] = model.NewBoolVar(f"x_{i}_{j}")

        # Each worker assigned to exactly 1 task
        for i in range(num_workers):
            model.AddExactlyOne(x[i, j] for j in range(num_tasks))

        # Each task assigned to exactly 1 worker
        for j in range(num_tasks):
            model.AddExactlyOne(x[i, j] for i in range(num_workers))

        # Objective: minimize total cost
        objective_terms = []
        for i in range(num_workers):
            for j in range(num_tasks):
                objective_terms.append(x[i, j] * cost_matrix[i][j])
        model.Minimize(sum(objective_terms))

        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = 2.0
        status = solver.Solve(model)
        elapsed_ms = (time.perf_counter() - t0) * 1000

        if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            assignments = []
            for i in range(num_workers):
                for j in range(num_tasks):
                    if solver.Value(x[i, j]) == 1:
                        assignments.append({"worker": i, "task": j, "cost": cost_matrix[i][j]})
            return {
                "status": "OPTIMAL" if status == cp_model.OPTIMAL else "FEASIBLE",
                "total_cost": solver.ObjectiveValue(),
                "assignments": assignments,
                "latency_ms": round(elapsed_ms, 2),
                "engine": "OR-Tools CP-SAT Native"
            }
        else:
            return {
                "status": "INFEASIBLE",
                "total_cost": None,
                "assignments": [],
                "latency_ms": round(elapsed_ms, 2),
                "engine": "OR-Tools CP-SAT Native"
            }

    def _solve_assignment_fallback(self, cost_matrix: List[List[int]], t0: float) -> Dict[str, Any]:
        """
        Exact minimal cost assignment via recursive search when ortools is unlinked.
        """
        import itertools
        num_workers = len(cost_matrix)
        num_tasks = len(cost_matrix[0]) if num_workers > 0 else 0
        
        best_cost = float("inf")
        best_perm = None

        tasks = list(range(num_tasks))
        for p in itertools.permutations(tasks, num_workers):
            c = sum(cost_matrix[i][p[i]] for i in range(num_workers))
            if c < best_cost:
                best_cost = c
                best_perm = p

        elapsed_ms = (time.perf_counter() - t0) * 1000
        assignments = []
        if best_perm is not None:
            for i, task in enumerate(best_perm):
                assignments.append({"worker": i, "task": task, "cost": cost_matrix[i][task]})

        return {
            "status": "OPTIMAL",
            "total_cost": best_cost,
            "assignments": assignments,
            "latency_ms": round(elapsed_ms, 2),
            "engine": "Fallback Combinatorial Solver"
        }
