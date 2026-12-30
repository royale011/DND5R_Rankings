"""Build the fixed L13 deck, then replay only the terminal meetings for item custody."""

import json
from collections import Counter
from functools import lru_cache

from strength.adventure import roles_loadout
from strength.adventure.chain_catalog import require

if __package__:
    from . import volunteer_read as checks
    from . import volunteer_witness as proof
else:
    import volunteer_read as checks
    import volunteer_witness as proof

crew = checks.crew
base = crew.base
kits = crew.kits


def prepare(src):
    jobs, opt, panels, cost = base.timing.load(
        [src / n for n in base.tr.NAMES], src / "health", "whole"
    )
    selected, special = [], {}
    for k, h in jobs:
        if k[0] in opt:
            require(opt[k[0]] == h, "different hero cards")
            selected.append((k, h))
    remaining = [
        (k, h) for k, h in jobs if k[0] in roles_loadout.SUBS or k[1] == "build"
    ]
    selected += remaining
    special, receipts = crew.named.attach(src, selected)
    require(
        len(jobs) == 548
        and len(selected) == 41
        and len(remaining) == 27
        and selected[0][0] == checks.REF,
        "bad attempts",
    )
    rows = []
    for k, hands in selected:
        records = []
        for card, n in hands:
            pack = special[k] if k in special else crew.named.single(k[0], card)
            records.append([n, list(pack[:-1]) + [list(pack.unknown)]])
        require(sum(v[0] for v in records) == 10**12, "missing probability")
        rows.append([list(k), records])
    return rows, receipts, (dict(selected), opt, panels, cost)


def draw(rows, index):
    amount = index
    for i, (n, pack) in enumerate(rows):
        if amount <= n:
            return i, kits.Pack(*pack[:-1], tuple(pack[-1]))
        amount -= n
    raise ValueError("missing opening")


def assigned(case, deck):
    seed, seats, trio = case
    hero = seats.index(0)
    rng = base.timing.base.Stream(seed)
    draws = [rng.number(f"opening/{i}", 10**12) for i in range(4)]
    crew = [
        draw(deck[trio[n - 1]][1], draws[i])[1] if n else None
        for i, n in enumerate(seats)
    ]
    for key, rows in deck.values():
        idx, crew[hero] = draw(rows, draws[hero])
        shipment = kits.provision(tuple(crew))
        require(shipment.owners() is not None, "no assignment")
        yield key, idx, shipment


def bundles(rows):
    require(
        len(rows) == 41 and len({tuple(k) for k, _ in rows}) == 41, "different identity"
    )
    return {
        key[0] if not key[2] else tuple(key): (tuple(key), hands) for key, hands in rows
    }


def read(root, seed):
    pack = []
    for folder in ("charged", "p3", "careers"):
        j, x = json.loads((root / folder / f"{seed}.json").read_bytes())
        require(j == seed, "different seed")
        pack.append(x)
    return [seed, *pack]


def load_old(record, late):
    who, _n, _day, mode, rr = record
    result = dict(zip(base.DETAIL, rr[2][: len(base.DETAIL)], strict=True))
    if (who, mode) in late:
        suffix = checks.suffix(late[who, mode], result)
        if suffix is not None:
            result.update(confirmed=suffix["safe"], loss=suffix["dead"])
            delivered = suffix["met"]
            return bool(delivered), result
    return bool(result["task"]), result


def collect(root, inputs, deck):
    cards, opt, panels, cost = inputs
    out = []
    for case in base.groups.cases("fresh"):
        seed = case[0]
        _, previous, posts, routes = read(root, seed)
        team, i = base.groups.crew(case, opt)
        late = {(who, grid): x for who, grid, x in posts}
        choices = {key: plan for key, n, plan in assigned(case, deck)}
        for k, found in enumerate(previous + routes):
            label, n, day, m = found[:4]
            if day != "station":
                continue
            if isinstance(label, str):
                key = (label, "base" if label != "Ref" else "replacement", "")
                success, value = load_old(found, late)
            else:
                key = tuple(label)
                x, y, _ = found[4]
                success = y[crew.METRICS.index("delivery")]
                value = checks.details(x)
            if not success:
                continue
            team[i] = cards[key][n][0]
            result = proof.station_witness(
                key, tuple(team), i, seed, panels[m], cost, m, choices[key], value
            )
            out.append(dict(seed=seed, index=list(cards).index(key), grid=m, **result))
    return out


@lru_cache(None)
def orig(names):
    try:
        kits.climb.loadout(names)
        return True
    except ValueError as e:
        require(str(e) == "no carrier", "unverified branch")
        return False


@lru_cache(8192)
def limit(plan):
    left = list(plan.headroom)
    for i, v in enumerate(plan.owners()):
        left[v] -= kits.climb.LUGGAGE[i]
    require(min(left) >= 0, "capacity")
    return min(left), min(
        (a for a, b in zip(left, plan.equipment, strict=True) if b.unknown),
        default=None,
    )


def cargo_record(plan):
    low, unknown = limit(plan)
    out = Counter(
        stock=1,
        rope=plan.procured[0],
        water=plan.procured[1],
        food=plan.procured[2],
        cp=plan.purchase,
        heldBack=sum(plan.stored),
        uncertain=int(unknown is not None),
    )
    return out, low, unknown
