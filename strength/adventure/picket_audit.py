"""Reconstruct each H2 decision, path and reaction from the enrolled first round."""

from collections import Counter
from functools import cache

from . import approach_postcheck as gate
from . import grid_policy as ruler
from .chain_catalog import require

IDS = gate.I.PEOPLE
WATCH = gate.GUARDS
RANKS = {"watch-a": 7, "watch-b": 7, "watch-chief": 21}
WALK = {(11, 12), (10, 11), (11, 11), (12, 11)}
AREAS = ("entrance", "guards", "kennel")


@cache
def where(point):
    if point in WALK:
        return "walk"
    for k in AREAS:
        if point in gate.cells(k):
            return k
    raise ruler.RangeConflict(f"not on H1–H3 map {point}")


def visible(p, q, light):
    left, right = where(p), where(q)
    if "kennel" in (left, right):
        outer = p if right == "kennel" else q
        return (where(outer) == "kennel" or outer in WALK and outer[1] == 11) and light
    return not ((12, 11) in (p, q) and "guards" in (left, right))


def allowed(p, q):
    if max(abs(p[0] - q[0]), abs(p[1] - q[1])) != 1:
        return False
    if p[0] != q[0] and p[1] != q[1]:
        where((p[0], q[1]))
        where((q[0], p[1]))
    areas = {where(p), where(q)}
    if len(areas) == 1:
        return True
    if "kennel" in areas:
        return {p, q} == {(12, 11), (13, 11)}
    if "guards" in areas:
        return (
            (11, 13) in (p, q) and max(p[1], q[1]) <= 13 and min(p[1], q[1]) >= 12 and min(p[0], q[0]) >= 10
        )
    return True


def trail(mode, e, brush=True):
    check = ruler.consistent
    a = tuple(e["start"])
    n = spent = 0
    for record in e["path"]:
        b = tuple(record["point"])
        check(allowed(a, b), "wall or nonlocal step")
        diag = all(i != j for i, j in zip(a, b, strict=True))
        n += diag
        cost = 10 if mode == "alternating" and diag and n % 2 == 0 else 5
        if brush and b in ((11, 13), (11, 14)):
            cost += 5
        check(record["step"] == cost, "terrain or distance budget")
        spent += cost
        a = b
    check(a == tuple(e["end"]) and 0 < spent == e["paid"] <= e["budget"], "invalid move payment")
    return spent


