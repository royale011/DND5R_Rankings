"""Matched runs of one precommitted policy on each true location."""

import argparse
import json
from copy import deepcopy
from functools import lru_cache
from pathlib import Path

from . import placement_edition as edition
from . import threshold_trials as previous
from .field_profiles import require
from .live_pilot import ROOT, write
from .validation import digest, encode, verify_bundle

STRIDE = 32
PUBLIC = previous.PUBLIC.with_name("placement-20261217")
PARENTS = {"air": "edge", "foot": "foot", "moon": "edge"}
SITES = {"center": {}, "edge": {"variant": [2.4, 2.4, 0]}}


@lru_cache(maxsize=2)
def inputs(kind):
    # Callers copy every request before adding policy facts.
    return tuple(previous.schedule(tag=kind))


def schedule(pilot=False, tag="air"):
    if tag == "moon":
        from . import placement_moon as moon

        grant = moon.verify_grant()
    for _, m, native, _, uid, group in inputs(PARENTS[tag]):
        pairs = []
        sampled = set()
        for k, j in group:
            if k[-1] != "edge":
                continue
            if tag == "moon" and k[2] != grant["identity"]:
                continue
            if pilot and k[2:4] in sampled:
                continue
            sampled.add(k[2:4])
            for site, choice in (
                (("in", {}), ("out", {})) if tag == "moon" else SITES.items()
            ):
                request = deepcopy(j)
                cfg = request[-1]["world"]["situation"]
                del cfg["threshold"]
                cfg["position"] = choice
                if tag == "moon":
                    cfg.update(step=site, lunar=grant)
                pairs.append(((*k[:-1], site), request))
        yield tag, m, native, uid, edition.engine(tag, m, uid), pairs


def run(source, out, workers, pilot=False, tag="air"):
    require(
        not out.is_relative_to(ROOT)
        and not out.is_relative_to(source)
        and not (out / "complete.json").exists(),
        "external output",
    )
    out.mkdir(parents=True, exist_ok=True)
    heads = []
    for kind, m, native, uid, new, jobs in schedule(pilot, tag):
        previous.survey.druid.clone(source, out, native)
        if tag == "moon":
            from .placement_moon import current

            current(source / native)
        base = verify_bundle(source / uid, uid)
        app = previous.survey.seal(
            out, edition.adapt({k: (source / uid / k).read_bytes() for k in base}, tag)
        )
        require(app.name == new, "changed traveller")
        pages = []
        for i in range(0, len(jobs), STRIDE):
            qs = [j[-1] for _, j in jobs[i : i + STRIDE]]
            file = out / f"{new}-{i}.json"
            if not file.exists():
                results = previous.survey.druid.jobs(app, qs, workers)
                write(file, encode([digest(qs), digest(results), results]))
            a, b, rs = json.loads(file.read_bytes())
            require(
                a == digest(qs) and b == digest(rs) and len(qs) == len(rs),
                "changed replay",
            )
            pages.append([a, b])
            print(m, i + len(qs), len(jobs), flush=True)
        verify_bundle(app, new)
        heads.append([kind, m, native, uid, new, pages])
    write(out / "complete.json", encode(heads))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--pilot", action="store_true")
    p.add_argument("--tag", choices=tuple(PARENTS), default="air")
    a = p.parse_args()
    run(a.source.resolve(), a.out.resolve(), a.workers, a.pilot, a.tag)
