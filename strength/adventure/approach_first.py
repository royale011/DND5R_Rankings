"""Audit the first round after actual H2 contact, with no later survival claims."""

import json
import sys
from collections import Counter
from itertools import product
from pathlib import Path

from strength.storage import ROOT

from . import approach_postcheck as initial
from . import approach_report as main
from . import approach_response as step
from .chain_catalog import read, require
from .chapter_trials import save
from .cordon_grants import roll
from .live_pilot import sha
from .ritual_trials import load
from .validation import digest

I = initial.I
SOURCES = {
    "dodge": ("actions.json", "/action/11"),
    "word": ("spells/spells-xphb.json", "/spell/180"),
    "kit": ("items.json", "/item/1015"),
    "aid": ("actions.json", "/action/21"),
    "death": ("book/book-xphb.json", "/bookData/0/data/1/entries/17/entries/9"),
}


def basis(out):
    return {
        p.name: sha(p.read_bytes())
        for p in (
            Path(__file__),
            Path(step.__file__),
            step.HERE / "approach_response.js.inc",
            out / "evidence.json",
        )
    }


def inputs():
    return {
        k: {"ref": f"5etools-src/data/{f}#{ptr}", "sha256": digest(read(f, ptr))}
        for k, (f, ptr) in SOURCES.items()
    }


def verify(x, old, side):
    q = x["q"]
    rule = q["grid"]
    seed = q["seed"]
    mode = q["response"]
    w = x["contact"]
    opening = old["contact"]
    at = w["at"]
    require(
        {k: v for k, v in q.items() if k != "response"} == old["q"]
        and old["look"] == x["look"]
        and w["party"] == opening["party"]
        and w["guards"] == opening["guards"]
        and not x["rankEligible"]
        and w["shots"][: len(opening["shots"])] == opening["shots"]
        and w["actors"][: len(opening["actors"])] == opening["actors"],
        "different first exchange",
    )
    members = {v["id"]: v for v in w["party"]}
    opponents = {v["id"]: v for v in w["guards"]}
    points = {i: v["point"] for i, v in (members | opponents).items()}
    order = [i for i in I.PEOPLE if i in members] + list(initial.GUARDS)
    turn = sorted(order, key=lambda n: -(members | opponents)[n]["init"])
    require(
        w["actors"] == turn and x["now"] == at + 5 and q["driver"] not in turn,
        "inactive member or second round",
    )

    def distance(a, b):
        return initial.feet(rule, points[a], points[b])

    def die(sides, *spec):
        return roll(seed, sides, "post-entry", *spec)

    shots = {r["id"]: r for r in w["shots"]}
    require(len(shots) == len(w["shots"]) and set(shots) <= set(opponents), "extra shot")
    payments = []
    main_actions = set()
    bonus = set()
    aided = set()
    back = set()
    down = set()
    fallen_again = set()
    kit = 0
    protected = False
    defending = set()
    for j, id in enumerate(turn):
        if id == "wizard":
            protected = False
        if id in opponents:
            if id not in shots:
                continue
            r = shots[id]
            target = r["target"]
            bow = id != "watch-chief"
            edge = -int((not bow and distance(id, target) > 30) or target in defending)
            natural = r["natural"]
            # Dodge and range are both disadvantage; they do not stack.
            pair = [die(20, "hit", id, target, k) for k in range(1 + abs(edge))]
            defense = members[target]["ac"] + 5 * int(protected and target == "wizard")
            require(
                r["at"] == at + j
                and r["range"] == distance(id, target) > 5
                and r["hp"] > 0
                and r["pair"] == pair
                and natural == min(pair)
                and r["edge"] == edge
                and r["defense"] == defense
                and r["attack"] == natural + (4 if bow else 2),
                "timing, defense or reach",
            )
            if r["shield"]:
                require(
                    side == "full"
                    and target == "wizard"
                    and not protected
                    and natural not in (1, 20)
                    and r["attack"] >= defense,
                    "unearned reaction",
                )
                payments.append([at + j, target, "Shield", 1])
                protected = True
                defense += 5
            hit = natural == 20 or natural != 1 and r["attack"] >= defense
            amount = (
                sum(die(6, "harm", id, target, k) for k in range(1 + int(natural == 20))) + (2 if bow else 0)
                if hit
                else 0
            )
            require(r["amount"] == amount and r["after"] == max(0, r["hp"] - amount), "damage receipt")
            if not r["after"]:
                if target in back:
                    fallen_again.add(target)
                down.add(target)
                defending.discard(target)
            continue
        for r in (v for v in w["replies"] if v["id"] == id):
            require(r["at"] == at + j, "future decision")
            action = r["action"]
            if action == "stand":
                require(r["cost"] == 15, "unpaid movement")
                continue
            if action == "Healing Word":
                target = r["target"]
                require(
                    mode == "aid"
                    and id == "cleric"
                    and target in down
                    and id not in bonus
                    and distance(id, target) <= 60
                    and r["rank"] == 1
                    and 0 < r["restored"] <= r["amount"]
                    and r["amount"] == sum(die(4, "restore", id, target, k) for k in (0, 1)) + 3,
                    "remote healing",
                )
                bonus.add(id)
                back.add(target)
                aided.add(target)
                payments.append([at + j, id, "Healing Word", 1])
                continue
            require(id not in main_actions, "extra action")
            main_actions.add(id)
            if action == "Dodge":
                defending.add(id)
            else:
                target = r["target"]
                require(mode == "aid" and target in down and distance(id, target) <= 5, "out of reach")
                aided.add(target)
                if action == "Healer's Kit":
                    require(id == "rogue" and r["passed"] and r["face"] is None, "kit not held")
                    kit += 1
                else:
                    require(
                        action == "Help"
                        and r["face"] == die(20, "stabilize", id, target)
                        and r["passed"] == (r["face"] + r["bonus"] >= 10),
                        "unpaid aid",
                    )
    require(
        payments == x["spent"]
        and w["kits"] == x["look"]["stock"]["kit"] - kit
        and all(r["id"] in members for r in w["replies"]),
        "action or resource drift",
    )
    for i, (id, hp, dead, slots) in enumerate(x["crew"]):
        require(
            id == I.PEOPLE[i]
            and sum(x["look"]["body"][i][3]) - sum(slots) == sum(p[1] == id for p in payments)
            and w["end"][i][:3] == [id, hp, dead],
            "reused slot",
        )
    crew = {r[0]: r for r in w["end"] if r[0] in members}
    return {
        "mode": mode,
        "posture": q["posture"],
        "side": side,
        "level": q["level"],
        "grid": rule,
        "seed": seed,
        "driver": q["driver"],
        "shots": len(shots),
        "hurt": int(any(r["amount"] for r in w["shots"])),
        "fell": int(bool(down)),
        "assisted": int(bool(aided)),
        "word": len(bonus),
        "kit": kit,
        "medicine": sum(r["action"] == "Help" for r in w["replies"]),
        "shield": sum(p[2] == "Shield" for p in payments),
        "up": len(back),
        "again": len(fallen_again),
        "actedAfter": sum(
            any(
                r["id"] == t and r["action"] != "stand"
                for r in w["replies"]
                if r["at"] > at + turn.index("cleric")
            )
            for t in back
        ),
        "allStanding": int(all(r[1] > 0 for r in crew.values())),
        "dead": sum(r[2] for r in crew.values()),
        "bleeding": sum(not r[1] and not r[2] and not r[3] for r in crew.values()),
        "trace": digest(x),
    }


