"""
Universal Reasoning Gear - Core Contracts & Cognitive Envelopes
AetherMind Mythos Protocol - 2077 Engineering Tier
"""

from __future__ import annotations
import time
import uuid
from enum import Enum
from typing import Dict, List, Optional, Any, Union
from pydantic import BaseModel, Field


class InferenceMode(str, Enum):
    DEDUCTIVE = "deductive"        # Formal FOL / SMT / Rules -> Necessary conclusion
    INDUCTIVE = "inductive"        # Observations -> Generalized rule
    ABDUCTIVE = "abductive"        # Observation + Theory -> Most plausible hypothesis
    ANALOGICAL = "analogical"      # Structural mapping across domains
    PROBABILISTIC = "probabilistic"# Bayesian belief updating under epistemic uncertainty


class PhaseQuadrant(str, Enum):
    Q1_DETERMINISTIC_GREEDY = "Q1_deterministic_greedy" # Low H, Low V: argmax instant
    Q2_SPECULATIVE_BRANCH   = "Q2_speculative_branch"   # High H, Low V: structured bifurcation
    Q3_CONFIDENT_TRAP       = "Q3_confident_trap"       # Low H, High V: hallucination trap penalization
    Q4_COGNITIVE_FOG        = "Q4_cognitive_fog"        # High H, High V: total fog -> backtrack / active sensing


class VariableType(str, Enum):
    BOOLEAN = "bool"
    INTEGER = "int"
    REAL = "real"
    STRING = "str"
    ENUM = "enum"


class ConstraintDefinition(BaseModel):
    name: str
    expression: str
    is_hard: bool = True
    weight: float = 1.0
    provenance: Optional[str] = None


class ProblemIR(BaseModel):
    """Intermediate Representation (IR) of a reasoning task."""
    problem_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    domain: str = "general"
    description: str
    variables: Dict[str, VariableType] = Field(default_factory=dict)
    premises: List[str] = Field(default_factory=list)
    constraints: List[ConstraintDefinition] = Field(default_factory=list)
    evidence: List[Dict[str, Any]] = Field(default_factory=list)
    target_query: Optional[str] = None
    epistemic_context: Dict[str, Any] = Field(default_factory=dict)
    created_at_ns: int = Field(default_factory=lambda: time.time_ns())


class VarentropyMetrics(BaseModel):
    """Information-theoretic thermodynamic metrics."""
    entropy_h: float
    varentropy_v: float
    kurtosis: Optional[float] = None
    quadrant: PhaseQuadrant
    temperature_suggested: float
    branching_budget: int
    allow_greedy: bool


class HypothesisNode(BaseModel):
    """A node in the Hypothesis DAG."""
    node_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    parent_ids: List[str] = Field(default_factory=list)
    mode: InferenceMode
    statement: str
    formal_expression: Optional[str] = None
    confidence: float = 1.0
    epistemic_uncertainty: float = 0.0
    active_premises: List[str] = Field(default_factory=list)
    varentropy: Optional[VarentropyMetrics] = None
    is_pruned: bool = False
    prune_reason: Optional[str] = None
    unsat_core_tags: List[str] = Field(default_factory=list)
    depth: int = 0


class HypothesisDAG(BaseModel):
    """Direct Acyclic Graph of explored hypotheses."""
    root_problem_id: str
    nodes: Dict[str, HypothesisNode] = Field(default_factory=dict)
    best_trajectory: List[str] = Field(default_factory=list)
    pruned_count: int = 0
    unsat_cores_detected: List[List[str]] = Field(default_factory=list)


class ProofCertificate(BaseModel):
    """Unforgeable formal certificate validating an inference."""
    certificate_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    status: str # "PROVED", "DISPROVED", "CONSISTENT", "INCONSISTENT", "PLAUSIBLE"
    solver_backend: str # "Z3_SMT", "CVC5", "CLINGO_ASP", "BAYES_CALIBRATOR"
    is_sound: bool
    sat_model: Optional[Dict[str, Any]] = None
    unsat_core: Optional[List[str]] = None
    derivation_trace: List[str] = Field(default_factory=list)
    verification_duration_ms: float
    timestamp_ns: int = Field(default_factory=lambda: time.time_ns())


class ReasoningEnvelope(BaseModel):
    """Canonical Cognitive Envelope v1 compatible message."""
    event_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    trace_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    correlation_id: Optional[str] = None
    causation_id: Optional[str] = None
    timestamp_ns: int = Field(default_factory=lambda: time.time_ns())
    source: str = "aethermind.reasoning_gear.v2077"
    target: str = "agi/reasoning/result"
    schema_version: str = "2.077.0"
    task_id: Optional[str] = None
    confidence: float = 1.0
    provenance: List[str] = Field(default_factory=list)
    policy_context: Dict[str, Any] = Field(default_factory=dict)
    claims: List[str] = Field(default_factory=list)
    hypotheses: List[HypothesisNode] = Field(default_factory=list)
    certificate: Optional[ProofCertificate] = None
    varentropy_state: Optional[VarentropyMetrics] = None
