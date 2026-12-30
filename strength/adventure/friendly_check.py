"""Recompute observed options, costs, hits and counterfactuals from the local tape."""

import hashlib

from . import friendly_flank as flank
from . import friendly_grid as grid
from . import grid_audit, grid_policy
from . import sentinel_check as prior
from .chain_catalog import require
from .validation import encode

MASK = 2**32 - 1
RELIEF = "6b7c94a22ded632bf47224053bf90ce7485ad6b2cc14d9c91826f4a65cee8a19"
HEALTHY = "1982751ba4cb7e9c3bb3d2ba46606bf10aa5d314e5a0cdcad28e5c49522f2dbe"
FLANK = "0aee6a649c9ca3cefcb654d54e60f1d4d598b5320c267031974b1c7d825333a0"
EAST = "court-east-aim"
ORIGIN = [0, 0, 0]
LINE = {
    "wizard": [0, -5, 0],
    "warlock": ORIGIN,
    "rogue": [0, 5, 0],
    "cleric": [5, 0, 0],
}
CUES = {"evoker": "option-potent", "diviner": "option-portent", "fiend": "option-luck"}


def dice(q, *key):
    """The engine's first-party Dice/mix sequence, independently read in Python."""
    require(key[0].startswith("west-"), "not a contact draw")
    word = encode(
        ["vault/approach/v2", q["seed"], q["level"], "west-contact", q["retry"], *key]
    )
    x = int.from_bytes(hashlib.sha256(word).digest()[:4], "little")
    x = ((x ^ (x >> 16)) * 0x85EBCA6B) & MASK
    x = ((x ^ (x >> 13)) * 0xC2B2AE35) & MASK
    x = (x ^ (x >> 16)) or 1

    def roll(n):
        nonlocal x
        x ^= (x << 13) & MASK
        x ^= x >> 17
        x ^= (x << 5) & MASK
        return 1 + x * n // (MASK + 1)

    return roll


