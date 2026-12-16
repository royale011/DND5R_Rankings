"""External execution only. Branch once at the first possible changed choice."""

import argparse
import json
from pathlib import Path

from . import tabletop_cases as cases
from . import tabletop_edition as edition
from .field_profiles import require
from .harbor_trials import clone
from .live_pilot import ROOT, write
from .treasury_transport import jobs
from .validation import digest, encode, verify_bundle

STRIDE = 32


def main(src, out, mode, workers, keys=None):
    plan = cases.fingerprint(mode)
    require(
        not out.is_relative_to(ROOT)
        and not out.is_relative_to(src)
        and not (out / "complete.json").exists(),
        "use a fresh external run",
    )
    out.mkdir(exist_ok=True, parents=True)
    desc = out / "plan.json"
    if not desc.exists():
        write(desc, encode(plan))
    require(desc.read_bytes() == encode(plan), "changed runner")
    headers = []
    for m, uid, native, group in cases.schedule(mode, keys):
        clone(src, out, native)
        app = edition.build(src, uid, out, mode)
        pins = []
        for i in range(0, len(group), STRIDE):
            qs = [j[-1] for j in group[i : i + STRIDE]]
            file = out / f"{app.name}-{i}.json"
            if not file.exists():
                rs = jobs(app, qs, workers)
                write(file, encode([digest(qs), digest(rs), rs]))
            a, b, rows = json.loads(file.read_bytes())
            require(
                a == digest(qs) and b == digest(rows) and len(rows) == len(qs),
                "wrong run",
            )
            pins.append([a, b])
            print(m, i + len(qs), len(group), flush=True)
        verify_bundle(app, app.name)
        headers.append([m, uid, native, app.name, pins])
    write(out / "complete.json", encode([digest(plan), headers]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("src", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("mode", choices=["scout", "bard"])
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--baseline", type=Path)
    a = p.parse_args()
    keys = None
    if a.baseline:
        from .tabletop_panel import select

        keys = select(a.baseline.resolve(), a.mode)
    main(a.src.resolve(), a.out.resolve(), a.mode, a.workers, keys)
