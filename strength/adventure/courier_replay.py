"""Filter the previous paths by traversability, never by who survived."""

import argparse
import json
from collections import Counter
from pathlib import Path

from . import courier_edition as edition
from . import courier_limit as limit
from . import courier_trials as flight
from . import harbour_bundle as store
from . import signal_ledger as frames
from .aid_edition import seal
from .field_profiles import require
from .live_pilot import ROOT, write
from .validation import digest, encode, verify_bundle


def select(k, r, counts):
    # One sample from each order, form, preparation, phase and grid.
    defect = limit.conflict(r)
    if defect:
        return "affected"
    marker = (*k[:4], k[-1], k[-2] >= 350000000)
    label = "control" if counts[marker] == 0 else None
    counts[marker] += 1
    return label


def run(src, out, workers):
    require(not out.is_relative_to(ROOT) and not out.exists(), "new external path only")
    out.mkdir(parents=True)
    schedule = list(flight.schedule())
    data = store.pack(src, "courier")
    changes = {}
    counts = Counter()
    for k, j, r in store.restore(data, "courier"):
        reason = select(k, r, counts)
        if reason:
            changes[k] = reason, digest(r)
    rows = []
    for m, native, uid, original, batch in schedule:
        flight.prior.clone(src, out, native)
        parent = verify_bundle(src / original, original)
        files = {n: (src / original / n).read_bytes() for n in parent}
        engine = seal(out, limit.constrain(files))
        require(engine.name == digest(limit.manifest(parent)), "different filter")
        targets = [(k, j) for k, j in batch if k in changes]
        for i in range(0, len(targets), 32):
            block = targets[i : i + 32]
            results = flight.prior.jobs(engine, [q[-1] for _, q in block], workers)
            for (k, j), raw in zip(block, results, strict=True):
                reason, before = changes.pop(k)
                require(not limit.conflict(raw), "impassable correction")
                rows.append(
                    [
                        k,
                        reason,
                        engine.name,
                        digest(j[-1]),
                        before,
                        digest(raw),
                        json.loads(frames.block([encode(raw)])),
                    ]
                )
            print(m, i + len(block), len(targets), flush=True)
        verify_bundle(engine, engine.name)
    require(not changes, "incomplete correction")
    write(out / "clearance.json", encode(rows))


def programmes():
    return {
        m: digest(
            limit.manifest(
                edition.manifest(
                    flight.prior.edition.manifest(flight.prior.edition.prior()[u])
                )
            )
        )
        for m, _, _, u, _ in flight.prior.edition.info()
    }


def revised(data, patch, stats):
    variant = programmes()
    revised = iter(json.loads(patch))
    counts = Counter()
    for k, j, r in store.restore(data, "courier"):
        change = select(k, r, counts)
        if not change:
            stats["shared"] += 1
            yield k, j, r
            continue
        label, reason, engine, q, prior, after, blob = next(revised)
        (row,) = frames.values(encode(blob))
        require(
            [label, reason, engine, q, prior, after]
            == [list(k), change, variant[k[0]], digest(j[-1]), digest(r), digest(row)],
            "wrong correction",
        )
        require(not limit.conflict(row), "illegal new position")
        if reason == "control":

            def normalized(x):
                return digest(
                    {
                        **x,
                        "first": {
                            **x["first"],
                            "initial": {
                                n: v
                                for n, v in x["first"]["initial"].items()
                                if n != "prior"
                            },
                        },
                    }
                )

            require(normalized(row) == normalized(r), "not equivalent")
        else:
            a = r["carrierTest"]["room"]["room"]["tape"]
            b = row["carrierTest"]["room"]["room"]["tape"]
            i = next(
                n
                for n, e in enumerate(a)
                if e[2] == "flight"
                and any(
                    not limit.possible(
                        3 if e[3] == "Sablewing" else 1, tuple(x), tuple(y)
                    )
                    for x, y in zip(e[4]["cells"], e[4]["cells"][1:])
                )
            )
            require(
                a[:i] == b[:i] and a[i][:4] == b[i][:4], "earlier trajectory changed"
            )
        stats[reason] += 1
        yield k, j, row
    require(next(revised, None) is None, "excess patch")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("src", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    run(a.src.resolve(), a.out.resolve(), a.workers)
