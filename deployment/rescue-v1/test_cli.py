"""Offline CLI contract tests. Fixtures are synthetic, not scientific output."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import cli


class TutorialCLI(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.work = Path(folder.name)
        self.run_dir = self.work / "run-01"
        self.result = self.run_dir / "result"
        self.job = "local-0123456789ab"

    def command(self, action, *args):
        return subprocess.run(
            ["bash", "-c", 'source ./cryoforge && cryoforge "$@"', "test",
             action, "--work", str(self.work), *args],
            cwd=cli.ROOT, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
            capture_output=True, text=True, timeout=20)

    def write(self, path, value):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(value if isinstance(value, str) else json.dumps(value))

    def fixture(self):
        root = self.run_dir
        self.write(root / "SUBMISSION.json", {"case": "9W9H", "job": self.job})
        self.write(root / ".tutorial-9W9H-job/job-id", self.job)
        for group in cli.CASE.GROUPS:
            phase = "phase20_rescue_final_qc.sbatch" if group == "rescue_final" else group
            self.write(root / "case_status/9W9H" / (group + ".json"), {
                "job": self.job, "status": "completed", "utc": "test",
                "phases": [{"status": "completed", "exit_code": 0, "phase": phase}]})
        sample = root / cli.CASE.SAMPLE
        initial = sample / "runtime_inputs/modelangelo_init_runtime_canonical.pdb"
        initial.parent.mkdir(parents=True)
        shutil.copyfile(cli.deploy.EX / "inputs/initial.pdb", initial)
        run = sample / "cryoforge_v1_runtime/unresolved_rescue_v1"
        final = run / "final/CryoForge_postQC_rescue_v1.cif"
        self.write(final, "data_TEST_ONLY")
        self.write(final.parent / "rescue_v1_sha256.tsv", f"{cli.CASE.sha(final)}  {final}\n")
        qc = run / "final_qc"
        self.write(qc / "qscore/qscore_summary.json", {"status": "completed",
                   "return_code": 0, "inputs": {"model": str(final)}, "metrics": {"overall_average_q": 0.1}})
        self.write(qc / "residue_geometry/clashscore.json", {
            "model_name": str(final), "summary_results": {"test": {"clashscore": 1.0}}})
        for filename in ("qscore/qscore_residue_scores.tsv", "phenix/validation_cryoem.stdout.log",
                         "residue_geometry/ramalyze.json", "residue_geometry/rotalyze.json",
                         "halfmap_proxy/residue_halfmap_density_proxy.summary.json"):
            self.write(qc / filename, "TEST_ONLY")
        self.write(run / "final_qc_and_audit_sha256.tsv",
                   "".join(f"{cli.CASE.sha(p)}  {p}\n" for p in qc.rglob("*") if p.is_file()))
        cli.CASE.collect(root, root / "9W9H-postQC.zip")

    def test_report_rebuild_repeat_and_reject_corruption(self):
        self.fixture()
        for attempt in range(2):
            result = self.command("report", "--case", "9W9H")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(self.job, result.stdout)
            self.assertIn('href="final.cif"', (self.result / "QC.html").read_text())
        self.write(self.result / "final.cif", "tampered")
        self.assertNotEqual(self.command("report", "--case", "9W9H").returncode, 0)
        self.assertEqual((self.result / "final.cif").read_text(), "tampered")

    def test_mismatched_archive(self):
        self.fixture()
        self.write(self.run_dir / "SUBMISSION.json", {"case": "9W9H", "job": "local-aaaaaaaaaaaa"})
        self.write(self.run_dir / ".tutorial-9W9H-job/job-id", "local-aaaaaaaaaaaa")
        self.assertNotEqual(self.command("report", "--case", "9W9H").returncode, 0)
        self.assertFalse(self.result.exists())

    def test_no_stale_fallback_or_relaunch(self):
        self.write(self.result / "QC.html", "old page")
        self.assertNotEqual(self.command("report", "--case", "9W9H").returncode, 0)
        self.assertNotEqual(self.command("run", "--example", "9W9H").returncode, 0)
        self.assertNotEqual(self.command("run", "--example", "OTHER").returncode, 0)
        self.assertNotEqual(self.command("report", "--case", "9W9H", "--run-name", "../old").returncode, 0)
        self.assertFalse((self.work / "maps").exists())

    def test_prepare_and_dispatch_only_after_checks(self):
        py = self.work / "venv/bin/python"
        site = self.work / "site.json"
        with (patch.object(cli.local_9w9h, "check_workstation"),
              patch.object(cli, "verify", return_value=(py, site)),
              patch.object(cli.CASE, "inputs") as inputs,
              patch.object(cli.deploy, "priors") as priors,
              patch.object(cli.subprocess, "run") as run,
              patch.object(cli, "report") as report):
            cli.launch(self.work, self.run_dir)
            inputs.assert_called_once_with(self.work / "maps", True)
            priors.assert_called_once_with(self.work / "priors", True)
            run.assert_called_once_with([py, "-B", cli.DEP / "local_9w9h.py", site, self.run_dir,
                                         self.work / "maps", self.work / "priors"], check=True)
            report.assert_called_once_with(self.run_dir, False)

    def test_partial_run(self):
        self.fixture()
        self.write(self.run_dir / "case_status/9W9H/stage23.json", {"status": "running"})
        self.assertNotEqual(self.command("report", "--case", "9W9H").returncode, 0)
        self.assertFalse(self.result.exists())


if __name__ == "__main__":
    unittest.main()
