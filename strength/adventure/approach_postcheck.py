"""Independent H2 source, timing, range and spell-payment checks."""

import json
from collections import Counter
from functools import cache
from itertools import product
from pathlib import Path

from . import approach_post as post
from . import captive_sentries
from . import crag_records as crag
from . import grid_policy as grid
from . import wagon_edition as wagon
from .chain_catalog import read, require
from .cordon_grants import roll
from .ritual_trials import load
from .validation import digest

HERE = Path(__file__).parent
I = post.I
SOURCES = {
    "map": crag.REFS["map"],
    "cover": crag.REFS["cover"],
    "shield": crag.REFS["Shield Spell"],
    "archer": ("bestiary/bestiary-pabtso.json", "/monster/13"),
    **{
        k: (wagon.MOD, wagon.CH1 + "7/entries/4/entries/" + str(i))
        for i, k in enumerate(
            ("entrance", "guards", "kennel", "passage", "bridge", "hostage", "pools", "chief"), 2
        )
    },
    "features": (wagon.MOD, wagon.CH1 + "7/entries/3"),
}
GUARDS = ("watch-a", "watch-b", "watch-chief")


def pins():
    return {
        **captive_sentries.inputs(),
        **{
            name: {"ref": f"5etools-src/data/{f}#{ptr}", "sha256": digest(read(f, ptr))}
            for name, (f, ptr) in SOURCES.items()
        },
    }


def authority():
    reference = pins()
    require(
        reference == json.loads((HERE / "approach_sources.json").read_bytes()), "changed boundary sources"
    )
    archer = read(*SOURCES["archer"])["_copy"]
    swap = archer["_mod"]["action"]
    require(
        archer["name"] == "Goblin Boss"
        and swap["replace"] == "Javelin"
        and swap["items"]["name"] == "Shortbow",
        "wrong variant",
    )
    return reference


@cache
def cells(place):
    m = read(*SOURCES["map"])
    g = m["grid"]
    u = g["size"] / g["scale"]
    p = read(*SOURCES[place])["id"]
    (area,) = [r["points"] for r in m["mapRegions"] if r["area"] == p]
    return {
        (x, y)
        for x in range(30)
        for y in range(21)
        if crag.inside(g["offsetX"] % u + (x + 0.5) * u, g["offsetY"] % u + (y + 0.5) * u, area)
    }


