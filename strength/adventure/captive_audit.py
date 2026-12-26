"""Reconcile contact, custody, questions and trap costs independently of the JS policy."""

from collections import Counter

from . import grid_policy, well_streams
from . import well_geometry as geo
from .chain_catalog import require
from .cordon_grants import roll
from .validation import digest

EXTRA = {"Pommel", "Unarmed Strike"}
PEOPLE = ["wizard", "cleric", "warlock", "rogue"]


def geometry(mode, key, x):
    # Native ranges are in feet. The H8 cell grid is checked independently.
    c = x["checkpoint"]
    if "guard" in c:
        grid_policy.consistent(
            geo.distance(mode, c["guard"]["point"], c["capture"]["square"]) == 5, "remote custody"
        )
    geo.audit.surface(mode, key, x)
    for r in x["front"]:
        geo.trace(mode, x["q"]["seed"], r)
    for room, who, k, target, d, *_ in x["combat"]:
        grid_policy.consistent(
            room in ("road", "h6")
            and who != target
            and 0 < d <= (5 if k in EXTRA else geo.LIMITS[k])
            and d % 5 == 0,
            "bad reach",
        )


def contact(x, side):
    c = x["checkpoint"]
    p = x["q"]["captive"]
    fought = c["road"]
    clear = c["clear"] is not None
    require(
        fought["started"] and fought["finished"] and clear == (not fought["lost"]) == (x["goals"][0] == 1),
        "wrong road outcome",
    )
    expected = [] if p.get("signal") else c["bolted"]
    require(not c["openH6"] or clear and expected == c["goers"], "hostile runner teleport")
    require(
        all(
            f["ready"] == 1 and f["run"] == (f["living"] == 1 or p["flight"] == "fighting")
            for f in c["flight"]
        ),
        "flight",
    )
    require(len(c["goblins"]) == 4 and len(c["bolted"]) <= 1, "goblin census")
    cap = c["capture"]
    weapons = EXTRA | ({"Ref Dagger", "Rapier"} if p["rule"] == "melee" else set())
    seen = set()
    eligible = []
    for at, who, weapon, target, before, amount, after in c["finishes"]:
        # A runner may be killed in H6. It keeps the road ID but cannot
        # furnish a retroactive prisoner, an extra weapon or a second kill.
        if c["entered"] is not None and at >= c["entered"]:
            require(target in c["goers"] and after == 0, "cross-room execution")
            continue
        require(
            target not in seen and amount >= before > 0 and target not in c["bolted"], "extra finishing blow"
        )
        seen.add(target)
        if weapon in weapons:
            eligible.append([at, who, weapon, target, before, amount, after])
        require(after == int(bool(eligible and eligible[0][3] == target)), "bad knockout")
    require(bool(eligible) == bool(cap), "lost eligible prisoner")
    if cap:
        target = cap["target"]
        require(
            eligible[0]
            == [cap[k] for k in ("at", "by", "weapon", "target", "hpBefore", "amount", "hpAfter")],
            "late knockout",
        )
        require(
            cap["by"] == ("rogue" if cap["weapon"] in ("Pommel", "Rapier") else "wizard")
            and (side == "ref" or cap["by"] == "rogue"),
            "unowned weapon",
        )
        require(
            cap["wake"] == cap["at"] + p["wake"]
            and any(
                v["id"] == target and v["alive"] and v["hp"] == 1 and not v["escaped"] for v in c["goblins"]
            ),
            "unbound captive",
        )
    else:
        require("guard" not in c and "awake" not in c, "unearned guard")
    if clear:
        require(len(seen) + len(c["bolted"]) == 4, "missing hostile")
    else:
        require(
            not any(k in c for k in ("guard", "tracks", "location", "escort", "legs")), "action after defeat"
        )
    for move in c["turns"]:
        known = move["known"]
        require(
            known["safe"] and known["witness"] and known["blade"] and not known["secured"], "foreknowledge"
        )
        if move["which"] in EXTRA:
            require(
                p["choice"] == "adapt"
                and known["bloodied"]
                and (move["which"] == "Unarmed Strike") == (known["strength"] >= 1),
                "free blunt damage",
            )
        else:
            require(not known["near"] and p["choice"] == "approach", "unpaid approach")
    times = Counter((t, i, a) for t, i, a, status, *_ in c["actions"] if status == "completion")
    require(all(status in ("completion", "payment") for _, _, _, status, *_ in c["actions"]), "failed action")
    if "guard" in c:
        g = c["guard"]
        require(
            clear
            and cap
            and c["clear"] < g["at"] < cap["wake"]
            and c["awake"] == {"guarded": True, "at": cap["wake"]}
            and times[g["at"], g["id"], "road-guard"] == 1,
            "no custody",
        )

    return times


