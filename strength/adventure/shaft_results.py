"""Matched witnessed outcomes, censoring, threat awareness and directional checks."""

import json
import sys
import tempfile
from collections import Counter
from pathlib import Path

from strength.storage import ROOT

from . import crag_results as old
from . import grid_policy
from . import shaft_armor as armor
from . import shaft_check as check
from . import shaft_costs as costs
from . import shaft_edition as stage
from . import shaft_offer as offer
from . import shaft_order as seats
from . import shaft_protection as protection
from . import shaft_reference as control
from . import shaft_revision as revision
from . import shaft_runs as sim
from .chain_catalog import require
from .chapter_trials import save
from .live_pilot import sha
from .margin_review import LABELS, classify
from .ritual_trials import load
from .validation import digest, verify_bundle

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/shaft-20261221"
LEDGER = old.PUBLIC.parent / "bell-20261220/ledger.csv"
PAIR = (*control.TRIALS, *seats.PLANS)
ALL = (*sim.ARMS, *seats.PLANS)
MEASURES = [
    "answered",
    "terms",
    "accepted",
    "assembled",
    "enter",
    "delayed",
    "fell",
    "prolonged",
    "hearing",
    "lit",
    "vigilance",
    "prepared",
    "matchedTime",
    "fallout",
    "interrupted",
    "inTime",
    "separated",
    "deadAbove",
    "downAbove",
    "aboveWon",
    "roomClosed",
    "held",
    "proof",
    "returned",
    "delivered",
    "previous",
    "overall",
    "noSurvivor",
    "hostageLost",
    "liveOpen",
    "deathInDelivery",
    "dead",
    "arrivedParty",
    "returnedSlot",
    "returnedAllies",
    "healed",
    "stuck",
    "early",
    "safeSlow",
    "shieldEarly",
    "stopEarly",
    "shield",
    "stopped",
    "feather",
    "shotAt",
    "downed",
    "exposed",
    "fellInFight",
    "seatDead",
    "seatReached",
    "secondIn",
    "acted",
    "mainDash",
    "firstCast",
    "fired",
]


def basis():
    paths = [
        *sorted(HERE.glob("shaft_*.*")),
        HERE / "ordinary_seat.mjs",
        HERE / "den_checkpoint.mjs",
        HERE / "aftermath_edition.py",
        HERE / "burden_sheets.py",
        old.PREVIOUS,
        old.PUBLIC / "audit.json",
        LEDGER,
    ]
    return {str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in paths if p.is_file()}


def flag(x, name):
    return next((e for e in x["log"] if e["type"] == name), None)


def eligible(o):
    a = o["a"]
    b = o["b"]
    require(
        a["answer"] == b["answer"]
        and a["prefix"] == b["prefix"]
        and a["turnStart"] == b["turnStart"]
        and not a["rankEligible"]
        and not b["rankEligible"],
        "different answer checkpoint",
    )
    return bool(a["lost"] and not a["hostageDead"] and any(not v[1] for v in a["end"]) and a["ye"])


def lineup(x, tag):
    from .cordon_grants import roll

    q = x["q"]
    row = flag(x, "formation")
    lineup = flag(x, "lineup")
    if tag not in seats.PLANS or not lineup:
        return
    require(row and row["plan"] == q["seats"], "missing declarations")
    people = row["candidates"]
    ids = [p["id"] for p in people]
    require(all(p["life"] > 0 for p in people) and len(ids) == len(set(ids)), "ineligible marcher")
    strength = [2 * p["defense"] + p["life"] for p in people]
    require(strength == sorted(strength, reverse=True), "formation altered before decision")
    leader = row["forced"] or (
        max(people, key=lambda p: p["stealth"])["id"] if q["seats"] == "leader" else ids[0]
    )
    pending = [i for i in ids if i != leader]
    chosen = [leader]
    if q["seats"] == "signal":
        for p in people:
            require(not p["canDash"] or (p["id"] == "rogue" and q["level"] >= 2), "dash without ability")
            require(not p["canHeal"] or p["id"] == "cleric", "healing by wrong seat")
            require(not p["canStrike"] or p["id"] == "wizard", "wrong missile source")
        for pos in range(1, len(ids)):
            pool = [p for p in people if p["id"] in pending]
            choices = next(
                t
                for t in (
                    [p["id"] for p in pool if p["canHeal"]],
                    [p["id"] for p in pool if p["canStrike"]],
                    [p["id"] for p in pool if not p["canDash"]],
                    pending,
                )
                if t
            )
            k = roll(q["seed"], len(choices), "shaft-line", pos)
            pick = sorted(choices)[k - 1]
            pending.remove(pick)
            chosen.append(pick)
    elif q["seats"] in ("second", "last") and "wizard" in pending:
        pending.remove("wizard")
        pending.insert(0 if q["seats"] == "second" else len(pending), "wizard")
    chosen += pending
    require(row["chosen"] == lineup["order"] == chosen, "violated declaration")


