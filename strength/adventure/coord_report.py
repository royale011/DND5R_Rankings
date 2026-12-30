"""Verified workshop pressure, message and survival contrasts. No rating exports."""

import argparse
import gzip
import json
from collections import Counter
from fractions import Fraction as F
from pathlib import Path

from . import burden_report, life_trial, signs_report
from . import coord_audit as review
from . import coord_isolate as isolate
from . import coord_trials as trial
from .decision_trials import table
from .field_profiles import require
from .live_pilot import ROOT, sha, write
from .validation import digest, encode

HERE = Path(__file__).parent
PUBLIC = signs_report.PUBLIC.parent / "coord-20261217"
CASES = ("direct", "clock", "posted", "link", "patient", "signal", "pressure")
FIELDS = (
    "pillar",
    "through",
    "contained",
    "dead",
    "ownDeaths",
    "peerDeaths",
    "unresolved",
    "wizard9",
    "intervention",
    "contact",
    "countered",
    "privateReply",
    "signalled",
    "waits",
    "warlockEarly",
    "nextCounter",
    "remainingNinth",
)
LABELS = ("task", "self", "allies", "survival", "together")
BOUNDS = burden_report.header(LABELS)


def programs():
    return {
        f.name: sha(f.read_bytes())
        for f in HERE.glob("coord_*")
        if f.suffix in (".py", ".inc", ".mjs")
    }


def meta(root):
    def load(k):
        return json.loads((root / k).read_bytes())

    return [
        load("replays/design.json"),
        load("replays/complete.json"),
        load("mute/complete.json"),
    ]


def load_batch(root, folder, name):
    with (root / folder / (name + ".jsonl")).open("rb") as f:
        return list(map(json.loads, f))


def files(root, who):
    if who == "supplement":
        return [
            load_batch(root, "mute", f"{key}-{r}-{s}")
            for key in trial.RINGS
            for r, s in isolate.CONDITIONS
        ]
    return [
        load_batch(root, "replays", "-".join(key))
        for key in trial.schedule()
        if key[0] == who
    ]


def compact(b, x):
    code, flags, points, _ = x
    require(
        all(v[0] == v[1] for v in points[:4]), "incomplete endpoint must retain bounds"
    )
    receipts = [r for r in b["reports"] if r["via"] == "Sending"]
    denied = sum(not r["done"] for r in receipts)
    packet = next((r["answer"] for r in receipts), "unused")
    amounts = (
        *map(int, flags),
        code.count("D"),
        int(code[1] == "D"),
        code.count("D") - int(code[1] == "D"),
        sum(k in "SU" for k in code),
        int(bool(b["linkCost"])),
        len(receipts),
        len(receipts) - denied,
        denied,
        sum(r["recipients"] == ["cleric"] for r in receipts),
        sum("warlock" in r["recipients"] for r in receipts),
        sum(r["next"] == "cover" for r in b["windows"]),
        sum(
            o[0] == 0 and o[1] == "warlock" and o[3] == "dispel-pillar"
            for o in b["orders"]
        ),
        sum(
            t == 6 and actor == "wizard" and spell == "Dispel Magic"
            for _, spell, _, actor, t in b["reactions"]
        ),
        b["end"][0][7][8],
    )
    return {
        "state": code,
        "mask": "".join("Y" if f else "-" for f in flags),
        "points": points[:5],
        "fields": amounts,
        "receipt": packet,
        "action": digest(
            [
                b["end"],
                b["withdrawal"],
                b["freedom"],
                b["orders"],
                b["paid"],
                b["checks"],
                b["reactions"],
            ]
        ),
        "prefix": digest(
            [
                b["before"],
                b["begin"],
                b["orders"][
                    : next(
                        (
                            i + 1
                            for i, o in enumerate(b["orders"])
                            if o[3] == "ask-scout"
                        ),
                        len(b["orders"]),
                    )
                ],
                [
                    e
                    for e in b["effects"]
                    if e["round"] == 0
                    and e["type"] in ("enemy-turn", "shield-response")
                ],
            ]
        ),
    }


