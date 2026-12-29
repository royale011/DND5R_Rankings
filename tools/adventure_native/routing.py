"""Choose a measured *local* execution mode. These receipts never authorize a release."""

from dataclasses import dataclass
from statistics import median
from math import isfinite

if __package__:
    from .placement import choose, token
else:
    from placement import choose, token


@dataclass(frozen=True)
class Offer:
    # Locations may be different workers. The driver, kernel, inputs, budget,
    # observed deployment, batch size and timing envelope must match this key.
    node: str
    mode: str
    profile: str
    queue_ms: float
    transfer_ms: float | None
    startup_ms: float
    ready: bool
    verified: bool
    available: bool

    def cost(self, runtime, repeats):
        costs = [self.queue_ms, self.transfer_ms, self.startup_ms, runtime]
        if not all(type(x) in (int, float) and isfinite(x) and x >= 0 for x in costs):
            return None
        return (
            self.queue_ms
            + self.transfer_ms
            + repeats * runtime
            + (0 if self.ready else self.startup_ms)
        )


def scope(device, driver, kernel, task, system, packet, objective="totalMS"):
    values = (device, driver, kernel, task, system, packet, objective)
    if not all(values):
        raise ValueError("unidentified workload")
    return token(values)


def allocate(fallback, offers, profiles, *, repeats=1):
    """One indivisible arrival at a time. Re-read leases and queue on each call.
    Include combined CPU+GPU trials as separate modes. Do not add solo rates.
    Only pass repeats>1 when the whole order is already pending.
    """
    if type(repeats) is not int or repeats < 1:
        raise ValueError("bad repetition count")
    valid = []
    for o in [fallback, *offers]:
        record = profiles.get((o.node, o.mode))
        if not (
            o.verified is True
            and o.available is True
            and o.profile
            and record
            and record["scope"] == o.profile
            and record["passed"] is True
        ):
            continue
        cost = o.cost(record["wallMS"], repeats)
        if cost is not None:
            valid.append((o, cost))
    if not valid or valid[0][0] != fallback:
        raise ValueError("no verified fallback")
    base = valid[0]
    best = min(valid, key=lambda v: v[1])
    return best if best[1] < 0.9 * base[1] else base


def dispatch(groups, available, execute, check, original):
    """Stage in private memory. Only commit a complete, verified result. On
    device failure replay the unchanged input, including order and salts.
    """
    if available is True:
        try:
            import copy

            result = execute(copy.deepcopy(groups))
            if check(copy.deepcopy(groups), result) is True:
                return result
        except (ValueError, RuntimeError, OSError, MemoryError, TimeoutError):
            pass
    return original(groups)


def qualify(candidates):
    # Observational thresholds, not a test of statistical significance.
    choice, why = choose(candidates, "cpu", "totalMS")
    return dict(
        pick=choice,
        reason=why,
        wallMS={
            k: median(r["totalMS"] for r in vals) for k, vals in candidates.items()
        },
    )
