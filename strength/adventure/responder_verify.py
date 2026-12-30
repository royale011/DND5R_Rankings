"""Independent arrival, alarm, custody and delivery checks for the H3 contrast."""

from collections import Counter

from . import approach_postcheck as gate
from . import grid_policy as grid
from . import kennel_audit as post
from .chain_catalog import read, require
from .cordon_grants import roll
from .validation import digest

DENS = tuple(f"den-goblin-{j}" for j in range(1, 6))
EAST = ("pool-b", "pool-a", "courier")
TOP = ("guard-a", "guard-b")
PATROL = tuple(f"patrol-{j}" for j in range(1, 5))
SOURCE = {
    **dict.fromkeys(DENS, "h6"),
    **dict.fromkeys(EAST, "h7"),
    **dict.fromkeys(TOP, "h8"),
    **dict.fromkeys(PATROL, "patrol"),
}
IDS = post.base.IDS
ORIGINS = {
    **{k: (5 - i, 5) for i, k in enumerate(DENS)},
    "pool-b": (22, 4),
    "pool-a": (24, 7),
    "courier": (23, 6),
    "guard-a": (24, 15),
    "guard-b": (25, 13),
    **dict(zip(PATROL, [(13, 5), (14, 4), (15, 3), (16, 3)], strict=True)),
}
LAND = {(11, 8), (12, 8), (11, 9), (12, 9)}
PLAN = ("pool-b", "guard-a", DENS[0], "pool-a", *DENS[1:], "courier")
PRIORITY = {
    "call": PLAN,
    "reserve": ("pool-b", "pool-a", "guard-a", "courier"),
    "delay": PLAN,
    "listen": PLAN,
    "barracks": (*DENS, *EAST, "guard-a"),
    "pools": (*EAST, *DENS[:1], "guard-a", *DENS[1:]),
    "avoid": (*EAST, "guard-a"),
}


def pins():
    sources = post.sources()
    extra = {
        "snake": ("bestiary/bestiary-mm.json", "/monster/174"),
        "goblin": ("bestiary/bestiary-mm.json", "/monster/196"),
        "dash": ("actions.json", "/action/6"),
        "disengage": ("actions.json", "/action/9"),
        "features": gate.SOURCES["features"],
    }
    for k, (f, t) in extra.items():
        sources[k] = {"ref": "5etools-src/data/" + f + "#" + t, "sha256": digest(read(f, t))}
    snake = read(*extra["snake"])
    g = read(*extra["goblin"])
    require(
        snake["name"] == "Giant Poisonous Snake"
        and snake["hp"]["average"] == 11
        and g["speed"]["walk"] == 30
        and (g["dex"], g["str"], g["wis"], g["con"]) == (14, 8, 8, 10)
        and g["hp"]["average"] == 7,
        "different responders",
    )
    for k, x in ORIGINS.items():
        if k not in PATROL:
            require(
                x in gate.cells({"h6": "hostage", "h7": "pools", "h8": "chief"}[SOURCE[k]]),
                "starting tile changed",
            )
    return sources


def route(mode, m):
    c = grid.consistent
    if m.get("reason") == "listen":
        c(not m["path"], "movement during listening")
        return
    x, y = m["start"]
    phase = feet = 0
    for entry in m["path"]:
        u, v = entry["to"]
        if (x, y, u, v) == (19, 11, 17, 11):
            cost = 60
            c(entry["kind"] == "shaft" and m["id"] in TOP, "wrong chimney")
            if m["condition"] == "climbing":
                u, v = x, y
        else:
            c(max(abs(u - x), abs(v - y)) == 1, "nonlocal step")
            diagonal = x != u and y != v
            phase += diagonal
            rubble = (u, v) in ((7, 5), (10, 6))
            cost = 5 + 5 * rubble + 5 * int(mode == "alternating" and diagonal and phase % 2 == 0)
            c(entry["kind"] == ("rubble" if rubble else "walk"), "terrain")
        c(entry["phase"] == phase and entry["feet"] == cost, "diagonal phase or cost")
        feet += cost
        x, y = u, v
    feet += m.get("stand", 0)
    c([x, y] == m["end"] and feet == m["spent"] <= 60 and m["dash"] == (feet > 30), "movement budget")


