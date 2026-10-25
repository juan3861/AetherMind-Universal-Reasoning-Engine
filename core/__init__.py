"""Universal Reasoning Gear Core Package."""
from .contracts import (
    InferenceMode,
    PhaseQuadrant,
    VariableType,
    ConstraintDefinition,
    ProblemIR,
    VarentropyMetrics,
    HypothesisNode,
    HypothesisDAG,
    ProofCertificate,
    ReasoningEnvelope,
)

__all__ = [
    "InferenceMode",
    "PhaseQuadrant",
    "VariableType",
    "ConstraintDefinition",
    "ProblemIR",
    "VarentropyMetrics",
    "HypothesisNode",
    "HypothesisDAG",
    "ProofCertificate",
    "ReasoningEnvelope",
]
