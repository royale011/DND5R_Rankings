"""Cross-check observed activations, traceable source records and per-opening counterfactuals."""

from collections import Counter
from itertools import product

from . import roles_flight as flights
from . import roles_trials as day
from .chain_catalog import require
from .roles_loadout import SUBS, choose
from .validation import digest

# Event labels document one exercised clause, never completeness of the text.
BASE = {
    "Bard": {"Bardic Inspiration": "inspire", "Font of Inspiration": "inspire"},
    "Fighter": {"Fighting Style": "archery", "Indomitable": "indomitable"},
    "Monk": {"Deflect Energy": "energy"},
    "Ranger": {"Relentless Hunter": "unbroken", "Fighting Style": "archery", "Favored Enemy": "retarget"},
    "Rogue": {"Steady Aim": "aim", "Sneak Attack": "sneak"},
    "Barbarian": {"Rage": "axe"},
}
LINKS = {
    "Assassin": {"Assassinate": "assassinate"},
    "Berserker": {"Frenzy": "frenzy", "Retaliation": "retaliate"},
    "Zealot": {
        "Divine Fury": "fury",
        "Warrior of the Gods": "zeal",
        "Fanatical Focus": "fanatic",
        "Zealous Presence": "cry",
    },
    "World Tree": {"Vitality of the Tree": "lifeForce"},
    "Gloom Stalker": {"Dread Ambusher": "ambusher", "Stalker's Flurry": "dread"},
    "Hunter": {"Hunter's Prey": "slay", "Defensive Tactics": "multi"},
    "Swarmkeeper": {"Mighty Swarm": "swarm"},
    "Battle Master": {"Combat Superiority": "precision", "Maneuver Options": "ambush"},
    "Champion": {
        "Heroic Warrior": "heroic",
        "Improved Critical": "critical19",
        "Remarkable Athlete": "athlete",
    },
    "Psi Warrior": {
        "Psionic Strike": "psiStrike",
        "Protective Field": "protect",
        "Guarded Mind": "guardMind",
    },
    "Samurai": {"Fighting Spirit": "spirit", "Tireless Spirit": "tireless"},
    "Devotion": {"Sacred Weapon": "lit"},
    "Vengeance": {"Vow of Enmity": "vowed"},
    "Lore": {"Cutting Words": "cutting"},
    "Valor": {"Combat Inspiration": "valor"},
    "Mercy": {"Hand of Harm": "harm", "Hand of Healing": "mercyHeal", "Physician's Touch": "mercyLift"},
    "Open Hand": {"Wholeness of Body": "whole"},
}


def inventory(keys, usage, tables, mode):
    from strength.resources.sources import projects

    subjects, _ = projects()
    require(set(SUBS.values()) == LINKS.keys(), "unmapped specialization")
    for k in keys:
        name, role, _ = k
        if role not in ("base", "subclass"):
            continue
        subject = subjects[name]
        linked = BASE.get(name, LINKS.get(SUBS.get(name), {}))
        actions = Counter()
        for b in day.trials.FRESH:
            actions.update(usage[k, "cover", mode, b])
        seen = set()
        for lv, obj in subject.features:
            if lv > 13:
                continue
            feature = obj["name"]
            action = linked.get(feature, "")
            amount = None
            if action:
                seen.add(feature)
                if feature == "Font of Inspiration":
                    amount = actions["rest/inspire"]
                else:
                    amount = sum(actions[x + "/" + action] for x in ("pass", "fort"))
            tables["features"].append(
                {
                    "identity": name,
                    "role": role,
                    "level": lv,
                    "source": obj.get("source", subject.source),
                    "feature": feature,
                    "digest": digest(obj),
                    "observedClause": action,
                    "events": amount,
                    "status": "partial-observed"
                    if amount
                    else "no-recorded-event"
                    if action
                    else "unverified",
                }
            )
        require(seen == linked.keys(), "unrecognized feature: " + name + str(linked.keys() - seen))


