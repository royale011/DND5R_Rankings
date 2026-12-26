"""Check evidence, clocks, geometry and the custody of real party members."""

from math import ceil

from . import fork_audit as day
from . import grid_policy as grid
from . import picket_audit as land
from . import responder_physical as space
from . import responder_verify as v
from .chain_catalog import read, require
from .validation import digest


def pins():
    sources = {}
    for name, k, idx, text in (
        ("watch", "pabtso", "1/7/4/3/2", "open fire"),
        ("wolves", "pabtso", "1/7/4/4/2", "investigate in 2 rounds"),
        ("bridge", "pabtso", "1/7/4/5/5", "inform their companions"),
        ("waterfall", "pabtso", "1/7/4/8/2", "warn Klarg"),
        ("warning", "pabtso", "1/7/4/9/7/0", "If Klarg was warned"),
        ("villa", "bgdia", "1/10/4/1", "every six hours"),
        ("vault", "kftgv", "8/7/2/5/0", "every four hours"),
        ("observed", "dsotdq", "4/10/1/5/2", "spends eight hours observing"),
        ("castellan", "skt", "9/7/8/1", "castellan decides"),
        ("return", "tftyp-tfof", "1/7/5/3/1/0", "if they try this approach again"),
    ):
        path = f"adventure/adventure-{k}.json"
        pointer = "/adventureData/0/data/" + idx.replace("/", "/entries/")
        require(text in read(path, pointer), "new source " + name)
        sources[name] = (path, pointer)
    for name, doc, key, i in (
        ("Grappled", "conditionsdiseases", "condition", 11),
        ("Unconscious", "conditionsdiseases", "condition", 29),
        ("Grappling", "variantrules", "variantrule", 117),
        ("Unarmed Strike", "variantrules", "variantrule", 225),
        ("Dash", "actions", "action", 6),
        ("Disengage", "actions", "action", 9),
    ):
        p = doc + ".json", f"/{key}/{i}"
        require(read(*p)["name"] == name and read(*p)["source"] == "XPHB", "changed cost")
        sources[name] = p
    sources["chase"] = ("book/book-xdmg.json", "/bookData/0/data/2/entries/3")
    require(read(*sources["chase"])["name"] == "Chases", "wrong chase")
    return {k: [a, p, digest(read(a, p))] for k, (a, p) in sources.items()}


