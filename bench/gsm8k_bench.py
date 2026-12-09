"""
GSM8K A/B harness: tiny local LLM with and without the AetherMind verification layer.

  gen  : sample once, cache every raw generation (greedy + K CoT + K PoT) -> reproducible, replayable
  eval : replay the SAME cached samples through each aggregation mode (equal-sample fairness),
         write per-question logs + summary with Wilson CI and paired McNemar tests.

DEV (tuning) uses GSM8K *train*; the sealed TEST sample is drawn from GSM8K *test* with a fixed seed.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import random
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from fractions import Fraction
from typing import Any, Dict, List, Optional

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)

from reasoning.llm import LLM  # noqa: E402
from reasoning.verified_sampler import (COT_SYSTEM, POT_SYSTEM, Candidate, Weights, deepconf_vote,  # noqa: E402
                                        plain_vote, repair_prompt, score_cot, score_pot, vote)
from reasoning.verifiers import extract_answer  # noqa: E402

DATA = r"F:\AetherMind_LLM\data"
OUT = os.path.join(ROOT, "bench", "runs")
os.makedirs(OUT, exist_ok=True)


def load_split(split: str, n: int, seed: int = 1234, offset: int = 0) -> List[Dict[str, Any]]:
    fn = {"dev": "gsm8k_train.jsonl", "test": "gsm8k_test.jsonl"}[split]
    rows = [json.loads(l) for l in open(os.path.join(DATA, fn), encoding="utf-8")]
    rnd = random.Random(seed + (0 if split == "test" else 1))
    idx = list(range(len(rows)))
    rnd.shuffle(idx)
    out = []
    for i in idx[offset:offset + n]:
        gold = Fraction(rows[i]["answer"].split("####")[-1].strip().replace(",", ""))
        out.append({"idx": i, "question": rows[i]["question"], "gold": str(gold)})
    return out


# ----------------------------------------------------------------------------- gen
def gen_one(llm: LLM, item: Dict[str, Any], kcot: int, kpot: int, temp: float, max_tokens: int,
            pool: ThreadPoolExecutor, re2: bool = False, top_logprobs: int = 5):
    q = item["question"]
    if re2:
        q = f"{q}\nRead the question again: {q}"
    cot_msgs = [{"role": "system", "content": COT_SYSTEM}, {"role": "user", "content": q}]
    pot_msgs = [{"role": "system", "content": POT_SYSTEM}, {"role": "user", "content": q}]
    jobs = {"greedy": pool.submit(llm.chat, cot_msgs, 0.0, max_tokens, 0.95, None, top_logprobs)}
    for i in range(kcot):
        jobs[f"cot{i}"] = pool.submit(llm.chat, cot_msgs, temp, max_tokens, 0.95, 100 + i, top_logprobs)
    for i in range(kpot):
        jobs[f"pot{i}"] = pool.submit(llm.chat, pot_msgs, temp, max_tokens, 0.95, 900 + i, top_logprobs)
    rec = {**item, "cot": [], "pot": []}
    for k, f in jobs.items():
        r = f.result()
        d = {"text": r.text, "ct": r.completion_tokens, "pt": r.prompt_tokens, "lat": round(r.latency_s, 3),
             "fin": r.finish_reason}
        if r.conf:
            d["conf"] = r.conf
        if k == "greedy":
            rec["greedy"] = d
        elif k.startswith("cot"):
            rec["cot"].append(d)
        else:
            rec["pot"].append(d)
    return rec


def cmd_gen(a):
    items = load_split(a.split, a.n)
    path = os.path.join(OUT, f"cache_{a.split}_{a.tag}.jsonl")
    done = set()
    if os.path.exists(path):
        done = {json.loads(l)["idx"] for l in open(path, encoding="utf-8")}
    llm = LLM(base_url=a.url, enable_thinking=a.thinking)
    t0 = time.time()
    todo = [it for it in items if it["idx"] not in done]
    print(f"[gen] split={a.split} total={len(items)} cached={len(done)} todo={len(todo)} re2={a.re2} lp={a.top_logprobs} think={a.thinking}", flush=True)
    with ThreadPoolExecutor(a.workers) as pool, open(path, "a", encoding="utf-8") as fh:
        # sample-level parallelism lives in `pool`; questions are processed sequentially to bound load
        for n_done, it in enumerate(todo, 1):
            rec = gen_one(llm, it, a.kcot, a.kpot, a.temp, a.max_tokens, pool, re2=a.re2, top_logprobs=a.top_logprobs)
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            fh.flush()
            if n_done % 5 == 0 or n_done == len(todo):
                el = time.time() - t0
                print(f"[gen] {n_done}/{len(todo)}  {el:.0f}s  eta {el / n_done * (len(todo) - n_done):.0f}s", flush=True)


# ----------------------------------------------------------------------------- eval
def wilson(k: int, n: int, z: float = 1.96):
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    s = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((c - s) / d, (c + s) / d)


def mcnemar_p(b: int, c: int) -> float:
    """Exact two-sided binomial McNemar on discordant pairs."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    p = sum(math.comb(n, i) for i in range(0, k + 1)) / 2 ** n
    return min(1.0, 2 * p)


