"""Research only: compare analytical transitions to the original fixed-seed kernel.
The resulting stand-alone directory is deliberately excluded from all donor sets."""

from __future__ import annotations
import sys, json, sqlite3, time, subprocess, math
from pathlib import Path
from strength.adventure.validation import digest, encode
from strength.adventure.chain_catalog import require
from strength.damage import actions
from strength.damage.handoff import COLUMNS
from finite import line
from law_values import parse
from totals import load, rolls, db

NOW = time.perf_counter_ns
SUB = "Fighter/Champion/XPHB"


def runsolver(binary, items, arm):
    raw = subprocess.run(
        [binary, arm], input=items, stdout=subprocess.PIPE, check=True
    ).stdout
    result = parse(raw)
    require(len(result) == len(items.splitlines()), "incomplete probability stream")
    return result


def validate(binary):
    # Enumerate 2d20 * 3d2 paths. A hit grants Vex. With a miss
    # Studied Attacks grants the same edge on the second attack. The
    # dice are pre-enumerated even for misses; no random seeds are used.
    from itertools import product

    tests = []
    for mode in (False, True):
        for hp in (1, 3, 7, 11):
            first = dict(
                kind="attack",
                bonus=3,
                flat=1,
                dice=[[1, 2, 1]],
                studied=True,
                mastery="vex" if mode else "",
            )
            second = dict(first, flat=2, crit=19, graze=1)
            job = dict(target=dict(hp=hp, ac=17, count=1), turns=[[first, second]])
            # Enumerate two d20s on the second attack including unused dice.
            count = rs = es = ks = ss = 0
            for a, b, c in product(range(1, 21), repeat=3):
                d = max(b, c) if mode or a < 14 else b
                for u, v, w, x in product((1, 2), repeat=4):
                    raw = (1 + u + v if a == 20 else 1 + u if a >= 14 else 0) + (
                        2 + w + x if d >= 19 else 2 + w if d >= 14 else 1
                    )
                    count += 1
                    rs += raw
                    es += min(hp, raw)
                    ks += raw >= hp
                    ss += min(hp, raw) ** 2
            truth = [
                rs / count,
                es / count,
                ks / count,
                ss / count - (es / count) ** 2,
            ]
            tests.append((line(job, 256), truth))
    # Guaranteed critical with a spend on each hit. The 11th hit must
    # survive the state merge and no longer gets four extra tattoo dice.
    t = dict(
        kind="attack",
        bonus=100,
        flat=0,
        graze=0,
        dice=[[1, 1, 1]],
        tattoo=True,
        count=6,
        teamAutoCritMask=1,
    )
    samples = "".join(q for q, v in tests).encode()
    for mode in ("full", "cap"):
        results = runsolver(binary, samples, mode)
        for item, (_, truth) in zip(results, tests, strict=True):
            require(
                max(abs(x - y) for x, y in zip(item.moments()[:4], truth, strict=True))
                < 1e-11,
                "exhaustive check",
            )
        # On a one, this high-bonus attack still misses. Count the first
        # ten landed critical tattoos with the binomial expectation.
        q = dict(target=dict(count=1, hp=1, ac=10), turns=[[t, t]])
        [values] = runsolver(binary, line(q, 8192).encode(), mode)
        want = sum(
            math.comb(12, h) * 0.95**h * 0.05 ** (12 - h) * (2 * h + 28 * min(h, 10))
            for h in range(13)
        )
        require(
            abs(values.raw - want) < 1e-10
            and abs(values.effective - (1 - 0.05**12)) < 1e-11,
            "exhausted pool",
        )
    return len(tests) + 1


