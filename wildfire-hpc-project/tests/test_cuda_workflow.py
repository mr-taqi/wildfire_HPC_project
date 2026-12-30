"""Regression tests for CUDA workflow integrity and mode selection."""
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import run_cuda_workflow as w


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.file = self.root / "data.bin"
        self.file.write_bytes(b"test")
        self.manifest = self.root / "SHA256SUMS"
        self.line = w.digest(self.file) + "  data.bin\n"
        self.manifest.write_text(self.line)

    def test_manifest(self):
        self.assertEqual(w.verify_manifest(self.manifest, self.root, {"data.bin"}),
                         {"data.bin": w.digest(self.file)})

    def test_corruption(self):
        self.file.write_bytes(b"changed")
        with self.assertRaises(RuntimeError):
            w.verify_manifest(self.manifest, self.root)

    def test_duplicate(self):
        self.manifest.write_text(self.line * 2)
        with self.assertRaises(RuntimeError):
            w.verify_manifest(self.manifest, self.root)

    def test_path_escape(self):
        self.manifest.write_text(self.line.replace("data.bin", "../data.bin"))
        with self.assertRaises(RuntimeError):
            w.verify_manifest(self.manifest, self.root)

    def test_missing_coverage(self):
        with self.assertRaises(RuntimeError):
            w.verify_manifest(self.manifest, self.root, {"data.bin", "other.bin"})

    def test_invalid_hash(self):
        self.manifest.write_text("z" * 64 + "  data.bin\n")
        with self.assertRaises(RuntimeError):
            w.verify_manifest(self.manifest, self.root)

    def test_unique_field(self):
        self.assertEqual(w.field("x: 12\n", "x"), "12")
        with self.assertRaises(RuntimeError):
            w.field("x: 12\nx: 13\n", "x")

    def test_synthetic(self):
        log = self.root / "synthetic.log"
        text = ("Exact discrete comparisons: 840072\n"
                "Progress comparisons: 3360288\n"
                "Maximum progress error: 7.10543e-15\n"
                "ALL CUDA EQUIVALENCE TESTS PASSED\n")
        log.write_text(text)
        self.assertEqual(w.synthetic_log(log)["progress_comparisons"], 3360288)
        log.write_text(text.replace("7.10543e-15", "1e-7"))
        with self.assertRaises(RuntimeError):
            w.synthetic_log(log)

    def test_evidence_dispatch(self):
        with patch.object(w, "evidence") as mode:
            w.main(["cuda-evidence", "--validation", "v", "--benchmark", "b",
                    "--cpu-reference", "r", "--output", "o"])
            self.assertFalse(mode.call_args[0][0].fresh_cpu)

    def test_fresh_cpu_dispatch(self):
        with patch.object(w, "evidence") as mode:
            w.main(["cuda-evidence", "--validation", "v", "--benchmark", "b",
                    "--fresh-cpu", "--output", "o"])
            self.assertTrue(mode.call_args[0][0].fresh_cpu)

    def test_live_dispatch(self):
        with patch.object(w, "live") as mode:
            w.main(["cuda-live", "--build-dir", "b", "--grid", "g",
                    "--weather", "w", "--output", "o"])
            self.assertEqual(mode.call_args[0][0].mode, "cuda-live")

    def test_live_login_node_rejected(self):
        with patch.object(w.sys, "platform", "linux"), \
             patch.object(w.socket, "gethostname", return_value="login02"):
            with self.assertRaisesRegex(RuntimeError, "login node"):
                w.live(None)

    def test_missing_reference(self):
        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):
                w.main(["cuda-evidence", "--validation", "v", "--benchmark", "b",
                        "--output", "o"])

    def test_provenance_report(self):
        report = {"mode": "IMPORTED_PARAM_CUDA_EVIDENCE", "live_cuda_execution": False}
        with contextlib.redirect_stdout(io.StringIO()):
            w.write_report(self.root, report)
        self.assertEqual(json.loads((self.root / "workflow_report.json").read_text()), report)


if __name__ == "__main__":
    unittest.main()
