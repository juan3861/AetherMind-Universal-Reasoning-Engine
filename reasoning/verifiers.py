"""
Exact, deterministic verifiers for LLM reasoning traces.

- StepVerifier: finds arithmetic equalities written in a chain-of-thought
  ("12 * 4 = 48") and checks them with exact rational arithmetic.
- SafeProgram: AST-sieved executor for Program-of-Thought code (no imports, no
  attribute access, no while-loops, bounded range, wall-clock timeout).
- extract_answer: final-answer extraction shared by every mode.

No LLM is used here: every verdict is reproducible.
"""

from __future__ import annotations

import ast
import math
import re
import threading
from collections import Counter
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Dict, List, Optional, Tuple

# ----------------------------------------------------------------------------
# Answer extraction
# ----------------------------------------------------------------------------
_NUM = r"-?\d[\d,]*(?:\.\d+)?"
_ANS_NUM = r"-?\d[\d,]*(?:\.\d+)?(?:/\d[\d,]*)?"


def _to_fraction(s: str) -> Optional[Fraction]:
    s = s.replace(",", "").strip().rstrip(".")
    try:
        return Fraction(s)
    except (ValueError, ZeroDivisionError):
        return None


def extract_answer(text: str) -> Optional[Fraction]:
    """Final numeric answer: 'Answer: N' > \\boxed{N} > '#### N' > last number."""
    if not text:
        return None
    t = text.replace("\\$", "").replace("$", "")
    for pat in (r"answer\s*(?:is|:)?\s*[:=]?\s*\**\s*<?(" + _ANS_NUM + ")>?",
                r"\\boxed\{\s*(" + _ANS_NUM + r")\s*\}",
                r"####\s*(" + _ANS_NUM + ")"):
        m = re.findall(pat, t, flags=re.IGNORECASE)
        if m:
            return _to_fraction(m[-1])
    nums = re.findall(_NUM, t)
    return _to_fraction(nums[-1]) if nums else None


# ----------------------------------------------------------------------------
# Exact arithmetic evaluator
# ----------------------------------------------------------------------------
class _ArithError(Exception):
    pass


def _eval_node(n: ast.AST, env: Optional[Dict[str, Fraction]] = None) -> Fraction:
    if isinstance(n, ast.Expression):
        return _eval_node(n.body, env)
    if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
        return Fraction(str(n.value))
    if isinstance(n, ast.Name):
        if env and n.id in env:
            return env[n.id]
        raise _ArithError(f"var:{n.id}")
    if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.UAdd)):
        v = _eval_node(n.operand, env)
        return -v if isinstance(n.op, ast.USub) else v
    if isinstance(n, ast.BinOp):
        a, b = _eval_node(n.left, env), _eval_node(n.right, env)
        if isinstance(n.op, ast.Add):
            return a + b
        if isinstance(n.op, ast.Sub):
            return a - b
        if isinstance(n.op, ast.Mult):
            return a * b
        if isinstance(n.op, ast.Div):
            if b == 0:
                raise _ArithError("div0")
            return a / b
        if isinstance(n.op, ast.Pow):
            if b.denominator != 1 or abs(b) > 12 or abs(a) > 10**6:
                raise _ArithError("pow")
            return a ** int(b)
    raise _ArithError("unsupported")


def exact_eval(expr: str, env: Optional[Dict[str, Fraction]] = None) -> Fraction:
    return _eval_node(ast.parse(expr, mode="eval"), env)


# ----------------------------------------------------------------------------
# Step verifier for chain-of-thought text
# ----------------------------------------------------------------------------
_SEG = re.compile(r"[\d\.\s\+\-\*/\(\)%]*\d[\d\.\s\+\-\*/\(\)%]*(?:=[\d\.\s\+\-\*/\(\)%]*\d[\d\.\s\+\-\*/\(\)%]*)+")


