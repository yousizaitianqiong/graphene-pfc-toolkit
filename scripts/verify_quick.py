#!/usr/bin/env python3
"""验证 quick fixture 的科学指标，并可比较两种执行后端。"""

from __future__ import annotations

import argparse
import json
import math
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any


EXPECTED_PROPERTIES = (
    'Properties="id:I:1:species:S:1:pos:R:3:coordination:I:1:'
    'ring0:I:1:ring1:I:1:ring2:I:1:gb:I:1:Radius:R:1:Color:R:3"'
)


class InvalidTolerance(ValueError):
    """An absolute error limit cannot be applied to the comparison."""


def absolute_tolerance(value: str | float, name: str) -> float:
    if isinstance(value, bool):
        raise InvalidTolerance(f"{name} requires a number (received a boolean)")
    try:
        limit = float(value)
        if 0 <= limit < math.inf:
            return limit
    except (TypeError, ValueError, OverflowError):
        pass
    raise InvalidTolerance(f"{name} must be a finite, non-negative number")


@dataclass(frozen=True)
class Atom:
    atom_id: int
    species: str
    x: float
    y: float
    z: float
    coordination: int
    rings: tuple[int, int, int]
    gb: int


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--xyz", type=Path, required=True, help="主执行路径生成的 Extended XYZ")
    parser.add_argument("--density", type=Path, required=True, help="主执行路径生成的最终密度场")
    parser.add_argument("--baseline", type=Path, required=True, help="quick fixture 数值基线 JSON")
    parser.add_argument("--compare-xyz", type=Path, help="可选：待比较后端生成的 Extended XYZ")
    parser.add_argument("--compare-density", type=Path, help="可选：待比较后端生成的最终密度场")
    parser.add_argument("--report", type=Path, help="可选：写入机器可读验证报告")
    args = parser.parse_args()
    if bool(args.compare_xyz) != bool(args.compare_density):
        parser.error("--compare-xyz 与 --compare-density 必须同时提供")
    return args


def read_density(path: Path) -> list[float]:
    values: list[float] = []
    for index, token in enumerate(path.read_text(encoding="utf-8").split(), start=1):
        try:
            value = float(token)
        except ValueError as exc:
            raise ValueError(f"{path.name} 第 {index} 个值不是浮点数") from exc
        if not math.isfinite(value):
            raise ValueError(f"{path.name} 第 {index} 个值不是有限数")
        values.append(value)
    if not values:
        raise ValueError(f"{path.name} 为空")
    return values


def read_xyz(path: Path) -> tuple[str, list[Atom]]:
    lines = path.read_text(encoding="utf-8").splitlines()
    if len(lines) < 2:
        raise ValueError(f"{path.name} 缺少 Extended XYZ 头部")
    try:
        expected_atoms = int(lines[0])
    except ValueError as exc:
        raise ValueError(f"{path.name} 第一行不是原子数") from exc
    header = lines[1]
    if EXPECTED_PROPERTIES not in header:
        raise ValueError(f"{path.name} 的 Properties 头与约定不一致")

    atoms: list[Atom] = []
    for line_number, line in enumerate(lines[2:], start=3):
        columns = line.split()
        if len(columns) != 14:
            raise ValueError(f"{path.name}:{line_number} 应有 14 列，实际为 {len(columns)}")
        try:
            atom = Atom(
                atom_id=int(columns[0]),
                species=columns[1],
                x=float(columns[2]),
                y=float(columns[3]),
                z=float(columns[4]),
                coordination=int(columns[5]),
                rings=(int(columns[6]), int(columns[7]), int(columns[8])),
                gb=int(columns[9]),
            )
        except ValueError as exc:
            raise ValueError(f"{path.name}:{line_number} 含无效数值") from exc
        if not all(math.isfinite(value) for value in (atom.x, atom.y, atom.z)):
            raise ValueError(f"{path.name}:{line_number} 含非有限坐标")
        atoms.append(atom)

    if len(atoms) != expected_atoms:
        raise ValueError(f"{path.name} 声明 {expected_atoms} 个原子，实际读取 {len(atoms)} 个")
    ids = [atom.atom_id for atom in atoms]
    if len(ids) != len(set(ids)):
        raise ValueError(f"{path.name} 含重复原子 ID")
    return header, sorted(atoms, key=lambda atom: atom.atom_id)


def density_summary(values: list[float]) -> dict[str, int | float]:
    return {
        "count": len(values),
        "min": min(values),
        "max": max(values),
        "mean": math.fsum(values) / len(values),
        "rms": math.sqrt(math.fsum(value * value for value in values) / len(values)),
    }


def histogram(values: list[int | str]) -> dict[str, int]:
    return {str(key): count for key, count in sorted(Counter(values).items(), key=lambda item: str(item[0]))}


def xyz_summary(atoms: list[Atom]) -> dict[str, Any]:
    rings = [ring for atom in atoms for ring in atom.rings]
    return {
        "atomCount": len(atoms),
        "speciesHistogram": histogram([atom.species for atom in atoms]),
        "coordinationHistogram": histogram([atom.coordination for atom in atoms]),
        "ringSizeHistogram": histogram(rings),
        "gbCount": sum(1 for atom in atoms if atom.gb != 0),
        "positionBounds": {
            "x": [min(atom.x for atom in atoms), max(atom.x for atom in atoms)],
            "y": [min(atom.y for atom in atoms), max(atom.y for atom in atoms)],
            "z": [min(atom.z for atom in atoms), max(atom.z for atom in atoms)],
        },
    }


