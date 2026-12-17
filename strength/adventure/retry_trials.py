"""Two clocks and two parties. The diagnostic changes only patience at a sheltered start."""

import argparse
import json
from copy import deepcopy
from functools import lru_cache
from pathlib import Path

from . import placement_trials as prior
from . import recognition_trials as fixed
from . import retry_edition as ed
from . import tabletop_cases as source
from .field_profiles import require
from .live_pilot import HERE, ROOT, write
from .validation import digest, encode, verify_bundle

TAGS = ("foot", "air", "moon", "scout", "bard")
PUBLIC = prior.PUBLIC.with_name("retry-20261217")
STRIDE = 32
TRIGGERS = HERE / "retry_short.json"


def family(tag):
    return "trial" if tag in ("scout", "bard") else "foot" if tag == "foot" else "edge"


@lru_cache(maxsize=1)
def parents():
    return fixed.manifests()


def templates(tag):
    if tag in ("scout", "bard"):
        for m, _, native, group in source.schedule(tag):
            a, _, uid = parents()[m, tag]
            require(a == native, "wrong party packet")
            yield (
                m,
                native,
                uid,
                [
                    (source.identity(m, j), fixed.version(j, tag, "hand", "compare"))
                    for j in group
                    if j[3] == "fixed"
                ],
            )
        return
    for _, m, native, uid, _, rows in prior.schedule(tag=tag):
        models = {}
        for k, j in rows:
            if k[-1] != ("in" if tag == "moon" else "center"):
                continue
            unit = deepcopy(j)
            del unit[-1]["world"]["seed"]
            if tag != "foot":
                unit[-1]["world"]["situation"]["lastTry"] = "window"
            require(
                unit == models.setdefault(k[2:4], unit), "opening-specific strategy"
            )
        count = {"foot": 2, "air": 4, "moon": 2}
        require(len(models) == count[tag], "missing team")
        group = []
        for seed in source.seeds():
            for (seat, plan), template in sorted(models.items()):
                j = deepcopy(template)
                j[-1]["world"]["seed"] = seed
                group.append(((m, "mixed", seat, plan, seed), j))
        yield m, native, uid, group


def schedule(tag, short=False, pilot=False):
    selected = (
        {tuple(x[:-1]) for x in json.loads(TRIGGERS.read_bytes()) if x[-1] == tag}
        if short
        else None
    )
    for m, native, uid, group in templates(tag):
        jobs = []
        for k, j in group:
            if pilot and k[4] not in (316412001, 316412005, 326412014, 366412021):
                continue
            if selected is not None:
                if k not in selected:
                    continue
                selected.remove(k)
            policy = j[-1]["policy"]
            require(
                policy.pop("hideLimit") == 2
                and policy.pop("pickLimit") == 32
                and "patience" not in policy,
                "unreviewed old ceiling",
            )
            policy["patience"] = "short" if short else "usual"
            jobs.append(((*k, tag), j))
        if jobs:
            yield tag, m, native, uid, ed.engine(tag, m, uid), jobs
    require(not selected, "unknown short control")


def requested(r):
    return any(
        e["target"] in ("first-scout", "foot", "probe") and e["sequence"] == 3
        for e in r["retry"]
    )


def run(root, out, tag, workers, pilot=False, short=False):
    require(
        not out.is_relative_to(ROOT)
        and not out.is_relative_to(root)
        and not (out / "complete.json").exists(),
        "new external folder required",
    )
    out.mkdir(exist_ok=True, parents=True)
    heads = []
    for kind, m, native, uid, engine, jobs in schedule(tag, short, pilot):
        fixed.druid.clone(root, out, native)
        original = verify_bundle(root / uid, uid)
        app = fixed.seal(
            out, ed.adapt({k: (root / uid / k).read_bytes() for k in original}, kind)
        )
        require(app.name == engine, "wrong policy")
        pages = []
        for i in range(0, len(jobs), STRIDE):
            qs = [j[-1] for _, j in jobs[i : i + STRIDE]]
            page = out / f"{engine}-{i}.json"
            if not page.exists():
                results = fixed.druid.jobs(app, qs, workers)
                write(page, encode([digest(qs), digest(results), results]))
            a, b, r = json.loads(page.read_bytes())
            require(
                len(r) == len(qs) and a == digest(qs) and b == digest(r),
                "unverified replay",
            )
            pages.append([a, b])
            print(tag, m, i + len(qs), len(jobs), flush=True)
        verify_bundle(app, engine)
        heads.append([tag, m, native, uid, engine, pages])
    write(out / "complete.json", encode(heads))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--workers", default=1, type=int)
    p.add_argument("--tag", choices=TAGS, required=True)
    p.add_argument("--short", action="store_true")
    p.add_argument("--pilot", action="store_true")
    a = p.parse_args()
    run(a.source.resolve(), a.out.resolve(), a.tag, a.workers, a.pilot, a.short)
