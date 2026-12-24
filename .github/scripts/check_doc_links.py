"""Validate Sphinx's checked links, reporting pinned baseline HTTP failures."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile


# These exact destinations already fail on main. Keep checking and reporting
# them until their external services recover. New destinations or other errors
# on these URLs are failures too.
BASELINE_HTTP_FAILURES = {
    (
        "index.rst",
        "https://coveralls.io/github/stefan-jansen/pyfolio-reloaded?branch=main",
    ): "403 Client Error",
    ("index.rst", "https://exchange.ml4trading.io"): "522 Server Error",
    ("api-reference.rst", "http://bit.ly/1ORzGBk"): "403 Client Error",
}


def validate_report(report, warnings, status):
    links = [json.loads(line) for line in report.splitlines()]
    if not links or warnings.strip() or status not in (0, 1):
        return False
    broken = []
    for link in links:
        if link["status"] in {"working", "redirected"}:
            continue
        key = link["filename"], link["uri"]
        expected = BASELINE_HTTP_FAILURES.get(key)
        if (
            link["status"] != "broken"
            or expected is None
            or not link["info"].startswith(expected)
        ):
            print(f"Link validation failed: {link}", file=sys.stderr)
            return False
        broken.append(key)
        print(
            f"Existing external HTTP failure: {link['uri']}: {link['info']}",
            file=sys.stderr,
        )
    return (status == 1) == bool(broken)


def main():
    with tempfile.TemporaryDirectory(prefix="pyfolio-linkcheck-") as directory:
        output = Path(directory)
        warnings = output / "warnings.txt"
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "sphinx",
                "-b",
                "linkcheck",
                "-W",
                "--keep-going",
                "-w",
                str(warnings),
                "-D",
                "linkcheck_timeout=20",
                "-D",
                "linkcheck_retries=2",
                "-D",
                "linkcheck_workers=2",
                "docs/source",
                str(output),
            ],
            check=False,
        )
        report = output / "output.json"
        if not report.is_file() or not warnings.is_file():
            return 1
        return int(
            not validate_report(
                report.read_text(), warnings.read_text(), result.returncode
            )
        )


if __name__ == "__main__":
    raise SystemExit(main())