def interview(c, p, die, times):
    if "tracks" in c:
        t = c["tracks"]
        require(
            t["id"] == "cleric"
            and t["mod"] == 5
            and t["d20"] == die(20, "tracks")
            and t["dragged"] == (t["d20"] + 5 >= 10)
            and times[t["at"], "cleric", "road-tracks"] == 1,
            "bad tracks",
        )
    require(("location" in c) == ("escort" in c), "missing request")
    require(
        sum(v for (_, _, k), v in times.items() if k == "road-question") == 2 * int("location" in c),
        "repeat fishing",
    )
    if "location" not in c:
        require("guidance" not in c and "help" not in c, "orphan aid")
        return
    require("guard" in c and p["talk"] != "silent", "free negotiation")
    g = c.get("guidance")
    if g:
        require(
            g["by"] == "cleric"
            and g["skill"] == "Persuasion"
            and g["target"] == "warlock"
            and g["until"] == g["at"] + 60
            and times[g["at"], "cleric", "road-guidance"] == 1
            and [g["at"] - 6, "cleric", "road-guidance", "payment", True, None] in c["actions"],
            "unpaid Guidance",
        )
    aids = list(c.get("help", []))
    end = c["capture"]["wake"]
    for key in ("location", "escort"):
        v = c[key]
        require(
            v["request"] == key
            and v["id"] == "warlock"
            and v["at"] >= end
            and v["end"] == v["at"] + 6
            and times[v["end"], v["id"], "road-question"] == 1,
            "unearned interrogation",
        )
        if v["helper"]:
            h = aids.pop(0)
            require(
                h["by"] == v["helper"]
                and h["by"] in ("cleric", "rogue")
                and h["target"] == v["id"]
                and h["at"] <= v["at"] < h["expires"] == h["at"] + 6
                and times[h["at"], h["by"], "road-assist"] == 1,
                "expired assist",
            )
        bonus = g is not None and g["at"] <= v["at"] < g["until"]
        edge = int(bool(v["helper"])) - int(p["talk"] != "neutral")
        first = die(20, key, "first")
        second = die(20, key, "second") if edge else None
        d4 = die(4, key, "guidance") if bonus else 0
        natural = first if not edge else (max if edge > 0 else min)(first, second)
        total = natural + 5 + d4
        require(
            [v[k] for k in ("first", "second", "edge", "mod", "bonus", "d4", "total", "dc", "passed")]
            == [first, second, edge, 5, bonus, d4, total, 15, total >= 15],
            "unearned information",
        )
        end = v["end"]
    require(not aids, "unused assistance")


def trail(c, p, die, times):
    if c["clear"] is None or p["path"] == "clear":
        require(not any(k in c for k in ("legs", "fall", "blade", "snare", "pit")), "false hazard")
        return
    guided = p["path"] == "traps" and c.get("escort", {}).get("passed", False)
    group = PEOPLE + ["bearer1", "bearer2"] + ([c["capture"]["target"]] if guided else [])
    last = c["ready"]["at"]
    if "blade" in c:
        b = c["blade"]
        require(
            b["id"] == "rogue"
            and b["room"] >= b["lb"] == 3
            and any(v["id"] == b["owner"] and v["hp"] == 0 and v["zone"] == "junction" for v in c["goblins"]),
            "unowned cutter",
        )
        key = "field-" + b["owner"]
        require(
            c["bladeMoves"]
            == [
                [b["at"], key, b["owner"], "rogue", "junction"],
                [c["stowed"], key, "rogue", None, "threshold"],
            ],
            "blade transfer",
        )
        last = b["at"]
    for leg, place, cost in zip(c["legs"], ("snare", "pit", "threshold"), (600, 600, 4800), strict=True):
        require(
            leg["roster"] == group
            and leg["to"] == place
            and leg["seconds"] in (cost, cost + 3)
            and leg["at"] >= last + leg["seconds"],
            "travel cost or phantom escort",
        )
        last = leg["at"]
        if place == "threshold":
            continue
        v = c[place]
        require(
            v["at"] >= last + 6
            and v["z"] == place
            and v["id"] == "cleric"
            and times[v["at"], "cleric", "road-search"] == 1,
            "missing lead",
        )
        last = v["at"]
        if guided:
            require(
                v["outcome"] == "bypass" and v["guide"] == group[-1] and "check" not in v, "unearned bypass"
            )
            continue
        check = die(20, place, "notice")
        require(v["mod"] == 5 and v["check"] == check, "unearned perception")
        outcome = "seen"
        if check + 5 < 15:
            saving = die(20, place, "save")
            require(v["dex"] == 2 and v["save"] == saving, "wrong save")
            outcome = "saved" if saving + 2 >= 10 else ("fall" if place == "pit" else "caught")
        else:
            require("save" not in v, "extra saving throw")
        require(v["outcome"] == outcome, "hazard")
        if outcome == "caught":
            require("blade" in c and 1 <= len(c["cuts"]) <= 10, "no blade")
            for i, m in enumerate(c["cuts"], 1):
                d = die(20, "snare", "slash", i)
                damage = (
                    3 + die(6, "snare", "cut", i) + (die(6, "snare", "crit", i) if d == 20 else 0)
                    if d >= 8
                    else 0
                )
                require(
                    m["at"] >= last + 6
                    and m["lifted"] == ["wizard", "warlock"]
                    and m["d"] == d
                    and m["mod"] == 3
                    and m["damage"] == damage
                    and (damage > 0) == (i == len(c["cuts"]))
                    and times[m["at"], "rogue", "road-cut"] == 1,
                    "invalid cutting",
                )
                last = m["at"]
            require(last == c["lowered"] == c["released"] - 12, "missing lowering")
            last = c["released"]
        if outcome == "fall":
            f = c["fall"]
            require(
                f["at"] == last
                and f["before"] == v["hp"]
                and f["id"] == "cleric"
                and f["damage"] == die(6, "pit", "damage")
                and f["before"] - f["damage"] == f["after"] > 0
                and c["climb"] >= last + 12,
                "unsettled pit",
            )
            last = c["climb"]
    require(
        ("fall" in c) == (c["pit"]["outcome"] == "fall")
        and ("cuts" in c) == (c["snare"]["outcome"] == "caught"),
        "unearned harm",
    )
    require(last == c["arrival"]["at"] < c["entered"], "premature arrival")
    for i, (a, b) in enumerate(zip(c["ready"]["body"], c["arrival"]["body"], strict=True)):
        require(
            a[1:] == b[1:] and a[0] - b[0] == (c.get("fall", {}).get("damage", 0) if i == 1 else 0),
            "free refresh",
        )


