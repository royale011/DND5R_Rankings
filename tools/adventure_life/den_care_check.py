"""Check threat and treatment as different episodes of the same initiative."""

import gzip
import json
from collections import Counter, defaultdict

from den_check import chapter, span
from west_care_check import people
from west_check import digest, encode, home, packet, read, require, roll, source, stamp

from strength.adventure.grid_policy import MODES, choose, consistent


def verify(road, record, answer):
    require(
        record["key"] == answer["key"]
        and answer["prior"] == stamp(record)
        and not answer["eligible"],
        "wrong treatment origin",
    )
    c = Counter(starts=1)
    b = record.get("fight")
    if not b or b["reason"] not in ("parley", "hearing"):
        require(
            answer["reason"] in ("not-halted", "before-aid")
            and not answer.get("care", {}).get("paid"),
            "treated during battle",
        )
        return c
    c["paused"] += 1
    a = answer["care"]
    seed = b["seed"]
    rule = road["ruler"]
    require(
        a["prior"] == stamp(b)
        and not a["eligible"]
        and a["reason"] == answer["reason"],
        "other combat",
    )
    actors = people(road)
    side = {x["id"]: x for x in a["before"]}
    require(
        len(side) == len(a["before"]) == 4
        and all(all(side[x["id"]][k] == y for k, y in x.items()) for x in b["final"]),
        "late reset",
    )
    fees = Counter()
    balances = {k: v["slots"][:] for k, v in side.items()}
    lay = {k: v["lay"] for k, v in side.items()}
    for when, k, to, spell, method, rank, was, after, grant, channel in a["paid"]:
        owner, sel, ticket = json.loads(grant)
        sheet = actors[k]
        require(
            k == owner
            and sel == sheet["sourceId"]
            and ticket in sheet["rules"]
            and json.loads(ticket)[-1] == spell
            and "slot" in sheet["rules"][ticket]["families"]
            and method == "slot"
            and rank == 1
            and channel == {"Cure Wounds": "main", "Healing Word": "bonus"}[spell],
            "wrong authority",
        )
        require(
            was == balances[k] and was[0] > 0 and after == [was[0] - 1, *was[1:]],
            "missed treatment cost",
        )
        balances[k] = after
        fees[when - record["arrival"], k, to, spell] += 1
        c["slots"] += 1
    tape = {}
    for rd, k, label, to, i, sides, value in a["rolls"]:
        key = (rd, k, label, to, i)
        require(
            key not in tape and value == roll(seed, sides, "den-care", *key),
            "reused treatment die",
        )
        tape[key] = (sides, value)
    for t in a["ties"]:
        n = roll(seed, len(t["candidates"]), "target-tie", *t["address"])
        require(
            t["address"][0] == "H6-help"
            and t["die"] == n
            and t["target"] == t["candidates"][n - 1],
            "wrong triage choice",
        )
    wounds = {
        k: [v["hp"], v["failed"], v["passed"], v["dead"], v["stable"]]
        for k, v in side.items()
    }
    pts = {k: v["point"] for k, v in side.items()}
    missing = {
        k
        for k, (hp, _, _, dead, ok) in wounds.items()
        if not hp and not dead and not ok
    }
    c["inCrisis"] += bool(missing)
    c["patients"] += len(missing)
    c["readyBefore"] += all(x[0] > 0 for x in wounds.values())
    order = [v[0] for v in b["init"]]
    start = (
        b["round"],
        order.index(b["signal"]["response"] if b["reason"] == "parley" else "Yeemik"),
    )
    previous = start
    events = set()
    paid = set()
    when = b["at"]
    area = {tuple(q) for q in chapter()["floor"] + chapter()["entry"]}
    foe = {tuple(q[2]) for q in b["ranks"] if q[1] > 0}
    saved = set()
    helped = set()
    for rd, n, t, k, what, *z in a["rows"]:
        require(
            order[n] == k
            and previous <= (rd, n)
            and t == record["now"] + (rd - 1) * 6 + 6 * n // len(order)
            and when <= t <= a["at"],
            "wrong turn",
        )
        previous = (rd, n)
        when = t
        require((rd, k, what) not in events, "double event")
        events.add((rd, k, what))
        profile = actors[k]["profile"]
        hp, f, s, dead, stable = wounds[k]

        def take(label, to="", i=0, size=20, rd=rd, k=k):
            sides, x = tape.pop((rd, k, label, to, i))
            require(sides == size, "different die")
            return x

        if what == "dying":
            require(
                (rd, n) != start and not hp and not dead and not stable,
                "extra death save",
            )
            natural = take("death")
            bonus = take("bless", size=4) if z[1] else 0
            if natural == 20:
                hp = 1
                f = s = 0
                c["natural"] += 1
            else:
                if natural == 1:
                    f += 2
                elif natural + bonus >= 10:
                    s += 1
                else:
                    f += 1
                dead = f >= 3
                if s >= 3:
                    stable = True
                    f = s = 0
                    c["stabilizedSelf"] += 1
            wounds[k] = [hp, f, s, dead, stable]
            require(z == [natural, bonus, *wounds[k]], "wrong death result")
            continue
        require(hp > 0 and not dead, "absent rescuer")
        if what == "rise":
            require(
                side[k]["prone"] and z[0] == (profile["speed"] + 1) // 2, "free rise"
            )
        elif what == "walk":
            path, cost = z
            consistent(
                path[0] == pts[k]
                and path[-1] not in pts.values()
                and not any(tuple(q) not in area or tuple(q) in foe for q in path),
                "blocked rescue",
            )
            phase = 0
            spent = 0
            for p, q in zip(path, path[1:]):
                gaps = [abs(x - y) for x, y in zip(p, q, strict=True)]
                consistent(
                    max(gaps) == 1 and (not gaps[2] or p[0] == q[0] == 3), "bad path"
                )
                spent += span(p, q, rule, phase)
                phase += int(sum(gaps) > 1)
            rise = (profile["speed"] + 1) // 2 if (rd, k, "rise") in events else 0
            consistent(
                spent == cost and cost + rise <= profile["speed"], "unpaid approach"
            )
            pts[k] = path[-1]
        elif what == "set":
            require(
                record["source"]["keeper"] == k
                and record["source"]["object"]
                and z[0] == pts[k],
                "wrong object",
            )
        elif what in ("aid", "restore"):
            victim = z[0]
            reach = span(pts[k], pts[victim], rule)
            require(
                (rd, k) not in paid
                and victim in missing
                and not wounds[victim][0]
                and not wounds[victim][3]
                and not wounds[victim][4],
                "unavailable patient or action",
            )
            paid.add((rd, k))
            if what == "aid":
                consistent(reach == z[4] <= 5, "unreachable patient")
                require(
                    take("medicine", victim) == z[1]
                    and z[2] == profile["skills"][12]
                    and z[3] == (z[1] + z[2] >= 10),
                    "medicine",
                )
                c["checks"] += 1
                if z[3]:
                    wounds[victim] = [0, 0, 0, False, True]
                    helped.add(victim)
            else:
                _, name, amount, life, feet, left = z
                consistent(
                    reach == feet <= (60 if name == "Healing Word" else 5), "bad reach"
                )
                if name == "Lay on Hands":
                    require(
                        lay[k] == amount + left and left >= 0 and amount > 0, "free lay"
                    )
                    lay[k] = left
                    c["lay"] += 1
                else:
                    cost = t, k, victim, name
                    require(fees[cost] == 1, "missing invoice")
                    fees[cost] -= 1
                    s = 4 if name == "Healing Word" else 8
                    require(
                        amount
                        == sum(take("care", victim, i, s) for i in (0, 1))
                        + profile["prime"],
                        "care roll",
                    )
                require(
                    min(side[victim]["max"], amount) == life and life > 0,
                    "inflated recovery",
                )
                wounds[victim] = [life, 0, 0, False, False]
                saved.add(victim)
                c["delivered"] += life
                c["bySubject"] += int(k == "seat" + str(road["slot"]))
        else:
            raise ValueError("unsupported treatment")
    require(not tape and not any(fees.values()), "unconsumed treatment")
    require(len(a["after"]) == len(set(v["id"] for v in a["after"])) == 4, "lost party")
    for w in a["after"]:
        k = w["id"]
        require(
            wounds[k] == [w[q] for q in ("hp", "failed", "passed", "dead", "stable")]
            and (w["slots"], w["lay"], w["point"]) == (balances[k], lay[k], pts[k])
            and all(w[q] == side[k][q] for q in ("hd", "ammo", "gear", "max")),
            "changed rescue balance",
        )
    dead = {k for k, v in wounds.items() if v[3]}
    require(
        not a["pending"]
        and set(a["dead"]) == dead
        and set(a["stable"])
        == {k for k, v in wounds.items() if v[4] and not v[0] and not v[3]}
        and set(a["awake"]) == {k for k, v in wounds.items() if v[0] > 0},
        "unresolved treatment",
    )
    require(
        len(missing)
        == len(helped)
        + len(saved)
        + c["natural"]
        + c["stabilizedSelf"]
        + len(dead & missing),
        "wrong survival denominator",
    )
    c["firstAid"] += len(helped)
    c["raised"] += len(saved)
    c["newLosses"] += len(dead & missing)
    c["allAwake"] += len(a["awake"]) == 4
    c["fourAlive"] += not dead
    c["allClear"] += not a["stable"] and not dead
    return c


