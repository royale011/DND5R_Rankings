"""Authenticated copies of the local runs. Rebuild from the same requests on a fresh checkout."""

import json

from . import signal_ledger as blocks
from . import tabletop_basis as basis
from . import tabletop_cases as cases
from . import tabletop_edition as edition
from . import tabletop_run as run
from .field_profiles import require
from .live_pilot import sha, write
from .validation import digest, encode, verify_bundle

NAMES = {
    "plain": "plain",
    "scout": "scout",
    "bard": "bard",
    "otherscout": "scout",
    "otherbard": "bard",
}


def flat(mode, r):
    if mode != "bard":
        return r
    a = r["source"]
    return dict(
        seed=a["seed"],
        first=a["first"],
        route=a["probe"],
        escape=a["retreat"],
        later=r["trip"],
        **{n: r[n] for n in ("released", "rescue", "final", "visit")},
    )


def expand(mode, r):
    if mode != "bard":
        return r
    return dict(
        source={
            "seed": r["seed"],
            "first": r["first"],
            "probe": r["route"],
            "retreat": r["escape"],
        },
        trip=r["later"],
        **{n: r[n] for n in ("released", "rescue", "final", "visit")},
    )


def pack(folder, tag, keys):
    mode = NAMES[tag]
    h = json.loads((folder / "complete.json").read_bytes())
    plan = basis.fingerprint() if mode == "plain" else cases.fingerprint(mode)
    require(
        h[0] == digest(plan) and (folder / "plan.json").read_bytes() == encode(plan),
        "different runner",
    )
    index = {}
    pool = []
    episodes = []

    def store(value):
        blob = encode(value)
        token = sha(blob)
        if token not in index:
            index[token] = len(pool)
            pool.append(blob)
        return index[token]

    for (m, uid, native, group), header in zip(
        (basis.schedule() if mode == "plain" else cases.schedule(mode, keys)),
        h[1],
        strict=True,
    ):
        require(header[:3] == [m, uid, native], "unmatched schedule")
        app, stamps = header[3:]
        verify_bundle(folder / app, app)
        for i, pair in zip(range(0, len(group), run.STRIDE), stamps, strict=True):
            a, b, observed = json.loads((folder / f"{app}-{i}.json").read_bytes())
            jobs = group[i : i + run.STRIDE]
            require(
                pair == [a, b]
                and a == digest([j[-1] for j in jobs])
                and b == digest(observed),
                "replay drift",
            )
            for j, r in zip(jobs, observed, strict=True):
                row = flat(mode, r)
                require(j[-1]["world"]["seed"] == row["seed"], "foreign seed")
                episodes.append(blocks.split(row, store))
    frames = list(blocks.compact(pool))
    return {
        tag + ".json": encode(
            {
                "plan": h,
                "values": len(pool),
                "frames": [sha(b) for b in frames],
                "episodes": episodes,
            }
        ),
        **{f"{tag}-{i:03}.json": b for i, b in enumerate(frames)},
    }


def restore(data, tag, keys):
    mode = NAMES[tag]
    meta = json.loads(data[tag + ".json"])
    require(
        meta["plan"][0]
        == digest(basis.fingerprint() if mode == "plain" else cases.fingerprint(mode)),
        "stale protocol",
    )
    pool = []
    for i, h in enumerate(meta["frames"]):
        b = data[f"{tag}-{i:03}.json"]
        require(sha(b) == h, "unbound chunk")
        pool.extend(blocks.values(b))
    require(len(pool) == meta["values"], "changed size")
    used = set()

    def at(k):
        require(type(k) is int and 0 <= k < len(pool), "invalid event")
        used.add(k)
        return pool[k]

    source = cases.parent()["programs"]
    pending = iter(meta["episodes"])
    for (m, uid, native, group), head in zip(
        (basis.schedule() if mode == "plain" else cases.schedule(mode, keys)),
        meta["plan"][1],
        strict=True,
    ):
        require(
            head[:3] == [m, uid, native]
            and digest(source[uid]) == uid
            and digest(
                basis.manifest(source[uid])
                if mode == "plain"
                else edition.manifest(source[uid], mode)
            )
            == head[3],
            "different engine",
        )
        for i, stamp in zip(range(0, len(group), run.STRIDE), head[4], strict=True):
            chunk = group[i : i + run.STRIDE]
            rows = []
            for j in chunk:
                r = expand(mode, blocks.restore(j, next(pending), at))
                rows.append(r)
                yield m, j, r
            require(
                stamp == [digest([j[-1] for j in chunk]), digest(rows)],
                "different results",
            )
    require(len(used) == len(pool) and next(pending, None) is None, "orphan record")


def read(path, name):
    return blocks.read(path, name)


if __name__ == "__main__":
    import argparse
    from pathlib import Path

    from .live_pilot import ROOT
    from .tabletop_panel import select

    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("name", choices=list(NAMES))
    a = p.parse_args()
    root = a.root.resolve()
    require(not root.is_relative_to(ROOT), "external data directory only")
    name = a.name
    key = select(root / NAMES[name], NAMES[name]) if name.startswith("other") else None
    data = pack(root / name, name, key)
    n = sum(1 for _ in restore(data, name, key))
    dest = root / (name + "-packed")
    dest.mkdir()
    for k, v in data.items():
        write(dest / k, v)
    print(name, n, len(data), sum(len(x) for x in data.values()))
