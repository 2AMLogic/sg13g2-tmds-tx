"""Exercise run and selftest against faulty copies of a working PDK install."""

import contextlib
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from sim.harness import cli
from sim.harness.pdk import find_pdk


class HvPreflight(unittest.TestCase):
    def test_rejects_bad_install_before_grid(self):
        source = find_pdk()
        ngspice_dir = Path("libs.tech/ngspice")
        cases = [
            ("missing identity", None, None, "PDK identity mismatch"),
            ("wrong identity", "other-release", None, "PDK identity mismatch"),
            ("missing QS model", source.version, "missing", "OSDI load failed"),
            ("wrong NQS model", source.version, "incompatible", "OSDI load failed"),
            ("host preload", source.version, "preload", "OSDI load failed"),
        ]
        for case, revision, fault, diagnostic in cases:
            with self.subTest(case=case), tempfile.TemporaryDirectory() as directory:
                variant = Path(directory) / "test pdk"
                models = variant / ngspice_dir
                osdi = models / "osdi"
                osdi.mkdir(parents=True)
                (models / "models").symlink_to(source.model_lib.parent)
                if revision is not None:
                    (variant / "SOURCES").write_text(revision + "\n")
                for name in ("psp103", "psp103_nqs"):
                    if fault == "missing" and name == "psp103":
                        continue
                    # Valid library, incompatible device type for the RF model.
                    target = "psp103" if fault in ("incompatible", "preload") else name
                    (osdi / f"{name}.osdi").symlink_to(
                        source.path / ngspice_dir / "osdi" / f"{target}.osdi"
                    )

                env = {**os.environ, "IHP_PDK_PATH": str(variant)}
                if fault == "preload":
                    # A host spinit that registers working models first.
                    scripts = Path(directory) / "host-scripts"
                    scripts.mkdir()
                    good = source.path / ngspice_dir / "osdi"
                    (scripts / "spinit").write_text("".join(
                        f"osdi '{good}/{name}.osdi'\n" for name in ("psp103", "psp103_nqs")
                    ))
                    env["SPICE_SCRIPTS"] = str(scripts)

                scratch = Path(directory) / "grid"
                for command in ("run", "selftest"):
                    args = [sys.executable, "-m", "sim.harness.cli", command, "sim/hv-pair",
                            "--workdir", str(scratch)]
                    if command == "run":
                        args.extend(("--nominal", "--no-write"))
                    result = subprocess.run(
                        args, capture_output=True, text=True,
                        env=env,
                    )
                    self.assertEqual(result.returncode, 3 if fault is None else 1, result.stderr)
                    self.assertIn(diagnostic, result.stderr)
                    self.assertFalse(scratch.exists(), f"{command} started the grid")

    def test_input_errors_precede_model_probe(self):
        policy = cli.EvidencePolicyError("bad raw_evidence")
        cases = [
            ("evidence policy", ["--nominal", "--no-write"], policy, 1, "bad raw_evidence"),
            ("subset reason", ["--nominal"], None, 2, "--subset-reason"),
            ("supersedes", ["--supersedes", "no-such-record"], None, 2, "--supersedes"),
        ]
        for case, extra, error, code, diagnostic in cases:
            with self.subTest(case=case), tempfile.TemporaryDirectory() as directory:
                scratch = Path(directory) / "grid"
                stderr = io.StringIO()
                with mock.patch.object(cli, "check_hv_models") as probe, \
                        mock.patch.object(cli, "load_raw_evidence", side_effect=error), \
                        contextlib.redirect_stderr(stderr):
                    result = cli.main(["run", "sim/hv-pair", "--workdir", str(scratch), *extra])
                self.assertEqual(result, code, stderr.getvalue())
                self.assertIn(diagnostic, stderr.getvalue())
                probe.assert_not_called()
                self.assertFalse(scratch.exists())
