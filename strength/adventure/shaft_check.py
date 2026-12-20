"""Independent witness checks for the contact time, movement and guard response."""

from collections import Counter

from . import crag_audit as prior
from . import grid_policy
from .chain_catalog import require
from .cordon_grants import roll

LIMITS = {**prior.LIMITS, "Ref Shortbow": 80, "Ref Dagger": 5}
FOES = {"Klarg": (24, 14), "Ripper": (23, 14), "guard-a": (24, 15), "guard-b": (25, 13)}
BONUS = {"Klarg": 0, "Ripper": 3, "guard-a": -1, "guard-b": -1}


def gap(mode, p, q):
    x, y = sorted([abs(a - b) for a, b in zip(p, q, strict=True)])
    return 5 * (y + (x // 2 if mode == "alternating" else 0))


def geometry(mode, key, x):
    check = grid_policy.consistent
    points = FOES.copy()
    for _, _, _, who, s, _ in x["steps"]:
        if not s or not s.get("action"):
            continue
        a = s["action"]
        if a == "inner-entry":
            check(s["room"] == "h8" and set(s["active"]) == FOES.keys(), "different roster or room")
            first = s["line"][0]
            points[first] = tuple(s["arrivals"][prior.IDS.index(first)])
            check(points[first] == prior.ARRIVAL, "first position")
        elif a == "inner-move":
            check(
                tuple(s["path"][0]) == points[s["id"]]
                and 0 < prior.walk(mode, "h8", s["path"]) == s["feet"] <= s["budget"],
                "noncontinuous movement",
            )
            points[s["id"]] = tuple(s["path"][-1])
        elif a == "emerge":
            check(
                s["id"] not in points
                and tuple(s["path"][0]) == prior.ARRIVAL
                and s["path"][-1] == s["position"],
                "shaft connection",
            )
            check(
                s["debt"] + prior.walk(mode, "h8", s["path"]) == s["feet"]
                and s["feet"] + s["rise"] <= 2 * s["speed"],
                "unpaid climb",
            )
            points[s["id"]] = tuple(s["position"])
        elif a in LIMITS:
            check(who in points and s["target"] in points, "attacker or defender behind rock")
            check(
                0 < gap(mode, points[who], points[s["target"]]) == s["range"] <= LIMITS[a],
                "reach differs from positions",
            )
            check(all(gap(mode, points[u], prior.ARRIVAL) <= 40 for u in (who, s["target"])), "beyond source")


def check_hearing(q, breach):
    cues = breach["cues"]
    noise = breach["noise"]
    require(
        len(noise) == len({e["kind"] for e in noise})
        and all(breach["start"] <= e["when"] <= breach["contact"] for e in noise),
        "duplicate or late noise",
    )
    mode = q["listen"]
    expect = {
        (n["kind"], n["when"], name)
        for n in noise
        if mode != "masked" and (n["kind"] != "soft" or mode == "ordinary")
        for name in (FOES if mode == "pack" else ("Ripper",))
    }
    require(
        len(cues["traces"]) == len(expect)
        and {(e["kind"], e["when"], e["id"]) for e in cues["traces"]} == expect,
        "opportunity mismatch",
    )
    found = set()
    shared = False
    for e in cues["traces"]:
        name = e["id"]
        bonus = BONUS[name]
        adv = name == "Ripper"
        faces = (
            []
            if mode == "passive"
            else [roll(q["seed"], 20, "shaft-hearing", e["kind"], name, i) for i in range(1 + adv)]
        )
        value = bonus + (max(faces) if faces else 10 + 5 * adv)
        require(
            faces == e["faces"]
            and bonus == e["bonus"]
            and e["value"] == value
            and e["heard"] == (value >= 15),
            "DC 15",
        )
        if value >= 15:
            found.add(name)
            shared |= e["when"] + 6 <= breach["contact"]
    glow = not breach["shade"] and breach["leave"] > breach["when"]
    require(
        cues["lit"] == glow and cues["shared"] == shared and cues["warned"] == q["alert"], "overheard warning"
    )
    if shared or glow or q["alert"]:
        found.update(FOES)
    require(sorted(found) == cues["aware"], "information before contact")


def action_choice(q, v):
    if v["signals"] == v["people"]:
        return "together"
    if q["intent"] == "press":
        return "advance"
    if q["brace"] == "none":
        return "no-stop"
    if q["intent"] == "tandem" and v["signals"] >= 2:
        return "pair"
    if v["lightLeft"] <= 360:
        return "light"
    return "time" if q["brace"] == "grip" and v["elapsed"] >= 60 else "wait"


def arrivals(q, x, b):
    depths = {k: v["depth"] for k, v in b["below"].items()}
    attempts = {k: v["attempt"] for k, v in b["below"].items()}
    due = {k: v["due"] for k, v in b["below"].items() if v["due"] is not None}
    strikes = Counter()
    dash = {}
    pending = []
    for at, _, _, who, v, paid in x["steps"]:
        if not v or not v.get("action"):
            continue
        k = v["action"]
        id = v.get("id")
        if k in ("inner-initiative", "inner-entry", "inner-move", "emerge", *LIMITS):
            require(at >= b["contact"], "upper turn before contact")
        if k == "inner-initiative" and id in FOES:
            require(v["disadvantage"] == (id not in b["cues"]["aware"]), "automatic surprise")
        elif k == "late-climb":
            id = v["who"]
            attempts[id] += 1
            die = roll(q["seed"], 20, "crag-deal", "shaft", "up", id, attempts[id])
            total = die + v["bonus"]
            require(
                attempts[id] == v["attempt"] <= 3
                and v["die"] == die
                and v["result"] == ("advance" if total >= 10 else "slow" if total >= 6 else "fall"),
                "wrong late check",
            )
            if total < 6:
                require(
                    v["damage"] == roll(q["seed"], 6, "crag-deal", "fall", "up", id, attempts[id]), "fall"
                )
            if v["result"] == "slow":
                require(v["due"] == at + 600, "shortcut")
                due[id] = at + 600
        elif k in ("close-gap", "blocked-shaft"):
            if id in due:
                require(at >= due.pop(id), "slow movement too early")
                depths[id] = 5
            require(
                v["spent"] % 10 == 0 and v["spent"] + v["rise"] <= 30 and v["depth"] >= 5,
                "illegal partial move",
            )
            depths[id] -= v["spent"] // 2
            require(depths[id] == v["depth"], "climb advanced out of turn")
        elif k == "Dash":
            require(paid and who == id, "missing payment")
            dash[at, id] = v
        elif k == "emerge":
            if id in due:
                require(at >= due.pop(id), "early reinforcement")
                depths[id] = 5
            require(v["debt"] == 2 * depths.pop(id) and v["stage"] == b["order"].index(id), "wrong depth")
            require(((at, id) in dash) == (v["feet"] + v["rise"] > v["speed"]), "unpaid movement")
        elif k in LIMITS:
            strikes[at, who] += 1
        elif k == "secure-upper":
            pending = v["resuming"]
    require(all(not strikes[k] for k, v in dash.items() if not v["bonus"]), "attacked after main-action Dash")
    if x["reason"] == "delivered":
        joined = {v["id"]: v["time"] for v in x["log"] if v["type"] == "rejoined"}
        require(
            joined.keys() == depths.keys() - {b["head"]} and len(pending) == len(joined), "missing returner"
        )
        require(all(joined[k] >= t for k, t in due.items()), "late member not paid")


def audit(x, old, eligible):
    count = prior.audit(x, old, eligible)
    q = x["q"]
    log = x["log"]
    rows = lambda event: [v for v in log if v["type"] == event]
    if not rows("breach"):
        require(not count and x["reason"] != "delivered", "entry without prior record")
        return
    (b,) = rows("breach")
    (lamp,) = rows("lineup")
    (contact,) = rows("contact")
    (lip,) = rows("expose")
    require(
        count == 1
        and b["time"] == b["contact"] == contact["time"] == lip["time"] == b["leave"] + 6
        and b["start"] == lamp["time"]
        and b["order"] == lamp["order"]
        and lamp["light"] > rows("exchange")[0]["time"],
        "unmatched entry time",
    )
    require(
        b["shade"] == (q["cover"] and b["kind"] == "Light") and (not b["shade"] or bool(rows("shade"))),
        "torch concealed",
    )
    if b["kind"] == "Light":
        require(any(s[1:4] == ["completion", "light", "cleric"] for s in x["steps"]), "no light")
        require(
            b["head"] == "cleric"
            or any(m[2:] == ["pass-light", "priest-fire-steel", "cleric", b["head"]] for m in x["moves"]),
            "missing object",
        )
    else:
        require(any(z["id"] == b["head"] and z["light"] == lamp["light"] for z in rows("ignite")), "no torch")
    n = 0
    for v in log:
        if v["type"] == "rung":
            require(
                v["id"] == b["order"][n]
                and v["depth"] == 5 * (n + 1)
                and v["time"] - v["from"] == v["elapsed"]
                and v["elapsed"] >= (600 if v["slow"] else 6 * ((60 - 2 * v["depth"] + 29) // 30)),
                "shortened approach",
            )
            n += 1
        if v["type"] == "choice":
            require(
                v["elapsed"] == v["time"] - b["when"]
                and v["signals"] == n
                and v["people"] == len(b["order"])
                and v["lightLeft"] == lamp["light"] - v["time"]
                and action_choice(q, v) == v["decision"],
                "clairvoyant choice",
            )
    choices = rows("choice")
    require(
        all(v["decision"] == "wait" for v in choices[:-1])
        and choices[-1]["decision"] == b["reason"] != "wait"
        and choices[-1]["time"] == b["leave"],
        "ignored decision",
    )
    check_hearing(q, b)
    arrivals(q, x, b)


def control(x):
    require(all(actor != "wizard" for t, actor, *rest in x["pays"]), "classless spell")
    opening = x["log"][0]
    remaining = opening["stock"]["reserve"]
    require(0 <= remaining <= 20 and not any(opening["group"][0][3]), "ordinary inventory")
    for t, _, _, who, d, paid in x["steps"]:
        if not d:
            continue
        k = d.get("action", "")
        if k.startswith("Ref "):
            require(
                who == "wizard" and paid and k in ("Ref Dagger", "Ref Shortbow") and not d["sneak"],
                "ordinary attack",
            )
            remaining -= k == "Ref Shortbow"
            require(remaining == d["reserve"] >= 0, "ordinary ammunition")
        require(k != "Shield" and k not in ("Magic Missile", "Ray of Frost"), "ability from removed class")
    require(x["log"][-1]["stock"]["reserve"] == remaining, "ordinary final stock")
