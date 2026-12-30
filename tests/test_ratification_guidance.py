"""Exercise the documented status command against offline review fixtures."""

import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest


REPO = "example-fixtures/ratification"
HEAD = "1" * 40


def review(comment_id, key, verdict, text):
    reviewer = f"{key}-reviewer"
    return {
        "id": comment_id,
        "user": {"login": reviewer, "type": "User"},
        "author_association": "MEMBER",
        "created_at": "2026-12-26T12:00:00Z",
        "html_url": f"https://github.com/{REPO}/pull/7#issuecomment-{comment_id}",
        "body": (
            f"<!-- RATIFY-KEY: {key} verdict={verdict} block={REPO}#7 "
            f"sha={HEAD} reviewer={reviewer} date=2026-12-26 -->\n\n"
            f"reviewer={reviewer}\nReviewed head: {HEAD}\n\nVerdict:\n\n{text}\n"
        ),
    }


class RatificationGuidanceTest(unittest.TestCase):
    def test_process_record_with_ratification_hold(self):
        guide = (Path(__file__).resolve().parents[1] / "CLAUDE.md").read_text(encoding="utf-8")
        example = "loom-daemon ratification-lane status <PR>"
        for literal in (example, "GATE: PASS", "not-applicable", "Out-of-scope rows"):
            self.assertIn(f"`{literal}`", guide)
        daemon = shutil.which("loom-daemon")
        self.assertIsNotNone(daemon, "Loom must be installed to run the status command")
        command = [daemon, *example.replace("<PR>", "7").split()[1:]]

        ee = review(11, "ee", "approve", "Reviewed the verification record.")
        market_missing_rows = review(12, "market", "not-applicable", "Out of scope.")
        market = review(
            12, "market", "not-applicable",
            "### Out-of-scope rows\n\n"
            "| Row | Why it is out of scope |\n"
            "| --- | --- |\n"
            "| Verification record format | Internal workflow buyers cannot observe |",
        )
        cases = [
            ("EE only", HEAD, [ee], "GATE: HOLD — waiting on: market key."),
            ("Missing row list", HEAD, [ee, market_missing_rows], "row list is missing"),
            ("Documented market verdict", HEAD, [ee, market], "GATE: PASS"),
            ("New head", "2" * 40, [ee, market], "GATE: HOLD — waiting on: ee key, market key."),
        ]

        with TemporaryDirectory(prefix="ratification-guidance-") as directory:
            root = Path(directory)
            gh = root / "gh"
            gh.write_text(
                "#!/bin/sh\n"
                'case "$*" in\n'
                '  "api "*"/pulls/7") response=pr.json ;;\n'
                '  "api "*"/issues/7/comments"*) response=comments.json ;;\n'
                '  *) echo "Unexpected forge request" >&2; exit 64 ;;\n'
                "esac\n"
                "printf 'HTTP/2.0 200 OK\\r\\n\\r\\n'\n"
                'cat "$response"\n',
                encoding="utf-8",
            )
            gh.chmod(0o755)
            env = {
                "PATH": os.pathsep.join([directory, os.defpath]),
                "TMPDIR": directory,
                "XDG_CACHE_HOME": str(root / "cache"),
                "XDG_CONFIG_HOME": str(root / "config"),
                "XDG_STATE_HOME": str(root / "state"),
            }
            subprocess.run(["git", "init", "-q"], cwd=root, env=env, check=True)
            subprocess.run(
                ["git", "remote", "add", "origin", f"https://github.com/{REPO}.git"],
                cwd=root, env=env, check=True,
            )
            for label, head, comments, expected in cases:
                with self.subTest(label=label):
                    pr = {
                        "state": "open", "head": {"sha": head}, "base": {"ref": "main"},
                        "user": {"login": "design-author", "type": "User"},
                    }
                    (root / "pr.json").write_text(json.dumps(pr), encoding="utf-8")
                    (root / "comments.json").write_text(json.dumps(comments), encoding="utf-8")
                    result = subprocess.run(
                        command, cwd=root, env=env, capture_output=True, text=True, timeout=20,
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertIn(expected, result.stdout)
