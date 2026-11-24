"""Error taxonomy and exit codes.

The distinction between exit 1, 2 and 4 is the difference between "your code
differs", "your setup is wrong" and "the harness is wrong".
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class ErrorCode(StrEnum):
    CONFIG = "E_CONFIG"
    PROTOCOL = "E_PROTOCOL"
    WORKER = "E_WORKER"
    VERSION = "E_VERSION"
    DIVERGENCE = "E_DIVERGENCE"
    INTERNAL = "E_INTERNAL"


EXIT_CODES: dict[ErrorCode, int] = {
    ErrorCode.DIVERGENCE: 1,
    ErrorCode.CONFIG: 2,
    ErrorCode.PROTOCOL: 2,
    ErrorCode.WORKER: 2,
    ErrorCode.VERSION: 3,
    ErrorCode.INTERNAL: 4,
}


@dataclass(frozen=True)
class ParityError(Exception):
    code: ErrorCode
    message: str
    hint: str | None = None
    case_id: str | None = None
    worker_id: str | None = None

    @property
    def exit_code(self) -> int:
        return EXIT_CODES[self.code]

    def __str__(self) -> str:
        parts = [f"{self.code.value}: {self.message}"]
        if self.case_id:
            parts.append(f"case={self.case_id}")
        if self.worker_id:
            parts.append(f"worker={self.worker_id}")
        if self.hint:
            parts.append(f"hint: {self.hint}")
        return " | ".join(parts)
