"""Run the actual two scenarios with independently sampled openings and fixed control weights."""

import json
import sys
import time
import zlib
from collections import Counter
from pathlib import Path
from unittest.mock import patch

import cohorts
import decisions
import scene

from strength.adventure import ability_outcomes as reference
from strength.adventure import exit_masks, watch_carry
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode

trial = cohorts.dex.trial
site = cohorts.strength.repeat.SITE
address = site.address
attach = site.attach


def loadouts(case, build):
    if build == "great":
        parent, _, _ = cohorts.strength.pair.jobs(cohorts.DATA, case)
        group, slot, key, index, shipment = parent
        group = list(group)
        bags = list(shipment.equipment)
        pack = bags[slot]
        price, weight = cohorts.steel_cost()
        require(
            pack.price >= price and pack.capacity >= pack.load + weight,
            "unfunded greatsword",
        )
        bags[slot] = pack._replace(price=pack.price - price, load=pack.load + weight)
        group[slot] = group[slot]._replace(close=scene.STEEL)
        packed = cohorts.dex.pilot.forge.kits.provision(tuple(bags))
        cohorts.dex.pilot.pack_info(packed)
        return dict.fromkeys(
            decisions.policies(build), (tuple(group), slot, key, index, packed)
        )
    if build == "str":
        parent, _, child = cohorts.strength.pair.jobs(cohorts.DATA, case)
    else:
        gear = cohorts.dex.material(cohorts.DATA, case)
        parent = gear["short"]
        team, slot, key, i, pack = gear["mastery"]
        # The same paid pair in both cases. An opaque mouth or control
        # routine sees the same default short blade, never a free d10.
        group = list(team)
        group[slot] = team[slot]._replace(close=scene.SHORT_TOOL)
        child = tuple(group), slot, key, i, pack
    k = parent[1]
    require(
        child[1] == k
        and child[-1] == parent[-1]
        and child[0][:k] + child[0][k + 1 :] == parent[0][:k] + parent[0][k + 1 :],
        "other loadout or ally",
    )
    require(
        parent[0][k]._replace(school="Viking") == child[0][k], "incompatible training"
    )
    return {
        mode: child if arm.bonus else parent
        for mode, arm in decisions.policies(build).items()
    }


def status_vector(z, slot):
    status = reference.proof(z, slot)
    return tuple(
        status[k]
        for k in (
            "first",
            "losses",
            "unresolved",
            "arrived",
            "finish",
            "selfSafe",
            "friends",
            "dead",
            "open",
            "upper",
            "laterLoss",
        )
    )


def drive(case, job, grid, watch, rep):
    team, slot, key, i, shipment = job
    (_, _, boards, cost), maps = cohorts.DATA
    if rep == -1:
        with (
            exit_masks.collect() as observations,
            scene.use(slot, watch),
            trial.pilot.supply.charges(),
        ):
            paths = trial.bridge.site.engine.scenario(
                case, i, key, team, slot, cost, maps, grid, shipment, survey=True
            )
        require([r[0] for r in observations] == ["same", "fast"], "missing exit")
        values = []
        for entry, (_, bits) in zip(
            trial.paired.validate_modes(paths), observations, strict=True
        ):
            outcome = reference.colossus(entry, exit_masks.verify(bits, slot, entry))
            values.append(
                tuple(
                    outcome[k]
                    for k in (
                        "engine",
                        "acquired",
                        "finish",
                        "selfSafe",
                        "friends",
                        "dead",
                        "open",
                    )
                )
            )
        return (paths, observations), values, None
    marks = []

    def charge(g, event):
        code = address(g, event)
        require(code.startswith("fort/"), "foreign encounter")
        return code if not rep else code + f"/station-repeat/{rep}"

    def check(g, *args, **kwargs):
        attach(g, *args, **kwargs)
        marks.append(
            digest(
                (
                    g.committed.elapsed,
                    g.keeper,
                    g.owner_scroll,
                    [watch_carry.ledger(v) for v in g.party[:4]],
                    sorted(g.patrol.values()),
                    g.goods.bottles,
                    scene.stamp(g.party[slot]),
                )
            )
        )

    args = (team, slot, case[0], grid, key, cost, boards[grid], shipment, "respond")
    with (
        patch.object(site, "address", charge),
        patch.object(site, "attach", check),
        scene.use(slot, watch),
        trial.pilot.supply.charges(),
    ):
        z = trial.day.play.trial(args, "prior")
    values = status_vector(z, slot)
    require(
        len(set(marks)) <= 1 and bool(values[3]) == bool(marks), "different arrival"
    )
    return z, values, marks[0] if marks else None


