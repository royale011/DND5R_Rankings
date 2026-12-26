"""Matched contrasts. A pending continuation is never counted as an established loss."""

from collections import Counter
from fractions import Fraction as F
from itertools import product

from . import friendly_trial, vault_odds
from .chain_catalog import require
from .vault_results import early


def measure(v):
    q = v["q"]
    attached = [e for e in v["changes"] if e["kind"] != "option-aim"]
    casts = [e for e in v["contest"] if e["kind"] == "proxy-declare"]
    retorts = [e for e in v["contest"] if e["kind"] == "proxy-answer"]
    spent = [s for s in v["spells"] if s[0] >= 14436 and s[4] == "slot"]
    threat = [s for s in casts if s["name"] == "Fireball" and s["near"]]
    first = casts[0]["token"] if casts else None
    damage = 0
    for item in v["blastsTaken"]:
        if item["token"] == first and item["id"] in (
            "wizard",
            "cleric",
            "warlock",
            "rogue",
        ):
            damage += item["before"]["hp"] - item["after"]["hp"]
    end = {h["id"] for h in v["final"] if h["dead"]}
    lost = [x for x in v["blastsTaken"] if x["id"] == "west-0"]
    after = [r for r in v["salvos"] if r[0] >= 14436 and r[1] == "west-0"]
    require(
        len(v["final"]) == 4 and all(i["at"] >= 14436 for i in attached),
        "not comparable",
    )
    return {
        "mode": q["lane"],
        "retry": q["retry"],
        "rule": q["rule"],
        "feature": q["feature"],
        "split": "first" if q["retry"] <= 16 else "more",
        "stop": v["stop"] or "done",
        "at": v["at"],
        "full": int(early(v)),
        "route": int(v["passed"]),
        "gates": len(v["halted"]),
        "request": int(v["stop"] == "requested"),
        "lost": int(v["stop"] == "alarm casualties"),
        "deaths": len(end),
        "who": " ".join(sorted(end)),
        "fallen": sum(x["kind"] == "fallen" and x["at"] >= 14436 for x in v["care"]),
        "active": int(bool(attached)),
        "actions": len(attached),
        "first": casts[0]["name"] if casts else "none",
        "firstLoss": damage,
        "fire": sum(x["name"] == "Fireball" for x in casts),
        "risk": len(threat),
        "ally": int(bool(lost)),
        "allyDead": int(any(x["after"]["dead"] for x in lost)),
        "after": len(after),
        "counter": len(retorts),
        "breaks": sum(e["interrupted"] for e in retorts),
        "wardDown": int(
            any(
                x["kind"] == "lost-stability" and x["actor"] == "cleric"
                for x in v["patients"]
            )
        ),
        "fifth": sum(s[1] == "wizard" and s[3] == 5 for s in spent),
        "pact": sum(s[1] == "warlock" and s[3] == 5 for s in spent),
        "pressure": sum(s[1] == "cleric" for s in spent),
        "rescued": int(v["left"] == "requested" and v["passed"]),
    }


def paired(base, trial):
    require(
        all(base[k] == trial[k] for k in ("mode", "retry", "rule"))
        and base["feature"] == "plain",
        "unequal contact",
    )
    a, b = (set(x["who"].split()) for x in [base, trial])
    gain = trial["full"] - base["full"]
    return {
        "mode": trial["mode"],
        "rule": trial["rule"],
        "retry": trial["retry"],
        "feature": trial["feature"],
        "split": trial["split"],
        "activated": trial["active"],
        "more": int(gain > 0),
        "less": int(gain < 0),
        "gain": gain,
        "earlier": int(base["firstLoss"] > trial["firstLoss"]),
        "worse": int(base["firstLoss"] < trial["firstLoss"]),
        "damageSaved": base["firstLoss"] - trial["firstLoss"],
        "saved": len(a - b),
        "additional": len(b - a),
        "deathDelta": len(a) - len(b),
        "otherDeath": int(a != b),
        "noLongerFell": int(base["fallen"] > trial["fallen"]),
        "newFall": int(base["fallen"] < trial["fallen"]),
        "savedFifth": base["fifth"] - trial["fifth"],
        "savedPact": base["pact"] - trial["pact"],
        "actual": trial["full"],
        "base": base["full"],
        "completedBoth": int(bool(trial["full"] and base["full"])),
        # Even an interrupted team might still find help. Bounds for eventual
        # completion with no assumptions about what happens beyond this slice.
        "lower": trial["full"] - 1,
        "upper": 1 - base["full"],
    }