def _normalize(text: str) -> str:
    t = text.replace("\\$", "").replace("$", "")
    t = t.replace("\\times", "*").replace("\\cdot", "*").replace("×", "*").replace("·", "*")
    t = t.replace("\\div", "/").replace("÷", "/").replace("−", "-").replace("\\%", "%")
    t = t.replace("\\left", "").replace("\\right", "").replace("\\(", "").replace("\\)", "")
    t = t.replace("\\[", "").replace("\\]", "")
    t = re.sub(r"\\frac\{([^{}]+)\}\{([^{}]+)\}", r"(\1)/(\2)", t)
    t = re.sub(r"(?<=\d),(?=\d{3}\b)", "", t)          # thousands separators
    t = re.sub(r"(?<=\d)\s*[xX]\s*(?=\d)", " * ", t)   # 12 x 4
    t = re.sub(r"(\d+(?:\.\d+)?)\s*%\s*of\s*(\d+(?:\.\d+)?)", r"(\1/100)*\2", t, flags=re.IGNORECASE)
    t = re.sub(r"(\d+(?:\.\d+)?)\s*%", r"(\1/100)", t)  # 20% -> (20/100)
    return t


@dataclass
class StepReport:
    verified: int = 0
    failed: int = 0
    failures: List[str] = field(default_factory=list)  # human-readable "textual gradients"
    derived: List[Fraction] = field(default_factory=list)
    has_repetition_loop: bool = False
    has_explicit_answer: bool = False

    @property
    def n(self) -> int:
        return self.verified + self.failed

    def is_grounded(self, ans: Optional[Fraction]) -> bool:
        if ans is None or not self.derived:
            return False
        for v in self.derived:
            if abs(float(v - ans)) <= 0.01:
                return True
        for i in range(len(self.derived)):
            for j in range(i + 1, len(self.derived)):
                a, b = self.derived[i], self.derived[j]
                for comb in (a + b, a - b, b - a, a * b,
                             (a / b if b != 0 else None), (b / a if a != 0 else None)):
                    if comb is not None and abs(float(comb - ans)) <= 0.01:
                        return True
        return False


def _prep_alg_line(line: str) -> str:
    s = line.strip()
    if re.fullmatch(r"[a-zA-Z]\s*(?:op|\+|\-|\*|/)\s*[a-zA-Z]\s*=\s*[a-zA-Z]", s):
        return ""
    s = re.sub(r"^\s*[a-cA-C]\s+(?=\d)", "", s)
    s = re.sub(r"(\d|\))\s*([a-zA-Z])\b", r"\1*\2", s)
    return s


