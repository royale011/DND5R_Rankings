"""Compare outcomes only on paired openings. Keep the single alarm off the population denominator."""

from collections import Counter, defaultdict
from fractions import Fraction as F

from . import rejoin_stats
from .chain_catalog import require


def key(q):
    return q["level"], q["seed"], q["lane"]


def mode(q):
    return (*key(q), q["arm"], q["shield"])


def stage(v):
    return rejoin_stats.label(v)


def early(v):
    return bool(v["passed"] and len(v["halted"]) == 2)


def numbers(v):
    window = v.get("windows", [])
    return {
        "full": int(early(v)),
        "handoff": int(v["passed"]),
        "both": int(len(v["halted"]) == 2),
        "dead": sum(a["dead"] for a in v["final"]),
        "down": sum(not a["hp"] and not a["dead"] for a in v["final"]),
        "fallen": sum(z["kind"] == "fallen" for z in v["care"]),
        "healthy": int(all(a["hp"] for a in v["final"])),
        "hp": sum(g["hp"] for g in v["final"]),
        "high": sum(
            a == "cleric" and r == 4 and route == "slot"
            for t, a, op, r, route, who in v["spells"]
        ),
        "first": v["actors"][0][2][0],
        "second": v["actors"][0][2][1],
        "reserves": v["actors"][1][2][3],
        "shield": sum(bool(e["cast"]) for e in window),
        "upcast": sum(e["cast"] == 2 for e in window),
        "missedPayment": sum(bool(e["cast"] and not e["stopped"]) for e in window),
        "additional": sum(e["prior"] and e["stopped"] for e in window),
        "averted": sum(e["stopped"] for e in window),
        "started": sum(bool(e["cast"]) and e["own"] for e in window),
        "prepared": int(bool(v["invested"])),
        "tried": int(bool(v.get("banish", []))),
        "away": sum(
            e["kind"] == "exile-attempt" and e["away"] for e in v.get("banish", [])
        ),
        "lifeline": len(v.get("sparks", [])),
        "alarm": int(v["stop"] == "alert"),
    }


def day_rows(groups):
    raw = []
    summary = defaultdict(Counter)
    for block, arms in groups.items():
        refs = {
            "all": "off",
            "disclosure": "blocked",
            "reply": "reserve",
            "defense": "off",
            "new": "hold",
            "adjusted": "hold",
        }
        against = refs[block]
        for arm, rows in arms.items():
            require(arms[against].keys() == rows.keys(), "different openings")
            for k, v in sorted(rows.items()):
                level, seed, ruler = k
                b = arms[against][k]
                old = numbers(b)
                info = numbers(v)
                gains = {
                    "more": int(info["full"] > old["full"]),
                    "fewer": int(info["full"] < old["full"]),
                    "fewerDead": int(info["dead"] < old["dead"]),
                    "moreDead": int(info["dead"] > old["dead"]),
                }
                spent = v["invested"][0]["at"] if v["invested"] else None
                heard = v.get("news", [])
                noted = heard[0]["at"] if heard else None
                raw.append(
                    dict(
                        block=block,
                        arm=arm,
                        ref=against,
                        level=level,
                        seed=seed,
                        mode=ruler,
                        at=v["at"],
                        was=stage(b),
                        now=stage(v),
                        notice=noted,
                        aid=spent,
                        **info,
                        **gains,
                    )
                )
                for part in ("all", str(level)):
                    summary[block, arm, against, ruler, part].update(
                        dict(n=1, **info, **gains)
                    )
    totals = []
    for (block, arm, ref, ruler, part), n in sorted(summary.items()):
        expected = 128 if block == "all" else 32
        require(
            n["n"] == (expected if part == "all" else expected // 2)
            and n["full"] <= n["handoff"] <= n["n"]
            and n["averted"] == n["shield"] - n["missedPayment"] + n["additional"],
            "counting",
        )
        totals.append(dict(block=block, arm=arm, ref=ref, mode=ruler, part=part, **n))
    return raw, totals


def alert_row(tag, v):
    q = v["q"]
    events = v["west"]
    raw = v["turns"]
    support = [
        s
        for s in raw
        if s[0] >= 14412
        and s[1] in ("rogue", "warlock")
        and s[2] in ("cast-eldritch-blast", "fire-shortbow")
    ]
    link = next((e for e in events if e["kind"] == "west-link"), None)
    action = next(
        (
            e
            for e in v["treatment"]
            if e["kind"] == "attended" and e["at"] > 14412 and e["target"] == "wizard"
        ),
        None,
    )
    benefit = [e for e in v["spells"] if e[0] >= 14412 and e[2] == "cast-fireball"]
    return dict(
        group=tag,
        arm=q["arm"],
        shieldRule=q["shield"],
        mode=q["lane"],
        restChoice=int(q["watchRest"]),
        heard=int(q["hears"]),
        approach=q.get("priority", "ordinary"),
        spread=int(q.get("split", tag == "darts")),
        activated=int(bool(events)),
        completedRests=len(v["dutyTime"]),
        signal=events[0]["at"] if events else None,
        firstSupport=support[0][0] if support else None,
        fireballs=" ".join(str(x[3]) for x in benefit),
        diverted=sum(len(e["hits"]) for e in v.get("darts", [])),
        linked=len(link["live"]) if link else 0,
        secondHelp=action["at"] if action else None,
        firstAlert=v["alert"]["book"],
        at=v["at"],
        now=stage(v),
        **numbers(v),
    )


def witness(v):
    q = v["q"]
    out = []
    for frame in v["west"]:
        if frame["kind"] != "west-options":
            continue
        for actor in frame["threats"]:
            if not actor["seen"] or not actor["path"]:
                continue
            require(
                actor["path"][0] == "slot"
                and actor["grants"]
                and actor["path"][1] >= 3
                and actor["slots"][actor["path"][1] - 1] > 0
                and actor["free"]
                and actor["reaction"]
                and actor["ready"]
                and "Counterspell" in actor["prepared"],
                "unavailable caster",
            )
            dc = actor["dc"]

            def stops(mod, dc=dc):
                return str(F(sum(i + mod < dc for i in range(1, 21)), 20))

            out.append(
                {
                    "mode": q["lane"],
                    "shield": q["shield"],
                    "rest": int(q["watchRest"]),
                    "heard": int(q["hears"]),
                    "priority": q["priority"],
                    "spread": int(q["split"]),
                    "at": frame["at"],
                    "actor": actor["id"],
                    "visible": len(actor["seen"]),
                    "rank": actor["path"][1],
                    "dc": dc,
                    "warrior": stops(3),
                    "var": stops(8),
                }
            )
    return out


def resource(v):
    q = v["q"]
    return dict(
        mode=q["lane"],
        level=q["level"],
        seed=q["seed"],
        arm=q["arm"],
        amulet=int(q["amulet"]),
        quiver=int(q["spare"]),
        meet=int(q["meet"]),
        actions=" ".join(f"{e['at']}/{e['target']}/{e['healed']}" for e in v["sparks"]),
        channels=v["channels"],
        arrows=len(v["shots"]),
        now=stage(v),
        at=v["at"],
        **numbers(v),
    )
