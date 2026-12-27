"""Conditional peaceful approach, a real fight, the messenger, and actual delivery.

The common starting state places both parties inside with genuine directions
but no conversation with Rosa. Do not award anything for the invitation.
"""

import json
import sys
from collections import Counter, defaultdict
from dataclasses import replace
from fractions import Fraction as F
from functools import cache
from itertools import pairwise, product
from pathlib import Path

from strength.adventure import foundry_aftercare as support
from strength.adventure import foundry_duel as duel
from strength.adventure import foundry_home as home
from strength.adventure import foundry_parley as voice
from strength.adventure import grid_policy as grid
from strength.adventure import opening_index
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.landro_return import Stream
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

PUBLIC = ROOT / "docs/work-notes/hollow-peace-20261227"
ROUTE = (
    (1, 10, 2),
    (1, 11, 2),
    (1, 12, 2),
    (1, 12, 1),
    (1, 12, 0),
    (1, 11, 0),
    (1, 10, 0),
    (1, 9, 0),
    (0, 9, 0),
)
SPLIT = 36
SCENES = {
    "pocket": (False, True, True),
    "show": (True, True, True),
    "saveWind": (True, False, True),
    "existing": (True, True, False),
}
PARTIES = ("Fighter", "Ref")


@cache
def group(who):
    require(who in PARTIES, "wrong party")
    lineup = (who, "Rogue", "Wizard", "Druid")
    cards = []
    team = duel.verified()
    standby = duel.reserve_card()
    with duel.start.inputs.full_vocabulary():
        for name in lineup:
            c = standby if name == "Ref" else duel.start.options(name, 4, 0, 0)[0][1][0]
            if name != "Ref":
                require(team[name]["card"] == digest(c), "changed witness")
            cards.append(voice.profile(opening_index.sheet(c), name))
    require(
        cards[-1][1:3] == (True, "normal") and cards[1][0][0][2] == 2,
        "missing witness or spell",
    )
    return tuple(cards)


@cache
def speech(who, scene):
    crew = group(who)
    shown, spend, _ = SCENES[scene]
    return voice.calm(
        crew, shown, False, (3 if spend and who == "Fighter" else 0, 0, 0, 0)
    )


def approach(who, scene, seed):
    crew = group(who)
    shown, spend, new_order = SCENES[scene]
    stock = 3 if who == "Fighter" else 0
    job, plain, extra = speech(who, scene)
    stream = Stream(seed)
    role = (who, "Rogue", "Wizard", "Druid")[job]
    key = "calm/" + role
    roll = stream.number(key, 20)
    if shown:
        roll = max(roll, stream.number(key + "/edge", 20))
    result = roll + crew[job][0][0][2]
    charged = int(
        result < 14
        and spend
        and role == "Fighter"
        and result + stream.number(key + "/mind", 10) >= 14
    )
    success = int(result >= 14 or charged)
    return (
        role,
        plain + extra,
        success,
        charged,
        duel.Calmed(SPLIT, stock - charged, who == "Ref", True, new_order)
        if success
        else None,
    )


def check_path(mode, key, path):
    grid.consistent(
        path == ROUTE
        and all(
            sum(abs(x - y) for x, y in zip(p, q, strict=True)) == 1
            for p, q in pairwise(path)
        )
        and not any(row[:2] in duel.SPREAD.values() for row in path if row[2] == 0),
        "unclear catwalk",
    )
    feet = sum(10 if p[2] != q[2] else 5 for p, q in pairwise(path))
    # Two turns to climb down, room to communicate, no new threat or
    # readied weapon. A bonus-action cast, action and 30 feet on exit.
    grid.consistent(
        feet == 50 <= 2 * 30
        and 12 < SPLIT < 60
        and duel.entrance(mode)["paidFeet"] == 30,
        "too late or no exit",
    )