def first_records(watch):
    positions = {}
    for i, (room, history, actions) in enumerate(watch.records):
        if room not in positions:
            positions[room] = i
        else:
            prior = positions[room]
            # A second assembly of the station can include the continuing
            # battle after the first observation. Count a common prefix once.
            require(
                all(
                    a == b[: len(a)]
                    for a, b in zip(
                        watch.records[prior][1:], watch.records[i][1:], strict=True
                    )
                ),
                ("changed reentry", room),
            )
            require(
                all(r[prior] == r[i][: len(r[prior])] for r in watch.paths.values()),
                "unmatched choices",
            )
            positions[room] = i
    return positions


def pack(watch, raw, values, entry):
    rooms = first_records(watch)
    proof = digest((raw, watch.records))
    responses = {}
    for arm, runs in watch.paths.items():
        records = []
        for room, i in rooms.items():
            events = watch.records[i][2]
            require(len(events) == len(runs[i]), "unpaired swing")
            records.append(
                (
                    room,
                    tuple(
                        (event, option)
                        for event, option in zip(events, runs[i], strict=True)
                    ),
                )
            )
        responses[arm] = (proof, digest(runs), values, entry, records)
    return responses


def compare(left, right, rep):
    # Compare up to the FIRST changed decision or realized effect only.
    # Later differences do not retroactively establish earlier causes.
    quiet = None
    for (name, source), (other, target) in zip(left[4], right[4], strict=True):
        require(name == other, "scene shifted before a decision")
        for i, ((a, x), (b, y)) in enumerate(zip(source, target, strict=True)):
            require(a[:5] == b[:5], ("mismatched view before fork", name, rep, i))
            if x == y:
                require(a == b, ("same intent resolved differently", name, i))
                continue
            require(x and y, "unmatched payment")
            r = a[-1]
            s = b[-1]
            if a[2] == "approach":
                return [
                    "approach",
                    [name, rep, i, a[0], a[2], a[3], a[4], [x, r], [y, s]],
                    quiet,
                ]
            require(r["faces"][0] == s["faces"][0], ("wrong primary die", x, y))
            physical = x.physical != y.physical

            def attack(which, event):
                return [
                    which,
                    event["faces"],
                    event["face"],
                    event["debited"],
                    event["damage"],
                    event["after"][14],
                    event["targetHP"],
                ]

            point = [name, rep, i, a[0], a[2], a[3], a[4], attack(x, r), attack(y, s)]
            if physical:
                return ["choice", point, quiet]
            if r["face"][1] and x.on_hit != y.on_hit:
                return ["hit", point, quiet]
            if not r["face"][1] and x.on_miss != y.on_miss:
                return ["graze", point, quiet]
            require(r == s, "unmatched effect")
            if r["face"][1]:
                continue
            if quiet is None:
                quiet = point
        require(len(source) == len(target), "lost attack")
    require(left[0] == right[0], ("unattributed outcome", rep))
    return ["miss" if quiet else "same", None, quiet]


def comparisons(build):
    if build == "great":
        return [
            ("off", "graze"),
            ("sap", "graze"),
            ("graze", "guard"),
            ("off", "guard"),
        ]
    check = [
        ("ordinary", "passive"),
        ("passive", "protect"),
        ("protect", "fixedBonus"),
        ("fixedBonus", "viking"),
        ("protect", "viking"),
    ]
    if build == "dex":
        check.extend(
            [
                ("protect", "shorts"),
                ("fixedShorts", "shorts"),
                ("noFocus", "shorts"),
                ("ordinary", "shorts"),
                ("blade", "step"),
                ("shorts", "step"),
            ]
        )
    return check


def stats(records, rep):
    c = Counter()
    for name, actions in records:
        if rep > 0 and name == "trail":
            continue
        for (tick, owner, key, pos, menu, a), intent in actions:
            if intent is None:
                continue
            if key == "approach":
                c["plans"] += int(intent.weapon == "step")
                c["walk"] += int(a[0][1] != a[1][1])
                continue
            c["attacks"] += 1
            c["hit" if a["face"][1] else "miss"] += 1
            c["ammo"] += a["debited"]
            c[intent.weapon] += 1
            if intent.on_miss and not a["face"][1]:
                require(a["damage"] == 5 and not a["extra"], "wrong graze")
                c["graze"] += 1
            c["usedVex"] += int(a["benefit"])
            c["sap"] += int(a["sap"])
            c["grantedVex"] += int(a["vex"])
            c["bonus"] += int(bool(a["extra"]))
            c["opportunity"] += int(menu.react)
            c["studied"] += int(
                next(x.studied for x in menu.targets if x.name == intent.target)
            )
    return dict(c)


