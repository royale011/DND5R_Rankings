"""Pure paired-outcome comparison over aligned (seed, observed) records."""

from collections.abc import Iterable
from typing import Any, TypedDict


class Comparison(TypedDict):
    total: int
    paired: int
    gains: int
    losses: int
    both_yes: int
    both_no: int
    missing_before: int
    missing_after: int
    missing_both: int
    delta_low: int
    delta_high: int


def _consume(
    rows: Iterable[Any], side: str
) -> dict[int, bool | None]:
    """Validate one side and return a seed -> observed mapping."""
    try:
        iterator = iter(rows)
    except TypeError as exc:
        raise ValueError(f"{side} must be an iterable of records") from exc
    if isinstance(rows, (str, bytes, bytearray, dict)):
        raise ValueError(f"{side} must be an iterable of records")

    result: dict[int, bool | None] = {}
    for index, row in enumerate(iterator):
        if not isinstance(row, (tuple,list)) or len(row) != 2:
            raise ValueError(f"{side}[{index}] must be a pair")
        seed, observed = row
        if type(seed) is not int:
            raise ValueError(f"{side}[{index}] seed must be an integer")
        if seed < 0 or seed >= 2**32:
            raise ValueError(f"{side}[{index}] seed is out of range")

        if observed is not None and not isinstance(observed, bool):
            raise ValueError(
                f"{side}[{index}] observed must be True, False, or None"
            )

        if seed in result:
            raise ValueError(f"{side}[{index}] duplicate seed {seed}")

        result[seed] = observed

    if not result:
        raise ValueError(f"{side} must not be empty")

    return result


def compare(before: Iterable[Any], after: Iterable[Any]) -> Comparison:
    """Compare two one-shot iterables of (seed, observed) pairs.

    Inputs are aligned by seed.  ``observed`` may be ``True``, ``False``, or
    ``None``.  ``None`` means the outcome was not observed and is resolved
    independently as either 0 or 1 when computing delta bounds: for every
    seed the lower bound of the difference is ``min(after) - max(before)``
    and the upper bound is ``max(after) - min(before)``.
    """
    before_by_seed = _consume(before, "before")
    after_by_seed = _consume(after, "after")

    if before_by_seed.keys() != after_by_seed.keys():
        raise ValueError("before and after must contain the same seeds")

    paired = 0
    gains = 0
    losses = 0
    both_yes = 0
    both_no = 0
    missing_before = 0
    missing_after = 0
    missing_both = 0

    delta_low = 0
    delta_high = 0

    for seed, before_value in before_by_seed.items():
        after_value = after_by_seed[seed]

        before_low = 0 if before_value is None else int(before_value)
        before_high = 1 if before_value is None else int(before_value)
        after_low = 0 if after_value is None else int(after_value)
        after_high = 1 if after_value is None else int(after_value)

        delta_low += after_low - before_high
        delta_high += after_high - before_low

        if before_value is None and after_value is None:
            missing_both += 1
        elif before_value is None:
            missing_before += 1
        elif after_value is None:
            missing_after += 1
        elif before_value is False and after_value is True:
            paired += 1
            gains += 1
        elif before_value is True and after_value is False:
            paired += 1
            losses += 1
        elif before_value:
            paired += 1
            both_yes += 1
        else:
            paired += 1
            both_no += 1

    return {
        "total": len(before_by_seed),
        "paired": paired,
        "gains": gains,
        "losses": losses,
        "both_yes": both_yes,
        "both_no": both_no,
        "missing_before": missing_before,
        "missing_after": missing_after,
        "missing_both": missing_both,
        "delta_low": delta_low,
        "delta_high": delta_high,
    }


__all__ = ["Comparison", "compare"]