def carry(x, y):
    task = y.get("retiring")
    if not task or not task.get("at"):
        return
    require(
        x["contact"] == y["contact"] and x["exit"] == y["exit"] and task["ordered"] >= x["exit"]["at"],
        "changed before evacuation",
    )
    positions = {t["id"]: t for t in v.op(y)["end"]["players"]}
    helpers = {t["id"]: t for t in task["crew"]}
    require(helpers.keys() == positions.keys(), "invented worker")
    patients = {t for t in positions if positions[t]["stable"]}
    relaying = "moves" in task
    require(
        {e["target"] for e in task["pairs"]} == patients and len(task["pairs"]) == len(patients),
        "missing patient",
    )
    people = set(positions)
    if relaying:
        require(
            set(task["watch"]) == {"bearer1", "bearer2"} and len(people) == len(patients) + 1,
            "understaffed relay",
        )
        people.update(task["watch"])
        require(
            people <= set(next(t["roster"] for t in y["legs"] if t["to"] == "threshold")), "remote porter"
        )
        arrived = set()
        for j, m in enumerate(task["moves"]):
            who = m["by"]
            require(
                m["start"] >= task["ordered"]
                and m["start"] + m["sec"] == m["at"] <= task["at"]
                and who not in patients,
                "moving",
            )
            if j % 2:
                require(who in arrived and m["sec"] == 6 * ceil(120 / helpers[who]["speed"]), "return")
                arrived.remove(who)
            else:
                require(
                    not set(m["people"]) & arrived
                    and m["patient"] in patients
                    and m["patient"] in m["people"]
                    and m["sec"] == 6 * ceil(240 / helpers[who]["speed"]),
                    "forward",
                )
                arrived.update(m["people"])
            if j + 1 < len(task["moves"]):
                require(
                    task["watch"][0] in arrived
                    and task["watch"][1] not in arrived
                    and m["at"] <= task["moves"][j + 1]["start"],
                    "unattended",
                )
        require(arrived == people and task["cost"] == sum(m["sec"] for m in task["moves"]), "unpaid shuttle")
    else:
        require(
            len({p["by"] for p in task["pairs"]}) == len(patients)
            and task["cost"] == task["at"] - task["from"]
            and task["cost"] == 6 * ceil(240 / min(z["speed"] for z in task["pairs"])),
            "double load",
        )
    for p in task["pairs"]:
        actor = helpers[p["by"]]
        require(
            p["grip"]
            and actor["free"]
            and actor["able"]
            and not positions[p["target"]]["hp"]
            and p["move"]["start"] == actor["point"]
            and p["patient"] == positions[p["target"]]["point"]
            and p["start"] + 6 == p["at"] <= task["at"],
            "unpaid grip",
        )
    if "equipment" in task:
        require(
            task["complete"] >= task["at"]
            and len({r["name"] for r in task["equipment"]}) == len(task["equipment"]),
            "double pickup",
        )
        for r in task["equipment"]:
            pair = next(p for p in task["pairs"] if p["target"] == r["owner"])
            require(
                r["by"] == pair["by"]
                and r["point"] == pair["patient"]
                and r["from"] == pair["move"]["end"]
                and r["start"] + 6 == r["at"] <= pair["start"]
                and task["at"] < r["readied"] <= task["complete"],
                "teleported gear",
            )
    leg = next(t for t in y["legs"] if t["from"] == "trail-camp")
    require(
        leg["to"] == "junction"
        and people <= set(leg["roster"])
        and leg["seconds"] >= ceil((26400 - 120) / 4.4)
        and leg["at"] >= task["at"] + leg["seconds"]
        and leg["delta"] == leg["seconds"] + task["cost"],
        "lost mileage",
    )


def distance(mode, p, q):
    return space.distance(mode, tuple(p), tuple(q))


def steps(mode, move, outside=False):
    phase = spent = 0
    p = tuple(move["start"])
    for leg in move["path"]:
        n = tuple(leg["point"])
        if outside and max(n[1], p[1]) > 18:
            grid.consistent(
                min(p[1], n[1]) >= 18
                and all(5 <= x[0] <= 8 and x[1] <= 43 for x in (n, p))
                and distance(mode, p, n) == 5,
                "off trail",
            )
        else:
            grid.consistent(land.allowed(p, n), "wall")
        diag = p[0] != n[0] and p[1] != n[1]
        phase += diag
        due = (
            5
            + 5 * int(mode == "alternating" and diag and phase % 2 == 0)
            + 5 * int(n in ((11, 13), (11, 14)))
        )
        grid.consistent(due == leg["step"], "changed diagonal phase")
        spent += due
        p = n
    grid.consistent(spent == move["paid"] and p == tuple(move["end"]), "missing movement")
    return spent


def route(mode, idx, y):
    if not y:
        return
    grid.consistent(y["q"]["grid"] == mode, "wrong map")
    if "open" in y:
        return
    space.geography(mode, None, y)
    if y.get("firstWest"):
        space.geography(mode, None, dict(y, west=y["firstWest"]))
    t = y.get("retiring") or {}
    for p in t.get("pairs", []):
        n = steps(mode, p["move"])
        grid.consistent(
            n + p["rise"] <= p["speed"] and distance(mode, p["move"]["end"], p["patient"]) == 5,
            "illegal reach",
        )
    if y.get("chief"):
        floor = {tuple(p) for p in idx}
        day.interior.path_check(mode, floor, [r for _, r in y["roomLog"] if r["room"] == "h8"])


