"""Independent checks of choice, payment, eligibility, emergency override and motion."""

from collections import Counter

from . import frontier_town_report as town
from . import fungi_choices as cave
from . import slot_trials as trial
from .chain_catalog import require
from .validation import digest, verify_bundle


def reason(plan, d):
    if plan == "witness":
        plan = (
            "two"
            if d.get("warning") and d["kind"] == "Fume Drake" and d["adjacent"]
            else "press"
        )
    if plan in ("bare", "spend") or d["first"] > (1 if plan == "last" else 2):
        return "ordinary"
    if not d["cantrip"] and plan not in ("screen", "shelter"):
        return "no-fallback"
    if plan in ("press", "protect", "screen"):
        if d["isCarrier"]:
            return "custody"
        hurt = d["wounded"] + d["fallen"]
        if hurt and d["bloodied"]:
            return "rescue"
        if hurt and plan == "press":
            return "pressure"
    return "conserve" if d["cantrip"] else "dodge"


def action(result):
    return {"conserve": "Ray of Frost", "dodge": "Dodge"}.get(result, "Magic Missile")


def counterpart(q, plan, entry):
    # A trace can be shared only when all of its earlier actions are
    # reproduced on that trace, including the spell menu at each point.
    for candidate in trial.policies(q["day"]):
        if candidate not in entry["rows"]:
            continue
        if q["day"] == "1B" and q["key"] == "reference":
            return candidate
        if (plan == "bare") != (candidate == "bare"):
            continue
        if all(
            action(reason(plan, d)) == d["spell"]
            for d in entry["rows"][candidate]["budget"]["choices"]
        ):
            return candidate
    raise ValueError("no valid history")


def verify_reuse(q, entry):
    plans = set(trial.policies(q["day"]))
    used = set(entry["rows"])
    shared = set(entry["reuse"])
    require(not used & shared and used | shared == plans, "missing or duplicate policy")
    for p in plans:
        donor = entry["reuse"].get(p, p)
        require(donor == counterpart(q, p, entry) and donor in used, "unapproved reuse")


def verify_cost(q, name, x):
    cave_day = q["day"] == "1B"
    choices = x["budget"]["choices"]
    shield = x["budget"]["payments"]
    if cave_day:
        role = x["firstVitals"][0]
        require(
            role[0] == ("Ref" if q["key"] == "reference" else "Wizard")
            and ("Magic Missile" in role[3]) == (q["key"] == "regular"),
            "changed preparation",
        )
        ready = x["startBattle"]
        require(
            ready == ([3 - int(q["armor"])] + [0] * 8 if role[0] == "Wizard" else []),
            "unpaid Mage Armor",
        )
        prepared = role[3]
        after = x["endSlots"][0]
    else:
        ready = x["begin"]["team"][0][7]
        require(ready == [4, 3, 2] + [0] * 6, "different wizard level")
        prepared = x["begin"]["prepared"][0]
        after = x["end"][0][7]
    require(
        not shield or "Shield" in prepared and name != "bare", "unprepared reaction"
    )
    for a in choices:
        require(
            a["actor"] == "wizard"
            and a["first"] == a["slots"][0]
            and a["higher"] == sum(a["slots"][1:])
            and a["first"] + a["higher"] > 0
            and all(z >= 0 for z in a["slots"])
            and 0 < a["range"] <= 120 + 1e-8
            and (not a["cantrip"] or a["range"] <= 60 + 1e-8)
            and a["adjacent"] >= a["wounded"] + a["fallen"] >= 0
            and a["reason"] == reason(name, a)
            and a["spell"] == action(a["reason"])
            and "Magic Missile" in prepared,
            "ineligible trade",
        )
    for d in shield:
        require(
            d["id"] == "wizard"
            and 1 < d["roll"] < 20
            and d["ac"] <= d["roll"] + d["bonus"] < d["ac"] + 5
            and d["after"]
            == [n - int(i == d["rank"]) for i, n in enumerate(d["before"], 1)]
            and d["after"][d["rank"] - 1] >= 0,
            "illegal Shield",
        )
    fees = [
        (at, turn, spell, rank)
        for at, turn, items in x["paid"]
        for actor, spell, rank in items
        if actor == "wizard"
    ]
    require(
        [(d["at"], d["turn"], d["rank"]) for d in shield]
        == [(at, i, n) for at, i, s, n in fees if s == "Shield"],
        "unpaid reaction",
    )
    expected = [(d["at"], d["spell"]) for d in choices if d["spell"] != "Dodge"]
    actions = [
        (at, s) for at, _, s, _ in fees if s in ("Ray of Frost", "Magic Missile")
    ]
    if "Magic Missile" in prepared:
        # A cantrip on an empty ledger is no longer a slot decision.
        cursor = 0
        for at, s in actions:
            if cursor < len(expected) and (at, s) == expected[cursor]:
                cursor += 1
            else:
                require(s == "Ray of Frost", "unquoted missile")
        require(cursor == len(expected), "no action following quote")
    remaining = ready.copy()
    for _, _, s, n in fees:
        if n:
            require(
                s in prepared and 0 < n <= len(remaining) and remaining[n - 1] > 0,
                "unpaid cast",
            )
            remaining[n - 1] -= 1
    require(remaining == after, "wrong final pool")
    return Counter((s, n) for _, _, s, n in fees)


