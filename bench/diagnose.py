import json, os, sys
from collections import Counter
from fractions import Fraction

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)

from reasoning.verifiers import extract_answer
from reasoning.verified_sampler import Weights, score_cot, score_pot, Candidate, plain_vote, vote

path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "bench", "runs", "cache_dev_dev40.jsonl")
recs = [json.loads(l) for l in open(path, encoding="utf-8")]
w = Weights()
pot_reasons = Counter()
pot_ok_correct = 0
pot_ok_wrong = 0
oracle_cot = 0
oracle_pot = 0
oracle_any = 0
cot_fail_correct = 0
cot_fail_wrong = 0
cot_clean_correct = 0
cot_clean_wrong = 0

for rec in recs:
    gold = Fraction(rec["gold"])
    cots = [score_cot(Candidate("cot", d["text"], extract_answer(d["text"])), w) for d in rec["cot"]]
    pots = [score_pot(d["text"], w) for d in rec["pot"]]
    if any(c.answer == gold for c in cots):
        oracle_cot += 1
    if any(p.answer == gold for p in pots):
        oracle_pot += 1
    if any(c.answer == gold for c in cots + pots):
        oracle_any += 1
    for c in cots:
        if c.answer is not None:
            if c.failed > 0:
                if c.answer == gold:
                    cot_fail_correct += 1
                else:
                    cot_fail_wrong += 1
            elif c.verified > 0:
                if c.answer == gold:
                    cot_clean_correct += 1
                else:
                    cot_clean_wrong += 1
    for p in pots:
        pot_reasons[p.note[:40]] += 1
        if p.weight > 0:
            if p.answer == gold:
                pot_ok_correct += 1
            else:
                pot_ok_wrong += 1
    m1 = plain_vote(cots) == gold
    p1 = vote(cots)[0] == gold
    if m1 != p1:
        print(f"DIFF idx={rec['idx']} gold={gold} M1={plain_vote(cots)} P1={vote(cots)[0]}")
        for i, c in enumerate(cots):
            print(f"  cot{i}: ans={c.answer} ver={c.verified} fail={c.failed} w={c.weight} fails={c.failures[:2]}")

n = len(recs)
print(f"Oracle cot: {oracle_cot}/{n} | pot: {oracle_pot}/{n} | any: {oracle_any}/{n}")
print(f"CoT clean -> ok:{cot_clean_correct} wrong:{cot_clean_wrong} (prec={cot_clean_correct/max(1,cot_clean_correct+cot_clean_wrong):.2%})")
print(f"CoT fail  -> ok:{cot_fail_correct} wrong:{cot_fail_wrong} (prec={cot_fail_correct/max(1,cot_fail_correct+cot_fail_wrong):.2%})")
print(f"PoT ok    -> ok:{pot_ok_correct} wrong:{pot_ok_wrong} (prec={pot_ok_correct/max(1,pot_ok_correct+pot_ok_wrong):.2%})")
print("PoT notes:", pot_reasons.most_common(12))
