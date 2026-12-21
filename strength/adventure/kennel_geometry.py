"""Trace the two maps independently, using individual movement and sight."""

from . import grid_policy as grid
from . import picket_audit as b
from .kennel_audit import DOGS


def geometry(mode, _, x):
    if x is None:
        return
    c = grid.consistent
    w = x["contact"]
    o = w["operation"]
    points = {r["id"]: tuple(r["point"]) for r in w["party"] + w["guards"]} | DOGS
    c(len(set(points.values())) == 9 and x["q"]["grid"] == mode, "invalid deployment")
    litBy = None
    dead = set()
    moving = {}
    stood = set()
    dashes = set()
    loose = set()

    def feet(p, q):
        return b.gate.feet(mode, p, q)

    def distance(a, k):
        return feet(points[a], points[k])

    def lit(t):
        return bool(litBy and feet(points[litBy], t) <= 40)

    def seen(a, k):
        return b.visible(points[a], points[k], lit(points[k]))

    def dog_sees(p, q):
        bright = b.where(q) in ("guards", "entrance") or lit(q)
        return bright and b.visible(p, q, bright)

    for j, e in enumerate(o["log"]):
        for who, stamp in o.get("fatal", {}).items():
            if j >= stamp["index"]:
                c(stamp["at"] <= e["at"] and points[who] == tuple(stamp["point"]), "unverified vacancy")
                dead.add(who)
        typ = e["type"]
        a = e.get("id")
        target = e.get("target")
        turn = e["round"], a
        if typ in ("uncover", "lit"):
            litBy = a
        if typ == "fallen":
            dead.add(a)
        if typ == "dash":
            dashes.add(turn)
        if typ in ("rise", "get-up"):
            stood.add(turn)
        if typ == "redirect":
            t = e["other"]
            c(
                points[a] == tuple(e["from"]) and points[t] == tuple(e["to"]) and distance(a, t) == 5,
                "unreachable swap",
            )
            points[a], points[t] = points[t], points[a]
        if typ in ("move", "wolf-move"):
            c(a not in dead and points[a] == tuple(e["start"]), "wrong origin")
            c((turn not in moving) == (e.get("why") != "after-shot"), "extra movement")
            past, phase = moving.get(turn, (0, 0))
            c(phase == e.get("phase", 0), "diagonal reset")
            if a in b.IDS:
                c(
                    e["budget"] == 30 - (15 if turn in stood else 0) + (30 if turn in dashes else 0) - past,
                    "member exceeded allowance",
                )
            if typ == "wolf-move":
                c(e["locked"] == (a not in loose) and e["budget"] in (30, 40), "wolf movement")
            if e.get("why") == "run":
                normal = e["speed"] * 2 if turn in stood else e["speed"]
                c(
                    e["budget"] == e["speed"] + int(e["dash"]) * normal
                    and e["dash"] == (e["need"] > e["speed"])
                    and normal in (20, 30),
                    "runner budget",
                )
            spent = 0
            p = points[a]
            for entry in e["path"]:
                q = tuple(entry["point"])
                c(b.allowed(p, q), "cut corner")
                diagonal = all(i != j for i, j in zip(p, q, strict=True))
                phase += int(diagonal)
                cost = (
                    5
                    + 5 * int(mode == "alternating" and diagonal and phase % 2 == 0)
                    + 5 * int(q in ((11, 13), (11, 14)))
                )
                c(entry["step"] == cost, "wrong movement")
                if a in b.IDS:
                    c(b.where(q) != "kennel", "forced entry")
                    if e["why"] == "mouth":
                        c(q != (12, 11), "overstepped")
                    if e["why"] in ("mouth", "steps"):
                        c(
                            any(
                                k != a and k in b.IDS and feet(q, loc) <= (15 if e["why"] == "mouth" else 30)
                                for k, loc in points.items()
                            ),
                            "no support",
                        )
                if a in DOGS and a not in loose:
                    c(b.where(q) == "kennel", "chain exceeded")
                spent += cost
                p = q
            c(0 < spent == e["paid"] <= e["budget"] and p == tuple(e["end"]), "wrong endpoint")
            c(not any(z == p and k not in dead and k != a for k, z in points.items()), "occupied destination")
            moving[turn] = (past + spent, phase)
            points[a] = p
        if typ == "free":
            c(points[a] == tuple(e["point"]) and b.where(points[a]) == "kennel", "released elsewhere")
            loose.add(a)
        if typ == "release":
            c(
                b.where(points[a]) == "kennel"
                and tuple(e["point"]) == points[a]
                and tuple(e["anchor"]) == (15, 10)
                and feet(points[a], (15, 10)) == 5,
                "shackle out of reach",
            )
        if typ == "bite":
            c(
                points[a] == tuple(e["from"])
                and points[target] == tuple(e["to"])
                and distance(a, target) == 5
                and b.visible(points[a], points[target], True),
                "bite through wall",
            )
            c(a in loose or b.where(points[target]) == "kennel", "chained dog hit stairs")
            c(
                e["visible"] == dog_sees(points[a], points[target])
                and e["seen"] == (e["goblin"] or seen(target, a)),
                "wrong attack visibility",
            )
            c(
                all(
                    k not in dead
                    and k != a
                    and distance(k, target) <= 5
                    and b.visible(points[k], points[target], True)
                    for k in e["allies"]
                ),
                "false pack tactics",
            )
        if typ == "counter":
            cap = {
                "Magic Missile": 120,
                "Ray of Frost": 60,
                "Eldritch Blast": 120,
                "Sacred Flame": 60,
                "Rapier": 5,
                "Dagger": 5,
                "Shortbow": 80,
            }[e["weapon"]]
            c(
                0 < distance(a, target) == e["d"] <= cap
                and seen(a, target)
                and points[a] == tuple(e["from"])
                and points[target] == tuple(e["to"]),
                "invalid counter",
            )
            c(
                e["cover"] == (5 if b.where(points[target]) == "guards" and points[a][0] <= 8 else 0),
                "false cover",
            )
        if typ == "attack":
            c(
                0
                < distance(a, target)
                == e["reach"]
                <= {"Javelin": 120, "Shortbow": 320, "Scimitar": 5}[e["weapon"]],
                "weapon",
            )
        if typ in ("response", "soothe"):
            c(all(k in loose and k not in dead and seen(a, k) for k in e["view"]), "unseen wolf")
        if typ == "witness":
            c(
                e["witnessed"] == any(k not in dead and dog_sees(points[k], points[a]) for k in DOGS),
                "unwitnessed attack",
            )
        if typ == "chain":
            c(
                all(
                    any(k not in dead | loose and dog_sees(points[k], points[t]) for k in DOGS)
                    for t in e["visible"]
                ),
                "invisible taunt",
            )
        if typ == "warn":
            c(
                all(any(k not in dead and seen(who, k) for k in DOGS) for who in e["witnesses"]),
                "unseen warning",
            )
        if typ == "report":
            c(seen(a, e["subject"]) and e["subject"] in dead, "unseen body")
        if typ == "saw-key":
            c(all(seen(k, a) for k in e["viewers"]), "unseen operator")
        if typ in ("report", "caution"):
            c(
                all(distance(k, a) <= 30 and dog_sees(points[k], points[a]) for k in e["relay"]),
                "impossible signal",
            )
        if typ in ("aid", "heal"):
            c(distance(a, e["target"]) <= (60 if typ == "heal" else 5), "remote aid")
    for row in o["end"]["players"] + o["end"]["enemies"] + o["pack"]["end"]:
        c(points[row["id"]] == tuple(row["point"]), "unlogged relocation")