def seat_effect(x):
    line = flag(x, "lineup")
    b = flag(x, "breach")
    state = {
        "position": line["order"].index("wizard") + 1 if line and "wizard" in line["order"] else 0,
        "seatReached": 0,
        "secondIn": 0,
        "acted": 0,
        "mainDash": 0,
        "firstCast": 0,
        "fired": 0,
        "roster": " ".join(line["order"]) if line else None,
    }
    if not b:
        return state
    emerge = next(
        (v for v in x["steps"] if v[4] and v[4].get("action") == "emerge" and v[4]["id"] == "wizard"), None
    )
    if not emerge and b["head"] != "wizard":
        return state
    state["seatReached"] = 1
    state["secondIn"] = int(state["position"] == 2)
    state["mainDash"] = int(bool(emerge and emerge[4]["dashed"]))
    for t, _, _, who, s, paid in x["steps"]:
        if who != "wizard" or not paid or not s or s.get("action") not in check.LIMITS:
            continue
        state["fired"] = 1
        if (emerge and t == emerge[0]) or (not emerge and t < b["contact"] + 6):
            state["acted"] = 1
            state["firstCast"] = int(s["action"] == "Magic Missile")
    require(not (state["mainDash"] and state["acted"]), "free main action")
    return state


def contrasts(groups):
    views = []
    for mode in grid_policy.MODES:
        for lv in (1, 2):
            for part in ("all", "a", "b"):
                for side in ("full", "ref"):
                    for prefix in ("", "short-"):
                        a, b = (
                            [
                                r
                                for r in groups[side, prefix + k]
                                if r["grid"] == mode and r["level"] == lv and part in ("all", r["part"])
                            ]
                            for k in ("second", "last")
                        )
                        pairs = list(zip(a, b, strict=True))
                        require(
                            all(
                                x["before"] == y["before"]
                                and x["seed"] == y["seed"]
                                and x["lead"] == y["lead"]
                                for x, y in pairs
                            ),
                            "different leader",
                        )
                        changed = [(x, y) for x, y in pairs if x["roster"] != y["roster"]]
                        for x, y in changed:
                            require(
                                x["position"] == 2
                                and y["position"] == len(y["roster"].split())
                                and x["roster"].split()[2:] == y["roster"].split()[1:-1],
                                "reshuffled others",
                            )
                        joint = [(x, y) for x, y in changed if x["enter"] and y["enter"]]
                        data = {
                            "side": side,
                            "grid": mode,
                            "level": lv,
                            "part": part,
                            "scenario": "grip" if prefix else "shelf",
                            "n": len(a),
                            "swapped": len(changed),
                            "joint": len(joint),
                        }
                        for attr in (
                            "acted",
                            "firstCast",
                            "fired",
                            "mainDash",
                            "seatReached",
                            "delivered",
                            "dead",
                            "exposed",
                            "fellInFight",
                            "seatDead",
                            "shotAt",
                        ):
                            for i, which in enumerate(("second", "last")):
                                data[attr + "_" + which] = sum(p[i][attr] for p in joint)
                        data.update(
                            gained=sum(x["delivered"] > y["delivered"] for x, y in pairs),
                            lost=sum(x["delivered"] < y["delivered"] for x, y in pairs),
                        )
                        views.append(data)
    return views


