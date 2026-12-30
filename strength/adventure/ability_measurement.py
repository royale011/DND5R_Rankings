"""Keep repeated measurements subordinate to the independent opening, per procedure and grid."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from pathlib import Path

from strength.adventure import action_arrival_report as past
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode

if __package__:
    from . import ability_confirmation as trial
else:
    import ability_confirmation as trial

PUBLIC = ROOT / "docs/work-notes/ability-confirmation-20261226"
TAPE = "visits.jsonl.xz"
STEPS = trial.intervention_trials.STEPS
day = trial.post.day


def observations(identity, slot, base, charge, reruns):
    verified = day.assess(*base[:2], slot)
    if not verified["arrived"]:
        require(
            not reruns and not charge and not verified["finish"], "unauthorized arrival"
        )
        return [verified] * trial.N
    require(
        len(reruns) == trial.N and reruns[0][1:] == [base, charge], "changed control"
    )
    rows = []
    for before, value, paid in reruns:
        require(
            before == reruns[0][0]
            and len(before) == 64
            and value[0] == base[0]
            and paid[:5] == charge[:5]
            and bool(paid) == bool(charge),
            "different origin",
        )
        row = day.assess(*value[:2], slot)
        require(row["arrived"] and row["first"] == verified["first"], "changed task")
        day.contact(value, row, "respond")
        if paid:
            past.recover(identity, paid)
        rows.append(row)
    return rows


def compute(folder):
    combined = defaultdict(Counter)
    changed = []
    removal = defaultdict(Counter)
    with (
        lzma.open(folder / TAPE) as tape,
        lzma.open(past.PUBLIC / past.TAPE) as prev,
        lzma.open(past.prior.PUBLIC / past.prior.TAPE) as proof,
    ):
        next(proof)
        for j, (seed, layout, _others) in enumerate(trial.post.pilot.draws()):
            key, slot, items = json.loads(next(prev))
            tag, who, history = json.loads(next(tape))
            given, hero, _old, ref, *_ = json.loads(next(proof))
            require(
                key == seed == tag == given and slot == who == hero == layout.index(0),
                "different seed",
            )
            active = {(i, k, g): r for i, k, g, r in history}
            require(len(history) == len(active), "duplicate replay")
            for (ix, h, modes), (i, identity, version, _earlier) in zip(
                items, ref, strict=True
            ):
                require(ix == i and h == version, "different hand")
                primary = {}
                for k, rows in enumerate(modes):
                    for g, base, charge in rows:
                        trials = observations(
                            identity, slot, base, charge, active.pop((ix, k, g), [])
                        )
                        if k == 0:
                            primary[g] = trials
                            continue
                        old = primary[g]
                        rescue = trials[0]["first"] - old[0]["first"]
                        hand = [
                            x["finish"] - y["finish"]
                            for x, y in zip(trials, old, strict=True)
                        ]
                        if any(hand):
                            changed.append(
                                {
                                    "grid": g,
                                    "identity": identity,
                                    "seed": seed,
                                    "rescue": rescue,
                                    **{
                                        "n" + str(n): value
                                        for n, value in enumerate(hand)
                                    },
                                    "rankEligible": False,
                                }
                            )
                        for n in STEPS:
                            net = sum(hand[:n])
                            value = rescue * n + 9 * net
                            for b in ("all", "ab"[j // 286]):
                                keyset = (identity, g, b, n)
                                result = combined[keyset]
                                result.update(
                                    n=1,
                                    road=rescue,
                                    hand=net,
                                    change12=value,
                                    plus=sum(v > 0 for v in hand[:n]),
                                    minus=sum(v < 0 for v in hand[:n]),
                                    ordinary=sum(x["finish"] for x in old[:n]),
                                    enabled=sum(x["finish"] for x in trials[:n]),
                                    lived=sum(
                                        x["saved"] - y["saved"]
                                        for x, y in zip(
                                            trials[:n], old[:n], strict=True
                                        )
                                    ),
                                    trials=n
                                    * (trials[0]["arrived"] + old[0]["arrived"]),
                                )
                                removal[keyset][value] += 1
            require(not active, "unknown extra visits")
        require(
            not tape.read(1) and not prev.read(1) and not proof.read(1),
            "unmatched rows",
        )
    rows = []
    baseline = {
        (v["identity"], v["grid"], v["batch"]): v
        for v in data(past.PUBLIC / "groups.csv")
        if v["arm"] == "enabled"
    }
    for key, v in sorted(combined.items()):
        who, g, b, n = key
        previous = baseline[who, g, b]
        require(
            v["n"] == int(previous["n"]) == sum(removal[key].values())
            and v["change12"] == v["road"] * n + 9 * v["hand"]
            and v["hand"] == v["plus"] - v["minus"] == v["enabled"] - v["ordinary"]
            and (
                n > 1
                or (
                    int(previous["delta12"]) == v["change12"]
                    and int(previous["finish"]) == v["enabled"]
                )
            ),
            "wrong sum",
        )

        def sign(x):
            return (x > 0) - (x < 0)

        sensitive = sum(
            c
            for u, c in removal[key].items()
            if sign(v["change12"]) != sign(v["change12"] - u)
        )
        rows.append(
            dict(
                identity=who,
                grid=g,
                batch=b,
                repeat=n,
                **v,
                scale=12 * n * v["n"],
                oneOpening=sensitive,
                reversed=int(v["road"] * v["change12"] < 0),
                opposedSurvival=int(v["lived"] * v["change12"] < 0),
                rankEligible=False,
            )
        )
    require(len(rows) == 264, "incomplete set")
    return {"estimates": rows, "choices": changed}


def stamp(folder):
    return {
        "versions": trial.stamp(),
        "raw": sha((folder / TAPE).read_bytes()),
        "validator": sha(Path(__file__).read_bytes()),
        "earlier": sha((past.PUBLIC / "evidence.json").read_bytes()),
        "rankEligible": False,
    }


def publish(src, out):
    require(
        not out.exists()
        and not out.resolve().is_relative_to(ROOT.resolve())
        and (src / "inputs.txt").read_bytes() == encode(trial.stamp()),
        "unapproved input",
    )
    out.mkdir()
    with lzma.open(out / TAPE, "wb", preset=4) as f:
        for j in range(572):
            f.write((src / f"{j}.json").read_bytes() + b"\n")
    items = compute(out)
    (out / "evidence.json").write_bytes(
        encode(stamp(out) | {"tables": [save(out, k, v) for k, v in items.items()]})
        + b"\n"
    )


def verify(folder=PUBLIC):
    header = json.loads((folder / "evidence.json").read_bytes())
    entries = header.pop("tables")
    require(encode(header) == encode(stamp(folder)), "program mismatch")
    for (k, values), (name, n, h) in zip(compute(folder).items(), entries, strict=True):
        require(
            k + ".csv" == name
            and len(values) == n
            and sha((folder / name).read_bytes()) == h
            and data(folder / name)
            == [{s: str(v) for s, v in row.items()} for row in values],
            "changed sample",
        )
    return sum(t[1] for t in entries)


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 2:
        publish(*args)
    else:
        print(verify(*args))
