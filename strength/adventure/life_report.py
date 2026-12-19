"""Reproduce the non-ranking comparison from sealed, ordered episode records."""

import argparse
import gzip
import json
from collections import Counter, defaultdict
from pathlib import Path

from . import life_after as continued
from . import life_order as schedule
from . import life_review as review
from . import life_room as room
from . import life_trial as trial
from .decision_trials import table
from .field_profiles import require
from .live_pilot import ROOT, sha, write
from .validation import digest, encode

HERE = Path(__file__).parent
BATCHES = ("first", "blade")
RERUN = ("retry", "walk", "surge", *continued.LOADS)
ID = ("study", "order", "layout", "target", "class")
COUNT = (
    "pillar",
    "through",
    "stoppedMage",
    "exitedThenDied",
    "ownDeath",
    "otherDeaths",
    "allLive",
    "selfUnknown",
    "otherUnknown",
    "lift",
    "restored",
    "lay",
    "auraChanged",
    "otherAuraChanged",
    "wind",
    "resist",
    "surgeAid",
    "broken",
    "slotUses",
)


def program():
    files = (
        "life_trial.py",
        "life_after.py",
        "life_close.py",
        "life_order.py",
        "life_report.py",
        "life_review.py",
        "life_room.py",
        "life_finish.js.inc",
        "life_surge.js.inc",
        "life_guard.mjs",
        "life_blade.mjs",
    )
    return {k: sha((HERE / k).read_bytes()) for k in files}


def compress(data):
    return gzip.compress(data, compresslevel=6, mtime=0)


def pack(root, confirm=False):
    groups = {}
    for kind in ("first",) if confirm else BATCHES:
        folder = root / kind
        meta = json.loads((folder / "life.json").read_bytes())
        groups[kind] = [
            meta,
            [
                list(
                    map(
                        json.loads,
                        (folder / (order + "-" + who + ".jsonl"))
                        .read_bytes()
                        .splitlines(),
                    )
                )
                for order, who, *_ in meta["batches"]
            ],
        ]
    for name in RERUN:
        folder = root / (
            ("route-" if name.startswith(("grip-", "rush-")) else "after-") + name
        )
        groups[name] = [
            json.loads((folder / "proof.json").read_bytes()),
            list(map(json.loads, (folder / "rescues.jsonl").read_bytes().splitlines())),
        ]
    return groups


def key(q):
    return q["plan"], q["layout"], q["focus"], q["who"], q["seed"]


def indexed(groups, confirm=False):
    require(
        groups.keys() == set((("first",) if confirm else BATCHES) + RERUN),
        "missing comparison",
    )
    out = {}
    for kind in ("first",) if confirm else BATCHES:
        meta, batches = groups[kind]
        expected = [
            (plan, who)
            for plan in (("care", "mass") if kind == "first" else ("care",))
            for who in room.NAMES
        ]
        if confirm:
            expected = [("mass", c) for c in room.NAMES]
        require(
            meta["rankEligible"] is meta["pilot"] is False
            and [(k, c) for k, c, *_ in meta["batches"]] == expected,
            "selection changed",
        )
        grid = {}
        for (plan, who, seal, request, receipt), rows in zip(
            meta["batches"], batches, strict=True
        ):
            inputs = room.confirmation(who) if confirm else room.requests(who, plan, 64)
            if kind == "blade":
                inputs = [x for x in inputs if x["layout"] == "near"]
            require(
                inputs == [r["q"] for r in rows]
                and digest(inputs) == request
                and digest(rows) == receipt
                and len(seal) == 64,
                "missing or mismatched replay",
            )
            for b in rows:
                k = key(b["q"])
                require(k not in grid, "duplicate roll")
                grid[k] = b
        out[kind] = grid
    # The only interventions are enabled at a real lift or after actual
    # arrival with a patient. All unaffected pairs remain in the denominator.
    old = out["first"]
    which = {
        k for k, b in old.items() if any(e["type"] == "aid-lift" for e in b["effects"])
    }
    for name in RERUN:
        meta, rows = groups[name]
        require(
            meta["rankEligible"] is False
            and meta["mode"] == name
            and digest(rows) == meta["rows"]
            and len(rows) == len(which)
            and {key(b["q"]) for b in rows} == which,
            "changed carry coverage",
        )
        grid = out[name] = {}
        for b in rows:
            k = key(b["q"])
            prior = old[k]
            require(
                prior["q"] == b["q"] and prior["begin"] == b["begin"], "different start"
            )
            ix = next(i for i, x in enumerate(prior["orders"]) if x[3] == "aid-lift")
            require(prior["orders"][:ix] == b["orders"][:ix], "different approach")
            require(
                not any(e["type"] == "aid-lift" for e in b["effects"])
                or any(e["type"] == "patient-at-release" for e in b["effects"]),
                "missing patient",
            )
            for e in b["effects"]:
                if e["type"] == "aid-lift" and name in continued.LOADS:
                    weight = 145 + (
                        continued.armor(b["q"]["who"], name)
                        if e["id"] == "cleric"
                        else 0
                    )
                    require(
                        e["target"] == "wizard" and e["weight"] == weight,
                        "unbalanced load",
                    )
            grid[k] = b
    return out