def spells(v):
    """Check feature uses BEFORE reducing them to the previous verifier's format."""
    q = v["q"]
    arm = q["feature"]
    use = [x for x in v["changes"] if x["kind"] != "option-aim"]
    require(
        all(x["kind"] == CUES.get(arm) and x["at"] >= 14436 for x in use),
        "unavailable feature",
    )
    if arm in ("diviner", "fiend"):
        require(len(use) <= 1, "repeated gift")
    awards = {x.get("token"): x for x in use}
    declared = {}
    enriched = []
    spent = False
    for e in v["contest"]:
        kind = e["kind"]
        if kind == "proxy-declare":
            declared[e["token"]] = e
        elif kind == "proxy-answer":
            token = e["token"]
            d = declared[token]
            if v["code"] in (HEALTHY, RELIEF) and token == "proxy-1":
                require(
                    q.get("firstSave") == 14
                    and arm == "plain"
                    and e["face"] == 14
                    and e["hero"] == "warlock"
                    and e["at"] == 14436,
                    "different stress branch",
                )
            elif arm == "diviner" and token in awards:
                z = awards[token]
                require(
                    not spent
                    and z["beforeSave"]
                    and z["host"] == d["host"]
                    and z["visible"]
                    and z["actor"] == "wizard"
                    and z["hero"] == e["hero"]
                    and z["at"] == e["at"]
                    and e["face"] == z["face"] == 8,
                    "invalid Portent",
                )
                spent = True
            else:
                require(
                    e["face"] == dice(q, "west-counter", d["host"], d["ordinal"])(20),
                    "different save",
                )
        elif kind == "proxy-result" and not e["interrupted"]:
            token = e["token"]
            d = declared[token]
            roller = dice(q, "west-damage", d["host"], d["ordinal"], d["name"])
            if d["name"] == "Fireball":
                require(
                    e["total"] == sum(roller(6) for _ in range(5 + d["rank"])),
                    "not one shared fire roll",
                )
                checks = []
                for s in e["checks"]:
                    target = s["g"]
                    save = dice(q, "west-save", d["host"], d["ordinal"], target)
                    faces = (
                        []
                        if s["auto"]
                        else [save(20) for _ in range(1 + int(s["adv"] != s["dis"]))]
                    )
                    require(faces == s["faces"], "different dexterity roll")
                    bonus = 0
                    if arm == "fiend" and target == "warlock" and faces and not spent:
                        total = (
                            max(faces) if s["adv"] and not s["dis"] else min(faces)
                        ) + s["modifier"]
                        if total <= 15:
                            z = awards.get(token)
                            bonus = dice(q, "west-luck", d["host"], d["ordinal"])(10)
                            require(
                                z
                                and z["actor"] == "warlock"
                                and z["host"] == d["host"]
                                and z["at"] == e["at"]
                                and z["remaining"] == 0
                                and z["first"] == total
                                and z["extra"] == bonus,
                                "wrong luck payment",
                            )
                            spent = True
                    require(s["extra"] == bonus, "unearned saving throw bonus")
                    # The old damage audit expects the complete modifier.
                    checks.append(s | {"modifier": s["modifier"] + bonus})
                e = e | {"checks": checks}
            else:
                for s in e["checks"]:
                    face = dice(q, "west-spell-hit", d["host"], d["ordinal"], s["beam"])
                    require(
                        s["faces"]
                        == [face(20) for _ in range(1 + int(s["edge"] == -1))],
                        "different ray",
                    )
                    n = (2 if d["name"] == "Scorching Ray" else 3) * (
                        2 if s["critical"] else 1
                    )
                    damage = (
                        sum(
                            roller(6 if d["name"] == "Scorching Ray" else 10)
                            for _ in range(n)
                        )
                        if s["hit"]
                        else 0
                    )
                    require(damage == s["amount"], "different ray damage")
        enriched.append(e)
    if arm in ("diviner", "fiend"):
        require(bool(use) == spent, "unbound activation")
    if arm == "diviner":
        first = next((x for x in v["contest"] if x["kind"] == "proxy-answer"), None)
        if (
            first
            and first["at"] == 14436
            and not any(
                x[0] == 14436 and x[1] == "wizard" and not x[5] for x in v["injury"]
            )
        ):
            require(
                spent and use[0]["token"] == first["token"], "skipped declared policy"
            )
    half = [h for h in v["hitsWest"] + v["patrolHits"] if h.get("half")]
    bolts = use if arm == "evoker" else []
    streams = {}
    for x, h in zip(bolts, half, strict=True):
        g = x["target"]
        r = x["attack"]
        face = min(r["faces"]) if r["edge"] < 0 else max(r["faces"])
        draw = streams.setdefault(g, dice(q, "west-potent", "wizard", g))
        require(
            not r["hit"]
            and face != 20
            and (face == 1 or face + r["mod"] < r["ac"])
            and r["actor"] == x["actor"] == "wizard"
            and r["target"] == g == h["id"]
            and x["raw"] == draw(10) + draw(10)
            and x["half"] == h["amount"] == x["raw"] // 2
            and x["at"] == h["at"]
            and not h["critical"]
            and h["type"] == "fire"
            and [x["at"], "wizard", "cast-fire-bolt", 0, "cantrip", g] in v["spells"],
            "wrong cantrip",
        )
    return enriched