def compare_close(name: str, actual: float, expected: float, tolerance: float, errors: list[str]) -> None:
    difference = abs(actual - expected)
    if difference > tolerance:
        errors.append(
            f"{name} 超出容差：actual={actual:.12g}, expected={expected:.12g}, "
            f"diff={difference:.3g}, tolerance={tolerance:.3g}"
        )


def verify_baseline(
    density: dict[str, int | float],
    xyz: dict[str, Any],
    baseline: dict[str, Any],
    errors: list[str],
) -> None:
    expected = baseline["expected"]
    tolerances = baseline["tolerances"]

    if density["count"] != expected["density"]["count"]:
        errors.append(f"density.count 不一致：{density['count']} != {expected['density']['count']}")
    for key in ("min", "max", "mean", "rms"):
        compare_close(
            f"density.{key}",
            float(density[key]),
            float(expected["density"][key]),
            float(tolerances["densitySummaryAbs"]),
            errors,
        )

    for key in ("atomCount", "speciesHistogram", "coordinationHistogram", "ringSizeHistogram", "gbCount"):
        if xyz[key] != expected["xyz"][key]:
            errors.append(f"xyz.{key} 不一致：{xyz[key]!r} != {expected['xyz'][key]!r}")
    for axis in ("x", "y", "z"):
        for bound_index, bound_name in enumerate(("min", "max")):
            compare_close(
                f"xyz.positionBounds.{axis}.{bound_name}",
                float(xyz["positionBounds"][axis][bound_index]),
                float(expected["xyz"]["positionBounds"][axis][bound_index]),
                float(tolerances["positionBoundsAbs"]),
                errors,
            )


def compare_backends(
    primary_density: list[float],
    primary_atoms: list[Atom],
    candidate_density: list[float],
    candidate_atoms: list[Atom],
    tolerances: dict[str, float],
    errors: list[str],
) -> dict[str, Any]:
    result: dict[str, Any] = {}
    if len(primary_density) != len(candidate_density):
        errors.append(f"后端密度场长度不一致：{len(primary_density)} != {len(candidate_density)}")
    else:
        differences = [abs(left - right) for left, right in zip(primary_density, candidate_density)]
        result["densityMaxAbs"] = max(differences)
        result["densityRms"] = math.sqrt(math.fsum(value * value for value in differences) / len(differences))
        if result["densityMaxAbs"] > tolerances["densityPointwiseMaxAbs"]:
            errors.append(
                "后端密度场逐点最大误差超出容差："
                f"{result['densityMaxAbs']:.3g} > {tolerances['densityPointwiseMaxAbs']:.3g}"
            )

    primary_ids = [atom.atom_id for atom in primary_atoms]
    candidate_ids = [atom.atom_id for atom in candidate_atoms]
    if primary_ids != candidate_ids:
        errors.append("后端原子 ID 集合或顺序不一致")
        return result

    discrete_mismatches = 0
    max_position_abs = 0.0
    for left, right in zip(primary_atoms, candidate_atoms):
        if (
            left.species,
            left.coordination,
            left.rings,
            left.gb,
        ) != (
            right.species,
            right.coordination,
            right.rings,
            right.gb,
        ):
            discrete_mismatches += 1
        max_position_abs = max(
            max_position_abs,
            abs(left.x - right.x),
            abs(left.y - right.y),
            abs(left.z - right.z),
        )
    result["xyzDiscreteMismatchCount"] = discrete_mismatches
    result["xyzPositionMaxAbs"] = max_position_abs
    if discrete_mismatches:
        errors.append(f"后端间有 {discrete_mismatches} 个原子的离散指标不一致")
    if max_position_abs > tolerances["positionPointwiseMaxAbs"]:
        errors.append(
            "后端原子坐标逐点最大误差超出容差："
            f"{max_position_abs:.3g} > {tolerances['positionPointwiseMaxAbs']:.3g}"
        )
    return result


def main() -> int:
    args = parse_args()
    baseline = json.loads(args.baseline.read_text(encoding="utf-8"))
    if baseline.get("schemaVersion") != 1:
        raise ValueError("不支持的基线 schemaVersion")

    declared = baseline["tolerances"]
    limits = declared.copy()
    for key in (
        "densitySummaryAbs", "positionBoundsAbs", "densityPointwiseMaxAbs", "positionPointwiseMaxAbs"
    ):
        if key in declared:
            try:
                limits[key] = absolute_tolerance(declared[key], key)
            except InvalidTolerance as exc:
                raise SystemExit(str(exc)) from None
    baseline["tolerances"] = limits

    primary_density = read_density(args.density)
    _, primary_atoms = read_xyz(args.xyz)
    primary_summary = {
        "density": density_summary(primary_density),
        "xyz": xyz_summary(primary_atoms),
    }
    errors: list[str] = []
    verify_baseline(primary_summary["density"], primary_summary["xyz"], baseline, errors)

    comparison = None
    if args.compare_xyz and args.compare_density:
        candidate_density = read_density(args.compare_density)
        _, candidate_atoms = read_xyz(args.compare_xyz)
        comparison = compare_backends(
            primary_density,
            primary_atoms,
            candidate_density,
            candidate_atoms,
            baseline["tolerances"],
            errors,
        )

    report = {
        "ok": not errors,
        "fixture": baseline["fixture"],
        "files": {
            "xyz": args.xyz.name,
            "density": args.density.name,
            "compareXyz": args.compare_xyz.name if args.compare_xyz else None,
            "compareDensity": args.compare_density.name if args.compare_density else None,
        },
        "primary": primary_summary,
        "comparison": comparison,
        "tolerances": declared,
        "errors": errors,
    }
    output = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(output, encoding="utf-8")
    print(output, end="")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
