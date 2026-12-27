"""Same declared turns, different health on separation. No prior damage is free in scoring."""

from collections import Counter
from itertools import product

from strength.adventure import foundry_window as window
from strength.adventure import grid_policy as grid
from strength.adventure.chain_catalog import require

STEPS = (1, 10, 20, 39, 60, 78)


def replay(row, health):
    require(health in STEPS, "unreviewed sensitivity")
    # Existing choices never inspect the remaining positive total. A changed
    # kill can only truncate a prefix. Do not borrow post-kill health or shots.
    damage = 0
    wind = False
    for item in row["events"]:
        if type(item[0]) is not int:
            continue
        if item[1] == window.FOE:
            wind = True
        if len(item) == 5 and item[1] == "Wizard" and item[2] == "missile":
            points = item[3]
        elif (
            len(item) == 6 and item[1] in ("Fighter", "Rogue") and type(item[2]) is int
        ):
            points = item[4]
        else:
            continue
        damage += points
        require(78 - damage == item[-1], "different prefix")
        if damage >= health:
            return True, not wind, wind
    return False, False, wind


def study():
    proof = grid.choose(
        {m: {t: window.positions(t) for t in ("inline", "aside")} for m in grid.MODES},
        window.geometry,
    )
    rows = []
    for m, t in product(grid.MODES, ("inline", "aside")):
        counts = Counter()
        for j, seed in enumerate(window.SEEDS):
            a = window.volley(seed, m, t, help_mode="leave", midturn=True)
            for h in STEPS:
                victory, early, chill = replay(a, h)
                if h == 78:
                    require(
                        (victory, early, chill)
                        == (a["defeated"], a["preempted"], a["wind"]),
                        "unreproduced opening",
                    )
                for b in (1 + j // 256, 0):
                    for name, flag in (
                        ("n", True),
                        ("defeated", victory),
                        ("beforeWind", early),
                        ("wind", chill),
                    ):
                        counts[h, b, name] += int(flag)
        for h, b in product(STEPS, (1, 2, 0)):
            rows.append(
                dict(
                    mode=m,
                    position=t,
                    hp=h,
                    batch=b,
                    **{
                        name: counts[h, b, name]
                        for name in ("n", "defeated", "beforeWind", "wind")
                    },
                    rankEligible=False,
                )
            )
    return proof, rows