def totals(rows, fields):
    return {name: sum(x[name] for x in rows) for name in fields.split()}


def tables(runs, *, expected=32):
    outcomes = [measure(v) for v in runs]
    index = {(r["mode"], r["retry"], r["rule"], r["feature"]): r for r in outcomes}
    require(len(index) == len(outcomes), "duplicate replay")
    changes = []
    summaries = []
    switches = []
    for mode in ("square", "alternating"):
        seeds = {x["retry"] for x in outcomes if x["mode"] == mode}
        require(len(seeds) == expected, "wrong contact count")
        for rule in (*friendly_trial.POLICIES, "flank"):
            for feature in friendly_trial.SEATS:
                rows = [index[mode, i, rule, feature] for i in sorted(seeds)]
                delta = [
                    paired(index[mode, i, rule, "plain"], x)
                    for i, x in zip(sorted(seeds), rows, strict=True)
                ]
                if feature != "plain":
                    changes.extend(delta)
                for sub in ("all", "first", "more"):
                    group = [r for r in rows if sub == "all" or r["split"] == sub]
                    pairs = [r for r in delta if sub == "all" or r["split"] == sub]
                    if not group:
                        continue
                    summaries.append(
                        {
                            "mode": mode,
                            "rule": rule,
                            "feature": feature,
                            "block": sub,
                            "n": len(group),
                            **totals(
                                group,
                                "full route gates request lost deaths active actions fallen firstLoss fire risk ally allyDead after counter breaks wardDown fifth pact pressure rescued",
                            ),
                            **totals(
                                pairs,
                                "more less gain saved additional deathDelta otherDeath earlier worse damageSaved noLongerFell newFall completedBoth lower upper",
                            ),
                            "pairFifth": sum(
                                r["savedFifth"] for r in pairs if r["completedBoth"]
                            ),
                            "pairPact": sum(
                                r["savedPact"] for r in pairs if r["completedBoth"]
                            ),
                        }
                    )
        di = {
            (r["rule"], r["feature"], r["retry"]): r
            for r in changes
            if r["mode"] == mode
        }
        for feature in friendly_trial.SEATS:
            if feature == "plain":
                continue
            for rule in ("risk", "flank", "edge"):
                for i in sorted(seeds):
                    a, b = di["spare", feature, i], di[rule, feature, i]
                    switches.append(
                        {
                            "mode": mode,
                            "feature": feature,
                            "retry": i,
                            "to": rule,
                            "gain": b["gain"] - a["gain"],
                            "deathDelta": b["deathDelta"] - a["deathDelta"],
                            "activation": b["activated"] - a["activated"],
                        }
                    )
    return {
        "visits": outcomes,
        "decisions": summarize_decisions(runs),
        "pairs": changes,
        "summary": summaries,
        "switches": switches,
    }


