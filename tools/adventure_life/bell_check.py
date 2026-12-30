"""Causal boundaries and episode-level receipts for the paired Chapter 11 departure.
No missing actor, incomplete route, or alternate ruling can become an extra vote.
"""

from __future__ import annotations

import gzip
import json
import os
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

from bell_ledger import reconcile
from bell_recovery import recovery
from history_forms import BASE, LIFE

from strength.adventure.chain_catalog import require
from strength.adventure.cordon_grants import roll
from strength.adventure.validation import digest, encode, verify_bundle

root = Path(os.environ["PHASE"])
parties = ("Wizard", "Bard", "Paladin", "Rogue")


def read(p):
    return json.loads(p.read_bytes())


def actor(v, i):
    return v["roster"][i][1]


def check(v, q, mode, plan, database, *, later=False):
    r = v["report"]
    t = v["tags"]
    results = v["seen"]
    b = v["window"]
    req = r["q"]
    key = t["seatPick"]
    live = key != "Ref:20:0:0:0:0"
    unit = database["selections"].get(key, database["control"])
    identity = unit["identity"]
    require(
        {k: req[k] for k in q} == q
        and r["rankEligible"] is False
        and mode == t["mode"]
        and t["edition"] == req["edition"]
        and t["behind"] == req["behind"]
        and req["seatPick"] == key,
        "different case",
    )
    require(
        [e[0] for e in v["roster"]] == list(parties)
        and actor(v, 1) == unit["profile"]["cls"]
        and unit["profile"]["hp"] == v["roster"][1][2],
        "seat changed",
    )
    require(live == (identity in (LIFE, BASE)), "substitution")
    h = next(
        (
            e
            for e in plan
            if (e["id"] if live or e["name"] != "Ref" else "Ref") == v["id"]
        ),
        None,
    )
    require(h and h["name"] == identity, "family")
    mass = F(h["portion"])
    if live:
        require(h["source"]["ordinary"]["key"] == key, "wrong physical archetype")
    else:
        require(t["behind"] == 0, "control history")

    def observations(z):
        return [n for n in results if n["kind"] == z]

    marker = observations("unreality-ejected")
    touches = observations("touched")
    raw = [n for n in observations("expended") if n["claim"] != "chime-use"]
    require(
        [e["plane"] for e in marker] == q["order"][: len(marker)]
        and len(marker) == len(raw) == len(touches),
        "missing contact or payment",
    )
    spent = Counter()
    wand = 2
    for target, action, done in zip(touches, raw, marker, strict=True):
        name = action["id"]
        require(
            target["plane"] == done["plane"]
            and target["at"] <= action["at"] == done["at"]
            and action["remaining"] == action["before"] - 1,
            "unpaid ejection",
        )
        if action["claim"] == "eligible-slot":
            level = action["cost"]["rank"]
            require(
                7 <= level <= 9
                and name in ("Bard", "Wizard")
                and (name != "Bard" or live),
                "slot eligibility",
            )
            spent["raw"] += 1
        else:
            require(
                name == "Paladin"
                and action["claim"] == "rod-charge"
                and wand == action["before"] > 0,
                "wrong rod",
            )
            wand -= 1
            spent["rod"] += 1
    require(wand == r["rod"], "lost rod")
    ch = observations("chime-resolution")
    require(
        int(r["won"]) == int(r["done"] == 1)
        and len(ch) == int(r["uses"] == 0)
        and ch == ([r["ch"]] if r["ch"] else []),
        "ritual",
    )
    if r["entered"]:
        require(len(marker) == 3 and bool(v["final"]), "early encounter")
    if r["won"]:
        (a,) = ch
        require(mode == "chapter" or a["before"] == 0, "ignored resistance")
        require(
            a["outcome"] == "ritual-ended"
            and 1 <= a["hp"] <= 50
            and len(marker) == 3
            and r["entered"]
            and a["at"] > marker[-1]["at"],
            "unearned victory",
        )
    health = Counter()
    health["started"] = 1
    health["balcony"] = int(bool(b))
    health["double"] = int(bool(b and b.get("outcome") in ("destroyed", "stunned")))
    health["fit"] = int(bool(b and b.get("obtained")))
    health["entered"] = int(r["entered"])
    health["ended"] = int(r["won"])
    health["stable"] = int(r["stop"] == "balcony-unresolved")
    health["closed"] = int(not r["won"] and r["stop"] == "no-acting-party")
    health["deaths"] = sum(bool(p["dead"]) for p in v["final"].values())
    health["downFinal"] = sum(p["hp"] == 0 for p in v["final"].values())
    health["playerHostDown"] = int(bool(v["final"]["Bard"]["hp"] == 0))
    health["stun"] = int(bool(b and b.get("outcome") == "stunned"))
    health["destroyed"] = int(bool(b and b.get("outcome") == "destroyed"))
    health["touchLost"] = health["double"] - health["fit"]
    health["chime"] = int(r["uses"] == 0)
    health["eligibleSlot"] = spent["raw"]
    health["unhelpful"] = 0
    require(
        health["entered"] <= health["fit"] <= health["double"] <= health["balcony"],
        "chronology",
    )
    grace = t["behind"]
    sources = {x[0]: x[2] for x in b["roster"]} if b else {}
    if b:
        require(
            sources["Bard"] == unit["sourceId"]
            and b["order"]
            and b["end"] >= b["start"],
            "source",
        )
        require(len(b["rolls"]) > 4 and len(b["turns"]) > 0, "missing combat evidence")
        for n, rd, current, who, label, other, k, val in b["rolls"]:
            require(
                val
                == roll(q["seed"], n, "balcony-v1", rd, current, who, label, other, k),
                "wrong event stream",
            )
        lost = any(
            z[1] == "Neverember"
            and z[2] in ("blade", "orb")
            and len(z) == 8
            and z[3] in parties
            and z[6] == 0
            for z in b["turns"]
        )
        health["firstDown"] = int(lost)
        health["actualCare"] = int(
            any(z[2] == "restored" and z[4] == 0 and z[6] > 0 for z in b["turns"])
        )
        health["everDown"] = int(
            lost
            or any(
                e["kind"] == "injury" and e["before"] > 0 and e["hp"] == 0
                for e in results
            )
        )
        health["priestDown"] = int(
            any(
                z[1] == "Neverember"
                and z[2] in ("blade", "orb")
                and z[3] == "Bard"
                and z[6] == 0
                for z in b["turns"]
            )
        )
        health["knightMoves"] = sum(
            z[1] == "Neverember" and z[2] == "legendary" for z in b["turns"]
        )
        health["revive"] = int(any(e[2] == "revived" for e in b["turns"]))
        start, end = b["first"], b["last"]
        require(
            start[1][1] == unit["profile"]["cls"]
            and (not live or bool(start[1][8]) == (t["behind"] == 0)),
            "history mismatch",
        )
        slots = {r[0]: list(r[5]) for r in start}
        require(len(slots) == 4, "missing member")
        earlier = 0
        actions = set()
        # Healing can follow an earlier Smite by the same caster. Reconstruct
        # the actual ordered account instead of replaying the two tables in blocks.
        uses = [(v[0], "cast", v) for v in b["spells"]]
        uses.extend((v[0], "smite", v) for v in b["turns"] if v[2] == "smite")
        free_used = False
        for tick, kind, bill in sorted(uses, key=lambda row: row[0]):
            if kind == "smite":
                _, by, _, rank, free, pre, post, _ = bill
                require(
                    earlier <= tick <= b["end"] - b["start"]
                    and by == "Paladin"
                    and 1 <= rank <= len(pre)
                    and (not free or (not free_used and rank == 1))
                    and (free or pre[rank - 1] > 0)
                    and slots[by] == pre
                    and post
                    == [n - int(not free and j == rank - 1) for j, n in enumerate(pre)]
                    and (tick, by, False) not in actions,
                    "smite",
                )
                earlier = tick
                free_used |= free
                slots[by] = post
                actions.add((tick, by, False))
                continue
            offset, by, dest, spell, via, level, tag, prev, now, prior, after = bill
            require(0 <= offset <= b["end"] - b["start"] and offset >= earlier, "clock")
            earlier = offset
            who, origin, basis = json.loads(tag)
            require(
                by == who
                and origin == sources[who]
                and slots[by] == prev
                and (offset, by, spell == "Shield") not in actions,
                (
                    "wrong actor/payment",
                    q["seed"],
                    key,
                    offset,
                    who,
                    origin == sources.get(who),
                    by,
                    slots[by],
                    prev,
                    via,
                    spell,
                    (offset, by, via) in actions,
                ),
            )
            if spell == "Shield":
                require(
                    any(
                        x[0] == offset
                        and x[1] == "Neverember"
                        and x[2] in ("miss", "blade")
                        and x[3] == by
                        for x in b["turns"]
                    ),
                    "no incoming attack",
                )
                if (offset, by, False) in actions:
                    at = [x[2] for x in b["turns"] if x[0] == offset]
                    require(
                        "spell" in at
                        and "legendary" in at
                        and at.index("spell") < at.index("legendary"),
                        "reaction before end of turn",
                    )
            actions.add((offset, by, spell == "Shield"))
            if by == "Bard":
                require(
                    live
                    and basis in unit["rules"]
                    and via in unit["rules"][basis]["families"]
                    and unit["rules"][basis]["printRef"]["sourceId"].endswith(
                        unit["rules"][basis]["printRef"]["pointer"]
                    ),
                    "unowned grant",
                )
                require(
                    json.loads(basis)[-1] == spell and grace == prior,
                    "wrong spell or charge",
                )
            if via == "intervention" or via == "grand":
                require(
                    not grace
                    and by == "Bard"
                    and prev == now
                    and 0 == prior
                    and (2 <= after <= 8 if via == "grand" else after == 1),
                    "spent twice",
                )
                grace = after
                health[via] += 1
            elif via in ("slot", "wish"):
                k = 8 if via == "wish" else level - 1
                require(
                    prev[k] > 0
                    and now == [n - int(j == k) for j, n in enumerate(prev)],
                    "unpaid slot",
                )
                slots[by] = now
                if via == "wish":
                    health["peerWish"] += 1
            else:
                raise ValueError(via)
        for e in b["turns"]:
            if e[2] == "lay":
                require(e[1] == "Paladin" and e[4] > e[5] >= 0, "unowned healing")
        require(slots == {r[0]: r[5] for r in end}, "balcony balance")
        if b.get("window"):
            a = b["window"]
            require(
                len([r for r in b["spells"] if r[3] == "Power Word Stun"]) == 1
                and 0 < a["hp"] <= 99
                and a["rd"] >= 2,
                "no observed bloodied threshold",
            )
            same = bool(a.get("single"))
            require(
                a["at"] < a["contactAt"]
                and a["payAt"] < a["deadline"]
                and (
                    later and a["touch"] == a["payer"] and a["contactAt"] == a["payAt"]
                    if same
                    else a["touch"] != a["payer"] and a["contactAt"] < a["payAt"]
                ),
                "no time",
            )
            hit = next(r for r in touches if r["plane"] == 2)
            pay = raw[touches.index(hit)]
            require(
                hit["id"] == a["touch"]
                and hit["at"] == a["contactAt"] + int(not same)
                and pay["at"] == a["payAt"] + 1 <= a["deadline"]
                and pay["id"] == a["payer"],
                "stun expired",
            )
    for s in observations("personal-short-rest"):
        old, after = s["was"], s["after"]
        dice = s["choices"]
        require(
            old[-1] == after[-1]
            and old[1] - after[1] == len(dice)
            and all(1 <= x <= s["faces"] for x in dice),
            "rest payment",
        )
        cap = next(row[2] for row in v["roster"] if row[0] == s["id"])
        require(
            after[0] == min(cap, old[0] + sum(max(1, t + s["mod"]) for t in dice)),
            "rest HP",
        )
    seen = Counter()
    blockedOnce = set()
    for z in results:
        if z["kind"] == "companion-touch":
            require(
                z["id"] == "Paladin"
                and z["old"] - z["amount"] == z["pool"] >= 0
                and z["left"] == z["hp"] + (0 if z["barred"] else z["amount"]),
                "paladin resources",
            )
            health["partnerTouches"] += 1
            health["blockedHealing"] += int(z["barred"])
            if z["barred"] and z["k"] in blockedOnce:
                health["unhelpful"] += 1
            if z["barred"]:
                blockedOnce.add(z["k"])
            elif z["left"] > z["hp"]:
                blockedOnce.discard(z["k"])
        if z["kind"] not in ("field-care", "denied-care"):
            continue
        action = z["care"]
        require(live and z["id"] == "Bard", "substitute received cleric authority")
        route = action["route"]
        if route != "channel":
            who, origin, key = json.loads(action["grant"])
            require(
                who == "Bard"
                and origin == unit["sourceId"]
                and route in unit["rules"][key]["families"]
                and json.loads(key)[-1] == action["name"],
                "cleric grant",
            )
            k = action["rank"] if route == "slot" else 0
            seen[who, z["at"] - 1, action["name"], k] += 1
            if route in ("grand", "intervention"):
                require(not grace, "duplicate spend")
                grace = (
                    1
                    if route == "intervention"
                    else sum(
                        next(
                            record["rolls"]
                            for record in results
                            if record["kind"] == "long-cooldown"
                        )
                    )
                )
                health[route] += 1
        if z["kind"] == "denied-care":
            health["interrupted"] += 1
            continue
        require(
            (z["previous"] - z["left"]) == int(route == "channel") and z["left"] >= 0,
            "channel payment",
        )
        if action["name"] == "Preserve Life":
            require(identity == LIFE, "wrong subclass")
        for k, prior, amount, after, reason, blocked in z["credits"]:
            maximum = next(r[2] for r in v["roster"] if r[0] == k)
            require(
                after == (prior if blocked else min(maximum, prior + amount)),
                "healing after wound",
            )
            if reason == "Preserve Life":
                require(after <= maximum // 2, "over half")
            if reason == "Blessed Healer":
                require(identity == LIFE and route == "slot", "wrong slot")
            health["fieldGain"] += after - prior
            health["blockedHealing"] += int(blocked)
            if blocked and k in blockedOnce:
                health["unhelpful"] += 1
            if blocked:
                blockedOnce.add(k)
            elif after > prior:
                blockedOnce.discard(k)
            if prior == 0 and after:
                health["raised"] += 1
    require(
        seen
        == Counter((u, t, s, k) for u, t, aid, k, s, n in r["pay"] if aid == "bandage"),
        "missing actual healing",
    )
    require(health["grand"] + health["intervention"] <= 1, "reused Divine Intervention")
    dues = [n for n in results if n["kind"] == "long-cooldown"]
    require(len(dues) == health["grand"], "missing roll")
    if dues:
        faces = dues[0]["rolls"]
        require(
            faces
            == [
                roll(q["seed"], 4, "4E", "Bard", "intervention-cost", k)
                for k in range(2)
            ],
            "wrong duration",
        )
        grace = sum(faces)
    if live:
        require(
            v["final"]["Bard"]["diLongRests"] == grace
            and bool(v["final"]["Bard"]["di"]) == (grace == 0),
            "cooldown disappeared",
        )
        health["held"] = int(t["behind"] == 0 and not grace)
    health.update(reconcile(v))
    health.update(recovery(v, database, active=later))
    health["forecast"] = int(bool(observations("foresight-paid")))
    health["palPool"] = v["final"]["Paladin"]["resources"]["lay"]
    health["spentByWitness"] = int(health["grand"] + health["intervention"] > 0)
    health["siteBooked"] = (
        int(any(a[4] in ("grand", "intervention") for a in b["spells"])) if b else 0
    )
    health["crisisFinal"] = int(
        any(e["kind"] == "injury" and e["before"] and e["hp"] == 0 for e in results)
    )
    if b and "grid" in b:
        health["checkedSteps"] = b["grid"]["reads"]
        health["differentStep"] = b["grid"]["changed"]
    if r["ch"]:
        item = r["ch"]
        require(
            item["policy"] == mode
            and item["before"] - item["spend"] == item["legendaryRemaining"]
            and (
                item["hp"] > 50
                or bool(item["spend"]) == bool(mode == "strict" and item["before"])
            ),
            "resistance record",
        )
    return identity, mass, health


def run(path, version, mode, stop):
    plan = read(root / "permissions.json")["cards"]
    requests = read(root / "bell/cases.json")
    program = read(root / version / "made.json")[mode]
    bundle = root / version / program
    verify_bundle(bundle, program)
    database = read(bundle / "packet.json")
    pending = set()
    for row in read(root / "bell/cases.json"):
        require(row["seed"] not in pending, "duplicate opening")
        pending.add(row["seed"])
    labels = set()
    scope = defaultdict(Counter)
    traces = []
    counts = Counter()
    paired = defaultdict(Counter)
    for j in range(stop):
        z = json.loads(gzip.decompress((root / path / f"{j}.gz").read_bytes()))
        require(len(z) == 25, "wrong count")
        per = defaultdict(Counter)
        seen = set()
        for row in z:
            name, w, stats = check(
                row,
                requests[j],
                mode,
                plan,
                database,
                later=version in ("check-g", "check-h", "check-i"),
            )
            tag = row["tags"]
            require(
                all(
                    row["report"]["q"].get(c, tag[c]) == tag[c]
                    for c in ("contactPlan", "ruler", "edition")
                ),
                "changed request",
            )
            labels.add((tag["ruler"], tag["edition"], tag["contactPlan"]))
            key = (name, row["tags"]["behind"])
            seat = key + (row["id"],)
            require(seat not in seen, "duplicate")
            seen.add(seat)
            for k, t in stats.items():
                per[key][k] += t * w
            traces.append([j, seat, digest(row)])
            counts.update(stats)
        require(
            len(labels) == 1
            and set(per) == {(BASE, 0), (BASE, 1), (LIFE, 0), (LIFE, 1), ("Ref", 0)},
            "missing condition",
        )
        for k, nums in per.items():
            require(nums["started"] == 1, "lost opening")
            for week in ("all", "a" if j < 72 else "b"):
                scope[k + (week,)].update(nums)
        for who in (BASE, LIFE):
            ready = per[who, 0]
            wait = per[who, 1]
            other = per["Ref", 0]
            for title, b in (("cooling", wait), ("reference", other)):
                a = paired[who, title]
                a["differentEntry"] += int(ready["entered"] != b["entered"])
                a["differentEnd"] += int(ready["ended"] != b["ended"])
                a["moreWins"] += max(F(0), ready["ended"] - b["ended"])
                a["fewerWins"] += max(F(0), b["ended"] - ready["ended"])
    rows = [[list(k), {n: str(v) for n, v in s.items()}] for k, s in scope.items()]
    for (name, delay, wave), s in scope.items():
        if wave == "all":
            print(
                name,
                delay,
                *(
                    round(float(s[k]), 3)
                    for k in (
                        "started",
                        "destroyed",
                        "stun",
                        "firstDown",
                        "fit",
                        "entered",
                        "ended",
                        "grand",
                        "intervention",
                        "peerWish",
                        "held",
                        "deaths",
                        "blockedHealing",
                    )
                ),
            )
    if stop == len(requests):
        result = dict(
            conditions=list(next(iter(labels))),
            results=rows,
            pairs=[
                [list(k), {n: str(v) for n, v in s.items()}] for k, s in paired.items()
            ],
            source=program,
            scope=counts,
            trace=digest(traces),
            rankEligible=False,
        )
        (root / (path + "-audit.json")).write_bytes(encode(result))
        print("checked", len(traces), digest(result))


if __name__ == "__main__":
    run(*sys.argv[1:4], int(sys.argv[4]))