def run():
    ledger = read(home / "den-ledger.json")
    require(
        not ledger["eligible"]
        and not ledger["quarantined"]
        and ledger["primary"] == "square",
        "incomplete chamber",
    )
    checks = {}
    stats = defaultdict(Counter)
    delta = defaultdict(Counter)
    conflict = {}
    for side, ref in [
        ("ranged", source),
        ("close", source / "history-first/near-travel"),
    ]:
        proofs = defaultdict(list)
        for j in range(572):
            road = json.loads(
                gzip.decompress((ref / "road-2" / f"{j}.gz").read_bytes())
            )["rows"]
            groups = {
                k: packet(home, k, side, j)
                for k in ("den-view", "den-talk", "den-rescue", "den-rescue-talk")
            }
            for tag, items in groups.items():
                require(len(items) == 8, "incomplete")
                proofs[tag].append([j, digest(items)])
            pairing = {m: {} for m in MODES}
            for i, q in enumerate(road):
                pairing[q["ruler"]][q["edition"], q["role"]] = i

            def audit(mode, k, i, road=road, groups=groups, side=side, j=j):
                prefix = side, k[0], mode, k[1]
                prev = None
                for label, tag in [
                    ("den-view", "den-rescue"),
                    ("den-talk", "den-rescue-talk"),
                ]:
                    try:
                        q = verify(road[i], groups[label][i], groups[tag][i])
                    except Exception:
                        print(side, j, i, tag, flush=True)
                        raise
                    for wave in (j // 286 + 1, "all"):
                        stats[prefix + (label, wave)].update(q)
                    if prev:
                        for metric in ("paused", "inCrisis", "allAwake", "fourAlive"):
                            delta[prefix + (metric,)][
                                str(int(prev[metric] > 0)) + str(int(q[metric] > 0))
                            ] += 1
                    prev = q

            result = choose(pairing, audit)
            if result["quarantined"]:
                conflict[str((side, j))] = result["quarantined"]
        for k, items in proofs.items():
            title = side + "-" + k
            mark = read(home / k / side / "ready.json")
            require(
                digest(items) == mark["proof"] and mark["starts"] == 572
                if "starts" in mark
                else digest(items) == mark["proof"]
                and (mark["first"], mark["last"]) == (0, 572),
                "unknown batch",
            )
            require(
                not mark["eligible"]
                and mark["printed"] == ledger["sources"]
                and mark["chamber"] == ("request" if k.endswith("talk") else "corners"),
                "other policy",
            )
            checks[title] = mark["proof"]
            if k in ("den-talk", "den-view"):
                require(checks[title] == ledger["observed"][title], "stale parent")
    out = dict(
        eligible=False,
        parent=digest(ledger),
        observed=checks,
        quarantined=conflict,
        primary="alternating" if conflict else "square",
        summary=[[*k, c] for k, c in stats.items()],
        changes=[[*k, c] for k, c in delta.items()],
    )
    for k, c in stats.items():
        if k[1:3] == ("XMM", "square") and k[-1] == "all":
            print(k, c)
    print(digest(out))
    (home / "halt-aid.json").write_bytes(encode(out))


if __name__ == "__main__":
    run()
