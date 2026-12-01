"""Check one linear PFC step against the analytical decay of a Fourier mode."""

import math
import subprocess
import sys
import tempfile
from pathlib import Path


def check_mode(command, height, mode_y):
    width = 2 * height
    dt = 0.02
    # Each row spans a whole period and attains both -1 and 1. Restart
    # normalization with mean 0 and amplitude 2 preserves this field.
    initial = [
        math.cos(math.tau * (x / width + mode_y * y / height))
        for y in range(height)
        for x in range(width)
    ]
    k_squared = (math.tau / width) ** 2 + (math.tau * mode_y / height) ** 2
    eigenvalue = (1 - k_squared) ** 2
    decay = math.exp(-dt * eigenvalue)
    expected_energy = eigenvalue / 4  # mean(cos^2) / 2

    with tempfile.TemporaryDirectory() as directory:
        run = Path(directory)
        (run / "field.dat").write_text("".join(f"{v:.17g}\n" for v in initial), encoding="ascii")
        (run / "mode.in").write_text(
            f"O 1 1\nA {width} {height}\nI 2 field.dat 0 2\nM 0 1 0 0 0\nR 1 1 1 {dt} 0\n",
            encoding="ascii",
        )
        subprocess.run([*command, "mode"], cwd=run, check=True, timeout=45)
        density = [float(v) for v in (run / "mode-t-1.dat").read_text().split()]
        rows = [line.split() for line in (run / "mode.out").read_text().splitlines()]

    if len(density) != len(initial) or not all(math.isfinite(v) for v in density):
        raise ValueError("Expected one finite density per grid point")
    if [int(row[0]) for row in rows] != [0, 1]:
        raise ValueError("Expected diagnostics for steps 0 and 1")
    energy = float(rows[0][4])
    max_error = max(abs(v - original * decay) for v, original in zip(density, initial))
    print(f"H={height} mode_y={mode_y} density_max_error={max_error:.9g} "
          f"initial_energy={energy:.9f} expected_energy={expected_energy:.9f}", flush=True)
    return max_error <= 1e-7 and abs(energy - expected_energy) <= 1e-7


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("Usage: check_fourier_mode.py [LAUNCHER ...] /absolute/path/to/solver [ARGS ...]")
    # Check both signs on an odd grid and the Nyquist frequency on an even grid.
    results = [check_mode(sys.argv[1:], height, m) for height, m in ((5, 2), (5, -2), (6, 3))]
    sys.exit(0 if all(results) else 1)
