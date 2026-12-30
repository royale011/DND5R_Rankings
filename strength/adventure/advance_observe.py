"""Independent after-combat checks for legal timing, actual payments and target identity."""

from fractions import Fraction
from functools import cache
from itertools import product

from . import advance_audit as audit
from .chain_catalog import require
from .cordon_grants import roll
from .validation import digest


def at(x):
    return audit.I.a.addr(x)


def body(x):
    return x["contact"]["operation"]


def outcome(x):
    return body(x)["stop"] or "open"


def involvement(x, side):
    q = x["q"]
    return {
        "case": q["posture"],
        "side": side,
        "grid": q["grid"],
        "level": q["level"],
        "seed": q["seed"],
        "driver": q["driver"],
    }


def combat(x):
    events = body(x)["log"]
    attacks = [e for e in events if e["type"] == "attack" and e["target"] == "wizard"]
    missiles = [e for e in events if e["type"] == "counter" and e["weapon"] == "Magic Missile"]
    return {
        "stop": outcome(x),
        "held": int(outcome(x) == "controlled"),
        "released": int(outcome(x) == "first-wolf"),
        "dead": sum(e["dead"] for e in body(x)["end"]["players"]),
        "wizardDead": int(x["crew"][0][2]),
        "targeted": len(attacks),
        "hit": sum(e["amount"] > 0 for e in attacks),
        "missiles": len(missiles),
        "mmDown": sum(e["amount"] >= e["before"] for e in missiles),
        "shield": sum(e["shield"] for e in attacks),
        "spare": sum(x["crew"][0][3]),
    }


def same_road(x, y):
    return all(x[k] == y[k] for k in ("crew", "sight", "stock", "clues", "who"))


def mage(ref, before, after):
    starts = ref["look"]["body"][0][3]
    lv = ref["q"]["level"]
    start, end = before["rest"]
    origin = start["slots"][0] + int(bool(before["armor"]))
    require(
        start["book"] == end["book"] == "wizard"
        and end["at"] - start["at"] == 3600
        and not start["used"]
        and end["used"]
        and end["slots"][0] == start["slots"][0] + 1
        and end["slots"][1:] == start["slots"][1:] == starts[1:]
        and starts[0] == min(lv + 1, origin + 1)
        and lv in (1, 2)
        and starts[0] == origin + 1
        and start["ac"] == end["ac"] == (15 if origin else 12)
        and bool(before["armor"]) == (origin > 0)
        and end["slots"] == before["look"]["body"][0][3],
        "short rest or spellbook",
    )
    for x in [before, after]:
        ticket = x["armor"]
        if ticket:
            a, b = ticket
            require(
                a[:3] == ["payment", b[1] - 6, "wizard"]
                and b[0] == "completion"
                and b[2] == "wizard"
                and a[3][0] == a[4][0] + 1
                and a[3][1:] == a[4][1:]
                and a[4] == b[3] == b[4]
                and a[5]["baseAC"] == 12
                and b[5]["baseAC"] == 15
                and b[5]["effect"] == "active"
                and b[1] + 28800 > x["now"]
                and (
                    (x is before and b[1] <= start["at"] and b[4] == start["slots"])
                    or (
                        x is after
                        and a[1] >= x["start"]
                        and a[3] == starts
                        and b[4] == x["look"]["body"][0][3]
                    )
                ),
                "unearned defense",
            )
        a = next(t for t in x["contact"]["party"] if t["id"] == "wizard")
        require(
            same_road(x["look"], ref["look"])
            and a["ac"] == (15 if ticket else 12)
            and x["look"]["at"] == ref["look"]["at"] + 6 * bool(ticket)
            and x["look"]["body"][1:] == ref["look"]["body"][1:]
            and x["look"]["body"][0][:3] == ref["look"]["body"][0][:3]
            and x["look"]["body"][0][4:] == ref["look"]["body"][0][4:]
            and a["slots"] == x["look"]["body"][0][3],
            "unrelated resource change",
        )
        require(
            x["look"]["watch"]
            == [
                {
                    **e,
                    **{
                        k: e[k] + 6 * bool(ticket) if e[k] else e[k]
                        for k in ("before", "after", "at", "closed", "expires", "prior")
                    },
                }
                for e in ref["look"]["watch"]
            ],
            "unexpected time shift",
        )
        # Same roster and rolls at arrival. The only allowable changes to the
        # earlier checkpoint are the independently verified AC and slots.
        party = [
            dict(e, ac=a["ac"], slots=a["slots"]) if e["id"] == "wizard" else e
            for e in ref["contact"]["party"]
        ]
        clean = dict(
            x,
            q={
                k: v
                for k, v in x["q"].items()
                if k not in ("entry", "hook", "picket", "forethought", "shaded", "follow")
            },
        )
        prior = {
            "q": clean["q"],
            "look": x["look"],
            "contact": dict(ref["contact"], party=party, actors=ref["contact"]["actors"][:6]),
        }
        audit.battle.actor_state(
            dict(clean, q=dict(clean["q"], picket="straight", hook="far")), prior, "full"
        )
    require(
        after["armor"] and audit.aligned(before) == audit.aligned(after if origin else ref),
        "different armor histories",
    )
    r = involvement(ref, "full") | {
        "beforeSlots": origin,
        "afterSlots": starts[0],
        "recovered": end["slots"][0] - start["slots"][0],
        "beforeCast": int(bool(before["armor"])),
        "afterCast": 1,
        "beforeTrace": digest(before),
        "afterTrace": digest(after),
    }
    for name, x in (("hold", ref), ("pre", before), ("post", after)):
        line = combat(x)
        require(
            line["missiles"] + line["shield"] + line["spare"] == x["look"]["body"][0][3][0],
            "other slot spend",
        )
        r.update({name + "_" + k: v for k, v in line.items()})
    return r


