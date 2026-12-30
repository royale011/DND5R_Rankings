"""Observation, verified alternative and five-turn rendezvous for the same opening."""

from collections import Counter
from fractions import Fraction

from . import outpost_entry as gate
from . import outpost_trials as field
from .decision_trials import table
from .field_profiles import require
from .outpost_score import bounds
from .pursuit_audit import NORTH, SOUTH


def judge(g, tail):
    # Reaching a refuge is not a rule about having to remove the caster.
    loc = g["local"]
    good = all(not dead and (hp > 0 or stable) for hp, dead, stable in g["team"])
    home = all(z == NORTH for z in loc["sites"])
    crossed = good and all(z in (NORTH, SOUTH) for z in loc["sites"])
    mark = "Y" if crossed else "-"
    # No presumed escape if an awake opponent has access to the northern
    # point. No hit is required for a pursuer to be a continuing threat.
    if crossed and loc["embodied"]:
        mark = "?"
    if crossed and not home and loc["following"]:
        # A corner still under the iron golem's sword cannot be a refuge.
        # If the line is not yet in reach, retain an open bound.
        mark = (
            "-" if loc["approach"] >= 20 and loc["approach"] + 10 >= 20 + tail else "?"
        )

    def pack(code):
        return ("Y" if g["disabled"] else "-") + code + ("-" if g["mageFree"] else "Y")

    return pack(mark), pack(mark if home else "-"), pack("Y" if crossed else "-")


def raw(b):
    if "volley" in b:
        return ("???",) * 3
    return judge(b["goal"], b["q"]["tail"])


def witness(a, b):
    # Only an action already available at the same local decision, never
    # a different preparation, an earlier sacrifice or a rival's success.
    qa, qb = a["q"], b["q"]
    require(
        all(
            qa[k] == qb[k]
            for k in (
                "who",
                "grid",
                "seed",
                "gate",
                "clock",
                "initiative",
                "pillar",
                "tail",
                "chase",
                "narrow",
                "border",
            )
        )
        and qa["method"] in ("pair", "walk")
        and qb["method"] == "pair"
        and not qa.get("reserve")
        and not qb.get("reserve")
        and all(
            a[k] == b[k]
            for k in ("before", "epoch", "prefix", "begin", "initialEquipment")
        ),
        "incompatible preparations",
    )
    if a["orders"] == b["orders"]:
        require(raw(a) == raw(b), "unexplained branch")
        return False
    pair = next(((x, y) for x, y in zip(a["orders"], b["orders"]) if x != y), None)
    if pair is None:
        return False
    x, y = pair
    if x[:2] != y[:2] or y[3] not in (
        "corner-pair",
        "withdraw-disengage",
        "life-dodge",
    ):
        return False
    t, owner = x[:2]

    def lead(v):
        n = next(
            i
            for i, e in enumerate(v["effects"])
            if e["type"] == "initiative-dice" and e["round"] == t and e["id"] == owner
        )
        return v["effects"][:n]

    require(lead(a) == lead(b), "changed earlier attack")
    old, new = raw(a)[0], raw(b)[0]
    # Unchanged prior orders, verified same or stronger outcome on each
    # other objective. No substitution for injury, expenditure or time.
    return new[1] == "Y" and all(old[k] != "Y" or new[k] == "Y" for k in (0, 2))


