"""Independent accounting from signed local initiative, journey and custody records."""

from collections import defaultdict
from hashlib import sha256

from .chain_catalog import require
from .validation import encode

NPC = {
    "Orc": 1,
    "Orog": 1,
    "Great Ulfe": -1,
    "Hill Giant": -1,
    "Ogre": -1,
    "Dire Wolf": 2,
    "Commoner": 0,
    "Dragonclaw": 3,
    "Red Wizard": 2,
    "Rath Modar": 3,
    "Severin": 1,
}
COUNT = {"1E": (18, 8), "3A": (26, 8), "pens": (5, 1), "temple": (11, 3)}


def check_order(q, arm, ledger):
    site = q["site"]
    require(
        [a["where"] for a in ledger]
        == (["pens", "temple"] if site == "3E" else [site]),
        "lost scene",
    )
    for a in ledger:
        place = a["where"]
        expected, groups = COUNT[place]
        rolls = a["rolls"]
        n = 3 if place == "temple" and q["window"] == "divided" else 4
        require(
            len(rolls) == len(set(k[0] for k in rolls)) == expected, "changed roster"
        )
        offsets = (2, 2, 2, 3) if site == "1E" else (3, 2, 2, 5)
        totals = []
        draws = {}
        for pool, i in [
            *((j + 1, 0) for j in range(n)),
            *((0, k) for k in range(expected)),
        ]:
            key = ["adventure/group/v1", site, q["seed"], place, "initiative", pool, i]
            word = int.from_bytes(sha256(encode(key)).digest()[:4], "little")
            draws[(pool, i)] = word
            if pool:
                totals.append([pool - 1, 1 + word * 20 // 2**32 + offsets[pool - 1]])
        require(
            a["draws"] == [[p, i, v] for (p, i), v in draws.items()],
            "shifted initiative stream",
        )
        first = {}
        for i, (actor, post, species, lead, face, bonus) in enumerate(rolls):
            source = actor if arm == "single" else (post, species)
            require(
                first.setdefault(source, (actor, 1 + draws[0, i] * 20 // 2**32))
                == (lead, face)
                and bonus == NPC[species],
                "wrong leader or modifier",
            )
            totals.append([16 + i, face + bonus])
        require(
            len(first) == (expected if arm == "single" else groups)
            and a["order"] == sorted(totals, key=lambda t: (-t[1], t[0])),
            "unpaid initiative",
        )


def gate(r):
    dead = sum(a[2] for a in r["final"])
    entry = {t[0] for t in r["crossed"] if 92.5 <= t[2] <= 100}
    require(
        len(r["final"]) == 4
        and dead == r["dead"]
        and entry <= {a[0] for a in r["final"]}
        and r["opened"] == (len(entry) == 4)
        and r["possible"] == (not dead and not r["out"])
        and (
            not r["out"]
            or r["opened"]
            and not dead
            and all(t[-1][0] <= 20 and (t[1] > 0 or t[3]) for t in r["final"])
        ),
        "early evacuation",
    )
    heals = [u for u in r["receipts"] if u[2] in ("Healing Word", "Cure Wounds")]
    restored = [e for e in r["health"] if e["action"] == "hp-restored"]
    require(
        len(restored) == len(heals) and all(a[-1] >= 1 for a in heals), "unfunded heal"
    )
    for d, m in zip(r["decision"], r["move"], strict=True):
        require(
            any(
                t == d["at"] and x == d["id"] and spell == "Healing Word"
                for t, x, spell, _ in heals
            )
            and any(
                a["actorId"] == d["patient"] and a["at"] == d["at"] for a in restored
            )
            and d["visible"]
            and any(d["remaining"])
            and d["at"] == m["at"]
            and m["id"] == d["id"]
            and m["to"] == d["until"] == 25
            and m["feet"] <= m["cost"] <= m["budget"],
            "unpaid look back",
        )
    return dict(
        entered=int(r["opened"]),
        escaped=int(r["out"]),
        pending=int(r["possible"]),
        deaths=dead,
        healerDead=int(next(t[2] for t in r["final"] if t[0] == "cleric")),
        healed=len(heals),
        word=sum(a[2] == "Healing Word" for a in heals),
        held=int(bool(r["decision"])),
        waits=len(r["decision"]),
        at=r["at"],
    )


def rite(r):
    require(
        r["attempt"] and r["entered"] == 96 and not r["gaps"] and r["escort"],
        "missing ritual state",
    )
    turns = defaultdict(list)
    for number, actor, second in r["attested"]:
        require(
            actor.startswith("wizard-")
            and 96 + 6 * (number - 1) <= second < 96 + 6 * number,
            "unknown officiant",
        )
        turns[number].append((actor, second))
    progress = miss = 0
    lost = end = None
    for i, t in enumerate(r["rounds"], 1):
        names = [k for k, z in turns[i]]
        require(
            i == t["round"]
            and not t["unknown"]
            and t["chants"] == names
            and len(set(names)) == len(names)
            and all(z <= t["at"] for k, z in turns[i]),
            "unpaid or early resolution",
        )
        if len(names) >= 5:
            miss = 0
            progress += 1
        else:
            miss += 1
            if miss >= 2:
                progress = 0
        if progress == 10:
            end = t["at"]
        if end is None and lost is None and t["potential"] < 5:
            lost = i
        require(
            (progress, miss, end is not None, lost is not None)
            == (t["progress"], t["inadequate"], t["summoned"], t["lost"]),
            "count before turn",
        )
    require(
        set(turns) == set(range(1, len(r["rounds"]) + 1))
        and end == r["atRite"]
        and r["parts"]["stop"] == (lost is not None)
        and len(r["steps"]) == 1
        and r["taken"] + 85 == r["steps"][0][0],
        "wrong admission",
    )
    path = r["steps"][0][2]
    require(path in (["main-exit"], ["crosscut"]), "unverified route")
    planned = r["taken"] + (91 if path == ["main-exit"] else 97)
    arrival = r["atGoal"]
    require(
        (arrival == planned if end is None or planned <= end else arrival is None)
        and r["parts"]["prisoners"] == (arrival is not None),
        "uncertified admission",
    )
    return dict(
        custody=r["taken"],
        arrival=arrival,
        planned=planned,
        finish=end,
        safe=int(arrival is not None),
        tie=int(planned == end),
        before=int(end is None or planned < end),
        paid=len(r["attested"]),
        stopped=int(lost is not None),
        disabledRound=lost,
        report=int(r["parts"]["reinforcement"]),
    )


def road(r):
    troops = r["forces"]
    require(
        len(troops) == 2 and all(not f["passed"] or not f["halted"] for f in troops),
        "wrong halt",
    )
    if "bodies" in r:
        people = {k: (dead, crossed) for k, hp, dead, at, crossed in r["bodies"]}
        for f in troops:
            stopped = all(people[id] == (True, None) for id in f["members"])
            require(
                stopped == f["halted"]
                and set(f["passed"])
                == {k for k in f["members"] if people[k][-1] is not None},
                "unverified exit line",
            )
    receipt = r["receipt"]
    if receipt:
        require(
            receipt["itemId"] == "d33-rift-map"
            and receipt["recipient"] == "camp-guide-01"
            and receipt["reliable"]
            and receipt["at"] <= r["at"]
            and r["opened"]
            and r["alive"]
            and [a[0] for a in r["changes"]][:2] == ["take", "drop"]
            and r["changes"][0][1] <= r["changes"][1][1] <= receipt["at"],
            "missing map exchange",
        )
    for d in r.get("orders", []):
        require(
            d["reason"] == "mapped camp plan"
            and d["at"] == 0
            or d["reason"] == "first stopped"
            and d["at"] == 4530
            and "force1" in d["signal"]
            and d["signal"] == d["known"],
            "hidden route",
        )
    for e in r.get("bumps", []):
        if e["action"] == "unseen-step":
            require(
                e["cost"] >= 1
                and e["spent"] <= e["budget"]
                and all(t[3] for t in e["unknown"]),
                "unpaid contact",
            )
    outcome = [
        "halted" if f["halted"] else "passed" if f["passed"] else "unresolved"
        for f in troops
    ]
    return dict(
        first=outcome[0],
        second=outcome[1],
        receipt=int(bool(receipt)),
        both=int(outcome == ["halted"] * 2),
        missing=int("unresolved" in outcome),
        received=receipt["at"] if receipt else None,
        dead=sum(t[2] for t in r["actors"]),
        wizardDead=int(r["actors"][0][2]),
        sent=r["sent"],
        reassigned=len(r.get("orders", [])),
        contact=sum(e["action"] == "unseen-step" for e in r.get("bumps", [])),
        lostSight=len(r.get("lost", [])),
        at=r["at"],
        reason=" / ".join(r["gaps"]),
    )
