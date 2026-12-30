"""Independently reconcile the actual roster transfer, shaft and first player sight."""

from collections import Counter, defaultdict

from strength.adventure import responder_physical as board
from strength.adventure.chain_catalog import require
from strength.adventure.grid_policy import consistent
from strength.adventure.responder_verify import (
    ORIGINS,
    PRIORITY,
    SOURCE,
    route,
    route_health,
)


def walks(raw, unit):
    ledger = unit["reinforcements"]
    alarm = unit["pack"]["fight"]
    tracks = ledger["marches"]
    out = Counter()
    if alarm is None:
        require(
            ledger["wanted"] is None
            and not tracks
            and not ledger["joined"]
            and not ledger["remaining"],
            "alarm without a fight",
        )
        return out
    start = alarm["at"]
    request = unit["pack"]["respond"]
    require(
        ledger["called"] == start
        and ledger["opened"] == start + 12 == request["at"]
        and ledger["wanted"] == request["count"],
        "bad two-round trigger",
    )
    chosen = list(PRIORITY["reserve"][: ledger["wanted"]])
    hp = 10 if raw["edition"] == "XMM" else 7
    arrows = None if raw["edition"] == "XMM" else 20
    require(
        ledger["diverted"]
        == [[k, SOURCE[k], list(ORIGINS[k]), hp, arrows] for k in chosen],
        "unavailable reserve",
    )
    require([v[0] for v in ledger["remaining"]] == chosen, "duplicated reserve")
    full = {row["id"]: row["path"] for row in request["plan"]}
    positions = {k: list(ORIGINS[k]) for k in chosen}
    seen = {k: 1 for k in chosen}
    life = dict.fromkeys(chosen, hp)
    done = {}
    late = {}
    turns = defaultdict(list)
    for t in tracks:
        k = t["id"]
        q = t["rd"]
        require(
            k in chosen
            and k not in done
            and k not in late
            and t["at"] >= start
            and t["start"] == positions[k]
            and t["hp"] == life[k],
            "new lobby",
        )
        require(
            t["at"] == unit["start"] + 6 * (q - 2) + ledger["band"]["second"]
            and (not turns[k] or q == turns[k][-1] + 1),
            "extra response turn",
        )
        turns[k].append(q)
        route(raw["ruler"], t)
        route_health(raw["seed"], t)
        for p in t["path"]:
            consistent(
                tuple(p["to"]) in board.LANES[SOURCE[k]]
                and p["to"] == full[k][seen[k]],
                "skipped path",
            )
            seen[k] += 1
        positions[k] = t["end"]
        life[k] = t["after"]
        if t["condition"] == "climbing":
            late[k] = t["shaft"]["until"]
            out["slowClimb"] += 1
        elif t["condition"] == "arrived":
            require(
                positions[k] == full[k][-1] and seen[k] == len(full[k]) and life[k] > 0,
                "incomplete journey",
            )
            done[k] = (t["rd"], t["at"], t.get("prone", False))
        else:
            require(
                t["condition"] == "moving" and seen[k] < len(full[k]),
                "unknown condition",
            )
        out["falls"] += int("fall" in t)
    require(
        {j[0] for j in ledger["joined"]} == set(done)
        and len(done) == len(ledger["joined"]),
        "double assignment",
    )
    observed = []
    arrivals = []
    reached = set()
    pos = {w["id"]: tuple(w["point"]) for w in unit["initial"]}
    health = {w["id"]: w["hp"] for w in unit["initial"]}
    off = set()
    actions = Counter()
    for rd, t, k, what, *args in unit["history"]:
        if what == "move":
            pos[k] = tuple(args[1])
        elif what == "over-edge":
            off.add(args[0])
        elif what == "incoming":
            health[args[0]] = args[13]
            if k in chosen:
                require(k in reached and actions[rd, k] == 0, "unpaid attack")
                actions[rd, k] += 1
                out["attacks"] += 1
        elif what == "heal":
            health[args[0]] = args[4]
        elif what == "death-check":
            health[k] = args[1]
        elif what == "wind":
            health[k] = args[1]
        elif what == "on-scene":
            who, at, n, prone = args
            require(
                who in done
                and who not in reached
                and positions[who] == at
                and life[who] == n
                and done[who][2] == prone
                and t == max(done[who][1], ledger["opened"]),
                "false arrival",
            )
            out["onTime" if t == ledger["opened"] else "late"] += 1
            arrivals.append([who, rd, t, at, n, prone])
            reached.add(who)
            pos[who] = tuple(at)
        elif what == "locate":
            who, number, at, point, visible = args
            require(
                who == k
                and k in reached
                and number == rd
                and t == at
                and tuple(point) == pos[k]
                and visible,
                "inherited enemy knowledge",
            )
            require(not any(v[0] == k for v in observed), "recounted sight")
            for target in visible:
                require(target not in off and health[target] > 0, "unknown target")
                other = pos[target]
                sight = (
                    board.visible(pos[k], other, True)
                    if max(point[1], other[1]) <= 18
                    else not (
                        point[1] <= 12
                        and point[0] >= 13
                        or point[1] < 11
                        and point[0] <= 12
                    )
                )
                consistent(
                    sight and board.distance(raw["ruler"], point, other) <= 60,
                    "remote detection",
                )
            observed.append(args)
    require(
        arrivals == ledger["joined"] and observed == ledger["observed"],
        "witness mismatch",
    )
    require(
        all(
            s[5] == late.get(s[0]) and s[6] == (s[0] in done)
            for s in ledger["remaining"]
        ),
        "reinforcement was lent twice",
    )
    out["spotted"] = len(observed)
    out["anySight"] = int(bool(observed))
    out["underStrength"] = int(out["onTime"] < ledger["wanted"])
    out["dispatched"] = len(chosen)
    return out
