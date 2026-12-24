"""Exercise the actual decision command using GitHub-style needs results."""

import json
import os
from pathlib import Path
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[2]
COMMAND = ["bash", str(ROOT / ".github/scripts/ci_decision.sh")]
DOCS = {
    "classify": "success",
    "docs": "success",
    "linux_oldest": "skipped",
    "linux_newest": "skipped",
    "quality": "skipped",
    "windows": "skipped",
    "macos": "skipped",
    "audit": "skipped",
}
CODE = dict(DOCS, linux_oldest="success", linux_newest="success", quality="success")
PLATFORM = dict(CODE, windows="success", macos="success")
DEPENDENCY = dict(PLATFORM, audit="success")


class DecisionTests(unittest.TestCase):
    def decision(
        self, docs_only, platform_sensitive, results, dependency_sensitive="false"
    ):
        needs = {
            job: {"result": result, "outputs": {}} for job, result in results.items()
        }
        return subprocess.run(
            COMMAND,
            cwd=ROOT,
            env=dict(
                os.environ,
                DOCS_ONLY=docs_only,
                PLATFORM_SENSITIVE=platform_sensitive,
                DEPENDENCY_SENSITIVE=dependency_sensitive,
                NEEDS_JSON=json.dumps(needs),
            ),
            capture_output=True,
            text=True,
        )

    def test_docs_route_requires_docs_and_intentional_runtime_skips(self):
        decision = self.decision("true", "false", DOCS)
        self.assertEqual(decision.returncode, 0, decision.stderr)
        for job in (
            "linux_oldest",
            "linux_newest",
            "quality",
            "windows",
            "macos",
            "audit",
        ):
            with self.subTest(job=job):
                decision = self.decision(
                    "true", "false", dict(DOCS, **{job: "success"})
                )
                self.assertNotEqual(decision.returncode, 0)

    def test_code_route_requires_both_linux_and_quality(self):
        decision = self.decision("false", "false", CODE)
        self.assertEqual(decision.returncode, 0, decision.stderr)
        decision = self.decision("false", "true", PLATFORM)
        self.assertEqual(decision.returncode, 0, decision.stderr)
        decision = self.decision("false", "true", DEPENDENCY, "true")
        self.assertEqual(decision.returncode, 0, decision.stderr)

    def test_required_dependency_failure_cancel_or_skip_cannot_pass(self):
        for job in DEPENDENCY:
            for result in ("failure", "cancelled", "skipped"):
                with self.subTest(job=job, result=result):
                    decision = self.decision(
                        "false", "true", dict(DEPENDENCY, **{job: result}), "true"
                    )
                    self.assertNotEqual(decision.returncode, 0)

    def test_lost_or_unexpected_needs_cannot_pass(self):
        for job in CODE:
            with self.subTest(job=job):
                missing = dict(CODE)
                del missing[job]
                decision = self.decision("false", "false", missing)
                self.assertNotEqual(decision.returncode, 0)
        decision = self.decision("false", "false", dict(CODE, unexpected="success"))
        self.assertNotEqual(decision.returncode, 0)

    def test_missing_or_inconsistent_classification_cannot_pass(self):
        for docs_only, platform in (("", "false"), ("false", ""), ("true", "true")):
            with self.subTest(docs_only=docs_only, platform=platform):
                decision = self.decision(docs_only, platform, CODE)
                self.assertNotEqual(decision.returncode, 0)
