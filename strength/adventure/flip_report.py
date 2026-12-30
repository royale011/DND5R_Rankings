"""Revisit every apparent reversal. Fixed-hand variation and finite opening noise remain distinct."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from pathlib import Path

from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

if __package__:
    from . import flip_slots as audit
else:
    import flip_slots as audit

read = audit.source
earlier = audit.review
M = audit.pair.MASS
PUBLIC = ROOT / "docs/work-notes/road-flips-20261225"
TAPE = "recheck.jsonl.xz"


def prior(folder):
    with (
        lzma.open(read.PUBLIC / read.TAPE) as original,
        lzma.open(earlier.PUBLIC / earlier.TAPE) as growth,
    ):
        stock, cards, crews, _ = json.loads(next(original))
        shapes = json.loads(next(growth))
        deck, _ = earlier.catalog(stock, cards, crews, shapes)
        tasks = audit.schedule(deck)
        stamp = digest([stock, shapes])
        for j, case in enumerate(read.probe.draws()):
            seed = case[0]
            if folder is not None:
                with (folder / f"{seed}.jsonl").open("rb") as source:
                    require(
                        json.loads(next(source)) == [stamp, j, seed],
                        "different controls",
                    )
                    entries = list(map(json.loads, source))
                for x, (ix, h) in zip(entries, tasks, strict=True):
                    require(
                        x[:3] == [[j, ix, h, False, "base"], seed, case[1].index(0)],
                        "mixed hand",
                    )
                yield [seed, *read.slim(entries)]
            else:
                v, rows, *_ = json.loads(next(original))
                tag, check, _ = json.loads(next(growth))
                number, slot, bags = crews[j]
                require(
                    v == tag == number == seed and slot == case[1].index(0),
                    "changed original",
                )
                yield (
                    deck,
                    tasks,
                    seed,
                    [read.pack(p) if p else None for p in bags],
                    {x[0][1]: x for x in rows if x[0][-1] == "base"},
                    {(x[0][1], x[0][2]): x for x in check},
                )


def results(folder):
    seats = defaultdict(Counter)
    splits = defaultdict(Counter)
    entries = {}
    with lzma.open(folder / TAPE) as stream:
        for j, (deck, tasks, seed, bags, standard, control) in enumerate(prior(None)):
            who = {x[0][0]: i for i, x in enumerate(deck) if x[0][1] == "base"}
            case, rows, pin = json.loads(next(stream))
            require(len(pin) == 64 and case == seed, "wrong opening")
            active = set()
            totals = Counter()
            for row, (ix, h) in zip(rows, tasks, strict=True):
                if standard[ix][0][2] == h:
                    require(row == standard[ix], "different prior draw")
                    active.add(ix)
                if (ix, h) in control:
                    require(row == control[ix, h], "different pilot")
                k, opts = deck[ix]
                values = read.check_run(row, (j, ix, h, False, "base"), deck, bags)
                for g, (item, _) in enumerate(values):
                    totals[ix, g] += item["first"] * opts[h][1]
                    for b in ("ab"[j // 286], "all"):
                        seats[ix, h, g, b].update(
                            n=1,
                            first=item["first"],
                            dead=item["dead"],
                            unresolved=item["unknown"],
                        )
            require(len(active) == 65, "missing paired arm")
            for ix in sorted(active):
                name = deck[ix][0][0]
                parent = who[name.split("/")[0]]
                for g, grid in enumerate(read.GRIDS):
                    base = sum(
                        control[parent, h][2][g][3] * m
                        for h, (_, m, _) in enumerate(deck[parent][1])
                    )
                    delta = totals[ix, g] - base
                    for b in ("ab"[j // 286], "all"):
                        splits[name, grid, b].update(
                            n=1,
                            first=totals[ix, g],
                            parent=base,
                            extra=max(delta, 0),
                            lost=max(-delta, 0),
                            positive=int(delta > 0),
                            negative=int(delta < 0),
                        )
        require(not stream.read(1), "extra data")
    hands = []
    for (ix, h, g, b), c in sorted(seats.items()):
        k, options = deck[ix]
        mass = options[h][1]
        require(
            c["n"] == (572 if b == "all" else 286)
            and c["first"] + c["dead"] + c["unresolved"] == 3 * c["n"],
            "incomplete counts",
        )
        hands.append(
            dict(identity=k[0], hand=h, mass=mass, grid=read.GRIDS[g], batch=b, **c)
        )
    for row in data(earlier.PUBLIC / "comparison.csv.gz"):
        key = (row["identity"], row["grid"], row["batch"])
        if key not in splits:
            continue
        agg = splits[key]
        diff = agg["first"] - agg["parent"]
        old = int(row["oldNet"])
        new = int(row["pairedNet"])
        require(
            agg["n"] == int(row["n"])
            and diff == agg["extra"] - agg["lost"]
            and agg["parent"] == int(row["fixed"])
            and (not row["exactNet"] or diff == int(row["exactNet"])),
            "unpaired follow-up",
        )
        entries[key] = dict(
            identity=key[0],
            grid=key[1],
            batch=key[2],
            old=old,
            aligned=new,
            opposite=int(old * new < 0),
            **agg,
            exact=diff,
            zero=int(diff == 0),
            agreesOld=int(old * diff > 0),
            agreesAligned=int(new * diff > 0),
            rankEligible=False,
        )
    require(set(entries) == set(splits) and len(entries) == 390, "missing comparisons")
    final = []
    for name in sorted(audit.shortlist()):
        sample = [entries[name, m, b]["exact"] for m in read.GRIDS for b in ("a", "b")]
        final.append(
            {
                "identity": name,
                "positive": sum(x > 0 for x in sample),
                "negative": sum(x < 0 for x in sample),
                "tied": sample.count(0),
                "square": entries[name, "square", "all"]["exact"],
                "alternating": entries[name, "alternating", "all"]["exact"],
                "rankEligible": False,
            }
        )
    return {"comparison": list(entries.values()), "hands": hands, "conditions": final}


def meta(out):
    return {
        "schema": "reversed-growth-v1",
        "rankEligible": False,
        "fileset": audit.pin(),
        "previous": sha((read.PUBLIC / read.TAPE).read_bytes()),
        "controls": sha((earlier.PUBLIC / earlier.TAPE).read_bytes()),
        "code": sha(Path(__file__).read_bytes()),
        "tape": sha((out / TAPE).read_bytes()),
    }


def publish(raw, out):
    require(
        not out.exists()
        and not out.resolve().is_relative_to(ROOT.resolve())
        and json.loads((raw / "phase.json").read_bytes()) == audit.pin(),
        "paths",
    )
    out.mkdir()
    with lzma.open(out / TAPE, "wb", preset=3) as f:
        for row in prior(raw):
            f.write(encode(row) + b"\n")
    report = meta(out)
    report["files"] = [
        save(out, k, t, compress=k == "hands") for k, t in results(out).items()
    ]
    (out / "evidence.json").write_bytes(encode(report) + b"\n")


def verify(folder=PUBLIC):
    r = json.loads((folder / "evidence.json").read_bytes())
    tables = r.pop("files")
    require(r == meta(folder), "changed program or raw trace")
    records = results(folder)
    for (k, rows), (file, n, pin) in zip(records.items(), tables, strict=True):
        require(
            file.split(".")[0] == k
            and n == len(rows)
            and pin == sha((folder / file).read_bytes())
            and [{p: str(v) for p, v in z.items()} for z in rows]
            == data(folder / file),
            "disagrees " + k,
        )
    return len(records["hands"])


if __name__ == "__main__":
    argv = list(map(Path, sys.argv[1:]))
    if len(argv) == 2:
        publish(*argv)
    else:
        print(verify(*argv))
