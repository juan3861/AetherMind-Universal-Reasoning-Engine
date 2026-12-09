"""
AetherMind SOTA v10 — Industrial Causal Identification & Refutation Engine (Microsoft DoWhy)
===========================================================================================
Complements symbolic Z3/Pearl causal graphs with Microsoft Research `DoWhy` (`dowhy 0.14`)
statistical causal estimation (`backdoor.linear_regression`) and automated empirical
refutation (`placebo_treatment_refuter`, `random_common_cause`).
"""
from __future__ import annotations

import time
import warnings
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
from dowhy import CausalModel


class DoWhyCausalEngine:
    """Empirical backdoor causal identification, ATE estimation, and placebo refutation."""

    @staticmethod
    def estimate_and_refute(
        records: List[Dict[str, float]],
        treatment: str,
        outcome: str,
        common_causes: List[str],
        num_simulations: int = 20,
    ) -> Dict[str, Any]:
        t0 = time.perf_counter_ns()
        df = pd.DataFrame(records)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            model = CausalModel(
                data=df,
                treatment=treatment,
                outcome=outcome,
                common_causes=common_causes,
            )
            identified_estimand = model.identify_effect(proceed_when_unidentifiable=True)
            estimate = model.estimate_effect(
                identified_estimand,
                method_name="backdoor.linear_regression",
                test_significance=False,
            )
            placebo = model.refute_estimate(
                identified_estimand,
                estimate,
                method_name="placebo_treatment_refuter",
                placebo_type="permute",
                num_simulations=max(5, int(num_simulations)),
            )
            rand_cc = model.refute_estimate(
                identified_estimand,
                estimate,
                method_name="random_common_cause",
                num_simulations=max(5, int(num_simulations)),
            )

        ate = float(estimate.value)
        placebo_new = float(getattr(placebo, "new_effect", 0.0))
        rand_new = float(getattr(rand_cc, "new_effect", ate))
        robust_vs_placebo = abs(ate) > 1e-6 and abs(placebo_new) < abs(ate) * 0.35
        robust_vs_confounder = abs(ate) > 1e-6 and abs(rand_new - ate) <= max(0.25 * abs(ate), 0.1)
        elapsed_ms = (time.perf_counter_ns() - t0) / 1e6
        return {
            "ok": bool(robust_vs_placebo and robust_vs_confounder),
            "treatment": treatment,
            "outcome": outcome,
            "ate_estimate": round(ate, 6),
            "placebo_new_effect": round(placebo_new, 6),
            "random_common_cause_effect": round(rand_new, 6),
            "robust_vs_placebo": bool(robust_vs_placebo),
            "robust_vs_confounder": bool(robust_vs_confounder),
            "engine": "Microsoft_DoWhy",
            "elapsed_ms": round(elapsed_ms, 3),
        }

    @staticmethod
    def backend_capability() -> Dict[str, Any]:
        return {
            "module": "DoWhyCausalEngine",
            "mode": "dowhy_backdoor_refutation",
            "available": True,
        }
