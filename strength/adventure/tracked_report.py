"""Separate absent triggers, changed trajectories and a reversible difference in handoffs."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from pathlib import Path

from strength.adventure import intervention_stability as verify_round
from strength.adventure import opening_review as old
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode

if __package__:
    from . import tracked_repeats as repeated
else:
    import tracked_repeats as repeated

day = repeated.day
probe = repeated.route.probe
TAPE = "day.jsonl.xz"
PUBLIC = ROOT / "docs/work-notes/ability-replay-20261226"


def evaluate(folder):
    counts = defaultdict(Counter)
    compare = defaultdict(Counter)
    witness = []
    with lzma.open(folder / TAPE) as fresh, lzma.open(old.PUBLIC / old.TAPE) as archive:
        stock, cards, teams, _ = json.loads(next(archive))
        deck, _ = old.unpack(stock, cards, teams)
        chosen = {i: k[0] for i, (k, _h) in enumerate(deck) if k[0] in probe.JOBS}
        for j, (seed, order, _trio) in enumerate(old.probe.draws()):
            earlier, entries, _f, _p = json.loads(next(archive))
            tag, slot, part, visits, rolls = json.loads(next(fresh))
            require(
                tag == seed == earlier == teams[j][0] and slot == order.index(0),
                "missing subject",
            )
            native = {
                ix: (h, x)
                for (when, ix, h, extra, key), _, x in entries
                if ix in chosen and not extra and key == "base" and when == j
            }
            expected = [
                (i, native[i][0], a) for i, k in chosen.items() for a in probe.JOBS[k]
            ]
            require(
                [tuple(x[:3]) for x in part] == expected
                and [tuple(x[:3]) for x in visits]
                == [x for x in expected if x[2] not in ("bear", "ward")],
                "wrong treatment",
            )
            costs = {}
            road = {}
            observed = {}
            for ix, h, arm, payment, group in part:
                for g, values, capture, original in zip(
                    old.GRIDS, payment, group, native[ix][1], strict=True
                ):
                    mode, entry, stamp, state, trace, first = capture
                    require(
                        mode == g and entry == original[0] and len(stamp) == 64,
                        "different role",
                    )
                    review = old.gate.admit("replayed", state, trace, False)
                    t = Counter(dict(zip(probe.KEYS, values, strict=True)))
                    require(
                        first == review["first"]
                        and (arm != "base" or [entry, state, trace, first] == original)
                        and t["burst"] in (0, 1)
                        and t["paid"] == 2 * t["burst"]
                        and 2 * t["burst"] <= t["targets"] <= 3 * t["burst"]
                        and 0 <= t["passed"] <= t["targets"]
                        and (
                            not t["burst"]
                            or arm == "burst"
                            and 3 <= t["area"] <= 30
                            and t["damage"] <= t["targets"] * t["area"]
                        )
                        and t["wolf"] >= t["patrol"] >= 0
                        and (not t["wolf"] or arm == "wolf" and t["rage"])
                        and (not t["opportunity"] or arm in ("bear", "ward")),
                        "unpaid or retrospective use",
                    )
                    road[ix, g, arm] = capture
                    costs[ix, g, arm] = values
                    initial = road[ix, g, "base"]
                    change = first - initial[-1]
                    used = t["opportunity"] or t["wolf"] or t["burst"]
                    require(used or initial == capture, "changed before activation")
                    for b in ("all", "ab"[j // 286]):
                        counts[ix, g, b, arm].update(t)
                        counts[ix, g, b, arm].update(
                            n=1,
                            first=first,
                            dead=review["dead"],
                            unknown=review["unknown"],
                            invoked=int(bool(used)),
                            changed=int(initial != capture),
                            plus=max(0, change),
                            minus=max(0, -change),
                        )
            for ix, h, k, arms in visits:
                for (grid, spent, result), g in zip(arms, old.GRIDS, strict=True):
                    obs = day.assess(*result[:2], slot)
                    if result[1]:
                        day.contact(result, obs, "respond")
                    require(
                        g == grid
                        and result[0] == road[ix, g, k][3]
                        and spent == costs[ix, g, k],
                        "different visit",
                    )
                    observed[ix, g, k] = obs
                    for b in ("all", "ab"[j // 286]):
                        counts[ix, g, b, k].update(
                            {
                                z: obs[z]
                                for z in (
                                    "arrived",
                                    "finish",
                                    "selfSafe",
                                    "friends",
                                    "saved",
                                    "open",
                                )
                            }
                        )
                        counts[ix, g, b, k]["partyDead"] += obs["dead"]
            repeats = {}
            for (item, baseline, candidate), (received, a, b, common) in zip(
                repeated.pairs(visits), rolls, strict=True
            ):
                i, _h, g, method = item
                require(item == received, "unmatched return")
                left, before = verify_round.inspect(baseline[1][:2], a, slot)
                right, after = verify_round.inspect(candidate[1][:2], b, slot)
                require(
                    len(common) == repeated.N * int(bool(before and after))
                    and all(n > 0 and len(d) == 64 for n, d in common),
                    "paired events missing",
                )
                repeats[i, g, method] = (left, right, len(a[0]) + len(b[0]))
            for (i, g, k), v in observed.items():
                if k == "base":
                    continue
                reference = observed[i, g, "base"]
                diff = v["first"] - reference["first"]
                zero = [0] * repeated.N
                left, right, branch = repeats.get((i, g, k), (zero, zero, 0))
                require(
                    right[0] - left[0] == v["finish"] - reference["finish"],
                    "missing reroll",
                )
                if diff or left != right:
                    witness.append(
                        {
                            "seed": seed,
                            "grid": g,
                            "policy": k,
                            "people": diff,
                            "orig": right[0] - left[0],
                            "before8": sum(left),
                            "after8": sum(right),
                            "rankEligible": False,
                        }
                    )
                for m in repeated.replay.STEPS:
                    delta = sum(right[:m]) - sum(left[:m])
                    for batch in ("all", "ab"[j // 286]):
                        compare[i, g, batch, k, m].update(
                            n=1,
                            rescue=diff,
                            finish=delta,
                            change12=diff * m + 9 * delta,
                            live=branch * m // repeated.N,
                            before=sum(left[:m]),
                            after=sum(right[:m]),
                        )
        require(not fresh.read(1), "surplus trial")
        samples, _ = json.loads(next(archive))
        require(
            all(x[0][3] for x in samples) and not archive.read(1), "partial control"
        )
    totals = []
    for (ix, g, b, arm), t in sorted(counts.items()):
        baseline = counts[ix, g, b, "base"]
        if arm in ("bear", "ward"):
            require(
                not t["opportunity"] and not t["changed"], "must continue affected day"
            )
            for field in (
                "arrived",
                "finish",
                "selfSafe",
                "friends",
                "saved",
                "open",
                "partyDead",
            ):
                t[field] = baseline[field]
        require(
            t["n"] == (572 if b == "all" else 286)
            and t["first"] + t["dead"] + t["unknown"] == 3 * t["n"]
            and t["saved"] + t["partyDead"] + t["open"] == 4 * t["n"]
            and t["first"] - baseline["first"] == t["plus"] - t["minus"],
            "wrong panel",
        )
        totals.append(
            dict(identity=chosen[ix], grid=g, batch=b, arm=arm, **t, rankEligible=False)
        )
    changes = []
    for (ix, g, b, k, m), t in sorted(compare.items()):
        require(
            t["change12"] == m * t["rescue"] + 9 * t["finish"]
            and t["n"] == counts[ix, g, b, k]["n"],
            "lost target",
        )
        changes.append(
            dict(
                identity=chosen[ix],
                grid=g,
                batch=b,
                arm=k,
                repeat=m,
                **t,
                denominator=12 * m * t["n"],
                rankEligible=False,
            )
        )
    return {"effort": totals, "stability": changes, "cases": witness}


def meta(folder):
    return {
        "rankEligible": False,
        "inputs": repeated.stamp(),
        "source": sha((old.PUBLIC / old.TAPE).read_bytes()),
        "review": sha(Path(__file__).read_bytes()),
        "history": sha((folder / TAPE).read_bytes()),
    }


def publish(road, station, play, out):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "external",
    )
    require(
        json.loads((road / "inputs.txt").read_bytes())
        == repeated.route.signature()[1:3]
        and json.loads((station / "inputs.txt").read_bytes())
        == repeated.route.signature()
        and json.loads((play / "inputs.txt").read_bytes()) == repeated.stamp(),
        "changed exercise",
    )
    out.mkdir()
    with lzma.open(out / TAPE, "wb", preset=4) as f:
        for j in range(572):
            a, b, c = [
                json.loads((root / f"{j}.json").read_bytes())
                for root in (road, station, play)
            ]
            require(a[:2] == b[:2] == c[:2], "wrong party")
            f.write(encode([*a, b[2], c[2]]) + b"\n")
    items = evaluate(out)
    (out / "evidence.json").write_bytes(
        encode(
            meta(out) | {"tables": [save(out, k, rows) for k, rows in items.items()]}
        )
        + b"\n"
    )


def verify(folder=PUBLIC):
    state = json.loads((folder / "evidence.json").read_bytes())
    files = state.pop("tables")
    require(state == meta(folder), "wrong edition")
    for (k, v), (name, n, pin) in zip(evaluate(folder).items(), files, strict=True):
        require(
            k + ".csv" == name
            and n == len(v)
            and sha((folder / name).read_bytes()) == pin
            and data(folder / name)
            == [{j: str(z) for j, z in row.items()} for row in v],
            "incorrect certificate",
        )
    return sum(x[1] for x in files)


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 4:
        publish(*args)
    else:
        print(verify(*args))