def back(x, y):
    q = y["q"]
    event = v.op(y)
    old = v.op(x)
    state = event["breakAway"]
    require(
        old["stop"] == "back"
        and old["stopAt"] == state["at"]
        and old["end"] == state["checkpoint"]
        and old["log"][:-1] == event["log"][: state["logSize"]]
        and y["cargo"] == x["cargo"]
        and x["contact"]["party"] == y["contact"]["party"]
        and x["look"] == y["look"],
        "different retreat",
    )
    after = event["log"][state["logSize"] :]
    require(
        after[0]["type"] == "rally" and not y["delivered"] and not y["h6"] and not y.get("west"),
        "false clear",
    )
    require(all(t.get("id") != q["driver"] for t in after), "remote driver")
    if y["meeting"]:
        m = y["meeting"]
        leg = y["legs"][-1]
        require(
            y["stop"] == "regrouped"
            and y["exit"]["stop"] == "out-of-sight"
            and m["member"] == q["driver"]
            and leg["from"] == "threshold"
            and leg["to"] == "junction"
            and leg["seconds"] >= ceil((26400 - 5 * (q["edge"] - 18)) / 4.4)
            and {a["id"] for a in state["covered"]} == set(leg["roster"]) & set(day.PEOPLE)
            and leg["at"] <= y["rest"][0][1]
            and y["rest"][0][2] == m["start"]
            and m["start"] + 4 * 3600 == m["at"]
            and m["at"] == 24 * 3600
            and m["campEnd"] in (72000, 79200)
            and m["campEnd"] <= m["at"]
            and all(
                b[1] or z == "junction"
                for (_, z), b in zip(day.mark(y, "last")["people"], day.mark(y, "last")["body"], strict=True)
            ),
            "unpaid regroup",
        )
    else:
        require(y.get("rendezvous") and y["rendezvous"]["reached"] == 86400, "lost appointment")
    for d in after:
        if d["type"] == "leave-post":
            require(
                q["pursuit"] == "relief"
                and d["leave"] == bool(d["post"] and d["inTime"] and d["inside"])
                and d["inTime"] == (d["need"] is not None and d["need"] <= d["speed"]),
                "unmotivated chase",
            )


def outside(mode, key, y):
    if not y:
        return
    q = y["q"]
    o = v.op(y)
    e = o["breakAway"]
    checks = grid.consistent
    pts = {t["id"]: tuple(t["point"]) for t in e["checkpoint"]["players"] + e["checkpoint"]["enemies"]}
    actions = {}
    paid = {}
    for t in o["log"][e["logSize"] :]:
        kind = t["type"]
        actor = t.get("id")
        if kind == "escape-actions":
            checks(
                t["left"]
                <= t["allowance"] + 30 * (int(not t["busy"]) + int(t["cunning"] and not t["exposed"])),
                "dash",
            )
            actions[actor, t["round"]] = t
        if kind == "move":
            checks(tuple(t["start"]) == pts[actor] and steps(mode, t, True) <= t["budget"], "illegal step")
            if t["why"] == "west-exit":
                move = actions[actor, t["round"]]
                checks(
                    move["left"] == t["left"]
                    and t["charged"] == t["paid"] * (2 if t["carried"] else 1) <= move["left"],
                    "double movement",
                )
                if t["carried"]:
                    paid[t["round"], actor, t["carried"]] = (
                        t["path"][-2]["point"] if len(t["path"]) >= 2 else t["start"]
                    )
            pts[actor] = tuple(t["end"])
        if kind == "carried":
            other = t["target"]
            checks(
                paid.get((t["round"], actor, other)) == t["point"]
                and distance(mode, pts[actor], t["point"]) == 5,
                "carry",
            )
            pts[other] = tuple(t["point"])
        if kind == "attack":
            reach = distance(mode, pts[actor], pts[t["target"]])
            checks(
                0 < reach == t["reach"] <= {"Shortbow": 320, "Scimitar": 5, "Javelin": 120}[t["weapon"]]
                and pts[t["target"]][1] < q["edge"],
                "shot range",
            )
        if kind in ("aid", "heal"):
            checks(
                distance(mode, pts[actor], pts[t["target"]]) <= (5 if kind == "aid" else 60),
                "unreachable aid",
            )
    for grip in e["grips"]:
        checks(distance(mode, grip["point"], grip["to"]) == 5, "remote grab")
    for seat in e["covered"]:
        checks(pts[seat["id"]] == tuple(seat["point"]) and seat["point"][1] >= q["edge"], "short exit")
    for r in o["end"]["players"] + o["end"]["enemies"]:
        checks(pts[r["id"]] == tuple(r["point"]), "wrong ending")
