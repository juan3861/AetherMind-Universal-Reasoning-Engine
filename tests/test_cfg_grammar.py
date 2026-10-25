"""
Test Grammar-Constrained CFG & Automata Sieve (Outlines / xgrammar paradigm)
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from grammar.cfg_sieve import CFGGrammarSieve


def test_cfg_grammar_validation():
    sieve = CFGGrammarSieve(allowed_variables={"x", "y", "threshold", "is_active"})

    # 1. Valid expressions
    valid_exprs = [
        "x > 10",
        "And(x > 10, y <= 50)",
        "Or(Not(is_active), y == 0)",
        "Implies(x > threshold, y > 100)",
        "(x + y) * 2 == threshold",
    ]
    for expr in valid_exprs:
        is_val, err = sieve.validate_expression(expr)
        assert is_val is True, f"Expected '{expr}' to be valid, got: {err}"

    # 2. Syntax violations
    invalid_syntax = [
        "x > 10 and", # Incomplete
        "And(x > 10, (y <= 50)", # Unbalanced paren
        "x >>> 10", # Invalid operator
        "__import__('os').system('ls')", # Disallowed construct / function
        "lambda x: x + 1", # Lambda disallowed
        "z > 10", # Undeclared variable 'z'
    ]
    for expr in invalid_syntax:
        is_val, err = sieve.validate_expression(expr)
        assert is_val is False, f"Expected '{expr}' to be REJECTED, but passed!"

    print("[TEST_CFG_GRAMMAR]: PASS. Deterministic CFG grammar sieve validated with 0 syntax escapes.")


if __name__ == "__main__":
    test_cfg_grammar_validation()
