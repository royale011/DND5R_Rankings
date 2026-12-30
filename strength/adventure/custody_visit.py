"""Re-evaluate the fifteen-minute report using the current first contact."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import custody_pool as pool
from . import duty_move as care
from . import duty_relay as relay
from . import duty_run as watch
from . import fork_night as night
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import verify_bundle

c = pool.c


def bind(root, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external")
    base = root / "pool"
    night.binding(base, root / "restored")
    dst = out / "programs"
    dst.mkdir(exist_ok=True, parents=True)
    codes = {}
    for name, folder in (("split", base), ("night", root / "restored")):
        for k, h in load(folder, "links").items():
            loc = folder / "programs" / h
            verify_bundle(loc, h)
            files = opened(loc)
            watch.build(files)
            codes[name + "-" + k] = seal(dst, files).name
            care.patch(files)
            relay.patch(files)
            codes["move-" + name + "-" + k] = seal(dst, files).name
    if not (out / "links.gz").exists():
        record(out, "links", codes)
    require(load(out, "links") == codes, "changed appointments")
    return codes


def batches(root):
    for k in sorted(load(root / "pool", "links")):
        rows = load(root / "pool", k)
        for plan, route in (("split", "split"), ("night", "deliver")):
            selected = [
                x
                for x in rows
                if x["q"]["posture"] == "scout"
                and x["q"]["route"] == route
                and x.get("west")
                and c.v.wave(x)["plan"]
            ]
            if selected:
                yield plan + "-" + k, plan, selected


def requests(cohort):
    return [dict(x["q"], duty=mode) for x in cohort for mode in ("plain", "quarter")]


def run(root, n):
    require(1 <= n <= 16, "physical")
    out = root / "visits"
    codes = bind(root, out)
    for k, plan, rows in batches(root):
        # A contact in progress has no final outcome for c.launch to count.
        for sub, qs in (
            (k, requests(rows)),
            ("move-" + k, [dict(x["q"], duty="quarter") for x in rows]),
        ):
            if not (out / (sub + ".gz")).exists():
                data = pool.f.engine.run_block(out / "programs" / codes[sub], qs, n)
                record(out, sub, data)
            data = load(out, sub)
            require([x["q"] for x in data] == qs, "different duty list")
            print(sub, len(data), sum("open" in a for a in data), flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]))