def inventory(design, finished, extra):
    require(
        finished["design"] == digest(design)
        and design["schedule"] == list(map(list, trial.schedule()))
        and design["panels"] == list(trial.STARTS)
        and design["n"] == 64
        and design["rankEligible"] is False
        and design["sources"] == trial.pins()
        and set(design["actors"]) == set(trial.trial.SEATS)
        and all(len(k) == 64 for k in [design["entry"], *design["actors"].values()]),
        "different experiment",
    )
    require(
        extra["rankEligible"] is False
        and extra["actors"]["counter"]
        == design["actors"]["Cleric"]
        != extra["actors"]["hold"]
        and len(extra["caller"]) == len(extra["actors"]["hold"]) == 64,
        "invalid supplementary run",
    )
    require(
        [tag for tag, _ in finished["batches"]]
        == ["-".join(k) for k in trial.schedule()]
        and [tag for tag, _ in extra["records"]]
        == [f"{k}-{r}-{s}" for k in trial.RINGS for r, s in isolate.CONDITIONS],
        "bad catalogue",
    )
    return dict(finished["batches"] + extra["records"])


def verified(who, groups, hashes, draws, checks):
    extra = who == "supplement"
    expected = (
        [(k, r, s) for k in trial.RINGS for r, s in isolate.CONDITIONS]
        if extra
        else [k for k in trial.schedule() if k[0] == who]
    )
    results = {}
    for key, rows in zip(expected, groups, strict=True):
        require(digest(rows) == hashes.pop("-".join(key)), "unmatched execution")
        requests = isolate.requests(*key) if extra else trial.query(*key, 64)
        require(
            [b["q"] for b in rows] == requests
            and all(b["rankEligible"] is False for b in rows),
            "unregistered run",
        )
        batch = {}
        for b in rows:
            result = review.audit(b, draws, checks)
            batch[b["q"]["seed"]] = compact(b, result)
        results[key] = batch
    return results


def summaries(data):
    base = ["class", "opening", "action", "information"]
    totals = [[*base, "n", *FIELDS, *BOUNDS]]
    pairs = [
        [
            *base,
            "panel",
            "seed",
            "goals",
            "refGoals",
            "task",
            "team",
            "replacement",
            "own",
            "others",
            "life",
        ]
    ]
    net = [[*base, "n", "goalsDiffer", "moreDeaths", "fewerDeaths", *BOUNDS]]

    def change(x, y):
        return life_trial.difference(x["points"], y["points"])

    for key in trial.schedule():
        who, ring, plan, mark = key
        rows = data[key]
        amounts = list(
            map(sum, zip(*(s["fields"] for s in rows.values()), strict=True))
        )
        totals.append(
            [
                *key,
                len(rows),
                *amounts,
                *burden_report.avg([v["points"] for v in rows.values()]),
            ]
        )
        if who == "Ref":
            continue
        opposite = data["Ref", ring, plan, mark]
        require(rows.keys() == opposite.keys(), "missing peer start")
        changes = []
        different = more = fewer = 0
        for seed, a in rows.items():
            b = opposite[seed]
            diff = change(a, b)
            changes.append(diff)
            different += a["mask"] != b["mask"]
            more += a["fields"][3] > b["fields"][3]
            fewer += a["fields"][3] < b["fields"][3]
            block = next(
                i + 1
                for i, start in enumerate(trial.STARTS)
                if start <= seed < start + 64
            )
            pairs.append(
                [
                    *key,
                    block,
                    seed,
                    a["mask"],
                    b["mask"],
                    str(diff[0][0]),
                    a["state"],
                    b["state"],
                    *[str(v[0]) for v in diff[1:4]],
                ]
            )
        net.append(
            [*key, len(rows), different, more, fewer, *burden_report.avg(changes)]
        )
    return {
        "teams.csv": table(totals),
        "pairs.csv": table(pairs),
        "net.csv": table(net),
    }


