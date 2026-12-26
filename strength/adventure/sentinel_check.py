"""Paired, source-bound verifications for the 2E third-turn decision."""

from collections import Counter

from . import (
    conduit_report,
    grid_audit,
    grid_policy,
    legion_checks,
    sentinel_gate,
    sentinel_rules,
    vault_checks,
    vault_west,
)
from . import sentinel_channel as clash
from .chain_catalog import require

CONNECT = "cast-counterspell"
ROSTER = {"wizard", "cleric", "warlock", "rogue"}


def geometry(mode, key, v):
    conduit_report.geometry(
        mode,
        key,
        v
        | {"volley": v.get("volley", []), "approachMoves": v.get("approachMoves", [])},
    )
    taken = {}
    for move in v.get("approachMoves", []):
        i, t = move["actor"], move["at"]
        pos = tuple(move["to"])
        grid_policy.consistent(
            move["from"] == [-30, 0, 0]
            and pos in ((-5, -5, 0), (-5, 0, 0), (-5, 5, 0))
            and grid_audit.span(grid_audit.diff(move["from"], move["to"]), mode)
            == move["feet"]
            == 25
            <= move["speed"]
            and [t, i, "2e-guard-move", move["lane"]] in v["approachSteps"],
            "invalid contact",
        )
        for old, point in taken.items():
            if point == pos:
                grid_policy.consistent(
                    any(
                        h["id"] == old and h["at"] <= t and h["after"]["dead"]
                        for h in v["hitsWest"]
                    ),
                    "overlap",
                )
        grid_policy.consistent(i not in taken, "duplicate move")
        taken[i] = pos
    for swing in v.get("edges", []):
        if swing["kind"] == "blade":
            target = swing["target"]
            paid = taken.get(target) == tuple(swing["to"])
            if target.startswith("roaming-Zombie-"):
                paid = any(
                    row[0] <= swing["at"]
                    and row[1:] == [target, "2e-guard-move", "movement", "press33"]
                    for row in v["orders"]
                ) and swing["to"] == [-5, 0, 0]
            grid_policy.consistent(
                paid
                and grid_audit.span(grid_audit.diff(swing["from"], swing["to"]), mode)
                == swing["roll"]["distance"]
                == 5,
                "bad reach",
            )
    for e in v["lessons"] + v.get("contest", []):
        if e["kind"] in ("precaution", "proxy-answer", "proxy-declare"):
            feet = grid_audit.span(grid_audit.diff(e["from"], e["to"]), mode)
            limit = {"precaution": 120, "proxy-answer": 60, "proxy-declare": 120}[
                e["kind"]
            ]
            grid_policy.consistent(
                feet == e.get("feet", e.get("distance")) and feet <= limit,
                "illegal range",
            )
        if e["kind"] == "proxy-result":
            d = next(
                x
                for x in v["contest"]
                if x["kind"] == "proxy-declare" and x["token"] == e["token"]
            )
            for check in e["checks"]:
                if d["name"] == "Fireball":
                    grid_policy.consistent(
                        grid_audit.span(
                            grid_audit.diff(d["to"], check["position"]), mode
                        )
                        <= 20,
                        "outside blast",
                    )
                else:
                    grid_policy.consistent(
                        grid_audit.span(
                            grid_audit.diff(check["from"], check["to"]), mode
                        )
                        == check["distance"]
                        <= 120,
                        "incorrect ray",
                    )


def prefix(v, ref, until):
    require(
        v["branch"][:2] == ref["branch"][:2] and v["dutyTime"] == ref["dutyTime"],
        "different rest",
    )
    for name in (
        "turns",
        "spells",
        "salvos",
        "shots",
        "injury",
        "care",
        "hitsWest",
        "stocks",
        "learned",
        "windows",
        "west",
    ):

        def before(group):
            return [
                e for e in group if (e["at"] if isinstance(e, dict) else e[0]) < until
            ]

        require(before(v[name]) == before(ref[name]), "early change " + name)


