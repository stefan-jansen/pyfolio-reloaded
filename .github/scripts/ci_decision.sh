#!/usr/bin/env bash
set -euo pipefail

case "${DOCS_ONLY:-}/${PLATFORM_SENSITIVE:-}/${DEPENDENCY_SENSITIVE:-}" in
  true/false/false)
    python3 .ecosystem/scripts/ci_policy.py gate --required classify docs --skipped linux_oldest linux_newest quality windows macos audit
    ;;
  false/false/false)
    python3 .ecosystem/scripts/ci_policy.py gate --required classify docs linux_oldest linux_newest quality --skipped windows macos audit
    ;;
  false/true/false)
    python3 .ecosystem/scripts/ci_policy.py gate --required classify docs linux_oldest linux_newest quality windows macos --skipped audit
    ;;
  false/true/true)
    python3 .ecosystem/scripts/ci_policy.py gate --required classify docs linux_oldest linux_newest quality windows macos audit
    ;;
  *)
    echo 'Missing or invalid classification output' >&2
    exit 1
    ;;
esac
