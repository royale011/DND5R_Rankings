"""Compare the same firearm at two preferred distances. Without training is a paid control."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path

from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode

if __package__:
    from . import paired_loadouts as earlier
    from . import point_blank as action
else:
    import paired_loadouts as earlier
    import point_blank as action

PUBLIC = ROOT / "docs/work-notes/close-training-20261226"
TAPE = "engagements.jsonl.xz"
OPTIONS = tuple(product(earlier.RULERS, action.control.VIEWS))


def difference(a, b):
    return Counter(gain=int(a and not b), loss=int(b and not a))


def compute(folder, prior):
    overall = defaultdict(Counter)
    delta = defaultdict(Counter)
    with lzma.open(prior / earlier.TAPE) as first, lzma.open(folder / TAPE) as tape:
        subjects = json.loads(next(first))
        [token] = [
            options[0][1] for name, _arm, options in subjects if name == action.base
        ]
        gun = [
            int(v["index"])
            for v in data(earlier.companion_report.PUBLIC / "gear.csv")
            if v["arm"] == "ordinary" and v["identity"] == action.base
        ]
        require(len(gun) == 1, "different reference")
        for j, (number, order, _) in enumerate(action.control.pilot.draws()):
            _, (ref, position, road) = json.loads(next(first))
            seed, hero, all_runs = json.loads(next(tape))
            require(
                seed == number == ref and position == hero == order.index(0),
                "missing seat",
            )
            [start] = [v for ix, h, v in road if ix == gun[0] and h == 0]
            parties = {}
            for plan, (sig, runs) in zip(action.PLANS, all_runs, strict=True):
                require(sig == token, "different physical kit")
                name, policy = plan
                for n, ((grid, pace), row) in enumerate(
                    zip(OPTIONS, runs, strict=True)
                ):
                    body, history, approach = row
                    if plan == action.PLANS[0]:
                        expect = start[n // 2][n % 2]
                        require(
                            expect[1] == body and expect[3] == approach,
                            "observer changed battle",
                        )
                    if name == action.pistol and policy != "trained":
                        require(
                            row == parties[action.base, policy, grid, pace],
                            "unpriced ability",
                        )
                    parties[name, policy, grid, pace] = row
                    (end, fast), cost = earlier.inspect(body, "Revolver")
                    used = Counter(dict(zip(action.KEYS, history, strict=True)))
                    require(
                        cost["fired"] == used["shots"]
                        and cost["close"] == used["knife"]
                        and 0 <= used["trained"] <= used["shots"] - used["far"]
                        and (policy == "trained" or not used["trained"])
                        and (policy != "knife" or not used["pointBlank"])
                        and used["heroHits"] <= used["heroTargets"]
                        and used["allyHits"] <= used["allyTargets"],
                        "inconsistent arm",
                    )
                    for batch in ("all", "a" if j < 286 else "b"):
                        x = overall[grid, name, policy, pace, batch]
                        x.update(
                            n=1,
                            finish=end["delivered"],
                            fast=fast["delivered"],
                            death=end["heroDead"],
                            others=end["dead"] - end["heroDead"],
                            out=end["heroOut"],
                            teammates=end["crossed"] - end["heroOut"],
                            held=approach[1],
                            reload=cost["reload"],
                            **used,
                        )
            col = action.control.mission.engine.OUTPUT.index("delivered")
            for grid, pace in OPTIONS:
                untrained = parties[action.pistol, "fire", grid, pace]
                trained = parties[action.pistol, "trained", grid, pace]
                knife = parties[action.pistol, "knife", grid, pace]
                for k, a, b in (
                    ("weapon", untrained, knife),
                    ("training", trained, untrained),
                ):
                    v = delta[grid, pace, k]
                    v.update(difference(a[0][0][0][col], b[0][0][0][col]))
                    v.update(n=1, changed=int(a[0] != b[0]))
        require(not tape.read(1) and not first.read(1), "extra seed")
    require(
        len(overall) == 60
        and len(delta) == 8
        and all(x["n"] == 572 for x in delta.values()),
        "other count",
    )
    return {
        "situations": [
            dict(
                grid=g,
                identity=name,
                policy=a,
                pace=t,
                batch=b,
                **x,
                rankEligible=False,
            )
            for (g, name, a, t, b), x in sorted(overall.items())
        ],
        "changes": [
            dict(grid=g, pace=t, choice=a, **x, rankEligible=False)
            for (g, t, a), x in sorted(delta.items())
        ],
    }


def meta(folder, prior):
    return {
        "rankEligible": False,
        "sources": action.stamp(),
        "previous": sha((prior / "evidence.json").read_bytes()),
        "archive": sha((folder / TAPE).read_bytes()),
        "validator": sha(Path(__file__).read_bytes()),
    }


def publish(src, prior, out):
    require(
        not out.exists()
        and not out.resolve().is_relative_to(ROOT.resolve())
        and (src / "inputs.txt").read_bytes() == encode(action.stamp()),
        "wrong trial",
    )
    out.mkdir()
    with lzma.open(out / TAPE, "wb", preset=4) as f:
        for i in range(572):
            f.write((src / f"{i}.json").read_bytes() + b"\n")
    items = compute(out, prior)
    (out / "evidence.json").write_bytes(
        encode(
            meta(out, prior) | {"tables": [save(out, k, v) for k, v in items.items()]}
        )
        + b"\n"
    )


def verify(folder=PUBLIC, prior=earlier.PUBLIC):
    head = json.loads((folder / "evidence.json").read_bytes())
    tables = head.pop("tables")
    require(encode(head) == encode(meta(folder, prior)), "wrong coverage")
    for (k, items), (name, n, h) in zip(
        compute(folder, prior).items(), tables, strict=True
    ):
        require(
            name == k + ".csv"
            and n == len(items)
            and h == sha((folder / name).read_bytes())
            and data(folder / name)
            == [{k: str(v) for k, v in x.items()} for x in items],
            "wrong receipts",
        )
    return sum(row[1] for row in tables)


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 3:
        publish(*args)
    else:
        print(verify(*args))
