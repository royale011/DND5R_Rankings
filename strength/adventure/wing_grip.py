"""A single visible approach. Reaching the stone, moving it without a lock,
escaping a grab and leaving the museum are different events.
"""

from fractions import Fraction as F

from .chain_catalog import read, require
from .validation import digest
from .wing_turn import SOUTH, movement, race

# Projected starting posts. No unpublished map coordinates are inputs to the player.
POSTS = (((1, 4), (1, 5), (1, 6), (1, 7)), ((6, 5), (5, 5), (4, 6), (3, 6)))
STONE = (6, 4)


def distance(a, b):
    return 5 * max(abs(i - j) for i, j in zip(a, b, strict=True))


def leave(post, walk):
    # A Reaction is immediately before the departure, not at the destination.
    return next(
        (
            a
            for a, b in zip(walk, walk[1:])
            if distance(post, a) <= 5 < distance(post, b)
        ),
        None,
    )


def validate(routes=POSTS):
    require(
        len(routes) == 2
        and len(set(w for route in routes for w in route)) == sum(map(len, routes)),
        "duplicated guard",
    )
    path = SOUTH[1:]
    require(
        distance(path[-1], STONE) == 5 and movement(SOUTH) <= 30, "invalid action point"
    )
    for route in routes:
        reach = leave(route[-1], path)
        require(
            not set(route).intersection(SOUTH)
            and movement(route) <= 30
            and movement(route, True) <= 30
            and distance(route[-1], path[0]) <= 5
            and reach is not None
            and distance(reach, STONE) > 5
            and leave(route[0], path) is None,
            "not a free-hand intervention",
        )


def distance_ruling(steps):
    from . import grid_policy

    paired = {name: {} for name in grid_policy.MODES}
    approach = SOUTH
    full = (*SOUTH, *SOUTH[-2::-1])
    for t in steps:
        for mode in paired:
            prefix = "alt" if mode == "alternating" else ""
            a, b = (
                ("altToDisplay", "altRoundTrip")
                if prefix
                else ("toDisplay", "roundTrip")
            )
            key = (t["seed"], t["subject"], t["team"])
            require(key not in paired[mode], "duplicate path")
            paired[mode][key] = (t[a], t[b], t["speed"])

    def confirm(mode, key, row):
        # Independently count moves and every second diagonal within this turn.
        def cost(path):
            diagonal = sum(
                a[0] != b[0] and a[1] != b[1] for a, b in zip(path, path[1:])
            )
            return 5 * (len(path) - 1 + (diagonal // 2 if mode == "alternating" else 0))

        grid_policy.consistent(
            row[:2] == (cost(approach), cost(full)), "different debit for path"
        )

    return grid_policy.choose(paired, confirm)


def inputs():
    validate()
    return {
        file + "#" + p: digest(read(file, p))
        for file, p in [
            ("variantrules.json", "/variantrule/117"),
            ("variantrules.json", "/variantrule/225"),
            ("conditionsdiseases.json", "/condition/11"),
            ("actions.json", "/action/2"),
            (
                "book/book-xphb.json",
                "/bookData/0/data/1/entries/16/entries/7/entries/2",
            ),
        ]
    }


def chance(profile, guards, react, artistFirst):
    require(
        guards in (0, 1, 2) and type(react) is bool and type(artistFirst) is bool,
        "unknown choice",
    )
    # Guard (MM, CR 1/8) STR +1, PB +2. May stow the spear before
    # the unarmed attack on its own turn. Retain the shield.
    escape = F(sum(d + max(profile["saves"]) >= 11 for d in range(1, 21)), 20)
    ahead = race(profile["dex"])
    first = ahead["ahead"] + artistFirst * ahead["tied"]
    # Only while no earlier grapple stopped movement may a later one
    # affect this walk. No saving throw is rerolled upon a failure.
    reach = first + (1 - first) * escape ** (guards * (1 + int(react)))
    quiet = F(sum(d + profile["skill"] >= 10 for d in range(1, 21)), 20)
    return reach, reach * quiet


def trials(profiles):
    validate()
    for role in sorted(profiles):
        p = profiles[role]
        for guards, react in [(0, False), (1, False), (1, True), (2, False), (2, True)]:
            lo, x = chance(p, guards, react, False)
            hi, y = chance(p, guards, react, True)
            yield dict(
                carrier=role,
                save=max(p["saves"]),
                guards=guards,
                opportunity=int(react),
                beforeGuard=str(lo),
                beforePC=str(hi),
                cleanGuard=str(x),
                cleanPC=str(y),
                cleanLowPct=round(float(x) * 100, 4),
                cleanHighPct=round(float(y) * 100, 4),
            )