def inventory(v):
    watch = v["branch"][1]
    require(watch["stage"] == "west" and watch["at"] == 14412, "different opening")
    for (actor, _, start), (name, _, now) in zip(
        watch["actors"], v["actors"], strict=True
    ):
        used = Counter(
            rank
            for t, i, op, rank, via, _ in v["spells"]
            if t >= watch["at"] and i == actor and via == "slot"
        )
        require(
            actor == name
            and sum(used.values()) == sum(start) - sum(now)
            and all(
                n - used[j] == m >= 0
                for j, (n, m) in enumerate(zip(start, now, strict=True), 1)
            ),
            "missing payment",
        )
    heard = [e for e in v["lessons"] if e["kind"] == "lesson"]
    rank = [e for e in v["lessons"] if e["kind"] == "precaution"]
    require(
        len(v["learned"]) == 4
        and {e["actor"] for e in v["learned"] if e["at"] == 6} == ROSTER,
        "no threat briefing",
    )
    require(
        len(heard) == 4 * int(v["q"]["lesson"])
        and (not heard or {x["actor"] for x in heard if x["at"] == 6} == ROSTER),
        "unheard method",
    )
    casts = [x for x in v["spells"] if x[2] == "cast-prevent"]
    require(
        len(rank) == len(casts) == int(v["q"]["lesson"]),
        "knowledge does not authorize a free casting",
    )
    for x in rank:
        require(
            x["actor"] == "wizard"
            and x["seen"]
            and x["prepared"]
            and x["known"]
            and "Dispel Magic" in x["grantId"]
            and "prepared" in x["grantId"]
            and x["at"] == x["start"] == 14430
            and x["end"] == 14490
            and x["rank"] == 5
            and casts == [[14430, "wizard", "cast-prevent", 5, "slot", x["target"]]]
            and [14430, "wizard", "cast-prevent", "main", x["target"], 5] in v["turns"],
            "invalid dispel",
        )
        survivors = {
            p["id"] for p in v["q"]["picket"]["people"] if p["type"] == "Dread Warrior"
        }
        for h in v["hitsWest"]:
            if h["at"] < 14430 and h["after"]["dead"]:
                survivors.discard(h["id"])
        require(
            survivors == {x["target"]}
            and any(
                e["at"] == 14418 and any(t[0] == x["target"] for t in e["seen"])
                for e in v["aims"]
            ),
            "unseen threat",
        )
    if "volley" in v:
        conduit_report.paid(v)
        require(
            len(v["volley"]) == 1 and v["volley"][0]["at"] == 14430, "different volley"
        )


