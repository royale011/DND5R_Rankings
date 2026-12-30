"""Replay invariants. A report, a legal action and a confirmed result are separate facts."""

from collections import Counter
from math import dist

from . import road_audit, road_records
from .chain_catalog import require
from .validation import digest


def cask(v, former, strict):
    kind, latch, s = v["kind"], v["latch"], v["spec"]
    q = s["q"]
    require(
        all(
            v[k] == former[k] == strict[k] for k in ("spec", "mark", "prefix", "moves")
        ),
        "changed road",
    )
    road_audit.camp(v)
    delivered = road_audit.transfer(v)
    old = road_audit.transfer(strict)
    track = v["examination"]["track"]
    probes = [e for e in track if e.get("interaction") == "probe apparent barrel"]
    operations = [e for e in track if e.get("operation")]
    locked = latch == "locked"
    require(
        latch in ("ordinary", "locked")
        and len(probes) == int(not old)
        and [e["operation"]["phase"] for e in operations]
        == (["open"] if locked else ["open", "take"]),
        "wrong number of attempts",
    )
    if probes:
        (e,) = probes
        (radio,) = [a for a in track if a["action"] == "describe route"]
        (scout,) = [
            a
            for a in track
            if a["action"] == "Study barrel image" and a["id"] == "rogue"
        ]
        (found,) = [
            a
            for a in track
            if a["action"] == "found-without-crossing" and a["id"] == "rogue"
        ]
        require(
            scout["passed"]
            and scout["at"] <= found["at"] < radio["at"] < e["at"]
            and e["source"]
            == {
                "at": radio["at"],
                "from": "rogue",
                "firsthandAt": found["at"],
                "to": "warlock",
                "channel": "voice",
                "topic": "apparent barrel",
            }
            and e["observer"] == e["id"] == "warlock"
            and e["recognized"]
            and not e["opened"]
            and e["holder"] is None
            and not e["located"]
            and e["at"] + 6 <= operations[0]["at"] < e["until"] == e["at"] + 60
            and e["feet"] <= 30
            and abs(e["feet"] - dist(e["from"], e["atImage"])) < 1e-7,
            "unwitnessed, borrowed or free opening",
        )
    for i, e in enumerate(operations):
        op = e["operation"]
        aim = op["aim"]
        h = op["hand"]
        require(
            e["channel"] == "main"
            and e["id"] == op["actor"] == aim["actor"] == "warlock"
            and op["at"] == e["at"] == aim["at"]
            and op["clear"]
            and 0 <= aim["feet"] <= 30
            and op["locked"] == locked
            and op["open"] == bool(i)
            and (
                not h
                and op["canCast"]
                and e["action"] == "Mage Hand"
                or h
                and h["owner"] == op["actor"]
                and e["action"] == "control Mage Hand"
                and 0 <= h["reach"] <= 30
                and h["until"] > e["at"]
            )
            and (
                not probes
                or h
                and h["until"] == probes[0]["until"]
                and aim["point"] == probes[0]["atImage"]
            )
            and (
                not i
                or e["received"]
                and op["free"]
                and op["quantity"] == 1
                and 0 <= op["weight"] == e["pounds"] <= 10
                and e["at"] >= operations[0]["at"] + 6
            ),
            "unpaid, out of reach or locked",
        )
    if locked:
        require(
            probes
            and not delivered
            and not v["report"]["changes"]
            and not v["report"]["gaps"]
            and v["report"]["stop"] == "empty-handed-at-camp"
            and operations[0]["interaction"] == "locked lid"
            and not operations[0]["opened"]
            and any(
                e["action"] == "returned-empty" and e["point"] == [600, -900, 0]
                for e in track
            ),
            "blocked return",
        )
        # Reuse the old audit for checks and movement only. It knows no locked lid.
        road_audit.examine(
            v
            | {
                "examination": v["examination"]
                | {"track": [e for e in track if e is not operations[0]]}
            },
            kind,
        )
    else:
        road_audit.examine(v, kind)
        normalized = [
            x | {"source": {"at": x["source"]["at"], "from": "rogue"}}
            if x in probes
            else x
            for x in track
        ]
        road_records.teamcheck(normalized, "warlock", v)
        require(
            delivered
            and all(
                v["report"][k] == x
                for k, x in former["report"].items()
                if k != "history"
            ),
            "changed delivery",
        )
    return dict(
        kind=kind,
        seed=q["seed"],
        route=q["scenario"]["variant"],
        latch=latch,
        strict=int(old),
        passage=probes[0]["at"] if probes else None,
        attempt=operations[0]["at"],
        reach=operations[0]["operation"]["aim"]["feet"],
        opened=int(not locked),
        taken=operations[1]["at"] if not locked else None,
        delivered=int(delivered),
        deliveryAt=v["report"]["receipt"]["at"] if delivered else None,
        at=v["report"]["at"],
    )


