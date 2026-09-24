#!/usr/bin/env bash
# 在同一个作业和工作目录内顺序运行两个固定输入阶段。
set -euo pipefail

if (( $# < 3 )); then
  printf 'Usage: %s BINARY FIRST_INPUT SECOND_INPUT [PROGRAM_ARGS...]\n' "$0" >&2
  exit 2
fi

binary=$1
first=$2
second=$3
shift 3
"$binary" "$first" "$second" "$@"
