"""
Test Pearl Causal Hierarchy & Counterfactual Refutation (DoWhy Paradigm)
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from causal.pearl_refutation import PearlCausalEngine
from core.contracts import VariableType


def test_pearl_causal_refutation():
    causal_eng = PearlCausalEngine()

    variables = {
        "spark_plug_fault": VariableType.BOOLEAN,
        "fuel_empty": VariableType.BOOLEAN,
        "engine_misfire": VariableType.BOOLEAN,
        "radio_playing": VariableType.BOOLEAN,
    }

    background_rules = {
        "rule_spark": "Implies(spark_plug_fault, engine_misfire)",
        "rule_fuel": "Implies(fuel_empty, engine_misfire)",
    }

    # Case 1: Genuine Causal Link (spark_plug_fault -> engine_misfire)
    report_valid = causal_eng.audit_causal_claim(
        variables=variables,
        background_rules=background_rules,
        cause_id="spark_plug_fault",
        cause_expr="spark_plug_fault == True",
        effect_id="engine_misfire",
        effect_expr="engine_misfire == True",
    )

    assert report_valid.is_refuted is False
    assert report_valid.counterfactual_sufficiency is True
    assert "Counterfactual Sufficiency: Cause strictly guarantees Effect." in report_valid.passed_tests
    # Sufficiency (0.4) + Placebo pass (0.2) + Invariance (~0.05) = ~0.65
    # Necessity is False because fuel_empty is an alternative sufficient cause!
    assert report_valid.counterfactual_necessity is False
    assert report_valid.robustness_score >= 0.60

    # Case 2: Spurious Association (radio_playing -> engine_misfire)
    # The radio has no causal link to engine misfire in background rules!
    report_spurious = causal_eng.audit_causal_claim(
        variables=variables,
        background_rules=background_rules,
        cause_id="radio_playing",
        cause_expr="radio_playing == True",
        effect_id="engine_misfire",
        effect_expr="engine_misfire == True",
    )

    assert report_spurious.counterfactual_sufficiency is False
    assert report_spurious.counterfactual_necessity is False
    assert report_spurious.robustness_score < 0.4

    print(f"[TEST_PEARL_CAUSAL]: PASS. Causal robustness score (Genuine: {report_valid.robustness_score}, Spurious: {report_spurious.robustness_score})")


if __name__ == "__main__":
    test_pearl_causal_refutation()