def counts(row, state, flags):
    used = Counter()
    for e in row["effects"]:
        used[e["type"]] += 1
        if e.get("changed") and e["type"] in ("aura", "death-aura"):
            used["auraChanged"] += 1
            used["otherAuraChanged"] += e["id"] != "cleric"
        if e["type"] == "blade" and not e["left"]:
            used["broken"] += 1
    peers = state[0] + state[2:]
    return [
        *map(int, flags),
        int(flags[1] and "D" in state),
        int(state[1] == "D"),
        peers.count("D"),
        int(set(state) <= set("AH")),
        int(state[1] in "SU"),
        sum(c in "SU" for c in peers),
        used["aid-lift"],
        used["aid-heal"],
        used["lay"],
        used["auraChanged"],
        used["otherAuraChanged"],
        used["wind"],
        used["resist"],
        used["surge-help"],
        used["broken"],
        sum(1 for x in row["paid"] if x[1] in review.NAMES and x[3]),
    ]


def witnesses(b, rolls):
    for (t, enemy, target, i), (face, damage) in rolls.items():
        for cause, values in [("attack", face), ("damage", damage)]:
            for j, v in enumerate(values):
                yield (t, enemy, "sword", target, i, cause, j), v
    for x in b["checks"]:
        yield (x["at"] // 6, x["actor"], "dispel", x["target"]), x["face"]
    for e in b["effects"]:
        kind = e["type"]
        if kind in ("aid-check", "surge-help"):
            yield (e["round"], e["id"], kind, e["target"]), e["die"]
        if kind in ("death-aura", "death-roll"):
            yield (e["round"], e["id"], "death"), e["face"]
        if kind == "blade":
            yield (e["round"], e["id"], kind, e["pass"], e["i"]), e["natural"]
        if kind == "wind":
            require(0 < e["healed"] <= 27, "bad wind")


def results(source, confirm=False):
    grid = indexed(source, confirm)
    cache = {}
    events = {}
    counts_seen = Counter()
    for kind, records in grid.items():
        for k, b in records.items():
            state, flags, out, rolls = review.measure(b)
            for tag, v in witnesses(b, rolls):
                key0 = (b["q"]["seed"], tag)
                if key0 in events:
                    require(events[key0] == v, "same action changed roll " + str(key0))
                    counts_seen[tag[2]] += 1
                events[key0] = v
            cache[kind, k] = (state, flags, out, counts(b, state, flags))
    totals = [[*ID, "arm", "n", *COUNT, *trial.labels()]]
    pairs = [
        [
            *ID,
            "seed",
            "subject",
            "ref",
            "goals",
            "refGoals",
            "taskDelta",
            "ownDelta",
            "peerDelta",
            "teamDelta",
            "residualLow",
            "residualHigh",
        ]
    ]
    summary = [
        [
            *ID,
            "n",
            "sameGoals",
            "sameGoalsDifferentLives",
            "netMoreLives",
            "netFewerLives",
            "residualLow",
            "residualHigh",
            *trial.labels(),
        ]
    ]

    def get(kind, k):
        use = kind if k in grid[kind] else "first"
        return grid[use][k], cache[use, k]

    for kind in grid:
        records = grid[kind] if kind == "blade" else grid["first"]
        absolute = defaultdict(list)
        deltas = defaultdict(list)
        for k in records:
            _plan, layout, focus, who, seed = k
            if kind in RERUN and (layout, focus) != ("near", "first"):
                continue
            b, (s, v, out, c) = get(kind, k)
            group = (kind, *k[:4])
            absolute[group].append((out, c))
            if who == "Ref":
                continue
            ref, (rs, rv, rout, _rc) = get(kind, (*k[:3], "Ref", seed))
            for component in ("team", "prepared"):
                left, right = b["begin"][component], ref["begin"][component]
                require(left[:1] + left[2:] == right[:1] + right[2:], "different peers")
            d = trial.difference(out, rout)
            require(
                d[3] == tuple((a + 3 * p) / 4 for a, p in zip(d[1], d[2], strict=True)),
                "incorrect attribution",
            )
            # Decomposition for diagnosis only. One life is 25 points. Do
            # not feed this residual, or a post-selected subset, into scoring.
            residual = tuple(x - 25 * (int(v[1]) - int(rv[1])) for x in d[3])
            deltas[group].append((d, residual, v == rv))
            sig = lambda flags: "".join("Y" if x else "-" for x in flags)
            value = lambda x: round(float(x[0]), 6) if x[0] == x[1] else ""
            pairs.append(
                [
                    *group,
                    seed,
                    s,
                    rs,
                    sig(v),
                    sig(rv),
                    *(value(x) for x in d[:4]),
                    *trial.show([residual]),
                ]
            )
        for group, arr in sorted(absolute.items()):
            require(len(arr) == (512 if confirm else 128), "incomplete arm")
            outcomes, nums = zip(*arr, strict=True)
            totals.append(
                [
                    *group,
                    "reference" if group[-1] == "Ref" else "candidate",
                    len(arr),
                    *map(sum, zip(*nums, strict=True)),
                    *trial.show(trial.mean(outcomes)),
                ]
            )
        for group, arr in sorted(deltas.items()):
            require(len(arr) == (512 if confirm else 128), "incomplete pairs")
            stats, extra, agreed = zip(*arr, strict=True)
            summary.append(
                [
                    *group,
                    len(arr),
                    sum(agreed),
                    sum(
                        g and d[3][0] * d[3][1] > 0
                        for g, d in zip(agreed, stats, strict=True)
                    ),
                    sum(d[3][0] > 0 for d in stats),
                    sum(d[3][1] < 0 for d in stats),
                    *trial.show(trial.mean([(v,) for v in extra])),
                    *trial.show(trial.mean(stats)),
                ]
            )
    return {
        "arms.csv": table(totals),
        "net.csv": table(summary),
        "pairs.csv": table(pairs),
    }, dict(counts_seen)


def timing(fresh, diagnostic):
    """Same room before and after an agreed opening. Keep the fictitious suppression out of real decisions."""
    meta, rows = diagnostic
    require(
        meta["rankEligible"] is False
        and tuple((s[0], s[1]) for s in meta["batches"]) == schedule.ARMS,
        "unpaired timing",
    )
    arms = {
        (time, effect): batch
        for (time, effect, *_), batch in zip(meta["batches"], rows, strict=True)
    }
    for label, data in zip(meta["batches"], rows, strict=True):
        require(digest(data) == label[-1], "bad timing evidence")
    for tag, data in zip(fresh["first"][0]["batches"], fresh["first"][1], strict=True):
        if tag[1] in ("Paladin", "Ref"):
            arms["first", "normal" if tag[1] == "Paladin" else "reference"] = data
    summary = [
        [
            "opening",
            "aura",
            "runs",
            "early",
            "pillar",
            "through",
            "stoppedMage",
            "ownDead",
            "rogueDead",
            "wizardDead",
            "task",
            "survival",
            "gainedRogue",
            "lostRogue",
            "netTask",
            "netSelf",
            "netPeers",
            "netSurvival",
            "net05",
            "net10",
            "net15",
        ]
    ]
    ledger = [
        [
            "opening",
            "aura",
            "seed",
            "disabledAt",
            "rescuer",
            "otherWizard",
            "rogue",
            "otherMage",
            "out",
            "freedom",
            "task",
            "survival",
        ]
    ]
    rollmap = {}
    matches = 0
    facts = {}
    for (time, effect), batch in arms.items():
        member = "Ref" if effect == "reference" else "Paladin"
        require(
            [b["q"] for b in batch] == room.confirmation(member), "different openings"
        )
        data = []
        for b in batch:
            st, flags, sc, rolls = review.measure(b)
            seed = b["q"]["seed"]
            require(
                b["orders"][0][:2] == [0, "wizard"]
                and b["orders"][0][3]
                == ("life-dodge" if time == "wait" else "dispel-pillar"),
                "different first choice",
            )
            if effect == "self":
                require(
                    not any(
                        e["type"] in ("aura", "death-aura") and e["id"] != "cleric"
                        for e in b["effects"]
                    ),
                    "outside aura still active",
                )
            for key0, v in witnesses(b, rolls):
                k = (seed, key0)
                matches += int(k in rollmap)
                require(rollmap.setdefault(k, v) == v, "timing changed paired rolls")
            at = b["withdrawal"]["workshopDisabledAt"]
            require(all(a == z for a, z in sc), "unresolved timing cohort")
            data.append((st, flags, sc, at == 0))
            ledger.append(
                [
                    time,
                    effect,
                    seed,
                    at,
                    st[1],
                    st[0],
                    st[3],
                    st[2],
                    int(flags[1]),
                    int(not flags[2]),
                    *trial.show([sc[0], sc[3]])[::2],
                ]
            )
        facts[time, effect] = data
    for time in ("first", "wait"):
        ref = facts[time, "reference"]
        for effect in ("normal", "self", "reference"):
            data = facts[time, effect]
            st, flags, sc, early = zip(*data, strict=True)
            paired = [trial.difference(a, b[2]) for a, b in zip(sc, ref, strict=True)]
            delta = trial.mean(paired)
            gained = sum(
                a[3] != "D" and b[0][3] == "D" for a, b in zip(st, ref, strict=True)
            )
            lost = sum(
                a[3] == "D" and b[0][3] != "D" for a, b in zip(st, ref, strict=True)
            )
            mean = trial.mean(sc)
            summary.append(
                [
                    time,
                    effect,
                    len(st),
                    sum(early),
                    *map(sum, zip(*flags, strict=True)),
                    *(sum(s[j] == "D" for s in st) for j in (1, 3, 0)),
                    *trial.show([mean[0], mean[3]])[::2],
                    gained,
                    lost,
                    *trial.show([*delta[:4], *delta[5:]])[::2],
                ]
            )
    return {"timing.csv": table(summary), "timing-pairs.csv": table(ledger)}, matches


def read_timing(root):
    meta = json.loads((root / "order.json").read_bytes())
    return [
        meta,
        [
            list(
                map(
                    json.loads,
                    (root / (t + "-" + a + ".jsonl")).read_bytes().splitlines(),
                )
            )
            for t, a in schedule.ARMS
        ],
    ]


def artifacts(source):
    files, checked = results(source["initial"])
    fresh, repeated = results(source["fresh"], True)
    for k, b in fresh.items():
        files["fresh-" + k] = b
    files["screen.csv"] = trial.baseline()
    files["controls.csv"] = trial.cross()
    data, observations = timing(source["fresh"], source["timing"])
    files.update(data)
    return files, {"initial": checked, "fresh": repeated, "timing": observations}


def counts_by_group(source):
    counts = {
        cohort: {
            k: sum(map(len, v[1])) if k in BATCHES else len(v[1])
            for k, v in groups.items()
        }
        for cohort, groups in source.items()
        if cohort != "timing"
    }
    counts["timing"] = {"diagnostic": sum(map(len, source["timing"][1]))}
    return counts


def publish(root, fresh, order, folder):
    require(
        not folder.exists() and not folder.is_relative_to(ROOT), "fresh external output"
    )
    source = {
        "initial": pack(root),
        "fresh": pack(fresh, True),
        "timing": read_timing(order),
    }
    files, checked = artifacts(source)
    files["observations.json.gz"] = compress(encode(source))
    summary = {
        "source": trial.INPUT,
        "classes": trial.CLASSES,
        "level": 17,
        "shares": trial.SHARES,
        "trialDays": sorted(trial.TRIAL),
        "protected": sorted(trial.UNTOUCHED),
        "pairedChecks": checked,
        "rankEligible": False,
        "programs": program(),
        "counts": counts_by_group(source),
        "files": {k: sha(v) for k, v in files.items()},
    }
    for k, v in files.items():
        write(folder / k, v)
    write(folder / "summary.json", encode(summary))


def verify(folder=trial.PUBLIC):
    document = json.loads((folder / "summary.json").read_bytes())
    require(
        document["programs"] == program() and document["rankEligible"] is False,
        "changed trial code or status",
    )
    for k, h in document["files"].items():
        require(
            k
            in (
                "screen.csv",
                "controls.csv",
                "net.csv",
                "pairs.csv",
                "arms.csv",
                "observations.json.gz",
                "fresh-arms.csv",
                "fresh-pairs.csv",
                "fresh-net.csv",
                "timing.csv",
                "timing-pairs.csv",
            )
            and sha((folder / k).read_bytes()) == h,
            "modified output",
        )
    source = json.loads(gzip.decompress((folder / "observations.json.gz").read_bytes()))
    actual, checked = artifacts(source)
    require(
        set(document["files"]) == set(actual) | {"observations.json.gz"}
        and checked == document["pairedChecks"]
        and counts_by_group(source) == document["counts"]
        and document["shares"] == list(trial.SHARES)
        and document["trialDays"] == sorted(trial.TRIAL)
        and document["protected"] == sorted(trial.UNTOUCHED)
        and document["classes"] == list(trial.CLASSES)
        and document["source"] == list(trial.INPUT)
        and document["level"] == 17
        and all((folder / k).read_bytes() == v for k, v in actual.items()),
        "unreproducible table",
    )
    return document


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path)
    p.add_argument("--fresh", type=Path)
    p.add_argument("--out", type=Path)
    p.add_argument("--order", type=Path)
    args = p.parse_args()
    if args.root:
        require(
            args.out is not None and args.fresh is not None and args.order is not None,
            "specify fresh confirmation and output",
        )
        publish(
            args.root.resolve(),
            args.fresh.resolve(),
            args.order.resolve(),
            args.out.resolve(),
        )
    else:
        print(encode(verify(args.out or trial.PUBLIC)).decode())
