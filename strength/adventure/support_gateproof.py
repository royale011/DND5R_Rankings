"""Verify intervention timing and custody. Keep the prior comparison as a witness."""

from . import museum_floor as floor
from . import night_grid as g
from . import support_aisle as sim
from . import support_gate as gate
from .chain_catalog import require
from .support_facts import Window
from .validation import digest

CODE = {
    "grasp": "24903ecd5232b13106d75f476247314096c8ece570a454f231acb6de6b3a46d0",
    "none": "0faf8ec523818b4bb9056b713c7a2ffb94db3309f8bca54a7328b393d27185b9",
}
DRIVER = {k: digest(gate.script(k == "grasp")) for k in CODE}
EGG = "murkmire-egg"


def segment(seed, n, alt, p, v, policy):
    require(
        v["begin"] in (6, 8)
        and v["start"] == 7506 + v["when"] * 6
        and (not v["spot"] or v["arrival"] < v["when"]),
        "unearned post",
    )
    edges = sim.course(bool(v["spot"]))
    ix = v["begin"]
    used = v["spentV13"]
    at = v["start"]
    last = None
    fresh = 0
    lamp = True
    hp = 12
    swings = set()
    for e in v["steps"]:
        t, verb, *a = e
        require(at <= t <= v["end"] and (t - at) % 6 == 0, "clock")
        at = t
        if verb == "move":
            start, end, allowance, cost, pos, key = a
            require(
                ix == start <= end
                and pos == edges[end - 1].to
                and t != last
                and cost <= allowance <= 30 * (2 if key == "dash" else 1),
                "illegal move",
            )
            # Recount the total independently; the aperture's surcharge
            # belongs to its destination, not the square that follows it.
            expected = diags = 0
            for k in range(start, end):
                src = edges[k - 1].to
                dst = edges[k].to
                deltas = [abs(x - y) for x, y in zip(src, dst, strict=True)]
                g.grid.consistent(
                    max(deltas) == 1 and (not v["spot"] or dst != g.POST),
                    "wall or occupied cell",
                )
                sloped = sum(deltas) > 1
                diags += int(sloped)
                factor = (
                    3
                    if dst == g.lane.VENT
                    else 2
                    if edges[k].part in ("lower", "stairs", "skylight")
                    else 1
                )
                expected += 5 * factor * (1 + int(alt and sloped and diags % 2 == 0))
            g.grid.consistent(expected == cost, "movement mismatch")
            ix = end
            last = t
        elif verb == "grab":
            who, label, die, saved, src, point, original = a
            g.grid.consistent(0 < g.lane.span(src, point, alt) <= 5, "remote hold")
            require(
                die == floor.die(seed, n, label)
                and (who != "post" or v["spot"])
                and point in [x.to for x in edges[max(0, ix - 1) : ix + 12]],
                "invalid first attempt",
            )
            if original.startswith("new-guard/"):
                fresh += 1
        elif verb == "inspire":
            key, roll, mod, dc, d6, success = a
            require(
                p == "grasp"
                and policy.reserveDie
                and not used
                and v["spent"] == e
                and roll == floor.die(seed, n, key)
                and roll + mod < dc
                and d6 == floor.die(seed, n, "night/bardic/three", 6)
                and success == (roll + mod + d6 >= dc)
                and t < 9006,
                "double die",
            )
            used = True
        elif verb == "follow":
            start, end, spent, pace = a
            require(
                spent <= 2 * pace and (not v["spot"] or tuple(end) != g.POST),
                "bad pursuit",
            )
        elif verb == "set-lantern":
            require(
                policy.armed and lamp and a[0] == "tail" and a[1][2] == 0,
                "no hand free",
            )
            lamp = False
        elif verb == "strike":
            who, face, ac, hit, after, out, armed, damage = a
            require(
                policy.strike
                and (t, who) not in swings
                and (not armed or who == "tail" and not lamp),
                "repeat attack",
            )
            swings.add((t, who))
            rd = (t - v["start"]) // 6 + 1
            dmg = (
                0
                if not hit
                else 2
                if not armed
                else 1
                + sum(
                    floor.die(seed, n, f"aid/tail/spear/{rd}/{i}", 6)
                    for i in range(1 + int(face == 20))
                )
            )
            require(
                face == floor.die(seed, n, f"aid/{who}/unarmed/{rd}")
                and ac == policy.ac
                and hit == (face + 3 >= ac)
                and damage == dmg
                and out == (hp <= dmg)
                and after == max(1, hp - dmg),
                "wrong nonlethal attack",
            )
            hp = after
        elif verb == "take":
            require(
                policy.take
                and a[1] == floor.die(seed, n, "museum/reach/guard")
                and a[2] == policy.take
                and a[-1] == (a[1] + 1 >= a[2]),
                "invalid seizure",
            )
        elif verb == "reclaim":
            require(
                policy.take
                and a[1] == floor.die(seed, n, "museum/reach/runner")
                and a[2] == 11,
                "invalid recovery",
            )
        else:
            require(verb in ("escape", "wear"), "unknown continuation")
    require(
        hp == v["hp"]
        and fresh <= 1
        and v["at"] == edges[ix - 1].to
        and v["reached"] == (v["at"] == g.EDGE)
        and v["escaped"] <= v["attempts"] <= policy.limit
        and (not v["reached"] or not v["holders"]),
        "stale branch",
    )