def draw(key, order="big", size=20):
    for j in range(64):
        n = int.from_bytes(bytes.fromhex(digest([*key, j]))[:4], order)
        if n < 2**32 - 2**32 % size:
            return n % size + 1
    raise ValueError("missing die")


def gallery(v, wall):
    q, r = v["q"], v["route"]
    a, b, c = r["scholar"], r["opener"], r["carrier"]
    done = [
        (t, i, op) for t, i, op, outcome in v["timeline"] if outcome == "completion"
    ]

    def time(i, name):
        return next((t for t, j, op in done if j == i and op == name), None)

    require(
        v["receipt"] == (v["holder"] == "recipient") == bool(time(c, "receipt"))
        and v["final"] == (v["error"] is None)
        and v["goals"]
        == [
            ["handoff", v["receipt"] if v["final"] else None],
            ["escape", True if v["final"] else None],
        ],
        "imaginary or discarded museum receipt",
    )
    if q["plan"] == "alone":
        require(
            a == b == c == "examined" and r["finder"] in (None, a),
            "helper on individual route",
        )
    kits = {e["holder"] for e in v["loan"]}
    counts = Counter()
    for at, i, action, dc, face, bonus, ok in v["checked"]:
        method = action
        if (
            wall
            and action == "investigate"
            and time(i, "public-visit")
            and at > time(i, "public-visit")
        ):
            method = "ore-wall"
        counts[i, method] += 1
        require(
            draw(["1C/check", q["seed"], i, method, counts[i, method]]) == face
            and (face + bonus >= dc) == ok
            and (action != "tools" or i in kits and dc in (10, 20))
            and (action != "investigate" or dc == 12 and counts[i, method] == 1),
            "unpaid or misassigned museum check",
        )
    for e in v["findings"]:
        source = "compare-stones" if e["topic"] == "jade" else "study-pedestal"
        require(
            e["from"] == a != e["to"]
            and e["channel"] == "voice"
            and time(a, source) == e["firsthandAt"] < e["at"]
            and (e["at"], a, "describe-finding") in done
            and (e["topic"] != "lock" or v["checked"][0][-1]),
            "borrowed comparison",
        )
    jade = time(b, "take-jade")
    swap = time(c, "swap")
    if jade:
        unlock = time(b, "break-case") or time(b, "pick-jade")
        require(
            unlock
            and time(a, "compare-stones") < unlock < jade
            and (
                b == a
                or any(
                    e["topic"] == "jade" and e["to"] == b and e["at"] < unlock
                    for e in v["findings"]
                )
            ),
            "jade before case",
        )
    if swap:
        require(
            jade
            and jade < swap
            and (b == c or time(b, "pass-jade") and jade < time(b, "pass-jade") < swap),
            "unearned swap",
        )
    if v["receipt"]:
        require(swap and swap < time(c, "receipt") < 14400, "no actual delivery")
    if not v["final"]:
        require(
            v["error"] == "unsupported-combat-continuation" and not v["receipt"],
            "wrong unknown outcome",
        )


