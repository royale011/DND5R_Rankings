"""Independently verify time, payments, the original roster and the conditional late intervention."""

from collections import Counter
from fractions import Fraction
from itertools import product

from . import cloud_check, friendly_check, grid_policy
from . import refuge_trial as trial
from . import refuge_weight as weight
from . import sentinel_check as parent
from .chain_catalog import require
from .handoff_audit import draw

TEAM = trial.ROSTER
START = 14412
WAKE = 14508


def stage(v, n):
    return next(e for e in v["branch"] if e["stage"] == n)


def events(v, n):
    return [e for e in v["stored"]["ward"] if e["kind"] == n]


def steps(v, n):
    return [e for e in v["relief"]["log"] if e["kind"] == n]


def before(v, cutoff):
    def prior(entries):
        return [
            e for e in entries if (e["at"] if isinstance(e, dict) else e[0]) < cutoff
        ]

    return {
        s: prior(v[s])
        for s in (
            "turns",
            "spells",
            "hitsWest",
            "salvos",
            "care",
            "blastsTaken",
            "contest",
            "treatment",
            "communications",
        )
    }


def boundary(v):
    require(
        not v["rankEligible"] and not v["problem"] and v["at"] < 28800,
        "not a diagnostic",
    )
    require(tuple(e["id"] for e in v["final"]) == TEAM, "changed original roster")
    require(
        all(
            0 <= e["hp"] <= e["maxHp"] and (not e["dead"] or not e["hp"])
            for e in v["final"]
        ),
        "invalid health",
    )
    for h in v["final"]:
        require(
            h["hp"] == next(x[1] for x in v["actors"] if x[0] == h["id"]),
            "health drift",
        )
    if v["passed"]:
        proof = v["proof"]
        require(
            proof
            and not v["stop"]
            and v["at"] >= proof["at"]
            and proof["key"] == "rebel-key",
            "false handoff",
        )
        crossed = [
            e
            for e in v["receipts"]
            if e[2] == "cross-black" and e[5] == "g33" and e[1].startswith("follow-")
        ]
        delivered = [
            e
            for e in v["receipts"]
            if e[2] == "give" and e[5:7] == ["follow-lead", "rebel-key"]
        ]
        require(
            len(delivered) == 1
            and len(crossed) == 2
            and {e[1] for e in crossed} == {"follow-lead", "follow-partner"}
            and delivered[0][0] < crossed[0][0]
            and crossed[-1][0] == proof["at"],
            "unpaid transport",
        )
    else:
        require(not v["proof"], "unreported crossing")
    require(
        len(v["halted"]) == len(set(v["halted"]))
        and set(v["halted"]) <= {"g31", "g33"},
        "extra objective",
    )
    slots = [
        (t, i)
        for t, i, op, rank, via, g in v["spells"]
        if via == "slot" and op not in ("cast-counterspell", "cast-shield")
    ]
    require(len(set(slots)) == len(slots), "more than one paid spell per own turn")
    gates(v)


def gates(v):
    used = Counter()
    entries = [e for e in v["receipts"] if e[2] == "disrupt"]
    passed = set()
    for e, (t, i, g, mod, floor, faces, adv, total) in zip(
        entries, v["rolls"], strict=True
    ):
        used[g] += 1
        supported = any(
            0 <= t - time <= 60
            and target == g
            and op == "cast-dispel-magic"
            and via == "slot"
            and n >= 3
            for time, _, op, n, via, target in v["spells"]
        )
        require(
            e[:4] == [t, i, "disrupt", "main"]
            and e[5] == g
            and g not in passed
            and mod
            == {"wizard": 9, "rogue": 2, "cleric": 1, "warlock": 4, "new-wizard": 9}[i]
            and floor == 1
            and adv == supported
            and total == max(faces) + mod
            and faces
            == [
                draw(["vault/transfer/v1", 12, 9, g, used[g], "arcana", m], "little")
                for m in range(1 + int(adv))
            ],
            "unearned Arcana or missing support",
        )
        if total >= 15:
            passed.add(g)
    require(passed == set(v["halted"]), "wrong gate results")


