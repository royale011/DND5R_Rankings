"""Preserve observed deliveries and uncertainty. No replacement of unplayed days."""

from collections import Counter, defaultdict
from pathlib import Path
import json, sys, time, gzip
from strength.adventure.validation import encode, digest
from strength.adventure.chain_catalog import require
from strength.adventure import volunteer_rescue as patrol, rotation_scoring as rotation

if __package__:
    from .sheets import SUB, BASE
    from .roster import read, write
else:
    from sheets import SUB, BASE
    from roster import read, write


def load(folder, arm):
    clocks = read(folder / "samples.json")
    timing = next(k for k in clocks["samples"] if k["variant"] == arm)
    entries = {}
    workers = []
    for i in range(clocks["n"]):
        doc = read(folder / arm / f"{i}.json")
        data = json.loads(gzip.decompress((folder / arm / f"{i}.json.gz").read_bytes()))
        require(
            doc["seal"] == digest(data)
            and len(data) == doc["jobs"]
            and doc["variant"] == arm,
            "raw verification",
        )
        workers.append(doc)
        for seq, case, rows in data:
            require(seq not in entries and seq % clocks["n"] == i, "duplicate")
            entries[seq] = [case, rows]
    require(sorted(entries) == list(range(572)), "missing rotation")
    roster = patrol.model.fresh()
    check = tuple(rotation.Start(*x) for x in roster)
    rotation.Rotation((check[:286], check[286:]))
    array = [entries[i] for i in range(572)]
    require(encode([q[0] for q in array]) == encode(roster), "changed seat")
    return array, dict(start=clocks["init"], scheduling=timing, workers=workers)


def stats(groups):
    count = defaultdict(Counter)
    for variant, items in groups.items():
        for i, (case, rows) in enumerate(items):
            seen = set()
            for role, mode, day, observation, events in rows:
                first, out = observation
                kind = role, mode, day
                require(
                    kind not in seen
                    and role in (SUB, BASE, "Ref")
                    and day in ("station", "colossus")
                    and mode in ("square", "alternating"),
                    "coverage",
                )
                seen.add(kind)
                row = count[(variant, i // 286, role, mode, day)]
                row["starts"] += 1
                if role != SUB:
                    require(
                        not any(
                            events.get(k, 0)
                            for k in ("critical19", "athlete", "warrior", "heroic")
                        ),
                        "granted to replacement",
                    )
                row.update({"event_" + k: v for k, v in events.items()})
                if day == "station":
                    safe, dead = first[:2]
                    require(safe | dead <= 7 and not safe & dead, "patrol")
                    row.update(
                        road=safe.bit_count(),
                        fallen=dead.bit_count(),
                        unknown=3 - (safe | dead).bit_count(),
                    )
                if out is None:
                    require(
                        day == "station" and first[5] + first[6] == 1,
                        "invalid departure",
                    )
                    row["earlyExit"] += 1
                    continue
                record, ledger, _ = out
                state = dict(zip(patrol.base.DETAIL, record, strict=True))
                require(
                    state["safe"] + state["dead"] + state["open"] == 4
                    and state["task"] <= ledger[5] <= 1,
                    "invalid team",
                )
                row.update(
                    delivery=ledger[5],
                    later=ledger[5] - state["task"],
                    acquired=state["acquired"],
                    seen=state["arrived"],
                    safe=state["safe"],
                    lost=state["dead"],
                    uncertain=state["open"],
                )
            require(len(seen) == (4 if variant == "defense" else 12), "missing mode")
    require(all(r["starts"] == 286 for r in count.values()), "missing group")
    return [[*k, dict(v)] for k, v in sorted(count.items())]


def group(root):
    old, regular = load(root / "kept13", "regular")
    new, lean = load(root / "kept13", "lean")
    require(encode(old) == encode(new), "non-equivalent execution")
    chosen, ch = load(root / "style13", "defense")
    require([v[0] for v in chosen] == [v[0] for v in old], "changed pairing")
    return dict(
        rankEligible=False,
        roles=[SUB, BASE, "Ref"],
        timers=[regular, lean, ch],
        primary=old,
        variant=chosen,
    )


if __name__ == "__main__":
    start = time.monotonic_ns()
    origin, dest = map(Path, sys.argv[1:3])
    data = group(origin)
    sealed = stats({"observed": data["primary"], "defense": data["variant"]})
    write(dest / "counts.json", sealed)
    (dest / "full.json.gz").write_bytes(gzip.compress(encode(data), mtime=0))
    require(
        json.loads(gzip.decompress((dest / "full.json.gz").read_bytes())) == data,
        "incomplete",
    )
    print(
        "checked",
        len(sealed),
        len(data["primary"]),
        len(data["variant"]),
        time.monotonic_ns() - start,
    )