def receipt(v, q, r, p):
    require(
        r["q"] == q
        and r["edition"] == CODE[p]
        and r["driver"] == DRIVER[p]
        and not r["rankEligible"]
        and not r["dead"],
        "unbound entry",
    )
    e = q["expedition"]
    events = r["transitions"]

    def rows(name):
        return [z for z in events if z[2] == name]

    if v["spot"]:
        who = "fossils-guard"
        require(
            v["spot"] == "V8-1"
            and [
                (rows(k)[0][0], rows(k)[0][3])
                for k in ("shift-V8", "leave-V8", "arrive-V12")
            ]
            == [
                (7500, [[who, "fossils", None]]),
                (7500 + v["arrival"] * 6, [[who, "mouth8", None]]),
                (7506 + v["arrival"] * 6, [[who, "east-aisle", None]]),
            ]
            and r["front"]["at"] == "east-aisle",
            "guardian absent",
        )
    else:
        require(not rows("arrive-V12"), "extra sentry")
    if p == "grasp":
        grant = r["gift"]
        die = grant["spent"]
        w = Window(
            "Bardic Inspiration",
            "one",
            "three",
            grant["given"],
            "bonus",
            0,
            grant["source"].endswith("/28"),
            grant["before"] == 3 and grant["after"] == 2,
            visible=True,
        )
        require(
            w.check() == grant["until"] == 9006
            and grant["target"] == "three"
            and grant["die"] == 6
            and rows("recap") == [[5406, "one", "recap", []]]
            and len(rows("split-after-survey")) == 4
            and all(z[0] > 5406 for z in rows("split-after-survey"))
            and die == e["song"]["roll"]
            and len(rows("augment")) == int(bool(die)),
            "unpaid or expired",
        )
        if die:
            t, _, key, d, mod, dc, extra, ok = die
            require(
                d == floor.die(q["seed"], q["repeat"], key)
                and extra == floor.die(q["seed"], q["repeat"], "night/bardic/three", 6)
                and w.effective("three", t, failed=d + mod < dc)
                and rows("augment")[0][0] == t
                and ok == (d + mod + extra >= dc),
                "wrong defense",
            )
            if v["spent"]:
                entered = next(
                    z
                    for z in rows("roof-step")
                    if ["three", "east-aisle", None] in z[3]
                )
                require(
                    events.index(entered) < events.index(rows("augment")[0]),
                    "wrong timing",
                )
    else:
        require(not rows("augment") and not rows("recap"), "unauthorized assistance")
    require(
        r["night"]["knotCount"] == 3
        and r["night"]["downline"]
        and r["gate"]["clearance"]
        and r["gate"]["fixed"]
        and not r["night"]["terminal"],
        "route",
    )
    where = "bay"
    carrying = False
    for (t, key, to), event in zip(e["path"], rows("roof-step"), strict=True):
        changes = event[3]
        require(t == event[0], "unpaired transfer")
        if key in ("launch", "step"):
            require(
                ["three", to, None] in changes
                and (not carrying or [EGG, to, "three"] in changes),
                "lost carrier",
            )
            where = to
        elif key == "take":
            require(
                not carrying
                and where == "gallery"
                and [EGG, where, "three"] in changes,
                "invented possession",
            )
            carrying = True
        else:
            require(
                key == "release"
                and where == "rim"
                and t == v["end"]
                and carrying
                and [EGG, "street", None] in changes,
                "unpaid exit",
            )
            carrying = False
    if v["reached"]:
        t = v["end"]
        require(
            not carrying
            and rows("recover-egg")
            == [[t + 6, "two", "recover-egg", [[EGG, "street", "two"]]]]
            and rows("receipt")
            == [[t + 54, "two", "receipt", [[EGG, "quill-room", "recipient"]]]]
            and r["box"]["holder"] == r["stone"]["holder"] == "recipient"
            and r["stone"]["at"]
            == r["box"]["at"]
            == r["receiver"]["at"]
            == "quill-room"
            and r["at"] == t + 54 < 16200
            and r["award"]["event"],
            "not delivered",
        )
    else:
        require(
            carrying
            and r["stone"]["holder"] == "three"
            and not rows("receipt")
            and not r["award"]["event"],
            "false delivery",
        )
    pts = r["award"]
    require(
        pts["handoff"] == (75 if v["reached"] else None)
        and pts["free"] is None
        and pts["total"] is None
        and not pts["rankEligible"],
        "unsupported score",
    )
    return [r["at"], pts["handoff"], r["stone"]["holder"]]
