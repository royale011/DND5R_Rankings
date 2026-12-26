"""11c route screen, pre-entry authorizations and the measured old-lane Dash intervention."""

import argparse
import gzip
import json
from collections import Counter
from pathlib import Path

from . import coord_audit, escape_map, escape_turn
from . import coord_report as parent
from . import workshop_scout as scout
from .decision_trials import table
from .field_profiles import require
from .live_pilot import ROOT, sha, write
from .validation import digest, encode

HERE = Path(__file__).parent
PUBLIC = parent.PUBLIC.parent / "escape-20261217"
ROGUE = "rogue"


def code():
    return {
        p.name: sha(p.read_bytes())
        for p in [*HERE.glob("escape_*.py"), *HERE.glob("workshop_scout.*")]
    }


def rules():
    read = scout.sim.source.read
    base = read("adventure/adventure-wdmm.json")["adventureData"][0]["data"]
    area = base[23]["entries"][3]["entries"]
    dungeon = base[0]["entries"][7]["entries"]
    require(
        [dungeon[i]["id"] for i in (1, 2, 5)] == ["018", "021", "02a"]
        and area[1]["images"][0]["id"] == "bf0"
        and area[12]["entries"][2]["id"] == "b3a",
        "different rooms",
    )
    phb = read("book/book-xphb.json")["bookData"][0]["data"]
    dmg = read("book/book-xdmg.json")["bookData"][0]["data"]
    return {
        "rooms": {
            v["id"]: digest(v)
            for v in [
                dungeon[1],
                dungeon[2],
                dungeon[5],
                area[1]["images"][0],
                area[12],
                area[14],
            ]
        },
        "rogue": {
            str(i): digest(read("class/class-rogue.json")["classFeature"][i])
            for i in [27, 38]
        },
        "actions": {
            str(i): digest(read("actions.json")["action"][i]) for i in [6, 9, 37]
        },
        "spells": {
            str(i): digest(read("spells/spells-xphb.json")["spell"][i])
            for i in [99, 125, 281, 384]
        },
        "scaladar": digest(read("bestiary/bestiary-wdmm.json")["monster"][79]),
        "items": {
            str(i): digest(read("items.json")["item"][i])
            for i in [364, 1060, 1240, 1483, 1994, 2397]
        },
        "light": digest(phb[1]["entries"][15]["entries"][2]),
        "passive": digest(phb[10]["entries"][1]["entries"][109]),
        "duration": digest(phb[7]["entries"][3]["entries"][7]),
        "object": digest(
            phb[1]["entries"][16]["entries"][2]["entries"][3]["entries"][3]
        ),
        "border": digest(dmg[5]["entries"][6]["entries"][15]["entries"][2]),
    }


def inspection(b, lighting):
    require(lighting in ("bright", "dim", "dark"), "unknown lighting")
    if lighting == "dark":
        return ["", "", 0, 0]
    penalty = lighting == "dim"
    modifier = b["mod"]
    floor = b["floor"]
    passive = 10 + modifier + 5 * int(b["adv"]) - 5 * int(penalty)
    wins = 0
    for i in range(1, 21):
        for j in range(1, 21):
            die = i if penalty == b["adv"] else min(i, j) if penalty else max(i, j)
            wins += max(die, floor) + modifier >= 20
    return [passive, int(passive >= 20), wins, 400]