def entries(rows, keys, modes, tables, chambers):
    raw = {}
    ref = ("Ref", "replacement", "")
    for k, m, t, b, r in rows:
        i = tuple(k), t, m, b
        require(i not in raw and r["bits"] == 2**286 - 1 and r["n"] == 286, "overlap or incomplete rotation")
        require(
            not r["allOut"] & ~r["rodOut"]
            and not r["rodOut"] & ~r["collected"]
            and not r["portal"] & ~r["allOut"]
            and not r["allOut"] & r["rescuePending"],
            "unpaid reward",
        )
        require(
            r["returnEligible"] == r["portal"] | r["walkHome"] == r["overEight"] | r["readyWithin8"]
            and not r["portal"] & r["walkHome"]
            and r["sevenPaid"] == r["transport"].bit_count()
            and r["transport"] == r["portal"] | r["teleportFailed"],
            "return ledger",
        )
        raw[i] = r
    require(raw.keys() == set(product(keys, flights.METHODS, modes, day.HOLD)), "missing passenger")
    totals = {}
    for (k, t, m, b), r in raw.items():
        base = raw[k, "shaft10" if t == "portal10" else "formed" if t.startswith("formed") else "shaft", m, b]
        if t in ("outside", "formedOutside"):
            require(
                all(
                    base[x] == r[x]
                    for x in ("allOut", "rescuePending", "rodOut", "collected", "guardDown", "trigger")
                )
                and r["slots"] == base["slots"] + r["sevenPaid"],
                "foreknowledge before arrival",
            )
        if t == "shaft" and (k, "modern", m, b) in chambers:
            match = chambers[k, "modern", m, b]
            for x in (
                "allOut",
                "rescuePending",
                "rodOut",
                "collected",
                "guardDown",
                "trigger",
                "slots",
                "blast",
                "blastDown",
            ):
                require(
                    (r[x].bit_count() if x in flights.OUT else r[x]) == match[x],
                    "different chamber: " + str((k, m, b, x)),
                )
        v = {x: r[x].bit_count() for x in flights.OUT}
        v.update({x: r[x] for x in flights.AMOUNTS})
        v.update(
            n=r["n"],
            gained=(r["allOut"] & ~base["allOut"]).bit_count(),
            lost=(base["allOut"] & ~r["allOut"]).bit_count(),
            unchangedPortal=(r["portal"] & base["allOut"]).bit_count(),
            failedThenLost=(r["teleportFailed"] & base["allOut"] & ~r["allOut"]).bit_count(),
        )
        totals[k, t, m, b] = v
    for (k, t, m, b), v in totals.items():
        reserve = totals[ref, t, m, b]
        tables["passage"].append(
            dict(
                identity=k[0],
                role=k[1],
                variant=k[2],
                plan=t,
                mode=m,
                batch=b,
                **v,
                **{
                    x + "Net": v[x] - reserve[x]
                    for x in ("collected", "allOut", "portal", "readyWithin8", "rescuePending")
                },
            )
        )
    return totals


def examples(raw, jobs, maps, cards, cost, mode):
    keys = [k for k, _ in jobs]
    options = dict(jobs)
    choices = day.trials.teams.choices(cards)
    seen = set()
    for (seed, order, trio), _, group in day.rows(raw, "compare", keys, maps):
        hero = order.index(0)
        for k in keys:
            if k[0] not in SUBS and k[1] != "build":
                continue
            enabled, events = group[k, "cover", mode]
            off = group[k, "without", mode][0]
            if not events or any(z["joined"] for z in (enabled, off)):
                continue
            inc = enabled["road"].bit_count() - off["road"].bit_count()
            case = "more" if inc > 0 else "fewer" if inc < 0 else "later" if enabled["lost"] else None
            if not case or (k, case) in seen:
                continue
            seen.add((k, case))
            random = day.Stream(seed)
            result = {
                "identity": k[0],
                "variant": k[2],
                "case": case,
                "mode": mode,
                "seed": seed,
                "seat": hero,
                "trio": trio,
            }
            for arm, key in (("cover", k), ("without", k), ("ordinary", ("Ref", "replacement", ""))):
                crew = tuple(
                    random.hand(choices[trio[n - 1]] if n else options[key], j) for j, n in enumerate(order)
                )
                forms = [""] * 4
                if arm == "cover":
                    forms[hero] = choose(key[0], crew[hero])
                r, e, g, f = day.execute(crew, forms, hero, seed, mode, maps[mode], cost, trace=True)
                require((r, e) == group[key, "cover" if arm == "ordinary" else arm, mode], "example diverged")
                end = f.party if f else g.team
                result[arm] = {
                    "result": r,
                    "pass": [[p.hp, p.life.stable, p.life.dead] for p in g.men],
                    "slots": [p.used for p in end[:4]],
                    "origin": [p.name for p in end[:4]],
                    "events": [
                        [name, *x]
                        for name, game in (("road", g), ("fort", f))
                        if game
                        for x in game.log
                        if x[2] == "power" and x[3] == hero
                    ],
                }
            yield result


