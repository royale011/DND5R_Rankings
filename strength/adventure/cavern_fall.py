"""Stop at death, stability, or the first conscious action. Never count a wake as an exit."""

from fractions import Fraction
from functools import lru_cache

from . import dens_grid as board
from . import grid_policy as grid
from .field_profiles import require
from .grasp_audit import dice


@lru_cache(maxsize=32)
def survival(fail, success, poison):
    """Exact check for no new danger after the fall. Poison expires by the second save."""
    if fail >= 3:
        return (Fraction(1), Fraction(0), Fraction(0))
    if success >= 3:
        return (Fraction(0), Fraction(1), Fraction(0))
    totals = [Fraction(0)] * 3
    for face in range(1, 21):
        if face == 20 and not poison:
            totals[2] += 1
        else:
            for i, value in enumerate(
                survival(
                    fail + (face < 10) + (face == 1), success + (face >= 10), False
                )
            ):
                totals[i] += value
    return tuple(t / 20 for t in totals)


def review(m, r, fire=False):
    f = r["route"]
    require(
        not f["hp"] and f["outcome"] == "down" and not f["temp"] and not f["focus"],
        "not a fall",
    )
    seed = r["seed"]
    i = f["i"]
    p = board.TRACK[i]
    z = 10 if 18 <= i <= 35 else 5
    grid.consistent(not board.wall(p), "wall on landing")
    wet = board.water(p)
    records = f["watch"]
    last = [next(s for s in reversed(records) if s["k"] == k) for k in (0, 1)]
    sites = [a["trail"]["cells"][-1] if a["trail"] else a["from"] for a in last]
    occupied = any(tuple(p) in board.squares(s, 2) for s in sites)
    poison = [bool(a["hit"] and a["hit"]["fail"]) for a in last]
    charged = [
        not a["hit"] and (a["recharge"] is None or a["recharge"] >= 5) for a in last
    ]
    impact = dice(seed, "bearing/fall", 1, 6) if z == 10 else 0
    fail = int(impact > 0)
    success = 0
    acid = []

    def burn(round_no):
        nonlocal fail
        hits = [dice(seed, f"bearing/{round_no}/acid", n, 10) for n in (1, 2)]
        require(sum(hits) < 73, "unexpected acid damage")
        acid.append(hits)
        fail += 1

    if wet:
        burn(0)
    certain = survival(fail, 0, any(poison)) if not fire and not wet else None
    exposed = [board.visible(m, g, 2, p, 60) for g in sites]
    t = f["at"]
    saves = []
    further = []
    wake = False

    def posts(j, start):
        nonlocal fail
        for k in range(start, 2):
            if fail >= 3:
                return
            poison[k] = False
            prefix = f"bearing/{j}/guard/{k}"
            if not charged[k]:
                charged[k] = dice(seed, prefix + "/recharge", 1, 6) >= 5
            if not (fire and exposed[k] and charged[k]):
                continue
            charged[k] = False
            d = dice(seed, prefix + "/save", 1, 20)
            poison[k] = d + 2 < 15
            damage = sum(dice(seed, prefix + "/damage", u, 6) for u in range(1, 9)) // (
                1 if poison[k] else 2
            )
            require(0 < damage < 73, "different damage at zero")
            fail += 1
            further.append([j, k, d, damage])

    posts(0, records[-1]["k"] + 1)
    # If the start-of-turn acid alone would be fatal, also show the
    # unobserved first save on the other ordering. Never call it a rescue.
    possible = dice(seed, "bearing/1/save", 1, 20) if wet and fail == 2 else None
    may_wake = possible == 20 and not any(poison)
    first = f["join"]["first"]
    for n in range(1, 7):
        if fail >= 3 or success >= 3:
            break
        t = f["at"] + 6 * (int(first) + n - 1)
        if wet:
            burn(n)
            if fail >= 3:
                break
        d = dice(seed, f"bearing/{n}/save", 1, 20)
        saves.append([t, d, any(poison)])
        if d == 20 and not any(poison):
            wake = True
            break
        fail += int(d < 10) + int(d == 1)
        success += int(d >= 10)
        if fail >= 3 or success >= 3:
            break
        posts(n, 0)
    require(wake or fail >= 3 or success >= 3, "unfinished death saves")
    state = "awake" if wake else "dead" if fail >= 3 else "stable"
    return {
        "drop": i,
        "height": z,
        "overlap": int(occupied),
        "impact": impact,
        "acid": "|".join(f"{a}+{b}" for a, b in acid),
        "condition": state,
        "saves": "|".join(f"{a}/{b}/{int(c)}" for a, b, c in saves),
        "attacks": "|".join("/".join(map(str, a)) for a in further),
        "wildLeft": f["wild"],
        "spellStock": sum(f["after"]),
        "paidEscape": 0,
        "saveIfFirst": possible or "",
        "orderOpen": int(may_wake),
        "exactDeath": str(certain[0]) if certain else "",
        "exactStable": str(certain[1]) if certain else "",
        "exactWake": str(certain[2]) if certain else "",
    }
