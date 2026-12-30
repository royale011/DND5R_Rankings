"""Independent reconstruction of an H8 observation and the cost of turning back."""

import itertools
from fractions import Fraction as F

from . import grid_policy as grid
from . import niche_play as engine
from . import turn_road_review as day
from .chain_catalog import require
from .cordon_grants import roll
from .return_verify import meeting

# Initial posts only. The actual participants are read from the sealed
# matching entry on the same seed, after the H3 dispatch and H6 outcomes.
HOME = {
    "Klarg": ("Bugbear", [24, 14], 10, 6),
    "guard-a": ("Goblin", [24, 15], 9, 6),
    "guard-b": ("Goblin", [25, 13], 9, 6),
    "Ripper": ("Wolf", [23, 14], 13, 4),
    "courier": ("Goblin", [26, 13], 9, 6),
}
LOOK = {"warm": 10, "embers": 5, "blind": 0}
MOUTH = (19, 11)
FIRE = (23, 13)


def length(mode, p, q):
    grid.consistent(mode in grid.MODES, "unknown grid")
    a, b = sorted(abs(v - w) for v, w in zip(p, q, strict=True))
    return (b + (a // 2 if mode == "alternating" else 0)) * 5


def sight(floor, p, q):
    # Sample the open intervals between exact crossings of tile boundaries.
    # A closed corner alone is not a passage.
    split = {F(0), F(1)}
    delta = [b - a for a, b in zip(p, q, strict=True)]
    for d in delta:
        for k in range(abs(d)):
            split.add(F(2 * k + 1, 2 * abs(d)))
    times = sorted(split)
    before = p
    for lo, hi in itertools.pairwise(times):
        cell = tuple(
            int(a + d * (lo + hi) / 2 + F(1, 2)) for a, d in zip(p, delta, strict=True)
        )
        if cell not in floor or not (
            {(before[0], cell[1]), (cell[0], before[1])} & floor
        ):
            return False
        before = cell
    return before == tuple(q)


def entry(x):
    z = [
        (time, d)
        for time, d in x["roomLog"]
        if d["action"] == "inner-entry" and d["room"] == "h8"
    ]
    require(len(z) <= 1, "second admission")
    return z[0] if z else (None, None)


def decide(view, policy):
    crew = view["members"]
    fit = sum(t["fit"] for t in crew)
    weak = fit < 3 or not any(t["aid"] for t in crew)
    info = view["seen"]
    danger = (
        view["growl"] or any(j["waiting"] for j in info) or len(info) >= max(2, fit)
    )
    return {
        "condition": weak,
        "regular": bool(weak and danger),
        "careful": bool(weak or danger),
        "press": False,
    }[policy]


def geometry(floor, mode, study, *, wolf=False):
    for g in study["checks"]:
        pos = (20, 11) if wolf and g["id"] == "Ripper" else tuple(HOME[g["id"]][1])
        grid.consistent(
            tuple(g["at"]) == pos and pos in floor and MOUTH in floor and FIRE in floor,
            "guard outside map",
        )
        grid.consistent(
            g["distance"] == length(mode, MOUTH, pos)
            and g["radius"] == length(mode, FIRE, pos),
            "inconsistent reach",
        )
        grid.consistent(
            g["line"] == sight(floor, MOUTH, pos)
            and g["dim"]
            == (
                0 < study["glow"]
                and g["radius"] <= study["glow"]
                and sight(floor, FIRE, pos)
            ),
            "inconsistent visibility",
        )


def senses(old, r, side):
    info = r["study"]
    mode = info["mode"]
    head = info["head"]
    q = old["q"]
    seed = q["seed"]
    peek = mode in LOOK
    _, src = entry(old)
    anchor = engine.anchor(old)
    require(
        src
        and anchor
        and src["line"] == r["order"]
        and src["warned"] == info["warning"]
        and r["order"][0] == head,
        "foreign position",
    )
    require(
        info["glow"] == LOOK.get(mode, 0)
        and info["cues"]["traces"] == anchor["cues"]["traces"]
        and not info["cues"]["lit"],
        "new sound or light",
    )
    for cue in info["cues"]["traces"]:
        dice = [
            roll(seed, 20, "shaft-hearing", cue["kind"], "Ripper", j) for j in range(2)
        ]
        require(
            cue["id"] == "Ripper"
            and cue["kind"] in ("fall", "scrape")
            and cue["faces"] == dice
            and cue["heard"] == (max(dice) + 3 >= 15)
            and {"kind": cue["kind"], "when": cue["when"]} in anchor["noise"],
            "invented noise",
        )
    ears = info["cues"]
    heard = [t for t in ears["traces"] if t["heard"]]
    when = r["edge"]["from"] if r["edge"] else r["end"]
    shared = any(when - t["when"] >= 6 for t in heard)
    require(
        ears["shared"] == shared
        and ears["warned"] == anchor["cues"]["warned"]
        and set(ears["aware"])
        == (
            {"Klarg", "Ripper", "guard-a", "guard-b"}
            if shared or ears["warned"]
            else {"Ripper"}
            if heard
            else set()
        ),
        "unpaid warning",
    )
    # The two reference sheets have scale mail. Priests wear a chain
    # shirt or breastplate. Neither imposes this disadvantage.
    special = side == "ref" and head == "wizard"
    pp, stealth = (
        (2, 2)
        if special
        else {"wizard": (3, 4), "cleric": (5, 2), "warlock": (3, 2), "rogue": (3, 7)}[
            head
        ]
    )
    require(
        (info["perception"], info["stealth"], info["mail"]) == (pp, stealth, special),
        "different scout",
    )

    def die(*keys):
        return roll(seed, 20, "upper-niche", *keys)

    faces = [die("hide", head, j) for j in range(1 + int(special))] if peek else []
    hide = min(faces) + stealth if peek else None
    visual = [die("see", head, i) for i in range(2)] if peek else []
    sound = mode not in ("direct", "show")
    listening = die("listen", head) if sound else None
    vocal = bool(sound and mode != "silent" and "Ripper" in src["active"] and heard)
    require(
        (faces, hide, listening, vocal, visual)
        == (
            info["rawHide"],
            info["hide"],
            info["listen"],
            info["vocal"],
            info["sightDice"],
        ),
        "unearned check",
    )
    seen = []
    found = []
    require(
        len(src["active"]) == r["above"] == len(info["checks"])
        and set(src["active"]) == {v["id"] for v in info["checks"]},
        "missing guard",
    )
    for g in info["checks"]:
        enemy = g["id"]
        species, _, passive, modifier = HOME[enemy]
        night = species != "Wolf" and g["distance"] <= 60
        aware = enemy in ears["aware"]
        canSee = bool(g["line"] and night)
        eyes = (
            [die("search", enemy, j) for j in range(2)]
            if aware and canSee and peek
            else []
        )
        notice = max([passive - 5] + ([min(eyes) + passive - 10] if eyes else []))
        detected = bool(
            g["line"]
            and mode == "show"
            or peek
            and canSee
            and hide < max(15, notice + 1)
        )
        mask = die("ambush", enemy) + modifier if src["warned"] else None
        target = bool(
            g["line"] and g["dim"] and (mask is None or min(visual) + pp >= mask)
        )
        require(
            (species, aware, eyes, notice, mask, detected, target)
            == (
                g["kind"],
                g["watching"],
                g["dice"],
                g["notice"],
                g["mask"],
                g["spotted"],
                g["detail"],
            ),
            "false sighting",
        )
        if detected:
            found.append(enemy)
        if target:
            seen.append({"kind": species, "at": g["at"], "waiting": src["warned"]})
    members = info["view"]["members"]
    require([t["id"] for t in members] == r["order"], "false signal")
    for member in members:
        idx = day.SEATS.index(member["id"])
        a = r["body"][idx]
        limit = (8 if idx == 0 else 10) if q["level"] == 1 else (14 if idx == 0 else 17)
        require(
            set(member) == {"id", "fit", "aid"}
            and a[0] > 0
            and not a[1]
            and (member["fit"], member["aid"])
            == (2 * a[0] > limit, bool(idx == 1 and a[3][0])),
            "invented aid",
        )
    view = {
        "members": members,
        "growl": bool(vocal and listening + pp >= 15),
        "seen": [] if found else seen,
    }
    require(
        view == info["view"]
        and info["found"] == found
        and info["withdraw"] == decide(view, info["policy"]),
        "impossible report",
    )
    action = "contact" if found else "back" if info["withdraw"] else "enter"
    require(info["route"] == action, "ignored contact")
    return info


def retreat(x, r):
    v = x["retreat"]
    require(
        v
        and v["at"] == r["end"]
        and v["before"] == r["body"]
        and v["reason"] == "rim-withdraw"
        and not engine.anchor(x)
        and not entry(x)[1]
        and not x["delivered"],
        "teleported out",
    )
    stack = list(reversed(list(zip(r["order"], r["heights"], strict=True))))
    require([tuple(z) for z in v["fallingOrder"]] == stack, "illegal descent")
    logs = [s for s in x["trace"] if s["type"] == "shaft" and s["direction"] == "down"]
    require(len(logs) == len(v["down"]) <= len(stack), "skipped check")
    clock = r["end"]
    for (who, depth), m, t in zip(stack, v["down"], logs, strict=False):
        face = roll(x["q"]["seed"], 20, "crag-deal", "shaft", "down", who, 1)
        n = face + t["bonus"]
        verdict = "advance" if n >= 10 else "slow" if n >= 6 else "fall"
        fee = (
            600
            if verdict == "slow"
            else (6 if verdict == "fall" else 6 * ((2 * (30 - depth) + 29) // 30))
        )
        require(
            m["id"] == t["who"] == who
            and t["attempt"] == 1
            and m["depth"] == depth
            and t["die"] == face
            and t["result"] == m["result"] == verdict
            and m["cost"] == m["at"] - m["before"] == fee
            and m["before"] >= clock,
            "unpaid descent",
        )
        if verdict == "fall":
            require(
                t["damage"]
                == roll(x["q"]["seed"], 6, "crag-deal", "fall", "down", who, 1),
                "wrong damage",
            )
        clock = m["at"]
    require(
        clock <= x["cut"]
        and (x["parley"] != "returned-without-hostage" or len(logs) == len(stack)),
        "incomplete retreat",
    )


def inspect(a, x, key, side):
    mode, policy = key.split("-")
    old = engine.anchor(a)
    require(
        old
        and meeting(x) == meeting(a)
        and x["q"] == a["q"] | {"rim": {"mode": mode, "policy": policy}}
        and all(
            a[k] == x[k]
            for k in (
                "road",
                "h6",
                "h6last",
                "contact",
                "survey",
                "west",
                "obstacles",
                "look",
            )
        ),
        "history changed",
    )
    items = [m for m in x["trace"] if m["type"] == "rim-decision"]
    if not items:
        require(
            not old["shade"] and all(a[k] == x[k] for k in a if k != "q"),
            "unreported route",
        )
        return None
    require(
        len(items) == 1 and old["shade"] and old["reason"] == "together",
        "unsheltered approach",
    )
    r = items[0]
    log = x["trace"]
    paid = [t for t in log if t["type"] in ("rim-hide", "rim-listen", "rim-peek")]
    start = log.index(r) - len(paid)
    require(
        a["trace"][:start] == log[:start]
        and a["trace"][start]["type"] == "expose"
        and r["from"] == old["leave"]
        and r["end"] == r["time"]
        and r["lamp"] >= r["from"] + 336,
        "different opening",
    )
    steps = (
        ["rim-hide", "rim-listen", "rim-peek"]
        if mode in LOOK
        else {
            "listen": ["rim-listen"],
            "silent": ["rim-listen"],
            "direct": [],
            "show": ["rim-peek"],
        }[mode]
    )
    require(
        log[start : log.index(r)] == paid and len(paid) == len(steps), "unpaid action"
    )
    at = r["from"]
    for action, m in zip(steps, paid, strict=True):
        require(
            m
            == {
                "type": action,
                "start": at,
                "time": at + 6,
                "id": old["head"],
                "feet": 10 if action == "rim-peek" else 0,
            },
            "unpaid staging",
        )
        at += 6
    heights = [old["below"][k]["depth"] for k in old["order"]]
    if "rim-peek" not in steps:
        heights[0] = 5
    require(
        heights == r["heights"]
        and at == r["end"]
        and r["edge"]
        == ({"from": at - 6, "to": at, "feet": 10} if heights[0] == 0 else None),
        "free ascent",
    )
    require(
        r["body"]
        == next(
            t["group"]
            for t in a["trace"]
            if t["type"] == "contact" and t["room"] == "h8"
        ),
        "wound changed",
    )
    info = senses(a, r, side)
    require(
        (mode, policy) == (info["mode"], info["policy"]), "different terminal policy"
    )
    if info["route"] == "back":
        retreat(x, r)
    else:
        contact = engine.anchor(x)
        t, begin = entry(x)
        require(
            not x["retreat"]
            and begin
            and contact["time"] == t == at + (6 if heights[0] else 0)
            and contact["head"] == old["head"]
            and begin["warned"] == info["warning"]
            and contact["below"] == old["below"]
            and begin["line"] == r["order"]
            and begin["watch"] == contact["cues"]["aware"]
            and set(info["found"]) <= set(begin["watch"])
            and set(begin["active"]) == set(entry(a)[1]["active"]),
            "unreal contact",
        )
        require(contact["cues"]["traces"] == old["cues"]["traces"], "rerolled alarm")
    require(
        [v for v in a["receipts"] if v["at"] <= r["from"]]
        == [v for v in x["receipts"] if v["at"] <= r["from"]],
        "changed earlier cargo",
    )
    require(
        [t["at"] for t in x["receipts"] if t["id"] == "hand-over"]
        == ([x["cargo"]] if x["cargo"] else []),
        "unsigned cargo",
    )
    day.timeline.episodes(x)
    return r
