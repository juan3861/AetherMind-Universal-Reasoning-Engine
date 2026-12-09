#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Teste de integração ponta-a-ponta da fachada plugável `ReasoningModule v2`."""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, r"F:\AetherMind_Universal_Reasoning_Engine")
from reasoning_api import ReasoningModule  # noqa: E402


def main() -> int:
    mod = ReasoningModule(llm_url="http://127.0.0.1:8088/v1")

    # 1. Lógica formal via Z3
    r_logic = mod.solve_logic(["a + b == 30", "a - b == 6", "a >= 0", "b >= 0"], ["a", "b"])
    assert r_logic["status"] == "PROVED" and r_logic["solution"] == {"a": 18, "b": 12}, r_logic
    print(f"[PASS] solve_logic -> {r_logic['solution']}")

    # 2. Solver Matemático Simbólico (SymPy)
    r_math = mod.solve_math_symbolic("x**2 - 7*x + 12 == 0", solve_for="x")
    assert r_math["ok"] and set(r_math["solutions"]) == {"3", "4"}, r_math
    r_sum = mod.solve_math_symbolic("Sum(i**2, (i, 1, n))")
    assert r_sum["ok"] and "n" in r_sum["simplified"], r_sum
    print(f"[PASS] solve_math_symbolic -> eq={r_math['solutions']}, sum={r_sum['simplified']}")

    # 3. Consistência Formal + Z3 UNSAT-Core MUS (UniversalReasoningGear)
    r_cons = mod.verify_consistency(
        variables={"x": "int", "y": "int"},
        premises={"p1": "x > 10", "p2": "y > 0", "p3": "x < 5"},
    )
    assert r_cons["status"] in ("INCONSISTENT", "UNSAT") and set(r_cons["unsat_core"]) >= {"p1", "p3"}, r_cons
    print(f"[PASS] verify_consistency (Z3 MUS) -> status={r_cons['status']}, unsat_core={r_cons['unsat_core']}")

    # 4. Diagnóstico Abdutivo (IBE) + Refutação Causal de Pearl
    r_abd = mod.diagnose_abductive(
        variables={"server_crash": "bool", "oom": "bool", "dns_fail": "bool", "alert_500": "bool"},
        background_rules={"r1": "Implies(oom, server_crash)", "r2": "Implies(server_crash, alert_500)"},
        observations={"obs1": "alert_500 == True"},
        candidate_causes=[
            {"statement": "Out-of-Memory crash", "formal_expression": "oom == True", "prior": 0.7},
            {"statement": "Unrelated DNS glitch", "formal_expression": "dns_fail == True", "prior": 0.3},
        ],
    )
    assert r_abd["claims"], r_abd
    print(f"[PASS] diagnose_abductive (IBE+Pearl) -> claims={r_abd['claims'][:2]}")

    # 5. Adaptive TTC Budget via Varentropy (ThermodynamicPhaseNavigator)
    ttc_cons = mod.adaptive_ttc_budget([0.98, 0.20, 0.15])
    ttc_unc = mod.adaptive_ttc_budget([0.52, 0.50, 0.49, 0.48])
    assert "quadrant" in ttc_cons and "ttc_policy" in ttc_unc, (ttc_cons, ttc_unc)
    print(f"[PASS] adaptive_ttc_budget -> consensus={ttc_cons['quadrant']}/{ttc_cons['ttc_policy']['mode']}, uncertain={ttc_unc['quadrant']}/{ttc_unc['ttc_policy']['mode']}")

    # 6. Análise multi-arquivo N-hop + Pureza + Verificação Formal Z3 (PROVED vs COUNTEREXAMPLE)
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        (d / "core_math.py").write_text("COEF = 3\ndef scale(v):\n    return v * COEF\n", encoding="utf-8")
        (d / "svc.py").write_text("from core_math import scale\ndef wrap(v):\n    return scale(v) + 1\n", encoding="utf-8")
        main_py = d / "target.py"
        main_py.write_text(
            "from svc import wrap\n"
            "def run_benchmark():\n"
            "    tot = 0\n"
            "    for i in range(1, 40000):\n"
            "        tot += i\n"
            "    return wrap(tot)\n",
            encoding="utf-8",
        )
        ana = mod.analyze(main_py.read_text(encoding="utf-8"), lang="python", target_file=str(main_py), max_depth=3)
        assert len(ana["repo_dependencies"]) == 2 and ana["repo_max_depth"] == 2, ana
        assert ana["repo_symbol_purity"].get("core_math.py:scale") == "PURE", ana["repo_symbol_purity"]
        print(f"[PASS] analyze N-hop -> deps={len(ana['repo_dependencies'])}, depth={ana['repo_max_depth']}, purity={ana['repo_symbol_purity']}")

    base_sum = "def run_benchmark():\n    s = 0\n    for i in range(1, 50000):\n        s += i\n    return s\n"
    v_bad = mod.verify_equivalence(base_sum, "def run_benchmark():\n    return 50000 * 50001 // 2\n")
    v_ok = mod.verify_equivalence(base_sum, "def run_benchmark():\n    return 49999 * 50000 // 2\n")
    assert not v_bad["passed"] and v_bad["formal_status"] == "COUNTEREXAMPLE"
    assert v_ok["passed"] and v_ok["formal_status"] == "PROVED"
    print(f"[PASS] verify_equivalence -> bad={v_bad['formal_status']}, good={v_ok['formal_status']}")

    # 7. Profile Hardware Win32 CPU Cycles
    hw_p = mod.profile_hardware(base_sum)
    assert hw_p["hw"]["ok"] and hw_p["hw"]["cpu_cycles"] > 0, hw_p
    print(f"[PASS] profile_hardware -> backend={hw_p['hw']['backend']}, cpu_cycles={hw_p['hw']['cpu_cycles']:,}")

    # 8. Otimização completa (0 tokens via banco + live via MCTS v2 / Qwen3-0.6B)
    r_bank = mod.optimize(base_sum, lang="python")
    assert r_bank["ok"] and r_bank["tokens_used"] == 0 and r_bank["speedup"] > 1.5, r_bank
    assert r_bank["hw_telemetry"].get("ok") and r_bank["hw_telemetry"].get("cycle_speedup", 0) > 1.0, r_bank["hw_telemetry"]
    print(f"[PASS] optimize (Estágio 1.5) -> {r_bank['speedup']}x, cycle_speedup={r_bank['hw_telemetry']['cycle_speedup']}x, tokens=0")

    dp_src = (
        "def ways(r, c):\n"
        "    if r == 0 or c == 0:\n"
        "        return 1\n"
        "    return ways(r - 1, c) + ways(r, c - 1)\n\n"
        "def run_benchmark():\n"
        "    return ways(11, 11)\n"
    )
    r_live = mod.optimize(dp_src, lang="python")
    assert r_live["ok"] and r_live["stage"] == "universal_mcts_v2" and r_live["speedup"] > 50.0, r_live
    print(
        f"[PASS] optimize (Live MCTS v2 0.6B DP 2D) -> {r_live['speedup']}x, "
        f"cycle_speedup={r_live['hw_telemetry'].get('cycle_speedup')}x, tokens={r_live['tokens_used']}"
    )

    # 9. Smoke CLI JSON (logic + math)
    proc = subprocess.run(
        [sys.executable, r"F:\AetherMind_Universal_Reasoning_Engine\reasoning_api.py",
         "logic", "--vars", "x", "y", "--constraints", "x + y == 14", "x == y + 2"],
        capture_output=True, text=True, timeout=15,
    )
    assert proc.returncode == 0, proc.stderr
    cli_data = json.loads(proc.stdout)
    assert cli_data["status"] == "PROVED" and cli_data["solution"] == {"x": 8, "y": 6}

    proc_m = subprocess.run(
        [sys.executable, r"F:\AetherMind_Universal_Reasoning_Engine\reasoning_api.py",
         "math", "--expr", "x**2 - 9 == 0", "--solve-for", "x"],
        capture_output=True, text=True, timeout=15,
    )
    assert proc_m.returncode == 0, proc_m.stderr
    cli_m = json.loads(proc_m.stdout)
    assert cli_m["ok"] and set(cli_m["solutions"]) == {"-3", "3"}
    print(f"[PASS] CLI JSON -> logic={cli_data['solution']}, math={cli_m['solutions']}")

    # 10. SOTA v4 Smoke Checks (LLVM-Z3 C++, Polyglot, Online DPO, Varentropy Escalation)
    cpp_b = "int transform(int x) { if (x > 10) return (x * 8) ^ 5; return x + 1; }\n"
    cpp_g = "int transform(int x) { return (x > 10) ? ((x << 3) ^ 5) : (x + 1); }\n"
    cpp_bad = "int transform(int x) { if (x > 10) return (x << 2) ^ 5; return x + 1; }\n"
    v_cpp_ok = mod.verify_equivalence(cpp_b, cpp_g, lang="cpp")
    v_cpp_bad = mod.verify_equivalence(cpp_b, cpp_bad, lang="cpp")
    assert v_cpp_ok["passed"] and v_cpp_ok["formal_status"] == "PROVED" and v_cpp_ok.get("backend") == "llvm_z3_bitvec", v_cpp_ok
    assert (not v_cpp_bad["passed"]) and v_cpp_bad["formal_status"] == "COUNTEREXAMPLE", v_cpp_bad
    print(f"[PASS] verify_equivalence(cpp LLVM-Z3) -> ok={v_cpp_ok['formal_status']}, cex={v_cpp_bad['counterexample']}")

    r_js = mod.optimize(
        "let total = 0;\nfor (let i = 1; i <= 80000000; i++) {\n    total += i;\n}\nconsole.log(total);\n",
        lang="js",
    )
    assert r_js["ok"] and r_js["tokens_used"] == 0 and (r_js["speedup"] > 1.2 or r_js["cycle_speedup"] > 1.2), r_js
    print(f"[PASS] optimize(js polyglot) -> {r_js['strategy']} ({r_js['speedup']}x wall / {r_js['cycle_speedup']}x cycles)")

    r_dpo = mod.distill_preferences_dpo(steps=20)
    assert r_dpo["pairs_harvested"] >= 5 and r_dpo["final_loss"] < r_dpo["initial_loss"], r_dpo
    assert r_dpo["final_reward_margin"] > r_dpo["initial_reward_margin"], r_dpo
    print(f"[PASS] distill_preferences_dpo -> pairs={r_dpo['pairs_harvested']}, loss={r_dpo['initial_loss']}->{r_dpo['final_loss']}")

    sum_sq_slow = (
        "def run_benchmark():\n"
        "    total = 0\n"
        "    for i in range(220000):\n"
        "        total += i * i\n"
        "    return total\n"
    )
    r_esc = mod.optimize(
        sum_sq_slow,
        lang="python",
        auto_escalate=True,
        mcts_generations=0,
        initial_candidates=[("off_by_one", "def run_benchmark():\n    return 220000 * 220001 // 2\n")],
    )
    assert r_esc["ok"] and r_esc["stage"] == "autonomy_escalated_v4" and r_esc["speedup"] > 10.0, r_esc
    assert r_esc["autonomy_report"]["formal_status"] == "PROVED" and r_esc["realtime_hw"]["ok"], r_esc
    print(f"[PASS] optimize(auto_escalate=True) -> {r_esc['stage']}, speedup={r_esc['speedup']}x, rt_cycles={r_esc['realtime_hw']['cycle_speedup']}x")

    proc_vn = subprocess.run(
        [sys.executable, r"F:\AetherMind_Universal_Reasoning_Engine\reasoning_api.py", "verify-native", "--lang", "cpp"],
        capture_output=True, text=True, timeout=90,
    )
    assert proc_vn.returncode == 0, proc_vn.stderr
    cli_vn = json.loads(proc_vn.stdout)
    assert cli_vn["passed"] and cli_vn["formal_status"] == "PROVED", cli_vn
    print(f"[PASS] CLI verify-native -> {cli_vn['formal_status']} ({cli_vn['func_name']})")

    # 11. SOTA v5 Smoke Checks (Entropy Decoding, LEAP, SEARCH/REPLACE, PVG, DPO Critic, LLVM-Z3 v2, Ruby, Proxy)
    r_ent = mod.decode_with_entropy("Repeat verbatim: alpha beta gamma", temperature=0.0, max_tokens=20)
    assert r_ent["tokens_used"] > 0 and "phase_quadrant" in r_ent, r_ent
    print(f"[PASS] decode_with_entropy -> quadrant={r_ent['phase_quadrant']}, H={r_ent['mean_entropy']}, V={r_ent['mean_varentropy']}")

    r_leap = mod.extract_leap_principles(lang="python", tags=["dp_overlapping_subproblems"])
    assert r_leap["trajectories_harvested"] >= 1 and "<LEAP_PRINCIPLES>" in r_leap["principles_block"], r_leap
    print(f"[PASS] extract_leap_principles -> harvested={r_leap['trajectories_harvested']}, low={len(r_leap['low_level_principles'])}")

    diff_txt = (
        "<<<<<<< SEARCH\n"
        "    s = 0\n"
        "    for i in range(1, 50000):\n"
        "        s += i\n"
        "    return s\n"
        "=======\n"
        "    return 49999 * 50000 // 2\n"
        ">>>>>>> REPLACE\n"
    )
    r_diff = mod.apply_search_replace_evolve(base_sum, diff_txt, lang="python", check_novelty=True)
    assert r_diff["ok"] and r_diff["applied_hunks"] == 1 and r_diff["novelty"]["is_novel"], r_diff
    print(f"[PASS] apply_search_replace_evolve -> hunks={r_diff['applied_hunks']}, novelty_dist={r_diff['novelty']['distance']}")

    pvg_base = "def count_even(n):\n    if n < 0:\n        return 0\n    return sum(1 for i in range(n + 1) if i % 2 == 0)\n"
    pvg_bug = "def count_even(n):\n    if n <= 0:\n        return 0\n    return (n // 2) + 1\n"
    pvg_ok = "def count_even(n):\n    if n < 0:\n        return 0\n    return (n // 2) + 1\n"
    r_pvg_bad = mod.run_adversarial_pvg(pvg_base, pvg_bug)
    r_pvg_good = mod.run_adversarial_pvg(pvg_base, pvg_ok)
    assert (not r_pvg_bad["passed"]) and r_pvg_good["passed"], (r_pvg_bad, r_pvg_good)
    print(f"[PASS] run_adversarial_pvg -> bug_caught={len(r_pvg_bad['adversarial_counterexamples'])}, ok_score={r_pvg_good['robustness_score']}")

    r_critic = mod.score_with_dpo_critic(
        prompt="[python] Substituir loop O(N) por fórmula fechada O(1).",
        candidate_code="def run_benchmark():\n    return 49999 * 50000 // 2\n# PROVED Z3",
        base_code=base_sum,
    )
    assert r_critic["score_delta"] > 0.0, r_critic
    print(f"[PASS] score_with_dpo_critic -> score_delta={r_critic['score_delta']}")

    cpp_arr_base = "int sum4(const int* a) { int s = 0; for (int i = 0; i < 4; ++i) s += a[i]; return s; }\n"
    cpp_arr_ok = "int sum4(const int* a) { return a[0] + a[1] + a[2] + a[3]; }\n"
    cpp_arr_bad = "int sum4(const int* a) { return a[0] + a[1] + a[2] + a[2]; }\n"
    v_arr_ok = mod.verify_equivalence(cpp_arr_base, cpp_arr_ok, lang="cpp")
    v_arr_bad = mod.verify_equivalence(cpp_arr_base, cpp_arr_bad, lang="cpp")
    assert v_arr_ok["passed"] and v_arr_ok["formal_status"] == "PROVED", v_arr_ok
    assert (not v_arr_bad["passed"]) and v_arr_bad["formal_status"] == "COUNTEREXAMPLE", v_arr_bad
    print(f"[PASS] verify_equivalence(cpp LLVM-Z3 v2 array) -> ok={v_arr_ok['formal_status']}, cex={v_arr_bad['counterexample']}")

    r_ruby = mod.optimize("total = 0\n(0...100).each { |i| total += i }\nputs total\n", lang="ruby")
    assert r_ruby["ok"] is False and r_ruby["stage"] == "runtime_missing", r_ruby
    print(f"[PASS] optimize(ruby) -> honest status={r_ruby['stage']} ({r_ruby['detail']})")

    proc_px = subprocess.run(
        [sys.executable, r"F:\AetherMind_Universal_Reasoning_Engine\reasoning_api.py", "proxy", "--smoke-test"],
        capture_output=True, text=True, timeout=90,
    )
    assert proc_px.returncode == 0, proc_px.stderr
    cli_px = json.loads(proc_px.stdout)
    assert cli_px["ok"] and cli_px["verify_status"] == "PROVED", cli_px
    print(f"[PASS] CLI proxy --smoke-test -> service={cli_px['health_service']}, verify={cli_px['verify_status']}")

    print("\n=== REASONING_API v5 PLUG-IN 100% VALIDADO ===")
    return 0


if __name__ == "__main__":
    sys.exit(main())
