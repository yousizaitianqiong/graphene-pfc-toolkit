#!/usr/bin/env python3
"""逐点比较两个 PFC 密度场状态文件。"""

from __future__ import annotations

import argparse
import json
import math
import re
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--max-abs-tolerance", type=float, required=True)
    parser.add_argument("--fraction-digits", type=int)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    if not 0 <= args.max_abs_tolerance < math.inf:
        parser.error("--max-abs-tolerance must be finite and non-negative")
    return args


def read_density(path: Path, fraction_digits: int | None) -> list[float]:
    values: list[float] = []
    tokens = path.read_text(encoding="utf-8").split()
    pattern = None
    if fraction_digits is not None:
        if fraction_digits < 0:
            raise ValueError("--fraction-digits 不能为负数")
        pattern = re.compile(rf"^[+-]?\d\.\d{{{fraction_digits}}}e[+-]\d{{2,}}$")
    for index, token in enumerate(tokens, start=1):
        if pattern is not None and pattern.fullmatch(token) is None:
            raise ValueError(
                f"{path.name} 第 {index} 个值不符合小数点后 {fraction_digits} 位科学计数法"
            )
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


def main() -> int:
    args = parse_args()
    reference = read_density(args.reference, args.fraction_digits)
    candidate = read_density(args.candidate, args.fraction_digits)
    errors: list[str] = []

    if len(reference) != len(candidate):
        errors.append(f"密度场长度不一致：{len(reference)} != {len(candidate)}")
        max_abs = None
        rms = None
    else:
        differences = [abs(left - right) for left, right in zip(reference, candidate)]
        max_abs = max(differences)
        rms = math.sqrt(math.fsum(value * value for value in differences) / len(differences))
        if max_abs > args.max_abs_tolerance:
            errors.append(
                "密度场逐点最大误差超出容差："
                f"{max_abs:.6g} > {args.max_abs_tolerance:.6g}"
            )

    report = {
        "ok": not errors,
        "reference": str(args.reference),
        "candidate": str(args.candidate),
        "count": len(reference),
        "candidateCount": len(candidate),
        "maxAbs": max_abs,
        "rms": rms,
        "maxAbsTolerance": args.max_abs_tolerance,
        "fractionDigits": args.fraction_digits,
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
