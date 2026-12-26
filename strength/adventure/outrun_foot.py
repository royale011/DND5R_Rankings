"""A ten-foot hang after withdrawal. Both branches end at the guard's next action."""

from . import grid_policy as grid
from . import night_grid as g
from .chain_catalog import require
from .museum_floor import die


def land(key, x0, r, c, *, dash, side):
    seed, n, mode, _ = key
    alt = mode == "alternating"
    t = c["at"]
    used = any(e[0] == t and e[1] in ("heal", "escape") for e in c["events"])
    require(
        c["stop"] == "still-on-line"
        and c["wear"] == [5, 0]
        and c["runner"] == 64
        and c["guard"] == 63
        and not c["grip"],
        "not the measured hang",
    )
    info = {
        "at": t,
        "spent": used,
        "dash": dash,
        "side": side,
        "usedMovement": 0,
        "drop": 0,
        "injury": 0,
        "hp": c["hp"],
        "prone": False,
        "guardCost": 0,
        "grasp": None,
        "roll": None,
        "bonus": 0,
    }
    if dash and used:
        return info | {"status": "unavailable"}
    # A local landing, not another round of pursuit. A 5-foot Speed
    # plus a separate Dash buys a single 5-foot climb. Keep all five
    # levels. Do not restart the chase or turn it into a sixth save.
    left = 5 if dash else 10
    damage = die(seed, n, "outrun/landing", 6) if left == 10 else 0
    require(c["hp"] > damage, "new casualty")
    info.update(
        usedMovement=10 if dash else 0,
        drop=left,
        injury=damage,
        hp=c["hp"] - damage,
        prone=bool(damage),
    )
    x, y, z = g.GROUND
    last = (x, y, z + 1)
    path = g.steps((x, y, z + 3), last)
    if side:
        # Explicit comparison: one empty pavement cell next to the
        # occupied foot of the line. The attendant is on the other side.
        path += ((x, y + 1, z),)
    grid.consistent(
        g.GROUND not in path
        and g.cost(path, alt) == (30 if side else 20)
        and g.lane.span(g.GROUND, path[-1], alt) == 5,
        "overlap or unpaid landing",
    )
    info.update(guardCost=g.cost(path, alt))
    if not side:
        return info | {"status": "on-rope"}
    roll = die(seed, n, f"watch/rope/grab/{(t - r['release']) // 6}")
    # Check for an actual retained die even here.
    active = int(key[-1] == "grasp" and not (x0["spentV13"] or x0["spent"]))
    for e in r["actions"]:
        if e[1] == "give":
            active = 2
        if e[1] == "spend":
            active = 0
    if any(a[1] == "spend" for a in c["events"]):
        active = 0
    gift = (
        die(seed, n, "night/bardic/three" if active == 1 else "trail/street/three", 6)
        if active and roll - 5 < 11
        else 0
    )
    saved = roll - 5 + gift >= 11
    return info | {
        "status": "resisted" if saved else "held",
        "grasp": not saved,
        "roll": roll,
        "bonus": gift,
    }