def play(who, seed, mode, entry, lanes, paths):
    require(
        who in PARTIES
        and entry.replacement == (who == "Ref")
        and entry.spread
        and entry.seconds == SPLIT,
        "changed cast",
    )
    report = []

    def victory(order, bodies, spots, sick, cycles):
        report.append(
            home.care(
                seed, mode, order, bodies, spots, sick, cycles, lifted=True, paths=paths
            )
        )

    v = duel.run(seed, mode, 78, "normal", lanes, calmed=entry, on_victory=victory)
    require(
        v["victory"] == len(report)
        and v["magic"] + v["shield"] + v["leftMageSlots"] == 6
        and v["leftHealingSlots"] == 6
        and v["reserved"] == 0
        and v["windUsed"] <= entry.wind
        and v["surgeUsed"] <= int(who == "Fighter"),
        "borrowed resource",
    )
    row = {
        "won": v["victory"],
        "foughtOpen": v["open"],
        "seconds": v["secondsBefore"],
        "magic": v["magic"] + v["shield"],
        "surge": v["surgeUsed"],
        "healed": v["windUsed"],
        "duringDead": v["dead"],
        "lateDead": 0,
        "patients": 0,
        "reported": 0,
        "delivered": 0,
        "at": 0,
    }
    if not report:
        return row
    # Serapio was never knocked out. He is conscious, outside and under
    # escort. He can answer voluntarily after the victory is communicated.
    t = report[0]
    row.update(
        lateDead=t["moreDead"], patients=t["stable"], reported=int(bool(t["signal"]))
    )
    if t["signal"]:
        inside = tuple(t["patients"].split("|")) if t["patients"] else ()
        support.audit(mode, (inside, ""), support.muster(inside, ""))
        require(t["keeper"] in duel.INSIDE and t["keeper"] not in inside, "no guard")
        visit = home.situation("stranger")
        cast = visit.factory + SPLIT
        end = cast + 6 * v["victoryCycle"]
        informed = end + t["signal"]
        depart = informed + 60 * t["stable"] + 6
        arrived = home.walk(depart, home.TRIP)
        event = home.COMMISSION(
            0,
            None,
            separated=cast,
            destroyed=end - 1,
            delivered=arrived,
            outside_observed=True,
        )
        require(
            visit.receipt(arrived - 1, event).low == F(1, 2)
            and visit.receipt(arrived, event).low == 1
            and visit.receipt(arrived, replace(event, delivered=None)).low == F(1, 2),
            "incomplete journey",
        )
        row.update(delivered=1, at=arrived)
    return row