def feet(rule, a, b):
    require(rule in grid.MODES, "unknown ruler")
    x, y = sorted(abs(i - j) for i, j in zip(a, b, strict=True))
    return 5 * (y + (x // 2 if rule == "alternating" else 0))


def geometry(mode, key, x):
    if x is None:
        return
    c = x["contact"]
    group = c["party"] + c["guards"]
    loc = {r["id"]: r["point"] for r in group}
    grid.consistent(len(loc) == len(set(map(tuple, loc.values()))) == 6, "two actors on one tile")
    for r in group:
        grid.consistent(
            tuple(r["point"]) in cells("guards" if r["id"] in GUARDS else "entrance"), "incorrect zone"
        )
    for shot in c["shots"]:
        n = feet(mode, loc[shot["id"]], loc[shot["target"]])
        grid.consistent(
            mode == x["q"]["grid"]
            and n == shot["range"]
            and 5 < n <= (320 if shot["method"] == "Shortbow" else 120),
            "wrong range",
        )
        grid.consistent(
            shot["edge"]
            == int(x["q"]["posture"] == "camp-hidden")
            - int(n > (80 if shot["method"] == "Shortbow" else 30)),
            "incorrect range penalty",
        )


def verify(x, side, profiles):
    q = x["q"]
    c = x["contact"]
    crew = c["party"]
    guards = c["guards"]
    role = q["driver"]
    label = q["posture"]
    camp = label.startswith("camp")
    scout = label == "scout"
    seed = q["seed"]
    decision = x["verdict"]
    look = x["look"]
    who = [v for v in I.PEOPLE if v != role]
    require(
        x["rankEligible"] is False
        and decision["decision"] == "contact"
        and not decision["conditions"]["withdraw"]
        and look["sight"]
        == {
            "event": "bows" if camp else "initiative" if scout else "contact",
            "guardsSeen": not camp,
            "canLeave": False,
        }
        and look["at"] == c["at"]
        and c["at"] - look["start"] == 60
        and look["crew"] == who,
        "false contact",
    )
    require({z["id"] for z in crew} == set(who) and tuple(t["id"] for t in guards) == GUARDS, "changed cast")

    def dice(n, *path):
        return roll(seed, n, "post-entry", *path)

    def faces(tag, actor, second):
        return [dice(20, tag, actor, i) for i in range(1 + int(second))]

    by = {m["id"]: m for m in crew}
    for person in crew:
        identity = person["id"]
        sheet = profiles[identity]
        pre = look["body"][I.PEOPLE.index(identity)]
        require(
            (person["mod"], person["dex"], person["ac"], person["hp"], person["slots"])
            == (sheet["stealth"], sheet["first"], sheet["armor"], pre[0], pre[3])
            and person["hp"] > 0
            and person["knows"] == (sheet["kind"] == "Wizard"),
            "unpaid resource or absent member",
        )
        stealth = faces("move", identity, person["mail"]) if scout else []
        require(
            person["cases"] == stealth
            and person["check"] == (min(stealth) + person["mod"] if scout else None)
            and person["faces"] == faces("initiative", identity, camp)
            and person["init"] == min(person["faces"]) + person["dex"],
            "incorrect PC initiative",
        )
    dc = min(m["check"] for m in crew) if scout else None
    require(dc == c["dc"], "wrong stealth threshold")
    groups = {}
    for g in guards:
        identity = g["id"]
        notice = dice(20, "notice", identity) - 1 if scout else None
        disadvantaged = scout and notice < dc
        group = (identity == "watch-chief", disadvantaged)
        shared = groups.setdefault(group, faces("initiative", identity, disadvantaged))
        require(
            g["perception"] == notice
            and g["penalty"] == disadvantaged
            and g["faces"] == shared
            and g["init"] == min(shared) + 2,
            "guard initiative",
        )
    complete = sorted([by[k] for k in who] + guards, key=lambda r: -r["init"])
    first = next(k for k, v in enumerate(complete) if v["id"] in by)
    require(
        c["actors"] == [v["id"] for v in complete[: first + 1]]
        and c["first"] == complete[first]["id"]
        and len(c["shots"]) == first,
        "wrong first PC turn",
    )
    hp = {k: m["hp"] for k, m in by.items()}
    shield = False
    for n, (g, t) in enumerate(zip(complete[:first], c["shots"], strict=True)):
        identity = g["id"]
        distances = {k: feet(q["grid"], g["point"], m["point"]) for k, m in by.items() if hp[k] > 0}
        order = sorted(k for k, r in distances.items() if r == min(distances.values()))
        index = (
            roll(seed, len(order), "target-tie", "1A", identity, 1, "H2-first-target") - 1
            if len(order) > 1
            else 0
        )
        target = order[index]
        bow = identity != "watch-chief" or label == "camp-bow"
        m = by[target]
        require(
            t["id"] == identity
            and t["target"] == target
            and t["method"] == ("Shortbow" if bow else "Javelin")
            and t["at"] == c["at"] + n,
            "impossible shot",
        )
        edge = t["edge"]
        pair = [dice(20, "hit", identity, target, j) for j in range(1 + abs(edge))]
        nat = max(pair) if edge > 0 else min(pair)
        ac = m["ac"] + (5 if label == "camp-cover" else 0) + 5 * int(shield and m["knows"])
        total = nat + (4 if bow else 2)
        hit = nat == 20 or nat != 1 and total >= ac
        paid = hit and nat != 20 and m["knows"] and m["react"] and sum(m["slots"]) > 0 and not shield
        require(
            t["shield"] == paid and t["pair"] == pair and t["defense"] == ac and t["attack"] == total,
            "wrong reaction",
        )
        shield |= paid
        if paid:
            hit = total >= ac + 5
        amount = (
            (sum(dice(6, "harm", identity, target, j) for j in range(1 + int(nat == 20))) + (2 if bow else 0))
            if hit
            else 0
        )
        require(
            amount == t["amount"] and hp[target] == t["hp"] and t["after"] == max(0, hp[target] - amount),
            "unexplained injury",
        )
        hp[target] = t["after"]
    require(
        len(x["spent"]) == int(shield) and all(r[1:] == ["wizard", "Shield", 1] for r in x["spent"]),
        "payment mismatch",
    )
    for k, life, dead, slots in x["crew"]:
        orig = look["body"][I.PEOPLE.index(k)]
        require(
            life == hp.get(k, orig[0]) and sum(orig[3]) - sum(slots) == int(shield and k == "wizard"),
            "changed participant",
        )
    return {
        "side": side,
        "level": q["level"],
        "seed": seed,
        "grid": q["grid"],
        "driver": role,
        "mode": label,
        "at": c["at"],
        "first": c["first"],
        "stealth": dc,
        "surprised": sum(r["penalty"] for r in guards),
        "shots": first,
        "early": int(first > 0),
        "injured": int(any(r["amount"] for r in c["shots"])),
        "down": int(0 in hp.values()),
        "firstDown": int(hp[c["first"]] == 0),
        "shield": int(shield),
        "spentHP": sum(r["hp"] - r["after"] for r in c["shots"]),
        "exposed": sum(t["range"] > 30 and t["id"] == "watch-chief" for t in c["shots"]),
        "execution": digest(x),
    }


def aggregate(rows):
    groups = {}
    for r in rows:
        for side, lv in (("all", 0), (r["side"], r["level"])):
            t = groups.setdefault((r["mode"], r["grid"], side, lv), Counter())
            t["n"] += 1
            for k in ("shots", "early", "injured", "down", "firstDown", "shield", "spentHP", "exposed"):
                t[k] += r[k]
    return [
        {"mode": m, "grid": rule, "side": side, "level": lv, **g}
        for (m, rule, side, lv), g in sorted(groups.items())
    ]


def inspect(root, work, old, n=post.N, arms=post.ARMS):
    authority()
    codes = post.programs(root, work)
    rows = []
    batches = {}
    raw = {}
    paired = {}
    for arm, side in product(arms, I.SIDES):
        name = arm + "-" + side
        values = load(work, name)
        require([x["q"] for x in values] == post.queries(side, arm, n), "wrong opener")
        groups = {m: {} for m in I.MODES}
        for x in values:
            k = I.a.addr(x)
            groups[k[2]][k[:2]] = x
            z = (side, *k)
            start = (x["look"]["body"], x["look"]["at"], x["q"]["driver"])
            require(paired.setdefault(z, start) == start, "unequal starting state")
        for p in list(groups.values()):
            for other in groups.values():
                for key in other:
                    p.setdefault(key, None)
        batches[name] = grid.choose(groups, geometry)
        for x in values:
            try:
                rows.append(verify(x, side, I.sheet(old / "clock", x["q"]["level"], side)))
            except Exception:
                print(name, I.a.addr(x), x["contact"], x["spent"], flush=True)
                raise
        raw[name] = [len(values), digest(values)]
    return rows, raw, batches, codes
