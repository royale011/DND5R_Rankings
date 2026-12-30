"""Restore the actual exit sets for two immutable archived firearm comparisons."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from pathlib import Path

from strength.adventure import assignment_entry
from strength.adventure import exit_masks as masks
from strength.adventure import point_measurement as earlier
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

shot = earlier.action
reach = shot.control
prior = earlier.earlier
PUBLIC = ROOT / "docs/work-notes/gunner-egress-20261226"
TAPE = "exits.jsonl.xz"


def sources():
    return {
        p.name: sha(p.read_bytes())
        for p in (
            Path(__file__),
            Path(masks.__file__),
            Path(reach.__file__),
            Path(shot.__file__),
            prior.PUBLIC / prior.TAPE,
            earlier.PUBLIC / earlier.TAPE,
        )
    }


def replay(cfg, j):
    out = []
    for fn in (shot.one, reach.one):
        with masks.collect() as identities:
            row = fn(cfg, j)
        out.append([digest(row), identities])
    return [reach.pilot.draws()[j][0], out]


def records(item, group, where):
    if group == "training":
        for (identity, policy), (_, rows) in zip(shot.PLANS, item, strict=True):
            for (g, pace), (pack, _, _) in zip(earlier.OPTIONS, rows, strict=True):
                yield identity, g, policy, pace, pack[0]
    else:
        for i, _, sets in item:
            for g, positions in zip(prior.RULERS, sets, strict=True):
                for pace, (_, data_, _, _) in zip(reach.VIEWS, positions, strict=True):
                    if data_ is not None:
                        yield where[i], g, "position", pace, data_[0]


def compute(folder):
    totals = defaultdict(Counter)
    with (
        lzma.open(earlier.PUBLIC / earlier.TAPE) as a,
        lzma.open(prior.PUBLIC / prior.TAPE) as b,
        lzma.open(folder / TAPE) as c,
    ):
        next(b)
        mapping = {
            int(x["index"]): x["identity"]
            for x in data(prior.companion_report.PUBLIC / "gear.csv")
            if x["arm"] == "ordinary" and x["body"] == "Gunslinger"
        }
        for j, (seed, order, _) in enumerate(reach.pilot.draws()):
            s, out = json.loads(next(c))
            require(s == seed and len(out) == 2, "different opening")
            for source, base, (pin, log) in zip(
                ("training", "position"),
                (json.loads(next(a)), json.loads(next(b))[1]),
                out,
                strict=True,
            ):
                number, slot, settings = base
                require(
                    pin == digest(base) and number == s and slot == order.index(0),
                    "changed original observation",
                )
                events = iter(log)
                for who, g, policy, pace, paths in records(settings, source, mapping):
                    for m, x in zip(
                        ("same", "fast"), assignment_entry.outcomes(paths), strict=True
                    ):
                        mode, state = next(events)
                        require(m == mode, "changed carrier")
                        counts = masks.verify(state, slot, x)
                        for batch in (
                            ("all", "a" if j < 286 else "b")
                            if source == "training"
                            else ("all",)
                        ):
                            t = totals[source, who, g, policy, pace, batch, m]
                            t.update(counts)
                            t.update(
                                n=1,
                                delivered=x["delivered"],
                                oldOut=x["heroOut"],
                                oldTeammates=x["crossed"] - x["heroOut"],
                                invalid=int(x["crossed"] < x["heroOut"]),
                            )
                require(next(events, None) is None, "extra identity")
        require(not any(f.read(1) for f in (a, b, c)), "extra draw")
    before = {}
    for row in data(earlier.PUBLIC / "situations.csv"):
        before[
            "training",
            row["identity"],
            row["grid"],
            row["policy"],
            row["pace"],
            row["batch"],
        ] = [int(row[k]) for k in ("n", "finish", "out", "teammates")]
    for row in data(prior.PUBLIC / "position.csv"):
        if row["vault"]:
            before[
                "position",
                row["identity"],
                row["grid"],
                "position",
                row["policy"],
                "all",
            ] = [int(row[k]) for k in ("n", "otherDelivered", "last", "restOut")]
    rows = []
    for k, t in sorted(totals.items()):
        group, who, g, arm, pace, batch, which = k
        require(
            t["n"] == (572 if batch == "all" else 286)
            and sum(t[f] for f in ("selfSafe", "friends", "dead", "open"))
            == 4 * t["n"],
            "lost people",
        )
        if which == "same":
            require(
                before.pop(k[:-1])
                == [t[c] for c in ("n", "delivered", "oldOut", "oldTeammates")],
                "different archive",
            )
        rows.append(
            {
                "source": group,
                "identity": who,
                "grid": g,
                "policy": arm,
                "pace": pace,
                "batch": batch,
                "mode": which,
                **t,
                "rankEligible": False,
            }
        )
    require(not before, "missing historical table")
    return rows


def publish(src, out):
    require(
        not out.exists()
        and not out.resolve().is_relative_to(ROOT.resolve())
        and (src / "inputs.txt").read_bytes() == encode(sources()),
        "external",
    )
    out.mkdir()
    with lzma.open(out / TAPE, "wb", preset=4) as f:
        for j in range(572):
            f.write((src / f"{j}.json").read_bytes() + b"\n")
    rows = compute(out)
    (out / "evidence.json").write_bytes(
        encode(
            {
                "rankEligible": False,
                "inputs": sources(),
                "table": save(out, "people", rows),
                "records": sha((out / TAPE).read_bytes()),
            }
        )
        + b"\n"
    )


def verify(folder=PUBLIC):
    info = json.loads((folder / "evidence.json").read_bytes())
    rows = compute(folder)
    require(
        info
        == {
            "rankEligible": False,
            "inputs": sources(),
            "records": sha((folder / TAPE).read_bytes()),
            "table": [
                "people.csv",
                len(rows),
                sha((folder / "people.csv").read_bytes()),
            ],
        }
        and data(folder / "people.csv")
        == [{k: str(v) for k, v in t.items()} for t in rows],
        "different totals",
    )
    return len(rows)


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print(verify(*map(Path, sys.argv[1:])))
    elif len(sys.argv) == 3:
        publish(*map(Path, sys.argv[1:]))
    else:
        src, out = map(Path, sys.argv[1:3])
        n = int(sys.argv[3])
        require(
            1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()),
            "external",
        )
        if len(sys.argv) == 4:
            out.mkdir()
            (out / "inputs.txt").write_bytes(encode(sources()))
            jobs = [
                Job(
                    str(i),
                    [
                        sys.executable,
                        "-B",
                        __file__,
                        str(src),
                        str(out),
                        str(n),
                        str(i),
                    ],
                    timeout=5500,
                )
                for i in range(n)
            ]
            errors = [
                x.stderr.decode()[-1210:]
                for x in run_jobs(jobs, n)
                if x.exitcode or x.timed_out or x.error
            ]
            require(not errors, str(errors[:1]))
        else:
            cfg = reach.setup(src)
            for j in range(int(sys.argv[4]), 572, n):
                (out / f"{j}.json").write_bytes(encode(replay(cfg, j)))
