# Quick fixture 可复现基线

本页记录 `polygr-pfc` quick fixture 的输入、工具链、数值指标和容差。目标是验证求解结果，而不是只检查输出文件是否存在。

## 固定版本

- 上游：`abhpc/polygr-pfc@5c61484bab8c8e0fb84a3d9ca012df858645557c`
- 派生项目代码基线：`yousizaitianqiong/polygr-pfc@5d95ca75c45448cbbb2a85831a58287fef7ae261`；发布仓库计划为 `yousizaitianqiong/graphene-pfc-toolkit`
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

## 确定性初始化

CPU 与 MPI 路径使用同一个 counter-based 64 位随机数生成器。固定非零 seed 时，每个随机值由 seed 与全局计数器确定，不依赖 C 运行库的 `rand()` 实现、MPI rank 数量或 OpenMP 线程数。MPI 的局部密度场使用全局网格索引取值，晶粒参数只在 rank 0 生成后广播；所有 rank 同步保留相同计数器位置。

输入 seed 为 `0` 时仍按原有语义使用当前时间，因此不属于可复现实验。需要复现的输入必须显式给出非零 seed。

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

Linux CI 还会逐点比较 CPU 与 MPI 第一阶段写出的 `quick1-t-20.dat`，使用
`1e-8` 最大绝对误差门槛，并验证每个值符合小数点后 9 位科学计数法。状态文件
统一该精度，避免第二阶段重新载入时因后端输出格式不同而累积额外量化误差。

## 科学指标

机器可读基线位于 [`example/quick-baseline.json`](../example/quick-baseline.json)。核心指标如下：

| 指标 | 期望值 |
|---|---:|
| 密度场元素数 | 2304 |
| 密度场均值 | -0.06538400809151358 |
| 密度场 RMS | 0.4107799406626412 |
| 碳原子数 | 48 |
| 配位数分布 | 3: 48 |
| 环尺寸分布 | 5: 20；6: 96；7: 28 |
| `gb != 0` 原子数 | 31 |

密度摘要、坐标边界、逐点密度与逐原子坐标的绝对容差均为 `1e-6`；原子 ID、元素、配位数、环尺寸和 `gb` 必须完全一致。本机 GCC/FFTW 在 1 线程与 2 线程间观测到的逐点最大密度差为 `1.1e-9`，逐原子最大坐标差为 `5.0e-10`，均显著低于门槛。

## CUDA 边界

`polygr_cuda` 只标记为 experimental。除非补齐同一 fixture 的 CPU/CUDA 逐点密度、原子拓扑与坐标等价验证，否则不得宣称 CUDA 加速结果正确，也不得只用运行时间或图片相似作为正确性证据。

## Medium CPU/MPI 验证

`example/medium1.in` 和 `example/medium2.in` 固定 seed `34789847`，输入 SHA-256 分别为：

- `medium1.in`：`0c4e016f8fcf382528accd0b41884504d7f680881c1531e8855e538f59614dcf`
- `medium2.in`：`e59168d92ddba160c4404177f61abeae90b0b1eab8381aaae8a21b665028e81b`

在集群上逐级执行 CPU 单 rank、单节点 4 ranks × 8 threads、双节点 4 ranks/node × 8 threads。每个配置以独立工作目录运行两阶段输入并保存退出码。此矩阵用于检查求解器结果，不据此宣称加速。

将 CPU 单线程输出作为参考，把其他配置的最终密度文件与 Extended XYZ 一并传给 `scripts/compare_runs.py`：

```bash
python3 scripts/compare_runs.py \
  --reference-density cpu-t1/medium2-t-200.dat \
  --reference-xyz cpu-t1/medium.xyz \
  --candidate-density mpi-r4-t8/medium2-t-200.dat \
  --candidate-xyz mpi-r4-t8/medium.xyz \
  --tolerance 1e-6 \
  --report mpi-r4-t8/comparison.json
```

验收条件为 density/坐标逐点最大绝对误差不超过 `1e-6`，离散原子字段差异为 0。提交证据前需检查作业退出码，并对输入、程序提交、验证 JSON 和脱敏日志计算 SHA-256。此前 `5d95ca7` 分支的快速与 medium 验证摘要保存在 [`reproducibility/evidence/5d95ca7/release-predecessor.json`](../reproducibility/evidence/5d95ca7/release-predecessor.json)；它是前序提交证据，不能替代当前发布提交的重跑。
