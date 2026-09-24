"""Integration tests for CPU/MPI scientific-output comparison."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


REPOSITORY = Path(__file__).resolve().parents[1]
COMPARATOR = REPOSITORY / "scripts" / "compare_runs.py"
PROPERTIES = (
    'Properties="id:I:1:species:S:1:pos:R:3:coordination:I:1:'
    'ring0:I:1:ring1:I:1:ring2:I:1:gb:I:1:Radius:R:1:Color:R:3"'
)


class CompareRunsTests(unittest.TestCase):
    def run_comparison(self, root: Path, candidate_value: str, candidate_gb: str = "1"):
        reference_density = root / "reference.dat"
        candidate_density = root / "candidate.dat"
        reference_xyz = root / "reference.xyz"
        candidate_xyz = root / "candidate.xyz"
        report = root / "comparison.json"

        reference_density.write_text("0.1 0.2\n", encoding="utf-8")
        candidate_density.write_text(f"0.1 {candidate_value}\n", encoding="utf-8")
        header = f'2\n{PROPERTIES} pbc="T T F"\n'
        atoms = (
            "1 C 0 0 0 3 0 1 0 1 1 0 0 0\n"
            "2 C 1 0 0 3 0 1 0 {gb} 1 0 0 0\n"
        )
        reference_xyz.write_text(header + atoms.format(gb="1"), encoding="utf-8")
        candidate_xyz.write_text(header + atoms.format(gb=candidate_gb), encoding="utf-8")
        completed = subprocess.run(
            [
                sys.executable,
                str(COMPARATOR),
                "--reference-density",
                str(reference_density),
                "--reference-xyz",
                str(reference_xyz),
                "--candidate-density",
                str(candidate_density),
                "--candidate-xyz",
                str(candidate_xyz),
                "--report",
                str(report),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        return completed, json.loads(report.read_text(encoding="utf-8"))

    def test_identical_runs_pass_and_write_machine_readable_report(self):
        with tempfile.TemporaryDirectory() as temporary:
            completed, report = self.run_comparison(Path(temporary), "0.2")
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
        self.assertTrue(report["ok"])
        self.assertEqual(report["comparison"]["xyzDiscreteMismatchCount"], 0)

    def test_density_error_above_tolerance_fails(self):
        with tempfile.TemporaryDirectory() as temporary:
            completed, report = self.run_comparison(Path(temporary), "0.20001")
        self.assertEqual(completed.returncode, 1)
        self.assertFalse(report["ok"])
        self.assertGreater(report["comparison"]["densityMaxAbs"], 1e-6)

    def test_discrete_field_mismatch_fails(self):
        with tempfile.TemporaryDirectory() as temporary:
            completed, report = self.run_comparison(
                Path(temporary), "0.2", candidate_gb="0"
            )
        self.assertEqual(completed.returncode, 1)
        self.assertFalse(report["ok"])
        self.assertEqual(report["comparison"]["xyzDiscreteMismatchCount"], 1)


if __name__ == "__main__":
    unittest.main()