def patient(v):
    q = v["q"]
    birth = stage(v, "patient")
    require(
        birth["at"] == 138
        and birth["positions"][1]["stable"]
        and birth["positions"][1]["at"] == "area32"
        and not birth["positions"][1]["hp"]
        and birth["key"]["holder"] == "wizard",
        "wrong patient",
    )
    clocks = events(v, "ward-clock")
    require(
        [(e["actor"], e["at"], e["due"]) for e in clocks[:2]]
        == [("cleric", 108, WAKE), ("kelson", 138, 14538)],
        "changed recovery",
    )
    if q["refuge"] == "heavy":
        load = weight.loadout()
        require(
            load["full"] > load["drag"] >= load["light"] > load["capacity"],
            "no weight split",
        )
        if not q["shiftPack"]:
            require(
                v["stop"] == "cannot lift"
                and not v["stored"]["kit"]
                and not events(v, "ward-grip")
                and v["final"][1]["at"] == "area32",
                "illegal overload",
            )
            return
        require(
            [e[1:4] for e in v["stored"]["kit"]]
            == [
                ["wizard", "draw", None],
                ["wizard", "give", "warlock"],
                ["warlock", "give", "wizard"],
                ["wizard", "stow", None],
            ]
            and v["stored"]["pack"]["holder"] == "wizard",
            "lost backpack",
        )
    patrol = stage(v, "west")
    require(
        patrol["at"] == START
        and patrol["actors"]
        == [
            ["wizard", 55, [0, 3, 0, 1, 1, 0, 0, 0, 0]],
            ["cleric", 0, [4, 1, 3, 2, 1, 0, 0, 0, 0]],
            ["warlock", 66, [0, 0, 0, 0, 2]],
            ["rogue", 66, []],
        ]
        and patrol["alert"]["book"] == 1
        and patrol["alert"]["project"] == 2,
        "changed resources or patrol",
    )
    first = [z for z in v["dutyTime"] if z["at"] <= START]
    require(
        len(first) == 3
        and {d["actorId"] for d in first} == set(TEAM) - {"cleric"}
        and all(d["completed"] and d["kind"] == "short-rest" for d in first)
        and len({z["at"] for z in first}) == 1,
        "rest without HP",
    )
    parent.inventory(v | {"branch": [birth, patrol]})
    parent.medical(v)
    cloud_check.casting(v)
    if q["refuge"] == "court":
        require(
            not events(v, "ward-grip") and patrol["positions"][1]["at"] == "area32",
            "changed reference",
        )
        return
    (held,) = events(v, "ward-grip")
    (handed,) = events(v, "ward-release")
    hauled = events(v, "ward-haul")
    heavy = q["refuge"] == "heavy"
    load = 10 if heavy else 60
    require(
        len(held["held"]) < 2
        and held["speed"] == 30
        and held["save"] == "unconscious"
        and [held["at"], "wizard", "ward-grip", "main", "cleric", None] in v["turns"]
        and any(
            e["actor"] == "wizard"
            and e["target"] == "cleric"
            and e["status"] == "stable"
            and e["at"] < held["at"]
            for e in v["treatment"]
            if e["kind"] == "attended"
        ),
        "unobserved or unaffordable",
    )
    path = ["area32", "haul1", "haul2", "haul3", "haul4", "haul5", "area31"]
    require(
        len(hauled) == 6 and sum(r["feet"] for r in hauled) == 30, "incomplete crossing"
    )
    receipts = v["stored"]["payments"]
    for i, e in enumerate(hauled):
        require(
            e["at"] == held["at"] + 6 * (1 + (i if heavy else 0))
            and (e["from"], e["to"]) == (path[i], path[i + 1])
            and e["paid"] == (10 if heavy else 10 * (i + 1)) <= e["cap"] == load
            and e["cost"] == 2 * e["feet"] == 10
            and {
                "wizard",
                "cleric",
                "wizard-pouch",
                "cleric-pouch",
                "wizard-book",
                "rebel-key",
            }
            <= set(e["items"])
            and [e["at"], "wizard", "dash", "main", None] in receipts
            and [e["at"], "wizard", "ward-haul", "movement", e["to"]] in receipts
            and e["awakeAt"] == held["wake"] == WAKE,
            "unpaid movement",
        )
    require(
        held["at"]
        < handed["at"]
        == hauled[-1]["at"]
        == stage(v, "sheltered")["at"] - (6 if heavy else 0)
        and handed["point"] == "area31"
        and handed["wake"] == WAKE
        and handed["stable"] == "stable"
        and all(z["at"] == "area31" for z in stage(v, "sheltered")["positions"])
        and any(
            e["kind"] == "attended"
            and e["actor"] == "warlock"
            and e["target"] == "cleric"
            and e["status"] == "stable"
            and e["at"] == stage(v, "sheltered")["at"]
            for e in v["treatment"]
        ),
        "no actual relief",
    )
    require(
        patrol["positions"][1]["at"] == "area31"
        and any(
            e["kind"] == "kept-watch"
            and e["at"] == START
            and e["actor"] == "warlock"
            and e["point"] == "area31"
            and "cleric" in e["patients"]
            and e["since"] == first[0]["at"]
            for e in v["treatment"]
        ),
        "not under care",
    )
    require(
        not any(e["id"] == "cleric" and e["at"] < WAKE for e in v["blastsTaken"])
        and not any(a[1] == "cleric" and 138 < a[0] < WAKE for a in v["turns"]),
        "wall penetrated or premature turn",
    )
    require(
        not any(
            "cleric" in e["positions"]
            for e in v["fog"]
            if "positions" in e and e["at"] < WAKE
        ),
        "foreign courtyard square",
    )
    if v["at"] >= WAKE:
        wake = [x for x in events(v, "stable-recovery") if x["actor"] == "cleric"]
        require(
            wake and wake[0]["at"] == WAKE and wake[0]["amount"] == 1,
            "no natural recovery",
        )