def first_spell():
    """A single threatened cast. Fixed modifiers from the actors in this contact.

    Count the coordinated pair's chances before opening the catalyst's own
    save. No independence assumption about multiple targets or later turns.
    """
    interrupted = F(13, 20)
    enemy = 1 - interrupted
    hit = 0
    adds = 0
    uses = 0
    for a, b, k in product(range(1, 21), range(1, 21), range(1, 11)):
        initial = min(a, b) + 2
        hit += int(initial >= 17)
        uses += int(initial <= 15)
        adds += int(initial <= 15 and initial + k >= 17)
    # Weighted damage given that the failed save is changed, including
    # the round-down rule for odd damage. No contribution on a countered spell.
    odds = F(adds, 4000)
    average = F(28)
    return {
        "interrupt": str(interrupted),
        "singleLowDie": str(enemy),
        "warlockBaseSave": str(F(hit, 4000)),
        "warlockWithLuck": str(F(hit + adds, 4000)),
        "chanceToSpendOnFirst": str(enemy * F(uses, 4000)),
        "changeFirstSave": str(enemy * odds),
        "expectedAvoided": str(enemy * odds * (average / 2 + F(1, 4))),
        "extraOnCantripMiss": str(
            F(sum((a + b) // 2 for a, b in product(range(1, 11), repeat=2)), 100)
        ),
    }


def shot_at_22():
    """A single bow attack on the last standing caster in draw 42.

    Not the chance to finish the encounter. No adjacent assisting ally.
    At 22 damage Fortitude DC is at least 27, beyond the warrior's +3.
    """
    ways = Counter({0: 1})
    kill = {}
    for n in range(1, 13):
        nxt = Counter()
        for total, count in ways.items():
            for x in range(1, 7):
                nxt[total + x] += count
        ways = nxt
        kill[n] = F(
            sum(count for total, count in ways.items() if total + 5 >= 22), 6**n
        )
    disable = F()
    for first, second in product(range(1, 21), repeat=2):
        face = max(first, second)
        if face + 9 >= 18:
            disable += kill[12 if face == 20 else 6] / 400
    return {"advantage": str(disable), "pinned": str(kill[1] + kill[2])}


def summarize_decisions(runs):
    """One first spell per matched branch. Avoid triple counting identical initial turns."""
    rows = []
    for v in runs:
        q = v["q"]
        shots = [e for e in v["contest"] if e["kind"] == "proxy-declare"]
        checks = {e["token"]: e for e in v["contest"] if e["kind"] == "proxy-result"}
        initial = shots[0]
        require(
            initial["at"] == 14436
            and initial["target"] in ("wizard", "warlock", "rogue"),
            "not the same choice",
        )
        affected = [e for e in v["blastsTaken"] if e["id"] == "west-0"]
        active = next((e["before"]["hp"] for e in affected), None)
        pre = next(
            (
                h["after"]["hp"]
                for h in reversed(v["hitsWest"])
                if h["id"] == "west-0" and h["at"] < 14436
            ),
            45,
        )
        bow = next((s for s in v["shots"] if s[0] == 14436), None)
        follow = [s for s in v["salvos"] if s[1] == "west-0" and s[0] > 14436]
        extra_hits = [s for s in v["injury"] if s[2] == "west-0" and s[0] > 14436]
        spell = checks[initial["token"]]
        rows.append(
            {
                "mode": q["lane"],
                "retry": q["retry"],
                "rule": q["rule"],
                "feature": q["feature"],
                "allies": len(initial["near"]),
                "targets": len(initial["cluster"]),
                "cast": initial["name"],
                "stopped": int(spell["interrupted"]),
                "firstPoint": initial["point"] or "",
                "wightBefore": pre,
                "wightWhenHit": active if active is not None else "",
                "wightLost": int(any(e["after"]["dead"] for e in affected)),
                "extraAttacks": sum(len(s[3]) for s in follow),
                "extraDamage": sum(s[3] for s in extra_hits),
                "turnShot": bow[2] if bow else "",
                "threat": int(bow[5]) if bow else "",
                "advantage": bow[6] if bow else "",
                "sneak": int(bow[8]) if bow else "",
                "shotDamage": bow[9] if bow else "",
            }
        )
    return rows


def wight_chance(hp):
    # Wight, Dex +2, has disadvantage here. No fire resistance, no Fortitude.
    require(type(hp) is int and 1 <= hp <= 45, "not a living wight")
    save = F(6, 20) ** 2
    return sum(
        F(n, 6**8) * ((1 - save) * int(d >= hp) + save * int(d // 2 >= hp))
        for d, n in vault_odds.fire(8)
    )


def risks(rows):
    # Count the original set once. The probability is conditional on an
    # uninterrupted third-level Fireball at the first observed HP, not on
    # a known appearance rate for a tactic or a hidden current HP policy.
    cases = sorted(
        [x for x in rows if x["rule"] == "risk" and x["feature"] == "plain"],
        key=lambda x: (x["mode"], x["retry"]),
    )
    return [
        {
            "mode": x["mode"],
            "retry": x["retry"],
            "hp": x["wightBefore"],
            "bloodied": int(2 * x["wightBefore"] <= 45),
            "givenBlast": str(wight_chance(x["wightBefore"])),
            "firstStopped": x["stopped"],
            "actualLoss": x["wightLost"],
        }
        for x in cases
    ]
