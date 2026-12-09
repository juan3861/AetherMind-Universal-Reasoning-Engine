"""
Verified self-consistency engine (the *real* deliberative path).

Pipeline (all verification is exact and LLM-free):
  1. sample CoT candidates and Program-of-Thought candidates from the upstream LLM
  2. StepVerifier checks every written equality; PoT code goes through the AST sieve + sandbox
  3. optional repair round: verifier errors are fed back as a textual gradient
  4. verifier-weighted vote selects the answer
"""

from __future__ import annotations

from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Any, Dict, List, Optional, Tuple

from .llm import LLM
from .verifiers import extract_answer, extract_code, run_program, verify_steps
from memory.hippocampal_graph import HippocampalGraphMemory

COT_SYSTEM = ("You are a careful math solver. Solve the problem step by step. Write every calculation "
              "explicitly as 'a op b = c'. End with a final line of the form 'Answer: <number>'.")
LEAP_SYSTEM = (
    "You are a careful math solver. A previous attempt got stuck overthinking or misreading a constraint. "
    "Apply these general word-problem principles (LEAP):\n"
    "1. Subset vs Total: Check exactly WHICH subset of items or people a sale or share applies to "
    "(e.g., if someone buys 1 item for herself and 2 for friends and sells to her friends, she sells 2 items, not 3; "
    "if 5 family members split a cost equally, divide total cost by 5 first).\n"
    "2. Total vs Per-Unit: When asked for the total units across N items (e.g., total blocks across 20 dogs), "
    "subtract all fixed per-item fees (N * start_fee) from the target revenue and divide by the per-unit rate; "
    "do not divide by N again.\n"
    "3. Cumulative Distance: For sequential movements toward a target that land X units beyond the target, "
    "sum the forward distances (d1 + d2) and subtract the overshoot X: target = d1 + d2 - X.\n"
    "Solve concisely step by step as 'a op b = c' and end with 'Answer: <number>'."
)
POT_SYSTEM = ("You write Python programs that solve math word problems. Use only arithmetic, variables and "
              "simple for-loops over range(); no imports, no functions. Store the final numeric result in a "
              "variable named `answer`. Reply with a single ```python code block and nothing else.")


@dataclass
class Candidate:
    kind: str                    # "cot" | "pot" | "repair"
    text: str
    answer: Optional[Fraction]
    weight: float = 0.0
    verified: int = 0
    failed: int = 0
    note: str = ""
    completion_tokens: int = 0
    failures: List[str] = field(default_factory=list)
    conf: Optional[Dict[str, float]] = None
    finish_reason: str = ""
    reasoning: str = ""


@dataclass
class Weights:
    pot_ok: float = 0.20             # light tiebreaker when matching a CoT candidate
    cot_grounded: float = 1.35       # >=1 verified step, zero failures, and final answer grounded in derived steps
    cot_step_bonus: float = 0.08     # per-verified-step bonus (up to 4 steps) when grounded
    cot_clean: float = 0.90          # >=1 verified step, zero failures, but answer not grounded in derived steps
    cot_unchecked: float = 0.75      # no checkable equality found
    cot_failed: float = 0.05         # at least one wrong equality
    repaired_clean: float = 1.0


def score_cot(c: Candidate, w: Weights) -> Candidate:
    rep = verify_steps(c.text)
    if rep.n == 0 and c.reasoning:
        # Fallback to verified arithmetic inside <think> when final content only emitted summary placeholders
        rep_r = verify_steps(c.reasoning)
        rep.verified = rep_r.verified
        rep.derived = rep_r.derived
    c.verified, c.failed, c.failures = rep.verified, rep.failed, rep.failures
    if c.answer is None or not rep.has_explicit_answer:
        c.weight = 0.0
    elif rep.has_repetition_loop:
        c.weight = 0.001 if rep.has_explicit_answer else 0.0
    elif rep.failed > 0:
        c.weight = w.cot_failed
    elif rep.verified > 0 and rep.is_grounded(c.answer):
        c.weight = round(w.cot_grounded + w.cot_step_bonus * min(rep.verified, 4), 4)
    elif rep.verified > 0:
        c.weight = w.cot_clean
    else:
        c.weight = w.cot_unchecked
    return c


