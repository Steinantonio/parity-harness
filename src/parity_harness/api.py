"""Public library API.

The CLI is an adapter over this function. The same core must produce the same
report for the same inputs.
"""

from __future__ import annotations

from collections.abc import Sequence

from parity_harness.cases import Case
from parity_harness.config import Config
from parity_harness.report import Report
from parity_harness.supervisor import Worker


def run(config: Config, cases: Sequence[Case], workers: Sequence[Worker]) -> Report:
    raise NotImplementedError("Wave 1: supervisor + comparators")
