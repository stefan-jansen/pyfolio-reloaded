"""Select Pyfolio's platform and dependency checks for the classified change."""

import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess


DEPENDENCY_FILES = {
    "MANIFEST.in",
    "pyproject.toml",
    "setup.py",
    "setup.cfg",
    "uv.lock",
    ".github/workflows/build_wheels.yml",
    ".github/workflows/test_wheels.yml",
    ".github/workflows/conda_package.yml",
}
PLATFORM_FILES = {
    ".gitattributes",
    "src/pyfolio/ipycompat.py",
    "tests/check_notebooks.py",
    "tests/matplotlibrc",
    "docs/make.bat",
}


def dependency_sensitive(paths):
    if paths is None:
        return True
    return any(
        path in DEPENDENCY_FILES
        or path.startswith("conda/")
        or PurePosixPath(path).name.startswith(("requirements", "constraints"))
        for path in paths
    )


def platform_sensitive(paths):
    if dependency_sensitive(paths):
        return True
    return any(
        path in PLATFORM_FILES
        or path.startswith("src/pyfolio/examples/")
        or PurePosixPath(path).suffix.lower()
        in {".bat", ".cmd", ".ps1", ".dll", ".so", ".dylib"}
        for path in paths
    )


def changed_paths(event_name, event):
    """Use the entire comparison range and include both sides of a rename."""
    try:
        if event_name == "pull_request":
            base = event["pull_request"]["base"]["sha"]
            head = event["pull_request"]["head"]["sha"]
            separator = "..."
        elif event_name == "push":
            base, head = event["before"], event["after"]
            separator = ".."
        else:
            return None
        if not all(
            re.fullmatch(r"[0-9a-f]{40}", sha) and int(sha, 16) for sha in (base, head)
        ):
            return None
        checkout = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True
        ).strip()
        revisions = [f"{base}{separator}{head}"]
        if checkout != head:
            if event_name != "pull_request":
                return None
            parents = subprocess.check_output(
                ["git", "show", "-s", "--format=%P", "HEAD"], text=True
            ).split()
            if parents != [base, head]:
                return None
            revisions.append(f"{base}..{checkout}")
        paths = set()
        for revision in revisions:
            diff = subprocess.check_output(
                ["git", "diff", "--name-only", "--no-renames", "-z", revision, "--"],
                stderr=subprocess.DEVNULL,
            )
            paths.update(path.decode("utf-8") for path in diff.split(b"\0") if path)
        return paths or None
    except (KeyError, TypeError, UnicodeDecodeError, subprocess.CalledProcessError):
        return None


def main():
    docs_only = os.environ["DOCS_ONLY"]
    if docs_only == "true":
        platform = dependencies = False
    elif docs_only == "false":
        event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
        paths = changed_paths(os.environ["GITHUB_EVENT_NAME"], event)
        platform = platform_sensitive(paths)
        dependencies = dependency_sensitive(paths)
    else:
        raise ValueError("invalid shared docs_only classification")
    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as output:
        output.write(f"platform_sensitive={str(platform).lower()}\n")
        output.write(f"dependency_sensitive={str(dependencies).lower()}\n")


if __name__ == "__main__":
    main()
