"""Match each previously committed choice against signed physical branches. No further simulation."""

import gzip
import json
import resource
import sys
import tarfile
from collections import Counter, defaultdict
from pathlib import Path
from time import perf_counter_ns

import choice
from before import PUBLIC, read
from compare import paid, physical
from source import GRIDS, inputs

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode

SEAL = "e6eda3c006d05fe23f1f335dda63d62f4bfb35ecf24f570aafbdf4bc85a4d2c1"
GROUPS = ("through", "outside", "unknown", "dead")
LABELS = ("fast", "chosen")


def fastest(v):
    original = sorted(range(4), key=lambda i: (-v["view"][i][6], -v["view"][i][0]))

    def rank(actor):
        hp, _, pace, dash, wall, climb, wisdom, _ = v["view"][actor]
        return (pace * (1 + dash), wall, climb, hp, wisdom)

    q = max(original, key=rank)
    require(original == v["base"] and q == v["quick"], "reference changed")
    return [q, q, int(q != v["key"])]


def classify(mask, index):
    out, hp, stable, dead, portal, absent = mask
    bit = 1 << index
    if dead & bit:
        return "dead"
    if portal & bit:
        require(hp & bit and out & bit, "unresolved gate")
        return "through"
    if out & bit and (hp | stable) & bit:
        return "outside"
    return "unknown"


def bill(view, plan, item, seat):
    z = paid(view, plan, item, seat)
    x, mask, hand, _, tick, ledger = item
    start, casts, end = ledger
    costs = []
    measures = Counter(z)
    measures["fee"] = plan[2]
    measures["touched"] = int(x[17] == plan[1] + 1)
    measures["time"] = tick - view["at"]
    for i, ((stock, previous), (left, used)) in enumerate(zip(start, end, strict=True)):
        tag = classify(mask, i)
        count = used - previous
        require(
            len(stock) == len(left)
            and count == sum(stock) - sum(left)
            and count == sum(c[1] == i for c in casts)
            and count >= 0,
            "payment",
        )
        measures[tag + "People"] += 1
        measures[tag + "Used"] += count
        measures[tag + "Left"] += sum(left)
        measures[tag + "Total"] += used
        measures["after"] += count
        costs.append([tag, stock, left, previous, used])
    require(
        sum(measures[k + "Total"] for k in GROUPS) == z["slots"]
        and measures["throughPeople"] + measures["outsidePeople"] == z["safe"]
        and measures["unknownPeople"] == z["open"]
        and measures["deadPeople"] == z["dead"],
        "unidentified account",
    )
    return dict(
        plan=plan,
        receipt=digest(physical(item)),
        values=measures,
        people=costs,
        actual=x[17] - 1,
        clock=[hand[0], hand[1], tick],
        mask=mask,
        casts=casts,
    )


def pair(fast, new):
    a, b = Counter(fast["values"]), Counter(new["values"])
    diff = b["delivered"] - a["delivered"]
    z = Counter(
        starts=1,
        more=int(diff > 0),
        less=int(diff < 0),
        sameAssignment=int(fast["plan"] == new["plan"]),
        otherCarrier=int(fast["plan"][0] != new["plan"][0]),
        otherFirst=int(fast["plan"][1] != new["plan"][1]),
        split=int(new["plan"][0] != new["plan"][1]),
        kept=int(not new["plan"][2]),
    )
    for x, y in zip(fast["people"], new["people"], strict=True):
        z["people:" + x[0] + "->" + y[0]] += 1
        if x[0] != y[0]:
            continue
        require(x[1] == y[1] and x[3] == y[3], "different holdings")
        key = x[0] + "Both"
        z[key] += 1
        z[key + "Delta"] += sum(y[2]) - sum(x[2])
        z[key + "Changed"] += int(y[2] != x[2])
    for k in set(a) | set(b):
        if a[k] != b[k]:
            z[k + "Changed"] += 1
            z[k + "Delta"] += b[k] - a[k]
    return z


def read_selection(folder):
    manifest = folder / "selected.json"
    s = read(manifest)
    here = Path(__file__).parent
    require(
        choice.pin(manifest) == SEAL
        and choice.pin(here / "plan.md") == s["plan"]
        and choice.pin(Path(choice.__file__)) == s["choice"]
        and not s["eligible"]
        and choice.pin(folder / "seen.json") == s["observations"],
        "rules or choices changed",
    )
    jobs = read(folder / "seen.json")
    docs = read(folder / "source.json")
    result = {}
    for data, proof, decision in zip(jobs, docs, s["entries"], strict=True):
        j, i, num, g, extra = proof
        require(
            digest(choice.choose(*choice.parse(data))) == digest(decision),
            "unstable choice",
        )
        result[j, g] = (i, num, extra, data, decision)
    require(len(result) == 156, "different number of choices")
    return result


def validate_state(extra, data, view):
    require(
        extra["payer"] == view["payer"]
        and extra["at"] == view["at"]
        and data["current"] == view["key"],
        "changed current holder",
    )
    for i, h in data["people"]:
        old = view["view"][i]
        a = extra["details"][i]
        require(
            [
                h["hp"],
                h["maximum"],
                h["speed"],
                h["bonus_dash"],
                h["wall"],
                h["climb"],
                a["wisdom"],
                h["inspired"],
            ]
            == old
            and a["slots"] == view["resources"][i][2]
            and h["transport"] == (i in view["teleport"])
            and h["reroll"] == bool(a["rerolls"])
            and h["approach"] == view["route"][0][i][1]
            and h["side"] == view["route"][0][i][0],
            "missing observations",
        )