def geometry(mode, key, v):
    prior.geometry(mode, key, v)
    proof = grid.vertices(mode, v, flank.ORIGINS, flank.ANCHORS)
    if "originProof" in v:
        grid_policy.consistent(proof == v["originProof"], "engine footprint differs")
    check = grid_policy.consistent

    def feet(a, b):
        return grid_audit.span(grid_audit.diff(a, b), mode)

    declarations = [x for x in v["contest"] if x["kind"] == "proxy-declare"]
    aims = [x for x in v["changes"] if x["kind"] == "option-aim"]
    require(len(aims) == len(declarations) and aims, "missing decisions")
    for cue, d in zip(aims, declarations, strict=True):
        a = cue["decision"]
        require(
            all(
                cue[k] == d[k] for k in ("host", "at", "token", "rank", "point", "name")
            ),
            "different cast",
        )
        visible = {s["id"]: s for s in a["seen"]}
        require(
            len(visible) == len(a["seen"])
            and d["target"] in visible
            and d["host"] in visible
            and all(set(s) == {"id", "at", "position"} for s in a["seen"]),
            "improper visibility",
        )
        court = d["host"].startswith("west-")
        if court:
            for i, record in visible.items():
                if i in LINE:
                    check(
                        record["at"] == "area32" and record["position"] == LINE[i],
                        "invalid player position",
                    )
                elif record["at"] != "west-of-court":
                    check(
                        any(
                            x["actor"] == i
                            and x["to"] == record["position"]
                            and x["at"] <= d["at"]
                            for x in v["approachMoves"]
                        ),
                        "unknown approach",
                    )
        where = [x["where"] for x in a["options"]]
        expected = list(
            dict.fromkeys(z["at"] for z in a["seen"] if z["id"] in prior.ROSTER)
        )
        if court and v["code"] == FLANK:
            expected.append(flank.POINT)
        if court and v["q"]["rule"] == "edge":
            expected.append(EAST)
        require(where == expected, "wrong aim set")
        safe = []
        costly = []
        for option in a["options"]:
            centre = option["centre"]
            point = option["where"]
            if point == EAST:
                check(centre == [20, 0, 0], "invented clear lane")
            if point == "area32":
                check(centre == ORIGIN, "wrong landmark")
            # Anchors name areas in the local scene. The volume test is
            # always a sphere about a grid vertex, independent of move costs.
            pos = flank.ORIGINS[point]
            check(grid.range_cost(mode, d["from"], pos) <= 150, "outside range")
            foes = [
                i
                for i, x in visible.items()
                if i in prior.ROSTER and grid.caught(pos, x["position"])
            ]
            friends = [
                i
                for i, x in visible.items()
                if i not in prior.ROSTER and grid.caught(pos, x["position"])
            ]
            check(
                option["cluster"] == foes and option["allies"] == friends,
                "wrong projected blast",
            )
            if not friends and len(foes) >= 2:
                safe.append(option)
            if friends == ["west-0"] and len(foes) >= 3:
                costly.append(option)
        best = max(safe, key=lambda o: len(o["cluster"]), default=None)
        if (
            v["q"]["rule"] == "risk"
            and costly
            and (not best or len(costly[0]["cluster"]) > len(best["cluster"]))
        ):
            best = costly[0]
        require(
            a["chosen"] == (best["where"] if best else None), "wrong tactical priority"
        )
        if v["q"]["rule"] == "edge" and court and costly:
            require(
                best
                and not best["allies"]
                and len(best["cluster"]) >= len(costly[0]["cluster"]),
                "unproved equivalent",
            )
        has_slot = any(d["old"][2:5])
        require(
            (d["name"] == "Fireball") == bool(best and has_slot), "missed selection"
        )
        if d["name"] == "Fireball":
            check(
                d["to"] == best["centre"]
                and d["point"] == best["where"]
                and d["near"] == best["allies"]
                and d["cluster"] == best["cluster"],
                "wrong resolved centre",
            )
            result = next(
                z
                for z in v["contest"]
                if z.get("token") == d["token"] and z["kind"] == "proxy-result"
            )
            for z in result["checks"]:
                if court and z["g"] in LINE:
                    check(z["position"] == LINE[z["g"]], "shifted target")


