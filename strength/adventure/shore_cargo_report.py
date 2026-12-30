"""Change custody, not the caster, the passenger priority or the number of trips allowed."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from . import contest_report as store
from . import draw_cove_report as match
from . import grid_policy as grid
from . import shore_cargo as trial
from . import shore_check as audit
from . import shore_report as rescue
from .corridor_report import csv
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

PUBLIC = rescue.PUBLIC.parent / "shore-cargo-20261215"


def stream(mode, enabled):
    return f"{mode}-{int(enabled)}"


def read(path):
    stamp, runs = json.loads((path / "complete.json").read_bytes())
    require(
        stamp == digest(trial.label())
        and json.loads((path / "plan.json").read_bytes()) == trial.label(),
        "changed strategy",
    )
    versions = []
    data = {}
    for (m, _, native, enable, jobs), (mode, arm, uid, pins) in zip(
        trial.requests(), runs, strict=True
    ):
        require((mode, arm) == (m, enable), "wrong role")
        for k in (native, uid):
            verify_bundle(path / k, k)
        rows = []
        for i, pin in zip(range(0, len(jobs), 64), pins, strict=True):
            a, b, v = json.loads((path / f"{uid}-{i}.json").read_bytes())
            require(
                a == digest(jobs[i : i + 64])
                and pin == b == digest(v)
                and len(v) == 64,
                "changed pairing",
            )
            rows.extend(v)
        data[stream(mode, arm)] = rows
        versions.append(
            [uid, json.loads((path / uid / "manifest.json").read_bytes()), digest(rows)]
        )
    return {"plan": trial.label(), "versions": versions}, data


def playback(mode, q, r):
    if not r["shore"]["trip"]:
        audit.intended(r)
        audit.original.inspect(mode, False, q, r, gesture=True, multiple=True)
        return
    audit.permit(mode, r)
    who = audit.follow(r)
    audit.original.opening(mode, False, q, r)
    proof = audit.original.intervention(r, mode, True)
    audit.original.raid.check_payment(r, relief=proof)
    audit.original.trip(mode, r, proof)
    events = audit.room.inspect(mode, r, proof, gesture=True, casualty=who)
    audit.original.response(mode, r, events)
    audit.cargo(r)


def exchange(mode, row, base):
    changes = row["exchanges"]
    if not changes:
        require({**base, "exchanges": []} == row, "unrelated decision changed")
        return
    c = row["battle"]["combat"]
    prior = base["battle"]["combat"]
    offers = row["gestures"]
    require(
        len(changes) == 2
        and len(offers) == 2
        and [a[0] for a in offers] == ["warlock", "rogue"]
        and row["shore"]["priority"] == base["shore"]["priority"] == "first"
        and all(
            row[k] == base[k]
            for k in (
                "opening",
                "approach",
                "knowledge",
                "checks",
                "victims",
                "seed",
                "mode",
                "roster",
                "travel",
            )
        )
        and c["initial"] == prior["initial"]
        and c["order"] == prior["order"],
        "unverified meeting",
    )
    i = next(i for i, t in enumerate(c["tape"]) if t[2:4] == ["volunteer", "rogue"])
    require(c["tape"][:i] == prior["tape"][:i], "changed earlier encounter")
    cast = row["relief"]["mission"]
    require(
        cast["passengers"] == ["wizard", "warlock"] and row["vane"] is True,
        "not an established handoff",
    )
    use = set()
    for j, record in enumerate(changes):
        at, giver, token, channel, move, item, where = record
        who = "rogue" if move == "give" else None
        require(
            item == ("B6-gem", "B13-gem")[j]
            and (at, giver, channel) not in use
            and offers[1][1] <= at <= cast["returned"]
            and where
            == [
                dict(
                    id=item,
                    at="B13-entry",
                    **{"from": "B13-entry"},
                    oldHolder=who,
                    holder="wizard",
                )
            ],
            "no item, actor, or opportunity",
        )
        require(
            changes[0][1:2] == ["rogue"]
            and changes[0][4] == "give"
            and (
                (
                    move == "give"
                    and giver == "rogue"
                    and channel == ("free" if j == 0 else "main")
                )
                or (
                    move == "take"
                    and j == 1
                    and channel == "free"
                    and giver == "wizard"
                )
            ),
            "incorrect interaction",
        )
        require(
            int(offers[1][2][1:])
            < int(token[1:])
            < int(row["shore"]["trip"]["ticket"][1:]),
            "wrong action sequence",
        )
        loc = audit.original.raid.PADS["guide" if move == "give" else "pilot"]
        grid.consistent(
            audit.distance(loc, audit.original.PAD, mode) <= 5, "out of reach"
        )
        use.add((at, giver, channel))
        if channel == "main":
            require(
                not any(
                    row["battle"]["started"]["at"] + (v[0] - 1) * 6 == at
                    and v[1] == giver
                    and v[2] in ("action", "detach")
                    for v in c["tape"]
                ),
                "spent action twice",
            )
        history = row["port"]["items"][j]["custody"]
        pick = next(
            k
            for k, z in enumerate(history)
            if z[1:] == [at, move, "B13-entry", "wizard"]
        )
        require(
            pick > 0
            and history[pick - 1][4] == who
            and history[pick - 1][3] == "B13-entry"
            and any(
                t[1:] == [cast["returned"], "split-jump", "cove", "wizard"]
                for t in history[pick + 1 :]
            ),
            "unverified cargo chain",
        )
    if changes[1][4] == "take":
        require(
            any(
                v[2:] == ["draw-sapphire", "B13-entry", None]
                for v in row["port"]["items"][1]["custody"]
            ),
            "not on the ground",
        )


def render(index, data):
    require(
        index["plan"] == trial.label()
        and set(data) == {stream(m, v) for m in grid.MODES for v in (False, True)},
        "wrong branches",
    )
    parents = json.loads((rescue.PUBLIC / "inputs.json").read_bytes())["versions"]
    initial = store.restore(rescue.PUBLIC)
    old = {
        m: {q["seed"]: q for q in rows if q["shore"]["priority"] == "first"}
        for m, rows in initial.items()
    }
    batches = {m: {} for m in grid.MODES}
    for (m, _, _, arm, jobs), (uid, files, pin) in zip(
        trial.requests(), index["versions"], strict=True
    ):
        catalogue = parents[grid.MODES.index(m)][1]
        rows = data[stream(m, arm)]
        require(
            set(files) == set(catalogue)
            and digest(files) == uid
            and digest(rows) == pin
            and {k for k, v in files.items() if catalogue[k] != v}
            == (
                {"contest_day.mjs", "split_return.mjs", "contest_observer.mjs"}
                if arm
                else set()
            ),
            "unrelated build",
        )
        for q, r in zip(jobs, rows, strict=True):
            seed = q["world"]["seed"]
            require(
                seed == r["seed"]
                and r["mode"] == m
                and q["label"] == r["label"]
                and not r["rankEligible"]
                and not r["stopEvidence"]["faults"],
                "different opening",
            )
            if not arm:
                require(seed not in old[m], "reused confirmation")
                old[m][seed] = r
            else:
                require(seed not in batches[m], "repeated plan")
                batches[m][seed] = q, r, old[m][seed]
        if arm:
            require(len(batches[m]) == len(old[m]) == 384, "incomplete paired study")
    draws, drift = match.scan(
        {
            **data,
            **{
                "source"
                + m: [v for v in series.values() if v["label"] != "cargo-check"]
                for m, series in old.items()
            },
        },
        True,
    )
    require(not drift, "displaced roll")

    def check(mode, k, item):
        q, r, prior = item
        if q["label"] == "cargo-check":
            playback(mode, q, prior)
        exchange(mode, r, prior)
        if r["exchanges"]:
            playback(mode, q, r)

    sel = grid.choose(batches, check)
    details = []
    counts = defaultdict(Counter)
    for m, rows in batches.items():
        if m in sel["quarantined"]:
            continue
        for seed, (q, r, prior) in rows.items():
            a, b = rescue.outcome(r)
            x, y = rescue.outcome(prior)
            costs = lambda v: len(v["battle"]["shields"]) + sum(
                t[3] > 0 for t in v["paid"]
            )
            active = r["exchanges"]
            detail = {
                "n": 1,
                "acted": int(bool(active)),
                "picked": int(any(v[4] == "take" for v in active)),
                "oldDelivery": int(prior["vane"] is True),
                "newDelivery": int(r["vane"] is True),
                "oldUnknown": int(prior["vane"] is None),
                "newUnknown": int(r["vane"] is None),
                "gain": int(r["vane"] is True and prior["vane"] is not True),
                "lost": int(prior["vane"] is True and r["vane"] is not True),
                "oldDeaths": len(y),
                "newDeaths": len(b),
                "oldSecure": len(x),
                "newSecure": len(a),
                "oldCost": costs(prior),
                "newCost": costs(r),
                "differentPeople": int((a, b) != (x, y)),
            }
            panel = "new" if q["label"] == "cargo-check" else "earlier"
            counts[m, panel].update(detail)
            details.append(
                dict(
                    grid=m,
                    panel=panel,
                    seed=seed,
                    **detail,
                    trace=digest(r),
                    control=digest(prior),
                )
            )
    records = {
        **store.collect(data),
        "inputs.json": encode(index),
        "cases.csv": csv(details),
        "summary.csv": csv(
            [dict(grid=m, panel=p, **v) for (m, p), v in sorted(counts.items())]
        ),
    }
    records["summary.json"] = encode(
        {
            "rankEligible": False,
            "grid": sel,
            "draws": draws,
            "pairs": len(details),
            "runs": sum(map(len, data.values())),
            "source": sha((rescue.PUBLIC / "summary.json").read_bytes()),
            "code": sha((HERE / "shore_cargo_report.py").read_bytes()),
            "files": {k: sha(v) for k, v in records.items()},
        }
    )
    return records


def verify(path=PUBLIC):
    files = render(json.loads((path / "inputs.json").read_bytes()), store.restore(path))
    require(
        set(files) == {p.name for p in path.iterdir()}
        and all((path / n).read_bytes() == b for n, b in files.items()),
        "changed comparison",
    )
    return json.loads(files["summary.json"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--generate", type=Path, nargs=2)
    args = p.parse_args()
    if args.generate:
        work, out = args.generate
        require(
            not out.exists() and not out.resolve().is_relative_to(ROOT),
            "external output required",
        )
        data = render(*read(work))
        for n, v in data.items():
            write(out / n, v)
        meta = json.loads(data["summary.json"])
    else:
        meta = verify()
    print(meta["grid"], meta["pairs"], meta["runs"])