def agreement(v, old, cutoff):
    require(before(v, cutoff) == before(old, cutoff), "different prefix")


def matched(v, old):
    require(stage(v, "patient") == stage(old, "patient"), "different earlier day")
    agreement(v, old, 138)
    a, b = stage(v, "west"), stage(old, "west")
    require(
        a["actors"] == b["actors"]
        and a["alert"] == b["alert"]
        and a["key"] == b["key"]
        and [(r["id"], r["at"]) for r in a["positions"] if r["id"] != "cleric"]
        == [(r["id"], r["at"]) for r in b["positions"] if r["id"] != "cleric"],
        "unmatched guard",
    )
    for k in ("spells", "salvos", "hitsWest"):

        def contact(x, k=k):
            return [
                h
                for h in x[k]
                if START <= (h["at"] if isinstance(h, dict) else h[0]) < 14436
            ]

        require(contact(v) == contact(old), "unmatched volley " + k)
    require(
        [
            e
            for e in v["west"]
            if e["kind"] in ("west-warning", "west-arrival", "west-link")
        ]
        == [
            e
            for e in old["west"]
            if e["kind"] in ("west-warning", "west-arrival", "west-link")
        ],
        "changed trigger",
    )


def resource(v, baseline):
    variant = v["q"]["variant"]
    agreement(v, baseline, WAKE)
    spells = [e for e in v["spells"] if e[0] >= WAKE and e[1] == "cleric"]
    if variant == "bed-rest":
        (a,) = events(v, "ward-bed-rest")
        (b,) = events(v, "ward-rest-finished")
        require(
            a["at"] + 3600 == b["at"]
            and a["point"] == b["point"] == "area31"
            and a["hp"] == 1
            and b["hp"] > 1
            and a["hd"] > b["hd"] >= 0
            and a["slot"] == b["slot"]
            and any(
                x["actorId"] == "cleric" and x["completed"] and x["at"] == b["at"]
                for x in v["dutyTime"]
            )
            and any(
                t["start"] < b["at"] < t["at"]
                for t in v["research"]
                if t["kind"] == "reading-complete"
            )
            and v["alert"]["project"] == 3
            and not v["alert"]["physicalExitOpen"],
            "unpaid simultaneous rest",
        )
    else:
        forbidden = {
            "no-healing": {"cast-cure-wounds", "cast-healing-word"},
            "no-guardians": {"cast-spirit-guardians"},
            "no-gate-aid": {"cast-dispel-magic"},
        }[variant]
        require(
            not any(h[2] in forbidden for h in spells)
            and not events(v, "ward-bed-rest"),
            "missing ablation",
        )