def blades(v):
    """A conditional weapon change, never required just because a seed used it before."""
    charged = [x for x in v["turns"] if x[2] == "blade-strike"]
    records = v["edges"]
    require(len(records) == 2 * len(charged), "missing blade activity")
    for attack, aim, strike in zip(charged, records[::2], records[1::2], strict=True):
        t, i, _, kind, target, _ = attack
        require(
            aim["kind"] == "blade-aim"
            and strike["kind"] == "blade"
            and t == aim["at"] == strike["at"]
            and aim["turn"] == strike["t"]
            and strike["sheathed"]
            and target == strike["target"]
            and i == aim["actor"] == strike["actor"] == "rogue"
            and kind == "main"
            and [x[2:5] for x in v["turns"] if x[:2] == [t, i]]
            == [
                ["draw", "free", "shortsword"],
                ["blade-aim", "bonus", None],
                ["blade-strike", "main", target],
            ],
            "unpaid weapon",
        )
        near = target.startswith("west-")
        arrows = 20 - sum(s[0] < t for s in v["shots"])
        require(strike["ammo"] == arrows and (not near or arrows == 0), "quiver")
        r = strike["roll"]
        edge = max(r["faces"])
        require(
            r["edge"] == 1
            and len(r["faces"]) == 2
            and r["critical"] == (edge == 20)
            and r["mod"] == 9
            and strike["advantage"]
            and r["hit"] == (edge == 20 or edge != 1 and edge + r["mod"] >= r["ac"])
            and strike["sneak"] == r["hit"],
            "incorrect finesse",
        )
        n = (6 if strike["sneak"] else 1) * (2 if r["critical"] else 1)
        require(
            n == strike["n"]
            and (n + 5 <= strike["raw"] <= 6 * n + 5 if r["hit"] else not strike["raw"])
            and strike["amount"]
            == (strike["raw"] // 2 if target == "west-0" else strike["raw"]),
            "incorrect weapon damage",
        )
        require(
            not strike["amount"]
            or any(
                h["at"] == t
                and h.get("by") == i
                and h["id"] == target
                and h["amount"] == strike["amount"]
                for h in v["hitsWest"] + v["patrolHits"]
            ),
            "missing strike",
        )


def assess(v):
    stages = {x["stage"]: x for x in v["branch"]}
    if v["stop"] != "no time to study" and "rogue on watch" not in stages:
        prior.medical(v)
        return
    # One late interruption and its actual alternative. Verify the original
    # loss of stability, both new clocks and the two observed handoffs.
    require(
        v["code"] in (HEALTHY, RELIEF)
        and v["q"]["retry"] == 59
        and v["q"]["rule"] == "risk",
        "different emergency",
    )
    harm = [h for h in v["blastsTaken"] if h["before"]["stable"]]
    require(
        len(harm) == 1
        and harm[0]["id"] == "cleric"
        and harm[0]["amount"] == 26
        and not harm[0]["after"]["stable"],
        "no recent injury",
    )
    lost, c, w = v["patients"]
    require(
        lost["actor"] == "cleric"
        and lost["oldDue"] == 14508
        and lost["at"] == 14436
        and (c["actor"], c["at"], c["due"]) == ("cleric", 14448, 25248)
        and (w["actor"], w["at"], w["due"]) == ("warlock", 14454, 21654),
        "stale clock",
    )
    status = {
        (e["actor"], e["target"], e["at"])
        for e in v["treatment"]
        if e["kind"] == "attended" and e["status"] == "stable"
    }
    for person in (c, w):
        require(
            ("wizard", person["actor"], person["at"]) in status
            and any(
                e["kind"] == "stable-recovery"
                and e["actor"] == person["actor"]
                and e["at"] == person["due"]
                for e in v["treatment"]
            ),
            "unverified wake",
        )
    study = [e for e in v["research"] if e["kind"] == "reading-complete"]
    require(
        all(
            e["actor"] == "wizard"
            and e["at"] - e["start"] == 3600
            and e["start"] > stages["witness awake"]["at"]
            for e in study
        ),
        "unearned reading",
    )
    if "rogue on watch" in stages:
        for target, t in (("cleric", 14454), ("warlock", 14460)):
            require(
                ("rogue", target, t) in status
                and [t, "rogue", "bind-wounds", "main", target, None] in v["turns"],
                "no physical handoff",
            )
        back = stages["reader returns"]["at"]
        require(
            len(study) == 2
            and 14460
            < stages["witness awake"]["at"]
            < back
            < c["due"]
            < stages["ward reunited"]["at"]
            and all(
                any(
                    p["id"] == "rogue" and p["hp"] and p["at"] == "area32"
                    for p in stages[name]["positions"]
                )
                for name in ("rogue on watch", "reader returns")
            )
            and not any(
                t > 14460 and t < back and i == "rogue" for t, i, *_ in v["turns"]
            ),
            "unattended recovery",
        )
    else:
        require(
            len(study) == 1
            and stages["two watchers"]["at"] == w["due"]
            and not v["passed"]
            and v["at"] < 28800 <= v["at"] + 3600
            and ("warlock", "cleric", w["due"]) in status,
            "invalid study stop",
        )


def verify(v, old):
    q = v["q"]
    require(
        q["level"] == 9
        and q["seed"] == 12
        and v["rankEligible"] is False
        and not v["problem"],
        "changed day",
    )
    require(
        q["proxy"] == ("expend" if q["rule"] == "risk" else "guard")
        and q["feature"] in {"plain", *CUES},
        "wrong policy",
    )
    prior.prefix(v, old, 14436)
    enriched = spells(v)
    blades(v)
    successor = any(x["stage"] == "new reader" for x in v["branch"])
    # Reuse the historical common gate and slot checks with effective save
    # modifiers. The historic seed-specific blade assertion is not valid when
    # a passive ability changed the earlier fight. Check its actions above.
    actual = v | {"q": q | {"detail": q["returnGroup"]}}
    prior.inventory(v)
    assess(v)
    if successor:
        prior.sentinel_gate.gate(actual)
        prior.sentinel_gate.return_combat(v)
    else:
        prior.vault_checks.common(
            actual | {"spells": [x for x in v["spells"] if x[2] != prior.CONNECT]}
        )
    uses = [
        (t, i)
        for t, i, op, r, via, target in v["spells"]
        if via == "slot" and op not in (prior.CONNECT, "cast-shield")
    ]
    require(len(uses) == len(set(uses)), "double on-turn cost")
    triggered = prior.spells(v | {"contest": enriched})
    normal = []
    rays = []
    for e in v["windows"]:
        (rays if (e["at"], e["attacker"]) in triggered else normal).append(e)
    prior.vault_checks.shield(v | {"windows": normal})
    expected = [
        (e["at"], e["host"], s)
        for e in enriched
        if e["kind"] == "proxy-result"
        for s in e["checks"]
        if s.get("target") == "wizard"
    ]
    require(
        len(expected) == len(rays)
        and all(
            (e["at"], e["attacker"], e["strike"]) == (t, i, s["beam"])
            and e["old"][0] == 0
            and not e["cast"]
            and e["slots"] == e["old"]
            and e["raw"] == s["hit"]
            for e, (t, i, s) in zip(rays, expected, strict=True)
        ),
        "unpaid reaction",
    )
    live = prior.sentinel_rules.covered(v)
    glow = {x["id"] for x in enriched if x["kind"] == "proxy-glow" and x["at"] == 14436}
    require(
        live == glow and live and 2 <= v["alert"]["book"] <= 3 and v["at"] < 28800,
        "changed awareness",
    )
    require(q["returnGroup"] == prior.clash.patrol(q, 2), "wrong return roster")
    if v["boundary"]:
        b = v["boundary"][0]
        require(b["level"] == 2, "wrong alert")
        if not successor:
            prior.legion_checks.column(
                actual
                | {
                    "stocks": [
                        x for x in v["stocks"] if x["actor"].startswith("roaming-")
                    ],
                    "alert": {"book": v["alert"]["book"] - b["level"]},
                },
                b["at"],
            )
    if v["stop"] == "requested":
        require(
            v["communications"][-1]["received"] and not v["passed"],
            "contact is not delivery",
        )
    return successor
