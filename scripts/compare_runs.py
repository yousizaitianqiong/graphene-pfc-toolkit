#!/usr/bin/env python3
"""Compare two CPU/MPI runs by density, coordinates, and discrete atom fields."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from verify_quick import (
    InvalidTolerance,
    absolute_tolerance,
    compare_backends,
    read_density,
    read_xyz,
)


def compare_runs(
    reference_density: Path,
    reference_xyz: Path,
    candidate_density: Path,
    candidate_xyz: Path,
    tolerance: float,
) -> dict[str, Any]:
    tolerance = absolute_tolerance(tolerance, "--tolerance")
    reference_values = read_density(reference_density)
    _, reference_atoms = read_xyz(reference_xyz)
    candidate_values = read_density(candidate_density)
    _, candidate_atoms = read_xyz(candidate_xyz)
    errors: list[str] = []
    result: dict[str, Any] = {}

    if len(reference_values) != len(candidate_values):
        errors.append(
            f"Density field length mismatch: {len(reference_values)} != {len(candidate_values)}"
        )
    else:
        result = compare_backends(
            reference_values,
            reference_atoms,
            candidate_values,
            candidate_atoms,
            {
                "densityPointwiseMaxAbs": tolerance,
                "positionPointwiseMaxAbs": tolerance,
            },
            errors,
        )

    return {
        "ok": not errors,
        "reference": {
            "density": reference_density.name,
            "xyz": reference_xyz.name,
        },
        "candidate": {
            "density": candidate_density.name,
            "xyz": candidate_xyz.name,
        },
        "comparison": result,
        "tolerances": {
            "densityPointwiseMaxAbs": tolerance,
            "positionPointwiseMaxAbs": tolerance,
            "discreteAtomFields": "exact",
        },
        "errors": errors,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference-density", type=Path, required=True)
    parser.add_argument("--reference-xyz", type=Path, required=True)
    parser.add_argument("--candidate-density", type=Path, required=True)
    parser.add_argument("--candidate-xyz", type=Path, required=True)
    parser.add_argument("--tolerance", type=float, default=1e-6)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    try:
        report = compare_runs(
            args.reference_density,
            args.reference_xyz,
            args.candidate_density,
            args.candidate_xyz,
            args.tolerance,
        )
    except InvalidTolerance as exc:
        parser.error(str(exc))
    output = json.dumps(report, indent=2) + "\n"
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(output, encoding="utf-8")
    print(output, end="")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
