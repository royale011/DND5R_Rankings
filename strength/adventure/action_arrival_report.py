"""One paid recovery at a time. Contrast the same build, not a newly drawn party."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from pathlib import Path

from strength.adventure import shared_actions_report as prior
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode

if __package__:
    from . import action_arrival as play
else:
    import action_arrival as play

PUBLIC = ROOT / "docs/work-notes/action-arrival-20261226"
TAPE = "missions.jsonl.xz"


def recover(name, ledger):
    start, entry, active, elapsed, prayer, end, uses, hp, tick, metabolism, paid = (
        ledger
    )
    label = play.bridge.abilities.PACKAGES[name]
    monk = name.startswith("Monk/")
    bound = [
        13 * int(monk),
        10 * int(label == "Soulknife"),
        3 * int(label == "Conquest"),
    ]
    require(
        all(
            type(q) is int and 0 <= q <= cap
            for v in (start, entry, end)
            for q, cap in zip(v, bound, strict=True)
        )
        and len(paid) == 3
        and all(type(q) is int and q >= 0 for q in paid)
        and set(uses) <= set(play.bridge.TRACK)
        and hp >= 0
        and min(tick, elapsed) > 0
        and prayer in (0, 1)
        and metabolism in (0, 1)
        and (not (prayer or metabolism) or active),
        "bad handoff",
    )
    expected = start[:]
    if prayer:
        expected[0] = bound[0]
        for j in (1, 2):
            expected[j] = min(bound[j], start[j] + 1)
    require(
        entry == expected and (not metabolism or monk and not prayer and entry[0] < 13),
        "unconfirmed recovery",
    )
    refresh = (13 - entry[0]) * metabolism
    require(
        all(entry[j] + (refresh if j == 0 else 0) == end[j] + paid[j] for j in range(3))
        and paid[0] >= uses.get("mastery", 0) + uses.get("attune", 0)
        and paid[1] == uses.get("spentPsi", 0)
        and paid[2] == uses.get("guided", 0),
        "resource discrepancy",
    )
    return Counter(
        present=int(active),
        prayer=prayer,
        renew=metabolism,
        used=int(bool(uses)),
        startFocus=start[0],
        focusByRest=entry[0] - start[0],
        byInitiative=refresh,
        paidFocus=paid[0],
        leftFocus=end[0],
        soulRest=entry[1] - start[1],
        psi=paid[1],
        channelRest=entry[2] - start[2],
        guided=paid[2],
        repeated=uses.get("mastery", 0),
    )


def compute(folder):
    tally = defaultdict(Counter)
    changes = []
    with (
        lzma.open(prior.PUBLIC / prior.TAPE) as road,
        lzma.open(folder / TAPE) as stream,
    ):
        next(road)
        for j, (seed, seats, _trio) in enumerate(play.pilot.draws()):
            old, holder, _orig, starts, *_rest = json.loads(next(road))
            n, s, records = json.loads(next(stream))
            require(
                seed == n == old and s == holder == seats.index(0),
                "different initial conditions",
            )
            for (i, h, options), (index, name, hand, initial) in zip(
                records, starts, strict=True
            ):
                require(i == index and h == hand, "different build")
                score = {}
                for k, (label, lanes, before) in enumerate(
                    zip(play.VARIANTS, options, initial, strict=True)
                ):
                    for (grid, raw, ledger), expected in zip(
                        lanes, before[0][1], strict=True
                    ):
                        require(
                            grid == expected[0] and raw[0] == expected[3], "lost road"
                        )
                        e = play.day.assess(*raw[:2], s)
                        if raw[1] is not None:
                            play.day.contact(raw, e, "respond")
                        require(
                            bool(ledger) == bool(k and e["arrived"]),
                            "unsupported visit",
                        )
                        z = Counter(
                            {
                                kw: e[kw]
                                for kw in (
                                    "first",
                                    "arrived",
                                    "finish",
                                    "selfSafe",
                                    "friends",
                                    "saved",
                                    "dead",
                                    "open",
                                )
                            }
                        )
                        z["n"] = 1
                        if ledger:
                            z.update(recover(name, ledger))
                        if not k:
                            score[grid] = z
                        other = score[grid]
                        a = z["first"] - other["first"]
                        b = z["finish"] - other["finish"]
                        z.update(
                            gain=max(0, b),
                            lost=max(0, -b),
                            netRescue=a,
                            delta12=a + 9 * b,
                            ownChange=z["selfSafe"] - other["selfSafe"],
                            otherChange=z["friends"] - other["friends"],
                        )
                        if b:
                            changes.append(
                                {
                                    "seed": seed,
                                    "grid": grid,
                                    "identity": name,
                                    "people": a,
                                    "delivered": b,
                                    "safe": z["saved"] - other["saved"],
                                    "dead": z["dead"] - other["dead"],
                                    "rankEligible": False,
                                }
                            )
                        for batch in ("ab"[j // 286], "all"):
                            tally[name, grid, label, batch].update(z)
        require(not stream.read(1) and not road.read(1), "incomplete evidence")
    seen = {
        (t["identity"], t["grid"], t["open"]): int(t["road"])
        for t in data(prior.PUBLIC / "replay.csv")
        if t["role"] == "same"
    }
    fields = sorted(set().union(*tally.values()))
    details = []
    for (k, g, arm, b), v in sorted(tally.items()):
        require(
            v["n"] == (572 if b == "all" else 286)
            and (b != "all" or v["first"] == seen[k, g, str(int(arm == "enabled"))])
            and v["saved"] == v["selfSafe"] + v["friends"]
            and v["saved"] + v["dead"] + v["open"] == 4 * v["n"]
            and v["startFocus"] + v["focusByRest"] + v["byInitiative"]
            == v["paidFocus"] + v["leftFocus"]
            and v["delta12"] == v["netRescue"] + 9 * (v["gain"] - v["lost"]),
            "conditional total",
        )
        details.append(
            dict(
                identity=k,
                grid=g,
                arm=arm,
                batch=b,
                **{x: v[x] for x in fields},
                rankEligible=False,
            )
        )
    require(len(details) == 132, "missing comparison")
    return {"cases": changes, "groups": details}


def meta(folder):
    return {
        "rankEligible": False,
        "code": play.stamp(),
        "verification": sha(Path(__file__).read_bytes()),
        "trace": sha((folder / TAPE).read_bytes()),
        "earlier": sha((prior.PUBLIC / "evidence.json").read_bytes()),
    }


def publish(src, out):
    require(
        not out.exists()
        and not out.resolve().is_relative_to(ROOT.resolve())
        and (src / "inputs.txt").read_bytes() == encode(play.stamp()),
        "unverified controller",
    )
    out.mkdir()
    with lzma.open(out / TAPE, "wb", preset=4) as f:
        for j in range(572):
            f.write((src / f"{j}.json").read_bytes() + b"\n")
    tables = compute(out)
    (out / "evidence.json").write_bytes(
        encode(meta(out) | {"tables": [save(out, k, v) for k, v in tables.items()]})
        + b"\n"
    )


def verify(folder=PUBLIC):
    state = json.loads((folder / "evidence.json").read_bytes())
    indices = state.pop("tables")
    require(encode(state) == encode(meta(folder)), "program changed")
    for (k, v), (name, n, h) in zip(compute(folder).items(), indices, strict=True):
        require(
            name == k + ".csv"
            and n == len(v)
            and sha((folder / name).read_bytes()) == h
            and data(folder / name) == [{i: str(x) for i, x in t.items()} for t in v],
            "incorrect report",
        )
    return sum(t[1] for t in indices)


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 2:
        publish(*args)
    else:
        print(verify(*args))
