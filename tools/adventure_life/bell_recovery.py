"""Check the party's own recovery, single-participant contact and return location."""

import json
from collections import Counter

from strength.adventure.chain_catalog import require
from strength.adventure.cordon_grants import roll


def recovery(v, database, *, active):
    b = v["window"]
    stats = Counter()
    q = v["report"]["q"]
    accounts = {r["sourceId"]: r for r in database["selections"].values()}
    players = {e[0]: e[2] for e in b["roster"]}
    for payment in b["spells"]:
        t, by, target, spell, via, rank, grant = payment[:7]
        who, source, k = json.loads(grant)
        member = accounts[source]
        require(
            players[by] == source
            and who == by
            and json.loads(k)[-1] == spell
            and via in member["rules"][k]["families"],
            "wrong grant",
        )
        if by != "Bard":
            require(
                member["profile"]["cls"] == by,
                "replacement used another character's ability",
            )
            if via == "slot":
                require(spell in member["profile"]["known"], "unprepared ally")
            else:
                require(
                    via == "wish"
                    and "Wish" in member["profile"]["known"]
                    and rank <= 8,
                    "wrong peer payment",
                )
    procedures = [e for e in b["turns"] if e[2] == "recovery-cast"]
    if procedures:
        stats["allyCasts"] = len(procedures)
    for when, by, _, target, rank, rolled, gain in procedures:
        (event,) = [
            e for e in b["spells"] if e[0] == when and e[1] == by and e[2] == target
        ]
        require(b["hp"] == 0 and by != target, "aid before clearance")
        if by == "Paladin":
            require(
                event[3:6] == ["Cure Wounds", "slot", rank] and rank > 0, "wrong cure"
            )
            pos = b["order"].index(by)
            # The combat loop advances its RNG counter on exit. The subsequent
            # recovery loop uses a separate action tag and the next counter.
            # Validate elapsed time by initiative slot, never by this counter.
            require(when >= pos and (when - pos) % 6 == 0, "not the Paladin's turn")
            rd = 2 + (when - pos) // 6
            dice = [
                t
                for n, i, u, c, k, e, j, t in b["rolls"]
                if n == 8
                and i == rd
                and u == c == by
                and k == "touch-cure"
                and e == target
            ]
            require(
                len(dice) == 2 * rank
                and rolled == sum(dice) + accounts[players[by]]["profile"]["prime"],
                "wrong healing dice",
            )
        else:
            require(
                by == "Wizard"
                and rank == 9
                and event[3:6] == ["Heal", "wish", 6]
                and rolled == 70,
                "missing magical rescue",
            )
        expected = [when, target, "restored", event[3], 0, rolled, gain]
        require(
            expected in b["turns"] and gain == min(v["final"][target]["maxHp"], rolled),
            "uncredited heal",
        )
    personal = [e for e in v["seen"] if e["kind"] == "personal-short-rest"]
    hour = [e for e in v["seen"] if e["kind"] == "outer-short-rest"]
    require(len(hour) <= 1 and len(personal) == 4 * len(hour), "duplicated short rest")
    if active:
        admit = any(r[2] + 2 < v["final"][r[0]]["maxHp"] and r[9] for r in b["last"])
        should = bool(b["obtained"] and not b.get("stableReturn") and admit)
        require(bool(hour) == should, "unearned recovery window")
    if hour:
        require({e["id"] for e in personal} == set(players), "incomplete rest")
        if active:
            exit_time = next(
                e["at"]
                for e in v["seen"]
                if e["kind"] == "unreality-ejected" and e["plane"] == 2
            )
            require(hour[0]["at"] == exit_time + 12 + 3600, "wrong clock")
        for s in personal:
            who = s["id"]
            expected = [
                roll(q["seed"], s["faces"], "ritual-rest", who, n)
                for n in range(len(s["choices"]))
            ]
            require(
                expected == s["choices"]
                and s["at"] == hour[0]["at"]
                and s["after"][1] == v["final"][who]["hd"],
                "wrong rest dice",
            )
            if active:
                r = next(r for r in b["last"] if r[0] == who)
                require(
                    r[2] == s["was"][0] and r[9] == s["was"][1] and r[8] == s["was"][3],
                    "replaced patient at rest",
                )
    if not active:
        return stats
    stats["short"] = int(bool(hour))
    stats["lifeDice"] = sum(len(s["choices"]) for s in personal)
    stats["restHP"] = sum(s["after"][0] - s["was"][0] for s in personal)
    stats["single"] = int(bool(b.get("window", {}).get("single")))
    returned = [e for e in v["seen"] if e["kind"] == "safe-transfer"]
    require(len(returned) == int(bool(b.get("stableReturn"))), "wrong transfer record")
    if returned:
        (back,) = returned
        noncombat = [r[0] for r in b["last"] if r[2] == 0 and r[4] and not r[3]]
        require(
            b["stableReturn"] == back["party"]
            and noncombat == back["party"]["passengers"]
            and noncombat
            and set(back["members"]) == set(players)
            and v["report"]["stop"] == "waiting-at-mouth"
            and not v["report"]["entered"]
            and all(
                not v["final"][id]["hp"] and not v["final"][id]["dead"]
                for id in noncombat
            ),
            "false handover",
        )
    stats["atMouth"] = int(bool(returned))
    return stats