def verify_steps(text: str) -> StepReport:
    rep = StepReport()
    if not text:
        return rep
    non_tpl_lines = [
        ln.strip() for ln in text.splitlines()
        if len(ln.strip()) >= 8
        and ln.strip() != "a op b = c"
        and not re.fullmatch(r"[\$\-\=\*`#\s]+", ln.strip())
    ]
    rep.has_repetition_loop = any(cnt >= 3 for cnt in Counter(non_tpl_lines).values())
    rep.has_explicit_answer = bool(re.search(r"(?:answer\s*(?:is|:)|\\boxed\{|####)", text, re.IGNORECASE))
    env: Dict[str, Fraction] = {}
    for raw_line in _normalize(text).splitlines():
        line = re.sub(r"^\s*[-*•]\s+", "", raw_line)  # strip markdown bullets so '- 131 = ...' isn't unary minus
        matched_numeric = False
        for m in _SEG.finditer(line):
            # Skip algebraic variable adjacency like "80 = (1/2)w" or "2w = 10" (not spaces like "38 and" or units like "48kg")
            if m.start() > 0 and not line[m.start()].isspace() and line[m.start() - 1].isalpha():
                continue
            if m.end() < len(line) and not line[m.end() - 1].isspace() and line[m.end()].isalpha():
                tail_w = re.match(r"[A-Za-z_]+", line[m.end():]).group(0).lower()
                if m.group(0).rstrip().endswith(")") or tail_w not in {"km", "kg", "cm", "mm", "mg", "ml", "hr", "hrs", "oz", "lb", "lbs", "ft", "g", "m", "s", "l"}:
                    continue
            seg = m.group(0)
            parts = [p.strip() for p in seg.split("=")]
            if len(parts) < 2 or any(not p for p in parts):
                continue
            # Skip truncated fragments like "+ 20 = 45" or "- 10 = 12.5" where prose sat before the operator
            if parts[0][0] in "+*/" or re.match(r"^-\s+", parts[0]):
                continue
            # Drop leading bare number in chained '=' when the next part has an operator
            # (e.g. "4 plants at $18 for 2 = 4 * $9 = $36" -> evaluate "4 * 9 = 36", not "2 = 36")
            while len(parts) >= 3 and re.fullmatch(r"\(?-?[\d\.]+\)?", parts[0]) and re.search(r"[\+\-\*/]", parts[1]):
                parts = parts[1:]
            try:
                vals = [exact_eval(p) for p in parts]
            except (SyntaxError, _ArithError, ValueError, ZeroDivisionError, RecursionError):
                continue
            # trivial "5 = 5" with both sides bare numbers is not an inference step
            if all(re.fullmatch(r"\(?-?[\d\.]+\)?", p) for p in parts):
                continue
            matched_numeric = True
            ref = vals[0]
            ok = all(abs(float(v - ref)) <= max(0.0051, 1e-6 * abs(float(ref))) for v in vals[1:])
            if ok:
                rep.verified += 1
                rep.derived.append(ref)
            else:
                rep.failed += 1
                lhs = parts[0]
                rep.failures.append(f"{lhs} = {float(ref):g} (you wrote {parts[-1]})")
        if matched_numeric:
            continue
        # Single-variable linear algebraic step verification (e.g. "80 = (1/2)w", "5a + 2*7 + 12 = 76", "a = 50 / 5", "w = 160")
        alg = _prep_alg_line(line)
        if "=" not in alg:
            continue
        eq_m = re.search(r"([a-zA-Z\d\.\s\+\-\*/\(\)]+=+[a-zA-Z\d\.\s\+\-\*/\(\)]+)", alg)
        if not eq_m:
            continue
        eq_s = eq_m.group(1)
        parts = [p.strip() for p in eq_s.split("=") if p.strip()]
        if len(parts) != 2:
            continue
        vars_found = sorted(set(re.findall(r"\b[a-zA-Z]\b", eq_s)))
        if len(vars_found) != 1:
            continue
        vname = vars_found[0]
        try:
            t_l = ast.parse(parts[0], mode="eval")
            t_r = ast.parse(parts[1], mode="eval")
            f0 = _eval_node(t_l, {vname: Fraction(0)}) - _eval_node(t_r, {vname: Fraction(0)})
            f1 = _eval_node(t_l, {vname: Fraction(1)}) - _eval_node(t_r, {vname: Fraction(1)})
            f2 = _eval_node(t_l, {vname: Fraction(2)}) - _eval_node(t_r, {vname: Fraction(2)})
        except (SyntaxError, _ArithError, ValueError, ZeroDivisionError, RecursionError):
            continue
        slope = f1 - f0
        if (f2 - f1) != slope or slope == 0:
            continue
        root = -f0 / slope
        is_bare_assign = bool(re.fullmatch(r"[a-zA-Z]", parts[0]) and re.fullmatch(r"\(?-?[\d\.]+\)?", parts[1]))
        if vname in env:
            if abs(float(env[vname] - root)) <= max(0.0051, 1e-6 * abs(float(root))):
                rep.verified += 1
                rep.derived.append(root)
            else:
                rep.failed += 1
                rep.failures.append(f"{vname} = {float(env[vname]):g} (contradicts {eq_s.strip()})")
        else:
            env[vname] = root
            if not is_bare_assign:
                rep.derived.append(root)
    return rep


