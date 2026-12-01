"""Scaffold the `parity init` template.

The generated project is the smallest end-to-end example: one contract, two
workers (Python and Node) and three hand-derived cases. It is generated from
strings embedded in this module, so `parity init` works on an installed package
and on a clean checkout.

`init` is fail-closed: if any target file already exists, nothing is written.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from parity_harness.errors import ErrorCode, ParityError

_CONTRACT = """# Tokenizer contract v1

This contract defines how text is split into tokens. Every worker must implement it exactly.

## Rules

1. Lowercase using invariant/root-locale lowercasing.
2. Split on every run of characters that are not Unicode letters or digits: `[^\\p{L}\\p{N}]+`.
3. Discard empty tokens; keep every other token, including single characters.
4. No stemming, no stopword list, no accent folding.

## Examples

| Input | Tokens |
|---|---|
| `Rotate the API key!` | `["rotate", "the", "api", "key"]` |
| `Ação crédito` | `["ação", "crédito"]` |
| `!!! --- ...` | `[]` |

## Versioning

Any change to these rules is breaking: bump `contractVersion` in `parity.yaml`, in `cases.json`
and in every worker.
"""

_CONFIG = """schemaVersion: 1

contract:
  name: tokenizer
  version: 1
  source: contract.md

workers:
  - id: py
    command: [python, workers/python/worker.py]
    timeout: 10s
  - id: node
    command: [node, workers/node/worker.mjs]
    timeout: 10s

cases:
  file: cases.json
  defaultCompare: exact

report:
  formats: [text]
"""

_CASES = """{
  "schemaVersion": 1,
  "contractVersion": 1,
  "cases": [
    {
      "id": "tokenize-basic",
      "op": "tokenize",
      "input": "Rotate the API key!",
      "expected": ["rotate", "the", "api", "key"],
      "compare": "exact",
      "tags": ["basic"],
      "note": "Punctuation is a separator; case is folded."
    },
    {
      "id": "tokenize-unicode",
      "op": "tokenize",
      "input": "Ação crédito",
      "expected": ["ação", "crédito"],
      "compare": "exact",
      "tags": ["unicode"],
      "note": "Accented letters are letters, not separators."
    },
    {
      "id": "tokenize-empty",
      "op": "tokenize",
      "input": "",
      "expected": [],
      "compare": "exact",
      "tags": ["edge"],
      "note": "Empty input returns no tokens."
    }
  ]
}
"""

_PYTHON_WORKER = '''"""NDJSON worker for the tokenizer contract v1."""

from __future__ import annotations

import json
import re
import sys

CONTRACT_VERSION = 1
SPLIT_RE = re.compile(r"[\\W_]+", re.UNICODE)


def tokenize(text: str) -> list[str]:
    return [token for token in SPLIT_RE.split(text.lower()) if token]


def handle(request: dict) -> dict:
    request_id = request.get("id")
    op = request.get("op")

    if op == "describe":
        return {
            "id": request_id,
            "ok": True,
            "result": {
                "name": "py",
                "contractVersion": CONTRACT_VERSION,
                "capabilities": ["tokenize"],
            },
        }

    if op == "run":
        case = request.get("case") or {}
        if case.get("op") != "tokenize" or not isinstance(case.get("input"), str):
            return {
                "id": request_id,
                "ok": False,
                "error": {
                    "code": "INVALID_ARGUMENT",
                    "message": "expected op=tokenize with a string input",
                },
            }
        return {"id": request_id, "ok": True, "output": tokenize(case["input"])}

    return {
        "id": request_id,
        "ok": False,
        "error": {"code": "INVALID_ARGUMENT", "message": f"unknown op: {op}"},
    }


def main() -> int:
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
            response = handle(request)
        except json.JSONDecodeError as exc:
            response = {
                "id": None,
                "ok": False,
                "error": {"code": "INVALID_ARGUMENT", "message": f"invalid JSON: {exc}"},
            }
        sys.stdout.write(json.dumps(response, ensure_ascii=False) + "\\n")
        sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
'''

_NODE_WORKER = '''import readline from "node:readline";

const CONTRACT_VERSION = 1;

function tokenize(text) {
  return text
    .toLowerCase()
    .split(/[^\\p{L}\\p{N}]+/u)
    .filter(Boolean);
}

function handle(request) {
  const id = request.id;

  if (request.op === "describe") {
    return {
      id,
      ok: true,
      result: {
        name: "node",
        contractVersion: CONTRACT_VERSION,
        capabilities: ["tokenize"],
      },
    };
  }

  if (request.op === "run") {
    const testCase = request.case ?? {};
    if (testCase.op !== "tokenize" || typeof testCase.input !== "string") {
      return {
        id,
        ok: false,
        error: {
          code: "INVALID_ARGUMENT",
          message: "expected op=tokenize with a string input",
        },
      };
    }
    return { id, ok: true, output: tokenize(testCase.input) };
  }

  return {
    id,
    ok: false,
    error: { code: "INVALID_ARGUMENT", message: `unknown op: ${request.op}` },
  };
}

process.stdin.setEncoding("utf8");
const rl = readline.createInterface({ input: process.stdin, crlfDelay: Infinity });

for await (const line of rl) {
  if (!line.trim()) continue;
  let response;
  try {
    response = handle(JSON.parse(line));
  } catch (error) {
    response = {
      id: null,
      ok: false,
      error: { code: "INVALID_ARGUMENT", message: `invalid JSON: ${error.message}` },
    };
  }
  process.stdout.write(JSON.stringify(response) + "\\n");
}
'''

_README = """# Parity project

Generated by `parity init`. One contract, two workers, three cases.

## Run

```powershell
parity doctor
parity run --config parity.yaml
parity mutant --config parity.yaml
```

`run`, `gate` and `mutant` print every worker command and ask before starting
anything. In CI (no terminal) pass `--yes`: `parity run --config parity.yaml --yes`.

Requires Python 3.12 and Node 22+ (the two example workers).

## Edit in this order

1. `contract.md` — the rules every worker must follow.
2. `cases.json` — inputs and expectations derived from the contract.
3. `workers/` — the implementations.

The contract is the oracle. Never capture an expectation from a worker.
"""

_TEMPLATES: tuple[tuple[str, str], ...] = (
    ("contract.md", _CONTRACT),
    ("parity.yaml", _CONFIG),
    ("cases.json", _CASES),
    ("workers/python/worker.py", _PYTHON_WORKER),
    ("workers/node/worker.mjs", _NODE_WORKER),
    ("README.md", _README),
)


@dataclass(frozen=True)
class ScaffoldResult:
    directory: Path
    files: tuple[Path, ...]


def init_project(directory: Path) -> ScaffoldResult:
    """Create the template in `directory`, or fail without writing anything."""
    directory = directory.resolve()

    if directory.exists() and not directory.is_dir():
        raise ParityError(
            ErrorCode.CONFIG,
            f"not a directory: {directory}",
            hint="pass a directory path, not a file",
        )

    existing = [
        directory / relative
        for relative, _ in _TEMPLATES
        if (directory / relative).exists()
    ]
    if existing:
        names = ", ".join(str(path) for path in existing)
        raise ParityError(
            ErrorCode.CONFIG,
            f"refusing to overwrite existing file(s): {names}",
            hint="run init in an empty directory",
        )

    directory.mkdir(parents=True, exist_ok=True)
    created: list[Path] = []
    for relative, content in _TEMPLATES:
        path = directory / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8", newline="\n")
        created.append(path)

    return ScaffoldResult(directory=directory, files=tuple(created))