def play(case, grid, build, load, rep, available, reverse, fast):
    remaining = list(reversed(available)) if reverse else list(available)
    results = {}
    batches = []
    checks = 0
    cost = 0
    while remaining:
        active = remaining.pop(0)
        ob = scene.Monitor(build, active, remaining if fast else (), fast)
        raw, values, mark = drive(case, load[active], grid, ob, rep)
        deals = pack(ob, raw, values, mark)
        require(active in deals and set(deals).isdisjoint(results), "double use")
        results.update(deals)
        batches.append(list(deals))
        checks += ob.footprints
        cost += ob.windows
        remaining = [u for u in remaining if u not in deals]
    changes = {}
    for left, right in comparisons(build):
        if left in results and right in results:
            changes[left + "/" + right] = compare(results[left], results[right], rep)
    summary = {k: [*v[:4], stats(v[4], rep)] for k, v in results.items()}
    return [rep, summary, changes], (batches, checks, cost)


def one(index, build, grid, fast, reverse, limit=8):
    case = cohorts.dex.pilot.draws()[index]
    load = loadouts(case, build)
    modes = list(load)
    outcomes = []
    meta = []
    for rep in [-1, *range(limit)]:
        if not modes:
            break
        result, cost = play(case, grid, build, load, rep, modes, reverse, fast)
        outcomes.append(result)
        meta.append(cost)
        if rep == 0:
            modes = [k for k in modes if result[1][k][2][3]]
        if rep > 0:
            for mode, row in result[1].items():
                original = outcomes[1][1][mode]
                require(
                    row[2][:4] == original[2][:4] and row[3] == original[3],
                    "changed prefix",
                )
    return [case[0], case[1].index(0), outcomes, meta]


def worker(task):
    index, build, grid, mode, path = task
    start = time.process_time()
    try:
        value = one(index, build, grid, mode != "direct", mode == "reverse")
        summary = digest(value[:3])
        (path / f"{index}-{build}-{grid}.z").write_bytes(
            zlib.compress(encode(value), 3)
        )
        return index, build, grid, summary, time.process_time() - start
    except Exception:  # noqa: BLE001 -- save failed shard and reject the entire run
        import traceback

        (path / f"{index}-{build}-{grid}.error").write_text(traceback.format_exc())
        return index, build, grid, "invalid", time.process_time() - start


def batch(
    folder,
    mode,
    indices,
    builds=("dex", "str"),
    grids=("square", "alternating"),
    before=None,
):
    cohorts.protect(folder)
    folder.mkdir()
    orders = [(i, b, g, mode, folder) for i in indices for b in builds for g in grids]
    if mode == "reverse":
        orders.reverse()
    begin = time.perf_counter()
    with cohorts.pool() as runners:
        rows, elapsed = cohorts.measure(runners, worker, orders, mode)
    result = {
        "mode": mode,
        "rows": rows,
        "seconds": elapsed,
        "wall": time.perf_counter() - begin,
        "rankEligible": False,
    }
    (folder / "result.json").write_bytes(encode(result))
    print("finished", mode, len(rows), round(elapsed, 3), flush=True)
    bad = [r[:3] for r in rows if r[3] == "invalid"]
    require(not bad, ("invalid cases", len(bad), bad[:5]))
    if before:
        matched = [list(r[:4]) for r in rows]
        expected = [
            r[:4] for r in json.loads((before / "result.json").read_bytes())["rows"]
        ]
        require(matched == expected, "controller or witness difference")


if __name__ == "__main__":
    src, home = map(Path, sys.argv[1:3])
    large = sys.argv[3:4] == ["--great"]
    modes = sys.argv[3 + int(large) :] or ["direct", "forward", "reverse"]
    require(set(modes) <= {"direct", "forward", "reverse"}, "unknown mode")
    cohorts.decks(src)
    for mode in modes:
        batch(
            home / mode,
            mode,
            cohorts.JOBS,
            builds=("great",) if large else ("dex", "str"),
            before=(home / "direct" if mode != "direct" else None),
        )