def geometry(mode, key, x):
    if x is None:
        return
    w = x["contact"]
    q = x["q"]
    s = q["picket"]
    check = ruler.consistent

    def feet(p, t):
        return gate.feet(mode, p, t)

    coords = {v["id"]: tuple(v["point"]) for v in w["party"] + w["guards"]}
    present = set(coords)
    light = "cleric" if q.get("shaded") == "alarm" else None
    dead = set()

    def clear(p):
        return s == "clear" or bool(light and feet(coords[light], p) <= 40)

    def line(id, p):
        return visible(coords[id], p, clear(p))

    check(q["grid"] == mode and len(set(coords.values())) == 6, "mixed ruler")
    for m in w["party"]:
        check(where(tuple(m["point"])) == "entrance", "wrong opening")
    for m in w["guards"]:
        check(where(tuple(m["point"])) == "guards", "wrong lookout")
    for hit in w["shots"]:
        check(hit["range"] == feet(coords[hit["id"]], coords[hit["target"]]), "changed first shot")
    op = w["operation"]
    for event in op["log"]:
        k = event["type"]
        a = event.get("id")
        b = event.get("target")
        if k == "fallen":
            dead.add(a)
        elif k in ("lit", "uncover"):
            light = a
        elif k == "redirect":
            other = event["other"]
            check(
                feet(coords[a], coords[other]) == 5
                and coords[a] == tuple(event["from"])
                and coords[other] == tuple(event["to"]),
                "redirect out of reach",
            )
            coords[a], coords[other] = coords[other], coords[a]
        elif k == "move":
            p = coords[a]
            end = tuple(event["end"])
            why = event["why"]
            check(tuple(event["start"]) == p and a in present and a not in dead, "moved another token")
            trail(mode, event, s != "brush")
            steps = [p] + [tuple(t["point"]) for t in event["path"]]
            if a in IDS:
                check(all(where(t) != "kennel" for t in steps), "unauthorized room entry")
                if why in ("mouth", "steps"):
                    check(
                        all(
                            any(
                                j != a and j in IDS and feet(t, coords[j]) <= (15 if why == "mouth" else 30)
                                for j in coords
                            )
                            for t in steps[1:]
                        ),
                        "beyond companions",
                    )
                if why == "mouth":
                    check((12, 11) not in steps, "overran mouth")
                if why != "withdraw":
                    for j, t in enumerate(steps[:-1]):
                        check(
                            not any(
                                z not in dead and feet(t, coords[z]) <= 5 < feet(steps[j + 1], coords[z])
                                for z in WATCH
                            ),
                            "missed opportunity attack",
                        )
            else:
                if why == "run":
                    check(all(any(line(k, t) for t in steps) for k in event["viewers"]), "unseen flight")
                check(end not in (coords[z] for z in WATCH if z not in dead and z != a), "stacked sentries")
            coords[a] = end
        elif k == "retarget":
            check(
                a == "watch-chief"
                and b in event["options"]
                and feet(coords[a], coords[b]) == 5
                and visible(coords[a], coords[b], True),
                "invalid second target",
            )
        elif k == "attack":
            d = feet(coords[a], coords[b])
            check(
                d == event["reach"]
                and d > 0
                and d <= ({"Scimitar": 5, "Javelin": 120, "Shortbow": 320}[event["weapon"]]),
                "enemy used wrong reach",
            )
        elif k == "counter":
            d = feet(coords[a], coords[b])
            spell = event["weapon"]
            check(
                coords[a] == tuple(event["from"]) and coords[b] == tuple(event["to"]) and line(a, coords[b]),
                "no sight",
            )
            check(
                d == event["d"]
                and 0
                < d
                <= {
                    "Shortbow": 80,
                    "Rapier": 5,
                    "Dagger": 5,
                    "Ray of Frost": 60,
                    "Eldritch Blast": 120,
                    "Sacred Flame": 60,
                    "Magic Missile": 120,
                }[spell],
                "wrong attack range",
            )
            check(
                event["cover"] == (5 if where(coords[b]) == "guards" and coords[a][0] <= 8 else 0),
                "false cover",
            )
        elif k == "release":
            check(
                where(coords[a]) == "kennel"
                and tuple(event["point"]) == coords[a]
                and feet(coords[a], event["anchor"]) == 5
                and tuple(event["anchor"]) == ((16, 10) if s == "deep" else (15, 10)),
                "released remotely",
            )
        elif k in ("aid", "heal"):
            check(
                coords[a] == tuple(event["point"])
                and coords[b] == tuple(event["patient"])
                and feet(coords[a], coords[b]) <= (60 if k == "heal" else 5),
                "remote aid",
            )
        elif k == "assign":
            check(
                feet(coords[a], coords[event["patient"]]) <= (5 if event["task"] == "attend" else 30),
                "outside relief area",
            )
            if event["task"] == "relief":
                check(feet(coords[event["other"]], coords[event["patient"]]) <= 5, "unattended casualty")
    for item in op["end"]["players"] + op["end"]["enemies"]:
        check(coords[item["id"]] == tuple(item["point"]), "unlogged move")