def spells(v):
    q = v["q"]
    events = v["contest"]
    glow = {}
    tokens = set()
    active = {}
    slots = [4, 3, 3, 3, 3, 1]
    shields = {}
    held = set()
    commits = set()
    receipts = []
    counteruses = []
    charges = 3
    raised = set()
    for e in events:
        k = e["kind"]
        t = e["at"]
        if k == "proxy-awareness":
            require(
                q["delayAlert"]
                and e["book"] == 2
                and t == 14436
                and set(e["people"]) == sentinel_rules.covered(v),
                "false alarm",
            )
            raised.add(t)
            continue
        if k == "proxy-glow":
            require(
                e["id"] not in glow
                and t == e["first"] + 18
                and e["level"] == 2 + int(e["id"].startswith("roaming-")),
                "false trigger",
            )
            glow[e["id"]] = t
            raised.add(t)
            continue
        key = e["token"]
        host = e["host"]
        if k == "proxy-declare":
            require(
                key not in tokens
                and not active
                and host in glow
                and t >= glow[host]
                and t >= shields.get(host, 0)
                and (t, host) not in commits
                and not any(g == host and z == t for z, g, *_ in v["salvos"]),
                "double action",
            )
            require(
                q["proxy"] != "one" or not any(when == t for when, a in commits),
                "extra cast",
            )
            require(
                (e["name"], e["rank"])
                in (
                    ("Fire Bolt", 0),
                    ("Scorching Ray", 2),
                    ("Fireball", 3),
                    ("Fireball", 4),
                    ("Fireball", 5),
                    ("Fireball", 6),
                )
                and e["old"] == slots,
                "unavailable spell",
            )
            require(e["target"] in e["cluster"], "unknown target")
            if e["name"] == "Fireball":
                require(
                    len(e["cluster"]) >= 2
                    and (
                        not e["near"]
                        or (
                            q["proxy"] in ("expend", "high")
                            and len(e["cluster"]) >= 3
                            and e["near"] == ["west-0"]
                        )
                    ),
                    "friendly fire",
                )
            if e["rank"] == 6:
                require(
                    q["proxy"] == "high" and slots[5] == 1 and e["name"] == "Fireball",
                    "wrong upper slot",
                )
            active[key] = [e, None]
            commits.add((t, host))
            tokens.add(key)
            receipts.append([t, host, "borrow-action", "main", None, None])
            continue
        require(
            key in active
            and active[key][0]["at"] == t
            and active[key][0]["host"] == host,
            "no casting window",
        )
        declaration, response = active[key]
        if k == "proxy-answer":
            actor = e["hero"]
            marker = (actor, e["marker"])
            require(
                response is None
                and q["proxy"] != "observe"
                and actor in ("warlock", "wizard")
                and marker not in held
                and e["observed"] == {"casting": True, "conduit": host, "visible": True}
                and "Counterspell" in e["grantId"]
                and "prepared" in e["grantId"],
                "unearned reaction",
            )
            held.add(marker)
            require(
                e["rank"] == 5
                and all(
                    a - int(i == 5) == b >= 0
                    for i, (a, b) in enumerate(
                        zip(e["before"], e["after"], strict=True), 1
                    )
                ),
                "unpaid counterspell",
            )
            remote = q["proxy"] in ("remote", "resist")
            mod = 8 if remote else 3
            failed = e["face"] + mod < 17
            spent = failed and q["proxy"] == "resist" and charges > 0
            charges -= int(spent)
            cancelled = failed and not spent
            expected = t + 60 if cancelled and q["proxy"] != "once" else None
            require(
                e["dc"] == 17
                and e["face"] in range(1, 21)
                and e["modifier"] == mod
                and e["remote"] == remote
                and e["failed"] == failed
                and e["spent"] == spent
                and e["resistance"] == charges
                and e["interrupted"] == cancelled
                and e["until"] == expected,
                "wrong suppression",
            )
            if expected:
                shields[host] = expected
            receipts.append([t, actor, CONNECT, "reaction", key, 5])
            counteruses.append([t, actor, CONNECT, 5, "slot", host])
            active[key][1] = e
            continue
        require(k == "proxy-result", "unknown event")
        del active[key]
        cancelled = bool(response and response["interrupted"])
        require(
            e["interrupted"] == cancelled
            and e["level"] == declaration["level"] == 1 + len(raised),
            "altered warning",
        )
        hits = [h for h in v["blastsTaken"] if h["token"] == key]
        if cancelled:
            require(
                not hits and not e["checks"] and e["total"] is None,
                "countered spell did damage",
            )
        else:
            rank = declaration["rank"]
            if rank:
                slots[rank - 1] -= 1
            damage(declaration, e, hits)
        require(e["slots"] == slots and min(slots) >= 0, "wrong remote cost")
    require(
        not active
        and receipts == v["borrowed"]
        and counteruses == [s for s in v["spells"] if s[2] == CONNECT]
        and len(raised) + 1 == v["alert"]["book"]
        and all(h["token"] in tokens for h in v["blastsTaken"]),
        "different spell budget",
    )
    return commits


def damage(d, e, hits):
    wanted = []
    checks = e["checks"]
    if d["name"] == "Fireball":
        count = 5 + d["rank"]
        require(
            count <= e["total"] <= 6 * count
            and set(d["cluster"] + d["near"]) <= {x["g"] for x in checks},
            "mistargeted area",
        )
        for s in checks:
            faces = s["faces"]
            require(
                (not faces) == s["auto"] and all(1 <= n <= 20 for n in faces),
                "bad saving throw",
            )
            success = not s["auto"] and (
                (max(faces) if s["adv"] and not s["dis"] else min(faces))
                + s["modifier"]
                >= 17
            )
            expected = (
                0
                if success and s["evade"]
                else e["total"] // 2
                if success or s["evade"]
                else e["total"]
            )
            require(
                s["passed"] == success
                and s["amount"] == expected
                and (not s["evade"] or s["g"] == "rogue"),
                "failed save",
            )
            if expected:
                wanted.append((s["g"], expected))
    else:
        ray = d["name"] == "Scorching Ray"
        require(
            1 <= len(checks) <= (3 if ray else 1) and e["total"] is None,
            "wrong ray count",
        )
        for i, s in enumerate(checks, 1):
            f = min(s["faces"])
            require(
                s["beam"] == i
                and s["actor"] == d["host"]
                and len(s["faces"]) == 1 + int(s["edge"] == -1)
                and all(1 <= n <= 20 for n in s["faces"])
                and s["mod"] == 9
                and s["hit"] == (f == 20 or (f != 1 and f + 9 >= s["ac"])),
                "wrong ray",
            )
            dice = (2 if ray else 3) * (2 if f == 20 else 1)
            require(
                s["critical"] == (f == 20)
                and (
                    dice <= s["amount"] <= dice * (6 if ray else 10)
                    if s["hit"]
                    else s["amount"] == 0
                ),
                "wrong spell damage",
            )
            if s["hit"]:
                wanted.append((s["target"], s["amount"]))
    require(
        [
            (x["id"], x["amount"])
            for x in hits
            if x["at"] == d["at"] and x["by"] == d["host"]
        ]
        == wanted,
        "incomplete damage",
    )