def score_pot(raw_text: str, w: Weights, completion_tokens: int = 0) -> Candidate:
    code = extract_code(raw_text)
    val, why = run_program(code)
    c = Candidate("pot", raw_text, val, completion_tokens=completion_tokens, note=why)
    c.weight = w.pot_ok if val is not None else 0.0
    return c


def vote(cands: List[Candidate]) -> Tuple[Optional[Fraction], Dict[str, float]]:
    cot_answers = {c.answer for c in cands if c.kind != "pot" and c.answer is not None}
    has_grounded_int = any(c.answer is not None and c.answer.denominator == 1 and c.weight >= 1.35 for c in cands)
    tally: Dict[Fraction, float] = defaultdict(float)
    for c in cands:
        if c.answer is not None and c.weight > 0:
            # Standalone PoT hallucinations must not override CoT when CoT candidates exist
            if c.kind == "pot" and cot_answers and c.answer not in cot_answers:
                continue
            w_eff = c.weight
            # Discrete problem invariant: when a grounded integer solution exists, penalize awkward fractions (e.g. 51/2, 125/3)
            if has_grounded_int and c.answer.denominator > 1:
                w_eff = round(w_eff * 0.25, 4)
            tally[c.answer] += w_eff
    if not tally:
        return None, {}
    best = max(tally.items(), key=lambda kv: kv[1])[0]
    return best, {str(k): round(v, 3) for k, v in sorted(tally.items(), key=lambda kv: -kv[1])[:5]}


def deepconf_vote(cands: List[Candidate], conf_key: str = "min_win_conf", keep_frac: float = 0.6,
                  use_verifier: bool = True) -> Tuple[Optional[Fraction], Dict[str, float]]:
    """
    Meta DeepConf confidence-filtered + confidence-weighted vote (adapted from optillm/deepconf, Apache-2.0),
    optionally combined with StepVerifier / PoT corroboration weights.
    """
    valid = [c for c in cands if c.answer is not None and (not use_verifier or c.weight > 0)]
    if not valid:
        return None, {}
    cot_answers = {c.answer for c in valid if c.kind != "pot"}
    if use_verifier and cot_answers:
        valid = [c for c in valid if not (c.kind == "pot" and c.answer not in cot_answers)]
    with_conf = [c for c in valid if c.conf and conf_key in c.conf]
    if with_conf and keep_frac < 1.0:
        ranked = sorted(with_conf, key=lambda c: c.conf[conf_key], reverse=True)
        k_keep = max(1, int(round(len(ranked) * keep_frac)))
        kept = ranked[:k_keep]
        # include any candidates without conf only if nothing else
        valid = kept if kept else valid
    tally: Dict[Fraction, float] = defaultdict(float)
    for c in valid:
        base_w = c.weight if use_verifier else 1.0
        cf = (c.conf.get(conf_key, 1.0) if c.conf else 1.0)
        tally[c.answer] += base_w * max(0.1, cf)
    best = max(tally.items(), key=lambda kv: kv[1])[0]
    return best, {str(k): round(v, 3) for k, v in sorted(tally.items(), key=lambda kv: -kv[1])[:5]}


def plain_vote(cands: List[Candidate]) -> Optional[Fraction]:
    """Unweighted self-consistency (control baseline)."""
    tally: Dict[Fraction, int] = defaultdict(int)
    for c in cands:
        if c.answer is not None:
            tally[c.answer] += 1
    return max(tally.items(), key=lambda kv: kv[1])[0] if tally else None


def repair_prompt(question: str, prev: str, failures: List[str]) -> List[Dict[str, str]]:
    fb = "\n".join(f"- {f}" for f in failures[:4])
    return [
        {"role": "system", "content": COT_SYSTEM},
        {"role": "user", "content": question},
        {"role": "assistant", "content": prev},
        {"role": "user", "content": "An exact arithmetic checker found errors in your calculations:\n" + fb +
         "\nRewrite the full solution with the arithmetic corrected. End with 'Answer: <number>'."},
    ]