def before_contact(b):
    # Diagnostic only. No late walk, heal, reaction, refill or guessed
    # initiative. The party has reached both local ends. The question is
    # whether the next unopposed cast counts as evidence of safety now.
    if raw(b)[0][1] != "?" or "volley" in b:
        return False
    g = b["goal"]
    loc = g["local"]
    if loc["embodied"] or not loc["following"] or loc["sites"][3] != NORTH:
        return False
    end = b["withdrawal"]["deadline"]
    if b["post"]["meeting"] != b["epoch"] + end:
        return False
    ring = b["q"]["initiative"]
    left = {
        i
        for i, z in zip(
            ("wizard", "cleric", "warlock", "rogue"), loc["sites"], strict=True
        )
        if z == SOUTH
    }
    if not left:
        return False
    departures = [
        e for e in b["withdrawal"]["arrivals"] if e["at"] == end and e["from"] == SOUTH
    ]
    if left != {r["id"] for r in departures}:
        return False
    keys = {v["actionId"] for v in departures}
    for k in keys:
        order = next((v for v in b["orders"] if v[2] == k), None)
        if (
            not order
            or order[3] not in ("corner-pair", "linked-return")
            or ring.index(order[1]) >= ring.index("ordinary-shell")
        ):
            return False
        if not any(v[0] == k and v[2] == end and v[3] >= 4 for v in b["paid"]):
            return False
    return not any(
        v[0] * 6 >= end and v[2] not in keys for v in b["orders"]
    ) and not any(
        e["at"] >= end
        and e["type"]
        in (
            "pursuit",
            "opportunity-attack",
            "north",
            "death-roll",
            "death-aura",
            "aid-heal",
        )
        for e in b["effects"]
    )


def classify(b, peers):
    actual, rally, cross = raw(b)
    proof = ""
    if actual[1] != "Y" and "volley" not in b:
        for label, r in peers:
            if witness(b, r):
                proof = label
                break
    certified = actual[0] + "Y" + actual[2] if proof else actual
    return {
        "actual": actual,
        "verified": certified,
        "next": actual[0] + "Y" + actual[2] if before_contact(b) else actual,
        "rally": rally,
        "crossed": cross,
    }, proof


def metrics(b):
    if "volley" in b:
        z = b["volley"]
        return Counter(
            alarm=1,
            arrows=len(b["prefix"]["shots"]),
            burns=sum(x["slotSpent"] for x in z["log"]),
            fall=sum(not a[2] for a in z["after"]),
            stoppedAtDoor=sum(v[3] for v in z["after"]),
            standing=int(all(a[2] > 0 for a in z["after"])),
        )
    rows = b["effects"]

    def of(kind):
        return [v for v in rows if v["type"] == kind]

    pursuit = of("pursuit")
    casts = of("north")
    party = b["end"]
    goal = b["goal"]
    stopped = goal["disabled"]
    exposed = goal["local"]
    spent = Counter(s for _, i, _, _, s in b["paid"] if i != "Trobriand")
    attempts = [o for o in b["orders"] if o[3] == "linked-return"]
    counter = {r[0]: r[2] for r in b["reactions"]}
    interrupted = sum(counter.get(o[2]) == "countered" for o in attempts)
    missed = sum(
        o[2] not in counter
        and any(
            c["channel"] == "reaction" and c["turn"]["ownRound"] == o[0] - 1
            for c in b["expenditure"]
        )
        for o in attempts
    )
    extraction = [
        (t, i, target)
        for t, i, _, act, target, _ in b["orders"]
        if act == "corner-pair"
    ]
    return Counter(
        resolved=1,
        firstFree=int(before_contact(b)),
        openEnd=int(b["stop"] == "observation-limit"),
        arrows=len(b["prefix"]["shots"]),
        admission=b["epoch"],
        elapsed=b["at"],
        disabled=int(stopped),
        denied=int(not goal["mageFree"]),
        ordinary=int(bool(pursuit)),
        contact=int(any(e.get("strike") for e in pursuit)),
        north=int(bool(casts)),
        blight=sum(bool(e["rank"]) for e in casts),
        northDown=sum(
            t["before"]["hp"] > 0 and t["after"]["hp"] == 0
            for e in casts
            if e["effect"]
            for t in e["effect"]["targets"]
        ),
        strikes=sum(len(e["attacks"]) for e in pursuit),
        leaveHits=len(of("opportunity-attack")),
        selfDead=int(party[1][3]),
        peerDead=sum(v[3] for i, v in enumerate(party) if i != 1),
        fatalities=int(any(v[3] for v in party)),
        hurt=sum(v[2] == 0 and not v[3] for v in party),
        paidDoors=spent["Dimension Door"],
        paidTeleport=spent["Teleport"],
        teleportAttempts=len(attempts),
        counteredTeleport=interrupted,
        priorReaction=missed,
        secondFerried=int(
            any(i == "warlock" and target == "cleric" for t, i, target in extraction)
        ),
        wizardFerried=int(
            any(i == "warlock" and target == "wizard" for t, i, target in extraction)
        ),
        warlockLeft=party[2][7][4],
        warlockDispel=sum(
            o[1] == "warlock" and o[3] == "dispel-pillar" for o in b["orders"]
        ),
        emergency=len(of("aid-heal")) + len(of("lay")),
        endApart=int(b["post"]["meeting"] is None),
        sameRoom=int(all(k == NORTH for k in exposed["sites"])),
        stillShell=int(exposed["spirit"] == "shell"),
        eligible=int(raw(b)[0][1] == "Y"),
        unknown=int(raw(b)[0][1] == "?"),
        crossed=int(raw(b)[2][1] == "Y"),
        stress=int(raw(b)[1][1] == "Y"),
    )