def build_cands(rec: Dict[str, Any], w: Weights, kcot: int, kpot: int):
    cot = [score_cot(Candidate("cot", d["text"], extract_answer(d["text"]), completion_tokens=d["ct"],
                               conf=d.get("conf")), w)
           for d in rec["cot"][:kcot]]
    pot = []
    for d in rec["pot"][:kpot]:
        p = score_pot(d["text"], w, d["ct"])
        p.conf = d.get("conf")
        pot.append(p)
    return cot, pot


def tok(rec, kcot, kpot, greedy=False):
    t = rec["greedy"]["ct"] if greedy else 0
    return t + sum(d["ct"] for d in rec["cot"][:kcot]) + sum(d["ct"] for d in rec["pot"][:kpot])


def eval_modes(recs: List[Dict[str, Any]], w: Weights, K: int):
    modes = {}
    per_q = []
    for rec in recs:
        gold = Fraction(rec["gold"])
        res: Dict[str, Optional[Fraction]] = {}
        toks: Dict[str, int] = {}
        g = extract_answer(rec["greedy"]["text"])
        res["M0 greedy CoT (baseline)"], toks["M0 greedy CoT (baseline)"] = g, rec["greedy"]["ct"]
        cot, pot = build_cands(rec, w, K, K)
        # --- controls without our project: plain self-consistency, same / double sample budget
        res[f"M1 SC plain vote cot{K}"] = plain_vote(cot)
        toks[f"M1 SC plain vote cot{K}"] = tok(rec, K, 0)
        cot2, _ = build_cands(rec, w, 2 * K, 0)
        res[f"M2 SC plain vote cot{2 * K}"] = plain_vote(cot2)
        toks[f"M2 SC plain vote cot{2 * K}"] = tok(rec, 2 * K, 0)
        # --- with our project (verifiers)
        res[f"P1 verified vote cot{K} (StepVerifier)"] = vote(cot)[0]
        toks[f"P1 verified vote cot{K} (StepVerifier)"] = tok(rec, K, 0)
        res[f"P2 PoT sieve+exec vote pot{K}"] = plain_vote([c for c in pot if c.weight > 0])
        toks[f"P2 PoT sieve+exec vote pot{K}"] = tok(rec, 0, K)
        res[f"P3 verified cot{K}+pot{K}"] = vote(cot + pot)[0]
        toks[f"P3 verified cot{K}+pot{K}"] = tok(rec, K, K)
        res[f"M3 control plain cot{K}+pot{K}"] = plain_vote(cot + [c for c in pot if c.weight > 0])
        toks[f"M3 control plain cot{K}+pot{K}"] = tok(rec, K, K)
        if any(c.conf for c in cot):
            res[f"P_DC60 DeepConf top60 cot{K}"] = deepconf_vote(cot, "min_win_conf", 0.6, use_verifier=False)[0]
            toks[f"P_DC60 DeepConf top60 cot{K}"] = tok(rec, K, 0)
            res[f"P_DC60V DeepConf+StepVer cot{K}"] = deepconf_vote(cot, "min_win_conf", 0.6, use_verifier=True)[0]
            toks[f"P_DC60V DeepConf+StepVer cot{K}"] = tok(rec, K, 0)
            res[f"P_DCT DeepConf tail60+Ver cot{K}"] = deepconf_vote(cot, "tail_conf", 0.6, use_verifier=True)[0]
            toks[f"P_DCT DeepConf tail60+Ver cot{K}"] = tok(rec, K, 0)
        # repair results are attached by cmd_repair (cached under rec['repair'])
        if "repair" in rec:
            rc = []
            for d in rec["repair"]:
                n = Candidate("repair", d["text"], extract_answer(d["text"]), completion_tokens=d["ct"])
                score_cot(n, w)
                if n.failed == 0 and n.answer is not None:
                    n.weight = w.repaired_clean
                rc.append(n)
            res[f"P4 verified cot{K} + repair"] = vote(cot + rc)[0]
            toks[f"P4 verified cot{K} + repair"] = tok(rec, K, 0) + sum(d["ct"] for d in rec["repair"])
            res[f"P5 verified cot{K}+pot{K} + repair"] = vote(cot + pot + rc)[0]
            toks[f"P5 verified cot{K}+pot{K} + repair"] = tok(rec, K, K) + sum(d["ct"] for d in rec["repair"])
        row = {"idx": rec["idx"], "gold": str(gold), "modes": {}}
        for m, a in res.items():
            row["modes"][m] = {"ans": None if a is None else str(a), "ok": a is not None and a == gold, "tokens": toks[m]}
        row["cot_answers"] = [None if c.answer is None else str(c.answer) for c in cot]
        row["cot_step_report"] = [(c.verified, c.failed) for c in cot]
        row["pot_notes"] = [(None if c.answer is None else str(c.answer), c.note) for c in pot]
        per_q.append(row)
    return per_q


