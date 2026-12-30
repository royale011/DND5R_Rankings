"""Compare one prior draw, balanced hand matching, and exact prior mass on the same road."""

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
    from . import growth_slots as pair
else:
    import growth_slots as pair

base = pair.original
PUBLIC = ROOT / "docs/work-notes/road-growth-20261225"
TAPE = "choices.jsonl.xz"


def catalog(stock, cards, crew, shapes):
    deck, _ = base.unpack(stock, cards, crew)
    ids = {k[0]: i for i, (k, _) in enumerate(deck) if k[1] == "base"}
    plans = {}
    for i, ((k, hands), ((tag, weights), active)) in enumerate(
        zip(deck, shapes, strict=True)
    ):
        require(
            tag == list(k)
            and active == pair.panel(k)
            and [m for _, m, _ in hands] == [v[1] for v in weights]
            and all(len(v[0]) == 64 for v in weights),
            "missing hand",
        )
        if k[1] == "subclass":
            j = ids[k[0].split("/")[0]]
            plans[i] = (j, pair.transport(weights, shapes[j][0][1]))
    return deck, plans


def store(raw, out):
    require(
        json.loads((raw / "source.json").read_bytes())
        == [
            base.test.signature(),
            sha(Path(pair.__file__).read_bytes()),
            sha((base.PUBLIC / "evidence.json").read_bytes()),
        ],
        "old run",
    )
    with (
        lzma.open(base.PUBLIC / base.TAPE) as original,
        lzma.open(out / TAPE, "wb", preset=3) as f,
    ):
        stock, cards, teams, _ = json.loads(next(original))
        shapes = json.loads((raw / "shapes.json").read_bytes())
        deck, _ = catalog(stock, cards, teams, shapes)
        stamp = digest([stock, shapes])
        tasks = pair.schedule(deck)
        f.write(encode(shapes) + b"\n")
        for j, (seed, order, _) in enumerate(pair.probe.draws()):
            with (raw / f"{seed}.jsonl").open("rb") as batch:
                require(json.loads(next(batch)) == [stamp, j, seed], "changed roster")
                data = list(map(json.loads, batch))
            for entry, (k, h) in zip(data, tasks, strict=True):
                require(
                    entry[:3] == [[j, k, h, False, "base"], seed, order.index(0)],
                    "wrong assignment",
                )
            f.write(encode([seed, *base.slim(data)]) + b"\n")


