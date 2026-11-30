"""Stable SHA-256 fingerprints for contract and case artifacts."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Sequence

from parity_harness.cases import Case
from parity_harness.errors import ErrorCode, ParityError


def contract_fingerprint(path: Path) -> str:
    """Hash UTF-8 contract text while normalizing only line endings.

    Git may check out the same text with LF or CRLF depending on platform.
    Normalizing line endings keeps the fingerprint stable without changing
    other contract content.
    """
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise ParityError(
            ErrorCode.CONFIG,
            f"cannot read contract source: {path}",
            hint=str(exc),
        ) from exc

    canonical = text.replace("\r\n", "\n").replace("\r", "\n").encode("utf-8")
    return f"sha256:{hashlib.sha256(canonical).hexdigest()}"


def _case_payload(case: Case) -> dict[str, Any]:
    return {
        "id": case.id,
        "op": case.op,
        "input": case.input,
        "expected": case.expected,
        "compare": case.compare,
        "path": case.path,
        "tolerance": case.tolerance,
        "mask": list(case.mask),
        "tags": list(case.tags),
        "note": case.note,
        "source": case.source,
        "reviewedBy": case.reviewed_by,
        "status": case.status,
        "reason": case.reason,
    }


def cases_fingerprint(contract_version: int, cases: Sequence[Case]) -> str:
    """Hash the effective, ordered cases independently of JSON whitespace."""
    payload = {
        "contractVersion": contract_version,
        "cases": [_case_payload(case) for case in cases],
    }
    try:
        canonical = json.dumps(
            payload,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise ParityError(
            ErrorCode.CONFIG,
            "cases contain a value that cannot be represented as strict JSON",
            hint=str(exc),
        ) from exc
    return f"sha256:{hashlib.sha256(canonical).hexdigest()}"
