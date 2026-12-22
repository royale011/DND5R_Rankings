"""Reconstruct matched 1A results. No posterior weighting of layouts or player choices."""

from collections import Counter, defaultdict
from fractions import Fraction as F
from itertools import product

from . import scout_layout as layout
from . import scout_runs as runs
from . import scout_timing as timing
from . import town_report as parent
from .chain_catalog import require
from .margin_review import LABELS, classify

table = parent.table
ARM = runs.ARMS
SEATS = ("full", "ref")
EVENTS = ("before", "chosen", "unseen", "outbound", "inbound", "immediate")
CONTRAST = {
    "standard": "prior",
    "quiet": "standard",
    "strict": "standard",
    "escape": "standard",
    "hold": "standard",
    "armor": "standard",
    "ready": "standard",
    "offset": "near",
    "space": "offset",
}
PROTOCOL = ("prior", "standard", "quiet", "strict", "escape", "hold", "armor", "ready")
SAMPLE = ("near", "offset", "space")
STATS = (
    "cargo",
    "hostage",
    "village",
    "dead",
    "unknown",
    "selfSafe",
    "othersSafe",
    "selfDead",
    "othersDead",
    "west",
    "post",
    "den",
)
DELTA = ("cargo", "hostage", "village", "dead", "unknown", "selfSafe", "othersSafe")
PANELS = ("A", "B", "all")


def root(g):
    return next(v for v in g.values() if not int(v["forced"]))


def eligibility(row, style):
    if style == "strict":
        return row["event"] in ("inbound", "unseen")
    if style == "quiet":
        return row["event"] == "inbound"
    if style == "escape":
        return (
            row["event"] in ("inbound", "outbound")
            and row["plan"] == "signal-back"
            and not int(row["disengage"])
        )
    if style == "armor":
        return int(row["mailTie"])
    if style == "space":
        return int(row["canPress"])
    raise ValueError(style)


def outcome(g):
    a = table.numbers(g)
    a["arrived"] = F(sum(int(t.get("arrived", 0)) for t in g.values()), len(g))
    for name in (
        "denHP",
        "denSlot",
        "denFirst",
        "denCleric",
        "denPact",
        "westFirst",
        "darts",
        "snake",
    ):
        a[name] = F(sum(int(t.get(name, 0)) for t in g.values()), len(g))
    require(a["village"] + a["dead"] + a["unknown"] == 4, "missing person")
    limits = table.previous.design.collapse(table.old.by_face(g))
    require(a["score"] == 100 * limits[0], "wrong payoffs")
    return a, limits, root(g)


def setup(records):
    old, people = table.assemble(
        *(parent.rows(k) for k in ("leaves", "starts", "amendments", "revised"))
    )
    address = table.addr
    d = defaultdict(dict)
    fixes = defaultdict(dict)
    for row in records:
        k = address(row), row["loss"], row["method"]
        target = fixes if int(row["corrected"]) else d
        face = int(row["face"])
        require(
            face not in target[k] and row["event"] in EVENTS,
            "duplicate or unregistered",
        )
        target[k][face] = row
    for key, panel in d.items():
        if any(int(row["reverse"]) for row in panel.values()):
            table.old.domains(panel)
            fresh = fixes.pop(key, {})
            require(
                fresh and all(not int(t["reverse"]) for t in fresh.values()),
                "missing or repeated cover correction",
            )
            table.old.domains(fresh)
            require(
                all(
                    root(panel)[f] == root(fresh)[f]
                    for f in ("event", "lead", "plan", "notice", "back", "contactAt")
                ),
                "changed before first shot",
            )
            d[key] = fresh
    require(not fixes, "untriggered correction")
    choices = {}
    sample = layout.sample()
    for key, x in people.items():
        for arm in ("",) if int(x["won"]) else ARM:
            original = old[key, *table.choice(x, "prior", arm or "empty")]
            visit = key, arm

            def fetch(style, visit=visit):
                g = d.pop((*visit, style), {})
                require(
                    g
                    and len(
                        {
                            (v["arm"], v["driver"], v["event"], v["lead"])
                            for v in g.values()
                        }
                    )
                    == 1,
                    "missing branch",
                )
                return outcome(g)

            before = outcome(original)
            main = fetch("standard")
            entries = {"prior": before, "standard": main}
            for style in ("strict", "quiet", "escape", "armor"):
                entries[style] = fetch(style) if eligibility(main[2], style) else main
            entries["ready"] = timing.early(main, entries["strict"])
            if timing.also(main[2]):
                entries["reserve"] = fetch("reserve")
                entries["carry"] = fetch("carry")
            # No light after shopping: compare taking the original walk back
            # before entering the trail. No debit, location or failed check reset.
            entries["hold"] = (
                before if arm and before[2]["stop"] == "light-unresolved" else main
            )
            if key[2] in sample and arm in ("", "empty"):
                entries["near"] = main
                far = entries["offset"] = fetch("offset")
                entries["space"] = (
                    fetch("space") if eligibility(far[2], "space") else far
                )
                require(
                    main[2]["notice"] == far[2]["notice"]
                    and main[2]["event"] == far[2]["event"],
                    "new decision before observing position",
                )
            choices[visit] = entries
    require(not d, "extra attempts")
    return choices, people


