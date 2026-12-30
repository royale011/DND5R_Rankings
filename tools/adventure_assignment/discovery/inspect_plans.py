"""After proposals are sealed, compare with an independent legal enumeration and archived branches."""

import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from source import GRIDS, inputs, project

from strength.adventure.chain_catalog import require
from strength.adventure.ironrot_grid import gap
from strength.adventure.validation import digest, encode


def legal(scene, rounds=1):
    # Forward oracle. Start holding the existing object. Stay or transfer once,
    # then let each available member attempt removal in that physical state.
    owner, alternate, team = scene
    mode = "alternating" if alternate else "square"
    people = {p[0]: p for p in team}
    require(
        len(people) == len(team) and len({tuple(p[2]) for p in team}) == len(team),
        "occupancy",
    )
    for identity, start, mid, speed, room, can_give, can_take in team:
        require(
            room >= 0
            and all(v % 5 == 0 for v in start + mid)
            and start[2] == mid[2]
            and gap(mode, start, mid) + gap(mode, mid, start) <= speed,
            "unavailable meeting",
        )
    require(owner in people, "absent")
    states = [(owner, 0)]
    for i, _, target, _, room, handle, _ in team:
        if (
            rounds >= 1
            and i != owner
            and room >= 400
            and handle
            and people[owner][5]
            and gap(mode, people[owner][2], target) <= 5
        ):
            states.append((i, 1))
    return {(a, t[0], c) for a, c in states for t in team if t[6]}


def ensure(scene, plans):
    a = legal(scene)
    require(
        len(plans) == len(a) and set(map(tuple, plans)) == a, "unverified proposals"
    )
    return a


def selected(opening, seat):
    k = opening % 286
    return 286 * seat // 41 <= k < 286 * (seat + 1) // 41


def restore(view, states):
    # No proposal code here. Decode labels only from the old, already-paid action.
    arms = {}
    for name in ("same", "touch", "key", "fast"):
        if name not in states:
            continue
        record = states[name]
        start, end, prior, owner, attempts = record[2]
        require(
            (start, prior) == (view["at"], view["key"])
            and end - start == int(prior != owner)
            and sorted(attempts) == [0, 1, 2, 3],
            "handoff",
        )
        k = owner, attempts[0], end - start
        require(
            arms.setdefault(k, record[0][4]) == record[0][4],
            "same agency, conflicting delivery",
        )
    i, j = view["base"][0], view["quick"]
    require(
        {(a, b) for a, b, _ in arms} == {(s, t) for s in (i, j) for t in (i, j)},
        "old actors",
    )
    return arms


def estimate(support, test):
    """The held-out outcome is read solely for measuring a frozen exclusion."""
    include_any = max(support["touch"], support["key"]) > support["same"]
    include_both = min(support["touch"], support["key"]) > support["same"]
    ties_ok = max(support["touch"], support["key"]) >= support["same"]
    x = Counter()
    for method, keep in (
        ("either", include_any),
        ("both", include_both),
        ("ties", ties_ok),
        ("joint", True),
    ):
        if not keep:
            x[method + "Cut"] = 1
            x[method + "Unseen"] = test["different"]
            x[method + "Only"] = test["unique"]
            x[method + "Delta"] = test["fast"] - test["same"]
            x[method + "Gained"] = test["gained"]
            x[method + "Lost"] = test["lost"]
        else:
            x[method + "Retained"] = 1
    return x


def summary(values):
    return {
        k: values[k]
        for k in (
            "n",
            "ready",
            "different",
            "plans",
            "fixed",
            "more",
            "first",
            "keepers",
            "oneActor",
            "twoActors",
            "same",
            "touch",
            "key",
            "fast",
            "unique",
            "gained",
            "lost",
        )
    }


def validate(archive, source, pred, out):
    groups = defaultdict(Counter)
    chosen = {}
    with source.open("rb") as snapshots, pred.open("rb") as proposals:
        for j, _, rows in inputs(archive):
            wave = j // 286
            candidates = {}
            for i, grid, *_, view, states in rows:
                x = Counter(n=1)
                if view is not None:
                    raw = snapshots.readline()
                    scene = project(view, grid)
                    reference, plans = json.loads(proposals.readline())
                    require(
                        reference == hashlib.sha256(raw).hexdigest()
                        and json.loads(raw) == scene,
                        "unknown input",
                    )
                    valid = ensure(scene, plans)
                    archived = restore(view, states)
                    require(set(archived) <= valid, "missing prior")
                    x.update(
                        ready=1,
                        plans=len(valid),
                        fixed=len(archived),
                        more=len(valid) - len(archived),
                        first=len({b for a, b, c in valid}),
                        keepers=len({a for a, b, c in valid}),
                        oneActor=sum(a == b for a, b, c in valid),
                        twoActors=sum(a != b for a, b, c in valid),
                    )
                    if len(archived) == 4:
                        x["different"] += 1
                    if selected(j, i) and (wave, i) not in chosen:
                        candidates.setdefault(i, {})[grid] = [plans, reference]
                for name in ("same", "touch", "key", "fast"):
                    x[name] = states.get(name, states["same"])[0][4]
                x["gained"] = int(x["fast"] > x["same"])
                x["lost"] = int(x["fast"] < x["same"])
                x["unique"] = int(x["fast"] > max(x["key"], x["touch"], x["same"]))
                for actor in (i, "all"):
                    for k in (wave, "both"):
                        groups[grid, k, actor].update(x)
            for i, arms in candidates.items():
                if set(arms) == set(GRIDS):
                    chosen[wave, i] = [j, i, arms]
        require(not snapshots.read(1) and not proposals.read(1), "unused proposals")
    cuts = []
    by = {}
    for grid in GRIDS:
        for w in (0, 1, "both"):
            value = groups[grid, w, "all"]
            require(
                value["n"] == (572 if w == "both" else 286) * 41, "incomplete cohort"
            )
            strict = sum(
                max(x["key"], x["touch"]) < x["same"] < x["fast"]
                for x in (groups[grid, w, i] for i in range(1, 41))
            )
            by[f"{grid}/{w}"] = dict(
                **summary(value), negativeSinglesPositivePair=strict
            )
        for train, test in ((0, 1), (1, 0)):
            for mode, actors in (
                ("all", ["all"]),
                ("byRole", range(1, 41)),
                ("control", [0]),
            ):
                amounts = Counter()
                for i in actors:
                    a, b = groups[grid, train, i], groups[grid, test, i]
                    amounts.update(estimate(a, b))
                    amounts.update(
                        positions=1,
                        tests=b["n"],
                        different=b["different"],
                        unique=b["unique"],
                    )
                cuts.append([grid, train, test, mode, amounts])
    subset = sorted(chosen.values())
    out.mkdir()
    (out / "requests.json").write_bytes(encode(subset))
    (out / "coverage.json").write_bytes(
        encode(
            dict(
                eligible=False,
                verified=by,
                exclusions=cuts,
                scenes=digest(subset),
                proposal=hashlib.sha256(pred.read_bytes()).hexdigest(),
                sampled=[[j, i] for j, i, _ in subset],
                roles=[
                    [k, g, i, summary(groups[k, g, i])]
                    for k in GRIDS
                    for g in (0, 1)
                    for i in range(41)
                ],
            )
        )
    )
    print(len(subset), by["square/both"], by["alternating/both"])


if __name__ == "__main__":
    validate(*(Path(s) for s in sys.argv[1:]))