def audit_scout(rows):
    search = [
        [
            "class",
            "seat",
            "light",
            "perception",
            "floor",
            "passive",
            "passiveAt20",
            "activePass",
            "denominator",
        ]
    ]
    payments = [
        [
            "class",
            "seat",
            "action",
            "requested",
            "actual",
            "permitted",
            "maxIncludingCaster",
            "arrivedVerified",
        ]
    ]
    for who, (role, pin, samples) in zip(scout.sim.trial.SEATS, rows, strict=True):
        require(who == role and len(pin) == 64, "unknown roster")
        card = samples[0]["data"]
        require(
            [p["name"] for p in card] == ["Wizard", who, "Warlock", "Rogue"]
            and card[3]["mod"] == 14
            and card[3]["floor"] == 10
            and card[3]["speed"] == 30,
            "changed rogue",
        )
        for j, person in enumerate(card):
            for light in ("bright", "dim", "dark"):
                search.append(
                    [
                        who,
                        scout.SEATS[j],
                        light,
                        person["mod"],
                        person["floor"],
                        *inspection(person, light),
                    ]
                )
        for r, q in zip(samples, scout.requests(who), strict=True):
            require(
                r["data"] == card
                and r["rankEligible"] is False
                and {k: r[k] for k in q} == q,
                "mismatched probe",
            )
            available = [s.copy() for s in r["start"]]
            actual = []
            for turn, ((pos, tag, rank), attempt) in enumerate(
                zip(q["request"], r["payments"], strict=True)
            ):
                name = scout.SEATS[pos]
                person = card[pos]
                slot = rank if tag != "prior-link" else 9
                resource = {
                    "border": "ethereal",
                    "transfer": "door",
                    "prior-link": "wish",
                }[tag]
                expected = (tag == "prior-link" or person[resource]) and available[pos][
                    slot - 1
                ] > 0
                require(
                    attempt["id"] == name
                    and (attempt.get("denied") is True) == (not expected),
                    "unearned cast",
                )
                maximum = 0
                if expected:
                    spell = {
                        "border": "Etherealness",
                        "transfer": "Dimension Door",
                        "prior-link": scout.sim.CHANNEL,
                    }[tag]
                    require(
                        attempt["spell"] == spell
                        and attempt["slotRank"] == slot
                        and attempt["route"]
                        == ("wish" if tag == "prior-link" else "slot")
                        and attempt["components"]
                        == {
                            "materials": [],
                            "verbal": True,
                            "somatic": tag == "border",
                        },
                        "invalid components",
                    )
                    actual.append([name, attempt["action"], turn * 6, slot])
                    available[pos][slot - 1] -= 1
                    maximum = (
                        1
                        if slot == 7
                        else 3 * (slot - 7)
                        if tag == "border"
                        else 2
                        if tag == "transfer"
                        else 8
                    )
                payments.append(
                    [
                        who,
                        name,
                        "+".join(v[1] for v in q["request"][: turn + 1]),
                        rank,
                        slot if expected else 0,
                        int(expected),
                        maximum,
                        0,
                    ]
                )
            require(actual == r["paid"] and available == r["end"], "unexpected debit")
    return {"search.csv": table(search), "casting.csv": table(payments)}


def adapt(b):
    orders = b["orders"]
    uses = [o for o in orders if o[3] == "cunning-dash"]
    fast = [e for e in b["effects"] if e["type"] == "cunning-dash"]
    require(len(fast) == len(uses) <= 1, "duplicate Cunning Action")
    if not uses:
        return b
    t, id0, key, _, target, rank = uses[0]
    require(t >= 3 and id0 == ROGUE and target is None and not rank, "invalid actor")
    actions = [o for o in orders if o[:2] == [t, ROGUE]]
    require(
        [o[3] for o in actions]
        == ["withdraw-disengage", "cunning-dash", "withdraw-walk", "withdraw-walk"],
        "incompatible action",
    )
    events = [e for e in b["effects"] if e["round"] == t and e.get("id") == ROGUE]
    require(
        not any(e["type"] == "opportunity-attack" for e in events), "unguarded exposure"
    )
    turns = [e for e in events if e["type"] == "pc-turn"]
    require(
        len(turns) == 1 and turns[0]["room"] == "11c" and turns[0]["feet"] in (15, 30),
        "unknown start",
    )
    feet = turns[0]["feet"]
    f = fast[0]
    require(
        f["action"] == key
        and f["at"] == 6 * t
        and f["id"] == id0
        and f["round"] == t
        and f["prior"] == feet
        and f["disengaged"]
        and f["remaining"] is False
        and f["feet"] == 30
        and f["available"] == feet + 30,
        "invalid agility",
    )
    steps = [e for e in events if e["type"] == "aid-route"]
    require(
        [(e["room"], e["spent"], e["available"]) for e in steps]
        == [("11c", 20, feet + 30), ("passage-11c", 20, feet + 10)]
        and any(
            e["id"] == ROGUE and e["at"] == 6 * t for e in b["withdrawal"]["arrivals"]
        ),
        "lost movement",
    )
    # The frozen movement auditor understands a single 30 ft Dash, not
    # the bonus channel. The two real actions are checked above. Supply
    # the same movement budget without creating an extra main action.
    new = [
        [t, id0, key, "withdraw-dash", None, 0] if o[2] == key else o
        for o in orders
        if o != actions[0]
    ]
    return {**b, "orders": new}