def route_health(seed, m):
    if m.get("reason"):
        return

    def die(n, tag, j=0):
        return roll(seed, n, "post-entry", "relay", tag, m["id"], j)

    spent = 0
    if "shaft" in m:
        total = die(20, "shaft") - 1
        require(
            total == m["shaft"]["total"] == m["shaft"]["roll"] - 1
            and (6 <= total < 10) == (m["condition"] == "climbing"),
            "shaft test",
        )
        if total <= 5:
            require(die(6, "fall") == m["fall"] and m["prone"], "fall")
            spent += m["fall"]
        elif total < 10:
            require(m["shaft"]["until"] == m["at"] + 600, "slow descent")
    if "serpent" in m:
        bite = m["serpent"]
        faces = [die(20, "snake", i) for i in (0, 1)]
        require(faces == bite["faces"] and bite["hit"] == (max(faces) >= 9), "snake attack")
        if bite["hit"]:
            venom = sum(die(6, "venom", i) for i in range(3))
            cut = die(4, "fang") + 4 + (die(4, "fang", 1) if max(faces) == 20 else 0)
            save = die(20, "venom-save")
            damage = cut + (venom // 2 if save >= 11 else venom)
            require(
                damage == m["bite"] and (save, cut, venom) == (bite["save"], bite["cut"], bite["poison"]),
                "venom",
            )
            spent += damage
    if "balance" in m:
        require(m["balance"] == die(20, "ledge") and ("rocks" in m) == (m["balance"] + 2 < 10), "ledge")
    if "rocks" in m:
        d = die(6, "stone") + die(6, "stone", 1)
        require(
            d == m["rocks"]
            and die(20, "debris-save") == m["save"]
            and die(20, "snake-save") == m["snakeSave"],
            "rock",
        )
        spent += d if m["save"] + 2 < 10 else d // 2
    require(
        m["after"] == max(0, m["hp"] - spent) and (m["condition"] == "dead") == (not m["after"]), "damage"
    )


def op(x):
    return x["contact"]["operation"]


def wave(x):
    return op(x)["relief"]


def address(x):
    q = x["q"]
    return q["level"], q["seed"], q["grid"]


def regular(w):
    last = w["join"]["rd"] - int(w["clock"][0][1] > w["join"]["order"])
    return [m for m in w["movement"] if m["id"] not in PATROL and m["rd"] <= last]


def verify_pair(local, fill):
    a, b = wave(local), wave(fill)
    require(
        address(local) == address(fill)
        and a["join"]["players"] == b["join"]["players"]
        and a["join"]["wolves"] == b["join"]["wolves"]
        and a["heard"] == b["heard"]
        and a["asked"] == b["asked"]
        and regular(a) == regular(b)
        and a["clock"][:14] == b["clock"][:14]
        and [p for p in a["plan"] if p["source"] != "patrol"]
        == [p for p in b["plan"] if p["source"] != "patrol"],
        "replacement changed the original call",
    )
    if not any(t["source"] == "patrol" for t in b["arrivals"]):
        require(
            all(local[k] == fill[k] for k in local if k not in ("q", "contact"))
            and {**wave(local), "patrol": "fill"} == wave(fill)
            and op(local)["log"] == op(fill)["log"],
            "spurious policy effect",
        )


def review_prior(x, earlier):
    o = op(x)
    w = wave(x)
    initial = op(earlier)
    old = initial["pack"]
    e = o["pack"]
    j = w["join"]
    prefix = initial["log"][:-1]
    arrival = old["arrival"]
    if "d4" in x["q"]:
        require(
            prefix[-1]["type"] == "investigate" and prefix[-1]["count"] == arrival["count"] == w["rolled"],
            "different die",
        )
        arrival = dict(arrival, count=x["q"]["d4"])
        prefix = [*prefix[:-1], dict(prefix[-1], count=arrival["count"])]
    require(
        earlier["look"] == x["look"]
        and x["start"] == earlier["start"]
        and x["contact"]["party"] == earlier["contact"]["party"]
        and x["contact"]["guards"] == earlier["contact"]["guards"]
        and old["alarm"] == e["alarm"]
        and arrival == e["arrival"]
        and e["turns"][: len(old["turns"])] == old["turns"]
        and o["log"][: j["logSize"]] == prefix
        and j["players"] == initial["end"]
        and j["wolves"] == old["end"]
        and j["at"] == old["alarm"]["at"] + 12
        and j["rd"] == old["alarm"]["rd"] + 2
        and j["order"] == old["alarm"]["order"],
        "player or enemy learned the new policy before contact",
    )


def verify_wave(x, earlier):
    review_prior(x, earlier)
    q = x["q"]
    w = wave(x)
    seed = q["seed"]
    a = op(x)["pack"]["alarm"]
    j = w["join"]
    original = roll(seed, 4, "post-entry", "H3", "investigators")
    require(
        w["asked"] in (1, 2, 3, 4)
        and w["asked"] == q.get("d4", original)
        and w.get("rolled", w["asked"]) == original
        and ("d4" not in q or original != w["asked"])
        and w["init"] == roll(seed, 20, "post-entry", "relay", "initiative")
        and w["epoch"] == 2,
        "signal",
    )
    for id, v in w["heard"].items():
        require(
            v["roll"] == roll(seed, 20, "post-entry", "relay", "hear", id) and v["pass"] == (v["roll"] >= 16),
            "hearing",
        )
    awake = {SOURCE[id] for id, v in w["heard"].items() if v["pass"]}
    order = [id for id in PRIORITY[q["relay"]] if q["relay"] != "listen" or SOURCE[id] in awake][: w["asked"]]
    require(
        [v["id"] for v in w["plan"] if v["source"] != "patrol"] == order,
        "editor picked a successful responder",
    )
    information = {v["id"]: v for v in w["plan"]}
    require(
        len(information) == len(w["plan"])
        and all(
            SOURCE[id] == v["source"] and tuple(v["path"][0]) == ORIGINS[id] for id, v in information.items()
        ),
        "anonymous agent",
    )
    stamps = {(rd, id): t for rd, idx, id, t in w["clock"]}
    require(len(stamps) == len(w["clock"]), "duplicate turn")
    starts = Counter()
    hp = dict.fromkeys(information, 7)
    end = {}
    acts = set()
    for m in w["movement"]:
        id = m["id"]
        rd = m["rd"]
        require(
            (rd, id) not in acts
            and stamps.get((rd, id)) == m["at"]
            and m["at"] >= a["at"]
            and id in information,
            "early trigger",
        )
        acts.add((rd, id))
        route_health(seed, m)
        if "reason" in m:
            require(q["relay"] == "delay" and m["reason"] == "listen" and id not in PATROL, "invented pause")
            continue
        require(m["start"] == end.get(id, list(ORIGINS[id])) and m["hp"] == hp[id] > 0, "reset hp or route")
        starts[id] += 1
        end[id] = m["end"]
        hp[id] = m["after"]
    inTime = [v for v in w["arrivals"] if not v.get("late")]
    require(
        len(inTime) == len({v["id"] for v in inTime}) <= w["asked"]
        and (q["replacement"] != "fill" or len(inTime) == w["asked"])
        and (q["replacement"] != "local" or all(t["id"] not in PATROL for t in w["plan"])),
        "roster deficit",
    )
    group = {u[0]: u for u in j["roster"]}
    require(
        set(group) == set(SOURCE)
        and {v["id"] for v in inTime}
        == {k for k, (_, zone, points, p) in group.items() if zone == "threshold" and points > 0},
        "duplicate occupancy",
    )
    for v in w["arrivals"]:
        id = v["id"]
        require(
            v["source"] == SOURCE[id]
            and v["point"] == end[id]
            and v["hp"] == hp[id] > 0
            and (tuple(v["point"]) in LAND or v["point"] == [17, 11] and id in TOP),
            "no arrival",
        )
    custody = SOURCE.copy()
    for at, id, src, dest, _ in x["move"]:
        require(at >= a["at"] and src == custody[id] and src != dest, "two places at once")
        custody[id] = dest
    require(custody == {id: zone for id, zone, _, _pos in w["end"]}, "lost resident")
    if x["h6"]:
        den = [t for t in DENS if custody[t] == "h6"] + ["Errk", "Yeemik"]
        require(
            x["opponents"] == den
            and next(t[1]["initial"] for t in x["stages"] if t[1]["room"] == "h6") == den,
            "H6 duplicated a transferred guard",
        )
    if x.get("west"):
        expected = {name for name, zone, hp, _ in w["end"] if zone == "h7" and hp}
        require(expected == set(x["west"]["crew"]), "absent pool guard")
    report = w.get("reporter")
    if report and report.get("to"):
        require(
            report["at"] < report["delivered"]
            and report["to"] != report["id"]
            and custody[report["id"]] == "h7"
            and custody[report["to"]] == "h7",
            "unreceived warning",
        )
        if "water" in report:
            require(
                report["weaken"]["rd"] == report["notice"] + 1
                and report["water"]["rd"] == report["notice"] + 2
                and report["water"]["at"] == report["delivered"] + 12,
                "instant flood",
            )
    for r in w["seen"]:
        require(r["at"] >= j["at"] and r["saw"] and q["driver"] not in r["saw"], "remote observer")


def outcomes(x):
    q = x["q"]
    o = op(x)
    e = x["exit"]
    require(
        not x["rankEligible"]
        and e["driver"] == q["driver"]
        and q["driver"] not in x["look"]["crew"]
        and e["at"] >= x["contact"]["at"]
        and x["cut"] >= e["at"],
        "wrong seat",
    )
    cargo, escort = x["objectives"]
    require(
        cargo[:2] == ["cargo", [75, 1]]
        and escort[:2] == ["guide", [25, 1]]
        and bool(x["cargo"]) == (cargo[2] is True)
        and x["delivered"]
        == (escort[2] is True)
        == (x["guide"]["at"] == "village" and not x["guide"]["dead"]),
        "task check",
    )
    if x["cargo"]:
        accepted = [t for t in x["receipts"] if t["id"] == "hand-over"]
        require(
            len(accepted) == 1
            and accepted[0]["at"] == x["cargo"] < 172801
            and accepted[0]["who"] == q["driver"],
            "unpaid freight",
        )
    if x["meeting"]:
        m = x["meeting"]
        require(
            e["stop"] in ("controlled", "tend")
            and m["member"] == q["driver"]
            and x["cargo"] <= m["start"]
            and m["at"] == m["start"] + 14400
            and any(r[0] == "junction" and r[2] - r[1] >= 28800 and r[1] >= e["at"] for r in x["rest"]),
            "unearned return",
        )
        require(
            m["stock"] == e["stock"]
            or m["stock"]["kit"] <= e["stock"]["kit"]
            and all(v <= e["stock"][k] for k, v in m["stock"].items()),
            "free resupply",
        )
    if x["delivered"]:
        require(
            x["h6"]
            and x["guide"]["rescuedAt"] >= x["h6"] > x["meeting"]["at"]
            and x["legs"][-1]["to"] == "village"
            and "guide" in x["legs"][-1]["roster"]
            and x["legs"][-1]["at"] <= 72 * 3600,
            "no physical return",
        )
    if x.get("west"):
        w = x["west"]
        require(
            w["at"] >= x["meeting"]["at"] + 6000
            and (not x["h6"] or (w["done"] and len(set(w["passed"])) == 4 and w["done"] <= x["h6"])),
            "west passage",
        )
        if w["receipt"]:
            require(w["receipt"]["to"] in w["crew"] and not w["earlier"], "vacant water post")
            if "surge" in w:
                require(w["weaken"] > w["receipt"]["at"] and w["surge"] > w["weaken"], "unpaid support")
        require(all(r["legs"] <= r["speed"] for r in w["log"] if r["kind"] == "cross"), "unpaid crossing")
    require(o["stop"] == e["stop"], "lost checkpoint")
