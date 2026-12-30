"""Two small, predeclared spell families per persistent difference. Main effects need not add up."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from pathlib import Path

from strength.adventure import flip_report as old
from strength.adventure import mass_check as accuracy
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

if __package__:
    from . import road_omissions as play
else:
    import road_omissions as play
BASE = play.prior
PUBLIC = ROOT / "docs/work-notes/road-spells-20261225"
TAPE = "casts.jsonl.xz"
LABELS = ("first", "dead", "unknown", "carried", "transfer")
M = old.M


def flags(source):
    return {u["identity"] for u in data(source / "checks.csv") if u["stable"] == "1"}


def tables(root, source):
    require(flags(source) == set(play.FOCUS), "revisit study")
    pane = defaultdict(Counter)
    allocation = {}
    paid = Counter()
    nrun = 0
    with lzma.open(root / TAPE) as stream, lzma.open(BASE.PUBLIC / BASE.TAPE) as parent:
        plan = json.loads(next(stream))
        stock, cards, names, _ = json.loads(next(parent))
        stamp = digest([stock, plan])
        deck, _ = BASE.unpack(stock, cards, names)
        require(
            [(v[0], v[1]) for v in plan]
            == [
                (i, h)
                for i, (key, rows) in enumerate(deck)
                if key[0] in play.FOCUS
                or key[0] in [s.split("/")[0] for s in play.FOCUS]
                for h in range(len(rows))
            ],
            "missing pair",
        )
        tasks = []
        for ix, h, identity, name, known, arms in plan:
            a, b = play.FOCUS[name]
            allowed = set(known)
            require(
                identity == deck[ix][0][0]
                and identity in (name.split("/")[0], name)
                and allowed <= set(play.NAMES)
                and arms == [sorted(set(y) & allowed) for y in ((), a, b, a + b)],
                "wrong spell lists",
            )
            weight = deck[ix][1][h][1]
            for mode, blocked in zip(play.STEPS, arms, strict=True):
                for word in known:
                    if word not in blocked:
                        paid[identity, mode, word] += weight
                allocation[identity, h, mode] = (tuple(blocked), weight)
            for blocked in dict.fromkeys(map(tuple, arms)):
                tasks.append(
                    (
                        ix,
                        h,
                        identity,
                        known,
                        blocked,
                        [
                            k
                            for k in play.STEPS
                            if tuple(blocked) == allocation[identity, h, k][0]
                        ],
                    )
                )
        for j, (key, _, seed, crew, _, fixed) in enumerate(old.prior(None)):
            require(key == deck, "different hands")
            pin, (code, member, entries) = json.loads(next(stream))
            require(
                stamp == pin and code == seed and member == names[j][1],
                "unpaired controls",
            )
            for entry, t in zip(entries, tasks, strict=True):
                ix, h, identity, known, blocked, modes = t
                index, num, suppressed, debits, packs, record = entry
                require(
                    index == ix and num == h and suppressed == list(blocked),
                    "unexpected condition",
                )
                item, signature = BASE.slim(
                    [[[j, ix, h, False, "base"], seed, member, packs, record]]
                )
                require(len(signature) == 64, "incomplete records")
                answers = BASE.check_run(item[0], (j, ix, h, False, "base"), deck, crew)
                if not suppressed and (ix, h) in fixed:
                    require(item[0] == fixed[ix, h], "changed parent result")
                for gid, (bill, (evidence, _)) in enumerate(
                    zip(debits, answers, strict=True)
                ):
                    wallet = dict(zip(play.NAMES, bill, strict=True))
                    nrun += 1
                    require(
                        all(
                            type(v) is int
                            and v >= 0
                            and (not v or spell in known and spell not in suppressed)
                            for spell, v in wallet.items()
                        ),
                        "invalid payment",
                    )
                    for mode in modes:
                        counter = pane[identity, h, gid, mode]
                        counter["n"] += 1
                        counter.update({k: evidence[k] for k in LABELS})
                        counter.update(wallet)
        require(not stream.read(1) and nrun == 2 * 572 * len(tasks), "wrong number")
    counts = defaultdict(Counter)
    trace = []
    for (identity, h, g, arm), value in sorted(pane.items()):
        blocked, mass = allocation[identity, h, arm]
        require(
            value["n"] == 572
            and value["first"] + value["dead"] + value["unknown"] == 1716,
            "partial results",
        )
        grid = BASE.GRIDS[g]
        counts[identity, grid, arm].update({k: v * mass for k, v in value.items()})
        trace.append(
            dict(
                identity=identity,
                hand=h,
                grid=grid,
                arm=arm,
                blocked=" ".join(blocked),
                mass=mass,
                **value,
            )
        )
    reference = {
        (v["identity"], v["grid"]): v
        for v in data(old.PUBLIC / "comparison.csv")
        if v["batch"] == "all"
    }
    groups = []
    use = []
    for identity in sorted(play.FOCUS):
        cls = identity.split("/")[0]
        for grid in BASE.GRIDS:
            t = reference[identity, grid]
            for mode in play.STEPS:
                c = counts[identity, grid, mode]
                b = counts[cls, grid, mode]
                require(c["n"] == b["n"] == 572 * M, "unbalanced arms")
                if mode == "none":
                    require(
                        c["first"] == int(t["first"])
                        and b["first"] == int(t["parent"]),
                        "unexplained drift",
                    )
                groups.append(
                    {
                        "identity": identity,
                        "grid": grid,
                        "arm": mode,
                        "base": b["first"],
                        "variant": c["first"],
                        "net": c["first"] - b["first"],
                        "baseTrip": b["transfer"],
                        "trip": c["transfer"],
                        "baseCarried": b["carried"],
                        "carried": c["carried"],
                        "rankEligible": False,
                    }
                )
                for name in play.NAMES:
                    if paid[identity, mode, name] or paid[cls, mode, name]:
                        use.append(
                            {
                                "identity": identity,
                                "grid": grid,
                                "arm": mode,
                                "spell": name,
                                "baseReady": paid[cls, mode, name],
                                "ready": paid[identity, mode, name],
                                "basePaid": b[name],
                                "paid": c[name],
                            }
                        )
    return {"groups": groups, "use": use, "hands": trace}, nrun


def header(folder, source):
    return {
        "schema": "controlled-loss-v1",
        "inputs": sha((source / "checks.csv").read_bytes()),
        "rankEligible": False,
        "scale": M,
        "parent": sha((old.PUBLIC / "evidence.json").read_bytes()),
        "spells": play.FOCUS,
        "jobs": {
            p.name: sha(p.read_bytes())
            for p in map(Path, (__file__, play.__file__, old.__file__))
        },
        "archive": sha((folder / TAPE).read_bytes()),
    }


def publish(raw, out, source):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "external",
    )
    out.mkdir()
    with lzma.open(out / TAPE, "wb", preset=3) as f:
        f.write((raw / "selection.txt").read_bytes() + b"\n")
        for j in range(572):
            f.write((raw / f"{j}.json").read_bytes() + b"\n")
    results, ran = tables(out, source)
    meta = header(out, source)
    meta["tested"] = ran
    meta["files"] = [save(out, k, v, compress=k == "hands") for k, v in results.items()]
    (out / "evidence.json").write_bytes(encode(meta) + b"\n")


def verify(root=PUBLIC, source=accuracy.PUBLIC):
    meta = json.loads((root / "evidence.json").read_bytes())
    labels = meta.pop("files")
    n = meta.pop("tested")
    require(encode(header(root, source)) == encode(meta), "mismatched runs")
    results, ran = tables(root, source)
    require(n == ran, "wrong coverage")
    for (k, v), (f, length, signature) in zip(results.items(), labels, strict=True):
        require(
            f.split(".")[0] == k
            and len(v) == length
            and sha((root / f).read_bytes()) == signature
            and data(root / f) == [{q: str(z) for q, z in x.items()} for x in v],
            "unmatched " + k,
        )
    return ran


if __name__ == "__main__":
    argv = list(map(Path, sys.argv[1:]))
    if len(argv) == 3:
        publish(*argv)
    else:
        print(verify(*argv))