def re2_prompt(question: str, use_plan_solve: bool = False) -> str:
    """
    Re-Reading (Re2, optillm/reread.py, Apache-2.0) optionally paired with canonical
    Plan-and-Solve prompting (AGI-Edgerunners/Plan-and-Solve-Prompting, ACL 2023).
    """
    base = f"{question}\nRead the question again: {question}"
    if use_plan_solve:
        return (
            f"{base}\n\n"
            "Let's first understand the problem, list every quantity and condition carefully, "
            "and devise a plan. Then let's carry out the plan step by step."
        )
    return base


class VerifiedSampler:
    """
    Live engine used by the proxy (the benchmark harness replays cached samples through the same scorers).
    Winning pipeline from dev40 hill-climbing:
      Re2 prompt -> Thinking-mode CoT sampling -> Adaptive max_tokens escalation (1024 -> 1792) -> StepVerifier vote.
    """

    def __init__(self, llm: Optional[LLM] = None, n_cot: int = 6, n_pot: int = 0, repair_rounds: int = 0,
                 weights: Optional[Weights] = None, workers: int = 8,
                 temperature: float = 0.6, max_tokens: int = 1024, escalate_tokens: int = 1792,
                 deep_escalate_tokens: int = 0, loop_presence_penalty: float = 1.2,
                 use_re2: bool = True, use_plan_solve: bool = False, adaptive_ps: bool = True,
                 enable_thinking: bool = True, use_hippocampus: bool = False,
                 endpoint: Optional[str] = None, model: Optional[str] = None):
        if llm is not None:
            self.llm = llm
        elif endpoint is not None:
            ep = endpoint[:-17] if endpoint.endswith("/chat/completions") else endpoint
            self.llm = LLM(base_url=ep, model=model or "local", enable_thinking=enable_thinking)
        else:
            self.llm = LLM(model=model or "local", enable_thinking=enable_thinking)
        self.llm_fast = LLM(base_url=self.llm.base_url, model=self.llm.model, enable_thinking=False)
        self.hippocampus = HippocampalGraphMemory() if use_hippocampus else None
        self.n_cot, self.n_pot, self.repair_rounds = n_cot, n_pot, repair_rounds
        self.w = weights or Weights()
        self.workers, self.temperature, self.max_tokens = workers, temperature, max_tokens
        self.escalate_tokens, self.use_re2, self.use_plan_solve = escalate_tokens, use_re2, use_plan_solve
        self.adaptive_ps = adaptive_ps
        self.deep_escalate_tokens, self.loop_presence_penalty = deep_escalate_tokens, loop_presence_penalty

    def _cot(self, q: str, seed: int, max_tokens: Optional[int] = None,
             force_on_trunc: bool = False, presence_penalty: float = 0.0, top_k: int = 0,
             system_prompt: Optional[str] = None, plan_solve: Optional[bool] = None) -> Tuple[Candidate, str]:
        use_ps = self.use_plan_solve if plan_solve is None else plan_solve
        prompt = re2_prompt(q, use_plan_solve=use_ps) if self.use_re2 else q
        msgs = [{"role": "system", "content": system_prompt or COT_SYSTEM}, {"role": "user", "content": prompt}]
        r = self.llm.chat(msgs, temperature=self.temperature, max_tokens=max_tokens or self.max_tokens,
                          seed=seed, presence_penalty=presence_penalty, top_k=top_k)
        text = r.text
        toks = r.completion_tokens
        fin = r.finish_reason
        if force_on_trunc and extract_answer(text) is None and r.reasoning:
            # s1 / ThinkBooster </think> budget forcing when generation truncated inside <think>
            forced = self.llm.force_close_think(msgs, r.reasoning, max_tokens=256, temperature=0.2)
            text = forced.text
            toks += forced.completion_tokens
            fin = "forced_stop" if extract_answer(text) is not None else fin
        c = score_cot(
            Candidate("cot", text, extract_answer(text), completion_tokens=toks,
                      finish_reason=fin, reasoning=r.reasoning),
            self.w,
        )
        return c, fin

    def _pot(self, q: str, seed: int) -> Candidate:
        r = self.llm.chat([{"role": "system", "content": POT_SYSTEM}, {"role": "user", "content": q}],
                          temperature=self.temperature, max_tokens=self.max_tokens, seed=1000 + seed)
        return score_pot(r.text, self.w, r.completion_tokens)

    def _bot_instantiate(self, q: str, tpl: str, seed: int) -> Candidate:
        user_p = (
            f"{re2_prompt(q)}\n\n{tpl}\n"
            f"Follow each step in the Thought Template above, writing one 'a op b = c' calculation per line, "
            f"and end with 'Answer: <number>'."
        )
        msgs = [{"role": "system", "content": COT_SYSTEM}, {"role": "user", "content": user_p}]
        r = self.llm_fast.chat(msgs, temperature=0.5, max_tokens=384, seed=900 + seed)
        return score_cot(Candidate("cot", r.text, extract_answer(r.text), completion_tokens=r.completion_tokens), self.w)

    def solve(self, question: str, n_cot: Optional[int] = None, n_pot: Optional[int] = None,
              repair_rounds: Optional[int] = None, use_deepconf: bool = False) -> Dict[str, Any]:
        orig_cot, orig_pot, orig_rep = self.n_cot, self.n_pot, self.repair_rounds
        if n_cot is not None:
            self.n_cot = int(n_cot)
        if n_pot is not None:
            self.n_pot = int(n_pot)
        if repair_rounds is not None:
            self.repair_rounds = int(repair_rounds)
        try:
            with ThreadPoolExecutor(max(1, self.workers)) as ex:
                # 1. Hippocampal MetaBuffer (HippoRAG 2 PPR + Buffer-of-Thoughts) template check
                tpl = self.hippocampus.retrieve_thought_template(question, min_overlap=4) if self.hippocampus else None
                if tpl is not None:
                    n_bot = max(self.n_cot, 8)
                    bot_futs = [ex.submit(self._bot_instantiate, question, tpl, i) for i in range(n_bot)]
                    bot_cands = [f.result() for f in bot_futs]
                    ans, tally = deepconf_vote(bot_cands) if use_deepconf else vote(bot_cands)
                    if ans is None and use_deepconf:
                        ans, tally = vote(bot_cands)
                    if ans is not None:
                        tot_w = sum(tally.values()) if tally else 0.0
                        conf = (max(tally.values()) / tot_w) if tot_w > 0 else 0.0
                        v_cnt = sum(1 for c in bot_cands if c.verified > 0 and c.failed == 0)
                        return {
                            "answer": ans,
                            "final_answer": str(ans),
                            "confidence": round(conf, 4),
                            "verified_exec_count": v_cnt,
                            "method": "hippocampal_bot_instantiated",
                            "tally": tally,
                            "candidates": bot_cands,
                            "trace": [f"hippocampal_bot_instantiated n={n_bot} tpl={tpl.splitlines()[0]}"],
                        }
                if self.adaptive_ps:
                    cot_futs = [ex.submit(self._cot, question, i, None, False, 0.0, 0, None, False) for i in range(self.n_cot)]
                    pot_futs = [ex.submit(self._pot, question, i) for i in range(self.n_pot)]
                    cot_res = [f.result() for f in cot_futs]
                    cands: List[Candidate] = [c for c, _ in cot_res] + [f.result() for f in pot_futs]
                    n_stop = sum(1 for c, fin in cot_res if fin == "stop" and c.answer is not None)
                    trace = [f"sampled re2={self.n_cot} pot={self.n_pot} completed={n_stop}"]
                    if n_stop < 3 and self.escalate_tokens > self.max_tokens:
                        esc_futs = [ex.submit(self._cot, question, 200 + i, self.escalate_tokens, False, 0.0, 0, None, False) for i in range(self.n_cot)]
                        esc_res = [f.result() for f in esc_futs]
                        cands = [c for c, _ in esc_res] + [c for c in cands if c.kind == "pot"]
                        trace.append(f"escalated max_tokens={self.escalate_tokens} completed={sum(1 for c, fin in esc_res if fin == 'stop' and c.answer is not None)}")
                    a6, t6 = vote(cands)
                    tot6 = sum(t6.values()) if t6 else 0.0
                    top6 = (max(t6.values()) / tot6) if tot6 > 0 else 0.0
                    if a6 is None or (len(t6) >= 2 and top6 <= 0.60):
                        # High thermodynamic disagreement or missing answer -> add 4x Canonical Plan-and-Solve
                        n_ps = min(4, max(1, self.n_cot))
                        ps_futs = [ex.submit(self._cot, question, 1700 + i, self.escalate_tokens, False, 0.0, 0, None, True) for i in range(n_ps)]
                        ps_res = [f.result() for f in ps_futs]
                        cands = cands + [c for c, _ in ps_res]
                        trace.append(f"varentropy_ps={n_ps} top_share={top6:.2f} completed={sum(1 for c, fin in ps_res if fin == 'stop' and c.answer is not None)}")
                else:
                    cot_futs = [ex.submit(self._cot, question, i) for i in range(self.n_cot)]
                    pot_futs = [ex.submit(self._pot, question, i) for i in range(self.n_pot)]
                    cot_res = [f.result() for f in cot_futs]
                    cands = [c for c, _ in cot_res] + [f.result() for f in pot_futs]
                    n_stop = sum(1 for c, fin in cot_res if fin == "stop" and c.answer is not None)
                    trace = [f"sampled cot={self.n_cot} pot={self.n_pot} completed={n_stop}"]
                    if n_stop < 3 and self.escalate_tokens > self.max_tokens:
                        esc_futs = [ex.submit(self._cot, question, 200 + i, self.escalate_tokens, False) for i in range(self.n_cot)]
                        esc_res = [f.result() for f in esc_futs]
                        cands = [c for c, _ in esc_res] + [c for c in cands if c.kind == "pot"]
                        trace.append(f"escalated max_tokens={self.escalate_tokens} completed={sum(1 for c, fin in esc_res if fin == 'stop' and c.answer is not None)}")
                if vote(cands)[0] is None and self.deep_escalate_tokens > self.escalate_tokens:
                    # Tier-2 LEAP Principle-Guided Escalation (adapted from optillm/leap.py) when standard CoT loops
                    deep_futs = [ex.submit(self._cot, question, 400 + i, 2048, True,
                                           1.0, 20, LEAP_SYSTEM) for i in range(self.n_cot)]
                    deep_res = [f.result() for f in deep_futs]
                    cands = [c for c, _ in deep_res] + [c for c in cands if c.kind == "pot"]
                    trace.append(f"leap_escalated max_tokens=2048 completed={sum(1 for c, fin in deep_res if fin in ('stop', 'forced_stop') and c.answer is not None)}")
                for rd in range(self.repair_rounds):
                    bad = [c for c in cands if c.kind == "cot" and c.failed > 0 and c.answer is not None][:self.workers]
                    if not bad:
                        break

                    def fix(c: Candidate) -> Candidate:
                        r = self.llm.chat(repair_prompt(question, c.text, c.failures), temperature=0.4,
                                          max_tokens=self.max_tokens)
                        n = Candidate("repair", r.text, extract_answer(r.text), completion_tokens=r.completion_tokens)
                        score_cot(n, self.w)
                        if n.failed == 0 and n.answer is not None:
                            n.weight = self.w.repaired_clean
                        return n

                    fixed = list(ex.map(fix, bad))
                    cands += fixed
                    trace.append(f"repair round {rd + 1}: {len(bad)} candidates, "
                                 f"{sum(1 for f_ in fixed if f_.failed == 0)} now clean")
            if use_deepconf:
                ans, tally = deepconf_vote(cands)
                if ans is None:
                    ans, tally = vote(cands)
            else:
                ans, tally = vote(cands)
            tot_w = sum(tally.values()) if tally else 0.0
            conf = (max(tally.values()) / tot_w) if tot_w > 0 else 0.0
            v_cnt = sum(1 for c in cands if (c.kind != "pot" and c.verified > 0 and c.failed == 0) or (c.kind == "pot" and c.weight > 0))
            return {
                "answer": ans,
                "final_answer": str(ans) if ans is not None else "",
                "confidence": round(conf, 4),
                "verified_exec_count": v_cnt,
                "method": "deepconf_verified_vote" if use_deepconf else "step_verifier_vote",
                "tally": tally,
                "candidates": cands,
                "trace": trace,
            }
        finally:
            self.n_cot, self.n_pot, self.repair_rounds = orig_cot, orig_pot, orig_rep
