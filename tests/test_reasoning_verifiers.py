import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from fractions import Fraction
from reasoning.verifiers import extract_answer, verify_steps, run_program, run_sympy_program, sieve_program, extract_code

# --- extraction
assert extract_answer("so total.\nAnswer: 1,234") == 1234
assert extract_answer("The answer is $18.50") == Fraction("18.5")
assert extract_answer("\\boxed{42}") == 42
assert extract_answer("Answer: <125/3>") == Fraction(125, 3)
assert extract_answer("we get 7 then 9") == 9
assert extract_answer("") is None

# --- step verifier: correct and wrong equalities
r = verify_steps("Step 1: 12 * 4 = 48\nStep 2: 48 + 2 = 50\nAnswer: 50")
assert (r.verified, r.failed) == (2, 0), r
r = verify_steps("12 x 4 = 38 and then 38 + 2 = 40")
assert r.failed == 1 and r.verified == 1, r
assert "48" in r.failures[0]
r = verify_steps("$5 \\times 12 = $60 and 20% of 60 = 12")
assert r.failed == 0 and r.verified >= 2, r
r = verify_steps("5 + 3 = 8 = 4 * 2")
assert r.failed == 0 and r.verified == 1, r
r = verify_steps("x = 5")
assert r.n == 0
r = verify_steps("1,000 / 4 = 250")
assert r.verified == 1 and r.failed == 0, r
r = verify_steps("- 4 plants at $18 for 2 = 4 × $9 = $36")
assert r.verified == 1 and r.failed == 0, r
r = verify_steps("25 apples + 20 = 45 and 22.5 kg - 10 = 12.5")
assert r.failed == 0, r
r = verify_steps("80 = (1/2)w\nw = 160\n80 + 160 = 240\nAnswer: 240")
assert r.failed == 0 and r.verified == 2 and r.is_grounded(Fraction(240)), r
r = verify_steps("5a + 2*7 + 12 = 76\n5a + 26 = 76\n5a = 50\na = 10\nAnswer: 10")
assert r.failed == 0 and r.verified == 3 and r.is_grounded(Fraction(10)), r
r = verify_steps("15 * 2 = 30\n21 * 2 = 42\nAnswer: 72")
assert r.is_grounded(Fraction(72)) and not r.is_grounded(Fraction(120)), r
r = verify_steps("a 80 = c\na 80 = c\na 80 = c\na 80 = 120\nAnswer: 120")
assert r.has_repetition_loop, r
r = verify_steps("$$\n6 + 10 = 16\n$$\n$$\n16 + 4 = 20\n$$\n$$\n20 = 20\n$$\nAnswer: 20")
assert not r.has_repetition_loop and r.verified == 2, r
r = verify_steps("12 * 4 = 48kg")
assert r.failed == 0 and r.verified == 1, r

# --- PoT sieve
good = "a = 3\nb = 4\nanswer = a * b + 2"
assert run_program(good) == (Fraction(14), "ok")
for evil in ["import os\nanswer=1", "answer = __import__('os')", "answer = open('x')", "answer = ().__class__",
             "while True:\n    pass", "def f():\n    pass\nanswer=1", "answer = eval('1')",
             "for i in range(3):\n    for j in range(3):\n        pass\nanswer=1", "answer = [x for x in range(3)].__len__()"]:
    ok, why = sieve_program(evil)
    assert not ok, (evil, why)
v, why = run_program("answer = 10 / 0")
assert v is None and "ZeroDivision" in why
v, why = run_program("total = 0\nfor i in range(5):\n    total = total + i\nanswer = total")
assert v == 10, (v, why)
assert extract_code("text\n```python\nanswer = 5\n```\nbye") == "answer = 5\n"
v, why = run_sympy_program("from sympy import Symbol, Eq, solve\nx = Symbol('x')\nanswer = solve(Eq(2*(x + 5), 130), x)[0]")
assert v == 60, (v, why)
print("VERIFIER UNIT TESTS: ALL PASS")
