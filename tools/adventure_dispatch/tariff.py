"""Choose how to run a request, never what outcome to return.

Counts are opportunities recorded by the parent. A positive decision
still requires the actual controller's independent equivalence check.
"""

from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class Costs:
    # All times in one unit and on the same machine.
    per_record: float
    per_block: float
    startup: float

    def __post_init__(self):
        if not all(
            isfinite(x) and x >= 0
            for x in (self.per_record, self.per_block, self.startup)
        ):
            raise ValueError("unpriced request")


def plan(header, costs, *, compatible=True):
    if not compatible or not header or not costs:
        return ()
    if any(
        type(n) is not int or type(k) is not int or not 0 <= k <= n or n < 1
        for n, k in header
    ):
        raise ValueError("expected total and potentially reusable rows")
    savings = [costs.per_record * k - costs.per_block for _, k in header]
    if sum(max(0, v) for v in savings) <= costs.startup:
        return ()
    return tuple(i for i, v in enumerate(savings) if v > 0)


def calibrate(
    seconds, baseline_records, prior_direct, prior_checked, prior_saved, blocks, setup=0
):
    # Estimate the overhead of checking a block, including the estimated
    # value of work actually avoided during the old calibration run.
    if not (
        0 < baseline_records
        and 0 <= prior_saved <= baseline_records
        and blocks > 0
        and all(
            isfinite(v) and v >= 0
            for v in [seconds, prior_direct, prior_checked, setup]
        )
    ):
        raise ValueError("unsupported calibration")
    rate = seconds / baseline_records
    return Costs(
        rate,
        max(0, (prior_checked - prior_direct + rate * prior_saved) / blocks),
        setup,
    )
