"""Screen for ties using all 572 openings, both grids, identities and stopped encounters."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from contextlib import ExitStack
from pathlib import Path

from strength.adventure import expedition_report as ext
from strength.adventure import opening_review as original
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

if __package__:
    from . import arsenal_report as priced
else:
    import arsenal_report as priced

PUBLIC = ROOT / "docs/work-notes/road-resolution-20261226"
OUTPUT = priced.PUBLIC
ARMS = ("issued", "bow", "grant")


def identity(key):
    if key[1] == "base":
        return key[0].removeprefix("base:").split("/")[0]
    return key[0].split("/")[0] if key[1] == "subclass" else ""


def body(b):
    return [[s, trace, n] for _ready, s, trace, n in b]


def full(b):
    require(tuple(t[0] for t in b) == tuple(original.GRIDS), "foreign grid")
    return [[s, trace, n] for _g, _ready, _stamp, s, trace, n in b]


def features(guide):
    names = {}
    activity = defaultdict(list)
    with ExitStack() as context:
        a, b, c = [
            context.enter_context(lzma.open(d / t, "rb"))
            for d, t in (
                (original.PUBLIC, original.TAPE),
                (ext.PUBLIC, ext.TAPE),
                (guide, priced.TAPE),
            )
        ]
        stock, cards, teams, _roster = json.loads(next(a))
        deck, _ = original.unpack(stock, cards, teams)
        _, hands = json.loads(next(b))
        chosen = json.loads(next(c))
        left = [k for k, _ in deck]
        centre = [tuple(k) for k, _ in hands]
        right = {ix: tuple(k) for ix, _h, k, *_ in chosen}
        for j, (seed, order, _trio) in enumerate(original.probe.draws()):
            tag, rows, _stamp, _past = json.loads(next(a))
            ext_seed, slot, extra = json.loads(next(b))
            n, pos, fresh, _other = json.loads(next(c))
            require(
                tag == seed == ext_seed == n and slot == pos == order.index(0),
                "wrong opening",
            )
            current = {}
            for (draw, ix, _h, rare, arm), _capacity, results in rows:
                if not rare and arm == "base":
                    require(draw == j and left[ix] not in current, "different panel")
                    current[left[ix]] = body(results)
            for ix, _h, arm, _cost, _load, results in extra:
                if arm == "packed":
                    require(centre[ix] not in current, "duplicate class")
                    current[centre[ix]] = full(results)
            for ix, _h, arm, _cost, _load, results in fresh:
                if arm == "issued":
                    require(right[ix] not in current, "unexpected overlap")
                    current[right[ix]] = full(results)
            require(len(current) == 537, "missing road entry")
            for k, pair in current.items():
                for ruler, (s, frame, first) in zip(original.GRIDS, pair, strict=True):
                    require(
                        len(s) == 11 and s[0].bit_count() == first and not s[0] & s[1],
                        "unknown recipients",
                    )
                    activity[k, ruler].append((s[0], s[1], first, digest((s, frame))))
        # Additional hands were exercised once, with no probability mass.
        samples, _digest = json.loads(next(a))
        require(
            [tuple(x[0]) for x in samples]
            == [v for v in original.probe.schedule(deck) if v[3]],
            "unknown extra confirmation",
        )
        require(not any(f.read(1) for f in (a, b, c)), "extra rows")
    labels = list(dict.fromkeys(k for k, g in activity))
    for k in labels:
        if k[1] == "base":
            name = identity(k)
            require(name not in names, "ambiguous parent")
            names[name] = k
    counts = defaultdict(Counter)
    rows = []
    for k in labels:
        name = identity(k)
        if k[1] != "subclass":
            continue
        parent = names[name]
        record = {"identity": k[0], "parent": parent[0], "rankEligible": False}
        for g in original.GRIDS:
            xs = activity[k, g]
            ys = activity[parent, g]
            require(len(xs) == len(ys) == 572, "unequal comparison")
            stats = Counter()
            for x, y in zip(xs, ys, strict=True):
                stats.update(
                    plus=max(0, x[2] - y[2]),
                    minus=max(0, y[2] - x[2]),
                    changedPeople=int(x[0] != y[0]),
                    changedDead=int(x[1] != y[1]),
                    changedRecords=int(x != y),
                )
            record.update({g + "_" + key: v for key, v in stats.items()})
        total = all(record[g + "_plus"] == record[g + "_minus"] for g in original.GRIDS)
        identical = all(
            record[g + "_plus"] == record[g + "_minus"] == 0 for g in original.GRIDS
        )
        same_people = all(record[g + "_changedPeople"] == 0 for g in original.GRIDS)
        same_records = all(record[g + "_changedRecords"] == 0 for g in original.GRIDS)
        require(
            total >= identical >= same_people >= same_records, "impossible evidence"
        )
        counts[name].update(
            n=1,
            total=int(total),
            paired=int(identical),
            samePeople=int(same_people),
            sameRecord=int(same_records),
        )
        record.update(
            equalTotals=int(total),
            everyCount=int(identical),
            samePeople=int(same_people),
            sameRecord=int(same_records),
        )
        rows.append(record)
    require(len(rows) == 502, "missing subclass")
    return {
        "seats": rows,
        "parents": [
            {"parent": name, **c, "rankEligible": False}
            for name, c in sorted(counts.items())
        ],
    }


def stamps(guide):
    return {
        "rankEligible": False,
        "files": [
            sha(p.read_bytes())
            for p in (
                Path(__file__),
                original.PUBLIC / original.TAPE,
                ext.PUBLIC / ext.TAPE,
                guide / priced.TAPE,
            )
        ],
    }


def publish(guide, out):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "external",
    )
    items = features(guide)
    out.mkdir()
    (out / "evidence.json").write_bytes(
        encode(stamps(guide) | {"tables": [save(out, k, v) for k, v in items.items()]})
        + b"\n"
    )


def verify(folder=PUBLIC, guide=OUTPUT):
    info = json.loads((folder / "evidence.json").read_bytes())
    prior = info.pop("tables")
    require(info == stamps(guide), "different coverage")
    for (k, rows), (name, n, h) in zip(features(guide).items(), prior, strict=True):
        require(
            k + ".csv" == name
            and len(rows) == n
            and sha((folder / name).read_bytes()) == h
            and data(folder / name)
            == [{i: str(z) for i, z in t.items()} for t in rows],
            "changed parent",
        )
    return sum(z[1] for z in prior)


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 2:
        publish(*args)
    else:
        print(verify(*args))
