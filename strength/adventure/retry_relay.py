"""All intercepted carriers who went down receive the same handoff opportunity."""

import argparse
import json
from pathlib import Path

from . import placement_relay as rescue
from . import retry_archive as archive
from . import retry_edition as ed
from . import retry_trials as trial
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

STARTS = HERE / "retry_drops.json"


def select(base):
    keys = []
    for tag in ("air", "moon"):
        d = base / tag
        heads = json.loads((d / "complete.json").read_bytes())
        for app, i, pins, items in archive.batches(heads, tag):
            a, b, values = json.loads((d / f"{app}-{i}.json").read_bytes())
            require([a, b] == pins and digest(values) == b, "changed interception")
            keys.extend(
                k for (k, _), r in zip(items, values, strict=True) if rescue.branch(r)
            )
    return encode(sorted(keys))


def schedule():
    keys = set(map(tuple, json.loads(STARTS.read_bytes())))
    (more,) = ed.store.values(rescue.ORIGINAL.read_bytes())
    (parents,) = ed.store.values(ed.SOURCE.read_bytes())
    for tag in ("air", "moon"):
        for _, m, native, uid, app, items in trial.schedule(tag):
            group = [(k, j) for k, j in items if k in keys]
            if not group:
                continue
            keys.difference_update(k for k, _ in group)
            manifest, old = parents["air/" + m]
            files = {k: v.encode() for k, v in {**more["files"], **old}.items()}
            require(
                all(sha(v) == manifest[k] for k, v in files.items()),
                "unverified rescue program",
            )
            ed.adapt(files, tag)
            require(
                digest({**manifest, **{k: sha(v) for k, v in files.items()}}) == app,
                "unmatched rescue starting state",
            )
            rescue.adapt(files, "ready")
            new = digest({**manifest, **{k: sha(v) for k, v in files.items()}})
            yield tag, m, native, app, new, group
    require(not keys, "unknown rescue")


def run(root, out, workers):
    require(
        not out.is_relative_to(ROOT) and not out.exists(),
        "new external output required",
    )
    out.mkdir(parents=True)
    heads = []
    for tag, m, native, app, new, group in schedule():
        src = root / tag
        trial.fixed.druid.clone(src, out, native)
        base = verify_bundle(src / app, app)
        program = trial.fixed.seal(
            out, rescue.adapt({n: (src / app / n).read_bytes() for n in base}, "ready")
        )
        require(program.name == new, "unverified relay")
        pages = []
        for i in range(0, len(group), trial.STRIDE):
            qs = [j[-1] for _, j in group[i : i + trial.STRIDE]]
            replies = trial.fixed.druid.jobs(program, qs, workers)
            write(
                out / f"{new}-{i}.json", encode([digest(qs), digest(replies), replies])
            )
            pages.append([digest(qs), digest(replies)])
        heads.append([tag, m, native, app, new, pages])
        print(tag, m, len(group), flush=True)
    write(out / "complete.json", encode(heads))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    run(a.root.resolve(), a.out.resolve(), a.workers)
