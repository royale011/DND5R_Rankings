"""Cost pilot. The caller must separately prove each shared result is still valid.

The interface takes no score, role, damage, reward, survival or dice. An empty
plan means evaluate directly. No match at this layer can license a cache hit.
"""

from dataclasses import dataclass
from math import isfinite
from statistics import median


@dataclass(frozen=True)
class Coverage:
    # The current rules must have a complete, reviewed dependency inventory.
    # A price decision never repairs an unmodelled option.
    matched_inputs: bool = False
    inspected: frozenset[str] = frozenset()
    proven: frozenset[str] = frozenset()
    changes: frozenset[str] | None = None

    def compatible(self):
        return (
            self.matched_inputs is True
            and isinstance(self.changes, frozenset)
            and bool(self.changes)
            and all(type(k) is str and k for k in self.changes)
            and self.changes <= self.inspected
            and self.changes <= self.proven
        )


@dataclass(frozen=True)
class Decision:
    use_table: bool
    reason: str
    ordinary: float = 0
    checked: float = 0
    margin: float = 0
    wins: int = 0


def pilot(coverage, opportunities, *, swap=False, start=0):
    """Keep the two batches balanced. A pilot case is a real, retained case."""
    if not coverage.compatible():
        return ()
    if len(opportunities) != 572 or any(
        type(n) is not int or not 0 <= n <= 16 for n in opportunities
    ):
        raise ValueError("different roster")
    if not sum(opportunities):
        return ()
    if type(start) is not int or not 0 <= start <= 222:
        raise ValueError("outside both crew batches")
    groups = []
    for wave in range(4):
        ids = [
            start + i + offset
            for i in range(wave * 16, wave * 16 + 16)
            for offset in (0, 286)
        ]

        # Pair by parent-only counts within each cohort. Opposite decisions
        # in adjacent pairs avoid assigning every cheaper case to one method.
        def key(j):
            return opportunities[j], j

        direct = []
        table = []
        for k in (0, 1):
            seq = sorted(ids[k::2], key=key)
            for pair in range(8):
                sides = seq[2 * pair : 2 * pair + 2]
                index = (wave + pair + k + int(swap)) % 2
                direct.append(sides[index])
                table.append(sides[1 - index])
        groups.append((tuple(direct), tuple(table)))
    return tuple(groups)


def spread(costs):
    center = median(costs)
    return median(abs(v - center) for v in costs)


def choose(
    coverage, pairs, eligible, *, remaining=444, extra_seconds=0, unanimous=True
):
    """One sample per group in the same units, by default CPU seconds per opening."""
    if not coverage.compatible():
        return Decision(False, "unverified")
    if (
        type(remaining) is not int
        or remaining < 0
        or type(eligible) is not int
        or not 0 <= eligible <= 16 * remaining
        or not isfinite(extra_seconds)
        or extra_seconds < 0
    ):
        raise ValueError("invalid remaining work")
    if not eligible:
        return Decision(False, "no-reuse")
    if len(pairs) != 4:
        return Decision(False, "insufficient")
    if any(not isfinite(n) or n <= 0 for pair in pairs for n in pair):
        raise ValueError("invalid clock")
    direct, checked = zip(*pairs, strict=True)
    difference = [a - b for a, b in pairs]
    margin = max(spread(direct), spread(checked), spread(difference))
    wins = sum(d > 0 for d in difference)
    positive = (
        wins >= (4 if unanimous else 3)
        and remaining * (median(difference) - margin) > extra_seconds
    )
    return Decision(
        positive,
        "measured" if positive else "uncertain",
        median(direct),
        median(checked),
        margin,
        wins,
    )
