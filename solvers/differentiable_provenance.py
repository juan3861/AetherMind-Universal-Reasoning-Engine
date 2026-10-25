"""
Differentiable Relational Provenance Engine (Scallop & DeepProbLog Paradigm)
2077 Algebraic Semirings for Probabilistic Deductive Chains
"""

import math
from typing import Dict, List, Set, Tuple, Optional, Any


class ProvenanceSemiring:
    """
    Algebraic semiring operations for reasoning over probabilistic relational derivations.
    Supports MinMax (fuzzy bottleneck) and Probabilistic (independent evidence).
    """

    @staticmethod
    def conjunction(p1: float, p2: float, semiring: str = "probabilistic") -> float:
        """AND operation: P(A and B)"""
        if semiring == "minmax":
            return min(p1, p2)
        return p1 * p2

    @staticmethod
    def disjunction(p1: float, p2: float, semiring: str = "probabilistic") -> float:
        """OR operation: P(A or B)"""
        if semiring == "minmax":
            return max(p1, p2)
        return p1 + p2 - (p1 * p2)


class RelationalFact:
    def __init__(self, relation: str, args: Tuple[str, ...], probability: float = 1.0, provenance_id: Optional[str] = None):
        self.relation = relation
        self.args = args
        self.prob = probability
        self.id = provenance_id or f"{relation}({', '.join(args)})"
        self.derivations: Set[Tuple[str, str]] = set() # Set of distinct (f1_id, f2_id) derivation pairs

    def __repr__(self):
        return f"{self.id}::{self.prob:.3f}"


class DifferentiableDatalogEngine:
    """
    Evaluates multi-hop relational rules while propagating exact provenance semirings.
    Avoids redundant self-disjunction across iterations by tracking distinct derivation paths.
    """

    def __init__(self, semiring: str = "probabilistic"):
        self.semiring = semiring
        self.facts: Dict[str, RelationalFact] = {}
        # Rules: head_relation(X, Z) :- step_rel1(X, Y), step_rel2(Y, Z)
        self.rules: List[Dict[str, Any]] = []

    def add_fact(self, relation: str, args: Tuple[str, ...], probability: float = 1.0) -> None:
        fact = RelationalFact(relation, args, probability)
        self.facts[fact.id] = fact

    def add_transitive_rule(self, head_rel: str, step_rel1: str, step_rel2: str) -> None:
        """Rule: head_rel(X, Z) :- step_rel1(X, Y), step_rel2(Y, Z)"""
        self.rules.append({
            "head": head_rel,
            "step1": step_rel1,
            "step2": step_rel2,
        })

    def forward_chaining(self, max_iterations: int = 5) -> Dict[str, RelationalFact]:
        """
        Executes forward deduction over relational facts with semiring propagation.
        """
        derived_facts = dict(self.facts)

        for _ in range(max_iterations):
            new_derivations = 0
            for rule in self.rules:
                head_rel = rule["head"]
                s1_rel = rule["step1"]
                s2_rel = rule["step2"]

                # Find matching facts
                s1_facts = [f for f in derived_facts.values() if f.relation == s1_rel]
                s2_facts = [f for f in derived_facts.values() if f.relation == s2_rel]

                for f1 in s1_facts:
                    for f2 in s2_facts:
                        # Join condition: f1.args[1] == f2.args[0]
                        if len(f1.args) >= 2 and len(f2.args) >= 2 and f1.args[1] == f2.args[0]:
                            new_args = (f1.args[0], f2.args[1])
                            new_id = f"{head_rel}({', '.join(new_args)})"
                            path_sig = (f1.id, f2.id)

                            if new_id not in derived_facts:
                                conj_prob = ProvenanceSemiring.conjunction(f1.prob, f2.prob, self.semiring)
                                fact = RelationalFact(head_rel, new_args, conj_prob, new_id)
                                fact.derivations.add(path_sig)
                                derived_facts[new_id] = fact
                                new_derivations += 1
                            else:
                                existing = derived_facts[new_id]
                                if path_sig not in existing.derivations:
                                    conj_prob = ProvenanceSemiring.conjunction(f1.prob, f2.prob, self.semiring)
                                    existing.prob = ProvenanceSemiring.disjunction(existing.prob, conj_prob, self.semiring)
                                    existing.derivations.add(path_sig)
                                    new_derivations += 1

            if new_derivations == 0:
                break

        return derived_facts