@cache
def odds(wis, hostile, boost, dc=15):
    # Full enumeration at the recorded choice, not a new strategy search.
    require(1 <= wis <= 3 and dc in (10, 15), "unknown profile")
    return sum(
        min(a, b if hostile else a) + wis + (extra if boost else 0) >= dc
        for a, b, extra in product(range(1, 21), range(1, 21), range(1, 5))
    )


def handoff(ref, x, side):
    q = x["q"]
    o = body(x)
    u = x["follow"]
    kind = q["follow"]
    require(
        u["gear"] == "cleric"
        and u["exit"] == ref["now"]
        and x["now"] == u["end"]
        and outcome(ref) == "controlled"
        and audit.aligned(ref) == audit.aligned(x)
        and ref["look"] == x["look"]
        and u["stop"] == o["stop"]
        and not x["armor"]
        and not x["rankEligible"]
        and not any(m["type"] == "release" for m in o["log"]),
        "bad handoff",
    )
    return check_actions(x, side, u, o, kind)


def free_chance(checks):
    """One check for the pack each round, using the chapter's Wolf (+1)."""
    require(type(checks) is int and checks >= 0, "bad number of checks")
    fastened, loose = Fraction(1), Fraction(0)
    for _ in range(checks):
        fastened, loose = fastened * Fraction(13, 20), loose * Fraction(8, 20) + fastened * Fraction(7, 20)
    return 1 - fastened - loose


