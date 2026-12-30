"""Light has one location at a time. A payment to relight is not safe passage."""

import os
from collections import Counter, defaultdict
from pathlib import Path

from west_check import digest, encode, home, packet, require, stamp


def examine(row):
    lights = row["light"]
    b = row["battle"]
    story = b["lamp"]
    require(
        lights["method"] == story["method"] and lights["id"] == story["initial"],
        "no lamp identity",
    )
    holder = story["initial"]
    byId = {w["id"]: w for w in b["prior"]}
    fuel = lights.get("fuel")
    physical = bool(fuel)
    reserved = Counter()
    observed = Counter()
    if physical:
        reserved[holder, fuel[0]] += 1
    occupied = {}
    ground = None
    out = False
    actions = story["events"]
    at = b["start"]
    for i, e in enumerate(actions):
        when, which, by = e[:3]
        require(when >= at and when <= b["at"], "unknown time")
        at = when
        observed[which] += 1
        if which == "handover":
            require(
                i == 0
                and physical
                and holder == by
                and e[3] != by
                and e[3] in byId
                and e[4] == 6
                and when == b["start"] + 6
                and byId[by]["hp"] > 0
                and byId[e[3]]["hp"] > 0,
                "free handoff",
            )
            holder = e[3]
        elif which in ("set-down", "dropped"):
            require(not out and physical and holder == by, "duplicate object")
            if which == "set-down":
                require(e[3][0] <= 10 and e[3][1] <= 6, "wet placement")
            else:
                require(
                    any(
                        t == when
                        and k == "injury"
                        and values[1] == by
                        and values[5] == 0
                        for _, t, w, k, *values in b["moves"]
                    ),
                    "drop without injury",
                )
            ground = e[3]
            holder = None
        elif which == "water":
            require(physical and not out and holder == by, "unobserved water")
            wave = next(
                item for item in b["moves"] if item[3] == "flood" and item[1] == when
            )
            require(
                (by in wave[5])
                if by
                else (ground == e[3] and ground[0] >= 11 and ground[1] < 12),
                "unexposed object",
            )
            out = True
        elif which == "relit":
            _, _, by, location, method, cost, limit = e
            require(
                any(
                    item[3] == "relit"
                    and item[2] == by
                    and item[1] == when
                    and item[4] == method
                    for item in b["moves"]
                ),
                "unseen relight",
            )
            require(
                out
                or any(
                    q[1] == "relit" and q[4] == "Dancing Lights" for q in actions[:i]
                ),
                "already lit",
            )
            holder = by
            ground = None
            physical = method == "Torch"
            out = False
            observed["new-" + method] += 1
            if physical:
                bundle, was, left = cost
                require(
                    (
                        bundle in ("Dungeoneer's Pack", "Explorer's Pack")
                        or (
                            bundle == "Torch"
                            and dict(byId[by]["gear"]).get("Torch") == 10
                            and dict(byId[by]["gear"]).get("Tinderbox")
                        )
                    )
                    and dict(byId[by]["gear"])[bundle] > 0
                    and was == 10 - reserved[by, "Torch"] == left + 1
                    and left >= 0
                    and not any(
                        q[3] == "flood" and q[1] <= when and by in q[5]
                        for q in b["moves"]
                    )
                    and limit == when + 3600,
                    "unconfirmed dry fuel",
                )
                reserved[by, "Torch"] += 1
            else:
                require(
                    method in ("Produce Flame", "Dancing Lights")
                    and limit - when == (60 if method == "Dancing Lights" else 600),
                    "spell time",
                )
                require(
                    any(
                        tag == cost[0]
                        and by == payer
                        and spell == method
                        and rank is None
                        and path == "cantrip"
                        and ch == cost[2]
                        for t, payer, to, spell, path, rank, _, _, tag, ch in b["fees"]
                    ),
                    "missing magical ownership",
                )
                if method == "Dancing Lights":
                    require(
                        len(cost[1]) == 4
                        and all(
                            any(
                                a != b
                                and max(abs(k - l) for k, l in zip(a, b, strict=True))
                                <= 4
                                for b in cost[1]
                            )
                            for a in cost[1]
                        ),
                        "isolated dancing light",
                    )
        else:
            raise ValueError("unknown light event")
        occupied[when] = holder if physical else None
    require(
        (holder, ground, out, physical)
        == (story["holder"], story["ground"], story["extinct"], story["physical"]),
        "lost light",
    )
    for rd, t, by, act, *terms in b["moves"]:
        if act not in ("attack", "missile"):
            continue
        weapon = terms[1] if act == "attack" else terms[0]
        if weapon not in ("Longbow", "Shortbow", "Greataxe"):
            continue
        at_hand = story["initial"] if fuel else None
        for when, name in occupied.items():
            if when < t:
                at_hand = name
            elif when == t and any(
                q[0] == t and q[1] == "set-down" and q[2] == by for q in actions
            ):
                at_hand = None
        require(at_hand != by, "two hands unavailable")
    return observed