def read(folder):
    panels = defaultdict(Counter)
    differences = defaultdict(Counter)
    checks = defaultdict(Counter)
    M = pair.MASS
    with (
        lzma.open(base.PUBLIC / base.TAPE) as original,
        lzma.open(folder / TAPE) as trace,
    ):
        stock, cards, crew, _ = json.loads(next(original))
        shapes = json.loads(next(trace))
        deck, transport = catalog(stock, cards, crew, shapes)
        tasks = pair.schedule(deck)
        for j, (seed, order, _) in enumerate(pair.probe.draws()):
            previous, native, *_ = json.loads(next(original))
            baseline = {r[0][1]: r for r in native if r[0][-1] == "base"}
            tag, records, allhash = json.loads(next(trace))
            _, slot, bags = crew[j]
            require(
                tag == previous == seed == crew[j][0]
                and slot == order.index(0)
                and len(allhash) == 64,
                "missing draw",
            )
            original_crew = [base.pack(q) if q else None for q in bags]
            draw = pair.probe.forge.base.timing.base.Stream(seed).number(
                f"opening/{slot}", M
            )
            tested = {}
            covered = set()
            batches = ("all", "ab"[j // 286])
            expected = Counter()
            for row, (ix, h) in zip(records, tasks, strict=True):
                review = base.check_run(
                    row, (j, ix, h, False, "base"), deck, original_crew
                )
                if h == baseline[ix][0][2]:
                    require(row == baseline[ix], "failed to reproduce prior draw")
                    covered.add(ix)
                mass = deck[ix][1][h][1]
                for g, (d, _) in enumerate(review):
                    n = d["first"]
                    tested[ix, h, g] = n
                    expected[ix, g] += mass * n
                    for b in batches:
                        panels[ix, h, g, b].update(
                            n=1,
                            first=n,
                            dead=d["dead"],
                            unknown=d["unknown"],
                            moved=d["carried"],
                        )
            require(len(covered) == 70, "wrong pilot")
            for ix, (parent, plan) in transport.items():
                s, h, alt, aligned = pair.assign(plan, draw)
                old = baseline[parent][0][2]
                require(
                    s == baseline[ix][0][2]
                    and 1 <= alt <= M
                    and aligned
                    == (shapes[ix][0][1][s][0] == shapes[parent][0][1][h][0]),
                    "wrong matched variant",
                )
                same = shapes[ix][0][1][s][0] == shapes[parent][0][1][old][0]
                for g in range(2):
                    y = baseline[ix][2][g][3]
                    old_n = tested[parent, old, g]
                    new_n = tested[parent, h, g]
                    if same:
                        require(h == old and draw == alt, "unnecessary reordering")
                    for b in batches:
                        differences[ix, g, b].update(
                            n=1,
                            same=int(same),
                            after=int(aligned),
                            redrawn=int(h != old),
                            first=y,
                            previous=old_n,
                            matched=new_n,
                            changed=int(old_n != new_n),
                            plus=max(0, old_n - new_n),
                            minus=max(0, new_n - old_n),
                            fixed=expected[parent, g],
                            full=expected[ix, g] if ix in covered else 0,
                        )
            for ix in covered:
                for g in range(2):
                    for b in batches:
                        checks[ix, g, b].update(
                            n=1, drawn=baseline[ix][2][g][3], exact=expected[ix, g]
                        )
        require(not trace.read(1), "extra trials")
    comparisons = []
    plans = []
    for ix, (parent, plan) in transport.items():
        name = deck[ix][0][0]
        common = sum(n for _, _, n, _, _, ok in plan if ok)
        for i, (lo, other, n, s, h, ok) in enumerate(plan):
            plans.append(
                {
                    "identity": name,
                    "parent": deck[parent][0][0],
                    "part": i,
                    "subject": s,
                    "base": h,
                    "same": int(ok),
                    "start": lo,
                    "assigned": other,
                    "length": n,
                }
            )
        for g, grid in enumerate(base.GRIDS):
            for batch in ("a", "b", "all"):
                t = differences[ix, g, batch]
                exact = pair.panel(deck[ix][0])
                require(
                    t["n"] == (572 if batch == "all" else 286)
                    and t["after"] >= t["same"]
                    and t["previous"] - t["matched"] == t["plus"] - t["minus"],
                    "unexplained change",
                )
                before, after = t["first"] - t["previous"], t["first"] - t["matched"]
                full = t.pop("full")
                comparisons.append(
                    dict(
                        identity=name,
                        grid=grid,
                        batch=batch,
                        maxMatched=common,
                        **t,
                        oldNet=before,
                        pairedNet=after,
                        opposite=int(before * after < 0),
                        exactNet=full - t["fixed"] if exact else "",
                        rankEligible=False,
                    )
                )
    weighted = []
    evidence = []
    for (ix, g, batch), t in sorted(checks.items()):
        (name, role, variant), hands = deck[ix]
        values = []
        for h, (_, weight, _) in enumerate(hands):
            z = panels[ix, h, g, batch]
            require(
                z["n"] == t["n"]
                and z["first"] + z["dead"] + z["unknown"] == 3 * t["n"],
                "missing hand",
            )
            values.append(z["first"])
            evidence.append(
                dict(
                    identity=name,
                    role=role,
                    variant=variant,
                    hand=h,
                    mass=weight,
                    grid=base.GRIDS[g],
                    batch=batch,
                    **z,
                )
            )
        require(
            t["exact"] == sum(n * x[1] for n, x in zip(values, hands, strict=True)),
            "changed marginal",
        )
        weighted.append(
            dict(
                identity=name,
                role=role,
                variant=variant,
                grid=base.GRIDS[g],
                batch=batch,
                **t,
                minimum=min(values),
                maximum=max(values),
                rankEligible=False,
            )
        )
    return {
        "comparison": comparisons,
        "hands": evidence,
        "integrated": weighted,
        "layout": plans,
    }


def meta(folder):
    basis = json.loads((base.PUBLIC / "evidence.json").read_bytes())
    require(
        basis["tape"] == sha((base.PUBLIC / base.TAPE).read_bytes())
        and basis["opportunities"] == base.test.signature(),
        "different control",
    )
    return {
        "schema": "road-growth-v1",
        "denominator": pair.MASS,
        "rankEligible": False,
        "reference": digest(basis),
        "code": {
            p.name: sha(p.read_bytes())
            for p in map(Path, (__file__, pair.__file__, base.__file__))
        },
        "tape": sha((folder / TAPE).read_bytes()),
    }


def publish(source, out):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "external",
    )
    out.mkdir()
    store(source, out)
    report = meta(out)
    report["files"] = [
        save(out, k, v, compress=k != "integrated") for k, v in read(out).items()
    ]
    (out / "evidence.json").write_bytes(encode(report) + b"\n")


def verify(folder=PUBLIC):
    record = json.loads((folder / "evidence.json").read_bytes())
    labels = record.pop("files")
    require(meta(folder) == record, "changed source")
    tables = read(folder)
    for (k, rows), (f, n, x) in zip(tables.items(), labels, strict=True):
        require(
            f.split(".")[0] == k
            and n == len(rows)
            and x == sha((folder / f).read_bytes())
            and data(folder / f)
            == [{field: str(v) for field, v in z.items()} for z in rows],
            "changed " + k,
        )
    return len(tables["hands"])


if __name__ == "__main__":
    argv = list(map(Path, sys.argv[1:]))
    if len(argv) == 2:
        publish(*argv)
    else:
        print(verify(*argv))