def risk(x, u):
    # This sensitivity stops BEFORE the next action resolves. A hypothetical
    # early release invalidates the quiet continuation, never grants both.
    w = x["contact"]
    players = {a["id"]: a["point"] for a in w["party"]}
    first = None
    for event in w["operation"]["log"]:
        if event["type"] == "move" and event["id"] in players:
            players[event["id"]] = event["end"]
        if event.get("chase") and first is None:
            first = event["at"]
            require(event["target"] in ("watch-a", "watch-b") and u["open"] <= first, "wrong provocation")
        if first is not None:
            require(
                event["type"] != "attack"
                and any(
                    p[1] == 11
                    and 10 <= p[0] <= 12
                    and audit.gate.feet(x["q"]["grid"], p, players["cleric"]) <= 40
                    for p in players.values()
                ),
                "interrupted visibility",
            )
    end = u["calm"]["at"] if u["calm"] else u["closed"]
    if first is not None:
        require(
            any(p["point"][1] == 11 and p["hp"] > 0 for p in w["operation"]["end"]["players"]), "no witness"
        )
    delay = end - first if first is not None else 0
    # No count on a tie with the endpoint. These are clock sensitivities only.
    late = max(0, (delay - 1) // 6)
    soon = late + int(first is not None)
    return {
        "shotAt": first,
        "untilAction": delay,
        "lateChecks": late,
        "earlyChecks": soon,
        "lateIfProvoked": str(free_chance(late)),
        "earlyIfProvoked": str(free_chance(soon)),
    }


def check_actions(x, side, u, o, kind):
    revealing = [e for e in o["log"] if e["type"] in ("lit", "uncover")]
    require(
        len(revealing) == 1
        and u["kind"] == revealing[0]["type"]
        and u["open"] == revealing[0]["at"]
        and u["until"] == (x["look"]["light"] if u["kind"] == "uncover" else u["open"] + 3600)
        and u["end"] == u["closed"] < u["until"]
        and u["body"] == u["after"],
        "timing of light or unattended casualty",
    )
    help = u.get("guidance")
    c = u["calm"]
    order = (["encourage-handler"] if help else []) + (["settle-wolves"] if c else []) + ["screen-light"]
    require([e["key"] for e in u["actions"]] == order and (kind == "screen") == (not c), "unpaid sequence")
    stamp = u["exit"]
    for step in u["actions"]:
        require(
            step["before"] == stamp
            and step["at"] >= stamp + 6
            and step["id"] == (c["id"] if step["key"] == "settle-wolves" else "cleric"),
            "borrowed turn",
        )
        stamp = step["at"]
    require(stamp == u["closed"], "unpaid covering")
    r = involvement(x, side) | {
        "plan": kind,
        "kind": u["kind"],
        "open": u["open"],
        "exit": u["exit"],
        "closed": u["closed"],
        "spent": stamp - u["exit"],
        "remaining": u["until"] - stamp,
        "trace": digest(x),
    }
    r.update(risk(x, u))
    if not c:
        return r
    positions = {a["id"]: a["point"] for a in o["end"]["players"] if a["hp"] > 0}
    require(
        {v["id"] for v in u["choices"]}
        == {k for k, p in positions.items() if p[1] == 11 and 10 <= p[0] <= 12}
        and c["id"] in positions
        and c["id"] in [v["id"] for v in u["choices"]]
        and c["mod"] == max(v["wis"] for v in u["choices"])
        and c["at"] == u["actions"][-2]["at"]
        and c["dc"] == 15,
        "false contact",
    )
    for v in u["choices"]:
        mod = 3 if v["id"] == "cleric" else 2 if v["id"] == "wizard" and side == "ref" else 1
        require(v["wis"] == mod, "unexpected skill")
    feet = audit.gate.feet(x["q"]["grid"], positions["cleric"], positions[c["id"]])
    require(bool(help) == (kind in ("touched", "neutralHelp") and feet <= 5), "contact changed")
    if help:
        require(
            help["who"] == "cleric"
            and help["target"] == c["id"]
            and help["distance"] == feet
            and help["at"] == u["actions"][0]["at"]
            and help["expires"] == help["at"] + 60 > c["at"]
            and help["skill"] == "Animal Handling",
            "false guidance",
        )
    hostile = kind in ("hostile", "touched")
    seed = x["q"]["seed"]
    a = roll(seed, 20, "H3", "soothe", c["id"], "first")
    b = roll(seed, 20, "H3", "soothe", c["id"], "second") if hostile else None
    d = roll(seed, 4, "H3", "Guidance", c["id"]) if help else 0
    require(
        c["die"] == a
        and c.get("other") == b
        and c.get("extra", 0) == d
        and c["passed"] == (min(a, b or a) + d + c["mod"] >= 15),
        "changed response",
    )
    return r | {
        "who": "replacement" if side == "ref" and c["id"] == "wizard" else c["id"],
        "key": f"{seed}/{c['id']}",
        "bonus": c["mod"],
        "feet": feet,
        "guided": int(bool(help)),
        "hostile": int(hostile),
        "first": a,
        "second": b,
        "extra": d,
        "passed": int(c["passed"]),
        "ways": odds(c["mod"], hostile, bool(help)),
        "total": 1600,
        "foodIfProvided": odds(c["mod"], hostile, bool(help), 10),
    }