def gate(v):
    q = v["q"]
    checks = v["rolls"]
    captures = [e for e in v["receipts"] if e[2] == "disrupt"]
    require(
        len(captures) == len(checks)
        and bool(v["proof"]) == v["passed"]
        and (
            not v["passed"]
            or v["reusable"]
            and v["proof"]["custodian"] == v["key"]["holder"] == "follow-lead"
            and v["proof"]["key"] == v["key"]["id"] == "rebel-key"
            and {
                e[1]
                for e in v["receipts"]
                if e[2] == "cross-black"
                and e[1].startswith("follow-")
                and e[0] <= v["proof"]["at"]
            }
            == {"follow-lead", "follow-partner"}
        ),
        "token or crossing missing",
    )
    counter = Counter()
    for e, (at, i, g, mod, floor, faces, adv, total) in zip(
        captures, checks, strict=True
    ):
        counter[g] += 1
        prefix = ["vault/transfer/v1", q["seed"], q["level"], g, counter[g], "arcana"]
        support = any(
            row[2] == "cast-dispel-magic" and row[5] == g and 0 <= at - row[0] <= 60
            for row in v["receipts"]
        )
        require(
            e[:4] == [at, i, "disrupt", "main"]
            and e[5] == g
            and mod == {"wizard": 9, "warlock": 4}[i]
            and floor == 1
            and adv == support
            and total == max(floor, *faces) + mod
            and faces == [draw([*prefix, k], "little") for k in range(1 + int(adv))],
            "unsupported disruption",
        )
    require(
        {g for at, i, g, m, f, fs, a, t in checks if t >= 15} == set(v["halted"]),
        "node credited without disruption",
    )
    for p in v["phases"]:
        initial = p["sequence"]
        if p["attempts"]:
            last = [z for name, z in initial if name != "return"][-1]
            require(
                last["alive"]
                and last["how"]
                and last["why"]
                and last["holds"]
                and last["rim"]
                and last["location"] == p["name"] + "-rim"
                and last["at"] <= p["attempts"][0][0],
                "missing authorization or information",
            )
        if p["id"] == "warlock" and p["attempts"]:
            require(
                any(
                    e[2] == "give"
                    and e[5] == "warlock"
                    and e[6] == "rebel-key"
                    and e[0] <= p["attempts"][0][0]
                    for e in v["receipts"]
                )
                and any(
                    e[2] == "report"
                    and e[5] == "warlock"
                    and e[0] <= p["attempts"][0][0]
                    for e in v["receipts"]
                ),
                "proxy authorization",
            )
    for t, i, op, ch, location in v.get("line", []):
        if op == "cross-white":
            require(
                ch == "movement"
                and any(x[:4] == [t, i, "2e-disengage", "main"] for x in v["line"]),
                "unpaid retreat",
            )
    for t, op, ch, key in v.get("passage", []):
        if op == "follow-white":
            require(
                ch == "movement"
                and any(
                    e["kind"] == "crossed-after-party"
                    and e["at"] == t
                    and e["feet"] == 10
                    and e["from"] == "white35-rim"
                    and e["landing"] == "white32-rim"
                    and any(
                        a["kind"] == "saw-crossing"
                        and a["observer"] == "troll35"
                        and a["seen"] == e["trail"]["seen"]
                        and a["at"] == e["trail"]["at"]
                        and 0 < t - a["at"] <= 6
                        for a in v["trail"]
                    )
                    for e in v["trail"]
                ),
                "pursuit without witness",
            )
    for n, (
        at,
        i,
        target,
        ammo,
        aim,
        threat,
        edge,
        assist,
        sneak,
        damage,
        hit,
    ) in enumerate(v.get("shots", []), 1):
        require(
            i == "rogue"
            and 0 <= ammo == 20 - n
            and sneak == (hit and (edge > 0 or edge == 0 and assist))
            and (hit or not damage),
            "invalid shortbow",
        )
    if "care" in v:
        require(not v["problem"], "unknown death save")
        due = {}
        for e in v["care"]:
            i, t = e.get("target", e["actor"]), e["at"]
            if e["kind"] == "fallen":
                require(e["after"]["hp"] == 0 and t <= e["next"] <= t + 6, "fall")
                due[i] = e["next"]
            if e["kind"] == "approach-save":
                require(
                    t == due[i]
                    and not e["before"]["hp"]
                    and not e["before"]["stable"]
                    and not e["before"]["dead"],
                    "early death save",
                )
                due[i] = t + 6
            if e["kind"] == "healing":
                require(
                    e["actor"] == "cleric"
                    and not e["before"]["dead"]
                    and not e["droppedObjectsRestored"]
                    and any(
                        d[:3] == [t, "cleric", "cast-healing-word"]
                        and d[5] == i
                        and d[3] >= 1
                        for d in v["spells"]
                    ),
                    "free recovery",
                )
                due.pop(i, None)

    if "salvos" in v:
        require(not q["tactic"].endswith("post") or not v["passage"], "left post")
        shots = Counter()
        for at, actor, ordinal, steps in v["salvos"]:
            shots[actor] += 1
            maximum = (
                3 if actor == "troll35" else 2 if actor.startswith("thayan") else 1
            )
            require(
                ordinal == shots[actor] and 1 <= len(steps) <= maximum,
                "invalid multiattack",
            )
            for j, (target, before, amount, after, crit) in enumerate(steps):
                require(
                    before > 0 and after == max(0, before - amount) and amount >= 0,
                    "damage out of order",
                )
                if j:
                    require(
                        (steps[j - 1][0] == target) == (steps[j - 1][3] > 0)
                        and (steps[j - 1][0] != target or steps[j - 1][3] == before),
                        "stale attack target",
                    )
                if actor in ("evoker", "apprentice-cell"):
                    n = (3 if actor == "evoker" else 1) * (1 + int(crit))
                    require(
                        (not crit and amount == 0 or n <= amount <= n * 10)
                        and any(
                            t <= at and i == actor and pos == "post32"
                            for t, i, pos in v["appearances"]
                        ),
                        "wrong caster",
                    )