def detail(tag, side, x, prior):
    x["q"]
    lineup(x, tag)
    late = eligible(prior)
    check.audit(x, prior, late)
    if side == "ref":
        check.control(x)
    basic = old.describe(tag, x, prior, late)
    b = flag(x, "breach")
    start = flag(x, "lineup")
    status = flag(x, "exchange")
    waiting = bool(b and b["leave"] > b["when"])
    traces = b["cues"]["traces"] if b else []
    arrived = {b["head"]} if b else set()
    falls = []
    longWait = []
    lateHits = []
    who = []
    initiative = []
    tries = 0
    seen = False
    first = next((h["time"] for h in x["log"] if h["type"] == "rung"), None)
    for a in x["log"]:
        if a["type"] == "shaft" and a["direction"] == "up" and first is not None and a["time"] > first:
            if a["damage"]:
                falls.append(a["who"])
            if a["result"] == "slow":
                longWait.append(a["who"])
    for t, _, _, u, v, _ in x["steps"]:
        if not v:
            continue
        key = v.get("action")
        if key == "inner-initiative":
            initiative.append((v["id"], v["faces"], v["disadvantage"]))
        if key == "late-climb":
            tries += 1
            if v["damage"]:
                lateHits.append(v["who"])
        if key == "emerge":
            arrived.add(v["id"])
        if key in check.LIMITS:
            who.append((u, v["target"], v.get("hit"), v.get("hpAfter")))
        if key == "separation":
            seen = True
    require(seen == (x["reason"] == "split-open"), "lost separation")
    down = dead = won = 0
    behind = 0
    if seen:
        upper = [p for i, p in zip(check.prior.IDS, status["group"], strict=True) if i in arrived]
        behind = sum(
            p[0] > 0 for i, p in zip(check.prior.IDS, status["group"], strict=True) if i not in arrived
        )
        dead = int(all(t[1] for t in upper))
        down = int(not dead and not any(t[0] > 0 for t in upper))
        won = 1 - dead - down
        require(
            won
            == int(not next(v[4]["foes"] for v in x["steps"] if v[4] and v[4].get("action") == "separation")),
            "split status",
        )
    safety = {
        id
        for (id, at), member in zip(x["final"], x["remaining"], strict=True)
        if at == "village" and not member[2]
    }
    desc = {
        k: basic[k]
        for k in (
            "group",
            "level",
            "seed",
            "grid",
            "part",
            "reason",
            "answered",
            "terms",
            "accepted",
            "proof",
            "returned",
            "delivered",
            "previous",
            "overall",
            "noSurvivor",
            "hostageLost",
            "liveOpen",
            "dead",
            "deathInDelivery",
            "slots",
            "arrows",
            "arrived",
            "result",
            "witness",
        )
    }
    data = {
        "side": side,
        **desc,
        "assembled": int(bool(start)),
        "enter": int(bool(b)),
        "delayed": int(waiting),
        "fell": int(bool(falls)),
        "prolonged": int(bool(longWait)),
        "hearing": int(any(t["heard"] for t in traces)),
        "lit": int(bool(b and b["cues"]["lit"])),
        "vigilance": int(bool(b and b["cues"]["aware"])),
        "prepared": int(bool(b and b["cues"]["warned"])),
        "matchedTime": int(bool(b and b["reason"] == "time")),
        "fallout": int(bool(lateHits)),
        "interrupted": int(x["reason"] in ("climb-aid-open", "hold-interrupted")),
        "inTime": int(bool(b and b["reason"] == "together")),
        "separated": int(seen),
        "deadAbove": dead,
        "downAbove": down,
        "aboveWon": won,
        "roomClosed": int(b is not None and not flag(x, "evidence")),
        "held": int(bool(start and start["shade"])),
        "arrivedParty": len(safety),
        "returnedSlot": int("wizard" in safety),
        "returnedAllies": len(safety - {"wizard"}),
        "healed": int(any(v[4] and v[4].get("action") == "Healing Word" for v in x["steps"])),
        "stuck": basic["mouth"],
        "early": basic["climbFail"],
        "safeSlow": int(bool(flag(x, "rejoined"))),
        "ready": sum(h["type"] == "rung" for h in x["log"]),
        "catchupChecks": tries,
        "behind": behind,
        "lead": start and start["head"],
        "lamp": start and start["kind"],
        "when": first,
        "wait": b["leave"] - first if b else None,
        "contact": b and b["contact"],
        "why": b and b["reason"],
        "checks": len(traces),
        "heardBy": " ".join(b["cues"]["aware"]) if b else None,
        "actions": digest(who),
        "initiative": digest(initiative),
        "before": digest([x["asked"], x["first"], x["start"], x["guideBefore"], x["began"]]),
        "path": digest(
            [
                v
                for v in x["log"]
                if v["type"] not in ("breach", "contact", "exchange") and (not b or v["time"] < b["contact"])
            ]
        ),
        "firstAction": " > ".join(who[0][:2]) if who else None,
    }
    require(
        data["returnedSlot"] + data["returnedAllies"] == data["arrivedParty"] and data["arrivedParty"] <= 4,
        "survival",
    )
    data.update(costs.combat(x, prior))
    data.update(seat_effect(x))
    return data


