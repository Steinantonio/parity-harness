"""Tokenizer worker that never sets its own stdio encoding.

This is the negative control for AC-001-10 (ADR-0005): the harness must not fix this worker by
injecting `PYTHONUTF8`/`PYTHONIOENCODING`. Everything else is identical to the shipped example.

On Windows, `sys.stdin` decodes the harness's UTF-8 bytes with the ANSI code page (cp1252), the
tokens become mojibake and stdout carries bytes that are not valid UTF-8. On a UTF-8 locale the
worker would pass, which is why tests launch it with an explicit `env` override.
"""

from __future__ import annotations

import json
import re
import sys

CONTRACT_VERSION = 1
SPLIT_RE = re.compile(r"[\W_]+", re.UNICODE)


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
                "name": "naive",
                "contractVersion": CONTRACT_VERSION,
                "capabilities": ["tokenize"],
            },
        }

    if op == "run":
        case = request.get("case") or {}
        return {"id": request_id, "ok": True, "output": tokenize(case.get("input", ""))}

    return {
        "id": request_id,
        "ok": False,
        "error": {"code": "INVALID_ARGUMENT", "message": f"unknown op: {op}"},
    }


def main() -> int:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        request = json.loads(line)
        response = handle(request)
        sys.stdout.write(json.dumps(response, ensure_ascii=False) + "\n")
        sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