def bench(binary, where, archive, order=2):
    start = NOW()
    tests = validate(binary)
    inventory = load(where / "class.json")
    sampled = rolls(archive)
    items = [x for x in inventory if x[1] in ("dp", "convolution")]
    payload = (where / "jobs").read_bytes().splitlines(keepends=True)
    require(len(items) == len(payload) == 14610, "unexpected acceptance")
    results = []
    first = {}
    checked = NOW()
    for trial in range(order):
        for name in ("cap", "full") if trial % 2 == 0 else ("full", "cap"):
            begin = NOW()
            rows = runsolver(binary, b"".join(payload), name)
            stop = NOW()
            require(
                len(rows) == len(items) and all(q.mass_residual < 1e-10 for q in rows),
                "normalization",
            )
            if name not in first:
                first[name] = rows
            else:
                require(
                    [r.moments() for r in first[name]] == [r.moments() for r in rows],
                    "unstable results",
                )
            results.append(
                dict(
                    arm=name,
                    trial=trial,
                    elapsed=stop - begin,
                    verify=NOW() - stop,
                    kernel=sum(q.solve_ns for q in rows),
                    build=sum(q.build_ns for q in rows),
                    steps=int(sum(q.steps for q in rows)),
                    cells=int(sum(q.cells for q in rows)),
                    inner=int(sum(q.additions for q in rows)),
                    maxWidth=int(max(q.width for q in rows)),
                    stateBuffer=int(max(q.buffer for q in rows)),
                    rss=int(max(q.peak for q in rows)),
                )
            )
            print(name, (stop - begin) / 1e9, flush=True)
    proof = []
    for job, full, cap in zip(items, first["full"], first["cap"], strict=True):
        h, category, t, n, reused = job
        old = json.loads(sampled[bytes.fromhex(h)])
        require(
            len(old) == 4 and cap.moments() == full.moments(),
            "truncated divergence",
        )
        proof.append(
            [
                h,
                old,
                full.compatibility(n),
                cap.compatibility(n),
                full.solve_ns,
                cap.solve_ns,
            ]
        )
    (where / "laws.json").write_bytes(
        encode(
            [
                [item[0], *a.moments(), a.variance, a.mass_residual, b.mass_residual]
                for item, a, b in zip(items, first["full"], first["cap"], strict=True)
            ]
        )
    )
    (where / "verified.json").write_bytes(encode(proof))
    (where / "bench.json").write_bytes(
        encode(
            dict(
                tests=tests,
                format="LAW2",
                fourthLegacyComponent="hypothetical screening reference only",
                prepare=checked - start,
                raw=digest(proof),
                records=results,
                rankEligible=False,
            )
        )
    )


def portfolio(folder):
    with db(folder / "damage-actions.sqlite3") as c:
        menus = {}
        for key, profile, lane in c.execute(
            "select usage.menu,card.profile,usage.lane from menu_use usage join actor_card card on card.key=usage.card"
        ):
            offers = [
                actions.unpack(s)
                for (s,) in c.execute(
                    "select payload from conditional_receipt where menu=? and kind='confirmed joint offers'",
                    (key,),
                )
            ]
            [value] = [
                actions.unpack(v)
                for (v,) in c.execute(
                    "select body from evaluation where menu=?", (key,)
                )
            ]
            [funded] = [
                actions.unpack(s)
                for (s,) in c.execute(
                    "select payload from conditional_receipt where menu=? and kind='actual scope weights'",
                    (key,),
                )
            ]
            menus[profile, lane] = dict(
                offered=sorted({r[0] for s in offers for r in s}),
                best={
                    k: v["route"]
                    for k, v in value.items()
                    if type(v) is dict and "route" in v
                },
                weights=digest(funded),
            )
    with db(folder / "damage.sqlite3") as c:
        c.row_factory = sqlite3.Row
        summary = {
            r["lane"]: [r[k] for k in COLUMNS]
            for r in c.execute(
                "select c.lane,q.* from current_cell q join cell c on q.cell=c.id"
            )
        }
        weights = [
            list(r)
            for r in c.execute(
                "select profile,lane,weight from current_fixed order by profile,lane"
            )
        ]
    require(
        len(summary) == 6 and len(menus) == len(weights) == 18, "review full enrollment"
    )
    return menus, summary, weights


def compare(initial, result):
    a, base, prior = initial
    b, now, weights = result
    require(a.keys() == b.keys() and prior == weights, "changed choice stakes")
    facts = []
    for k in sorted(a):
        x, y = a[k], b[k]
        require(
            x["weights"] == y["weights"] and x["best"].keys() == y["best"].keys(),
            "funded conditions changed",
        )
        facts.append(
            dict(
                card=k[0],
                lane=k[1],
                offers=[len(x["offered"]), len(y["offered"])],
                removed=len(set(x["offered"]) - set(y["offered"])),
                added=len(set(y["offered"]) - set(x["offered"])),
                windows=len(x["best"]),
                changed=[
                    name for name in x["best"] if x["best"][name] != y["best"][name]
                ],
                selections=digest(y["best"]),
                identicalPayers=True,
            )
        )
    return dict(raw=now, original=base, summary=facts, shares=weights)


if __name__ == "__main__":
    bench(*map(Path, sys.argv[1:4]))