def examine(group, base, store, draws, checks):
    counters = Counter()

    def at(b):
        return next(
            (item["at"] for item in b["withdrawal"]["arrivals"] if item["id"] == ROGUE),
            None,
        )

    for b, prev in zip(group, base, strict=True):
        require(
            b["q"] == prev["q"]
            and b["before"] == prev["before"]
            and b["begin"] == prev["begin"],
            "changed opening",
        )
        fixed = adapt(b)
        z = coord_audit.audit(fixed, draws, checks)
        x = parent.compact(b, z)
        seen = next(
            (i for i, o in enumerate(b["orders"]) if o[3] == "cunning-dash"), None
        )
        n = seen - 1 if seen is not None else len(b["orders"])
        require(
            b["orders"][:n] == prev["orders"][:n]
            and b["sightings"] == prev["sightings"]
            and b["withdrawal"]["workshopDisabledAt"]
            == prev["withdrawal"]["workshopDisabledAt"],
            "altered prefix",
        )
        if seen is None:
            require(b["orders"] == prev["orders"], "unearned alternative")
        counters["acted"] += int(seen is not None)
        old = at(prev)
        new = at(b)
        counters["earlier"] += int(new is not None and old is not None and new < old)
        counters["gained"] += int(old is None and new is not None)
        counters["lost"] += int(old is not None and new is None)
        counters["deadChange"] += z[0].count("D") - sum(t[3] for t in prev["end"])
        counters["differentLife"] += any(
            w[3] != v[3] for w, v in zip(prev["end"], b["end"], strict=True)
        )
        counters["jointChange"] += int(b["withdrawal"]["all"]) - int(
            prev["withdrawal"]["all"]
        )
        counters["differentTask"] += tuple(z[1]) != (
            prev["goal"]["disabled"],
            prev["withdrawal"]["all"],
            not prev["goal"]["mageFree"],
        )
        store[b["q"]["seed"]] = x
    return counters


