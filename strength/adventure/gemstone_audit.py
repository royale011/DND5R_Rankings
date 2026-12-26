"""Check the inherited V13 contact, the actual alarm, and who was still in the room."""

from . import gemstone_batch as run
from . import gemstone_room as room
from . import gemstone_service as extra
from . import grid_policy as grid
from . import reacquire_audit as street
from . import watchhouse_audit as post
from . import watchhouse_escort as escort
from .chain_catalog import require
from .museum_floor import die
from .validation import digest

EDITIONS = {
    "gallery": extra.PRIMARY,
    "service": {
        "grasp": "dfe9bba6663b905d11c27ef815ec5f0d27543164c942b03b7cc85bb4f5428e6c",
        "none": "9cac339d2b85fd4f22fca3d4467b354ad6df6622fa71a508781c3d4ac28d9f0b",
    },
    "force": {
        "grasp": "334d4df9c7cf5bec96db97158cc9e0038b16e5972bff20ccfbbdf5830486837d",
        "none": "352da23f2197f7ad2d844ac9a93ce186fe221f64a28696d3aa9dd5a4c3354463",
    },
}


def which(e):
    return "force" if e.get("tests") else "service" if e.get("relief") else "gallery"


def check(key, policy, source, h, v, r, *, ac=13):
    seed, n, mode, plan = key
    alt = mode == "alternating"
    hp = 12
    used = set()
    count = {}
    dropped = False
    relief = None
    tests = []

    def pay(t, id, part):
        require((t, id, part) not in used, "action used twice")
        used.add((t, id, part))

    require(
        h["events"][: len(source["events"])] == source["events"]
        and h["start"] == source["at"],
        "changed prefix",
    )
    inspiration = [e for e in h["events"] if e[1] == "inspire"]
    require(len(inspiration) <= int(plan == "grasp"), "double encouragement")
    for t, kind, *args in h["log"]:
        require(
            h["start"] <= t <= h["at"] and (t - h["start"]) % 6 == 0 and not dropped,
            "wrong order",
        )
        if kind == "test":
            label, face, mod, dc, ok = args
            bonus = 0
            if inspiration and inspiration[0][2] == label:
                bonus = die(seed, n, "night/bardic/three", 6)
                require(
                    inspiration == [[t, "inspire", label, face, mod, dc, bonus, ok]]
                    and t < 9006
                    and face + mod < dc
                    and "/climb/" not in label,
                    "invalid grant",
                )
            require(
                face == die(seed, n, label) and ok == (face + mod + bonus >= dc),
                "wrong test",
            )
        elif kind == "escape":
            pay(t, "runner", "act")
        elif kind == "grab":
            id, verb, src, dest, _bad = args
            pay(t, id, "act" if verb == "action" else "reaction")
            grid.consistent(room.lane.span(src, dest, alt) == 5, "out of reach")
        elif kind == "strike":
            who, src, dst, face, damage, weapon, now, dropped = args
            pay(t, who, "act")
            grid.consistent(room.lane.span(src, dst, alt) == 5, "remote strike")
            count[who] = count.get(who, 0) + 1
            label = f"gem/{who}/strike/{count[who]}"
            dmg = (
                1
                + sum(die(seed, n, f"{label}/{j}", 6) for j in range(1 + (face == 20)))
                if weapon
                else 2
            )
            if face + 3 < ac:
                dmg = 0
            require(
                face == die(seed, n, label)
                and dmg == damage
                and now == max(1, hp - damage)
                and dropped == (hp <= damage),
                "spurious incapacitation",
            )
            hp = now
        elif kind == "close":
            who, path, feet = args
            room.grid.grid_audit(mode, who, tuple(path))
            grid.consistent(
                room.grid.cost(tuple(path), alt) == feet <= 30, "overdrawn pursuit"
            )
        elif kind == "force":
            id, arrive, face, ok = args
            pay(t, "relief", "act")
            require(
                policy == "force"
                and t > arrive
                and h["owner"] is not None
                and h["owner"] < t
                and face
                == die(seed, n, "gem/door/" + id + "/" + str((t - arrive) // 6))
                and ok == (face + 1 >= 20)
                and not any(tests),
                "invalid break-in",
            )
            tests.append(ok)
        elif kind == "arrival":
            who, early, where, cost, closed = args
            staff = room.reinforcements.response(seed, n, alt, rounds=12)["service"]
            require(
                relief is None
                and who == staff["guard"]
                and early == 7506 + staff["arrival"] * 6 <= t
                and (not closed or policy == "pass" or policy == "force" and any(tests))
                and closed == bool(h["owner"] and h["owner"] < t),
                "entry through lock",
            )
            grid.consistent(
                cost == (staff["feet"] if t == early else 5) + 5 * (where == room.LIP)
                and cost <= 30,
                "wrong guard movement",
            )
            relief = who
        else:
            require(kind in ("entry", "shift", "step-in"), "unknown room action")
    require(
        h["hp"] == hp
        and dropped == (h["stop"] == "knocked-out")
        and bool(v) == (h["stop"] == "through"),
        "unpaid initial health",
    )
    for t, k, *args in h["events"][len(source["events"]) :]:
        if k == "move":
            a, b, cap, feet, target = args
            grid.consistent(
                a <= b
                and room.walk(a, b, alt) == feet <= cap <= 30
                and target == room.point(b),
                "bad wall movement",
            )
    if v:
        require(
            v["start"] == h["at"] + 6
            and v["begin"] == h["index"]
            and v["spentV13"] == bool(inspiration),
            "different activation",
        )
        health = h["hp"]
        for e in v["steps"]:
            if e[1] == "strike":
                require(e[6] == (e[8] >= health), "changed second KO")
                health = max(1, health - e[8])
        require(health == v["hp"], "HP reset")
        if r:
            street.check(key, v, r, run.sight.RULES["follow"], extra=1, layout="open")
        elif policy in ("ordinary", "lock", "pass", "force"):
            movement = run.handover(v, alt)
            route = escort.carry(movement, alt)
            post.march(mode, key, route)
    return relief, len(tests), any(tests)


def observe(key, h, v, r, q, b, *, binding=None):
    group = which(q["expedition"])
    label = key[-1]
    driver = digest((run.driver if group == "gallery" else extra.driver)(label))
    edition = EDITIONS[group][label]
    if binding is not None:
        edition, driver = binding
    e = q["expedition"]
    require(
        b["driver"] == driver
        and b["edition"] == edition
        and not b["rankEligible"]
        and not b["dead"],
        "wrong program",
    )
    require(
        b["galleryHits"] == [[a[0], a[1], a[7], a[8]] for a in e["intercept"]],
        "hits not paid",
    )
    require(
        [[m["t"], m["key"], m["to"]] for m in b["gate"]["milestones"]] == e["path"],
        "missing item",
    )
    picked = [a[0] for a in e["path"] if a[1] == "take"]
    require(picked == ([h["owner"]] if h["owner"] else []), "early pickup")
    if group != "gallery":
        entry, who, arrived, closed, access = e["relief"]
        expected = [[arrived, who, "ore"], [arrived, who, "bay"]]
        expected.extend(
            [a[0], who, "open" if a[-1] else "failed"] for a in e.get("tests", [])
        )
        if entry is not None:
            require(not closed or access or e["tests"][-1][-1], "missing authorization")
            expected.append([entry, who, "gallery"])
        require(b["arrivals"] == expected, "wrong handoff")
    carrier = next(a for a in b["body"] if a[0] == "three")
    require(
        carrier[2] == (v or h)["hp"]
        and carrier[3][0] == 2
        and b["watchDuty"]["unconsciousRunner"] == (not r),
        "restored HP",
    )
    if r:
        run.native.verify(r, q, b, edition, driver)
    else:
        require(
            all(b["award"][k] is None for k in ("handoff", "free", "total", "event"))
            and b["at"] == e["cut"]
            and not b["award"]["rankEligible"],
            "unearned success or loss",
        )
        if not v:
            require(
                carrier[1] == b["stone"]["at"] == "gallery"
                and b["stone"]["holder"] is None
                and not b["night"]["held"],
                "not transferred",
            )
        else:
            custody = escort.carry(
                run.handover(v, key[2] == "alternating"), key[2] == "alternating"
            )["keeper"]
            require(
                carrier[1] == "watch"
                and b["stone"]["holder"]
                == ("watch-desk" if custody == "tail" else run.old.IDS[custody]),
                "wrong intake",
            )
    return [carrier, b["stone"], b["at"], b["award"]["handoff"], b["award"]["free"]]
