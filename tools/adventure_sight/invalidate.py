"""Switch to a new trace when a previously omitted option can be consulted."""

import lzma
import sys
from pathlib import Path

import batch
import bench
import continuation as con
import dependencies
import handoff
import openings
import play
import receipts

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.storage import checksum

VERIFIED = "180ba4e9d5b8b32c6acb8cecefcd7eb7c616705c1aee2834f0411f8c0021c63b"


def decision(edition, side, anchor, target, trace, *, opening=None):
    """An incomplete, foreign or newly consulted scope always runs separately."""
    # A known complete observation, including the empty list, differs from
    # a missing observation. Any new role, card, assignment, or earlier
    # branch outside the approved query set gets a separate run.
    if edition != VERIFIED or side not in ("mage", "scout"):
        return "unknown"
    if (
        not isinstance(trace, dict)
        or not isinstance(opening, int)
        or opening not in range(500, 516)
        or trace.get("opening") != opening
        or type(anchor) is not tuple
        or type(target) is not tuple
        or len(anchor) != 4
        or len(target) != 4
        or trace.get("side") != side
        or trace.get("anchor") != anchor
    ):
        return "other"
    if (
        anchor[0] not in ((0, 1, 3) if side == "mage" else (0,))
        or anchor[2:] != (0, 0)
        or {anchor[1], target[1]} != {0, 1}
        or anchor[:1] + anchor[2:] != target[:1] + target[2:]
    ):
        return "other"
    if trace.get("final") is not True or not isinstance(trace.get("reads"), list):
        return "absent"
    if trace["reads"]:
        return "new-read"
    return "restore"


def source_contract(src, j):
    source = dependencies.cards(j, "3A")
    candidates = dependencies.compile_cards(source, "3A")
    con.eligibility([v[1] for v in candidates["Cleric"]], "3A")
    code = bench.load(src / "setup.json")
    folder = src / next(iter(code["units"].values()))
    require(
        source == bench.load(folder / "packet.json")["selections"], "different roles"
    )
    return checksum(src / "setup.json")


def output(z, owner=None):
    r = z["value"]
    s = r["record"]
    team = z["identity"]
    labels = z["labels"]
    if owner:
        team = [list(line) for line in team]
        card, note = owner
        require(
            team[1][:2] == card[:2]
            and note[0] == card[0]
            and all(len(values) == 1 for _, values in labels),
            "recipient changed",
        )
        team[1] = [*card, *team[1][3:]]
        labels = [[k, [note[1]] if k == card[0] else v] for k, v in labels]
    return [
        z["entry"],
        z["id"],
        z["policy"],
        z["duty"],
        team,
        labels,
        r["q"],
        r["journal"],
        s["report"]["actors"],
        s["treatment"]["fees"],
        r["probe"],
        r["checks"],
        receipts.road_value(s),
    ]


def reduce_trace(z):
    v = z["value"]
    s = v["record"]
    prob = z["duty"]
    pay = [t for t in s["treatment"]["fees"] if t[2] == "Fireball"]
    return [
        z["entry"],
        z["id"],
        digest(output(z)),
        prob,
        pay,
        receipts.road_value(s),
        s["report"]["actors"][1][1:4],
        s["report"]["actors"][1][4],
        v["q"]["q"]["seed"],
    ]


def trial(j, f, src, side, base, independent, dest):
    # Work allocation is complete before opening any control results.
    token = source_contract(src, j)
    inputs, _ = con.entry(f, src, dest / "entry", "Cleric")
    first = [(ids, h) for ids, h in handoff.units(side) if h[1] == base]
    args = {"ACT0": side}
    bench.execute(f, src, dest / "leaders", "3A", "Cleric", first, per=2, options=args)
    instructions = []
    later = []
    for ids, h in first:
        for i in ids:
            anchor = play.data(batch.file(dest / "leaders", i, h))
            target = (h[0], 1 - base, 0, 0)
            duty = anchor["duty"]
            stamp = {
                "side": side,
                "opening": i,
                "anchor": h,
                "reads": duty.get("read"),
                "final": True,
            }
            choice = decision(token, side, h, target, stamp, opening=i)
            instructions.append((i, h, target, choice))
            if choice != "restore":
                later.append(((i,), target))
    if later:
        bench.execute(
            f, src, dest / "separate", "3A", "Cleric", later, per=1, options=args
        )
    log = []
    for i, h, t, choice in instructions:
        a = play.data(batch.file(dest / "leaders", i, h))
        if choice == "restore":
            owner = openings.own(inputs, i, (0, t[1], 0, 0))[1]
            observed = output(a, owner)
        else:
            observed = output(play.data(batch.file(dest / "separate", i, t)))
        # The closed control runner retains the independent character and its own
        # source authorization. None of its choices were consulted above.
        control = play.data(batch.file(independent, i, t))
        own = play.data(batch.file(independent, i, h))
        require(
            a == own and observed == output(control), ("incorrect return", i, h, choice)
        )
        require(a["entry"] == control["entry"], "first encounter already changed")
        log.append(
            [i, h, t, choice, reduce_trace(a), reduce_trace(control), digest(observed)]
        )
    print(
        side,
        base,
        len(first) * 2,
        len(later),
        sum(r[4][1] != r[5][1] for r in log),
        flush=True,
    )
    return log


def run(j, cache, src, dest):
    batch.check(dest)
    dest.mkdir()
    reports = {}
    for side, folder in (("mage", "t4"), ("scout", "sentry")):
        for c in (0, 1):
            out = dest / (side + str(c))
            out.mkdir()
            reports[out.name] = trial(j, cache, src, side, c, j / folder, out)
    (dest / "requests.xz").write_bytes(lzma.compress(encode(reports), preset=1))
    print("complete")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