# ----------------------------------------------------------------------------
# Program-of-Thought sieve + sandboxed exec
# ----------------------------------------------------------------------------
_ALLOWED_CALLS = {"round", "int", "float", "abs", "min", "max", "sum", "range", "len", "print", "pow", "sorted"}
_MATH_ATTRS = {"floor", "ceil", "sqrt", "pi", "gcd", "factorial", "comb", "perm"}
_BANNED_NODES = (ast.Import, ast.ImportFrom, ast.While, ast.Lambda, ast.ClassDef, ast.FunctionDef,
                 ast.AsyncFunctionDef, ast.Global, ast.Nonlocal, ast.Try, ast.With, ast.Delete,
                 ast.Await, ast.Yield, ast.YieldFrom)


def extract_code(text: str) -> str:
    m = re.findall(r"```(?:python|py)?\s*\n(.*?)```", text, flags=re.DOTALL | re.IGNORECASE)
    if m:
        return m[-1]
    return text


def sieve_program(code: str) -> Tuple[bool, str]:
    """AST allow-list. Returns (ok, reason)."""
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return False, f"syntax: {e.msg}"
    loop_depth_ok = True

    def walk(node, depth=0):
        nonlocal loop_depth_ok
        for ch in ast.iter_child_nodes(node):
            if isinstance(ch, _BANNED_NODES):
                raise ValueError(f"banned node {type(ch).__name__}")
            if isinstance(ch, ast.Name) and ch.id.startswith("__"):
                raise ValueError("dunder name")
            if isinstance(ch, ast.Attribute):
                if not (isinstance(ch.value, ast.Name) and ch.value.id == "math" and ch.attr in _MATH_ATTRS):
                    raise ValueError(f"attribute {ch.attr}")
            if isinstance(ch, ast.Call):
                f = ch.func
                if isinstance(f, ast.Name):
                    if f.id not in _ALLOWED_CALLS:
                        raise ValueError(f"call {f.id}")
                elif not (isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id == "math"):
                    raise ValueError("call target")
            d = depth
            if isinstance(ch, ast.For):
                if depth >= 1:
                    raise ValueError("nested loop")
                it = ch.iter
                if not (isinstance(it, ast.Call) and isinstance(it.func, ast.Name) and it.func.id == "range"):
                    raise ValueError("for must iterate range()")
                d = depth + 1
            walk(ch, d)

    try:
        walk(tree)
    except ValueError as e:
        return False, str(e)
    return True, "ok"


def run_program(code: str, timeout_s: float = 2.0) -> Tuple[Optional[Fraction], str]:
    """Sieve then execute in-process with restricted builtins and a watchdog."""
    ok, why = sieve_program(code)
    if not ok:
        return None, f"rejected: {why}"
    import builtins as _b
    safe_builtins = {k: getattr(_b, k) for k in _ALLOWED_CALLS if hasattr(_b, k)}
    safe_builtins["__build_class__"] = None
    env = {"__builtins__": safe_builtins, "math": math}
    out: dict = {}
    printed: List[str] = []
    safe_builtins["print"] = lambda *a, **k: printed.append(" ".join(str(x) for x in a))

    def target():
        try:
            exec(compile(code, "<pot>", "exec"), env, env)
            out["ok"] = True
        except BaseException as e:  # noqa: BLE001
            out["err"] = f"{type(e).__name__}: {e}"

    th = threading.Thread(target=target, daemon=True)
    th.start()
    th.join(timeout_s)
    if th.is_alive():
        return None, "timeout"
    if "err" in out:
        return None, out["err"]
    val = env.get("answer")
    if isinstance(val, bool):
        val = None
    if isinstance(val, (int, float)) and not (isinstance(val, float) and (math.isnan(val) or math.isinf(val))):
        return Fraction(str(val)), "ok"
    if printed:
        a = extract_answer(printed[-1])
        if a is not None:
            return a, "ok(print)"
    return None, "no answer variable"


