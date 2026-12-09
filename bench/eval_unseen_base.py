"""
Generate & cache baseline on UNSEEN dev split (gsm8k_train offset=40, n=40):
  - M0_greedy_raw: greedy non-thinking single CoT
  - R8_base: Re2 + Thinking (1024->1792) + Symbolic Grounded StepVerifier
Saves raw candidate texts + reasoning + finish_reason for isolated area ablation.
"""

import json
import os
import sys
import time
from fractions import Fraction

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)

from bench.gsm8k_bench import load_split, mcnemar_p, wilson  # noqa: E402
from reasoning.llm import LLM  # noqa: E402
from reasoning.verified_sampler import COT_SYSTEM, VerifiedSampler  # noqa: E402
from reasoning.verifiers import extract_answer  # noqa: E402

OUT_PATH = os.path.join(ROOT, "bench", "runs", "cache_dev_unseen40_base.jsonl")
SUMM_PATH = os.path.join(ROOT, "bench", "runs", "dev_unseen40_base_summary.json")


def main():
    items = load_split("dev", 40, offset=40)
    done = {}
    if os.path.exists(OUT_PATH):
        for l in open(OUT_PATH, encoding="utf-8"):
            r = json.loads(l)
            done[r["idx"]] = r

    llm_raw = LLM(enable_thinking=False)
    sampler = VerifiedSampler(llm=LLM(enable_thinking=True), use_hippocampus=False)

    todo = [it for it in items if it["idx"] not in done]
    print(f"[unseen40_base] total={len(items)} cached={len(done)} todo={len(todo)}", flush=True)
    t0 = time.time()

    with open(OUT_PATH, "a", encoding="utf-8") as fh:
        for i, it in enumerate(todo, 1):
            tq = time.perf_counter()
            g = llm_raw.chat(
                [{"role": "system", "content": COT_SYSTEM}, {"role": "user", "content": it["question"]}],
                temperature=0.0, max_tokens=256,
            )
            res = sampler.solve(it["question"])
            dt = round(time.perf_counter() - tq, 2)
            gold = Fraction(it["gold"])
            g_ans = extract_answer(g.text)
            ans = res["answer"]
            row = {
                "idx": it["idx"],
                "question": it["question"],
                "gold": it["gold"],
                "greedy": {"text": g.text, "ans": None if g_ans is None else str(g_ans), "ok": g_ans is not None and g_ans == gold, "ct": g.completion_tokens},
                "r8_ans": None if ans is None else str(ans),
                "r8_ok": ans is not None and ans == gold,
                "tally": res["tally"],
                "trace": res["trace"],
                "latency_s": dt,
                "cots": [
                    {
                        "text": c.text,
                        "reasoning": c.reasoning,
                        "finish_reason": c.finish_reason,
                        "ct": c.completion_tokens,
                        "ans": None if c.answer is None else str(c.answer),
                        "weight": c.weight,
                        "ver": c.verified,
                        "fail": c.failed,
                    }
                    for c in res["candidates"]
                ],
            }
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            fh.flush()
            done[it["idx"]] = row
            if i % 5 == 0 or i == len(todo):
                g_ok = sum(1 for r in done.values() if r["greedy"]["ok"])
                r8_ok = sum(1 for r in done.values() if r["r8_ok"])
                el = time.time() - t0
                print(f"[unseen40_base] {len(done)}/40 greedy={g_ok}/{len(done)} r8={r8_ok}/{len(done)} ({100*r8_ok/len(done):.1f}%) {el:.0f}s eta {el/i*(len(todo)-i):.0f}s", flush=True)

    n = len(items)
    g_ok = sum(1 for it in items if done[it["idx"]]["greedy"]["ok"])
    r8_ok = sum(1 for it in items if done[it["idx"]]["r8_ok"])
    b = sum(1 for it in items if done[it["idx"]]["r8_ok"] and not done[it["idx"]]["greedy"]["ok"])
    c_ = sum(1 for it in items if not done[it["idx"]]["r8_ok"] and done[it["idx"]]["greedy"]["ok"])
    lo, hi = wilson(r8_ok, n)
    misses = [it["idx"] for it in items if not done[it["idx"]]["r8_ok"]]
    summ = {
        "n": n,
        "M0_greedy": {"correct": g_ok, "acc": g_ok / n},
        "R8_base": {"correct": r8_ok, "acc": r8_ok / n, "ci95": [lo, hi], "wins_vs_M0": b, "losses_vs_M0": c_, "p": mcnemar_p(b, c_), "misses": misses},
    }
    with open(SUMM_PATH, "w", encoding="utf-8") as sf:
        json.dump(summ, sf, indent=2)
    print(f"=== UNSEEN40 BASE: M0={g_ok}/40 ({100*g_ok/n:.1f}%) -> R8={r8_ok}/40 ({100*r8_ok/n:.1f}%) CI[{100*lo:.1f},{100*hi:.1f}] | +{b} -{c_} p={mcnemar_p(b, c_):.6f} | misses={misses} ===", flush=True)


if __name__ == "__main__":
    main()
