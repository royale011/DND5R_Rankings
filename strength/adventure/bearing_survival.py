"""Recheck remaining turns, the two separate poison clocks, and payment after waking."""

from collections import Counter

from . import dens_grid as board
from . import grid_policy as grid
from . import wing_count as prior
from .field_profiles import require
from .grasp_audit import dice


def death(m, job, r, upper=False):
    z = r["loss"]
    f = r["route"]
    seed = r["seed"]
    trigger = job[-1]["world"]["situation"]["loss"]
    counts = Counter()

    def roll(tag, n):
        key = "bearing/" + tag
        counts[key] += 1
        return dice(seed, key, counts[key], n)

    def stage(z, last, start, i):
        p = board.TRACK[i]
        wet = board.water(p)
        seen = [board.visible(m, g["cell"], 2, p, 60) for g in z["original"]]
        grid.consistent(not board.wall(p) and any(seen), "guard sight")
        expect = iter(z["events"])
        statuses = [v["poison"] for v in z["original"]]
        charged = [v["charged"] for v in z["original"]]
        state = [0, 0, 0, False, False, any(statuses)]

        def event(now, name, meta, old):
            require(
                next(expect) == [now, name, meta, old, state],
                "incorrect " + name + " at " + str(now),
            )

        altitude = 10 if upper and 18 <= i <= 35 else 5
        event(start, "drop", {"from": [*p[:2], altitude], "to": p, "wet": wet}, state)

        def damage(amount):
            require(0 < amount < 73, "invalid exposure")
            if state[0]:
                state[0] = 0
            else:
                state[3] = False
                state[1] += 1
                state[4] = state[1] >= 3

        def acid(t, j):
            prev = state.copy()
            ds = [roll(f"{j}/acid", 10) for _ in range(2)]
            damage(sum(ds))
            event(t, "acid", {"j": j, "vals": ds}, prev)

        def posts(t, j, initial):
            for k in range(initial, 2):
                if state[4]:
                    break
                prev = state.copy()
                key = f"{j}/guard/{k}"
                face = None if charged[k] else roll(key + "/recharge", 6)
                charged[k] = face is None or face >= 5
                statuses[k] = False
                hit = None
                if seen[k] and charged[k] and trigger["fire"]:
                    score = roll(key + "/save", 20)
                    ds = [roll(key + "/damage", 6) for _ in range(8)]
                    statuses[k] = score + 2 < 15
                    amount = sum(ds) // (1 if statuses[k] else 2)
                    hit = {"face": score, "mod": 2, "ds": ds, "amount": amount}
                    damage(amount)
                    charged[k] = False
                state[5] = any(statuses)
                event(
                    t,
                    "guard",
                    {"j": j, "k": k, "die": face, "visible": seen[k], "hit": hit},
                    prev,
                )

        if altitude == 10:
            before = state.copy()
            face = roll("fall", 6)
            damage(face)
            event(start, "impact", {"face": face}, before)
        if wet:
            acid(start, 0)
        posts(start, 0, last["k"] + 1)
        t = start
        hours = None
        for j in range(1, 9):
            if state[4] or state[0]:
                break
            t = start + 6 * (int(f["join"]["first"]) + j - 1)
            if wet and not trigger["saveFirst"]:
                acid(t, j)
            if not state[4] and not state[3]:
                old = state.copy()
                face = roll(f"{j}/save", 20)
                if face == 20 and not state[5]:
                    state[:3] = [1, 0, 0]
                elif face >= 10:
                    state[2] += 1
                    if state[2] == 3:
                        state[1:4] = [0, 0, True]
                else:
                    state[1] += 1 + (face == 1)
                    state[4] = state[1] >= 3
                event(t, "save", {"j": j, "face": face}, old)
            if wet and trigger["saveFirst"] and not state[4]:
                acid(t, j)
            if state[0] or state[4]:
                break
            if state[3] and not wet and not trigger["fire"]:
                hours = roll("stable", 4)
                break
            if not f["join"]["first"]:
                t += 6
            posts(t, j, 0)
            if state[3]:
                break
        require(
            next(expect, None) is None
            and not z["faults"]
            and z["slots"] == f["after"]
            and z["hours"] == hours
            and z["canWakeAt"] == (t + hours * 3600 if hours else None),
            "extra turn or free recovery",
        )
        require(z["wake"] == ("immediate" if state[0] else None), "awake or stable")
        if not state[0]:
            require(
                z["at"] == t
                and z["prone"]
                and not z["receipts"]
                and z["condition"] == state
                and z["where"] == board.ZONES[i]
                and (state[3] or state[4]),
                "free exit",
            )
            return
        require(
            z["receipts"][0:3]
            == [
                [t, z["stood"], "scout-stand", "movement", None],
                [t, z["report"]["state"]["id"], "wing-shift", "bonus", None],
                [t, z["lift"], "scout-lift", "movement", None],
            ]
            and z["report"]["state"]["wild"] == [2, 1]
            and not z["prone"]
            and z["wild"] == 1,
            "unpaid escape",
        )
        require(z["trail"][0][0] == t and z["trail"][0][1] == i, "late escape")
        price(m, z, i, 15 + altitude)

    for k, v in enumerate(z["original"]):
        hit = next(row for row in reversed(f["watch"]) if row["k"] == k)
        grid.consistent(
            v["cell"] == (hit["trail"]["cells"][-1] if hit["trail"] else hit["from"]),
            "guard moved on fall",
        )
        require(
            v["poison"] == bool(hit["hit"] and hit["hit"]["fail"])
            and v["charged"]
            == (not hit["hit"] and (hit["recharge"] is None or hit["recharge"] >= 5)),
            "stale guard",
        )
    stage(z, f["watch"][-1], f["at"], f["i"])
    if "second" in z:
        require(
            z["status"] == "down-again" and z["watch"][-1]["hit"]["after"] == 0,
            "unearned repeat",
        )
        stage(z["second"], z["watch"][-1], z["at"], z["trail"][-1][2])
    require(
        not r.get("visit")
        and not (z["picture"] or {}).get("report")
        and not (z["course"] or {}).get("book", {}).get("receipt"),
        "remote handoff",
    )
    return z.get("second", z)["condition"]


def price(m, z, i, extra=0):
    legs = iter(z["legs"])
    prev = 0
    acts = {v[1]: v for v in z.get("receipts", z.get("actions"))}
    for t, start, end, spent, cap in z["trail"]:
        require(
            t > prev and i == start < end and cap in (60, 120), "unpaid resumed flight"
        )
        odd = 0
        paid = extra
        extra = 0
        prev = t
        while i < end:
            j, at, tx, *receipt = next(legs)
            require(
                i + 1 == j
                and t == at
                and acts[tx] == [t, tx, "wing-fly", "movement", board.ZONES[j]],
                "free hop",
            )
            cost, odd = board.price(
                m, prior.sight.point(i, True), prior.sight.point(j, True), odd
            )
            paid += cost
            i = j
            grid.consistent(receipt == [cost, odd, paid], "travel after recovery")
        require(
            sum(v[0] == t and v[2:4] == ["dash", "main"] for v in acts.values())
            == int(cap == 120),
            "unpaid dash",
        )
        grid.consistent(spent == paid <= cap, "resumed movement")
    require(z.get("where", z.get("location")) == board.ZONES[i], "wrong position")
    require(next(legs, None) is None, "unrecorded move")