# ----------------------------------------------------------------------------
# Declarative SymPy Equation Solver (adapted from optillm/z3_solver.py)
# ----------------------------------------------------------------------------
_SYMPY_ALLOWED_CALLS = _ALLOWED_CALLS | {"Symbol", "symbols", "Eq", "solve", "Rational", "simplify"}


def run_sympy_program(code: str, timeout_s: float = 3.0) -> Tuple[Optional[Fraction], str]:
    """Execute declarative SymPy equation code in a restricted namespace (no OS/IO/imports)."""
    # Strip benign sympy/math import lines so AST sieve stays import-free
    cleaned_lines = []
    for ln in extract_code(code).splitlines():
        s = ln.strip()
        if re.match(r"^(?:from\s+(?:sympy|math)\s+import\s+.*|import\s+(?:sympy|math).*)$", s):
            continue
        cleaned_lines.append(ln)
    clean_code = "\n".join(cleaned_lines)
    try:
        tree = ast.parse(clean_code)
    except SyntaxError as e:
        return None, f"syntax: {e.msg}"
    for node in ast.walk(tree):
        if isinstance(node, _BANNED_NODES):
            return None, f"banned node {type(node).__name__}"
        if isinstance(node, ast.Name) and node.id.startswith("__"):
            return None, "dunder name"
        if isinstance(node, ast.Attribute):
            if not (isinstance(node.value, ast.Name) and node.value.id in {"math", "sympy", "sp"}):
                return None, f"attribute {node.attr}"
        if isinstance(node, ast.Call):
            f = node.func
            if isinstance(f, ast.Name) and f.id not in _SYMPY_ALLOWED_CALLS:
                return None, f"call {f.id}"
    import sympy as sp
    import builtins as _b
    safe_builtins = {k: getattr(_b, k) for k in _ALLOWED_CALLS if hasattr(_b, k)}
    safe_builtins["__build_class__"] = None
    last_solved: List[object] = []

    def tracked_solve(*a, **k):
        res = sp.solve(*a, **k)
        last_solved.append(res)
        return res

    env = {
        "__builtins__": safe_builtins,
        "math": math,
        "sympy": sp,
        "sp": sp,
        "Symbol": sp.Symbol,
        "symbols": sp.symbols,
        "Eq": sp.Eq,
        "solve": tracked_solve,
        "Rational": sp.Rational,
        "simplify": sp.simplify,
    }
    for vch in "abcdefghijklmnopqrstuvwxyz":
        env[vch] = sp.Symbol(vch)
    out: dict = {}
    printed: List[str] = []
    safe_builtins["print"] = lambda *a, **k: printed.append(" ".join(str(x) for x in a))

    def target():
        try:
            exec(compile(clean_code, "<sympy>", "exec"), env, env)
            out["ok"] = True
        except BaseException as e:  # noqa: BLE001
            out["err"] = f"{type(e).__name__}: {e}"

    th = threading.Thread(target=target, daemon=True)
    th.start()
    th.join(timeout_s)
    if th.is_alive():
        return None, "timeout"
    if "err" in out:
        return None, out["err"]

    def _coerce_sym(v) -> Optional[Fraction]:
        if isinstance(v, bool) or v is None:
            return None
        if isinstance(v, (list, tuple)) and len(v) == 1:
            v = v[0]
        elif isinstance(v, dict) and len(v) == 1:
            v = next(iter(v.values()))
        try:
            f = float(v)
            if math.isnan(f) or math.isinf(f):
                return None
            return Fraction(str(round(f, 6)))
        except Exception:
            return None

    ans = _coerce_sym(env.get("answer"))
    if ans is not None:
        return ans, "ok(answer)"
    if last_solved:
        ans = _coerce_sym(last_solved[-1])
        if ans is not None:
            return ans, "ok(solve)"
    if printed:
        a = extract_answer(printed[-1])
        if a is not None:
            return a, "ok(print)"
    return None, "no solution"
