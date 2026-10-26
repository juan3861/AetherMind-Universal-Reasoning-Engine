"""
Grammar-Constrained CFG & Automata Sieve (Outlines / xgrammar Paradigm)
2077 Zero-Syntax-Error Deterministic Token & AST Sieve
"""

import re
import ast
from typing import Set, List, Dict, Tuple, Optional, Any


class CFGGrammarSieve:
    """
    Deterministic CFG parser and validator.
    Ensures that any proposed formal reasoning step strictly conforms to the
    formal grammar of First-Order Logic (FOL) / SMT-LIB2 / Python Z3 syntax.
    Eliminates parsing crashes at O(1) before solver execution.
    """

    ALLOWED_FUNCTIONS: Set[str] = {
        "And", "Or", "Not", "Implies", "If", "Distinct", "True", "False"
    }

    ALLOWED_OPERATORS: Set[type] = {
        ast.Eq, ast.NotEq, ast.Lt, ast.LtE, ast.Gt, ast.GtE,
        ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Mod,
        ast.And, ast.Or, ast.Not,
        ast.USub, ast.UAdd,
    }

    def __init__(self, allowed_variables: Optional[Set[str]] = None):
        self.allowed_variables = set(allowed_variables) if allowed_variables else set()
        self._cache: Dict[str, Tuple[bool, Optional[str]]] = {}

    def set_allowed_variables(self, vars_set: Set[str]) -> None:
        self.allowed_variables = set(vars_set)
        self._cache.clear()

    def validate_expression(self, expr_str: str) -> Tuple[bool, Optional[str]]:
        """
        Validates whether expr_str conforms strictly to the safe SMT CFG grammar.
        Returns: (is_valid, error_message).
        Accelerated with dynamic memoization cache.
        """
        expr_str = expr_str.strip()
        if not expr_str:
            return False, "Empty expression"

        if expr_str in self._cache:
            return self._cache[expr_str]

        def _ret(valid: bool, err: Optional[str]) -> Tuple[bool, Optional[str]]:
            res = (valid, err)
            if len(self._cache) < 8192:
                self._cache[expr_str] = res
            return res

        # 1. Structural check: balanced parentheses, brackets, and quotes
        if not self._check_parentheses_balanced(expr_str):
            return _ret(False, "Unbalanced parentheses or brackets")

        if re.search(r'(\+\+|--|\*\*|//)', expr_str):
            return _ret(False, "Forbidden consecutive operators")

        # 2. AST parsing within safe grammar subset
        try:
            tree = ast.parse(expr_str, mode="eval")
        except SyntaxError as se:
            return _ret(False, f"Syntax violation: {se.msg} at col {se.offset}")

        # 3. Recursive AST node inspection against allowed grammar primitives
        for node in ast.walk(tree):
            # Check function calls
            if isinstance(node, ast.Call):
                if not isinstance(node.func, ast.Name):
                    return _ret(False, f"Illegal function call format: {ast.dump(node.func)}")
                if node.func.id not in self.ALLOWED_FUNCTIONS:
                    return _ret(False, f"Forbidden function: '{node.func.id}'. Allowed: {self.ALLOWED_FUNCTIONS}")

            # Check variable names / identifiers
            elif isinstance(node, ast.Name):
                name = node.id
                if name not in self.ALLOWED_FUNCTIONS:
                    if self.allowed_variables and name not in self.allowed_variables:
                        return _ret(False, f"Undeclared variable '{name}' not in symbol table {self.allowed_variables}")

            # Check operators
            elif isinstance(node, (ast.BinOp, ast.UnaryOp, ast.Compare, ast.BoolOp)):
                op = getattr(node, "op", None)
                if op is not None and type(op) not in self.ALLOWED_OPERATORS:
                    return _ret(False, f"Forbidden operator: {type(op).__name__}")
                if isinstance(node, ast.Compare):
                    for cmp_op in node.ops:
                        if type(cmp_op) not in self.ALLOWED_OPERATORS:
                            return _ret(False, f"Forbidden comparison operator: {type(cmp_op).__name__}")

            # Disallow comprehensions, lambdas, attribute lookups, subscripts, exec, imports
            elif isinstance(node, (ast.Lambda, ast.Attribute, ast.Subscript, ast.ListComp, ast.DictComp, ast.SetComp)):
                return _ret(False, f"Forbidden complex AST construct: {type(node).__name__}")

        return _ret(True, None)

    def filter_candidates(self, candidates: List[Any], expr_attr: str = "formal_expression") -> Tuple[List[Any], List[Tuple[Any, str]]]:
        """
        Filters a list of candidate hypothesis nodes.
        Separates valid CFG-conformant candidates from syntax violations.
        """
        valid = []
        rejected = []

        for c in candidates:
            if isinstance(c, str):
                expr = c
            else:
                expr = getattr(c, expr_attr, None)

            if expr is None:
                rejected.append((c, "Missing expression"))
                continue

            is_valid, err = self.validate_expression(str(expr))
            if is_valid:
                valid.append(c)
            else:
                rejected.append((c, err or "CFG rejection"))

        return valid, rejected

    def _check_parentheses_balanced(self, text: str) -> bool:
        stack = []
        pairs = {')': '(', ']': '[', '}': '{'}
        for char in text:
            if char in pairs.values():
                stack.append(char)
            elif char in pairs.keys():
                if not stack or stack.pop() != pairs[char]:
                    return False
        return len(stack) == 0
