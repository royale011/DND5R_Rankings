"""Independently reconstruct rescue, custody, costs and bounds from physical receipts."""

import argparse
import json
from collections import Counter
from fractions import Fraction as F
from pathlib import Path

from . import recovery_followup as follow
from . import recovery_patron as patron
from . import recovery_run as run
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

CREW = ("wizard", "cleric", "warlock", "rogue")
NODES = {
    k: k
    for k in [
        "fort",
        "outside",
        "ramp",
        "bridge",
        "east",
        "cave5",
        "pen6",
        "secret-route",
        "archers-north",
        "archers-south",
    ]
}
LINKS = {
    frozenset(edge.split())
    for edge in [
        "outside ramp",
        "ramp fort",
        "fort bridge",
        "bridge east",
        "east cave5",
        "cave5 pen6",
        "archers-north secret-route",
        "secret-route fort",
        "archers-south fort",
    ]
}
PRICES = {
    **dict.fromkeys(patron.KINDS, 1000),
    "low": 500,
    "ten": 1000,
    "high": 2500,
    "donor": 500,
    "noDeal": 500,
    "repeat": 500,
    "delayed": 500,
}
FILES = [
    "recovery_nearby.mjs",
    "recovery_pledge.mjs",
    "recovery_patron.py",
    "recovery_followup.py",
    *run.engine.FILES,
    run.SCRIPT.name,
    run.engine.SOURCES.name,
    "recovery_run.py",
    "recovery_edition.py",
    "recovery_report.py",
]


def zone(x):
    return "outside" if x <= 20 else "ramp" if x < 90 else "fort"


def interval(full, done, deaths, entered):
    require(not done or full and not deaths, "unearned withdrawal")
    return [
        int(full) + int(done),
        0 if set(deaths) - set(entered) else 1 if deaths else 2,
    ]