def group(rows):
    n = len(rows)
    stats = {k: sum(r[k] for r in rows) for k in MEASURES}
    require(
        0
        <= stats["delivered"]
        <= stats["returned"]
        <= stats["proof"]
        <= stats["enter"]
        <= stats["terms"]
        <= n,
        "funnel",
    )
    require(
        stats["separated"] == sum(stats[k] for k in ("downAbove", "deadAbove", "aboveWon")),
        "split accounting",
    )
    require(stats["overall"] + stats["liveOpen"] <= n, "mixed outcomes")
    return stats


def panel(records):
    sums = []
    pairs = []
    differences = []
    switch = []
    for mode in grid_policy.MODES:
        for lv in (1, 2):
            for part in ("all", "a", "b"):
                groups = {}
                for (side, tag), raw in records.items():
                    groupRows = {
                        r["seed"]: r
                        for r in raw
                        if r["grid"] == mode and lv == r["level"] and part in ("all", r["part"])
                    }
                    badges = {"grid": mode, "level": lv, "part": part, "n": len(groupRows)}
                    require(len(groupRows) == (96 if part == "all" else 48), "missing seeds")
                    groups[side, tag] = groupRows
                    sums.append({**badges, "side": side, "group": tag, **group(list(groupRows.values()))})
                for side in ("full", "ref"):
                    for which in PAIR if side == "ref" else ALL:
                        if which in ("shelf", "captives"):
                            continue
                        match = "grip" if which.startswith(("short-", "grip-")) else "shelf"
                        left = groups[side, match]
                        right = groups[side, which]
                        require(left.keys() == right.keys(), "misaligned seeds")
                        dx = [(x, right[s]) for s, x in left.items()]
                        if which in ("quiet", "passive", "posted", "pack", "warning"):
                            require(
                                all(a["path"] == b["path"] and a["contact"] == b["contact"] for a, b in dx),
                                "response changed pre-contact actions",
                            )
                        up = sum(a["delivered"] < b["delivered"] for a, b in dx)
                        dn = sum(a["delivered"] > b["delivered"] for a, b in dx)
                        switch.append(
                            {
                                **badges,
                                "side": side,
                                "old": match,
                                "new": which,
                                "gain": up,
                                "loss": dn,
                                "both": sum(a["delivered"] and b["delivered"] for a, b in dx),
                                "changedInitiative": sum(a["initiative"] != b["initiative"] for a, b in dx),
                                "changedFirst": sum(a["firstAction"] != b["firstAction"] for a, b in dx),
                                "noSplit": sum(
                                    a["delivered"] > b["delivered"] and not b["separated"] for a, b in dx
                                ),
                            }
                        )
                compare = {}
                for tag in PAIR:
                    left = groups["full", tag]
                    right = groups["ref", tag]
                    require(left.keys() == right.keys(), "unmatched seat")
                    both = [k for k, r in left.items() if r["enter"] and right[k]["enter"]]
                    shared = [k for k, r in left.items() if r["terms"] and right[k]["terms"]]
                    p = {**badges, "group": tag, "both": len(both), "bothTerms": len(shared)}
                    for field in (
                        "overall",
                        "delivered",
                        "terms",
                        "enter",
                        "liveOpen",
                        "dead",
                        "returnedSlot",
                        "returnedAllies",
                        "separated",
                        "previous",
                        "inTime",
                    ):
                        a, b = [sum(r[field] for r in col.values()) for col in (left, right)]
                        p[field + "Full"] = a
                        p[field + "Ref"] = b
                        p[field + "Net"] = a - b
                    for name, idx in (("contact", both), ("termsBoth", shared)):
                        a, b = [sum(col[j]["delivered"] for j in idx) for col in (left, right)]
                        p[name + "Full"] = a
                        p[name + "Ref"] = b
                        p[name + "Net"] = a - b
                    p["gain"] = sum(r["overall"] > right[k]["overall"] for k, r in left.items())
                    p["loss"] = sum(r["overall"] < right[k]["overall"] for k, r in left.items())
                    require(p["gain"] - p["loss"] == p["overallNet"], "paired result")
                    p["low"] = p["overallNet"] - p["liveOpenRef"]
                    p["high"] = p["overallNet"] + p["liveOpenFull"]
                    pairs.append(p)
                    compare[tag] = p
                for tag, row in compare.items():
                    if tag in ("shelf", "captives"):
                        continue
                    match = "grip" if tag.startswith("short-") else "shelf"
                    base = compare[match]
                    a, b = [row["overall" + s] - base["overall" + s] for s in ("Full", "Ref")]
                    now = classify((a, a), (b, b))

                    def bounds(s, delta, base=base, row=row):
                        return delta - base["liveOpen" + s], delta + row["liveOpen" + s]

                    interval = classify(bounds("Full", a), bounds("Ref", b))
                    differences.append(
                        {
                            **badges,
                            "base": match,
                            "group": tag,
                            "own": a,
                            "other": b,
                            "net": a - b,
                            "label": now,
                            "includingOpen": interval,
                        }
                    )
    return sums, pairs, differences, switch


