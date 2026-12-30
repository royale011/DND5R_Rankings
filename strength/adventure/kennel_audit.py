"""Independent audit of the H3 continuation, including coincident initiative slots."""

from collections import Counter

from . import picket_audit as base
from .chain_catalog import read, require
from .cordon_grants import roll
from .validation import digest

DOGS = {"hound-1": (15, 11), "hound-2": (15, 9), "hound-3": (16, 10)}
RULES = {
    **{
        k: base.gate.SOURCES[k]
        for k in ("guards", "kennel", "features", "chief", "passage", "bridge", "pools", "hostage", "map")
    },
    "wolf": base.gate.crag.REFS["Wolf"],
    "former": ("adventure/adventure-lmop.json", "/adventureData/0/data/1/entries/10/entries/8"),
    "initiative": ("book/book-xphb.json", "/bookData/0/data/1/entries/16/entries/2/entries/2"),
    "influence": ("actions.json", "/action/27"),
    "hostility": ("variantrules.json", "/variantrule/129"),
}


def sources():
    data = {k: read(*v) for k, v in RULES.items()}
    dog = data["wolf"]
    require(
        dog["name"] == "Wolf"
        and dog["source"] == "MM"
        and dog["str"] == 12
        and dog["ac"][0]["ac"] == 13
        and dog["speed"]["walk"] == 40
        and dog["hp"]["average"] == 11
        and dog["dex"] == 15
        and "except a goblin" in str(data["former"])
        and "except a goblin" not in str(data["kennel"])
        and "any creature" in str(data["kennel"])
        and "in 2 rounds" in str(data["kennel"])
        and "Ripper" in str(data["chief"]),
        "changed animal or chapter",
    )
    return {k: {"ref": f"5etools-src/data/{s}#{t}", "sha256": digest(data[k])} for k, (s, t) in RULES.items()}


def check_bite(e, seed):
    def die(n, t, j=0):
        return roll(seed, n, "post-entry", "H3", "bite", e["id"], e["round"], e["target"], t, j)

    edge = int(e["adv"]) - int(e["dis"])
    pair = [die(20, "hit", n) for n in range(1 + abs(edge))]
    natural = (max if edge > 0 else min)(pair)
    crit = natural == 20
    hit = crit or natural != 1 and natural + 4 >= e["ac"]
    damage = 2 + sum(die(4, "harm", j) for j in range(4 if crit else 2)) if hit else 0
    save = die(20, "save") if hit and e["after"] > 0 else None
    require(
        e["edge"] == edge
        and pair == e["pair"]
        and hit == e["hit"]
        and crit == e["crit"]
        and e["amount"] == damage
        and e["save"] == save
        and (not e["shield"] or e["target"] == "wizard" and not crit)
        and e["adv"] == (bool(e["allies"]) or not e["seen"] or e["fallen"])
        and (e["visible"] or e["dis"]),
        "invalid bite",
    )


def trigger(w):
    a = w["operation"]["log"]
    return next(i for i, t in enumerate(a) if t.get("why") == "run")


