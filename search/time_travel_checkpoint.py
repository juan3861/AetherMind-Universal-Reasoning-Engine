"""
Time-Travel Checkpoint & Reversible State Machine (LangGraph & EvoAgentX Paradigm)
2077 Durable Execution & Rollback-and-Fork Reasoning Search
"""

import time
import copy
from typing import Dict, List, Optional, Any, Tuple


class ReasoningCheckpoint:
    """Immutable snapshot of the cognitive state at a specific reasoning step."""

    def __init__(
        self,
        step_id: str,
        step_index: int,
        active_premises: List[str],
        confidence: float,
        state_data: Dict[str, Any],
        parent_checkpoint_id: Optional[str] = None,
    ):
        self.step_id = step_id
        self.step_index = step_index
        self.active_premises = list(active_premises)
        self.confidence = confidence
        self.state_data = copy.deepcopy(state_data)
        self.parent_checkpoint_id = parent_checkpoint_id
        self.created_at_ns = time.time_ns()


class TimeTravelEngine:
    """
    Durable State Machine with Time-Travel rollback and reality-forking capabilities.
    Allows rewinding reasoning trajectories to antecedent valid milestones upon deadlock.
    """

    def __init__(self):
        self.checkpoints: Dict[str, ReasoningCheckpoint] = {}
        self.history: List[str] = [] # Ordered sequence of checkpoint IDs
        self.fork_log: List[Dict[str, Any]] = []

    def commit_checkpoint(
        self,
        step_id: str,
        active_premises: List[str],
        confidence: float,
        state_data: Dict[str, Any],
    ) -> ReasoningCheckpoint:
        """Saves a new milestone checkpoint."""
        parent_id = self.history[-1] if self.history else None
        cp = ReasoningCheckpoint(
            step_id=step_id,
            step_index=len(self.history),
            active_premises=active_premises,
            confidence=confidence,
            state_data=state_data,
            parent_checkpoint_id=parent_id,
        )
        self.checkpoints[step_id] = cp
        self.history.append(step_id)
        return cp

    def time_travel_rollback(self, target_step_id: str, prune_reason: str) -> Optional[ReasoningCheckpoint]:
        """
        Rewinds the reasoning engine to a past checkpoint, discarding invalid downstream steps.
        """
        if target_step_id not in self.checkpoints:
            return None

        target_cp = self.checkpoints[target_step_id]
        target_idx = target_cp.step_index

        discarded_steps = self.history[target_idx + 1 :]
        self.history = self.history[: target_idx + 1]

        self.fork_log.append({
            "rollback_from": discarded_steps[-1] if discarded_steps else target_step_id,
            "rollback_to": target_step_id,
            "discarded_steps": discarded_steps,
            "prune_reason": prune_reason,
            "timestamp_ns": time.time_ns(),
        })

        return target_cp
