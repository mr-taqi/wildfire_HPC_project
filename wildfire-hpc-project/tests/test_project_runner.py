"""Permanent regression tests for the universal project runner."""

import importlib.util
import sys
import tempfile
import types
import unittest

from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]

SPEC = importlib.util.spec_from_file_location(
    "wildfire_project_runner",
    ROOT / "scripts/run_project.py",
)

runner = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runner)


class HistoricalLogTests(unittest.TestCase):

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)

        self.log = Path(self.directory.name) / "historical.log"

        self.valid = (
            "Final burning cells: 26880\n"
            "Completed updates: 60\n"
            "MPI HISTORICAL ENVIRONMENTAL SIMULATION PASSED\n"
        )

    def write_log(self, content):
        self.log.write_text(content, encoding="utf-8")

    def assert_rejected(self, content, message):
        self.write_log(content)

        with self.assertRaisesRegex(RuntimeError, message):
            runner.historical_check(self.log)

    def test_r01_valid_historical_result(self):
        self.write_log(self.valid)
        runner.historical_check(self.log)

    def test_r02_wrong_burning_cell_count(self):
        self.assert_rejected(
            self.valid.replace("26880", "26879"),
            "Unexpected historical result",
        )

    def test_r03_incomplete_simulation(self):
        self.assert_rejected(
            self.valid.replace(
                "Completed updates: 60",
                "Completed updates: 59",
            ),
            "Incomplete historical simulation",
        )

    def test_r04_missing_correctness_marker(self):
        self.assert_rejected(
            self.valid.replace(
                "MPI HISTORICAL ENVIRONMENTAL SIMULATION PASSED",
                "",
            ),
            "MPI historical correctness audit missing",
        )

    def test_r05_obsolete_reached_cell_field(self):
        self.assert_rejected(
            self.valid.replace(
                "Final burning cells",
                "Final reached cells",
            ),
            "Expected one Final burning cells field",
        )

    def test_r06_missing_burning_cell_field(self):
        self.assert_rejected(
            self.valid.replace(
                "Final burning cells: 26880\n",
                "",
            ),
            "Expected one Final burning cells field",
        )

    def test_r07_duplicate_burning_cell_field(self):
        self.assert_rejected(
            self.valid + "Final burning cells: 26880\n",
            "Expected one Final burning cells field",
        )

    def test_r08_missing_completed_updates(self):
        self.assert_rejected(
            self.valid.replace(
                "Completed updates: 60\n",
                "",
            ),
            "Expected one Completed updates field",
        )


class EndOfCommandInspection(Exception):
    """Stop before geographical raster comparison."""


class GeographicalCommandTests(unittest.TestCase):

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)

        self.output = Path(self.directory.name)
        self.calls = []

    def inspect_commands(self):

        def capture(command, env=None, log=None):
            command = [str(item) for item in command]

            self.calls.append({
                "command": command,
                "env": env,
                "log": log,
                "sequential_exists": (
                    self.output / "sequential"
                ).exists(),
                "openmp_exists": (
                    self.output / "openmp_4"
                ).exists(),
                "mpi_exists": (
                    self.output / "mpi_4"
                ).is_dir(),
            })

            if len(self.calls) == 4:
                raise EndOfCommandInspection()

        # These tests isolate orchestration. Real raster
        # comparison is exercised by the full demonstration.
        fake_modules = {
            "numpy": types.ModuleType("numpy"),
            "rasterio": types.ModuleType("rasterio"),
        }

        with patch.dict(sys.modules, fake_modules):
            with patch.object(runner, "run", side_effect=capture):
                with self.assertRaises(EndOfCommandInspection):
                    runner.verify_geographical_outputs(self.output)

        self.assertEqual(len(self.calls), 4)

        self.assertEqual(
            self.calls[0]["env"]["WILDFIRE_EXECUTION_MODE"],
            "sequential",
        )

        self.assertEqual(
            self.calls[1]["env"]["WILDFIRE_EXECUTION_MODE"],
            "openmp",
        )

        self.assertIn(
            str(runner.BUILD / "wildfire_mpi_environmental_sim"),
            self.calls[2]["command"],
        )

        self.assertIn(
            str(ROOT / "scripts/reconstruct_mpi_geotiffs.py"),
            self.calls[3]["command"],
        )

    def test_r09_sequential_directory_ownership(self):
        self.inspect_commands()

        call = self.calls[0]

        self.assertFalse(call["sequential_exists"])

        self.assertEqual(
            call["command"][-1],
            str(self.output / "sequential"),
        )

    def test_r10_openmp_directory_ownership(self):
        self.inspect_commands()

        call = self.calls[1]

        self.assertFalse(call["openmp_exists"])

        self.assertEqual(
            call["command"][-1],
            str(self.output / "openmp_4"),
        )

    def test_r11_mpi_directory_creation(self):
        self.inspect_commands()

        call = self.calls[2]

        self.assertTrue(call["mpi_exists"])

        self.assertEqual(
            call["command"][-1],
            str(self.output / "mpi_4" / "result"),
        )

    def test_r12_reconstruction_reference_file(self):
        self.inspect_commands()

        command = self.calls[3]["command"]

        self.assertEqual(command.count("--reference"), 1)

        reference = command[command.index("--reference") + 1]

        self.assertEqual(
            reference,
            str(self.output / "sequential" / "fire_state.tif"),
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
