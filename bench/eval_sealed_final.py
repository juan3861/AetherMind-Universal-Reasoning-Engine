"""
Final out-of-sample evaluation of the winning Round 3 pipeline
(Re2 + Thinking + Adaptive 1792-token Escalation + StepVerifier)
on the 60 SEALED GSM8K test questions (same indices as cache_test_test60.jsonl).
"""

import json
import math
import os
import sys
import time
from fractions import Fraction

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)

from bench.gsm8k_bench import load_split, mcnemar_p, wilson  # noqa: E402
from reasoning.llm import LLM  # noqa: E402
from reasoning.verified_sampler import VerifiedSampler  # noqa: E402
from reasoning.verifiers import extract_answer  # noqa: E402

OUT_PATH = os.path.join(ROOT, "bench", "runs", "sealed_test60_final.jsonl")
SUMM_PATH = os.path.join(ROOT, "bench", "runs", "sealed_test60_final_summary.json")


def main():
    items = load_split("test", 60)
    done = {}
    if os.path.exists(OUT_PATH):
        for l in open(OUT_PATH, encoding="utf-8"):
            r = json.loads(l)
            done[r["idx"]] = r

    base_map = {r["idx"]: r for r in (json.loads(l) for l in open(os.path.join(ROOT, "bench", "runs", "cache_test_test60.jsonl"), encoding="utf-8"))}

    sampler = VerifiedSampler(
        llm=LLM(enable_thinking=True),
        n_cot=6, n_pot=0, repair_rounds=0, workers=8,
        temperature=0.6, max_tokens=1024, escalate_tokens=1792, use_re2=True, enable_thinking=True,
    )

    t0 = time.time()
    todo = [it for it in items if it["idx"] not in done]
    print(f"[sealed_final] total={len(items)} cached={len(done)} todo={len(todo)}", flush=True)

    with open(OUT_PATH, "a", encoding="utf-8") as fh:
        for i, it in enumerate(todo, 1):
            t_q = time.perf_counter()
            res = sampler.solve(it["question"])
            dt = round(time.perf_counter() - t_q, 2)
            gold = Fraction(it["gold"])
            ans = res["answer"]
            ok = ans is not None and ans == gold
            toks = sum(c.completion_tokens for c in res["candidates"])
            row = {
                "idx": it["idx"],
                "gold": it["gold"],
                "ans": None if ans is None else str(ans),
                "ok": ok,
                "tokens": toks,
                "latency_s": dt,
                "tally": res["tally"],
                "trace": res["trace"],
            }
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            fh.flush()
            done[it["idx"]] = row
            if i % 5 == 0 or i == len(todo):
                cur_ok = sum(1 for r in done.values() if r["ok"])
                el = time.time() - t0
                print(f"[sealed_final] {len(done)}/60 ok={cur_ok}/{len(done)} ({100*cur_ok/len(done):.1f}%) {el:.0f}s eta {el/i*(len(todo)-i):.0f}s", flush=True)

    # Final comparison against sealed baseline (M0 greedy & M1 SC non-thinking)
    n = len(items)
    final_ok = sum(1 for it in items if done[it["idx"]]["ok"])
    m0_ok = 0
    b_m0 = c_m0 = 0
    for it in items:
        idx = it["idx"]
        gold = Fraction(it["gold"])
        g = extract_answer(base_map[idx]["greedy"]["text"])
        g_ok = g is not None and g == gold
        if g_ok:
            m0_ok += 1
        f_ok = done[idx]["ok"]
        if f_ok and not g_ok:
            b_m0 += 1
        elif g_ok and not f_ok:
            c_m0 += 1

    lo, hi = wilson(final_ok, n)
    avg_tok = sum(done[it["idx"]]["tokens"] for it in items) / n
    summary = {
        "n": n,
        "M0_greedy_raw": {"correct": m0_ok, "acc": m0_ok / n},
        "FINAL_re2_think_esc_ver": {
            "correct": final_ok, "acc": final_ok / n, "ci95": [lo, hi],
            "avg_tokens": round(avg_tok, 1),
            "wins_vs_M0": b_m0, "losses_vs_M0": c_m0, "p_vs_M0": mcnemar_p(b_m0, c_m0),
        },
    }
    with open(SUMM_PATH, "w", encoding="utf-8") as sf:
        json.dump(summary, sf, indent=2)
    print(f"=== SEALED TEST60 FINAL: {final_ok}/{n} ({100*final_ok/n:.1f}%) CI[{100*lo:.1f},{100*hi:.1f}] vs M0 {m0_ok}/{n} ({100*m0_ok/n:.1f}%) | +{b_m0} -{c_m0} p={mcnemar_p(b_m0, c_m0):.6f} ===", flush=True)


if __name__ == "__main__":
    main()
