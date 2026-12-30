"""Recompute 2E sight, durations, damage and payments from the native event stream."""

from collections import Counter
from fractions import Fraction

from . import friendly_check as base
from . import friendly_grid as mesh
from . import grid_policy
from . import sentinel_check as prior
from .chain_catalog import require
from .cloud_trial import CONTACT

PC = ("wizard", "cleric", "warlock", "rogue")
SLOTS = [4, 3, 3, 3, 3, 1]


def selected(v, kind):
    return [e for e in v["fog"] if e["kind"] == "fog-" + kind]


def sight(a, b, c):
    """Projection clamped to a sight segment in the same horizontal slice as the sphere."""
    if c is None:
        return True
    x, y = a[:2]
    dx, dy = b[0] - x, b[1] - y
    u, w = c[0] - x, c[1] - y
    dot = int(2 * (dx * u + dy * w))
    t = max(0, min(1, Fraction(dot, 2 * (dx * dx + dy * dy or 1))))
    return (u - dx * t) ** 2 + (w - dy * t) ** 2 + 6.25 > 400


def cells(a, b):
    require(
        len(a) == len(b) == 3
        and a[2] == b[2] == 0
        and all(x % 5 == 0 for x in [*a, *b]),
        "not local cells",
    )
    return sorted(abs(a[i] - b[i]) for i in (0, 1))


