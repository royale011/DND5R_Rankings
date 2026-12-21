"""Re-evaluate the high first-round rate under other legal placements, never as extra samples."""

import json
import sys
from collections import Counter
from itertools import product
from pathlib import Path

from strength.storage import ROOT

from . import approach_first as first
from . import approach_rotation as test
from . import approach_trigger as trigger
from .chain_catalog import require
from .chapter_trials import save
from .live_pilot import sha
from .ritual_trials import load
from .validation import digest, verify_bundle


def basis(out):
    return {p.name: sha(p.read_bytes()) for p in (Path(test.__file__), Path(__file__), out / "ready.json")}


def check(left, c, arm, side, rotated):
    require(
        c["q"] == dict(left["q"], cycle=rotated) and left["look"] == c["look"] and not c["rankEligible"],
        "earlier divergence",
    )
    a = left["contact"]
    b = c["contact"]
    crew = a["party"]
    ordered = crew[rotated:] + crew[:rotated]
    require(
        b["guards"] == a["guards"]
        and b["actors"] == a["actors"]
        and b["dc"] == a["dc"]
        and b["party"] == [dict(m, point=crew[i]["point"]) for i, m in enumerate(ordered)],
        "changed skills or dice",
    )
    roster = {t["id"]: t for t in b["party"]}
    guard = {t["id"]: t for t in b["guards"]}
    at = {t["id"]: t["point"] for t in b["party"] + b["guards"]}
    protected = False
    defense = set()
    down = set()
    prone = set()
    k = 0
    start = b["at"]
    charges = []

    def die(n, *keys):
        return first.roll(c["q"]["seed"], n, "post-entry", *keys)

    def gap(i, j):
        return first.initial.feet(c["q"]["grid"], at[i], at[j])

    for turn, name in enumerate(b["actors"]):
        if name in roster:
            if name == "wizard":
                protected = False
            if any(r["id"] == name and r["action"] == "stand" for r in b["replies"]):
                prone.discard(name)
            actions = [r for r in b["replies"] if r["id"] == name and r["action"] != "stand"]
            require(
                all(r["at"] == start + turn for r in actions)
                and sum(r["action"] != "Healing Word" for r in actions) <= 1,
                "extra action",
            )
            for r in actions:
                if r["action"] == "Dodge":
                    defense.add(name)
                elif r["action"] == "Ready":
                    charges.append([start + turn, name, "Cure Wounds", 1])
                elif r["action"] == "Healing Word":
                    require(
                        r["target"] in down
                        and gap(name, r["target"]) <= 60
                        and r["amount"] == sum(die(4, "restore", name, r["target"], j) for j in (0, 1)) + 3,
                        "bad rescue",
                    )
                    charges.append([start + turn, name, "Healing Word", 1])
                else:
                    require(
                        r["action"] in ("Help", "Healer's Kit") and gap(name, r["target"]) <= 5, "remote help"
                    )
            continue
        t = b["shots"][k]
        k += 1
        target = t["target"]
        bow = name != "watch-chief"
        require(
            name in guard
            and t["id"] == name
            and t["at"] == start + turn
            and gap(name, target) == t["range"] > 5
            and t["hp"] > 0,
            "illegal shot",
        )
        edge = -int((not bow and t["range"] > 30) or target in defense or target in prone)
        draw = [die(20, "hit", name, target, j) for j in range(1 + abs(t["edge"]))]
        ac = roster[target]["ac"] + 5 * int(protected and target == "wizard")
        require(
            t["defense"] == ac and draw == t["pair"] and t["natural"] == min(draw) and edge == t["edge"],
            "cover or reactive defense",
        )
        if t["shield"]:
            require(target == "wizard" and side == "full" and not protected, "free reaction")
            charges.append([start + turn, target, "Shield", 1])
            protected = True
        if not t["after"]:
            down.add(target)
            prone.add(target)
            defense.discard(target)
    require(k == len(b["shots"]) and c["spent"] == charges, "unpriced action")
    for i, (member, hp, dead, slots) in enumerate(c["crew"]):
        require(
            member == test.I.PEOPLE[i]
            and sum(c["look"]["body"][i][3]) - sum(slots) == sum(v[1] == member for v in charges),
            "missing slot cost",
        )


def aggregate(rows):
    groups = {}
    for r in rows:
        key = r["grid"], r["mode"], r["cycle"]
        terms = groups.setdefault(key, Counter())
        terms.update(
            {
                "n": 1,
                "clericFront": int(r["lead"] == "cleric"),
                "prepared": r["prepared"],
                "released": r["released"],
                "held": int(r["outcome"] == "held"),
                "lost": int(r["outcome"] == "lost"),
                "incapacitated": int(r["outcome"] == "incapacitated"),
                "aidSlots": r["beforeSlots"],
                "readySlots": r["afterSlots"],
                "aidUp": int(r["beforeStanding"] == 3),
                "readyUp": int(r["afterStanding"] == 3),
                "gain": int(r["beforeStanding"] < 3 == r["afterStanding"]),
                "loss": int(r["beforeStanding"] == 3 > r["afterStanding"]),
                "downAgain": r["upThenDown"],
            }
        )
    return [{"grid": m, "mode": arm, "cycle": k, **counts} for (m, arm, k), counts in sorted(groups.items())]


def publish(close, authority, rotations, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external")
    earlier = first.public(out)
    more = trigger.public(out)
    checkouts = test.programs(authority, rotations)
    require(load(authority, "links") == more["programs"], "different caster")
    entries = []
    material = {}
    for arm, side in product(test.CROSSES, test.I.SIDES):
        tag = arm + "-" + side
        original = load(close, tag + "-aid")
        base = load(authority, tag)
        require(
            [len(original), digest(original)] == earlier["raw"][tag + "-aid"]
            and [len(base), digest(base)] == more["raw"][tag],
            "unverified controls",
        )
        for i in range(3):
            if i:
                inputs = {}
                for k in test.STRATEGIES:
                    name = f"{i}-{tag}-{k}"
                    inputs[k] = load(rotations, name)
                    material[name] = [len(inputs[k]), digest(inputs[k])]
                left, right = (inputs[k] for k in test.STRATEGIES)
            else:
                left, right = original, base
            for before, after, p, q in zip(original, base, left, right, strict=True):
                if i:
                    check(before, p, arm, side, i)
                    check(after, q, arm, side, i)
                item = trigger.result(q, p, side)
                entries.append(dict(item, cycle=i, lead=p["contact"]["party"][0]["id"]))
    for code in checkouts.values():
        verify_bundle(rotations / "programs" / code, code)
    meta = {
        "rankEligible": False,
        "programs": checkouts,
        "raw": material,
        "basis": basis(out),
        "files": [
            save(out, "formation", entries, compress=True),
            save(out, "cycle-check", aggregate(entries)),
        ],
    }
    (out / "formation.json").write_text(json.dumps(meta, sort_keys=True, indent=2) + "\n")
    public(out)


def public(out=first.main.PUBLIC):
    z = json.loads((out / "formation.json").read_bytes())
    require(
        z["rankEligible"] is False
        and z["basis"] == basis(out)
        and sum(v[0] for v in z["raw"].values()) == 3024
        and [(k, n) for k, n, _ in z["files"]] == [("formation.csv.gz", 2268), ("cycle-check.csv", 12)],
        "incomplete rotations",
    )
    for k, n, h in z["files"]:
        require(
            sha((out / k).read_bytes()) == h and len(first.main.read(out / k)) == n, "unverified movement"
        )
    return z


if __name__ == "__main__":
    publish(*(Path(k) for k in sys.argv[1:]))