def offers(work, geometry, raw):
    evidence = []
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        for n in (1, 2, 3):
            for key in offer.RCT:
                if n == 2:
                    name = {"full": "paid-shelf", "armor": "armor-shelf", "ref": "ref-shelf"}[key]
                    rows = load(work, name)
                else:
                    name = f"offer-{key}-{n}"
                    packet = load(work, name)
                    for lv, signature in packet["names"].items():
                        checked = offer.derive(Path(tmp), offer.baseline(work, key, int(lv)), n)
                        require(checked.name == signature, "unreviewed H6 fork")
                        verify_bundle(work / "offer" / signature, signature)
                    rows = packet["rows"]
                    raw[name] = digest(rows)
                expect = sim.cases("shelf") if key == "ref" else revision.questions("shelf")
                require([x["q"] for x in rows] == expect, "H6 pairing")
                both = {m: {} for m in grid_policy.MODES}
                for x in rows:
                    q = x["q"]
                    both[q["grid"]][q["level"], q["seed"]] = x
                    start = x["log"][0]["signs"]
                    require(
                        not x["rankEligible"]
                        and x["at"] == 86400
                        and (not x["answered"] or start["seenLosses"] >= n),
                        "premature offer",
                    )
                    if n != 2:
                        check.prior.actions(x)
                        if key == "ref":
                            check.control(x)
                        if b := flag(x, "breach"):
                            check.check_hearing(q, b)
                            check.arrivals(q, x, b)
                        if x["delivered"]:
                            require(
                                x["guide"]["at"] == "village"
                                and not x["guide"]["dead"]
                                and x["goals"][1] is True,
                                "no recovery",
                            )
                            if x["reason"] == "delivered":
                                require(
                                    flag(x, "presented")
                                    and flag(x, "ransom")["accepted"]
                                    and any(
                                        m[2] == "travel-party" and m[-1] == "village" and "guide" in m[3]
                                        for m in x["moves"]
                                    ),
                                    "no handoff",
                                )
                    evidence.append(
                        {
                            **{p: q[p] for p in old.KEYS},
                            "side": key,
                            "threshold": n,
                            "answered": int(x["answered"]),
                            "terms": int(bool(flag(x, "terms"))),
                            "contact": int(bool(flag(x, "breach"))),
                            "delivered": int(x["reason"] == "delivered"),
                            "overall": int(x["delivered"]),
                            "dead": sum(v[2] for v in x["remaining"]),
                            "liveOpen": int(
                                x["goals"][1] is None
                                and not x["guide"]["dead"]
                                and any(not v[2] for v in x["remaining"])
                            ),
                            "witness": digest(x),
                        }
                    )
                if n != 2:
                    geometry[name] = grid_policy.choose(both, check.geometry)
    summary = []
    for mode in grid_policy.MODES:
        for lv in (1, 2):
            for n in (1, 2, 3):
                for key in offer.RCT:
                    selected = [
                        r
                        for r in evidence
                        if (r["grid"], r["level"], r["threshold"], r["side"]) == (mode, lv, n, key)
                    ]
                    require(len(selected) == 96, "incomplete offer group")
                    summary.append(
                        dict(
                            grid=mode,
                            level=lv,
                            threshold=n,
                            side=key,
                            n=len(selected),
                            **{
                                f: sum(r[f] for r in selected)
                                for f in (
                                    "answered",
                                    "terms",
                                    "contact",
                                    "delivered",
                                    "overall",
                                    "dead",
                                    "liveOpen",
                                )
                            },
                        )
                    )
    return summary, evidence