def span(mode, a, b):
    short, long = cells(a, b)
    return long + 5 * (short // 10) if mode == "alternating" else long


def geometry(mode, key, v):
    same = grid_policy.consistent
    require(mode == v["q"]["lane"], "different ruler")
    carry = {}
    used = Counter()
    rows = selected(v, "sight")
    for e in rows:
        pts = e["positions"]
        c = e["centre"]
        for g in e["eyes"]:
            same(
                [h for h in PC if sight(pts[g], pts[h], c)] == e["visibleTo"][g],
                "through fog",
            )
        same(
            all(
                sight(pts[g], pts[e["host"]], c)
                and span(mode, pts[g], pts[e["host"]]) <= 60
                for g in e["observers"]
            ),
            "no reaction sight",
        )
    for e in selected(v, "step"):
        a, b = e["from"], e["to"]
        turn = e["turn"]
        short, long = cells(a, b)
        due = carry.get(turn, 0)
        fee = 5 + 5 * int(mode == "alternating" and short == 5 and due)
        carry[turn] = (due + int(short == 5)) % 2 if mode == "alternating" else 0
        used[turn] += fee
        same(
            long == 5
            and e["carry"] == due
            and e["next"] == carry[turn]
            and e["feet"] == fee
            and 0 <= e["left"] <= 30 - used[turn],
            "missed cost or diagonal",
        )
        if e["dir"] == 1 and e["centre"] is None:
            same(
                v["q"].get("spread")
                and e["id"] in ("wizard", "rogue")
                and e["at"] == CONTACT
                and any(
                    e["to"] == h["to"] and e["id"] == h["id"]
                    for h in selected(v, "flank")
                )
                and span(mode, e["to"], [-5, 0, 0]) == 5,
                "unpaid departure",
            )
        elif e["dir"] == 1:
            same(
                e["centre"]
                and mesh.caught(e["centre"], a)
                and e["clear"] != mesh.caught(e["centre"], b),
                "false exit",
            )
        else:
            same(e["dir"] == -1 and e["centre"] is None, "return into cloud")
    for e in selected(v, "aid") + selected(v, "pursue"):
        steps = [cells(a, b) for a, b in zip(e["path"], e["path"][1:])]
        price = 5 * len(steps) + (
            5 * (sum(a == 5 for a, b in steps) // 2) if mode == "alternating" else 0
        )
        same(
            all(b == 5 for a, b in steps) and e["feet"] == price <= e.get("speed", 30),
            "illegal approach",
        )
        if e["kind"] == "fog-aid":
            same(span(mode, e["path"][-1], e["patient"]) == 5, "unreachable patient")
    casts = {e["token"]: e for e in v["contest"] if e["kind"] == "proxy-declare"}
    require(
        len(v["originProof"]) == sum(bool(c["point"]) for c in casts.values()),
        "lost origin",
    )
    for z in v["originProof"]:
        d = casts[z["token"]]
        pt = mesh.ORIGINS[d["point"]]
        same(
            list(pt) == z["vertex"]
            and z["fee"]
            == mesh.range_cost(mode, d["from"], pt)
            <= (120 if d["name"] == "Cloudkill" else 150),
            "invalid aim",
        )
    for e in selected(v, "save"):
        same(
            all(mesh.caught(e["centre"], x["position"]) for x in e["checks"]),
            "outside sphere",
        )
    for e in v["contest"]:
        if e["kind"] == "proxy-answer":
            same(
                span(mode, e["from"], e["to"]) == e["feet"] <= 60,
                "reaction out of reach",
            )
        if e["kind"] != "proxy-result":
            continue
        d = casts[e["token"]]
        if d["name"] == "Fireball":
            same(
                all(
                    mesh.caught(mesh.ORIGINS[d["point"]], x["position"])
                    for x in e["checks"]
                ),
                "outside blast",
            )
        if not d["point"]:
            same(
                all(
                    span(mode, x["from"], x["to"]) == x["distance"] <= 120
                    for x in e["checks"]
                ),
                "ray range",
            )


def casting(v):
    q = v["q"]
    reserve = SLOTS.copy()
    start = selected(v, "open")
    require(len(start) <= 1, "overlapping concentration")
    visions = iter(selected(v, "sight"))
    activations = [e for e in v["changes"] if e["kind"] != "option-aim"]
    answers = {e["token"]: e for e in v["contest"] if e["kind"] == "proxy-answer"}
    vigour = {}
    order = []
    seen = {}
    suspended = {}
    attempted = set()
    interrupts = 0
    for e in v["contest"]:
        k = e["kind"]
        if k == "proxy-glow":
            continue
        if k == "proxy-declare":
            host = e["host"]
            now = e["at"]
            token = e["token"]
            require(
                (host, now) not in attempted
                and now >= suspended.get(host, 0)
                and e["old"] == reserve,
                "extra borrow",
            )
            attempted.add((host, now))
            seen[token] = e
            order.append([now, host, "borrow-action", "main", None, None])
            vigour[host] = vigour.get(host, 0) + 1
            require(e["ordinal"] == vigour[host], "wrong ordinal")
            if host.startswith("west-"):
                view = next(visions)
                require(
                    all(
                        e[a] == view[a]
                        for a in ("token", "host", "point", "at", "name")
                    )
                    and host in view["eyes"],
                    "wrong observer",
                )
                answer = answers.get(token)
                eligible = [g for g in view["available"] if g in view["observers"]]
                require(
                    (answer["hero"] if answer else None) == next(iter(eligible), None),
                    "wrong counter opportunity",
                )
                if view["memory"]:
                    require(
                        start
                        and now == start[0]["at"]
                        and e["name"] == "Fireball"
                        and not view["observers"]
                        and not any(view["visibleTo"].values())
                        and e["point"] == start[0]["locked"] == base.EAST
                        and host in start[0]["saw"]
                        and view["positions"] == start[0]["positions"]
                        and q["answer"] != "wait"
                        and not e["target"],
                        "unearned indirect shot",
                    )
                elif e["target"]:
                    require(
                        e["target"] in view["visibleTo"][host], "unseen directed attack"
                    )
                if e["name"] == "Cloudkill":
                    require(
                        now == CONTACT
                        and e["rank"] == 5
                        and e["point"]
                        == (base.EAST if q["origin"] == "east" else "area32")
                        and view["centre"] is None
                        and len(e["cluster"]) >= 2
                        and not e["target"],
                        "unearned cloud",
                    )
        elif k == "proxy-answer":
            d = seen[e["token"]]
            require(
                e["at"] == d["at"]
                and e["host"] == d["host"]
                and e["observed"]["visible"]
                and e["modifier"] == 3
                and e["dc"] == 17,
                "wrong save",
            )
            order.append(
                [
                    d["at"],
                    e["hero"],
                    "cast-counterspell",
                    "reaction",
                    e["token"],
                    e["rank"],
                ]
            )
            preset = [
                x
                for x in activations
                if x["kind"] == "option-portent" and x["token"] == d["token"]
            ]
            face = (
                8
                if preset
                else base.dice(q, "west-counter", d["host"], d["ordinal"])(20)
            )
            require(
                e["face"] == face
                and (face + 3 < 17) == e["interrupted"]
                and not e["spent"],
                "incorrect check",
            )
            if preset:
                require(
                    preset[0]["beforeSave"]
                    and preset[0]["visible"]
                    and host.startswith("west-")
                    and "wizard" in view["observers"],
                    "illegal portent",
                )
            if e["interrupted"]:
                suspended[e["host"]] = e["at"] + 60
                require(e["until"] == suspended[e["host"]], "short suppression")
        elif k == "proxy-result":
            d = seen[e["token"]]
            require(
                e["interrupted"]
                == answers.get(e["token"], {}).get("interrupted", False),
                "wrong outcome",
            )
            if e["interrupted"]:
                interrupts += 1
                require(not e["checks"] and e["total"] is None, "countered effect")
            else:
                if d["rank"]:
                    reserve[d["rank"] - 1] -= 1
                if d["name"] == "Cloudkill":
                    require(
                        start
                        and start[0]["token"] == e["token"]
                        and e["checks"] == selected(v, "save")[0]["checks"],
                        "cloud receipt",
                    )
            require(min(reserve) >= 0 and reserve == e["slots"], "multiple pools")
    require(
        len(seen) == sum(e["kind"] == "proxy-result" for e in v["contest"])
        and order == v["borrowed"]
        and not list(visions),
        "missing action",
    )
    for e in activations:
        require(e["kind"] == base.CUES.get(q["feature"]), "wrong feature")
    if q["feature"] != "evoker":
        require(len(activations) <= 1, "spent twice")
    return interrupts


def field(v):
    q = v["q"]
    opening = selected(v, "open")
    damage = [e for e in v["blastsTaken"] if e["type"] == "poison"]
    require(bool(opening) == bool(damage), "unattributed poison")
    if not opening:
        require(
            not v["fogCosts"]
            and all(e["kind"] in ("fog-sight", "fog-death-save") for e in v["fog"]),
            "unpaid mist",
        )
        return
    (o,) = opening
    require(
        o["at"] == CONTACT
        and o["centre"] == list(mesh.ORIGINS[o["point"]])
        and all(e[3:] == [2, 30] for e in o["prepared"])
        and [e[0] for e in o["prepared"] if e[1]] == ["wizard", "cleric"],
        "different team",
    )
    require(
        any(
            e["kind"] == "proxy-result"
            and e["token"] == o["token"]
            and not e["interrupted"]
            for e in v["contest"]
        ),
        "countered cloud",
    )
    places = o["positions"].copy()
    centre = o["centre"]
    drift = 0
    claims = []
    victims = []
    turns = set()
    dead = set()
    saves = []
    pending = {}
    last = None
    previous = 0
    dispelled = False
    for e in v["fog"]:
        t = e["at"]
        require(previous <= t and (t - CONTACT) % 6 == 0, "invalid event order")
        previous = t
        k = e["kind"][4:]
        if k in ("open", "death-save"):
            continue
        if k == "flank":
            require(
                dispelled and q.get("spread") and e["at"] == CONTACT,
                "no cover for flank",
            )
            continue
        if k == "sight":
            if t == CONTACT:
                after = int(e["token"].split("-")[1]) > int(o["token"].split("-")[1])
                require(
                    (o["centre"] if after else None) == e["centre"],
                    "fog before casting",
                )
            if t > CONTACT:
                require(e["centre"] == centre, "stale line")
            continue
        if k == "shift":
            drift += 1
            require(
                e["host"] == o["host"]
                and e["before"] == centre
                and e["centre"] == [centre[0] + 10, centre[1]]
                and t == CONTACT + 6 * drift,
                "wrong drift",
            )
            entering = [
                g
                for g in PC
                if not mesh.caught(centre, places[g])
                and mesh.caught(e["centre"], places[g])
            ]
            require(not entering, "new trajectory needs a sweep audit")
            centre = e["centre"]
        elif k == "clear":
            require(e["centre"] == centre and e["host"] == o["host"], "wrong source")
            if e["reason"] == "dispel":
                dispelled = True
                actor = e["by"]
                require(
                    q["answer"] == "dispel"
                    and actor in ("wizard", "cleric")
                    and [t, actor, "cast-clear-cloud", 5, "slot", "poison-fog"]
                    in v["spells"],
                    "missing Dispel Magic",
                )
                claims.append([t, actor, "cast-clear-cloud", "main", 5])
            else:
                require(
                    e["reason"] == "east of fight" and centre[0] > 25, "early expiry"
                )
            centre = None
        elif k in ("step", "pursue", "aid"):
            actor = e["id"]
            if k == "step":
                a, b = e["from"], e["to"]
                require(
                    (e["dir"] == 1)
                    == bool(centre or (dispelled and q.get("spread") and e["dir"] == 1))
                    and e["centre"] == centre,
                    "mist step phase",
                )
            else:
                a, b = e["path"][0], e["path"][-1]
                if k == "aid":
                    require(
                        not centre and places[e["target"]] == e["patient"],
                        "unlocated patient",
                    )
            require(a == places[actor], "missing movement")
            places[actor] = b
            claims.append(
                [
                    t,
                    actor,
                    "court-" + ("follow" if k == "pursue" else k),
                    "movement",
                    None,
                ]
            )
        elif k == "save":
            who, why = e["actor"], e["why"]
            require(
                centre
                and e["centre"] == centre
                and o["token"] == e["token"]
                and o["host"] == e["host"]
                and all(e["positions"][g] == places[g] for g in PC),
                "misplaced gas",
            )
            require(why in ("cast", "end"), "unexpected trigger")
            if why == "cast":
                require(
                    who == o["host"]
                    and not victims
                    and t == CONTACT
                    and [h["g"] for h in e["checks"]] == list(PC),
                    "missing entry",
                )
            else:
                require(
                    len(e["checks"]) == 1
                    and e["checks"][0]["g"] == who
                    and (t, who) not in turns,
                    "wrong end",
                )
                pending[t, who] = 1
            faces = base.dice(q, "west-fog-damage", why, t, who)
            amount = sum(faces(8) for _ in range(5))
            require(
                e["total"] == amount
                and all(g.startswith("west-") for g in e["immune"]),
                "wrong shared damage",
            )
            for h in e["checks"]:
                g = h["g"]
                require(
                    g in PC
                    and g not in dead
                    and (t, who, g) not in turns
                    and h["position"] == places[g],
                    "second save or wrong target",
                )
                turns.add((t, who, g))
                face = base.dice(q, "west-fog-save", why, t, who, g)(20)
                extra = h["extra"]
                if extra:
                    require(
                        q["feature"] == "fiend"
                        and g == "warlock"
                        and h["hp"] > 0
                        and face + 2 <= 15
                        and extra == base.dice(q, "west-fog-luck", why, t, who)(10),
                        "unpaid luck",
                    )
                    saves.append((t, why, extra))
                passed = face + 2 + extra >= 17
                cost = amount // 2 if passed else amount
                require(
                    h["face"] == face
                    and h["modifier"] == 2
                    and h["passed"] == passed
                    and h["amount"] == cost,
                    "wrong Con save",
                )
                victims.append((t, who, why, g, h["hp"], cost))
            last = e
        elif k == "end":
            g = e["id"]
            require(
                e["position"] == places[g]
                and e["active"] == bool(centre)
                and (t, g) not in turns,
                "wrong end position",
            )
            if e["dead"]:
                dead.add(g)
            turns.add((t, g))
            due = centre and mesh.caught(centre, places[g])
            if due and not e["dead"]:
                require(pending.get((t, g)), "missed end save")
            if pending.pop((t, g), 0):
                require(due and last["actor"] == g, "unearned pulse")
        elif k == "regroup":
            require(
                not centre and all(e["positions"][g] == places[g] for g in PC),
                "false regroup",
            )
        else:
            raise ValueError("unknown mist event")
    require(
        centre is None and not pending and claims == v["fogCosts"], "lost end/transfer"
    )
    paid = [(e["at"], e["cause"], e["extra"]) for e in v["changes"] if e.get("cause")]
    require(paid == saves, "luck receipt")
    require(
        [
            (h["at"], h["actor"], h["why"], h["id"], h["before"]["hp"], h["amount"])
            for h in damage
        ]
        == victims,
        "unapplied loss",
    )
    for h in damage:
        a, b = h["before"], h["after"]
        require(
            not a["dead"] and b["hp"] == max(a["hp"] - h["amount"], 0),
            "unbound damage modifier",
        )
        if not a["hp"]:
            n = 1 if a["stable"] else a["failures"] + 1
            require(
                not b["stable"]
                and b["failures"] == n
                and b["dead"] == (n >= 3 or h["amount"] >= a["maxHp"]),
                "unsettled injury",
            )
    for x in selected(v, "sight"):
        if x["memory"]:
            result = next(
                e
                for e in v["contest"]
                if e["kind"] == "proxy-result" and e["token"] == x["token"]
            )
            require(
                not result["interrupted"]
                and {c["g"] for c in result["checks"]} == set(PC),
                "blind shot saw through mist or failed to hit hidden squares",
            )


def survivor_costs(v):
    """A receipt for the rogue's own Arcana +2 after the cleric was lost."""
    require(
        any(h["stage"] == "gate after call" for h in v["branch"]) and not v["coaching"],
        "undocumented operator",
    )
    prior.sentinel_gate.horizon_check.arrival(v)
    prior.sentinel_gate.horizon_check.exile(
        v | {"watch": [h for h in v["watch"] if h[2] == "cast-banishment"]}
    )
    attempts = Counter()
    actions = [e for e in v["receipts"] if e[2] == "disrupt"]
    for hit, (t, id_, gate, mod, floor, faces, adv, n) in zip(
        actions, v["rolls"], strict=True
    ):
        attempts[gate] += 1
        face = prior.sentinel_gate.draw(
            ["vault/transfer/v1", 12, 9, gate, attempts[gate], "arcana", 0], "little"
        )
        require(
            hit[:4] == [t, id_, "disrupt", "main"]
            and hit[5] == gate
            and id_ == "rogue"
            and mod == 2
            and floor == 1
            and not adv
            and faces == [face]
            and n == face + 2,
            "bad survivor roll",
        )
    require(
        all(
            h["id"] == "rogue"
            and all(
                h["sequence"][0][1][k] for k in ("holds", "how", "why", "alive", "rim")
            )
            for h in v["phases"]
        ),
        "unproved key or knowledge",
    )
    require(
        all(
            not (e[2] == "cast-dispel-magic" and e[5] in attempts) for e in v["spells"]
        ),
        "phantom support",
    )


def verify(v, old):
    require(
        v["q"]["level"] == 9
        and v["q"]["seed"] == 12
        and old["q"]["feature"] == v["q"]["feature"],
        "incompatible fixture",
    )
    prior.prefix(v, old, CONTACT)
    prior.inventory(v)
    prior.medical(v)
    actual = v | {"q": v["q"] | {"detail": v["q"]["returnGroup"]}}
    if any(k["stage"] == "new reader" for k in v["branch"]):
        prior.sentinel_gate.gate(actual)
        prior.sentinel_gate.return_combat(v)
    elif any(x[1] == "rogue" for x in v["rolls"]):
        survivor_costs(actual)
    else:
        prior.vault_checks.common(
            actual | {"spells": [x for x in v["spells"] if x[2] != prior.CONNECT]}
        )
    require(
        not v["rankEligible"]
        and not v["problem"]
        and v["at"] < 28800
        and len(v["final"]) == 4,
        "not a conditional contact",
    )
    require(
        {
            z["id"]
            for z in v["contest"]
            if z["kind"] == "proxy-glow" and z["at"] == CONTACT
        }
        == prior.sentinel_rules.covered(v),
        "different host",
    )
    casting(v)
    field(v)
    if v["passed"]:
        require(v["proof"] and len(v["halted"]) <= 2 and not v["stop"], "no followup")


def death_check(v):
    events = selected(v, "death-save")
    if not v["q"].get("fresh"):
        require(not events, "changed locked rolls")
        return
    original = [
        e
        for e in v["care"]
        if e["kind"] == "approach-save" and e["at"] >= CONTACT and e["at"] < 14700
    ]
    require(len(events) == len(original), "unlabelled casualty save")
    seen = set()
    for d, event in zip(events, original, strict=True):
        actor, t = d["id"], d["at"]
        require(
            event["actor"] == actor
            and t == event["at"]
            and d["before"] == event["before"]
            and d["after"] == event["after"]
            and (actor, t) not in seen,
            "duplicate casualty check",
        )
        seen.add((actor, t))
        a, b = d["before"], d["after"]
        require(
            not a["hp"] and not a["dead"] and not a["stable"], "unneeded death save"
        )
        n = base.dice(v["q"], "west-collapse", actor, t - CONTACT)(20)
        if n == 20:
            require(b["hp"] == 1 and b["successes"] == b["failures"] == 0, "lost 20")
        else:
            good = a["successes"] + (n >= 10)
            bad = a["failures"] + int(n < 10) + int(n == 1)
            require(
                (good, bad, good >= 3, bad >= 3)
                == (b["successes"], b["failures"], b["stable"], b["dead"]),
                "wrong death save",
            )


def after_call(v, before):
    """A single actual route. Nothing is granted for asking for help."""
    stages = {h["stage"]: h for h in v["branch"]}
    if not v["q"]["fresh"]:
        cut = before["at"]
        require(
            v["left"] == before["left"]
            and v["start"] == before["start"]
            or (
                v["left"] == before["left"]
                and all(
                    v["start"][k] == before["start"][k]
                    for k in ("at", "actors", "cause")
                )
            ),
            "different pre-call state",
        )
        for k in (
            "contest",
            "blastsTaken",
            "turns",
            "care",
            "spells",
            "hitsWest",
            "communications",
        ):
            require(v[k][: len(before[k])] == before[k], "changed before call " + k)
        require(v["at"] >= cut, "rewound")
    if "call heard" not in stages:
        return
    call = stages["call heard"]
    sender = next(
        x["actor"]
        for x in v["communications"]
        if x["at"] == call["at"] and x["method"] == "contact-stone" and x["received"]
    )
    gone = {
        x["target"]
        for x in v["treatment"]
        if x["kind"] == "attended"
        and x["status"] == "dead"
        and x["at"] <= call["at"]
        and x["actor"] == sender
    }
    require(
        "cleric" in gone
        and sender not in gone
        and v["left"] == "requested"
        and not any(
            t > call["at"] and actor in gone and op.startswith("cast-")
            for t, actor, op, *_ in v["turns"]
        ),
        "absent spellcaster",
    )
    if "depart survivors" not in stages:
        require(not v["passed"], "skipped formation")
        return
    out = stages["depart survivors"]
    require(
        out["at"] >= call["at"]
        and all(
            g["dead"] == (g["id"] in gone)
            and (g["dead"] or g["hp"] > 0)
            and g["at"] == "area32"
            for g in out["positions"]
        ),
        "missing traveller",
    )
    if "gate after call" not in stages:
        require(not v["passed"], "missing witness")
        return
    gate = stages["gate after call"]
    require(
        all(x["at"] == "g31-rim" for x in gate["positions"] if x["id"] not in gone),
        "missing approach",
    )
    talk = next(
        t
        for t, actor, op, _, target, _ in v["turns"]
        if actor == sender and op == "interview" and target == "kelson"
    )
    books = [e for e in v["research"] if e["kind"] == "reading-complete"]
    require(
        len(books) >= 1
        and all(
            x["actor"] == sender
            and out["at"] <= talk <= x["start"] == x["at"] - 3600 < gate["at"]
            for x in books
        ),
        "unpaid search",
    )
    if v["passed"]:
        require(
            {x["id"] for x in v["final"] if x["dead"]} >= gone
            and v["proof"]
            and v["at"] > gate["at"],
            "missing handoff",
        )
