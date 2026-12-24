# Contributing to Pyfolio Reloaded

Follow the [shared ML4T contribution policy](https://github.com/ml4t/ecosystem/blob/main/CONTRIBUTING.md).
Pyfolio Reloaded accepts bug, security and compatibility fixes. Propose new features in the
[current ML4T libraries](https://github.com/ml4t/ecosystem).

Search this repository's issues before opening one. Describe one problem per issue and address
it in one focused PR with a closing reference. Automated dependency updates and administrative
metadata changes do not require a separate issue. Keep unrelated repairs and formatting separate.

For a bug fix, provide a regression through the affected public API or user workflow. Record the
base and fix revisions, environment, commands and results: the regression must fail because of
the defect on the base and pass with the fix. Correct verified defects even when numerical
results change. Agree changes to intended definitions, annualization, sign conventions or
defaults in the owning issue and document their compatibility impact. Existing output alone
is not evidence of correctness. Documentation changes need documentation checks, not artificial
regression tests.

Use the native checks in the [test workflow](https://github.com/stefan-jansen/pyfolio-reloaded/blob/main/.github/workflows/unit_tests.yml)
and [tox configuration](https://github.com/stefan-jansen/pyfolio-reloaded/blob/main/pyproject.toml).
Pull requests and pushes validate the actual diff. Prose changes run strict documentation and
link checks; code changes exercise the oldest supported dependency family and newest Python on
Linux, plus lint and package builds. Dependency or packaging changes also run a strict runtime
dependency audit and representative Windows and macOS tests. Platform-specific paths may
require those tests independently. The `CI decision` check requires each applicable job.
The weekly compatibility workflow runs the full configured tox dependency selection on all
supported Linux interpreters, plus Windows and macOS on the newest Python. The manual
`Test Wheels` workflow retains built-artifact qualification across the supported platform matrix.

For documentation, install the `docs` extra and Pandoc, then run
`uv run --extra docs make -C docs html SPHINXOPTS="-W --keep-going"` and
`uv run --extra docs python .github/scripts/check_doc_links.py`.
The link checker reports the exact pre-existing external HTTP failures while rejecting new broken
links and other errors. The static build preserves notebook outputs; it does not verify notebook execution.
Report any checks you could not run.

State whether you used AI tools and which parts they helped produce. Review and test your
submission yourself, and be able to explain its code, evidence and responses to review questions.
Wait for feedback on your first focused contribution before opening a large series of similar PRs.
Maintainers may request focused replacements for bundled submissions.

Report suspected vulnerabilities through the [shared security process](https://github.com/ml4t/ecosystem/blob/main/SECURITY.md).
For other questions, use this repository's [issues](https://github.com/stefan-jansen/pyfolio-reloaded/issues).