def route_geometry(mode, key, v):
    ok = grid_policy.consistent
    require(v["q"]["lane"] == mode, "wrong ruler")
    for e in v["originProof"]:
        ok(
            cloud_check.mesh.range_cost(
                mode,
                next(
                    d["from"]
                    for d in v["contest"]
                    if d["kind"] == "proxy-declare" and d["token"] == e["token"]
                ),
                e["vertex"],
            )
            == e["fee"]
            <= 150,
            "unverified origin",
        )
    for e in v["contest"]:
        if e["kind"] == "proxy-answer":
            ok(
                cloud_check.span(mode, e["from"], e["to"]) == e["feet"] <= 60,
                "counter distance",
            )
    for e in cloud_check.selected(v, "sight"):
        pos = e["positions"]
        for g, seen in e["visibleTo"].items():
            expected = [
                x
                for x in TEAM
                if x in pos and cloud_check.sight(pos[g], pos[x], e["centre"])
            ]
            ok(seen == expected, "sight between rooms")
    expenses = Counter()
    diagonals = Counter()
    for e in cloud_check.selected(v, "step"):
        a, b = cloud_check.cells(e["from"], e["to"])
        turn = e["turn"]
        diagonals[turn] += a == 5
        fee = b + 5 * int(mode == "alternating" and a == 5 and diagonals[turn] % 2 == 0)
        expenses[turn] += fee
        ok(
            b == 5 and e["feet"] == fee and 0 <= e["left"] <= 30 - expenses[turn],
            "invalid diagonal payment",
        )
    if "relief" not in v:
        return
    for e in steps(v, "relief-turn"):
        for h in e["saves"]:
            ok(
                cloud_check.span(mode, e["origin"], e["positions"][h["id"]])
                == h["feet"]
                <= 30,
                "censure distance",
            )
    for e in (
        steps(v, "relief-step")
        + steps(v, "relief-approach")
        + cloud_check.selected(v, "aid")
    ):
        cells = [cloud_check.cells(a, b) for a, b in zip(e["path"], e["path"][1:])]
        price = 5 * (
            len(cells)
            + (sum(a == 5 for a, b in cells) // 2 if mode == "alternating" else 0)
        )
        ok(
            all(b == 5 for a, b in cells) and e["feet"] == price <= 30,
            "movement overspent",
        )
        if "patient" in e:
            ok(cloud_check.span(mode, e["path"][-1], e["patient"]) == 5, "out of reach")


def turns(v):
    q = v["q"]
    uses = steps(v, "relief-turn")
    require(
        len(uses) <= 3
        and v["relief"]["channel"] == 3 - len(uses)
        and len(uses) == sum(t[2] == "ward-turn" for t in v["turns"])
        and (q["censure"] or not uses),
        "spent unearned Channel",
    )
    extra = ["saved-ward", q["retry"], q["repeat"]] if q.get("repeat") else []
    for j, e in enumerate(uses, start=1):
        rd = friendly_check.dice(q, "west-sear", j, *extra)
        require(
            e["ordinal"] == j
            and e["balance"] == 4 - j
            and e["left"] == 3 - j
            and e["dc"] == 17
            and e["wis"] == 5
            and sum(rd(8) for _ in range(5)) == e["raw"]
            and [e["at"], "cleric", "ward-turn", "main", None, None] in v["turns"],
            "missing censure action",
        )
        intended = set()
        for h in e["saves"]:
            who = h["id"]
            face = friendly_check.dice(q, "west-turn", j, who, *extra)(20)
            require(
                who.startswith("west-")
                and h["mod"] == (1 if who == "west-0" else 3)
                and h["face"] == face
                and h["fail"] == (face + h["mod"] < 17),
                "wrong resistance",
            )
            if h["fail"]:
                intended.add(who)
        require(
            {x["id"] for x in e["hits"]} == intended
            and all(
                h["amount"] == e["raw"]
                and h["type"] == "radiant"
                and any(
                    d["id"] == h["id"]
                    and d["at"] == e["at"]
                    and d["amount"] == h["amount"]
                    and d["by"] == "cleric"
                    and not d.get("stand")
                    for d in v["hitsWest"]
                )
                for h in e["hits"]
            ),
            "unapplied radiant damage",
        )
    return uses


def relief(v, old):
    q = v["q"]
    require(old["stop"] == "await response", "wrong stop")
    writing = steps(v, "relief-writing")
    reads = steps(v, "relief-read")
    checks = stage(v, "after patrol")
    require(
        checks == stage(old, "after patrol")
        and not any(h["hp"] for h in checks["positions"]),
        "different crisis",
    )
    require(
        [e["part"] for e in writing] == (list(range(4)) if q["message"] else [])
        and all(
            [e["at"], "warlock", "ward-write", "main", None, None] in v["turns"]
            for e in writing
        )
        and len({e["at"] for e in writing}) == len(writing),
        "missing author time",
    )
    if "searchAfter" in q:
        (approach,) = steps(v, "relief-approach")
        (found,) = steps(v, "relief-found")
        (entry,) = steps(v, "relief-enter")
        (opened,) = steps(v, "relief-door")
        require(
            approach["at"] == opened["at"] == checks["at"] + 6 * (1 + q["searchAfter"])
            and found["at"] == entry["at"] == approach["at"] + 6
            and entry["feet"] == 30
            and found["found"] == ["cleric"]
            and found["room"] == "area31"
            and found["hp"] == int(found["at"] >= WAKE)
            and len(reads) == int(found["at"] > WAKE)
            and not v["passed"]
            and v["stop"] == "contact at bed",
            "bad investigation",
        )
        return
    if not writing:
        require(
            not reads and v["stop"] == "direction unknown" and v["at"] == WAKE,
            "secret route",
        )
        return
    require(
        len(reads) == 1
        and reads[0]["point"] == "area31"
        and reads[0]["at"] == WAKE
        and reads[0]["hp"] == 1,
        "unread message",
    )
    cure = next(s for s in steps(v, "self-cure") if s["at"] < 14760)
    (sight,) = steps(v, "relief-sight")
    require(
        sight["at"] == WAKE + 18
        and cure["at"] == WAKE + 12
        and len(cure["faces"]) == 8
        and cure["before"] == 1
        and cure["after"] == sum(cure["faces"]) + 6
        and [WAKE + 6, "cleric", "stand", "movement", None, None] in v["turns"]
        and [WAKE + 12, "cleric", "cast-cure-wounds", 4, "slot", "cleric"]
        in v["spells"]
        and [WAKE + 18, "cleric", "walk", "movement", "area32", None] in v["turns"],
        "unpaid return",
    )
    uses = turns(v)
    if uses:
        require(
            set(sight["targets"]) == {h["id"] for h in uses[0]["saves"]},
            "missed threat",
        )
    if "reappear" in q:
        drive = next(e for e in uses if e["drivenOff"])
        (flee,) = steps(v, "relief-flee")
        require(
            flee["at"] == drive["at"] + 6
            and flee["feet"] == 30
            and flee["id"] == "west-4",
            "immobile guard",
        )
        if v["at"] >= drive["at"] + 60:
            (loss,) = steps(v, "relief-expire")
            require(
                loss["duration"] == 60
                and len(steps(v, "relief-back")) == int(q["reappear"]),
                "wrong control",
            )
            require(
                not any(
                    e["kind"] == "proxy-declare"
                    and e["host"] == flee["id"]
                    and drive["at"] < e["at"] < loss["at"]
                    for e in v["contest"]
                ),
                "incapacitated borrowing",
            )
    if not v["passed"]:
        return
    patients = [
        x
        for x in v["treatment"]
        if x["kind"] == "attended" and x["actor"] == "cleric" and x["at"] >= sight["at"]
    ]
    require(
        {h["target"]: h["status"] for h in patients[:3]}
        == {"wizard": "dead", "warlock": "dead", "rogue": "stable"},
        "unknown status",
    )
    require(
        [patients[0]["at"], "cleric", "take", "free", "rebel-key", None] in v["turns"]
        and any(
            e[0] >= patients[2]["at"]
            and e[1:3] == ["cleric", "cast-healing-word"]
            and e[5] == "rogue"
            for e in v["spells"]
        )
        and steps(v, "relief-assembly")[0]["members"] == ["cleric", "rogue"]
        and all(s[1] not in ("warlock", "wizard") for s in v["turns"] if s[0] >= WAKE),
        "unearned help",
    )
    require(
        v["stored"]["leader"] == "cleric"
        and len(
            [
                z
                for z in v["research"]
                if z["kind"] == "reading-complete" and z["actor"] == "cleric"
            ]
        )
        == 2,
        "missing research",
    )


def one_pulse(v):
    """Exact probability of dropping all witnessable targets with one shared radiant roll."""
    (sight,) = steps(v, "relief-sight")
    living = {e["id"]: e["hp"] for e in stage(v, "after patrol")["positions"]}
    require(living["cleric"] == 0 and len(sight["targets"]) > 0, "wrong timing")
    pulse = steps(v, "relief-turn")[0]
    saves = Fraction(1)
    for h in pulse["saves"]:
        saves *= Fraction(16 - h["mod"], 20)
    high = max(t["hp"] for t in pulse["saves"])
    dice = Counter(sum(xs) for xs in product(range(1, 9), repeat=5))
    return saves * Fraction(sum(n for k, n in dice.items() if k >= high), 8**5)


def contribution(old, new):
    """Keep the full no-newcomer result. Pair actual objectives, never union the branches."""
    require(
        old["q"]["aid"] == "original" and old["external"] is None and not old["joined"],
        "invalid control",
    )
    for r in (old, new):
        require(r["q"]["aid"] in ("original", "assisted", "delegate"), "unbound roster")
        s = stage(r, "at rendezvous")
        require(
            len(s["positions"]) == 4
            and all(
                x["dead"] for x in s["positions"] if x["id"] in ("wizard", "cleric")
            )
            and s["key"]["holder"] == "rogue"
            and s["key"]["at"] == "gatehouse"
            and r["option"][-1]["observed"] == "dead",
            "unconfirmed substitution",
        )
    require(
        old["q"] | {"aid": new["q"]["aid"]} == new["q"]
        and old["branch"][:-1] == new["branch"][:-1]
        and old["option"] == new["option"],
        "unpaired admission",
    )
    cutoff = stage(old, "at rendezvous")["at"]
    agreement(new, old, cutoff)
    x = new["external"]
    if x is not None:
        events = new["joined"]
        require(
            events[0][:3] == [cutoff, "new-wizard", "introduce-newcomer"]
            and [e[2] for e in events[:4]]
            == ["introduce-newcomer", "interview", "report", "entry-circle"]
            and events[2][1] == "rogue"
            and events[2][0] - events[1][0] == 6
            and x["hp"] == 56
            and x["mod"] == 9
            and x["where"] == "g33-rim"
            and x["prepared"]
            and x["initial"] == [4, 3, 3, 3, 1, 0, 0, 0, 0],
            "bad entrant",
        )
        if new["q"]["aid"] == "assisted":
            require(
                x["slots"] == [4, 3, 2, 3, 1, 0, 0, 0, 0]
                and len(events) == 5
                and events[-1][1:]
                == ["new-wizard", "cast-dispel-magic", "main", "g33", 3]
                and all(y[1] == "rogue" and y[-2] for y in new["rolls"][1:]),
                "unpaid advantage",
            )
        else:
            require(
                x["slots"] == x["initial"]
                and [e[2] for e in events[4:]] == ["give", "disrupt", "give"]
                and new["rolls"][-1][1] == "new-wizard"
                and stage(new, "replacement action")["key"]["holder"] == "new-wizard",
                "missing handoff",
            )
    require(
        all(e["id"] != "new-wizard" for e in new["final"]),
        "counted a newcomer in survival",
    )

    def goals(v):
        return {g: g in v["halted"] for g in ("g31", "g33")} | {"passage": v["passed"]}

    a, b = goals(old), goals(new)

    def total(result):
        return sum(
            w * int(result[g]) for g, w in [("g31", 45), ("g33", 45), ("passage", 10)]
        )

    return {
        "original": total(a),
        "extended": total(b),
        "additional": total({g: b[g] and not a[g] for g in a}),
        "lost": total({g: a[g] and not b[g] for g in a}),
        "same": total({g: a[g] and b[g] for g in a}),
        "oldHP": next(z["hp"] for z in old["final"] if z["id"] == "rogue"),
        "newHP": next(z["hp"] for z in new["final"] if z["id"] == "rogue"),
        "seconds": new["at"] - old["at"],
    }
