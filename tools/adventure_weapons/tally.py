"""Count each start once. Eight station suffixes partition that start; a second collector is a control."""

from collections import Counter, defaultdict

import decisions as policy
import replay

from strength.adventure.chain_catalog import require

GRIDS = ("square", "alternating")
BUILDS = ("dex", "str", "great")
SIMPLE = "passive/protect"
EXTRA = "fixedBonus/viking"


def readback(observations):
    (rep, giant), *road = observations
    require(rep == -1 and len(giant) == 2, "no giant")
    result = Counter()
    for prefix, row in zip(("main", "other"), giant, strict=True):
        engine, picked, delivered, hero, team, dead, pending = row
        require(
            hero + team + dead + pending == 4 and delivered <= picked <= engine <= 1,
            "bad delivery",
        )
        for key, n in zip(
            ("Got", "Hero", "Team", "Dead", "Pending"), row[2:], strict=True
        ):
            result[prefix + key] = n
    first, loss, wait, arrived = road[0][1][:4]
    require(
        first + loss + wait == 3
        and [n for n, _ in road] == list(range(8 if arrived else 1)),
        "bad patrol",
    )
    result.update(start=1, safe=first, fallen=loss, unknown=wait, arrived=arrived)
    for _, state in road:
        require(state[:4] == [first, loss, wait, arrived], "patrol changed")
        delivered, hero, team, dead, pending, hi, later = state[4:]
        require(
            hero + team + dead + pending == 4
            and delivered <= arrived
            and hi == 12 - loss,
            "bad station",
        )
        scale = 1 if arrived else 8
        result.update(
            stone=delivered * scale,
            hero=hero * scale,
            team=team * scale,
            dead=dead * scale,
            pending=pending * scale,
            lower=(first + 9 * delivered) * scale,
            upper=hi * scale,
            later=later * scale,
        )
    return result


def classify(kind, at):
    marker = Counter({kind: 1})
    if kind != "choice":
        return marker
    x, y = at[-2:]
    target, weapon = x[0][0] != y[0][0], x[0][1] != y[0][1]
    require(x[1][0] == y[1][0] and x[0][:3] != y[0][:3], "wrong fork")
    marker.update(target=int(target), weapon=int(weapon), both=int(weapon and target))
    if not x[2][1] and not y[2][1]:
        marker.update(
            missed=1,
            missTarget=int(target),
            missWeapon=int(weapon),
            marked=int(x[5] != y[5]),
        )
    return marker


def flags(x, y, rep):
    return (
        (x != y, x[0] != y[0] or x[4] != y[4])
        if rep == 0
        else (x[0] != y[0], x[0][2] != y[0][2])
    )


def result(rows, arm):
    return readback([(rep, view[arm][2]) for rep, view, _ in rows if arm in view])


def modified(branch):
    return readback([(rep, value[2]) for rep, value, _ in branch])


def counterfactual(effect, contrast, domain):
    if domain == "giant":
        return effect["mainGot"] != contrast["mainGot"]
    return effect["lower"] != contrast["lower"]


def collect(index, build, grid, seed, slot, rows, change, old, plans, store):
    key = build + "/" + grid
    agg = store[key]
    require(0 <= slot < 4 and rows[0][0] == -1 and rows[1][0] == 0, "wrong task pair")
    modes = set(policy.policies(build))
    require(modes == rows[0][1].keys() == rows[1][1].keys(), "missing mode")
    scores = {mode: result(rows, mode) for mode in modes}
    for mode, observed in scores.items():
        agg["total"][mode].update(observed)
        agg["batch" + str(index // 286)][mode].update(observed)
    for rep, state, choices in rows:
        require(
            set(choices)
            == {
                a + "/" + b
                for a, b in replay.comparisons(build)
                if a in state and b in state
            },
            "partial comparisons",
        )
        for mode, entry in state.items():
            if rep <= 0:
                agg["actions"][mode].update(entry[4])
    for method, meta in plans.items():
        require(len(rows) == len(meta), "missing comparison")
        for (rep, state, _), (blocks, ranges, windows) in zip(rows, meta, strict=True):
            require(
                sorted(m for block in blocks for m in block) == sorted(state),
                "wrong projection",
            )
            for group in blocks:
                src = state[group[0]]
                for arm in group[1:]:
                    require(
                        [src[0], *src[2:]] == [state[arm][0], *state[arm][2:]],
                        "unearned reuse",
                    )
            agg["cost"][method].update(
                calls=len(blocks), jobs=len(state), distance=ranges, menus=windows
            )
    if build != "great":
        require(set(change) == {"passive", "protect"}, "intervention missing")
        for name, branch in change.items():
            tally = modified(branch)
            scores[name + "Once"] = tally
            agg["total"][name + "Once"].update(tally)
    old_hits = set()
    if old:
        agg["historic"]["starts"]["n"] += 1
    for rep, view, changes in rows[:2]:
        section = "giant" if rep == -1 else "road"
        for pair, (kind, at, _quiet) in changes.items():
            left, right = pair.split("/")
            events = classify(kind, at)
            if events["missed"]:
                a, b = view[left][2], view[right][2]
                changed, mission = flags(a, b, rep)
                events.update(
                    different=int(changed),
                    task=int(mission),
                    weighted=int(counterfactual(scores[left], scores[right], section)),
                )
                if pair == SIMPLE:
                    for arm in (left, right):
                        other = change[arm][rep + 1]
                        require(
                            other[0] == rep and other[2] and not other[2][7][1],
                            "wrong branch",
                        )
                        alt = other[1][2]
                        changed, mission = flags(view[arm][2], alt, rep)
                        events.update(
                            {
                                arm + "Shift": int(changed),
                                arm + "Task": int(mission),
                                arm + "Weighted": int(
                                    counterfactual(
                                        scores[arm], scores[arm + "Once"], section
                                    )
                                ),
                            }
                        )
            agg[section][pair].update(events)
            if old and pair in (SIMPLE, EXTRA) and kind == "choice":
                old_hits.add((pair, "choice"))
                if events["missed"]:
                    old_hits.add((pair, "missed"))
    for pair, kind in old_hits:
        agg["historic"][pair][kind] += 1
    for left, right in replay.comparisons(build):
        diffs = agg["differences"][left + "/" + right]
        a, b = scores[left], scores[right]
        for k in (
            "lower",
            "mainGot",
            "safe",
            "stone",
            "hero",
            "team",
            "dead",
            "pending",
        ):
            if a[k] != b[k]:
                diffs[k + ("Up" if b[k] > a[k] else "Down")] += 1
        if b["lower"] > a["lower"] and b["hero"] + b["team"] < a["hero"] + a["team"]:
            diffs["conflict"] += 1


def storage():
    return defaultdict(lambda: defaultdict(lambda: defaultdict(Counter)))


def final(store):
    require(
        sorted(store) == sorted(b + "/" + g for b in BUILDS for g in GRIDS),
        "missing weapons",
    )
    for row in store.values():
        for mode, score in row["total"].items():
            require(
                score["start"] == 572 and score["upper"] <= 96 * 572, "missing starts"
            )
            if mode.endswith("Once"):
                continue
            require(
                row["batch0"][mode]["start"] == row["batch1"][mode]["start"] == 286,
                "changed shares",
            )
        for key in ("road", "giant"):
            for values in row[key].values():
                require(
                    sum(
                        values[k]
                        for k in ("choice", "hit", "miss", "same", "graze", "approach")
                    )
                    == 572,
                    "task drift",
                )
    require(
        sum(row["historic"]["starts"]["n"] for row in store.values()) == 419,
        "old subset",
    )
    return store