def run(out=PUBLIC, root=None):
    create = root is not None
    if create:
        require(
            not out.exists()
            and not out.resolve().is_relative_to(ROOT)
            and not root.resolve().is_relative_to(ROOT),
            "new external directory",
        )
        out.mkdir(parents=True)
    else:
        summary = json.loads((out / "summary.json").read_bytes())
        require(
            summary["rankEligible"] is False
            and summary["code"] == code()
            and summary["rules"] == rules(),
            "different source",
        )
    hashes = {}

    def emit(name, raw):
        if create:
            write(out / name, raw)
        else:
            require((out / name).read_bytes() == raw, "modified " + name)
        hashes[name] = sha(raw)

    def source(place, name):
        raw = ((root / place if create else out) / name).read_bytes()
        emit(name, raw)
        return json.loads(raw)

    index = source("exit", "complete.json")
    require(
        index["rankEligible"] is False
        and index["pins"] == escape_turn.corridor_trials.evidence()
        and [k for k, d in index["rows"]]
        == ["-".join(a) for a in escape_turn.schedule()]
        and len(index["driver"]) == 64
        and set(index["actors"]) == set(scout.sim.trial.SEATS),
        "wrong roster",
    )
    for name, raw in audit_scout(source("probe", "probe.json")).items():
        emit(name, raw)
    grid, distances = escape_map.comparison()
    emit("map.csv", distances)
    trail = Counter()
    labels = [
        "acted",
        "earlier",
        "gained",
        "lost",
        "deadChange",
        "differentLife",
        "jointChange",
        "differentTask",
    ]
    groups = [["class", "opening", "action", "n", *labels]]
    paired = [
        [
            "class",
            "opening",
            "action",
            "seed",
            "oldGoals",
            "oldRefGoals",
            "newGoals",
            "newRefGoals",
        ]
    ]
    checks = Counter()
    draws = {}
    all_scores = {}
    main = json.loads((parent.PUBLIC / "summary.json").read_bytes())
    original = json.loads((parent.PUBLIC / "manifest.json").read_bytes())
    expected = dict(index["rows"])
    for who in scout.sim.trial.SEATS:
        keys = [k for k in escape_turn.schedule() if k[0] == who]
        before_keys = [k for k in scout.sim.schedule() if k[0] == who]
        title = who + ".json.gz"
        raw = (parent.PUBLIC / title).read_bytes()
        require(sha(raw) == main["files"][title], "changed baseline actor")
        before = dict(zip(before_keys, json.loads(gzip.decompress(raw)), strict=True))
        if create:
            runs = [parent.load_batch(root, "exit", "-".join(k)) for k in keys]
            emit(title, parent.burden_report.compact(runs))
        else:
            payload = (out / title).read_bytes()
            hashes[title] = sha(payload)
            require(hashes[title] == summary["files"][title], "changed record")
            runs = json.loads(gzip.decompress(payload))
        for key, batch in zip(keys, runs, strict=True):
            original_runs = before[key]
            require(
                digest(batch) == expected["-".join(key)]
                and [b["q"] for b in batch] == scout.sim.query(*key, 64)
                and digest(original_runs)
                == dict(original[1]["batches"])["-".join(key)],
                "changed replay",
            )
            view = {}
            counts = examine(batch, original_runs, view, draws, checks)
            trail.update(counts)
            groups.append([*key[:3], len(batch), *[counts[k] for k in labels]])
            for b in original_runs:
                seed = b["q"]["seed"]
                original_flag = "".join(
                    "Y" if x else "-"
                    for x in (
                        b["goal"]["disabled"],
                        b["withdrawal"]["all"],
                        not b["goal"]["mageFree"],
                    )
                )
                all_scores[who, *key[1:3], seed] = original_flag, view[seed]["mask"]
        del before, runs
    for (who, order, mode, seed), (a, c) in all_scores.items():
        if who == "Ref":
            continue
        b, d = all_scores["Ref", order, mode, seed]
        paired.append([who, order, mode, seed, a, b, c, d])
    emit("groups.csv", table(groups))
    emit("pairs.csv", table(paired))
    report = {
        "rankEligible": False,
        "code": code(),
        "rules": rules(),
        "files": hashes,
        "grid": grid,
        "executions": len(all_scores),
        "matched": dict(checks),
        "totals": dict(trail),
        "probes": sum(1 for w in scout.sim.trial.SEATS for _ in scout.requests(w)),
    }
    if create:
        write(out / "summary.json", encode(report))
    else:
        require(
            report == summary
            and {p.name for p in out.iterdir()} == {"summary.json", *hashes},
            "unexpected files",
        )
    print(report["totals"])
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, default=PUBLIC)
    p.add_argument("--root", type=Path)
    args = p.parse_args()
    run(args.out.resolve(), args.root.resolve() if args.root else None)
