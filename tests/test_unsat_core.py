"""
Test Unsat-Core Neuro-Symbolic Engine
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from solvers.unsat_core_engine import UnsatCoreSolver
from core.contracts import VariableType


def test_sat_and_unsat_core():
    solver = UnsatCoreSolver()
    variables = {
        "x": VariableType.INTEGER,
        "y": VariableType.INTEGER,
        "flag": VariableType.BOOLEAN,
    }

    # Case 1: Satisfiable consistent set
    premises_sat = {
        "p1": "x > 10",
        "p2": "y == x + 5",
        "p3": "flag == True",
    }
    cert_sat = solver.verify_consistency(variables, premises_sat)
    assert cert_sat.is_sound is True
    assert cert_sat.status == "CONSISTENT"
    assert cert_sat.sat_model is not None
    assert int(cert_sat.sat_model["x"]) > 10
    assert int(cert_sat.sat_model["y"]) == int(cert_sat.sat_model["x"]) + 5

    # Case 2: Inconsistent set with distinct Minimal Unsatisfiable Core
    # p1: x > 10
    # p2: y == x + 5 (y > 15)
    # p3: flag == True (irrelevant premise)
    # p4: y < 5 (CONTRADICTS p1 + p2!)
    premises_unsat = {
        "p1": "x > 10",
        "p2": "y == x + 5",
        "p3": "flag == True",
        "p4": "y < 5",
    }
    cert_unsat = solver.verify_consistency(variables, premises_unsat)
    assert cert_unsat.is_sound is True
    assert cert_unsat.status == "INCONSISTENT"
    assert cert_unsat.unsat_core is not None

    core_set = set(cert_unsat.unsat_core)
    # p3 (flag == True) is independent and MUST NOT be in the minimal unsat core!
    assert "p1" in core_set
    assert "p2" in core_set
    assert "p4" in core_set
    assert "p3" not in core_set, f"Unsat core must be minimal! Got: {core_set}"

    print(f"[TEST_UNSAT_CORE]: PASS. Minimal Unsat Core identified correctly: {cert_unsat.unsat_core}")


if __name__ == "__main__":
    test_sat_and_unsat_core()