MEASURES = (
    "roadWin",
    "carts",
    "ko",
    "rogueKO",
    "refKO",
    "custody",
    "woke",
    "asked",
    "supported",
    "blessed",
    "informed",
    "agreed",
    "crossed",
    "both",
    "leadOnly",
    "infoOnly",
    "sawTracks",
    "runner",
    "bolted",
    "reinforced",
    "refusedFlight",
    "passedSnare",
    "caught",
    "cuts",
    "pit",
    "pitDamage",
    "approach",
    "improvise",
    "h6",
    "h6Loss",
    "meeting",
    "atHome",
    "informedHome",
    "blindHome",
    "directedHome",
    "dying",
    "reachedH8",
    "time",
    "openingSlots",
)


def inspect(x, side, name):
    c = x["checkpoint"]
    p = x["q"]["captive"]

    def die(n, *args):
        return roll(x["q"]["seed"], n, "1A-road", *args)

    geo.care_dice(x)
    times = contact(x, side)
    interview(c, p, die, times)
    trail(c, p, die, times)
    well_streams.check_draws(x, "event")
    old, _ = geo.audit.inspect(x, side, name)
    k = c["capture"] or {}
    by = k.get("by")
    know = c.get("location", {}).get("passed", False)
    hired = c.get("escort", {}).get("passed", False)
    guided = c.get("pit", {}).get("outcome") == "bypass"
    home = x["delivered"]
    vals = (
        c["clear"] is not None,
        x["goals"][0] == 1,
        bool(k),
        by == "rogue",
        by == "wizard",
        "guard" in c,
        "awake" in c,
        "location" in c,
        bool(c.get("help")),
        bool(c.get("guidance")),
        know,
        hired,
        guided,
        know and hired,
        hired and not know,
        know and not hired,
        c.get("tracks", {}).get("dragged", False),
        any(v["run"] for v in c["flight"]),
        bool(c["bolted"]),
        bool(c["goers"]),
        any(not v["run"] for v in c["flight"]),
        c.get("snare", {}).get("outcome") == "seen",
        bool(c.get("cuts")),
        len(c.get("cuts", [])),
        bool(c.get("fall")),
        c.get("fall", {}).get("damage", 0),
        any(not t["known"]["near"] for t in c["turns"]),
        any(t["ready"] and t["which"] in EXTRA for t in c["turns"]),
        c["openH6"],
        x["lost"],
        x["answered"],
        home,
        home and know,
        home and not know,
        home and guided,
        x["guide"]["dead"],
        old["entered"],
        c.get("entered") or 0,
        sum(sum(r[3]) for r in c.get("arrival", {}).get("body", [])),
    )
    return {
        **old,
        **{k: int(v) for k, v in zip(MEASURES, vals, strict=True)},
        "strike": k.get("weapon", ""),
        "at": k.get("at", ""),
        "clearedAt": c["clear"],
        "heldAt": c.get("guard", {}).get("at", ""),
        "wokeAt": c.get("awake", {}).get("at", ""),
        "locationRoll": c.get("location", {}).get("total", ""),
        "guideRoll": c.get("escort", {}).get("total", ""),
        "evidence": digest(c),
    }
