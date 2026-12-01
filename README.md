# Graphene PFC Toolkit

Graphene PFC Toolkit is an independently maintained derivative of
[`abhpc/polygr-pfc`](https://github.com/abhpc/polygr-pfc). It provides a C
phase-field-crystal workflow for generating polycrystalline graphene density
fields and Extended XYZ coordinates. The original project history, MIT license,
and attribution are preserved; this repository is not an official upstream
release. See [NOTICE.md](NOTICE.md).

The default build targets the single-host CPU solver. MPI is an explicit build
and runtime option. The CUDA backend remains experimental and is not part of the
release correctness claims.

## Build

Requirements for Linux: a C11 compiler, FFTW 3.x with OpenMP support, and GNU
Make. For MPI, also install an MPI C compiler and FFTW-MPI.

```bash
git clone https://github.com/yousizaitianqiong/graphene-pfc-toolkit.git
cd graphene-pfc-toolkit
make
make mpi  # optional: builds polygr_mpi
```

If FFTW is installed outside the default search paths, pass its prefix through
the standard compiler flags:

```bash
make CPPFLAGS="-I/your/fftw/include" LDFLAGS="-L/your/fftw/lib"
make mpi CPPFLAGS="-I/your/fftw/include" LDFLAGS="-L/your/fftw/lib"
```

Optional post-processing utilities can be built with `make tools`. On Windows,
`build-windows.ps1` builds the single-host CPU executable and its runtime
dependencies.

## Run a two-stage sample

Inputs are resolved relative to the working directory. Run in a clean directory
so that checkpoints and generated output remain together:

```bash
repo_root="$PWD"
run_dir="$(mktemp -d)"
cp example/medium1.in example/medium2.in "$run_dir/"
(
  cd "$run_dir"
  "$repo_root/scripts/run_two_stage.sh" "$repo_root/polygr" \
    medium1 medium2 --xyz medium.xyz --threads 1
)
```

For MPI, build with `make mpi`. Start from the repository root on a filesystem
shared by all ranks. Each run writes its checkpoints and `medium-mpi.xyz` to a
new directory under `test-output/`. Use the MPI launcher supported by your site.

```bash
(
  set -e
  repo_root="$PWD"
  mkdir -p test-output
  mpi_dir=$(mktemp -d "$repo_root/test-output/mpi.XXXXXX")
  cp example/medium1.in example/medium2.in "$mpi_dir/"
  cd "$mpi_dir"
  mpirun -np 4 "$repo_root/scripts/run_two_stage.sh" \
    "$repo_root/polygr_mpi" medium1 medium2 --xyz medium-mpi.xyz --threads 1
)
```

The sample input files use fixed seed `34789847`. See
[`docs/reproducibility.md`](docs/reproducibility.md) for fixture checks,
validation tolerances, and the reproducible CPU/MPI workflow.

## Validation status

The release gate covers CPU and MPI builds and fixed-input numerical checks.
Density and coordinate comparisons use a maximum absolute error of `1e-6`; atom
IDs, species, coordination, ring fields, and grain-boundary labels must match
exactly. These are correctness checks, not performance claims. CUDA is
experimental and is not covered by this release's numerical equivalence gate.

## License and attribution

This project retains the upstream MIT license and source history. See
[`LICENSE`](LICENSE) and [`NOTICE.md`](NOTICE.md) for attribution and the
derivative scope.
