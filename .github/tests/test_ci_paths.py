"""Exercise changed paths and both routes using actual Git history."""

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
SHARED = ROOT / ".ecosystem/scripts/ci_policy.py"
PLATFORM = ROOT / ".github/scripts/ci_paths.py"


class ChangeTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.git("init", "-b", "main")
        self.git("config", "user.name", "CI test")
        self.git("config", "user.email", "ci@example.invalid")
        self.write("README.md", "# Readme")
        self.write("src/pyfolio/pos.py", "x = 1")
        self.write("pyproject.toml", "[project]\nname = 'example'")
        self.base = self.commit()

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root, text=True).strip()

    def write(self, name, text):
        target = self.root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text + "\n")

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-m", "Fixture")
        return self.git("rev-parse", "HEAD")

    def route(self, event, event_name="pull_request"):
        event_file = self.root / "event.json"
        output = self.root / "github-output"
        event_file.write_text(json.dumps(event))
        env = dict(
            os.environ,
            GITHUB_EVENT_NAME=event_name,
            GITHUB_EVENT_PATH=str(event_file),
            GITHUB_WORKSPACE=str(self.root),
            GITHUB_SHA=self.git("rev-parse", "HEAD"),
            GITHUB_OUTPUT=str(output),
        )
        subprocess.run(
            ["python3", str(SHARED), "classify"], cwd=self.root, env=env, check=True
        )
        outputs = dict(line.split("=", 1) for line in output.read_text().splitlines())
        docs_only = outputs["docs_only"]
        output.unlink()
        subprocess.run(
            ["python3", str(PLATFORM)],
            cwd=self.root,
            env=dict(env, DOCS_ONLY=docs_only),
            check=True,
        )
        native = dict(line.split("=", 1) for line in output.read_text().splitlines())
        return docs_only, native["platform_sensitive"], native["dependency_sensitive"]

    def classify(self, head, base=None):
        event = {
            "pull_request": {"base": {"sha": base or self.base}, "head": {"sha": head}}
        }
        return self.route(event)

    def test_readme_only_skips_runtime(self):
        self.write("README.md", "# Updated")
        self.assertEqual(self.classify(self.commit()), ("true", "false", "false"))

    def test_numerical_fix_runs_linux_without_extra_platforms(self):
        self.write("src/pyfolio/pos.py", "x = 2")
        self.assertEqual(self.classify(self.commit()), ("false", "false", "false"))

    def test_dependency_metadata_change_requires_representative_platforms(self):
        self.write("pyproject.toml", "[project]\nname = 'changed'")
        self.assertEqual(self.classify(self.commit()), ("false", "true", "true"))

    def test_plot_backend_configuration_requires_platforms_without_dependency_audit(
        self,
    ):
        self.write("tests/matplotlibrc", "backend: Agg")
        self.assertEqual(self.classify(self.commit()), ("false", "true", "false"))

    def test_main_push_uses_complete_before_after_diff(self):
        self.write("src/pyfolio/pos.py", "x = 2")
        self.commit()
        self.write("README.md", "# Last commit is prose")
        head = self.commit()
        self.assertEqual(
            self.route({"before": self.base, "after": head}, "push"),
            ("false", "false", "false"),
        )

    def test_runtime_rename_into_prose_cannot_skip_linux(self):
        (self.root / "docs").mkdir()
        self.git("mv", "src/pyfolio/pos.py", "docs/notes.md")
        self.assertEqual(self.classify(self.commit()), ("false", "false", "false"))

    def test_packaging_rename_into_prose_cannot_skip_platforms(self):
        (self.root / "docs").mkdir()
        self.git("mv", "pyproject.toml", "docs/project.md")
        self.assertEqual(self.classify(self.commit()), ("false", "true", "true"))

    def test_nonprose_notebook_and_mixed_changes_run_linux(self):
        self.write("README.md", "# Updated")
        self.write("docs/example.ipynb", "{}")
        self.assertEqual(self.classify(self.commit()), ("false", "false", "false"))

    def test_missing_baseline_cannot_skip_runtime_or_platforms(self):
        self.write("README.md", "# Updated")
        self.assertEqual(
            self.classify(self.commit(), "f" * 40), ("false", "true", "true")
        )

    def test_synthetic_merge_includes_runtime_paths_from_actual_checkout(self):
        self.git("switch", "-c", "contributor")
        self.write("README.md", "# Updated")
        head = self.commit()
        self.git("switch", "main")
        self.git("merge", "--no-ff", "--no-commit", "contributor")
        self.write("pyproject.toml", "[project]\nname = 'unexpected-merge-change'")
        self.git("add", "-A")
        self.git("commit", "-m", "Synthetic merge with packaging change")
        self.assertEqual(self.classify(head), ("false", "true", "true"))

    def test_unexpected_checkout_cannot_skip_platforms(self):
        self.write("README.md", "# Head")
        head = self.commit()
        self.write("README.md", "# Unexpected checkout")
        self.commit()
        self.assertEqual(self.classify(head), ("false", "true", "true"))