def verify(archive, original, folder, out):
    t = perf_counter_ns()
    pending = read_selection(folder)
    prior = json.loads(gzip.decompress((PUBLIC / "cases.json.gz").read_bytes()))
    trial = read(PUBLIC / "trial.json")
    require(
        trial["checked"] == digest(prior) and not trial["eligible"],
        "unverified experiment",
    )
    previous = {j: r for j, *r in prior}
    rows = []
    counter = []
    by = defaultdict(Counter)
    with tarfile.open(archive, "r:") as tar:

        def raw(name):
            return tar.extractfile("life/picksearch/live3/" + name).read()

        meta = json.loads(raw("paid.json"))
        require(
            meta["selection"] == trial["selection"] and not meta["eligible"],
            "other sample",
        )
        signed = dict(meta["receipts"])
        for j, case, inputs_ in inputs(original):
            if j not in signed:
                continue
            full = json.loads(gzip.decompress(raw(f"{j}.gz")))
            i, num, trio, sides = previous.pop(j)
            require(
                digest(full) == signed.pop(j)
                and full[:4] == [j, i, num, case]
                and trio == case[2],
                "other crew",
            )
            for k, g in enumerate(GRIDS):
                hand, profile, extras, data, (new, rank) = pending.pop((j, g))
                record = next(q for q in inputs_ if q[:2] == [i, g])
                opening, common, table = full[4 + k]
                require(
                    i == hand
                    and profile == num == record[2]
                    and extras["entry"] == record[3] == opening
                    and extras["frozen"] == common == record[5],
                    "different world",
                )
                screen = record[-2]
                validate_state(extras, data, screen)
                primary = fastest(screen)
                outcomes = {}
                for (plan, item, _), published in zip(
                    table, sides[g]["choices"], strict=True
                ):
                    row = bill(screen, plan, item, case[1].index(0))
                    require(
                        row["receipt"] == published[3]
                        and published[0] == plan
                        and all(row["values"][a] == b for a, b in published[2].items())
                        and row["mask"] == published[-1]
                        and item[0][17:19] == published[-2],
                        "other receipt",
                    )
                    outcomes[tuple(plan)] = row
                require(
                    len(outcomes) == 16
                    and set(outcomes) == set(map(tuple, data["offers"])),
                    "plan set",
                )
                fast = outcomes[tuple(primary)]
                proposal = outcomes[tuple(new)]
                require(
                    fast["receipt"] == digest(physical(record[-1]["fast"])),
                    "not the actual benchmark",
                )
                stats = pair(fast, proposal)
                possible = any(o["values"]["delivered"] for o in outcomes.values())
                stats["exists"] = int(possible)
                stats["notSelected"] = int(
                    possible and not proposal["values"]["delivered"]
                )
                people, rope, depth, opts = choice.parse(data)
                all_ranks = choice.priorities(people, rope, depth, opts)
                alternative = all_ranks[tuple(primary)]
                explanation = next(
                    (
                        key
                        for key, x, y in zip(
                            choice.CRITERIA, rank, alternative, strict=True
                        )
                        if x != y
                    ),
                    "same",
                )
                stats["why:" + explanation] += 1
                for part in (str(1 + j // 286), "all"):
                    by[g, part, "pair"].update(stats)
                    for tag, b in zip(LABELS, (fast, proposal), strict=True):
                        by[g, part, tag].update(b["values"])
                rows.append(
                    dict(
                        index=j,
                        seat=i,
                        profile=num,
                        mode=g,
                        inputs=data,
                        source=extras,
                        firstDifference=explanation,
                        fast=fast,
                        chosen=proposal,
                        exists=possible,
                        ranks=[alternative, rank],
                    )
                )
                if (j, i) == (238, 34):
                    counter.append([j, g, list(outcomes.values())])
                elif (j, i, g) == (156, 22, "square"):
                    counter.append([j, g, [outcomes[(0, 0, 1)], outcomes[(0, 3, 1)]]])
    require(
        not signed
        and not pending
        and not previous
        and len(rows) == 156
        and len(counter) == 3,
        "incomplete",
    )
    tables = [[g, b, s, totals] for (g, b, s), totals in sorted(by.items())]
    result = dict(
        eligible=False,
        precommit=SEAL,
        origin=digest(prior),
        checked=2496,
        pairs=digest(rows),
        examples=digest(counter),
        criteria=choice.CRITERIA,
        totals=tables,
    )
    out.mkdir()
    (out / "individual.json.gz").write_bytes(gzip.compress(encode(rows), mtime=0))
    (out / "contrasts.json").write_bytes(encode(counter))
    (out / "comparison.json").write_bytes(encode(result))
    require(
        digest(json.loads(gzip.decompress((out / "individual.json.gz").read_bytes())))
        == result["pairs"]
        and digest(read(out / "contrasts.json")) == result["examples"]
        and digest(read(out / "comparison.json")) == digest(result),
        "readback mismatch",
    )
    for g in GRIDS:
        print(
            g,
            [by[g, "all", key]["delivered"] for key in LABELS],
            by[g, "all", "pair"]["more"],
            by[g, "all", "pair"]["less"],
        )
    print(
        digest(result),
        perf_counter_ns() - t,
        resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    )


if __name__ == "__main__":
    verify(*(Path(x) for x in sys.argv[1:]))
