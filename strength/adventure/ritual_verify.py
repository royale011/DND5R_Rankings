"""Reconstruct observations, payment, role limits and ties independently from the trace."""

from collections import Counter, defaultdict

from . import chime_audit as old
from .chain_catalog import require
from .cordon_grants import roll
from .ritual_sides import ROSTER


def aim(e, mode, seed, seen, live):
    part = e["part"]
    figs = e["figures"]
    require({p["id"] for p in figs} == live and len(figs) == len(live), "absent or concealed target")
    melee = part != "fate"
    reach = 5 if melee and any(v["feet"] <= 5 for v in figs) else 5 + e["travel"] if melee else 120
    require(0 <= e["travel"] <= 30 and e["limit"] == reach, "wrong reach")
    valid = []
    for p in figs:
        i = p["id"]
        require(
            p["feet"] >= 5
            and p["feet"] % 5 == 0
            and not (p["rod"] and i != "Paladin")
            and not (p["chime"] and i != "Rogue"),
            "unobserved item",
        )
        if p["feet"] > reach:
            continue
        item = "rod" if p["rod"] else "chime" if p["chime"] else None
        known = item if mode in ("names", "both", item) else None
        info = seen.get(i, set())
        cue, category = ("action" if info else "none"), 3
        if "harm" in info:
            cue, category = "harm", 2
        if item == "rod" and mode in ("both", "rod"):
            cue, category = "warned-rod", 1
        if item == "rod" and "impact" in info:
            cue, category = "rod-hit", 1
        if item == "chime" and mode in ("both", "chime"):
            cue, category = "ritual", 0
        score = (
            [p["feet"]]
            if mode in ("order", "draw", "near")
            else [category, p["feet"], int(cue == "none"), int(e["last"] != i)]
        )
        valid.append({**p, "rank": score, "recognized": known, "evidence": cue})
    require(e["choices"] == valid, "invented threat")
    rank = min((p["rank"] for p in valid), default=None)
    pool = [p["id"] for p in valid if p["rank"] == rank]
    die = None
    if mode != "order":
        pool.sort()
        if len(pool) > 1:
            die = roll(seed, len(pool), "target-tie", "4E", 20, "R3", "Vecna", e["round"], part)
    require(
        pool == e["candidates"]
        and e["die"] == die
        and e["target"] == (pool[(die or 1) - 1] if pool else None),
        "selection or addressed die mismatch",
    )


def decisions(x, arm):
    seen = defaultdict(set)
    central = set()
    tally = Counter()
    living = {i for i, (hp, dead) in zip(ROSTER, x["risk"]["from"], strict=True) if hp > 0 and not dead}
    targets = {}
    mode = x["q"]["attention"]
    trace = x["attention"]
    acts = Counter((t + 1, i) for i, t, k, *_ in x["pay"] if k == "cast")
    spent = Counter()
    opened = set()
    swings = Counter()
    for j, e in enumerate(trace):
        kind = e["kind"]
        if kind == "A2-ruby-used":
            central.add(e["id"])
        if kind in ("injury", "death-save"):
            if e["hp"]:
                living.add(e["id"])
            else:
                living.discard(e["id"])
        if kind == "witness":
            i = e["id"]
            cue = e["cue"]
            require(i in central and i in living, "unseen action")
            if cue == "cast":
                require(acts[e["at"], i] > 0, "no preceding paid spell")
            else:
                action = trace[j + 1]
                require(action["id"] == i and action["at"] == e["at"], "bad attribution")
                if cue == "swing":
                    require(action["kind"] == "rod-attack", "no swing")
                else:
                    require(
                        action["kind"] == "damage-to-Vecna"
                        and sum(z["applied"] for z in action["damage"]) > 0
                        and (action["name"] == "Rod of Seven Parts") == (cue == "impact"),
                        "no visible impact",
                    )
            seen[i].add(cue)
        if kind == "rod-attack":
            swings[e["at"]] += 1
            require(
                e["id"] == "Paladin"
                and e["bonus"] == (10 if arm == "Paladin" else 14)
                and swings[e["at"]] <= (1 if arm == "Paladin" else 2),
                "borrowed weapon feature",
            )
        if kind == "damage-to-Vecna" and e["name"] == "Rod of Seven Parts":
            require(
                any(d["type"] == "radiant" for d in e["damage"]) == (arm != "Paladin"),
                "borrowed radiant damage",
            )
        if kind == "aim":
            rd = e["round"]
            key = rd, e["part"]
            require(
                seen and key not in opened and e["travel"] == 30 - spent[rd],
                "premature or repeated selection",
            )
            opened.add(key)
            aim(e, mode, x["q"]["seed"], seen, central & living)
            before = targets.get(rd)
            t = e["target"]
            require(e["last"] == before, "stale target")
            targets[rd] = t
            tally["aims"] += 1
            tally["ties"] += int(e["die"] is not None)
            tally["redirect"] += int(bool(t and before and t != before))
            tally["rodChoices"] += int(t == "Paladin")
            tally["bellChoices"] += int(t == "Rogue")
            if t:
                why = next(v["evidence"] for v in e["choices"] if v["id"] == t)
                tally["warnings"] += int(why in ("ritual", "warned-rod"))
                tally["impact"] += int(why == "rod-hit")
        if kind == "vecna-move":
            spent[rd] += abs(e["from"] - e["to"])
            require(30 - spent[rd] == e["travel"] >= 0, "free movement")
        if kind in ("rotten-fate", "afterthought"):
            require(targets[rd] == e["target"], "struck another creature")
            tally[kind] += 1
    return tally