def run():
    rows = defaultdict(Counter)
    reads = []
    examples = {}
    compare = Path(os.environ.get("WEST_COMPARISON", home))
    historical = os.environ.get("WEST_REJECTED")
    require(
        not historical or Path(historical).resolve() != home.resolve(),
        "rejected trials need a separate directory",
    )
    for early, lit, full in (
        ("no-stop", "held-first", "torches-first"),
        ("stopover", "held-rested", "torches-rested"),
    ):
        for side in ("ranged", "close"):
            for j in range(572):
                held = packet(compare, lit, side, j)
                rows_now = packet(home, full, side, j)
                former = (
                    packet(Path(historical), early, side, j) if historical else held
                )
                require(len(held) == 8, "paired openings missing")
                for i, (first, costed, ready) in enumerate(
                    zip(former, held, rows_now, strict=True)
                ):
                    require(
                        first["key"] == ready["key"] == costed["key"]
                        and ready["stop"] == first["stop"] == costed["stop"],
                        "not paired",
                    )
                    _, _, _, role, grid, edition, _ = first["key"]
                    stat = rows[full, side, edition, grid, role]
                    stat["starts"] += 1
                    require(
                        ready["key"][:2] == [j, i]
                        and ready.get("party") == costed.get("party")
                        and ready.get("light") == costed.get("light"),
                        "changed roster or supplies",
                    )
                    if "battle" not in first:
                        require(costed == ready == first, "unknown opening")
                        continue
                    a = first["battle"]
                    b = costed["battle"]
                    c = ready["battle"]
                    lamp = first["light"]
                    if lamp.get("fuel"):
                        stat["gear"] += 1
                        if historical:
                            stat["formerBow"] += int(
                                any(
                                    v[2] == lamp["id"]
                                    and v[3] == "missile"
                                    and v[4] in ("Longbow", "Shortbow")
                                    for v in a["moves"]
                                )
                            )
                    for cell in (costed, ready):
                        try:
                            events = examine(cell)
                        except Exception:
                            print(full, side, j, i, cell["battle"]["lamp"], flush=True)
                            raise
                    if historical and not lamp.get("fuel"):
                        stripped = {k: v for k, v in b.items() if k != "lamp"}
                        require(
                            a == stripped and first["choosing"] == costed["choosing"],
                            "unrelated difference",
                        )
                    if not b["lamp"]["extinct"]:
                        require(costed == ready, "earlier divergence")
                    else:
                        stat["lostLight"] += 1
                        point = next(
                            i
                            for i, v in enumerate(b["lamp"]["events"])
                            if v[1] == "water"
                        )
                        require(
                            b["lamp"]["events"][: point + 1]
                            == c["lamp"]["events"][: point + 1],
                            "changed start",
                        )
                        flood = next(
                            k
                            for k, v in enumerate(b["moves"])
                            if v[3] == "flood" and v[1] == b["lamp"]["events"][point][0]
                        )
                        require(
                            b["moves"][: flood + 1] == c["moves"][: flood + 1],
                            "decision before observing loss",
                        )
                    stat.update(events)
                    stat["relitEpisodes"] += int(events["relit"] > 0)
                    if historical:
                        stat["earlierUpper"] += int(a["key"] == "upper")
                    stat["costedUpper"] += int(b["key"] == "upper")
                    stat["currentUpper"] += int(c["key"] == "upper")
                    stat["recoveredUpper"] += int(
                        b["key"] != "upper" and c["key"] == "upper"
                    )
                    stat["noLongerUpper"] += int(
                        b["key"] == "upper" and c["key"] != "upper"
                    )
                    if b["key"] != "upper" and c["key"] == "upper":
                        examples.setdefault(full, [side, j, i])
                    reads.append([j, i, stamp(b["lamp"]), stamp(c["lamp"])])
    doc = dict(
        eligible=False,
        conditions=[[*k, v] for k, v in rows.items()],
        examples=examples,
        proof=digest(reads),
    )
    print(sum(rows.values(), Counter()), examples)
    (home / "light-control.json").write_bytes(encode(doc))


if __name__ == "__main__":
    run()
