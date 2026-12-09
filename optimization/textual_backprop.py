"""
Natural Language Backpropagation Engine (TextGrad & DSPy Paradigm - Stanford)
2077 Textual Gradient Descent (TGD) & Computational Graph of Thoughts
"""

import time
from typing import List, Dict, Optional, Callable, Any, Tuple


class TextVariable:
    """
    A node in the textual computation graph with gradient accumulation.
    """

    def __init__(self, value: str, role_description: str = "reasoning_step", requires_grad: bool = True):
        self.value = value
        self.role = role_description
        self.requires_grad = requires_grad
        self.gradients: List[str] = []
        self.parents: List["TextVariable"] = []
        self.generation_fn: Optional[Callable] = None

    def zero_grad(self) -> None:
        self.gradients.clear()

    def accumulate_grad(self, feedback: str) -> None:
        if self.requires_grad:
            self.gradients.append(feedback)


class TextualLoss:
    """
    Evaluates loss on a TextVariable and generates a textual error gradient.
    """

    def __init__(self, evaluator_fn: Callable[[str], Tuple[float, str]]):
        # evaluator_fn takes text and returns: (loss_scalar [0.0 = perfect, 1.0 = failure], textual_gradient)
        self.evaluator_fn = evaluator_fn

    def compute(self, target: TextVariable) -> Tuple[float, str]:
        scalar_loss, text_gradient = self.evaluator_fn(target.value)
        if scalar_loss > 0.0:
            target.accumulate_grad(text_gradient)
        return scalar_loss, text_gradient


class TextualOptimizer:
    """
    Textual Gradient Descent (TGD) Optimizer.
    Updates text variables in the direction of reducing textual loss.
    """

    def __init__(self, parameters: List[TextVariable], update_fn: Optional[Callable[[str, List[str]], str]] = None):
        self.params = parameters
        self.update_fn = update_fn or self._default_update

    def step(self) -> None:
        """Applies one step of textual gradient update to all variables with gradients."""
        for p in self.params:
            if p.requires_grad and p.gradients:
                p.value = self.update_fn(p.value, p.gradients)
                p.zero_grad()

    def _default_update(self, current_text: str, gradients: List[str]) -> str:
        """Rule-based / critique reflection updater when LLM is offline."""
        fixes = "\n".join([f"- Fix: {g}" for g in gradients])
        return f"{current_text}\n[Self-Correction Applied]:\n{fixes}"

    @staticmethod
    def build_tgd_repair_messages(question: str, candidate_text: str, verifier_failures: List[str],
                                  system_prompt: str) -> List[Dict[str, str]]:
        """
        TextGrad (zou-group/textgrad) natural-language gradient repair prompt:
        Wraps exact StepVerifier arithmetic/algebraic errors inside <FEEDBACK> tags
        and asks the model to produce a corrected derivation.
        """
        feedback_block = "\n".join(f"- {f}" for f in verifier_failures[:5])
        return [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": question},
            {"role": "assistant", "content": candidate_text},
            {
                "role": "user",
                "content": (
                    "<FEEDBACK>\n"
                    "An exact symbolic verifier found arithmetic/algebraic errors in your derivation:\n"
                    f"{feedback_block}\n"
                    "</FEEDBACK>\n"
                    "Improve your solution by fixing the steps listed in <FEEDBACK>. "
                    "Write each corrected step clearly as 'a op b = c' and end with 'Answer: <number>'."
                ),
            },
        ]


class ComputationalTextGraph:
    """
    Manages the forward and backward passes of textual computation.
    """

    def __init__(self):
        self.variables: List[TextVariable] = []

    def backward(self, root_var: TextVariable, initial_gradient: str) -> None:
        """Backpropagates text gradient from root to all parent variables."""
        visited = set()
        queue = [(root_var, initial_gradient)]

        while queue:
            curr, grad = queue.pop(0)
            if curr in visited:
                continue
            visited.add(curr)

            curr.accumulate_grad(grad)
            for parent in curr.parents:
                parent_grad = f"Feedback propagated from '{curr.role}': {grad}"
                queue.append((parent, parent_grad))
