"""NDJSON worker for the tokenizer contract v1."""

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
        sys.stdout.write(json.dumps(response, ensure_ascii=False) + "\n")
        sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
