#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$repo_root"

python_bin=""
for candidate in python3.12 python3 python; do
  if ! command -v "$candidate" >/dev/null 2>&1; then
    continue
  fi
  if "$candidate" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 12) else 1)' >/dev/null 2>&1; then
    python_bin="$(command -v "$candidate")"
    break
  fi
done

if [[ -z "$python_bin" ]]; then
  echo "demo error: Python 3.12+ was not found (tried python3.12, python3, python)." >&2
  exit 2
fi

export PYTHONUTF8=1
export PYTHONIOENCODING=utf-8
exec "$python_bin" scripts/bootstrap_demo.py