def blade(v):
    steps = [e for e in v["edges"] if e["at"] < 20000]
    require(
        len(steps) == 2 and [x["kind"] for x in steps] == ["blade-aim", "blade"],
        "missing blade",
    )
    aim, cut = steps
    g = cut["target"]
    t = cut["at"]
    r = cut["roll"]
    require(
        g == "west-0"
        and cut["ammo"] == 20 - len(v["shots"])
        and cut["ammo"] == (3 if v["q"]["close"] else 0)
        and aim["at"] == t
        and aim["turn"] == cut["t"]
        and cut["sheathed"]
        and [x[2:5] for x in v["turns"] if x[:2] == [t, "rogue"]]
        == [
            ["draw", "free", "shortsword"],
            ["blade-aim", "bonus", None],
            ["blade-strike", "main", g],
        ],
        "wrong weapon",
    )
    require(
        r["edge"] == 1
        and len(r["faces"]) == 2
        and r["hit"]
        and cut["advantage"]
        and cut["sneak"]
        and r["mod"] == 9
        and r["ac"] == 14
        and r["critical"] == (max(r["faces"]) == 20)
        and cut["n"] == (12 if r["critical"] else 6)
        and cut["n"] + 5 <= cut["raw"] <= 6 * cut["n"] + 5
        and cut["amount"] == cut["raw"] // 2
        and any(
            x["at"] == t
            and x["id"] == g
            and x["by"] == "rogue"
            and x["amount"] == cut["amount"]
            and x["after"]["dead"]
            for x in v["hitsWest"]
        ),
        "incorrect sword strike",
    )
    if "higher" in v["q"]:
        return
    require(
        v["stop"] == "requested"
        and v["communications"][-1]["received"]
        and not v["passed"]
        and v["key"]["holder"] == "rogue",
        "unearned delivery",
    )


def medical(v):
    interrupted = {}
    resumes = {}
    for event in v["patients"]:
        who = event["actor"]
        if event["kind"] == "lost-stability":
            require(
                event["oldDue"] is not None
                and event["at"] < event["oldDue"]
                and any(
                    h["id"] == who
                    and h["at"] == event["at"]
                    and h["amount"] == event["amount"] > 0
                    and h["before"]["stable"]
                    and not h["after"]["stable"]
                    for h in v["blastsTaken"]
                ),
                "false injury",
            )
            interrupted[who] = event["oldDue"]
            resumes.pop(who, None)
        else:
            require(
                event["kind"] == "new-recovery"
                and event["due"] - event["at"] in (3600, 7200, 10800, 14400),
                "bad recovery",
            )
            resumes[who] = event["due"]
    for h in v["blastsTaken"]:
        if h["before"]["stable"]:
            require(h["id"] in interrupted, "missing reassessment")
    for e in v["treatment"]:
        if e["kind"] == "stable-recovery" and e["actor"] in interrupted:
            require(
                resumes.get(e["actor"]) == e["at"] != interrupted[e["actor"]],
                "old wake time",
            )
    steps = {x["stage"]: x for x in v["branch"]}
    if "two watchers" not in steps:
        return
    leave = steps["two watchers"]["at"]
    require(
        any(
            t <= leave and i == "warlock" and op == "bind-wounds" and g == "cleric"
            for t, i, op, _, g, _ in v["turns"]
        )
        and any(
            x["kind"] == "attended"
            and x["actor"] == "warlock"
            and x["target"] == "cleric"
            and x["status"] == "stable"
            and x["at"] == leave
            for x in v["treatment"]
        ),
        "unattended",
    )
    come = steps["reader returns"]["at"]
    require(
        leave < steps["witness awake"]["at"] < come <= steps["ward reunited"]["at"]
        and not any(leave < t < come and i == "warlock" for t, i, *_ in v["turns"]),
        "missing watch",
    )
    talk = next(
        t
        for t, i, op, _, g, _ in v["turns"]
        if i == "wizard" and op == "interview" and g == "kelson"
    )
    studied = [x for x in v["research"] if x["kind"] == "reading-complete"]
    require(
        len(studied) == 2
        and all(
            x["actor"] == "wizard" and talk <= x["start"] == x["at"] - 3600 < come
            for x in studied
        ),
        "unearned information",
    )
    require(
        all(
            any(
                p["id"] == "warlock" and p["hp"] and p["at"] == "area32"
                for p in steps[k]["positions"]
            )
            for k in ("two watchers", "reader returns")
        ),
        "missing attendant",
    )


