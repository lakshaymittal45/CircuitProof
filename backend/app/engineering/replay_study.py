"""Recompute a completed Challenge JSON export without a project database."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from app.engineering.adversary import sample_with_trials, validate_inputs


def replay(study: dict) -> list[int]:
    config = study["config"]
    net, spec = validate_inputs(config, study["canonical"])
    cases = study["cases"]
    if study["status"] != "completed" or len(cases) != len(config["points"]):
        raise ValueError("Download a completed study with every sample.")
    differences = []
    for index, point in enumerate(config["points"]):
        result = sample_with_trials(net, spec, **point)
        saved = {k: v for k, v in cases[index].items() if k not in {"reference", "calculated_at"}}
        if saved != result:
            differences.append(index)
    return differences


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", type=Path)
    args = parser.parse_args()
    try:
        study = json.loads(args.study.read_text(encoding="utf8"))
        differences = replay(study)
    except (OSError, KeyError, TypeError, ValueError) as exc:
        parser.error(str(exc))
    if differences:
        parser.exit(1, f"Different outputs at zero-based samples {differences}\n")
    print(f"All {len(study['cases'])} AC samples and their overload trials reproduced.")


if __name__ == "__main__":
    main()