def actor_state(x, prior, side):
    w = x["contact"]
    o = w["operation"]
    q = x["q"]
    driver = q["driver"]
    base = prior["contact"]
    require(
        {k: v for k, v in q.items() if k not in ("picket", "hook")} == prior["q"]
        and not x["rankEligible"]
        and x["look"] == prior["look"]
        and w["party"] == base["party"]
        and w["guards"] == base["guards"],
        "changed initial conditions",
    )
    if q["picket"] != "straight":
        require(
            w["replies"] == base["replies"]
            and w["shots"] == base["shots"]
            and w["initial"]["at"] == prior["now"]
            and w["initial"]["kit"] == base["kits"]
            and w["initial"]["slots"] == [r[3] for r in prior["crew"]],
            "first round changed",
        )
        require(
            all(
                [r["id"], r["hp"], r["dead"], r["stable"]] == base["end"][IDS.index(r["id"])][:4]
                for r in w["initial"]["players"]
            ),
            "discarded injury or recovery",
        )
    people = set(IDS) - {driver}
    actors = base["actors"]
    require(
        set(actors) == people | set(WATCH)
        and len(actors) == 6
        and all(t == actors[k % 6] for k, t in enumerate(w["actors"])),
        "initiative drift",
    )
    require(
        x["crew"][IDS.index(driver)]
        == [driver, *(x["look"]["body"][IDS.index(driver)][i] for i in (0, 1, 3))],
        "driver reused",
    )
    actions = Counter()
    cash = Counter()
    fallen = set()
    started = set()
    sights = set()
    declarations = {}
    counts = Counter()
    foe_hp = dict(RANKS)
    burst = set()
    r1 = 1 if q["picket"] == "straight" else 2
    ammo = Counter()
    for idx_log, e in enumerate(o["log"]):
        a = e.get("id")
        k = e["type"]
        rd = e["round"]
        at = e["at"]
        require(rd >= r1 and at >= w["at"] and (a is None or a in people | set(WATCH)), "false involvement")
        if k in (
            "counter",
            "attack",
            "retarget",
            "heal",
            "aid",
            "decide",
            "disengage",
            "dodge",
            "move",
            "release",
            "lit",
            "uncover",
            "armor",
            "rise",
            "pickup",
            "dash",
            "assign",
        ):
            require(actors[(at - w["at"]) % 6] == a and (at - w["at"]) // 6 + 1 == rd, "out-of-turn action")
        if k in ("counter", "aid", "dodge", "disengage", "release", "lit"):
            actions[a, rd, "main"] += 1
        if k in ("heal", "dash", "armor"):
            actions[a, rd, "bonus"] += 1
        if k in ("pickup", "uncover"):
            actions[a, rd, "interaction"] += 1
        if k in ("move", "rise", "dash"):
            actions[a, rd, k] += 1
        if k == "attack" and e["j"] == 0:
            actions[a, rd, "main"] += 1
        if k == "retarget":
            prev = o["log"][idx_log - 1]
            nxt = next(t for t in o["log"][idx_log + 1 :] if t["type"] not in ("frost", "fallen"))
            require(
                prev["type"] == nxt["type"] == "attack"
                and prev["id"] == nxt["id"] == a == "watch-chief"
                and prev["weapon"] == nxt["weapon"] == "Scimitar"
                and prev["target"] == e["previous"] != e["target"] == nxt["target"]
                and prev["j"] == prev["after"] == 0
                and nxt["j"] == 1
                and prev["at"] == nxt["at"] == at
                and e["target"] in people
                and nxt["edge"] in (-1, 0)
                and len(nxt["pair"]) == 1 - nxt["edge"],
                "invalid multiattack",
            )
        if k == "decide":
            req = e["request"]
            require(
                set(req)
                == {
                    "style",
                    "ready",
                    "wounded",
                    "alliesDown",
                    "hostiles",
                    "threatened",
                    "runner",
                    "trail",
                    "licensed",
                    "round",
                }
                and req["round"] == rd
                and req["style"] == q["picket"]
                and req["runner"] == bool(e["seen"])
                and all((a, t) in sights for t in e["seen"]),
                "unobserved intent",
            )
            if req["trail"] or req["runner"]:
                require(any(i == a for i, _ in sights), "unseen signal")
            declarations[a, rd] = e
            if e["action"] == "secure":
                require(
                    req["ready"] > req["hostiles"]
                    and req["ready"] - req["wounded"] >= 2
                    and not req["alliesDown"],
                    "not an advantage",
                )
        elif k == "move":
            if e["why"] == "run":
                require("watch-chief" in fallen and a not in fallen and e["disengage"], "fled before trigger")
                for who in e["viewers"]:
                    sights.add((who, a))
                started.add(a)
                actions[a, rd, "bonus"] += 1
                if e["dash"]:
                    actions[a, rd, "main"] += 1
                    burst.add((a, rd))
                require(
                    e["budget"] == e["speed"] * (1 + int(e["dash"]))
                    and e["speed"] in (20, 30)
                    and e["dash"] == (e["need"] > e["speed"]),
                    "unpaid dash",
                )
            if e["why"] == "close":
                actions[a, rd, "bonus"] += 1
            if a in people:
                expected = 30 - 15 * actions[a, rd, "rise"] + 30 * actions[a, rd, "dash"]
                require(
                    e["budget"] == expected
                    and (not actions[a, rd, "dash"] or a == "rogue" and q["level"] >= 2),
                    "extra movement",
                )
                if e["why"] in ("mouth", "steps"):
                    view = declarations[a, rd]["request"]
                    require(
                        view["trail"] and not view["alliesDown"] and view["ready"] - view["wounded"] >= 2,
                        "unsafe or speculative chase",
                    )
        elif k == "release":
            require(
                a in started and (a, rd) not in burst and o["stop"] == "first-wolf" and a not in fallen,
                "free release",
            )
        elif k in ("counter", "frost"):
            b = e["target"]
            require(foe_hp[b] > 0, "duplicated takedown")
            if k == "counter":
                require(
                    e["before"] == foe_hp[b] and e["chase"] == ((a, b) in sights),
                    "attack without observation",
                )
                if e["weapon"] in ("Eldritch Blast", "Magic Missile", "Sacred Flame", "Ray of Frost"):
                    cash[at, a, e["weapon"], int(e["weapon"] == "Magic Missile")] += 1
                if e["weapon"] == "Shortbow":
                    ammo[a] += 1
            foe_hp[b] = max(0, foe_hp[b] - (5 if k == "frost" else e["amount"]))
        elif k == "fallen":
            require(not foe_hp[a] and a not in fallen, "imaginary casualty")
            fallen.add(a)
        elif k == "heal":
            cash[at, a, "Healing Word", 1] += 1
        elif k == "lit":
            cash[at, a, "Light", 0] += 1
        elif k == "armor":
            cash[at, a, "Armor of Agathys", 1] += 1
        if k == "attack" and e["shield"]:
            cash[at, "wizard", "Shield", 1] += 1
        counts[k] += 1
    require(all(n == 1 for n in actions.values()), "multiple actions")
    if r1 == 2:
        cash.update(tuple(r) for r in prior["spent"])
    require(Counter(tuple(r) for r in x["spent"]) == cash, "unproved spell debit")
    for idx, (id, hp, dead, slots) in enumerate(x["crew"]):
        require(
            id == IDS[idx]
            and sum(x["look"]["body"][idx][3]) - sum(slots) == sum(v[3] for v in x["spent"] if v[1] == id),
            "different slots",
        )
    if r1 == 2:
        for who, key in (("rogue", "arrows"), ("wizard", "reserve")):
            if w["initial"][key] is not None:
                require(w["initial"][key] - o["end"][key] == ammo[who], "phantom ammunition")
        require(
            w["initial"]["kit"] - o["end"]["kit"]
            == sum(r.get("kit", False) for r in o["log"] if r["type"] == "aid"),
            "phantom medicine",
        )
    require({r["id"]: r["hp"] for r in o["end"]["enemies"]} == foe_hp, "unlogged damage")
    bodies = o["end"]["players"]
    if o["stop"] == "controlled":
        require(
            o["held"] is not None
            and len(fallen) == 3
            and any(m["hp"] > 0 and where(tuple(m["point"])) == "guards" for m in bodies)
            and all(t["hp"] > 0 or t["stable"] or t["dead"] for t in bodies),
            "unearned post",
        )
    if o["stop"] == "back":
        require(
            all(t["dead"] or t["hp"] > 0 and t["point"][0] <= 6 and t["point"][1] >= 16 for t in bodies),
            "free withdrawal",
        )
    if o["stop"] == "down":
        require(all(t["dead"] or t["stable"] for t in bodies), "pending life")
    require(
        counts["release"] == int(o["stop"] == "first-wolf") and len(started) == len(o["runner"]),
        "wrong exposure",
    )
    return counts