def outcome(q, x):
    if q["day"] == "1B":
        cave.validate(x, "compare", q["seed"])
        require(
            x["home"] == x["states"].count("A")
            and x["access"] == bool(x["ventApproach"])
            and all(0 <= a[0] <= x["clock"] for a in x["ventApproach"]),
            "unproved vent",
        )
        require(
            (x["opened"] is None) == (not x["air"])
            and len(x["air"]) <= 1
            and all(
                x["access"]
                and z[0] == x["opened"]
                and z[1] <= 5 + 1e-8
                and z[2] == 3
                and x["ventApproach"][0][0] <= z[0]
                for z in x["air"]
            ),
            "unproved opening",
        )
        require(
            (x["received"] is not None) == (x["giftCredit"] is True)
            and (not x["received"] or x["opened"] is not None),
            "gift",
        )
        states = x["states"]
        return states, {
            "vent": int(x["access"]),
            "cleared": int(bool(x["air"])),
            "gift": int(x["giftCredit"] is True),
            "unresolvedGift": int(x["giftCredit"] is None),
            "delivery": int(x["delivered"] is not None),
            "down": len(x["falls"]),
            "othersDown": sum(k != "wizard" for _, k in x["falls"]),
            "gap": int(bool(x["cutoff"])),
        }
    states, w, _ = town.crew.observation(q, x)
    residents = town.census(x)
    n = sum(person[1] is not None for person in residents)
    return states, {
        "kept": int(w["preserved"] and x["fragment"] in ("buried", "exposed", "loose")),
        "escaped": int(w["enemyEscapedWithFragment"]),
        "message": int(w["reported"]),
        "arrived": n,
        "residentAlive": sum(t[-1] in "AH" for t in residents),
        "residentDeaths": sum(t[-1] == "D" for t in residents),
        "gap": int(w["gap"] or not w["resolved"]),
        "down": len(x["down"]),
        "othersDown": sum(k != "wizard" for _, k in x["down"]),
    }


def life(states, seat):
    require(len(states) == 4 and set(states) <= set("ADHSUE"), "bad status")
    safe = sum(z in "AHE" for z in states)
    dead = states.count("D")
    return {
        "safe": safe,
        "dead": dead,
        "unknown": 4 - safe - dead,
        "selfSafe": int(states[seat] in "AHE"),
        "selfDead": int(states[seat] == "D"),
        "othersSafe": safe - int(states[seat] in "AHE"),
        "othersDead": dead - int(states[seat] == "D"),
        "mageDead": int(states[0] == "D"),
        "friendsDead": states[1:].count("D"),
    }