def care(row):
    state = row["after"]
    require(
        state["plan"] == row["plan"]
        and row["first"] == "await-recovery"
        and state["start"] == row["start"]
        and state["through"] == row["at"]
        and state["stop"] == row["reason"],
        "stale handover",
    )
    start = row["start"]
    where = {k: zone(x) for k, x, *_ in row["initial"]}
    hp = {x[0]: x[2] for x in row["initial"]}
    watchers = {k: set(w) for k, _, w in row["witness"]}
    left = {}
    ready = {}
    captured = {}
    stored = set()
    locked = []
    unlocked = []
    release = []
    paid = None
    offer = None
    outsider = None
    clock = start
    require(state["bridge"] == all(x > 0 for x in row["bridge"]), "invented bridge")
    for event in state["log"]:
        t = event["at"]
        require(clock < t < state["deadline"], "advanced through a wake-up")
        kind = event["action"]
        guard = event.get("guard")
        person = event.get("patient")
        if kind == "hold-posts":
            require(
                clock == start
                and t - start == (3600 if row["plan"] == "delayed" else 60),
                "wrong response delay",
            )
        elif kind == "escort-step":
            a, b = event["from"], event["to"]
            require(
                a in NODES and b in NODES and (a == b or {a, b} in LINKS),
                "route discontinuity",
            )
            require("bridge" not in [a, b] or state["bridge"], "crossed a cut bridge")
            require(
                t - clock == 6 * max(1, (event["feet"] + 29) // 30)
                and event["feet"] >= 0,
                "free travel",
            )
            require(left.get(guard, a) == a, "missing guard travel")
            left[guard] = b
            ready[guard] = event["x"]
            if person:
                require(
                    captured.get(person) == guard and where[person] == a,
                    "unwitnessed custody",
                )
                where[person] = b
        elif kind == "unbar":
            require(
                left[guard] == "fort" and abs(ready[guard] - 90) <= 5, "unreachable bar"
            )
        elif kind == "take-charge":
            require(
                person not in captured
                and person in watchers
                and guard in watchers[person]
                and hp[person] == 0
                and left[guard] == where[person]
                and ready[guard] == next(x[1] for x in row["initial"] if x[0] == person)
                and event["burden"] <= 240,
                "unproved pickup",
            )
            captured[person] = guard
        elif kind == "store-gear":
            require(
                left[guard] == where[person] == "cave5"
                and captured[person] == guard
                and event["item"] not in stored,
                "invalid stash",
            )
            stored.add(event["item"])
        elif kind == "lock-pen":
            require(
                where[person] == left[guard] == "pen6" and person not in locked,
                "missing prisoner",
            )
            locked.append(person)
        elif kind == "heard-demand":
            require(
                sorted(event["prisoners"]) == sorted(locked)
                and event["amount"] == PRICES[row["plan"]] * len(locked)
                and left[guard] == "ramp"
                and ready[guard] == 25
                and offer is None,
                "unknown terms",
            )
            offer = event
        elif kind == "exchange":
            require(
                offer
                and event["lead"] == offer["lead"]
                and where[event["lead"]] == "outside"
                and hp[event["lead"]] > 0
                and t - offer["at"] == 1212 + 6 * int("relation" in state)
                and event["amount"] == offer["amount"]
                and paid is None
                and event["money"]
                and event["outbound"]
                and event["back"]
                and event["channel"] == "party",
                "unpaid or remote rescue",
            )
            paid = event
        elif kind == "outside-payment":
            require(
                offer
                and row["plan"] == "donor"
                and event["amount"] == offer["amount"]
                and not offer["lead"],
                "invented donation",
            )
            outsider = event
        elif kind == "unlock":
            require(
                (paid or outsider)
                and person in locked
                and person not in unlocked
                and where[person] == left[guard] == "pen6",
                "unearned release",
            )
            unlocked.append(person)
        elif kind == "release":
            require(
                where[person] == left[guard] == "outside"
                and person in unlocked
                and captured.pop(person) == guard
                and event["at"] < state["deadline"],
                "released too soon",
            )
            release.append(person)
        else:
            raise ValueError("unknown response event " + kind)
        clock = t
    require(
        set(state["deposited"]) == stored
        and len(state["deposited"]) == len(stored)
        and locked == state["prisoners"]
        and release == state["released"],
        "custody mismatch",
    )
    bill = paid["amount"] if paid else 0
    support = state.get("relation")
    if state.get("visit"):
        visit = state["visit"]
        require(
            offer
            and visit["at"] == offer["at"] + 612
            and visit["member"] == offer["lead"]
            and visit["zone"] == "forest"
            and visit["outbound"]
            and visit["request"],
            "invalid contact attempt",
        )
        if not support:
            require(
                not paid
                and state["stop"] == "declined"
                and visit["at"] == state["through"],
                "unverified refusal",
            )
            where[visit["member"]] = "forest"
    elif support:
        require(False, "missing visit")
    if support:
        grant = state["grant"]
        require(
            paid
            and state["plan"] == "camp"
            and grant["established"] == support["established"] == 0
            and grant["source"]
            == support["source"]
            == "conditional:pre-expedition-agreement"
            and grant["helper"] == support["helper"] == "fund-holder"
            and support["member"] == paid["lead"]
            and support["member"] in grant["members"]
            and grant["zone"] == support["zone"] == "forest"
            and support["receipt"]
            and support["accepted"]
            and support["fulfilled"]
            and support["costSettled"]
            and offer["at"] + 612 == support["request"] == paid["at"] - 606
            and 0 < support["amount"] == state["requested"] == bill - 1560
            and grant["limit"] == support["limit"] == 1000
            and support["remaining"] == grant["limit"] - support["amount"] >= 0,
            "invalid ally support",
        )
        bill -= support["amount"]
    require(
        state["paid"] == bill
        and state["cash"] == state["supplies"]["cash"] == 1560 - bill >= 0,
        "wrong group balance",
    )
    for w in state.get("wakes", []):
        require(
            w["id"] in locked and w["at"] == row["service"]["next"][w["id"]],
            "early awakening",
        )
        if w["spell"]:
            move = w["spell"]
            require(
                row["plan"] == "lit"
                and move["spell"] == "Misty Step"
                and move["rank"] == 2
                and move["feet"] <= 30
                and w["prepared"]
                and move["id"] == w["id"]
                and w["at"] <= move["at"] <= row["at"],
                "impossible escape",
            )
            where[w["id"]] = "cave5"
            captured.pop(w["id"])
    require(
        set(captured) == set(state["held"])
        and where == {x["id"]: x["at"] for x in state["final"]},
        "position mismatch",
    )
    require([q["patient"] for q in state["proof"]] == release, "missing handoff")
    for p in state["proof"]:
        if support:
            require(
                p["cause"] == "ally"
                and p["helper"] == support["helper"]
                and p["relation"] == support,
                "invented guarantee",
            )
        require(
            p == row["arrivals"][p["patient"]]
            and p["earned"] == bool(paid)
            and (
                not paid
                or p["charge"] == paid["money"]
                and p["paidBy"] == paid["lead"]
                and p["at"] == paid["at"]
            )
            and p["deliveredAt"]
            == next(
                a["at"]
                for a in state["log"]
                if a["action"] == "release" and a["patient"] == p["patient"]
            ),
            "credit mismatch",
        )
    return set(release) if paid else set()


def check_scene(row):
    require(row["rankEligible"] is False and not row["material"], "unbound scene")
    earned = care(row) if row["after"] else set()
    log = row["actions"]
    clock = row["start"]
    for pause in row["resumed"]:
        require(
            clock < pause["due"] <= pause["end"] and pause["awakened"], "clock reset"
        )
        for id in pause["awakened"]:
            require(
                any(e[:3] == [pause["due"], "stable-recovery", id] for e in log)
                and any(
                    e[1] == "stable-recovery-scheduled"
                    and e[2] == id
                    and e[3] == pause["due"]
                    for e in log
                ),
                "unearned recovery",
            )
        clock = pause["end"]
    require(
        clock <= row["at"]
        and set(row["entry"]) <= set(CREW)
        and row["dead"] == [v[0] for v in row["final"] if v[3]],
        "roster mismatch",
    )
    full = len(row["entry"]) == 4
    first = max(row["entry"].values(), default=0)
    for k, a in row["arrivals"].items():
        require(k == a["patient"] and a["escapedAt"] <= row["at"], "future escape")
        if a["cause"] in ("self", "party"):
            require(
                a["helper"] in CREW
                and a["at"] >= first
                and any(e[:3] == [a["at"], "withdrew", k] for e in log),
                "no withdrawal receipt",
            )
            if a["cause"] == "party":
                require(
                    any(
                        e[1:3] == ["lift", a["helper"]] and e[0] <= a["at"] for e in log
                    ),
                    "missing lift",
                )
            if a["safe"] and a["alive"]:
                earned.add(k)
        elif a["cause"] == "outside":
            require(k not in earned, "free external rescue")
        else:
            require(
                a["cause"] in ("ally", "ransom")
                and k in earned
                and (a["cause"] == "ally") == bool(row["after"].get("relation")),
                "false receipt",
            )
    done = full and len(earned) == 4 and not row["dead"]
    require(
        row["credit"]
        == {
            "entry": full or None,
            "withdrawal": done or None,
            "halfUnits": interval(full, done, row["dead"], row["entry"]),
        },
        "changed objective",
    )


def cases(rows):
    _, original, _ = run.source()
    expected = [
        (m, p, mode, x["seed"])
        for mode in ("react", "hurry")
        for m, plans in run.STUDY.items()
        for p in plans
        for x in original
        if x["choice"] == mode
    ]
    require(
        [(x["policy"], x["plan"], x["choice"], x["seed"]) for x in rows] == expected,
        "wrong conditional roster",
    )
    by = {(x["policy"], x["plan"], x["choice"], x["seed"]): x for x in rows}
    for x in rows:
        check_scene(x)
        m = x["policy"]
        tag = x["choice"], x["seed"]
        ref = by.get((m, "stand", *tag), x)
        require(
            x["prefix"] == ref["prefix"] and x["initial"] == ref["initial"],
            "changed opening in guard comparison",
        )
    for r in original:
        z = by["prior", "stand", r["choice"], r["seed"]]
        a = by["observe", "stand", r["choice"], r["seed"]]
        require(
            z["prefix"] == r["prefix"]
            and z["at"] == r["at"]
            and z["initial"] == a["initial"]
            and z["entry"] == a["entry"]
            and z["barred"] == a["barred"]
            and z["bridge"] == a["bridge"],
            "different previous ending",
        )
    return by


def stats(rows):
    n = len(rows)
    lower, upper = [
        sum(v) for v in zip(*(x["credit"]["halfUnits"] for x in rows), strict=True)
    ]
    return {
        "n": n,
        "entry": sum(x["credit"]["entry"] is True for x in rows),
        "clear": sum(x["credit"]["withdrawal"] is True for x in rows),
        "deaths": sum(bool(x["dead"]) for x in rows),
        "open": sum(a != b for a, b in (x["credit"]["halfUnits"] for x in rows)),
        "range": [str(F(t, 2 * n)) for t in (lower, upper)],
    }


def study(rows):
    cases(rows)
    out = {}
    for policy, plans in run.STUDY.items():
        for plan in plans:
            local = [r for r in rows if r["policy"] == policy and r["plan"] == plan]
            cases_after = [r["after"] for r in local if r["after"]]
            out[policy + "/" + plan] = dict(
                **stats(local),
                endings=dict(Counter(r["reason"] for r in local)),
                detained=sum(len(c["prisoners"]) for c in cases_after),
                released=sum(len(c["released"]) for c in cases_after),
                payer=sum(c["paid"] > 0 for c in cases_after),
                awake=sum(len(q["awakened"]) for r in local for q in r["resumed"]),
                blink=sum("outOfCell" in c for c in cases_after),
            )
    return out


def actions(rows):
    parent, _, fresh = run.source()
    expected = [
        (m, p, t["seed"])
        for m in run.MODES
        for p in run.FRONT
        for t in parent
        if t["choice"] == m
    ]
    require(
        [(v["choice"], v["policy"], v["seed"]) for v in rows] == expected,
        "changed opening frame",
    )
    old = {(x["choice"], x["seed"]): x for x in parent}
    result = {}
    for group, flag in (("previous", False), ("extra", True)):
        result[group] = {}
        for m in run.MODES:
            if m == "ordinary" and flag:
                continue
            arm = {
                p: [
                    r
                    for r in rows
                    if r["choice"] == m
                    and r["policy"] == p
                    and (r["seed"] in fresh) == flag
                ]
                for p in run.FRONT
            }
            result[group][m] = {}
            for p, part in arm.items():
                comparisons = list(zip(arm["prior"], part, strict=True))
                for a, b in comparisons:
                    baseline = old[m, b["seed"]]
                    require(
                        baseline["prefix"] == a["prefix"] and not b["interruptions"],
                        "changed control or gap",
                    )
                    require(a["seed"] == b["seed"], "unpaired starts")

                def won(x):
                    return x["credit"]["withdrawal"] is True

                result[group][m][p] = dict(
                    **stats(part),
                    attempted=sum(r["headCount"] > 0 for r in part),
                    added=sum(not won(x) and won(y) for x, y in comparisons),
                    lost=sum(won(x) and not won(y) for x, y in comparisons),
                    deathAdded=sum(
                        not x["dead"] and bool(y["dead"]) for x, y in comparisons
                    ),
                    deathAvoided=sum(
                        bool(x["dead"]) and not y["dead"] for x, y in comparisons
                    ),
                )
    return result


def differences(left, right):
    require(set(left) == set(right) and left, "not a pair")
    clear = lambda r: bool(r["credit"]["withdrawal"])
    rows = [(left[k], right[k]) for k in left]
    return dict(
        **stats(list(right.values())),
        changed=sum(a["prefix"] != b["prefix"] for a, b in rows),
        added=sum(not clear(a) and clear(b) for a, b in rows),
        lost=sum(clear(a) and not clear(b) for a, b in rows),
        firstDeath=sum(not a["dead"] and bool(b["dead"]) for a, b in rows),
        avoidedDeath=sum(bool(a["dead"]) and not b["dead"] for a, b in rows),
    )


def followup(table, records, ends):
    old, _, extra = run.source()
    original = {(r["choice"], r["seed"]) for r in old}
    new = {(m, s) for m in run.MODES for s in follow.VALIDATION}
    require(not new & original and len(new) == 384, "wrong new cohort")
    idx = {(r["policy"], r["choice"], r["seed"]): r for r in records}
    require(
        set(idx)
        == {("nearby", *t) for t in original}
        | {(p, *t) for t in new for p in follow.POLICIES}
        and len(idx) == len(records),
        "unpaired additional cases",
    )
    require(
        all(not r["interruptions"] and r["plan"] == "stand" for r in records), "new gap"
    )
    current = [q for q in records if q["policy"] == "nearby"]
    expected = {
        (x["choice"], x["seed"])
        for x in current
        if x["first"] == "await-recovery"
        and x["credit"]["halfUnits"][0] != x["credit"]["halfUnits"][1]
    }
    samples = {(r["choice"], r["seed"], r["plan"]): r for r in ends}
    branches = ["wake", "low", "ten", "repeat", "noDeal"]
    require(
        len(samples) == len(ends)
        and set(samples) == {(*x, k) for x in expected for k in branches},
        "missing intervention",
    )
    for r in ends:
        a = idx["nearby", r["choice"], r["seed"]]
        require(
            r["policy"] == "nearby" and a["prefix"] == r["prefix"], "transplanted state"
        )
        check_scene(r)
    groups = {
        "previous": {k for k in original if k[1] not in extra},
        "extra": {k for k in original if k[1] in extra},
        "confirmation": new,
        "confirmationA": {k for k in new if k[1] in follow.VALIDATION[:64]},
        "confirmationB": {k for k in new if k[1] in follow.VALIDATION[64:]},
    }
    all_rows = table + records
    tests = {}
    for group, keys in groups.items():
        measurements = {}
        for m in run.MODES:
            sub = {k for k in keys if k[0] == m}
            if not sub:
                continue
            arms = {
                p: {
                    (v["choice"], v["seed"]): v
                    for v in all_rows
                    if v["policy"] == p and (v["choice"], v["seed"]) in sub
                }
                for p in follow.POLICIES
            }
            measures = {
                p: differences(arms["prior"], current) for p, current in arms.items()
            }
            measures["versusMedic"] = differences(arms["medic"], arms["nearby"])
            for branch in branches:
                # No alternate routes copied across changed prefixes. This
                # measures extraction at the gate, before another approach.
                whole = {
                    k: samples.get((*k, branch), x) for k, x in arms["nearby"].items()
                }
                measures["nearby/" + branch] = differences(arms["nearby"], whole)
            measurements[m] = measures
        tests[group] = measurements
    return tests


def patrons(controls, records):
    base = {
        (r["choice"], r["seed"]): r
        for r in controls
        if r["policy"] == "observe" and r["plan"] == "ten"
    }
    by = {(v["plan"], v["choice"], v["seed"]): v for v in records}
    require(
        len(records) == len(by)
        and set(by) == {(k, *p) for k in patron.KINDS for p in base},
        "different contacts",
    )
    results = {}
    for k in patron.KINDS:
        picked = {p: by[k, *p] for p in base}
        for p, r in picked.items():
            require(
                base[p]["prefix"] == r["prefix"] and base[p]["initial"] == r["initial"],
                "assignment changed",
            )
            check_scene(r)
        results[k] = dict(
            **differences(base, picked),
            support=sum("relation" in (v["after"] or {}) for v in picked.values()),
            transferred=sum(
                (v["after"] or {}).get("relation", {}).get("amount", 0)
                for v in picked.values()
            ),
        )
    return results


def summarize(index, full):
    tables = full["openings"]
    scenes = full["scenes"]
    active = full["outcomes"]
    extra = full["additional"]
    friends = full["network"]
    require(
        index["base"]["source"] == digest(run.source()[0])
        and index["base"]["table"] == digest(tables)
        and index["base"]["scene"] == digest(scenes)
        and index["more"]["observations"] == digest(extra)
        and index["more"]["endings"] == digest(active)
        and index["network"] == digest(friends),
        "changed trial",
    )
    run.engine.check_sources()
    return {
        "rankEligible": False,
        "code": {n: sha((HERE / n).read_bytes()) for n in FILES},
        "data": {k: digest(v) for k, v in full.items()},
        "patients": study(scenes),
        "front": actions(tables),
        "alternatives": followup(tables, extra, active),
        "relations": patrons(scenes, friends),
    }


def generate(work):
    require(not work.is_relative_to(ROOT), "new external directory")
    root = work / "publication"
    root.mkdir()
    e = work / "additional"
    full = {
        "openings": run.read(work / "opening.jsonl"),
        "scenes": run.read(work / "scene.jsonl"),
        "additional": run.read(e / "actions.jsonl"),
        "outcomes": run.read(e / "consequences.jsonl"),
        "network": run.read(work / "network/network.jsonl"),
    }
    index = {
        "base": json.loads((work / "run.json").read_bytes()),
        "more": json.loads((e / "additional.json").read_bytes()),
        "network": digest(full["network"]),
    }
    for folder, names in (
        (work / "episodes", index["base"]["versions"]),
        (e, index["more"]["packages"]),
    ):
        for name in set(names.values()):
            verify_bundle(folder / name, name)
    info = summarize(index, full)
    write(root / "inputs.json", encode(index))
    write(
        root / "summary.json",
        (
            json.dumps(info, sort_keys=True, indent=2, ensure_ascii=False) + "\n"
        ).encode(),
    )
    for k, v in full.items():
        write(root / (k + ".jsonl"), run.batch.lines(v))
    return info


def verify(root=run.PUBLIC):
    index = json.loads((root / "inputs.json").read_bytes())
    data = {
        k: run.read(root / (k + ".jsonl"))
        for k in ("openings", "scenes", "additional", "outcomes", "network")
    }
    result = summarize(index, data)
    require(
        result == json.loads((root / "summary.json").read_bytes()),
        "stale rescue report",
    )
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", type=Path)
    args = p.parse_args()
    info = generate(args.work.resolve()) if args.work else verify()
    print(info["relations"]["camp"])
