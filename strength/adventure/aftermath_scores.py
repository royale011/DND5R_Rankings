"""Report what happened to the original four separately from each task result."""

from . import survival_score as score
from .aftermath_audit import NAMES
from .field_profiles import require

TERMS = ("survival", "self", "allies", "together", "exit", "allOut")


def observation(q, r):
    day = q["day"]
    team = r["end"]
    witness = {}
    stats = {}
    if day == "2A":
        reached = [p[3] == "south-safe" for p in r["loc"]]
        safe = [s and not r["alive"] for s in reached]
        left = [
            True if s and not v[3] and (v[2] > 0 or v[4]) else False if v[3] else None
            for s, v in zip(safe, team, strict=True)
        ]
        e = r["events"]
        care = [x for x in e if x["action"] in ("Healing Word", "Cure Wounds")]
        witness = {
            "arrived": sum(reached),
            "fieldClear": not r["alive"],
            "resolved": r["finished"],
            "north": sum(
                pos == "south-safe" and not dead
                for id0, t, pos, hp, dead in r["arriving"][:4]
            ),
            "south": sum(
                pos == "south-safe" and not dead
                for id0, t, pos, hp, dead in r["arriving"][4:]
            ),
            "enemyEscapedWithFragment": r["escaped"] is not None,
            "preserved": not r["alive"] and r["escaped"] is None,
            "reported": r["received"] is not None,
            "heals": len(care),
            "partyHeals": sum(x["target"] in NAMES for x in care),
            "afterApproach": sum(
                x.get("first", 0) > x.get("distance", 0) for x in care
            ),
            "lifts": sum(x["action"] == "aid-lift" for x in e),
            "deliveredPatient": sum(
                x["action"] == "aid-set-down" and x["reason"] == "safety" for x in e
            ),
            "continued": "prior" in r and r["prior"]["at"] < r["now"],
            "medicine": sum(x["action"] == "aid-check" for x in e),
            "spare": sum(x["action"] == "Spare the Dying" for x in e),
            "deflections": sum(x["action"] == "escape-step" for x in e),
            "overlap": sum(x["action"] == "forced-overlap" for x in e),
            "partialCover": sum(x["action"] == "cover-assessed" for x in e),
        }
    elif day == "4D":
        point = r["objective"]
        arrived = [t == "retreat-safe" for t in point["rooms"]]
        reached = [r["loc"][t[0]] == "retreat-safe" for t in team]
        safe = reached
        left = [
            True if s and not v[3] and (v[2] > 0 or v[4]) else False if v[3] else None
            for s, v in zip(reached, team, strict=True)
        ]
        e = r["events"]
        witness = {
            "onTime": all(arrived),
            "aliveOnTime": all(arrived)
            and all(
                (hp > 0 or stable) and not dead for hp, dead, stable in point["team"]
            ),
            "disabled": point["disabled"],
            "mageStopped": not point["mageFree"],
            "postDeadline": r["now"] > 30,
            "heals": sum(x["type"] == "aid-heal" for x in e),
            "healedMembers": sum(
                len([z for z in x["portions"] if z[2] > 0])
                for x in e
                if x["type"] == "aid-heal"
            ),
            "spentNinth": sum(x["type"] == "aid-heal" and x["rank"] == 9 for x in e),
            "counteredCare": sum(
                x[1] in ("Healing Word", "Heal", "Mass Heal") and x[2] == "countered"
                for x in r["reactions"]
            ),
            "medicine": sum(x["type"] == "aid-check" for x in e),
            "lifts": sum(x["type"] == "aid-lift" for x in e),
            "drags": sum(x["type"] == "aid-lift" and x["drag"] for x in e),
            "crossedTogether": sum(
                x["type"] == "set-down" and x["why"] == "safety" for x in e
            ),
            "disabledAndOnTime": all(arrived) and point["disabled"],
        }
    elif day == "4A":
        first = r["views"][0]
        last = r["views"][-1]
        e = r["events"]
        frames = r["frames"]
        i = next(
            (k for k, frame in enumerate(frames) if all(p[0] == 0 for p in frame[3])),
            None,
        )
        after = frames[i + 1 :] if i is not None else []
        initiative = [x[2] for x in frames[:7]]

        def later(event):
            return (
                i is not None
                and (event["round"] - 1) * 7 + initiative.index(event["owner"]) > i
            )

        safe = [last["chamber"] and not r["gap"]] * 4
        # This encounter does not execute party movement out of Icecrown.
        left = [False if t[3] else None for t in team]
        witness = {
            "earlyHandoff": first["delivered"],
            "earlyClear": first["chamber"],
            "earlyDeath": sum(t[3] for t in first["team"]),
            "earlyDown": sum(not t[2] and not t[3] for t in first["team"]),
            "allZero": i is not None,
            "rose": any(any(x[0] for x in f[3]) for f in after),
            "dragonHelpAfter": any(
                x["kind"] == "enemy-defeated" and x["by"] == "Valithria" and later(x)
                for x in e
            ),
            "deliveredAfterZero": bool(
                after
                and last["delivered"]
                and any(x["kind"] == "crystal-handoff" and later(x) for x in e)
            ),
            "dragonAliveFree": last["dragon"]["bonds"] == "unbound"
            and last["dragon"]["alive"],
            "fieldClear": last["chamber"],
            "delivered": last["delivered"],
            "heals": sum(x["kind"] == "after-heal" and x["after"] > 0 for x in e),
            "medicine": sum(x["kind"] == "after-check" for x in e),
            "paused": r["paused"],
            "natural20": sum(x["kind"] == "mortality" and x["hp"] == 1 for x in e),
        }
    else:
        raise ValueError(day)
    codes = "".join(
        score.end_state(v[2], v[3], v[4], safe=s, pending=not s)
        for v, s in zip(team, safe, strict=True)
    )
    names = tuple(v[0] for v in team)
    values = score.facts(names, codes, left, names[1])
    stats.update(
        {
            "partySafe": all(x in "AH" for x in codes),
            "allPositive": all(x[2] > 0 for x in team),
            "noPositive": not any(x[2] for x in team),
            "allDead": all(x[3] for x in team),
            "dead": codes.count("D"),
            "unresolved": sum(c in "SU" for c in codes),
            "secure": sum(c in "AH" for c in codes),
            "stable": sum(v[4] for v in team),
            "gap": bool(r["gap"]),
            **witness,
        }
    )
    require(stats["dead"] + stats["unresolved"] + stats["secure"] == 4, "lost subject")
    return codes, stats, values


def key(q):
    return (
        q["day"],
        q.get("layout", q.get("opening", "street")),
        q["plan"],
        q["control"],
        q["seed"],
    )


def comparisons(day, condition, plan, ordinary, seed):
    if ordinary:
        return []

    def same(other):
        return day, condition, other, False, seed

    controls = {
        "2A": ("aid", "fallBack"),
        "4D": ("care", "carry", "rescue", "mass"),
        "4A": ("care",),
    }
    out = []
    if plan in controls[day] and not (day == "4A" and condition == "heal"):
        out.append(("reference", (day, condition, plan, True, seed)))
    variants = {
        "2A": {
            "aid": ("usual", "mundane", "forward"),
            "fallBack": ("aid", "ordinaryBack"),
        },
        "4D": {
            "care": ("leave", "mundane"),
            "restore": ("care", "leave"),
            "rescue": ("carry",),
            "mass": ("rescue",),
        },
        "4A": {"care": ("usual", "firstAid")},
    }
    for name in variants[day].get(plan, ()):
        out.append(("plan-" + name, same(name)))
    if day == "4A" and plan == "care" and condition == "mass":
        out.append(("opening-heal", (day, "heal", plan, False, seed)))
    return out
