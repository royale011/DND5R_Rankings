"""Prospective change of orders for every eligible mixed-crew flight."""

import argparse
import json
from pathlib import Path

from . import cavern_trial as prior
from . import courier_edition as edition
from .field_profiles import require
from .live_pilot import ROOT, write
from .validation import digest, encode, verify_bundle

PUBLIC = prior.PUBLIC.with_name("courier-20261217")
STRIDE = 32
POLICIES = ("search", "match")


def schedule():
    for m, parent, native, group in prior.schedule():
        incoming = prior.edition.manifest(prior.edition.prior()[parent])
        uid = digest(incoming)
        program = digest(edition.manifest(incoming))
        batch = []
        for _, j in group:
            if j[3] != "mixed":
                continue
            for policy in POLICIES:
                q = prior.variant(j, "quiet")
                q[-1]["world"]["situation"].update(haul=policy, rendezvous="covered")
                batch.append(((*prior.base.identity(m, q), policy), q))
        yield m, native, uid, program, batch


def outside():
    # Paid tokens are committed after the first return only. Include all
    # early stops, even if the courier never gets a view of the objective.
    from . import tabletop_archive

    opening = prior.base.PUBLIC
    data = tabletop_archive.read(opening, "scout")
    manifest = json.loads((opening / "summary.json").read_bytes())["files"]
    require(
        all(edition.sha(v) == manifest[k] for k, v in data.items()), "early aperture"
    )
    seen = prior.sample()
    pre = {}
    for m, j, r in tabletop_archive.restore(data, "scout", None):
        if (
            j[3] != "mixed"
            or r["first"]["stop"] != "returned"
            or prior.base.identity(m, j) in seen
        ):
            continue
        require(not (r["route"] or {}).get("join"), "missing activation")
        q = prior.variant(j, "quiet")
        q[-1]["world"]["situation"].update(haul="search", rendezvous="covered")
        pre.setdefault(m, []).append(((*prior.base.identity(m, j), "outside"), q))
    for m, native, uid, program, _ in schedule():
        yield m, native, uid, program, pre[m]


def run(source, out, workers, walking=False, early=False):
    require(
        not out.is_relative_to(ROOT)
        and not out.is_relative_to(source)
        and not (out / "complete.json").exists(),
        "external output",
    )
    out.mkdir(exist_ok=True, parents=True)
    if walking:
        from . import courier_walk as worker

        batches = worker.schedule(
            bank=walking if walking in ("match", "bank") else False
        )
    else:
        worker = edition
        batches = outside() if early else schedule()
    heads = []
    for m, native, uid, key, group in batches:
        prior.clone(source, out, native)
        program = (
            worker.build(source, out, uid, True)
            if walking in ("match", "bank")
            else worker.build(source, out, uid)
        )
        require(program.name == key, "changed flight")
        pages = []
        for i in range(0, len(group), STRIDE):
            batch = group[i : i + STRIDE]
            f = out / f"{key}-{i}.json"
            qs = [j[-1] for _, j in batch]
            if not f.exists():
                rs = prior.jobs(program, qs, workers)
                write(f, encode([digest(qs), digest(rs), rs]))
            a, b, rs = json.loads(f.read_bytes())
            require(
                a == digest(qs) and b == digest(rs) and len(rs) == len(batch),
                "mismatched caster",
            )
            pages.append([a, b])
            print(m, i + len(rs), len(group), flush=True)
        verify_bundle(program, key)
        heads.append([m, uid, key, pages])
    write(out / "complete.json", encode(heads))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--early", action="store_true")
    a = p.parse_args()
    run(a.source.resolve(), a.out.resolve(), a.workers, early=a.early)