def recovery(x):
    active = {"chime": "Rogue", "rod": "Paladin"}
    dropped = {}
    interactions = set()
    for e in x.get("custody", ()):
        item = e["item"]
        i = e["id"]
        if e["kind"] == "dropped-item":
            require(
                active[item] == i
                and any(
                    t["kind"] == "dropped-to-zero" and t["id"] == i and t["at"] == e["at"]
                    for t in x["risk"]["events"]
                ),
                "missing unconscious holder",
            )
            dropped[item] = e
            active[item] = None
        else:
            d = dropped.pop(item)
            require(
                d["at"] <= e["at"]
                and d["depth"] == e["ground"]
                and e["room"] == d["room"] == "center"
                and e["owner"] == d["id"]
                and active[item] is None
                and (i, e["round"]) not in interactions,
                "wrong place or extra interaction",
            )
            require(
                abs(e["depth"] - e["ground"]) <= 5
                and abs(e["depth"] - e["before"]) == e["feet"]
                and e["stand"] + e["feet"] <= e["speed"],
                "unreachable item",
            )
            if e["owner"] != i:
                require(item == "chime" and x["sleep"] and x["sleep"]["at"] <= e["at"], "premature retrieval")
            active[item] = i
            interactions.add((i, e["round"]))
    if x["ch"]:
        require(
            active["chime"] == x["ch"]["id"] and x["risk"]["end"][ROSTER.index(x["ch"]["id"])][0] > 0,
            "not the acting bearer",
        )


def payments(x, arm, mode):
    q = x["q"]
    require(not x["rankEligible"] and q["tableMode"] == "blind", "wrong scope")
    slots = {i: list(s) if i != arm else [] for i, s in zip(ROSTER, old.FULL, strict=True)}
    for name, id_, hp, ac, saves, attacks in x["roster"]:
        if name == arm:
            require(
                (id_, hp, ac, saves, attacks) == ("Ref", 122, 16, [1, 2, 2, 2, 2, 2], 1), "invalid substitute"
            )
        else:
            require(name == id_, "changed teammate")
    spells = Counter()
    uses = charges = 0
    beforeRest = True
    payments = []
    for i, t, kind, n, name, u in x["pay"]:
        if kind in ("cast", "forecast"):
            require(
                i != arm and (name in old.CASTS[i] or name == "Foresight" and i == "Wizard"), "borrowed spell"
            )
            if n:
                slots[i][n - 1] -= 1
                require(slots[i][n - 1] >= 0, "invalid level cost")
            if kind == "forecast":
                require(
                    n == 9 and x["watched"]["at"] == t + 60 and x["watched"]["caster"] == i, "unpaid buff"
                )
            spells[i, name, t + (60 if kind == "forecast" else 1)] += 1
        elif kind == "dismantle":
            payments.append(i)
            if i == "Paladin":
                charges += 1
            else:
                require(i == ("Bard" if arm == "Wizard" else "Wizard"), "wrong payer")
                slots[i][6] -= 1
            if beforeRest and q["order"][0] == 2 and arm == "Bard":
                # Arcane Recovery restores the spent third-level slots in this opening.
                slots["Wizard"][2] = 3
            beforeRest = False
        else:
            require(
                kind == "chime" and i == x["ch"]["id"] and x["ch"]["at"] == t and u == 1, "missing chime turn"
            )
            uses += 1
    require(
        x["rod"] == 2 - charges >= 0
        and x["uses"] == 1 - uses >= 0
        and bool(x["ch"]) == (uses == 1)
        and [a[2] for a in x["occupants"]] == list(slots.values()),
        "slot or item mismatch",
    )
    if not x["entered"]:
        require(not x["won"] and not x["ch"] and "risk" not in x, "false chamber result")
        return
    require(
        len(payments) == 3
        and sorted(v["plane"] for v in x["front"] if v["kind"] == "unreality-ejected") == [1, 2, 3],
        "missing payment",
    )
    require(bool(x["watched"]) == q.get("forecast", False), "wrong forecast")
    used = 0
    for v in x["ops"]:
        require(
            spells[v["id"], v["name"], v["at"]] == 1 and v["prior"] == 5 - used and v["turn"] == v["id"],
            "illegal pressure",
        )
        used += int(v.get("spend", False))
        require(v["left"] == 5 - used, "free resistance")
    e = x["ch"]
    ready = bool(e and 0 < e["hp"] <= 50)
    if e:
        require(
            e["policy"] == mode
            and e["before"] == 5 - used
            and e["automaticFailure"] == ready
            and e["hp"] > 0,
            "unsupported payment",
        )
        used += int(e["spend"])
    require(
        used <= 5
        and x["remaining"] == 5 - used
        and x["won"] == (ready and (mode == "chapter" or e["before"] == 0))
        and (not x["won"] or x["done"] == 1),
        "unearned result",
    )
    old.addressed(q["seed"], x["rolls"], "ritual-turn")
    recovery(x)
