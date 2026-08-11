# Quick fixture 可复现基线

本页记录 `polygr-pfc` quick fixture 的输入、工具链、数值指标和容差。目标是验证求解结果，而不是只检查输出文件是否存在。

## 固定版本

- 上游：`abhpc/polygr-pfc@5c61484bab8c8e0fb84a3d9ca012df858645557c`
- 本 fork 基线：`yousizaitianqiong/polygr-pfc@be84437202fcdba57f1876553cad508c64171c77`
- 输入：`example/quick1.in`、`example/quick2.in`
- 随机种子：`34789847`
- 网格：`48 × 48`
- 最终步：`20`

2026-08-11 的本机 Windows 基线环境：

- Windows 11 家庭版，`10.0.26200`，x64
- MSYS2 UCRT64 GCC `16.1.0-5`
- FFTW `3.3.11-1`
- Microsoft MPI `10.1.12498.52`（仅记录；本机 Windows quick 未使用 MPI）
- CUDA Toolkit `13.3.73`（仅记录；CUDA 后端仍为 experimental，不参与正确性结论）

CI 固定使用 `ubuntu-24.04` 与 `windows-2022`。每次运行都会在日志中记录 GCC、FFTW、OpenMPI 和 Python 的实际包版本；失败时把版本文件和 fixture 输出上传为 Actions artifact。

## 验证命令

Windows：

```powershell
.\build-windows.ps1

New-Item -ItemType Directory -Path test-output\windows -Force
Copy-Item example\quick1.in, example\quick2.in -Destination test-output\windows
Push-Location test-output\windows
..\..\polygr.exe quick1 quick2 --xyz quick.xyz --threads 2
Pop-Location

python scripts\verify_quick.py `
  --baseline example\quick-baseline.json `
  --xyz test-output\windows\quick.xyz `
  --density test-output\windows\quick2-t-20.dat
```

Linux CPU 与两进程 MPI：

```bash
make CFLAGS="-O2 -std=c11 -Wall -Wextra -Wpedantic -Werror -fopenmp"
make mpi CFLAGS="-O2 -std=c11 -Wall -Wextra -Wpedantic -Werror -fopenmp"

mkdir -p test-output/cpu test-output/mpi
cp example/quick1.in example/quick2.in test-output/cpu/
cp example/quick1.in example/quick2.in test-output/mpi/
(cd test-output/cpu && ../../polygr quick1 quick2 --xyz quick.xyz --threads 2)
(cd test-output/mpi && mpirun -np 2 ../../polygr_mpi quick1 quick2 --xyz quick.xyz --threads 2)

python3 scripts/verify_quick.py \
  --baseline example/quick-baseline.json \
  --xyz test-output/cpu/quick.xyz \
  --density test-output/cpu/quick2-t-20.dat \
  --compare-xyz test-output/mpi/quick.xyz \
  --compare-density test-output/mpi/quick2-t-20.dat
```

## 科学指标

机器可读基线位于 [`example/quick-baseline.json`](../example/quick-baseline.json)。核心指标如下：

| 指标 | 期望值 |
|---|---:|
| 密度场元素数 | 2304 |
| 密度场均值 | -0.057549259874262466 |
| 密度场 RMS | 0.37441634631056286 |
| 碳原子数 | 52 |
| 配位数分布 | 3: 52 |
| 环尺寸分布 | 5: 30；6: 84；7: 42 |
| `gb != 0` 原子数 | 44 |

密度摘要、坐标边界、逐点密度与逐原子坐标的绝对容差均为 `1e-6`；原子 ID、元素、配位数、环尺寸和 `gb` 必须完全一致。本机 GCC/FFTW 在 1 线程与 2 线程间观测到的逐点最大密度差为 `3.9e-9`，逐原子最大坐标差为 `5.6e-9`，均显著低于门槛。

## CUDA 边界

`polygr_cuda` 只标记为 experimental。除非补齐同一 fixture 的 CPU/CUDA 逐点密度、原子拓扑与坐标等价验证，否则不得宣称 CUDA 加速结果正确，也不得只用运行时间或图片相似作为正确性证据。