def mercy(data, day_rows, tables, modes, keys):
    from . import roles_rescue as aid

    masks = {
        "road",
        "lost",
        "other",
        "fallenBefore",
        "fallenAfter",
        "everDeadOnRoad",
        "stableAtFort",
        "pending",
        "stableRisk",
        "repeatDied",
        "endangered",
        "lookedAfter",
    }
    # The prior full vs without arms must match even at individual seats.
    base = {s[0]: d for s, _, d in day.rows(day_rows, "compare", keys, modes)}
    plans = sorted(aid.plans())
    detail = {}
    joins = {}
    for (seed, by_mode), (expected, order, trio) in zip(data, plans, strict=True):
        require(seed == expected and by_mode.keys() == modes.keys(), "missing Mercy seed")
        batch = seed // 10000
        hero = order.index(0)
        for m, raw in by_mode.items():
            require(raw.keys() == set(aid.PLANS), "untested choice")
            rows = {}
            for tag, values in raw.items():
                r = dict(zip(aid.NAMES, values, strict=True))
                rows[tag] = r
                require(
                    r["fallenBefore"] | r["fallenAfter"] == r["other"]
                    and not r["fallenBefore"] & r["fallenAfter"]
                    and not r["other"] & (1 << hero)
                    and not r["repeatDied"] & ~r["other"],
                    "casualty reconciliation",
                )
                require(
                    r["aidBA"] <= r["healing"]
                    and r["extraHits"] <= 2 * r["aidBA"]
                    and 0 <= r["focusLeft"] <= 13
                    and r["hand"] <= r["woke"],
                    "double use",
                )
                require(
                    not r["stableRisk"] & r["pending"]
                    and not (r["stableRisk"] | r["pending"]) & r["other"]
                    and r["again"] <= r["hand"],
                    "repeat or conflicting observation",
                )
                require(
                    r["recipients"] <= min(3, r["hand"])
                    and r["acted"] <= r["couldAct"] <= r["hand"]
                    and r["beforeTurn"] + r["afterAction"] <= r["again"]
                    and r["atFort"] + r["onRoad"] == r["hand"]
                    and r["readyDuring"] + r["readyAfter"] == r["couldAct"]
                    and r["aidAct"] + r["combatAct"] == r["acted"],
                    "unearned post-healing turn",
                )
                if tag in ("full", "without", "ordinary") and seed in base:
                    check = base[seed][
                        ("Ref", "replacement", "") if tag == "ordinary" else aid.SUB,
                        "without" if tag == "without" else "cover",
                        m,
                    ][0]
                    require(
                        all(check[f] == r[f] for f in ("road", "continued", "joined", "lost", "slots"))
                        and check["dead"] == r["other"] | (r["me"] << hero),
                        "changed Mercy overlay",
                    )
                a = detail.setdefault((m, batch, tag), Counter())
                a["n"] += 1
                for k, v in r.items():
                    a[k] += v.bit_count() if k in masks else v
            for old, new in (
                ("ordinary", "without"),
                ("ordinary", "full"),
                ("ordinary", "flurry"),
                ("ordinary", "steady"),
                ("without", "harm"),
                ("without", "heal"),
                ("heal", "lift"),
                ("lift", "full"),
                ("without", "full"),
                ("full", "flurry"),
                ("flurry", "steady"),
                ("without", "flurry"),
            ):
                p, q = rows[old], rows[new]
                joint = str(p["continued"]) + str(q["continued"])
                x = joins.setdefault((m, batch, old, new, joint), Counter())
                plus = q["other"] & ~p["other"]
                minus = p["other"] & ~q["other"]
                x.update(
                    n=1,
                    more=plus.bit_count(),
                    fewer=minus.bit_count(),
                    fromThreat=(plus & p["endangered"]).bit_count(),
                    fromUnresolved=(plus & (p["stableRisk"] | p["pending"])).bit_count(),
                    toUnresolved=(minus & (q["stableRisk"] | q["pending"])).bit_count(),
                    toThreat=(minus & q["endangered"]).bit_count(),
                    lostAgain=(plus & q["repeatDied"]).bit_count(),
                    noLonger=(minus & p["repeatDied"]).bit_count(),
                    road=q["road"].bit_count() - p["road"].bit_count(),
                    joined=q["joined"] - p["joined"],
                    own=q["me"] - p["me"],
                    prior=q["fallenBefore"].bit_count() - p["fallenBefore"].bit_count(),
                    later=q["fallenAfter"].bit_count() - p["fallenAfter"].bit_count(),
                )
    for (m, b, tag), d in sorted(detail.items()):
        require(d["n"] == 286, "short cycle")
        tables["mercy"].append(dict(mode=m, batch=b, plan=tag, **d))
    for (m, b, p, q, j), d in sorted(joins.items()):
        require(d["more"] - d["fewer"] == d["prior"] + d["later"], "unexplained deaths")
        tables["exposure"].append(dict(mode=m, batch=b, priorPlan=p, current=q, travel=j, **d))