def effects(data):
    table1 = [
        [
            "class",
            "opening",
            "from",
            "to",
            "n",
            "differentGoals",
            "gained",
            "lost",
            "differentLives",
            "deathsChange",
            "meanChange",
            "sameExactAction",
        ]
    ]

    def measure(who, ring, start, end, left, right):
        require(left.keys() == right.keys(), "unequal starts")
        stats = Counter()
        for seed, x in left.items():
            y = right[seed]
            stats["changed"] += x["mask"] != y["mask"]
            stats["lives"] += x["state"] != y["state"]
            stats["death"] += y["fields"][3] - x["fields"][3]
            delta = y["points"][0][0] - x["points"][0][0]
            stats["gained"] += delta > 0
            stats["lost"] += delta < 0
            stats["net"] += delta
            stats["same"] += x["action"] == y["action"]
        table1.append(
            [
                who,
                ring,
                start,
                end,
                len(left),
                *[stats[c] for c in ("changed", "gained", "lost", "lives", "death")],
                float(F(stats["net"], len(left))),
                stats["same"],
            ]
        )

    for who in trial.trial.SEATS:
        for ring in trial.RINGS:
            for a, b in [
                ("direct", "clock"),
                ("clock", "posted"),
                ("posted", "link"),
                ("clock", "patient"),
                ("clock", "signal"),
                ("clock", "pressure"),
            ]:
                left = data[who, ring, a, "51b"]
                right = data[who, ring, b, "51b"]
                if who != "Cleric" and b == "signal":
                    require(
                        all(left[k]["action"] == right[k]["action"] for k in left),
                        "intervention granted to another class",
                    )
                measure(who, ring, a, b, left, right)
    table2 = [
        [
            "opening",
            "enemy",
            "relay",
            "n",
            "replies",
            "countered",
            "rushedDispel",
            "nextCounter",
            "pillar",
            "through",
            "contained",
            "mean",
            "deaths",
        ]
    ]
    for ring in trial.RINGS:
        arms = {
            ("counter", "share"): data["Cleric", ring, "signal", "51b"],
            **{(r, s): data[ring, r, s] for r, s in isolate.CONDITIONS},
        }
        for (r, s), rows in arms.items():
            counts = Counter()
            for seed, out in rows.items():
                require(
                    out["prefix"] == arms["counter", "share"][seed]["prefix"],
                    "different lead-in",
                )
                counts.update(dict(zip(FIELDS, out["fields"], strict=True)))
            table2.append(
                [
                    ring,
                    r,
                    s,
                    len(rows),
                    *[
                        counts[k]
                        for k in (
                            "contact",
                            "countered",
                            "warlockEarly",
                            "nextCounter",
                            "pillar",
                            "through",
                            "contained",
                        )
                    ],
                    burden_report.avg([out["points"] for out in rows.values()])[0],
                    counts["dead"],
                ]
            )
        for k, v in [("counter", "hold"), ("quiet", "share")]:
            for a in ("quiet", "share") if k == "counter" else ("counter", "hold"):
                x, y = ((k, a), (v, a)) if k == "counter" else ((a, k), (a, v))
                measure("Cleric", ring, "/".join(x), "/".join(y), arms[x], arms[y])
    return {"contrast.csv": table(table1), "relay.csv": table(table2)}


def run(out=PUBLIC, root=None):
    create = root is not None
    if create:
        require(
            not root.resolve().is_relative_to(ROOT)
            and not out.exists()
            and not out.resolve().is_relative_to(ROOT),
            "new external folder required",
        )
        out.mkdir(parents=True)
    else:
        index = json.loads((out / "summary.json").read_bytes())
        require(
            index["programs"] == programs() and index["rankEligible"] is False,
            "changed code",
        )
    hashes = {}

    def emit(name, payload):
        if create:
            write(out / name, payload)
        else:
            require((out / name).read_bytes() == payload, "changed " + name)
        hashes[name] = sha(payload)

    if create:
        bundle = meta(root)
    else:
        bundle = json.loads((out / "manifest.json").read_bytes())
    emit("manifest.json", encode(bundle))
    refs = inventory(*bundle)
    draws = {}
    checks = Counter()
    data = {}
    for who in (*trial.trial.SEATS, "supplement"):
        name = who + ".json.gz"
        if create:
            batches = files(root, who)
            emit(name, burden_report.compact(batches))
        else:
            raw = (out / name).read_bytes()
            hashes[name] = sha(raw)
            require(hashes[name] == index["files"][name], "wrong archive")
            batches = json.loads(gzip.decompress(raw))
        data.update(verified(who, batches, refs, draws, checks))
        print(who, len(batches), flush=True)
        del batches
    require(not refs, "incomplete manifest")
    for name, raw in {**summaries(data), **effects(data)}.items():
        emit(name, raw)
    report = {
        "rankEligible": False,
        "formalScore": None,
        "programs": programs(),
        "files": hashes,
        "episodes": sum(map(len, data.values())),
        "starts": 128,
        "draws": dict(checks),
    }
    if create:
        write(out / "summary.json", encode(report))
    else:
        require(
            report == index
            and {p.name for p in out.iterdir()} == {"summary.json", *hashes},
            "changed summary",
        )
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, default=PUBLIC)
    p.add_argument("--root", type=Path)
    a = p.parse_args()
    print(run(a.out.resolve(), a.root.resolve() if a.root else None)["episodes"])