def verify(v, start, fixed=False):
    q = v["q"]
    # Main spell limit is per turn, not per wall-clock second. Each off-turn
    # reaction has an independent signed cast and slot check below.
    actual = v | {"q": q | {"detail": q.get("returnGroup", q["detail"])}}
    if "higher" in q:
        sentinel_gate.gate(actual)
        pairs = [
            (x[0], x[1])
            for x in v["spells"]
            if x[4] == "slot" and x[2] not in ("cast-shield", CONNECT)
        ]
        require(len(pairs) == len(set(pairs)), "slot used twice on one turn")
        for s in v["edges"]:
            if s["kind"] != "blade" or not s["target"].startswith("roaming-"):
                continue
            at = s["at"]
            r = s["roll"]
            require(
                s["sheathed"]
                and s["amount"] == s["raw"]
                and r["edge"] == 1
                and s["advantage"]
                and s["sneak"] == r["hit"]
                and [x[2] for x in v["turns"] if x[:2] == [at, "rogue"]]
                == ["draw", "blade-aim", "blade-strike"],
                "unequipped weapon",
            )
    else:
        vault_checks.common(
            actual | {"spells": [x for x in v["spells"] if x[2] != CONNECT]}
        )
    inventory(v)
    if "patients" in v:
        medical(v)
    else:
        require(
            not any(h["before"]["stable"] for h in v.get("blastsTaken", [])),
            "needs stability handling",
        )
    if "edges" in v and q["retry"] == 24:
        blade(v)
    if "contest" not in v:
        vault_checks.shield(v)
        vault_west.west(v, start)
        return
    used = spells(v)
    # Other Shield windows are checked by the original sequence. No first-
    # level slots remain for the wizard when the proxy magic begins.
    windows = [e for e in v["windows"] if (e["at"], e["attacker"]) not in used]
    rays = [e for e in v["windows"] if (e["at"], e["attacker"]) in used]
    attempts = [
        (e["at"], e["host"], s)
        for e in v["contest"]
        if e["kind"] == "proxy-result"
        for s in e["checks"]
        if s.get("target") == "wizard"
    ]
    require(
        len(rays) == len(attempts)
        and all(
            (e["at"], e["attacker"], e["strike"]) == (t, i, s["beam"])
            and not e["old"][0]
            and not e["cast"]
            and e["slots"] == e["old"]
            and e["raw"] == s["hit"]
            for e, (t, i, s) in zip(rays, attempts, strict=True)
        ),
        "unpaid shield",
    )
    vault_checks.shield(v | {"windows": windows})
    live = sentinel_rules.covered(v)
    seen = {
        x["id"] for x in v["contest"] if x["kind"] == "proxy-glow" and x["at"] == 14436
    }
    require(
        len(live) > 0
        and (not seen if q["lesson"] else seen == ({min(live)} if fixed else live))
        and v["alert"]["book"] >= 2,
        "wrong activation",
    )
    if v["boundary"]:
        b = v["boundary"][0]
        require(
            b["level"] == 2 and q["returnGroup"] == clash.patrol(q, 2),
            "wrong alert table",
        )
        # The existing return verifier expects only this patrol's own ammo
        # and the increment in alert level since the column arrived.
        if "higher" in q:
            sentinel_gate.return_combat(v)
            return
        legion_checks.column(
            actual
            | {
                "stocks": [x for x in v["stocks"] if x["actor"].startswith("roaming-")],
                "alert": {"book": v["alert"]["book"] - b["level"]},
            },
            b["at"],
        )
    if v["stop"] == "requested":
        require(v["communications"][-1]["received"] and not v["passed"], "contact only")
