"""
Generic dev40 hill-climbing round evaluator with incremental checkpointing and McNemar vs R3 (34/40).
"""

import argparse
import importlib
import json
import os
import sys
import time
from fractions import Fraction

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)

from bench.gsm8k_bench import load_split, mcnemar_p, wilson  # noqa: E402
from reasoning.llm import LLM  # noqa: E402
from reasoning.verified_sampler import VerifiedSampler  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", required=True)
    ap.add_argument("--split", default="dev")
    ap.add_argument("--n", type=int, default=40)
    ap.add_argument("--offset", type=int, default=0)
    ap.add_argument("--kwargs", default="{}", help="JSON dict of VerifiedSampler kwargs")
    ap.add_argument("--solver", default="", help="Optional module:callable override taking (question, sampler) -> result dict")
    args = ap.parse_args()

    items = load_split(args.split, args.n, offset=args.offset)
    out_path = os.path.join(ROOT, "bench", "runs", f"{args.split}{args.n}_{args.tag}.jsonl")
    done = {}
    if os.path.exists(out_path):
        for l in open(out_path, encoding="utf-8"):
            r = json.loads(l)
            done[r["idx"]] = r

    skwargs = json.loads(args.kwargs)
    enable_thinking = bool(skwargs.pop("enable_thinking", True))
    llm = LLM(enable_thinking=enable_thinking)
    sampler = VerifiedSampler(llm=llm, enable_thinking=enable_thinking, **skwargs)

    solve_fn = None
    if args.solver:
        mod_name, fn_name = args.solver.split(":", 1)
        solve_fn = getattr(importlib.import_module(mod_name), fn_name)

    todo = [it for it in items if it["idx"] not in done]
    print(f"[{args.tag}] split={args.split}{args.n} cached={len(done)} todo={len(todo)} kwargs={skwargs}", flush=True)
    t0 = time.time()

    with open(out_path, "a", encoding="utf-8") as fh:
        for i, it in enumerate(todo, 1):
            tq = time.perf_counter()
            res = solve_fn(it["question"], sampler) if solve_fn else sampler.solve(it["question"])
            dt = round(time.perf_counter() - tq, 2)
            gold = Fraction(it["gold"])
            ans = res["answer"]
            ok = ans is not None and ans == gold
            toks = sum(c.completion_tokens for c in res.get("candidates", [])) + int(res.get("extra_tokens", 0))
            row = {
                "idx": it["idx"],
                "gold": it["gold"],
                "ans": None if ans is None else str(ans),
                "ok": ok,
                "tokens": toks,
                "latency_s": dt,
                "tally": res.get("tally", {}),
                "trace": res.get("trace", []),
                "cand_answers": [None if c.answer is None else str(c.answer) for c in res.get("candidates", [])],
                "cand_weights": [c.weight for c in res.get("candidates", [])],
            }
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            fh.flush()
            done[it["idx"]] = row
            if i % 5 == 0 or i == len(todo):
                cur_ok = sum(1 for r in done.values() if r["ok"])
                el = time.time() - t0
                print(f"[{args.tag}] {len(done)}/{len(items)} ok={cur_ok}/{len(done)} ({100*cur_ok/len(done):.1f}%) {el:.0f}s eta {el/i*(len(todo)-i):.0f}s", flush=True)

    n = len(items)
    cur_ok = sum(1 for it in items if done[it["idx"]]["ok"])
    lo, hi = wilson(cur_ok, n)
    avg_tok = sum(done[it["idx"]]["tokens"] for it in items) / n
    avg_lat = sum(done[it["idx"]]["latency_s"] for it in items) / n

    # Compare vs R3 baseline (34/40) when running dev40
    r3_path = os.path.join(ROOT, "bench", "runs", "eval_dev_dev40_r3_perq.jsonl")
    vs_msg = ""
    if args.split == "dev" and args.n == 40 and os.path.exists(r3_path):
        r3 = {json.loads(l)["idx"]: json.loads(l)["modes"]["P1 verified vote cot6 (StepVerifier)"]["ok"]
              for l in open(r3_path, encoding="utf-8")}
        wins = [it["idx"] for it in items if done[it["idx"]]["ok"] and not r3.get(it["idx"], False)]
        losses = [it["idx"] for it in items if not done[it["idx"]]["ok"] and r3.get(it["idx"], False)]
        p = mcnemar_p(len(wins), len(losses))
        vs_msg = f" | vs R3(34/40): +{len(wins)} {wins} -{len(losses)} {losses} p={p:.4f}"

    summary = {
        "tag": args.tag,
        "split": f"{args.split}{args.n}",
        "correct": cur_ok,
        "n": n,
        "acc": cur_ok / n,
        "ci95": [lo, hi],
        "avg_tokens": round(avg_tok, 1),
        "avg_latency_s": round(avg_lat, 2),
        "misses": [it["idx"] for it in items if not done[it["idx"]]["ok"]],
    }
    summ_path = os.path.join(ROOT, "bench", "runs", f"{args.split}{args.n}_{args.tag}_summary.json")
    with open(summ_path, "w", encoding="utf-8") as sf:
        json.dump(summary, sf, indent=2)
    print(f"=== {args.tag}: {cur_ok}/{n} ({100*cur_ok/n:.1f}%) CI[{100*lo:.1f},{100*hi:.1f}] tok/q={avg_tok:.0f} lat/q={avg_lat:.1f}s{vs_msg} | misses={summary['misses']} ===", flush=True)


if __name__ == "__main__":
    main()
