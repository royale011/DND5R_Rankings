"""Recovery at the breach. A positive result requires a feasible load
for the whole overland leg; no cumulative Strength bonus to individuals.
"""

from functools import lru_cache
from itertools import combinations

from .burden_sheets import MASS
from .chain_catalog import require
from .reclaim_move import loads


@lru_cache(None)
def distribute(bins, goods):
    if not goods:
        return ()
    if sum(bins) < sum(goods):
        return None
    item = goods[0]
    seen = set()
    for i, room in sorted(enumerate(bins), key=lambda t: t[1]):
        if room in seen or room < item:
            continue
        seen.add(room)
        tail = distribute((*bins[:i], room - item, *bins[i + 1 :]), goods[1:])
        if tail is not None:
            return (i, *tail)
    return None


@lru_cache(8192)
def certificate(names, walkers, remains, double, gear=True, weights=MASS):
    require(
        len(names) == 4 and walkers and walkers | remains == 15 and not walkers & remains, "unverified cargo"
    )
    crew = [i for i in range(4) if walkers >> i & 1]
    targets = tuple(i for i in range(4) if remains >> i & 1)
    capacity = tuple(loads(names[i])[0] - loads(names[i])[1] for i in crew)
    # Keep two days, both ropes and 4 lb reserved for each piece.
    common = (500,) * (4 * len(crew) + 2) + (400, 400) + (200,) * (2 * len(crew))
    require(min(capacity) >= 0, "overloaded before pickup")

    def try_one(left, room, occupied):
        if not left:
            allocation = distribute(room, common)
            if allocation is None:
                return None
            return (), tuple(crew[i] for i in allocation)
        q = left[0]
        weight = weights[q] * 100 + (loads(names[q])[1] if gear else 400)
        for n in range(1, 2 + int(double)):
            for group in combinations([i for i in range(len(crew)) if i not in occupied], n):
                # A synchronized equal split is an explicit table control.
                # No one supports a second body, or takes a free march.
                bill = (weight + n - 1) // n
                if any(room[i] < bill for i in group):
                    continue
                remain = tuple(r - bill * int(i in group) for i, r in enumerate(room))
                result = try_one(left[1:], remain, occupied | set(group))
                if result is not None:
                    return ((q, tuple(crew[i] for i in group), bill), *result[0]), result[1]
        return None

    for count in range(min(len(targets), len(crew)), 0, -1):
        for subset in combinations(targets, count):
            plan = try_one(subset, capacity, set())
            if plan is not None:
                paid = dict.fromkeys(crew, 0)
                used = set()
                for q, team, bill in plan[0]:
                    for i in team:
                        require(i not in used and i != q, "invalid bearer")
                        used.add(i)
                        paid[i] += bill
                for owner, cost in zip(plan[1], common, strict=True):
                    paid[owner] += cost
                require(all(paid[i] <= room for i, room in zip(crew, capacity, strict=True)), "pack overflow")
                return plan
    return (), ()


def proofs(names, row):
    """A second allocation control has stricter entry conditions than the walk.
    It cannot retroactively change the route, task or casualty ledger.
    """
    if not (
        row["cached"] and row["delivered"] and not row["arrived"] and row["passed"] | row["cached"] == 15
    ):
        return None
    signatures = {}
    for label, both, gear in (("single", False, True), ("paired", True, True), ("personal", True, False)):
        signatures[label] = certificate(names, row["passed"], row["cached"], both, gear)
    a, b, c = (len(v[0]) for v in signatures.values())
    require(a <= b <= c, "added options reduced feasibility")
    return signatures