def classify_all(data):
    records = {}
    for (w, gate0, method, opt, mode, k), b in data.items():
        peers = []
        if gate0 == "two" and (
            (method == "walk" and opt in ("west", "east"))
            or (method == "pair" and opt == "west")
        ):
            if method == "walk" and (w, "two", "pair", opt, mode, k) in data:
                peers.append(("passenger", data[w, "two", "pair", opt, mode, k]))
            if opt == "west" and method == "pair":
                peers.append(("disengage", data[w, "two", "pair", "step", mode, k]))
        masks, proof = classify(b, peers)
        records[w, gate0, method, opt, mode, k] = masks, proof, metrics(b)
    return records


def group(mask, measure):
    values = [bounds(k[0][measure]) for k in mask]
    return [Fraction(sum(side), 2 * len(mask)) for side in zip(*values, strict=True)]


def display(x):
    return f"{float(x):.5f}"


def summaries(records):
    headers = ["class", "gate", "method", "condition", "grid"]
    teams = [[*headers, "panel", "n"]]
    net = [
        [
            *headers,
            "panel",
            "n",
            "measure",
            "low",
            "high",
            "refLow",
            "refHigh",
            "netLow",
            "netHigh",
            "selfSaved",
            "peersSaved",
        ]
    ]
    pairs = [
        [*headers, "panel", "seed", "measure", "goals", "refGoals", "proof", "refProof"]
    ]
    fields = sorted(set().union(*(v[2].keys() for v in records.values())))
    teams[0].extend([*fields, "verifiedByReplay"])
    for key in sorted({k[:-1] for k in records}):
        w = key[0]
        for panel, starts in [
            ("1", gate.STARTS[:1]),
            ("2", gate.STARTS[1:]),
            ("all", gate.STARTS),
        ]:
            seeds = [t + j for t in starts for j in range(field.N)]
            team = [records[*key, i] for i in seeds]
            total = sum((v[2] for v in team), Counter())
            teams.append(
                [
                    *key,
                    panel,
                    len(team),
                    *[total[f] for f in fields],
                    sum(bool(v[1]) for v in team),
                ]
            )
            if w == "Ref":
                continue
            ref = [records["Ref", *key[1:], i] for i in seeds]
            for measure in team[0][0]:
                if panel != "all" and measure != "crossed":
                    for seed, left, right in zip(seeds, team, ref, strict=True):
                        pairs.append(
                            [
                                *key,
                                panel,
                                seed,
                                measure,
                                left[0][measure],
                                right[0][measure],
                                left[1],
                                right[1],
                            ]
                        )
                a, b = group(team, measure)
                c, d = group(ref, measure)
                living = ["", ""]
                if total["resolved"] == len(team) and all(
                    v[2]["resolved"] for v in ref
                ):
                    living = [
                        sum(y[2][z] - x[2][z] for x, y in zip(team, ref, strict=True))
                        for z in ("selfDead", "peerDead")
                    ]
                net.append(
                    [
                        *key,
                        panel,
                        len(team),
                        measure,
                        *map(display, (a, b, c, d, a - d, b - c)),
                        *living,
                    ]
                )
    return {"teams.csv": table(teams), "net.csv": table(net), "pairs.csv": table(pairs)}
