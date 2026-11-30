import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

from allocate_check import tutorial_worker, worker_id
from deploy_9w9h import HERE, adapt_template


class LocalRunnerTest(unittest.TestCase):
    def test_local_does_not_call_slurm(self):
        with patch.dict(os.environ, {"CF_LOCAL_RUN_ID": "local-aa9876543210"}, clear=True), \
             patch("allocate_check.subprocess.check_output") as slurm:
            self.assertEqual(worker_id(), "local-aa9876543210")
            slurm.assert_not_called()

    def test_local_mode_rejects_bad_context(self):
        for env in ({}, {"CF_LOCAL_RUN_ID": "24"},
                    {"CF_LOCAL_RUN_ID": "local-aa9876543210", "SLURM_JOB_ID": "24"}):
            with patch.dict(os.environ, env, clear=True):
                self.assertFalse(tutorial_worker())

    def test_slurm_mode_retains_node_check(self):
        with patch.dict(os.environ, {"SLURM_JOB_ID": "24", "SLURM_JOB_NODELIST": "node[1]"}, clear=True), \
             patch("allocate_check.socket.gethostname", return_value="node1.domain"), \
             patch("allocate_check.subprocess.check_output", return_value="node1\n") as slurm:
            self.assertEqual(worker_id(), "24")
            slurm.assert_called_once_with(["scontrol", "show", "hostnames", "node[1]"], text=True)

    def test_worker_adapter_and_shell_gate(self):
        for name in ("cpu_batch18.py", "prepare_historical.py", "rescue_step.py"):
            raw = (HERE / "templates" / (name + ".in")).read_bytes()
            updated = adapt_template(name, raw, HERE, Path(sys.executable))
            self.assertIn(b"tutorial_worker()", updated)
            self.assertNotIn(b"not os.getenv('SLURM_JOB_ID')", updated)
            compile(updated, name, "exec")
        shell = HERE / "templates/slurm/common_case.sh.in"
        adapted = adapt_template("common_case.sh", shell.read_bytes(), HERE, Path(sys.executable))
        env = dict(os.environ, CF_LOCAL_RUN_ID="local-aa9876543210")
        env.pop("SLURM_JOB_ID", None)
        env.pop("SLURM_JOB_NODELIST", None)
        subprocess.run(["bash", "-s"], input=adapted + b"\nrequire_cnode\n", env=env, check=True)


if __name__ == "__main__":
    unittest.main()