def summarize(per_q, base="M0 greedy CoT (baseline)"):
    modes = list(per_q[0]["modes"].keys())
    n = len(per_q)
    lines = []
    summ = {}
    for m in modes:
        k = sum(r["modes"][m]["ok"] for r in per_q)
        lo, hi = wilson(k, n)
        toks = sum(r["modes"][m]["tokens"] for r in per_q) / n
        b = sum(1 for r in per_q if r["modes"][m]["ok"] and not r["modes"][base]["ok"])
        c = sum(1 for r in per_q if (not r["modes"][m]["ok"]) and r["modes"][base]["ok"])
        summ[m] = {"correct": k, "n": n, "acc": k / n, "ci95": [lo, hi], "avg_tokens": toks,
                   "wins_vs_base": b, "losses_vs_base": c, "p_vs_base": mcnemar_p(b, c)}
        lines.append(f"{m:<42} {k:>4}/{n:<4} {100 * k / n:5.1f}%  CI[{100 * lo:4.1f},{100 * hi:4.1f}]  "
                     f"tok/q {toks:7.0f}  +{b:<3}-{c:<3} p={mcnemar_p(b, c):.4f}")
    return summ, lines


def cmd_eval(a):
    path = os.path.join(OUT, f"cache_{a.split}_{a.tag}.jsonl")
    recs = [json.loads(l) for l in open(path, encoding="utf-8")]
    w = Weights()
    per_q = eval_modes(recs, w, a.k)
    summ, lines = summarize(per_q)
    hdr = f"=== GSM8K {a.split} n={len(recs)} tag={a.tag} K={a.k} ==="
    print(hdr)
    print("\n".join(lines))
    stem = os.path.join(OUT, f"eval_{a.split}_{a.tag}")
    with open(stem + "_perq.jsonl", "w", encoding="utf-8") as f:
        for r in per_q:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    with open(stem + "_summary.json", "w", encoding="utf-8") as sf:
        json.dump({"header": hdr, "summary": summ, "weights": w.__dict__}, sf, indent=2)
    open(stem + "_table.txt", "w", encoding="utf-8").write(hdr + "\n" + "\n".join(lines) + "\n")


def cmd_repair(a):
    """Generate repair rounds only where the verifier found wrong arithmetic (cached, extra budget counted)."""
    path = os.path.join(OUT, f"cache_{a.split}_{a.tag}.jsonl")
    recs = [json.loads(l) for l in open(path, encoding="utf-8")]
    llm = LLM(base_url=a.url)
    w = Weights()
    t0 = time.time()
    with ThreadPoolExecutor(a.workers) as pool:
        for n_done, rec in enumerate(recs, 1):
            if "repair" in rec:
                continue
            cot, _ = build_cands(rec, w, a.k, 0)
            bad = [c for c in cot if c.failed > 0 and c.answer is not None][:4]
            futs = [pool.submit(llm.chat, repair_prompt(rec["question"], c.text, c.failures), 0.4, a.max_tokens)
                    for c in bad]
            rec["repair"] = [{"text": f.result().text, "ct": f.result().completion_tokens} for f in futs]
            if n_done % 10 == 0:
                print(f"[repair] {n_done}/{len(recs)} {time.time() - t0:.0f}s", flush=True)
    with open(path, "w", encoding="utf-8") as fh:
        for rec in recs:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    for name in ("gen", "eval", "repair"):
        p = sp.add_parser(name)
        p.add_argument("--split", default="dev")
        p.add_argument("--n", type=int, default=100)
        p.add_argument("--tag", default="v1")
        p.add_argument("--url", default="http://127.0.0.1:8088/v1")
        p.add_argument("--kcot", type=int, default=16)
        p.add_argument("--kpot", type=int, default=8)
        p.add_argument("--k", type=int, default=8)
        p.add_argument("--temp", type=float, default=0.7)
        p.add_argument("--max-tokens", dest="max_tokens", type=int, default=512)
        p.add_argument("--workers", type=int, default=16)
        p.add_argument("--re2", action="store_true")
        p.add_argument("--thinking", action="store_true")
        p.add_argument("--top-logprobs", dest="top_logprobs", type=int, default=5)
    args = ap.parse_args()
    {"gen": cmd_gen, "eval": cmd_eval, "repair": cmd_repair}[args.cmd](args)
