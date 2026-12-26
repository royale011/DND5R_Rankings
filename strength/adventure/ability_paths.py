"""Locate opposing outcomes by route. Keep at-risk people distinct from confirmed deaths."""

from collections import Counter, defaultdict

from strength.adventure import ability_outcomes as study
from strength.adventure.chain_catalog import require


def endpoint(s):
    if s["arrived"]:
        return "station"
    if s["trip"]:
        return "retreated"
    return "cleared" if s["passable"] else "stopped"


def compare(before, after):
    lower = after["lower"] - before["lower"]
    saved = (
        after["selfSafe"] + after["friends"] - before["selfSafe"] - before["friends"]
    )
    death = after["dead"] - before["dead"]
    pending = after["open"] - before["open"]
    require(saved + death + pending == 0, "lost survivor")
    return Counter(
        starts=1,
        delta=lower,
        higher=int(lower > 0),
        lower=int(lower < 0),
        saved=saved,
        dead=death,
        pending=pending,
        deathOpposes=int(lower * death > 0),
        safetyOpposes=int(lower * saved < 0),
        moreBoth=int(saved > 0 and death > 0),
        changedLife=int(any(after[k] != before[k] for k in study.FIELDS)),
        more=max(0, after["finish"] - before["finish"]),
        less=max(0, before["finish"] - after["finish"]),
    )


def track(roster, grid):
    for (tag, g, arm), (scores, col, _) in roster.items():
        if g != grid or arm == "off":
            continue
        old, earlier, _ = roster[tag, g, "off"]
        left, right = study.field(old, study.N), study.field(scores, study.N)
        yield (
            (tag, grid, arm, "road", endpoint(old[0]), endpoint(scores[0])),
            compare(left, right),
        )
        for path, b, a in zip(study.AREAS[1:], earlier, col, strict=True):

            def stage(t):
                return (
                    "retrieved"
                    if t["acquired"]
                    else "engine"
                    if t["engine"]
                    else "approach"
                )

            yield (tag, grid, arm, path, stage(b), stage(a)), compare(b, a)


def reduce(rows, output, changes):
    for j, seed, roster in rows:
        for grid in study.GRIDS:
            for k, x in track(roster, grid):
                output[k].update(x)
                if x["more"] or x["less"] or x["deathOpposes"] or x["safetyOpposes"]:
                    changes.append({"opening": j, "seed": seed, **label(k), **x})
        yield j, seed, roster


def label(k):
    return dict(
        zip(("tag", "grid", "arm", "mission", "before", "after"), k, strict=True)
    )


def summarize(rows, measure):
    by_route = defaultdict(Counter)
    shifts = []
    results = measure(reduce(rows, by_route, shifts))
    total = defaultdict(Counter)
    for k, t in by_route.items():
        total[k[:4]].update(t)
    for x in results["results"]:
        if (
            x["batch"] != "all"
            or x["arm"] == "off"
            or x["mission"] == "road"
            and x["repeat"] != study.N
        ):
            continue
        y = total[x["tag"], x["grid"], x["arm"], x["mission"]]
        require(
            y["starts"] == 572
            and x["delta"] == y["delta"]
            and y["more"] == x["finishPlus"]
            and y["less"] == x["finishMinus"],
            "inconsistent aggregate",
        )
    by_route.update({(*k, "all", "all"): x for k, x in total.items()})
    return results | {
        "routes": [label(k) | t for k, t in sorted(by_route.items())],
        "changes": shifts,
    }