def compute():
    lanes = {m: {} for m in grid.MODES}
    paths = {m: {("door",): home.EXIT} for m in grid.MODES}
    layout = grid.choose({m: {"ladder": ROUTE} for m in grid.MODES}, check_path)

    @cache
    def actual(who, seed, mode, entry):
        return play(who, seed, mode, entry, lanes, paths[mode])

    matched = []
    buckets = defaultdict(Counter)
    for scene, mode in product(SCENES, grid.MODES):
        for i, seed in enumerate(duel.SEEDS):
            batch = i // 512
            row = {
                "case": scene,
                "mode": mode,
                "seed": seed,
                "batch": batch,
                "rankEligible": False,
            }
            for who in PARTIES:
                role, rate, talked, charge, entry = approach(who, scene, seed)
                result = actual(who, seed, mode, entry) if entry else {}
                facts = {"n": 1, "talked": talked, "wind": charge}
                for k in (
                    "won",
                    "foughtOpen",
                    "seconds",
                    "magic",
                    "surge",
                    "healed",
                    "duringDead",
                    "lateDead",
                    "patients",
                    "reported",
                    "delivered",
                    "at",
                ):
                    facts[k] = result.get(k, 0)
                # Enumerate ordinary and paid successes inside this opening.
                # Replaying the same fight with different resources does
                # not give this seed extra weight. A miss remains open.
                _, plain, extra = speech(who, scene)
                exact = lost = F()
                for debit, weight in enumerate((plain, extra)):
                    if not weight:
                        continue
                    arm = duel.Calmed(
                        SPLIT,
                        3 - debit if who == "Fighter" else 0,
                        who == "Ref",
                        True,
                        SCENES[scene][2],
                    )
                    branch = actual(who, seed, mode, arm)
                    exact += weight * branch["delivered"]
                    lost += weight * (branch["duringDead"] + branch["lateDead"])
                require(exact <= rate <= 1, "oversubscribed seed")
                facts.update(
                    confirmed=exact,
                    combatOpen=rate - exact,
                    withoutWindow=1 - rate,
                    expectedDeaths=lost,
                    expectedWind=extra,
                )
                facts["unplayed"] = 1 - talked
                facts["open"] = 1 - facts["delivered"]
                require(
                    facts["won"] + facts["foughtOpen"] == talked
                    and facts["delivered"] <= facts["reported"] <= facts["won"],
                    "unearned victory",
                )
                row[who + "_speaker"] = role
                row.update({who + "_" + k: v for k, v in facts.items()})
                for b in (batch, 2):
                    dest = buckets[scene, mode, b, who]
                    dest.update(facts)
                    dest["expected"] += rate
            matched.append(row)
    for key in sorted(set.union(*(set(v) for v in lanes.values()))):
        for mode, group_ in lanes.items():
            group_.setdefault(key, duel.path(mode, *key))
    for key in sorted(set.union(*(set(v) for v in paths.values()))):
        if key == ("door",):
            continue
        for mode, group_ in paths.items():
            group_.setdefault(key, duel.path(mode, *key[1:]))
    verdicts = [layout, grid.choose(lanes, duel.audit), grid.choose(paths, home.audit)]
    results = []
    for (scene, mode, b, who), v in sorted(buckets.items()):
        require(v["n"] == (1024 if b == 2 else 512), "lost an opening")
        results.append(
            dict(case=scene, mode=mode, batch=b, who=who, **v, rankEligible=False)
        )
    margins = []
    for scene, mode, b in product(SCENES, grid.MODES, (0, 1, 2)):
        own, ref = (buckets[scene, mode, b, k] for k in PARTIES)
        n = own["n"]
        # No verified branch settles an unsuccessful run as a loss.
        # Keep open mass rather than normalizing by reached windows.
        margins.append(
            {
                "case": scene,
                "mode": mode,
                "batch": b,
                "n": n,
                "speech": (own["expected"] - ref["expected"]) / n,
                "observed": F(own["delivered"] - ref["delivered"], n),
                "confirmed": (own["confirmed"] - ref["confirmed"]) / n,
                "low": own["confirmed"] / n - 1,
                "high": 1 - ref["confirmed"] / n,
                "rankEligible": False,
            }
        )
    return verdicts, {"turns": matched, "results": results, "margins": margins}


def build(out=None):
    v, content = compute()
    meta = {
        "rankEligible": False,
        "checks": v,
        "primary": "alternating" if any(i["quarantined"] for i in v) else "square",
        "program": sha(Path(__file__).read_bytes()),
        "earlier": {
            module.PUBLIC.name: sha((module.PUBLIC / "evidence.json").read_bytes())
            for module in (support, voice, duel)
        },
        "source": digest(
            read(
                "adventure/adventure-jttrc.json",
                "/adventureData/0/data/4/entries/9/entries/7",
            )
        ),
        "reserve": digest(duel.reserve_card()),
    }
    if out is None:
        prev = json.loads((PUBLIC / "evidence.json").read_bytes())
        files = prev.pop("tables")
        require(prev == meta, "new evidence")
        for (k, n, h), (name, rows) in zip(files, content.items(), strict=True):
            require(
                k == name + (".csv.gz" if name == "turns" else ".csv")
                and len(rows) == n
                and sha((PUBLIC / k).read_bytes()) == h
                and data(PUBLIC / k)
                == [{s: str(a) for s, a in row.items()} for row in rows],
                "new replay",
            )
    else:
        require(
            not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
            "external only",
        )
        out.mkdir()
        meta["tables"] = [
            save(out, k, rows, compress=k == "turns") for k, rows in content.items()
        ]
        (out / "evidence.json").write_bytes(encode(meta))
        print(meta["primary"], meta["tables"])


if __name__ == "__main__":
    build(Path(sys.argv[1]) if len(sys.argv) > 1 else None)