def build(source, work, out):
    require(all(not f.resolve().is_relative_to(ROOT.resolve()) for f in (source, work, out)), "external only")
    v = load(source, "hostage")
    manifest = old.public()
    previous = old.read(old.PREVIOUS)
    require(
        len(v) == 192 and all(t["witness"] == digest(a) for t, a in zip(previous, v, strict=True)),
        "stale anchors",
    )
    base = work / "code/chapters" / manifest["program"]
    package = work / "programs" / load(work, "package")
    refNames = load(work, "refs")
    anchors = load(work, "old-ref")
    require(len(anchors) == 192 and [t["q"] for t in anchors] == [r["q"] for r in v], "unmatched anchors")
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        rebuilt = stage.edition(Path(tmp) / "programs", base)
        require(rebuilt.name == package.name, "different climb")
        verify_bundle(package, package.name)
        for level in (1, 2):
            ref = control.edition(Path(tmp) / "ref", rebuilt, level)
            require(ref.name == refNames[str(level)], "different ordinary seat")
            verify_bundle(work / "refs" / ref.name, ref.name)
        variants = load(work, "order")
        for idx, name in variants.items():
            parent = package if idx == "full" else work / "refs" / refNames[idx]
            require(seats.edition(Path(tmp) / "offshoot", parent).name == name, "unmatched order edition")
            verify_bundle(work / "offshoot" / name, name)
        rx = revision.fresh(work)
        hooks = load(work, "react")
        require({k: p.name for k, p in rx.items()} == hooks, "updated spell implementation")
    updated = load(work, "react-start")
    require([t["q"] for t in updated] == [t["q"] for t in v], "missing current anchors")
    for item in updated:
        for letter in ("a", "b"):
            costs.first_events(item[letter])
    armor_names = load(work, "armor")
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        for label, parent in rx.items():
            child = armor.edition(Path(tmp), parent)
            require(child.name == armor_names[label], "different protected branch")
            verify_bundle(work / "armor" / child.name, child.name)
    protected = load(work, "armor-start")
    den = protection.den(work, updated, protected)
    results = {}
    defended = {}
    previous_full = {}
    ablation = {}
    raw = {}
    geometry = {}
    for side, tests, prior in (
        ("full", ALL, v),
        ("ref", PAIR, anchors),
        ("corrected", (*ALL, *revision.CONTROLS), updated),
        ("armor", armor.ROUTES, protected),
    ):
        for tag in tests:
            if side in ("corrected", "armor"):
                name = ("armor-" if side == "armor" else "paid-") + tag
                expected = revision.questions(tag)
            else:
                name = tag if side == "full" else "ref-" + tag
                expected = (
                    sim.cases(tag)
                    if tag not in seats.PLANS
                    else [dict(q, seats=seats.PLANS[tag][1]) for q in sim.cases(seats.PLANS[tag][0])]
                )
                if tag in seats.PLANS:
                    name = "formation-" + side + "-" + tag
            batch = load(work, name)
            require([r["q"] for r in batch] == expected, "unpaired runs")
            raw[name] = digest(batch)
            both = {m: {} for m in grid_policy.MODES}
            rows = []
            if side == "full":
                previous_full[tag] = rows
            elif side == "armor":
                defended[tag] = rows
            elif tag in revision.CONTROLS:
                ablation[tag] = rows
            else:
                results["full" if side == "corrected" else side, tag] = rows
            for i, x in enumerate(batch):
                q = x["q"]
                require(prior[i // 2]["q"] == {"seed": q["seed"], "level": q["level"]}, "wrong checkpoint")
                both[q["grid"]][q["level"], q["seed"]] = x
                history = v if tag in revision.CONTROLS else prior
                rows.append(detail(tag, "full" if side == "corrected" else side, x, history[i // 2]))
            geometry[name] = grid_policy.choose(both, check.geometry)
            print(name, flush=True)
    prompts, hand = offers(work, geometry, raw)
    primary = "alternating" if any(r["primary"] == "alternating" for r in geometry.values()) else "square"
    allrows = [r for group in results.values() for r in group]
    totals, paired, diff, changes = panel(results)
    controls = costs.comparisons(
        previous_full, {**{k: results["full", k] for k in ALL}, **ablation}, (*ALL, *revision.CONTROLS)
    )
    history = old.read(LEDGER)
    for label in ("label", "includingOpen"):
        counts = Counter(r[label] for r in diff if r["part"] == "all")
        history.append(
            {"scope": "1A-shaft-" + label, "n": sum(counts.values()), **{k: counts[k] for k in LABELS}}
        )
    out.mkdir()
    files = [
        save(out, "itinerary", allrows, compress=True),
        save(out, "summary", totals),
        save(out, "paired", paired),
        save(out, "comparison", diff),
        save(out, "ledger", history),
        save(out, "changes", changes),
        save(out, "order", contrasts(results)),
        save(out, "reactions", controls),
        save(out, "threshold", prompts),
        save(out, "h6", hand, compress=True),
        save(out, "armor", protection.summary(den, defended, results)),
        save(out, "front", den),
        save(
            out,
            "mechanism",
            [
                dict(
                    r,
                    side="armor"
                    if name.startswith("armor-")
                    else "off"
                    if name in previous_full
                    else "local",
                )
                for name, rows in {
                    **previous_full,
                    **ablation,
                    **{"armor-" + k: v for k, v in defended.items()},
                }.items()
                for r in rows
            ],
            compress=True,
        ),
    ]
    info = {
        "basis": basis(),
        "program": package.name,
        "refs": refNames,
        "orders": variants,
        "parents": [digest(v), digest(anchors), digest(updated), digest(protected)],
        "armor": armor_names,
        "reaction": hooks,
        "total": len(raw) * 384,
        "records": len(allrows),
        "starts": len(v),
        "primary": primary,
        "ranges": geometry,
        "hashes": raw,
        "rankEligible": False,
        "files": files,
    }
    (out / "audit.json").write_text(json.dumps(info, sort_keys=True, ensure_ascii=False, indent=2) + "\n")
    public(out)


def public(folder=PUBLIC):
    v = json.loads((folder / "audit.json").read_bytes())
    keys = (
        {"paid-" + k for k in (*ALL, *revision.CONTROLS)}
        | set(sim.ARMS)
        | {f"offer-{side}-{n}" for side in offer.RCT for n in (1, 3)}
        | {"ref-" + k for k in control.TRIALS}
        | {"armor-" + k for k in armor.ROUTES}
        | {"formation-" + side + "-" + k for side in ("ref", "full") for k in seats.PLANS}
    )
    require(
        not v["rankEligible"]
        and v["program"]
        and v["primary"] in grid_policy.MODES
        and v["starts"] == 192
        and v["records"] == 384 * (len(ALL) + len(PAIR))
        and v["total"] == 384 * len(keys)
        and v["basis"] == basis()
        and v["ranges"].keys() == v["hashes"].keys() == keys,
        "stale or promoted report",
    )
    require(
        {a[0] for a in v["files"]}
        == {
            "itinerary.csv.gz",
            "summary.csv",
            "paired.csv",
            "comparison.csv",
            "changes.csv",
            "ledger.csv",
            "order.csv",
            "reactions.csv",
            "mechanism.csv.gz",
            "armor.csv",
            "front.csv",
            "h6.csv.gz",
            "threshold.csv",
        }
        and len(v["files"]) == 13,
        "files",
    )
    for file, n, h in v["files"]:
        p = folder / file
        require(sha(p.read_bytes()) == h and len(old.read(p)) == n, "different " + file)
    return v


if __name__ == "__main__":
    build(*(Path(v) for v in sys.argv[1:]))