def verify(original, x):
    q = x["q"]
    w = x["contact"]
    o = w["operation"]
    event = o["log"]
    p = o["pack"]
    seed = q["seed"]
    arm = q["kennel"]

    def die(n, *k):
        return roll(seed, n, "post-entry", "H3", *k)

    prior = original["contact"]
    first = trigger(prior)
    require(
        {k: v for k, v in q.items() if k not in ("kennel", "forced", "calmingFace")} == original["q"]
        and x["look"] == original["look"]
        and not x["rankEligible"]
        and w["party"] == prior["party"]
        and w["guards"] == prior["guards"]
        and w["at"] == prior["at"]
        and event[: first + 1] == prior["operation"]["log"][: first + 1],
        "changed before flight",
    )
    require(p["initiative"] == die(20, "initiative"), "changed initiative")
    players = {m["id"]: m["init"] for m in w["party"]}
    values = {
        **players,
        **{m["id"]: m["init"] for m in w["guards"]},
        **dict.fromkeys(DOGS, p["initiative"] + 2),
    }
    order = sorted(
        [k for k in base.IDS if k in players] + list(base.WATCH) + list(DOGS), key=lambda k: -values[k]
    )
    require(
        q["driver"] not in order
        and len(order) == 9
        and [i for i in order if i not in DOGS] == prior["actors"][:6],
        "new initiative order",
    )
    turns = {}
    used = 0
    for j, (rd, slot, actor, stamp) in enumerate(p["turns"]):
        if slot == 0:
            used = 0
        offset = max(0, used - 1) if actor in DOGS else used
        require(
            (rd, slot) == (1 + j // 9, j % 9)
            and order[slot] == actor
            and stamp == w["at"] + (rd - 1) * 6 + offset,
            "extra or displaced turn",
        )
        used += actor not in DOGS
        turns[rd, actor] = stamp
    require(w["actors"] == [r[2] for r in p["turns"] if r[2] not in DOGS], "lost actor")
    require(
        x["crew"][base.IDS.index(q["driver"])]
        == [q["driver"], *(x["look"]["body"][base.IDS.index(q["driver"])][i] for i in (0, 1, 3))],
        "driver reused",
    )
    charges = Counter()
    spells = Counter()
    ammo = Counter()
    free = set()
    single = set()
    applications = set()
    activation = None
    fight = None
    fallen = set()
    hold = False
    checks = 0
    chainRounds = set()
    hp = {**base.RANKS, **dict.fromkeys(DOGS, 11)}
    hand = 0
    last = w["at"]
    for i, e in enumerate(event):
        tag = e["type"]
        a = e.get("id")
        b = e.get("target")
        rd = e["round"]
        at = e["at"]
        require(at >= last and q["driver"] not in (a, b), "out-of-time or absent actor")
        last = at
        if tag in (
            "counter",
            "attack",
            "release",
            "move",
            "bite",
            "wolf-move",
            "warned",
            "retask",
            "dodge",
            "response",
            "decide",
            "uncover",
            "heal",
            "aid",
            "armor",
            "lit",
            "soothe",
            "disengage",
            "chain",
            "report",
            "caution",
            "rise",
            "get-up",
            "assign",
        ):
            require(turns.get((rd, a)) == at, "own turn")
        if (
            tag
            in ("soothe", "bite", "counter", "disengage", "lit", "aid", "release", "dodge", "wolf-retreat")
            or tag == "attack"
            and e["j"] == 0
        ):
            charges[rd, a, "main"] += 1
        if tag in ("dash", "armor", "heal") or tag == "move" and e.get("disengage"):
            charges[rd, a, "bonus"] += 1
        if tag in ("uncover", "pickup"):
            charges[rd, a, "item"] += 1
        if tag == "move" and e.get("dash"):
            charges[rd, a, "main"] += 1
        if tag == "counter":
            weapon = e["weapon"]
            if weapon in ("Sacred Flame", "Eldritch Blast", "Magic Missile", "Ray of Frost"):
                spells[at, a, weapon, int(weapon == "Magic Missile")] += 1
            if weapon == "Shortbow":
                ammo[a] += 1
            require(
                e["before"] == hp[b] > 0 and (b not in DOGS or b in free and e["ac"] == 13 + e["cover"]),
                "counter target",
            )
            hp[b] = max(0, hp[b] - e["amount"])
            if b in DOGS and not fight:
                fight = (rd, order.index(a), at, a, b)
        if tag in ("lit", "armor", "heal"):
            name = {"lit": "Light", "armor": "Armor of Agathys", "heal": "Healing Word"}[tag]
            spells[at, a, name, int(tag != "lit")] += 1
        if tag in ("attack", "bite") and e["shield"]:
            spells[at, "wizard", "Shield", 1] += 1
        if tag == "frost":
            hp[b] = max(0, hp[b] - 5)
        if tag == "bite":
            check_bite(e, seed)
            require(a in DOGS and e["locked"] == (a not in free), "unbound attacker")
            if e["goblin"]:
                require(
                    arm == "literal" and b in base.WATCH and e["before"] == hp[b] and e["ac"] == 13,
                    "wrong side",
                )
                hp[b] = max(0, hp[b] - e["amount"])
                require(e["after"] == hp[b], "unpaid animal damage")
            else:
                require(a in free and b in players, "chained attack outside room")
                if not fight:
                    fight = (rd, order.index(a), at, a, b)
        if tag == "fallen":
            # A lethal bite emits the fallen token inside its payment, just
            # before the completed bite receipt is logged.
            following = event[i + 1] if i + 1 < len(event) else {}
            lethal = (
                following.get("type") == "bite"
                and following["target"] == a
                and following["after"] == 0
                and following["at"] == at
            )
            require(a not in fallen and (hp[a] == 0 or lethal), "unconfirmed knockout")
            fallen.add(a)
        if tag == "witness" and e["witnessed"] and (e["down"] or arm == "fire"):
            applies = arm in ("bond", "guarded", "stand", "fire", "immediate", "loose") or (arm, a) in (
                ("keeperA", "watch-a"),
                ("keeperB", "watch-b"),
            )
            if applies and len(free) < 3 and activation is None:
                require(not e["down"] or a in fallen, "false loss")
                activation = (at, a)
        if tag == "goad":
            require(activation == (at, a) and a in base.WATCH, "wrong bond")
        if tag == "chain":
            checks += 1
            raw = die(20, "chains", checks)
            face = raw if "forced" not in q else 20 if checks in q["forced"] else 1
            dc = 10 if hold else 15
            hit = face + 1 >= dc
            require(
                activation
                and rd not in chainRounds
                and a == "hound-1"
                and e["visible"]
                and len(free) < 3
                and e["raw"] == raw
                and e["step"] == checks
                and e["die"] == face
                and e["pass"] == hit
                and e["dc"] == dc
                and e["free"] == (hold and hit),
                "chain phase or die",
            )
            chainRounds.add(rd)
            hold = hold or hit
            require(e["loose"] == hold, "wrong progress")
        if tag == "release":
            require(
                a in base.WATCH and not a in fallen and len(free) < 3 and "watch-chief" in fallen,
                "invalid hand release",
            )
            hand += 1
        if tag == "free":
            require(a not in free and a not in fallen and a in DOGS, "duplicate release")
            free.add(a)
            if e["why"] == "hand":
                require(
                    event[i - 2]["type"] == "release"
                    and event[i - 1]["type"] == "saw-key"
                    and event[i - 2]["at"] == at,
                    "unpaid release",
                )
                single.add(a)
            else:
                require(
                    e["why"] == "chains"
                    and rd in chainRounds
                    and any(v["type"] == "chain" and v["round"] == rd and v["free"] for v in event[:i]),
                    "chain held",
                )
        if tag == "saw-key":
            for k in e["viewers"]:
                applications.add((k, a))
        if tag == "retask":
            require(arm == "handler" and (a, b) in applications, "uninformed intervention")
        if tag == "soothe":
            require(
                arm == "placate"
                and not fight
                and e["view"]
                and e["d"] == (q["calmingFace"] if "calmingFace" in q else die(20, "soothe", a, "first"))
                and e["e"] == (q["calmingFace"] if "calmingFace" in q else die(20, "soothe", a, "second"))
                and e["pass"] == (min(e["d"], e["e"]) + e["mod"] >= 15),
                "unearned calm",
            )
    require(
        all(n == 1 for n in charges.values()) and Counter(tuple(t) for t in x["spent"]) == spells,
        "unpaid action or spell",
    )
    for j, (id, hpNow, dead, slots) in enumerate(x["crew"]):
        require(
            id == base.IDS[j]
            and sum(x["look"]["body"][j][3]) - sum(slots) == sum(t[3] for t in x["spent"] if t[1] == id),
            "slot mismatch",
        )
    for actor, key in (("wizard", "reserve"), ("rogue", "arrows")):
        if o["end"][key] is not None:
            require(x["look"]["stock"][key] - o["end"][key] == ammo[actor], "missing arrows")
    require(
        x["look"]["stock"]["kit"] - o["end"]["kit"]
        == sum(e.get("kit", False) for e in event if e["type"] == "aid"),
        "kit",
    )
    require(
        hp == {v["id"]: v["hp"] for v in o["end"]["enemies"] + p["end"]}
        and p["checks"] == checks
        and hand == len(single)
        and len(free) == p["released"]
        and {e["id"] for e in p["end"] if e["free"]} == free,
        "wrong final state",
    )
    require(
        bool(activation) == bool(p["provoked"])
        and ((not activation) or activation == (p["provoked"]["at"], p["provoked"]["victim"])),
        "lost provocation",
    )
    a = p["alarm"]
    b = p["arrival"]
    require(
        bool(fight) == bool(a) and bool(b) == (o["stop"] == "investigators"), "false combat or investigation"
    )
    if fight:
        require((a["rd"], a["order"], a["at"], a["id"], a["target"]) == fight, "wrong first combat")
        require(
            b
            and b["rd"] == a["rd"] + 2
            and b["order"] == a["order"]
            and b["at"] == a["at"] + 12
            and b["count"] == die(4, "investigators"),
            "timer ran ahead",
        )
    if o["stop"] == "controlled":
        require(
            all(e["hp"] == 0 for e in o["end"]["enemies"])
            and (not free or p["quell"])
            and any(t["hp"] > 0 and base.where(tuple(t["point"])) == "guards" for t in o["end"]["players"]),
            "no control",
        )
    if "forced" in q:
        require(all(0 < i <= checks for i in q["forced"]), "missing intervention")
