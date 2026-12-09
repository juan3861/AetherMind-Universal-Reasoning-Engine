"""
CLI Interface for Universal Reasoning Gear
AetherMind 2077 Engine
"""

import sys
import os
import json
import argparse

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))
from gear import UniversalReasoningGear
from core.contracts import ProblemIR, VariableType, ConstraintDefinition


def main():
    parser = argparse.ArgumentParser(description="Universal Reasoning Gear 2077 CLI")
    subparsers = parser.add_subparsers(dest="command", help="Sub-command to execute")

    # Command: varentropy
    p_var = subparsers.add_parser("varentropy", help="Compute H(p) and V(p) metrics")
    p_var.add_argument("--probs", nargs="+", type=float, required=True, help="Probabilities (space-separated)")

    # Command: verify
    p_ver = subparsers.add_parser("verify", help="Formally verify consistency of statements with Z3")
    p_ver.add_argument("--vars", type=str, required=True, help="JSON dict of variable types, e.g. '{\"x\": \"int\", \"y\": \"int\"}'")
    p_ver.add_argument("--premises", type=str, required=True, help="JSON dict of premises, e.g. '{\"p1\": \"x > 10\", \"p2\": \"y < 5\"}'")
    p_ver.add_argument("--hypotheses", type=str, default="{}", help="JSON dict of candidate hypotheses")

    # Command: diagnose
    p_diag = subparsers.add_parser("diagnose", help="Abductive diagnosis of observed effects")
    p_diag.add_argument("--file", type=str, required=True, help="JSON file containing diagnosis configuration")

    # Command: capabilities
    subparsers.add_parser("capabilities", help="Report honest capability status for all URE subsystems")

    # Command: repo-optimize
    p_repo = subparsers.add_parser("repo-optimize", help="Optimize/patch a multi-file repository snapshot")
    p_repo.add_argument("--dir", required=True, help="Directory of files to snapshot")
    p_repo.add_argument("--pytest-cmd", default="python -m pytest -q", help="Test command inside repo")

    args = parser.parse_args()
    gear = UniversalReasoningGear()

    if args.command == "varentropy":
        metrics = gear.compute_varentropy(args.probs)
        print(json.dumps(metrics.model_dump(), indent=2))

    elif args.command == "verify":
        var_dict = json.loads(args.vars)
        typed_vars = {k: VariableType(v) for k, v in var_dict.items()}
        premises = json.loads(args.premises)
        hypotheses = json.loads(args.hypotheses)

        cert = gear.verify_consistency(typed_vars, premises, hypotheses)
        print(json.dumps(cert.model_dump(), indent=2))

    elif args.command == "diagnose":
        with open(args.file, "r", encoding="utf-8") as f:
            data = json.load(f)

        typed_vars = {k: VariableType(v) for k, v in data["variables"].items()}
        env = gear.diagnose_abductive(
            variables=typed_vars,
            background_rules=data.get("background_rules", {}),
            observations=data.get("observations", {}),
            candidate_causes=data.get("candidate_causes", []),
        )
        print(json.dumps(env.model_dump(), indent=2))

    elif args.command == "capabilities":
        print(json.dumps(gear.gear_capabilities(), indent=2, ensure_ascii=False))

    elif args.command == "repo-optimize":
        from pathlib import Path
        from reasoning_api import ReasoningModule

        root = Path(args.dir)
        files = {
            str(p.relative_to(root)).replace("\\", "/"): p.read_text(encoding="utf-8", errors="replace")
            for p in root.rglob("*.py")
            if "__pycache__" not in str(p)
        }
        mod = ReasoningModule()
        res = mod.optimize(files=files, pytest_cmd=args.pytest_cmd)
        print(json.dumps(res, indent=2, ensure_ascii=False))

    else:
        parser.print_help()


if __name__ == "__main__":
    main()
