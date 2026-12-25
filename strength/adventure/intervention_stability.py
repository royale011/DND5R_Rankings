"""Diagnose reversals on shared eligible openings without ranking or reweighting them."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from pathlib import Path

from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode

if __package__:
    from . import intervention_trials as live
else:
    import intervention_trials as live

report = live.scored.report
day = live.day
N = live.STEPS[-1]
PUBLIC = ROOT / "docs/work-notes/intervention-stability-20261226"
TAPE = "station.jsonl.xz"


def status(s):
    tick, people, patrol, when, entered, escorts, courier, bottles = s
    require(
        0 < tick <= when
        and len(people) == len(entered) == 4
        and len(patrol) == 3
        and courier in range(4)
        and set(escorts) <= set(day.CURRENT.targets)
        and len(escorts) == len(set(escorts))
        and entered[courier][1],
        "invalid carrier",
    )

    def units(team):
        require([q[0] for q in team] == [0, 1, 2, 3], "missing traveler")
        for _i, on, (
            hp,
            maximum,
            dead,
            _stable,
            _temp,
            _ward,
            _spent,
            slots,
            _stock,
        ) in team:
            require(
                on in (0, 1)
                and 0 <= hp <= maximum
                and not (dead and hp)
                and all(c >= 0 for c in slots),
                "injury or slot",
            )
        return [
            sum(p[2][0] for p in team if p[1]),
            sum(sum(p[2][7]) for p in team if p[1]),
        ]

    return [
        tick,
        *units(people),
        when,
        *units(entered),
        sum(x[1] for x in entered),
        len(escorts),
        courier,
        sum(bottles),
    ]


def inspect(value, trace, slot):
    verify = day.assess(*value, slot)
    details, entry = trace
    if not verify["arrived"]:
        require(
            not details and entry is None and not verify["finish"],
            "fort before arrival",
        )
        return [0] * N, None
    require(len(details) == N and details[0][:2] == value, "lost original")
    seen = []
    for end in details:
        cur = day.assess(*end[:2], slot)
        require(end[0] == value[0] and cur["arrived"], "changed road")
        day.contact(end, cur, "respond")
        seen.append(cur["finish"])
    return seen, status(entry)


def values(group, rows):
    outcomes = {}
    diagnostics = []
    for (item, _pay, before, after), (tag, a, b, common) in zip(
        group[2], rows, strict=True
    ):
        require(item == tag, "different opportunity")
        i, _, g, _, _, _ = item
        first, earlier = inspect(before, a, group[1][1].index(0))
        last, later = inspect(after, b, group[1][1].index(0))
        same = bool(earlier and later)
        require(
            len(common) == N * int(same)
            and all(
                0 < both <= min(x, y) and len(pin) == 64 for x, y, both, pin in common
            ),
            "unpaired rolls",
        )
        key = (i, g)
        require(key not in outcomes, "duplicate weight")
        shift = tuple(y - x for x, y in zip(first, last, strict=True))
        change = after[0][0].bit_count() - before[0][0].bit_count()
        outcomes[key] = (change, shift)
        if not (earlier or later):
            continue
        diagnostics.append(
            {
                "seed": group[1][0],
                "grid": g,
                "index": i,
                "before": int(bool(earlier)),
                "after": int(bool(later)),
                "first": change,
                "oldHand": first[0],
                "newHand": last[0],
                "before8": sum(first),
                "after8": sum(last),
                "commonDice": sum(x[2] for x in common),
                **{
                    name: (v - u if same else "")
                    for name, u, v in zip(
                        (
                            "roadTurns",
                            "roadHP",
                            "roadSlots",
                            "arrivalTurn",
                            "arrivalHP",
                            "arrivalSlots",
                            "present",
                            "patrol",
                            "courierIndex",
                            "bottles",
                        ),
                        earlier or [0] * 10,
                        later or [0] * 10,
                        strict=True,
                    )
                },
                "changedState": int(same and a[1] != b[1]),
                "rankEligible": False,
            }
        )
    return outcomes, diagnostics


def totals(guide, base, folder):
    table = defaultdict(Counter)
    records = []
    extra = defaultdict(list)
    all_zero = (0, (0,) * N)
    with lzma.open(folder / TAPE) as src, lzma.open(guide / report.TAPE) as guide_data:
        for group in live.paired(guide, base):
            j, case, _ = group
            stamp, items = json.loads(next(src))
            seed, _, movement = json.loads(next(guide_data))
            require(seed == case[0] == stamp, "different scenario")
            dropped = {
                (i, g)
                for i, _, g, _who, logs in movement
                for name, act, *_ in logs
                if name == "cross" and act[0]
            }
            result, changed = values(group, items)
            records.extend(changed)
            require(not dropped.intersection(result), "unverified touch")
            for g in ("square", "alternating"):
                for i in range(41):
                    a, aa = result.get((i, g), all_zero)
                    b, bb = result.get((0, g), all_zero)
                    if (i, g) in dropped or (0, g) in dropped:
                        continue
                    for m in live.STEPS:
                        x, y = sum(aa[:m]), sum(bb[:m])
                        total = m * (a - b) + 9 * (x - y)
                        for batch in ("ab"[j // 286], "all"):
                            key = (g, batch, i, m)
                            table[key].update(
                                common=1,
                                mine=a,
                                ref=b,
                                ownHand=x,
                                refHand=y,
                                score=total,
                            )
                            if total:
                                extra[key].append((total, seed))
        require(not src.read(1) and not guide_data.read(1), "too many outcomes")
    rows = []
    for t in data(base / "day.csv"):
        if t["arm"] != "cross":
            continue
        g, b, i = t["grid"], t["batch"], int(t["index"])
        for m in live.STEPS:
            key = (g, b, i, m)
            c = table.pop(key)
            net = c["score"]
            road = c["mine"] - c["ref"]
            mine = c["mine"] * m + 9 * c["ownHand"]
            other = c["ref"] * m + 9 * c["refHand"]
            require(
                mine - other == net
                and c["common"] == int(t["common"])
                and road == int(t["paired_first"])
                and (
                    m > 1
                    or (net == int(t["paired_low"]) and mine == int(t["matched_low"]))
                )
                and (i or net == 0),
                "nonreproducible delta",
            )

            def sign(q):
                return (q > 0) - (q < 0)

            fragile = sum(sign(net - v) != sign(net) for v, _ in extra[key])
            rows.append(
                {
                    "grid": g,
                    "index": i,
                    "identity": t["identity"],
                    "batch": b,
                    "repeat": m,
                    "n": int(t["n"]),
                    "common": c["common"],
                    "matchedRescue": c["mine"],
                    "referenceRescue": c["ref"],
                    "roadNet": road,
                    "matchedHand": c["ownHand"],
                    "referenceHand": c["refHand"],
                    "matched12": mine,
                    "reference12": other,
                    "paired12": net,
                    "denominator": 12 * m * c["common"],
                    "opposed": int(mine * net < 0),
                    "roadOpposed": int(road * net < 0),
                    "sensitive": fragile,
                    "rankEligible": False,
                }
            )
    require(len(rows) == 984 and not table, "lost comparison")
    return {"net": rows, "arrival": records}


def record(guide, base, folder):
    return {
        "rankEligible": False,
        "inputs": live.pins(guide, base),
        "review": sha(Path(__file__).read_bytes()),
        "history": sha((folder / TAPE).read_bytes()),
    }


def publish(raw, guide, base, folder):
    require(
        not folder.exists() and not folder.resolve().is_relative_to(ROOT.resolve()),
        "external",
    )
    require(
        json.loads((raw / "inputs.txt").read_bytes()) == live.pins(guide, base),
        "inputs changed",
    )
    folder.mkdir()
    with lzma.open(folder / TAPE, "wb", preset=4) as dst:
        for seed, *_ in day.play.play.model.fresh():
            dst.write((raw / f"{seed}.json").read_bytes() + b"\n")
    tables = totals(guide, base, folder)
    stamps = [save(folder, k, v) for k, v in tables.items()]
    (folder / "evidence.json").write_bytes(
        encode(record(guide, base, folder) | {"files": stamps}) + b"\n"
    )


def verify(folder=PUBLIC, guide=report.PUBLIC, base=live.scored.PUBLIC):
    manifest = json.loads((folder / "evidence.json").read_bytes())
    indices = manifest.pop("files")
    require(manifest == record(guide, base, folder), "different input")
    tables = totals(guide, base, folder)
    for (k, rows), (name, n, pin) in zip(tables.items(), indices, strict=True):
        require(
            name == k + ".csv"
            and len(rows) == n
            and sha((folder / name).read_bytes()) == pin
            and data(folder / name)
            == [{k: str(v) for k, v in t.items()} for t in rows],
            "different test",
        )
    require(
        {p.name for p in folder.iterdir()}
        == {TAPE, "evidence.json", "net.csv", "arrival.csv"},
        "unknown files",
    )
    return len(tables["net"])


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 4:
        publish(*args)
    else:
        print(verify(*args))