def measures(q, t, plan):
    decisions = t["budget"]["choices"]
    reasoned = Counter(reason(plan, d) for d in decisions)
    spells = Counter(s for _, _, ls in t["paid"] for a, s, _ in ls if a == "wizard")
    return dict(
        missiles=spells["Magic Missile"],
        rays=spells["Ray of Frost"],
        shields=spells["Shield"],
        shieldUp=sum(d["rank"] > 1 for d in t["budget"]["payments"]),
        firstLeft=(t["endSlots"][0] or [0])[0]
        if q["day"] == "1B"
        else t["end"][0][7][0],
        higherLeft=sum(t["endSlots"][0][1:])
        if q["day"] == "1B"
        else sum(t["end"][0][7][1:]),
        **{
            k: reasoned[k]
            for k in ("ordinary", "conserve", "dodge", "rescue", "pressure", "custody")
        },
        far=reasoned["no-fallback"],
        early=sum(
            d["first"] == 2 and reason(plan, d) in ("conserve", "dodge")
            for d in decisions
        ),
        urgent=int(bool(reasoned["rescue"] + reasoned["pressure"])),
        earlyUsed=int(
            any(
                d["first"] == 2 and reason(plan, d) in ("conserve", "dodge")
                for d in decisions
            )
        ),
    )


def lines(q, raw):
    verify_reuse(q, raw)
    stamps = {}
    metrics = {}
    for plan, x in raw["rows"].items():
        stamps[plan] = digest(x)
        verify_cost(q, plan, x)
        town.archive.verify_words(q, "separate", x["words"])
        states, stats = outcome(q, x)
        metrics[plan] = dict(
            stats, states=states, **life(states, 0 if q["day"] == "1B" else 1)
        )
    for plan in trial.policies(q["day"]):
        donor = raw["reuse"].get(plan, plan)
        yield dict(
            q,
            planTest=plan,
            history=donor,
            **metrics[donor],
            **measures(q, raw["rows"][donor], plan),
            receipt=stamps[donor],
        )


def grid(rows):
    # The auditor also reconstructs each legal one-step diagonal and every
    # target footprint, including later retreat paths.
    hist = town.old.condense("2A", rows)
    pairs = {m: {} for m in town.grid.MODES}
    for r in rows:
        q = r["input"]
        ident = (q["seed"], q["control"], r["arm"])
        require(ident not in pairs[q["mode"]], "duplicate deployment")
        pairs[q["mode"]][ident] = dict(r["observation"], request=q)
    keys = sorted(set().union(*(g.keys() for g in pairs.values())))
    require(
        all(
            {(k[0], k[1]) for k in g} == {(k[0], k[1]) for k in keys}
            for g in pairs.values()
        ),
        "missing paired opening",
    )
    # A decision not activated on one map reuses an actual trajectory. Its
    # geometry was already checked with its original history.
    return town.grid.choose(
        {
            m: {**{k: g.get(k) for k in keys}, ("coverage",): (hist[m], g)}
            for m, g in pairs.items()
        },
        lambda m, k, r: town.inspect(m, k, r) if r is not None else None,
    )


def collect(root, day, programs, pilot=False):
    folder = trial.workpath(root, day, pilot)
    require((folder / "runner.mjs").read_bytes() == trial.driver(), "stale observer")
    for _, key in programs.values():
        verify_bundle(root / "engines" / day / key, key)
    moves = []
    data = []
    receipts = []
    unique = 0
    for q in trial.queries(day, pilot):
        a = trial.readout(folder, q)
        require(a["edition"] == programs[trial.actor(q)][1], "unbound choice")
        receipts.append(digest(a))
        data.extend(lines(q, a))
        unique += len(a["rows"])
        if day == "2A":
            moves.extend(
                {"input": q, "arm": p, "observation": v} for p, v in a["rows"].items()
            )
    decision = grid(moves) if moves else {"primary": "continuous", "quarantined": {}}
    return data, {
        "geometry": decision,
        "openings": len(receipts),
        "executed": unique,
        "stamp": digest(receipts),
    }