def reduce_rows(rows):
    groups = {}
    for r in rows:
        for s, lv in ((r["side"], r["level"]), ("all", 0)):
            group = groups.setdefault((r["grid"], r["posture"], s, lv), {})
            tag = r["level"], r["seed"], r["side"]
            cell = group.setdefault(tag, {})
            require(r["mode"] not in cell, "duplicate position")
            cell[r["mode"]] = r
    out = []
    for (m, arm, s, lv), panel in sorted(groups.items()):
        require(all(set(v) == set(step.ACTIONS) for v in panel.values()), "unpaired response")
        base = {"grid": m, "posture": arm, "side": s, "level": lv, "n": len(panel)}
        for mode in step.ACTIONS:
            total = Counter()
            for row in panel.values():
                for key in (
                    "shots",
                    "hurt",
                    "fell",
                    "assisted",
                    "word",
                    "kit",
                    "medicine",
                    "shield",
                    "up",
                    "again",
                    "actedAfter",
                    "allStanding",
                    "dead",
                    "bleeding",
                ):
                    total[key] += row[mode][key]
            out.append(
                {
                    **base,
                    "mode": mode,
                    **total,
                    "only": sum(
                        row[mode]["allStanding"]
                        and not row["hold" if mode == "aid" else "aid"]["allStanding"]
                        for row in panel.values()
                    ),
                }
            )
    return out


def publish(root, folder, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external report")
    parent = main.public(out)
    require(load(root, "links") == parent["guardPrograms"], "different watch")
    codes = step.programs(root, folder)
    result = []
    runs = {}
    for arm, side in product(step.CASES, I.SIDES):
        key = arm + "-" + side
        old = load(root, key)
        require(parent["openers"][key] == [len(old), digest(old)], "different opening")
        for mode in step.ACTIONS:
            name = key + "-" + mode
            rows = load(folder, name)
            for x, y in zip(rows, old, strict=True):
                try:
                    r = verify(x, y, side)
                except Exception:
                    print(key, mode, I.a.addr(x), x["contact"], x["spent"], flush=True)
                    raise
                result.append(r)
            runs[name] = [len(rows), digest(rows)]
    meta = {
        "programs": codes,
        "raw": runs,
        "basis": basis(out),
        "sources": inputs(),
        "rankEligible": False,
        "files": [
            save(out, "response", result, compress=True),
            save(out, "first-round", reduce_rows(result)),
        ],
    }
    (out / "response.json").write_text(json.dumps(meta, sort_keys=True, indent=2) + "\n")
    public(out)


def public(out=main.PUBLIC):
    meta = json.loads((out / "response.json").read_bytes())
    require(
        not meta["rankEligible"]
        and meta["basis"] == basis(out)
        and meta["sources"] == inputs()
        and [(k, n) for k, n, h in meta["files"]] == [("response.csv.gz", 2268), ("first-round.csv", 60)],
        "incomplete round",
    )
    for k, n, h in meta["files"]:
        require(len(main.read(out / k)) == n and sha((out / k).read_bytes()) == h, "altered encounter")
    return meta


if __name__ == "__main__":
    publish(*(Path(p) for p in sys.argv[1:]))