def key_for(key, people, arm):
    return key, "" if int(people[key]["won"]) else arm


def compare(rows):
    out = {
        n: []
        for n in (
            "summary",
            "changes",
            "events",
            "paired",
            "routes",
            "history",
            "supplies",
        )
    }
    choices, people = setup(rows)
    sample = layout.sample()
    prev = {
        (int(x["level"]), x["grid"], x["loss"], x["panel"]): x
        for x in parent.rows("summary")
        if x["order"] == "prior"
    }
    for lv, grid in product((1, 2), ("square", "alternating")):
        for arm, styles in [(a, PROTOCOL) for a in ARM] + [("empty", SAMPLE)]:
            means = {}
            keys = (
                table.seeds["all"]
                if styles == PROTOCOL
                else [s for s in table.seeds["all"] if s in sample]
            )
            for style in styles:
                pop = []
                events = defaultdict(Counter)
                routes = defaultdict(Counter)
                loss = defaultdict(Counter)
                for seed in keys:
                    pair = {}
                    for side in SEATS:
                        k = lv, grid, seed, side
                        entry = choices[key_for(k, people, arm)]
                        vals, bounds, y = entry[style]
                        pair[side] = (vals, bounds, y)
                        if style != "prior":
                            event = y.get("event", "held")
                            group = events[side, event]
                            group.update(vals)
                            group["n"] += 1
                            group["meet"] += int(bool(y.get("shared")))
                            group["escape"] += int(y.get("disengage", 0))
                            group["wantedBack"] += int(y.get("plan") == "signal-back")
                            group["entered"] += vals.get("arrived", 0)
                            group["touched"] += int(
                                entry[style]
                                is not entry[CONTRAST.get(style, "standard")]
                            )
                        if arm == "empty" and style not in SAMPLE:
                            group = routes[
                                side,
                                people[k]["route"] if int(people[k]["won"]) else "lost",
                            ]
                            group.update(vals)
                            group["n"] += 1
                        if not int(people[k]["won"]) and style in PROTOCOL:
                            group = loss[side]
                            group.update(vals)
                            group["n"] += 1
                            group["metEnemy"] += int(
                                y.get("event") in ("outbound", "inbound", "immediate")
                            )
                            group["stayedBack"] += int(
                                style == "hold" and entry["hold"] is entry["prior"]
                            )
                    f, fa, fx = pair["full"]
                    r, ra, rx = pair["ref"]
                    line = table.old.scoring.Opening(seed, fa, ra)
                    require(
                        f["score"] - r["score"] == line.confirmed * 100, "not matched"
                    )
                    pop.append((line, f, r))
                    if arm == "empty":
                        out["paired"].append(
                            dict(
                                level=lv,
                                grid=grid,
                                policy=style,
                                seed=seed,
                                net=100 * line.confirmed,
                                **{
                                    s + "_" + k: a[0][k]
                                    for s, a in pair.items()
                                    for k in ("score", *DELTA)
                                },
                                fullEvent=fx.get("event", "prior"),
                                refEvent=rx.get("event", "prior"),
                            )
                        )
                basis = {"level": lv, "grid": grid, "policy": style, "loss": arm}
                for name, groups, field, more in (
                    (
                        "events",
                        events,
                        "event",
                        ("meet", "escape", "wantedBack", "touched", "entered"),
                    ),
                    ("routes", routes, "route", ()),
                    (
                        "supplies",
                        {(s, "robbery"): g for s, g in loss.items()},
                        "route",
                        ("metEnemy", "stayedBack"),
                    ),
                ):
                    for (side, k), c in sorted(groups.items()):
                        out[name].append(
                            basis
                            | dict(
                                side=side,
                                **{field: k},
                                n=c["n"],
                                **{a: c[a] for a in (*STATS, *more)},
                            )
                        )
                for panel in PANELS:
                    ids = set(table.seeds[panel])
                    subset = [u for u in pop if u[0].seed in ids]
                    n = len(subset)
                    require(
                        n
                        == (512 if styles == PROTOCOL else 64)
                        // (1 if panel == "all" else 2),
                        "panel size",
                    )
                    left = Counter()
                    right = Counter()
                    for _, f, r in subset:
                        left.update(f)
                        right.update(r)
                    checks = (
                        table.old.precision.check([x[0] for x in subset])
                        if panel == "all" and styles == PROTOCOL and arm == "empty"
                        else {}
                    )
                    stamp = basis | {"panel": panel, "n": n}
                    a, b = left["score"] / n, right["score"] / n
                    total = stamp | dict(
                        full=a,
                        ref=b,
                        net=a - b,
                        cargoPart=75 * (left["cargo"] - right["cargo"]) / n,
                        guidePart=25 * (left["hostage"] - right["hostage"]) / n,
                        low=sum(100 * x[0].low for x in subset) / n,
                        high=sum(100 * x[0].high for x in subset) / n,
                        **{
                            s + "_" + k: v[k]
                            for s, v in zip(SEATS, (left, right), strict=True)
                            for k in STATS
                        },
                        **{
                            k: checks.get(k, "")
                            for k in ("observedLow", "observedHigh", "se")
                        },
                    )
                    require(
                        total["net"] == total["cargoPart"] + total["guidePart"],
                        "not additive",
                    )
                    if style == "prior":
                        p = prev[lv, grid, arm, panel]
                        require(
                            all(
                                total[k] == F(p[k])
                                for k in ("full", "ref", "net", "low", "high")
                            ),
                            "shifted baseline",
                        )
                    out["summary"].append(total)
                    means[style, panel] = total
                    if style not in CONTRAST:
                        continue
                    original = means[CONTRAST[style], panel]
                    da = a - original["full"]
                    db = b - original["ref"]
                    out["changes"].append(
                        stamp
                        | dict(
                            previous=CONTRAST[style],
                            fullDelta=da,
                            refDelta=db,
                            netDelta=da - db,
                            direction=classify((da, da), (db, db)),
                            **{
                                k: total[k] - original[k]
                                for s in SEATS
                                for var in DELTA
                                for k in (s + "_" + var,)
                            },
                        )
                    )
    out["timing"] = list(timing.panels(choices))
    out["history"] = parent.rows("history")
    for scope, options in (("scout", PROTOCOL), ("layout", SAMPLE)):
        counts = Counter(
            x["direction"]
            for x in out["changes"]
            if x["panel"] != "all" and x["policy"] in options and x["loss"] == "empty"
        )
        out["history"].append(
            {
                "scope": "1A-" + scope,
                "n": sum(counts.values()),
                **{k: counts[k] for k in LABELS},
            }
        )
    return out
