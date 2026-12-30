"""Recreate the paired B13 continuations. Treat every interrupted route as open."""

import argparse
import json
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path

from . import grid_policy as grid
from . import treasury_account as check
from . import treasury_carry as run
from . import treasury_lane as lane
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .receipt_report import csv
from .validation import digest, encode, verify_bundle

PUBLIC = run.report.PUBLIC.with_name("treasury-delivery-20261215")
PARKS = [(16, 11)] + list(product(range(17, 22), (10, 11)))


def interior(image, x, y):
    (zone,) = [p["points"] for p in image["mapRegions"] if p["area"] == "2e6"]
    a, b = x * 10.91 * image["width"] / 900, y * 10.92 * image["height"] / 1166
    return (
        sum(
            (v > b) != (w > b) and a < i + (j - i) * (b - v) / (w - v)
            for (i, v), (j, w) in zip(zone, zone[1:] + zone[:1])
        )
        % 2
        == 1
    )


def sources():
    signatures = {}
    for lang in ("src", "cn"):
        root = ROOT / ("5etools-" + lang) / "data"
        top = json.loads((root / "adventure/adventure-drde-bts.json").read_bytes())[
            "adventureData"
        ][0]["data"][1]["entries"]
        section = top[7]["entries"]
        image = section[0]["images"][0]
        kitchen = section[6]["entries"][4]["entries"][5]
        loot = section[6]["entries"][13]["entries"][3]
        hand = json.loads((root / "spells/spells-xphb.json").read_bytes())["spell"][217]
        dragon = json.loads((root / "bestiary/bestiary-xmm.json").read_bytes())[
            "monster"
        ][5]
        require(
            kitchen["id"] == "2cf"
            and loot["id"] == "2e9"
            and dragon["passive"] == 21
            and hand["range"]["distance"]["amount"] == 30,
            "revisit target",
        )
        if lang == "src":
            require(
                "map" in str(kitchen)
                and "hoard" in str(loot)
                and all(
                    interior(image, x + i, y + j)
                    for x, y in PARKS
                    for i, j in product((-1, 0, 1), repeat=2)
                )
                and all(
                    interior(image, x // 5, y // 5)
                    for x, y, _ in [check.TARGET, *check.WALK]
                )
                and [160, 95, 0] not in check.WALK,
                "outside chamber or crossing rock",
            )
        signatures[lang] = [
            digest(v)
            for v in (image, top[5], top[6], section[1], kitchen, loot, hand, dragon)
        ]
    return signatures


def ledges(m):
    for x, y in PARKS:
        position = [5 * x, 5 * y, 40]
        d = [check.range_to(m, position, p) for p in check.WALK]
        yield {
            "grid": m,
            "x": x,
            "y": y,
            "bard": check.range_to(m, position, check.TARGET),
            "guide": d[0],
            "first": d[1],
            "closest": min(d[1:]),
            "loot": d[-1],
            "blindIfExposed": int(min(d[1:]) <= 60),
        }


def clues():
    """A source of directions is not a source for an undiscovered branch."""
    entries = run.report.store.restore(run.report.voice.PUBLIC)
    fork = lane.SITES.index((43, 73))
    plank = lane.SITES.index((38, 56))
    for (_, m, ref), rows in sorted(entries.items()):
        for r in rows:
            if r["gift"]:
                continue
            trace = r["log"]["mapLog"]
            heard = r["log"]["approach"]["song"]

            def at(i, op="move", trace=trace):
                return next((t for t, j, k, *_ in trace if j == i and k == op), None)

            foot = at(fork)
            door = at(lane.BANK, "west-open")
            if heard:
                require(
                    foot is not None
                    and at(plank) is not None
                    and foot <= at(plank) < heard["at"]
                    and heard["range"] <= 30,
                    "early song",
                )
            if door is not None:
                require(heard and door >= heard["at"], "missing cue")
            yield {
                "grid": m,
                "team": "substitute" if ref else "wizard",
                "seed": r["seed"],
                "fork": foot,
                "below": at(plank),
                "song": heard and heard["at"],
                "open": door,
                "firstLock": at(lane.LOCK, "unlock"),
                "take": at(lane.END, "take"),
                "stop": r["stop"],
            }


def raw(work):
    groups = list(run.schedule())
    tag, heads = json.loads((work / "complete.json").read_bytes())
    require(
        tag == digest(run.plan(groups))
        and (work / "plan.json").read_bytes() == encode(run.plan(groups)),
        "incomplete series",
    )
    for m, ref, _, native, _ in run.parent.batches(False):
        if not ref:
            verify_bundle(work / native, native)
    series = []
    codes = {}
    for (m, uid, jobs), (g, engine, pins) in zip(groups, heads, strict=True):
        require(g == m, "different grid")
        codes[engine] = verify_bundle(work / engine, engine)
        for i, pin in zip(range(0, len(jobs), 64), pins, strict=True):
            x, y, items = json.loads((work / f"{engine}-{i}.json").read_bytes())
            require(
                [x, y] == pin
                and x == digest([q for _, q, _ in jobs[i : i + 64]])
                and y == digest(items),
                "wrong group",
            )
            for (k, q, b), r in zip(jobs[i : i + 64], items, strict=True):
                sig = r["initial"]["prior"]
                require(
                    r == check.prefix(b, q, sig, r["last"]), "changed first expedition"
                )
                series.append([m, k, r["seed"], sig, r["last"]])
    return {"run": tag, "codes": codes, "headers": heads, "sources": sources()}, series


def render(index, series):
    groups = list(run.schedule())
    plans = json.loads((run.report.PUBLIC / "inputs.json").read_bytes())["codes"]
    require(
        index["run"] == digest(run.plan(groups))
        and index["sources"] == sources()
        and len(index["codes"]) == 2,
        "unknown branches",
    )
    batches = {m: {k: [] for k in run.ARMS} for m in grid.MODES}
    records = iter(series)
    for (m, uid, jobs), (g, engine, pins) in zip(groups, index["headers"], strict=True):
        base = plans[uid]
        files = index["codes"][engine]
        require(
            g == m
            and digest(files) == engine
            and set(files) == set(base) | {run.CODE}
            and {k for k, v in files.items() if base.get(k) != v}
            == set(run.CHANGES) | {run.CODE}
            and files[run.CODE] == sha((HERE / run.CODE).read_bytes()),
            "different edition",
        )
        for i, pin in zip(range(0, len(jobs), 64), pins, strict=True):
            batch = jobs[i : i + 64]
            results = []
            for arm, q, prior in batch:
                z, k, seed, hash0, completion = next(records)
                require(
                    (z, k, seed) == (m, arm, prior["seed"]),
                    "missing or reordered outcome",
                )
                r = check.prefix(prior, q, hash0, completion)
                results.append(r)
                batches[m][k].append((q, r))
            require(
                pin == [digest([q for _, q, _ in batch]), digest(results)],
                "changed delivery or prefix",
            )
    require(next(records, None) is None, "extra row")
    detail = defaultdict(list)

    def audit(m, key, group):
        for q, r in group:
            values = check.adjudicate(m, key, q, r)
            values.update(proof=digest(r))
            detail[m].append(values)

    select = grid.choose(batches, audit)
    active = [m for m in grid.MODES if m not in select["quarantined"]]
    entries = [r for m in active for r in detail[m]]
    counts = defaultdict(Counter)
    for r in entries:
        counts[r["grid"], r["case"]].update(
            n=1,
            shore=int(r["result"] == "shore-alert"),
            entry=int(r["result"] == "entry-contact"),
            recognised=r["recognised"],
            heardOnly=r["bySoundAlone"],
            blind=r["byBlindsight"],
            hand=int(r["result"] == "hand-contact"),
            picked=r["picked"],
            installed=r["mounted"],
        )
    stats = [dict(grid=m, case=k, **v) for (m, k), v in sorted(counts.items())]
    files = {
        "inputs.json": encode(index),
        "deliveries.jsonl": b"".join(encode(r) + b"\n" for r in series),
        "cases.csv": csv(entries),
        "summary.csv": csv(stats),
        "ledges.csv": csv([p for m in active for p in ledges(m)]),
        "clues.csv": csv([x for x in clues() if x["grid"] in active]),
    }
    files["summary.json"] = encode(
        {
            "rankEligible": False,
            "scope": "offered-loose-sapphire",
            "runs": len(entries),
            "grid": select,
            "checks": {
                k: sha((HERE / k).read_bytes())
                for k in ("treasury_account.py", "treasury_delivery.py")
            },
            "files": {k: sha(v) for k, v in files.items()},
        }
    )
    return files


def verify(path=PUBLIC):
    files = render(
        json.loads((path / "inputs.json").read_bytes()),
        list(map(json.loads, (path / "deliveries.jsonl").read_bytes().splitlines())),
    )
    require(
        set(files) == {f.name for f in path.iterdir()}
        and all((path / k).read_bytes() == v for k, v in files.items()),
        "changed report",
    )
    return json.loads(files["summary.json"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--generate", nargs=2, type=Path)
    a = p.parse_args()
    if a.generate:
        work, out = a.generate
        require(
            not out.exists() and not out.resolve().is_relative_to(ROOT), "new location"
        )
        files = render(*raw(work))
        for k, v in files.items():
            write(out / k, v)
        meta = json.loads(files["summary.json"])
    else:
        meta = verify()
    print(meta["grid"], meta["runs"])
