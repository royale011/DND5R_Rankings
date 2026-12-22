"""Enumerate the chapter's d4, not the frequency of a referee ruling.
Only the three missing faces per opening are rerun. The recorded face is
retained from the same fully linked encounter and its paid first-aid replay.
"""

import base64
import gzip
import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import responder_passage as west
from . import responder_verify as check
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import digest, verify_bundle
from .well_grid import source


def binding(parent, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external experiment")
    target = out / "programs"
    target.mkdir(parents=True, exist_ok=True)

    def change(k):
        files = opened(parent / "programs" / k)
        west.run.k.p.I.trial.ed.change(
            files,
            "adventure/ambush_turns.mjs",
            [
                (
                    "relief.asked=dice(4,'H3','investigators');",
                    """relief.rolled=dice(4,'H3','investigators');
      need([1,2,3,4].includes(deal.d4)&&deal.d4!==relief.rolled,'not a complement');
      relief.asked=deal.d4;""",
                )
            ],
        )
        return seal(target, files).name

    codes = {k: change(v) for k, v in load(parent, "links").items()}
    if not (out / "links.gz").exists():
        record(out, "links", codes)
    require(load(out, "links") == codes, "different treatment")
    return codes


def prior(root, key):
    a = load(root / "source", key)
    b = {check.address(y): y for y in load(root / "passage", key)}
    c = {check.address(y): y for y in load(root / "aid", key)}
    return [c.get(check.address(x), b.get(check.address(x), x)) for x in a]


def queries(root, policy, behavior, side):
    return [
        dict(x["q"], d4=i)
        for c in west.run.CASES
        for option in west.run.RULES
        for x in prior(root, f"{behavior}-{policy}-{c}-{side}-{option}")
        for i in range(1, 5)
        if i != check.wave(x)["asked"]
    ]


def groups():
    for policy in west.run.POLICIES:
        for behavior in ("join", "report") if policy in ("call", "listen") else ("join",):
            for side in west.run.SIDES:
                yield policy, behavior, side


def run_block(folder, block, n):
    result = source.stone_days.jobs(
        [*source.stone_days.NODE, str(folder / source.HARNESS), str(folder), "event"],
        block,
        n,
        3,
    )
    data = [json.loads(gzip.decompress(base64.b64decode(t, validate=True))) for t in result]
    require([x["q"] for x in data] == block, "unmatched jobs")
    return data


def run(root, out, n, arms):
    require(1 <= n <= 16 and set(arms) <= set(west.run.POLICIES), "workers")
    codes = binding(root / "aid", out)
    for p, b, side in groups():
        if arms and p not in arms:
            continue
        qs = queries(root, p, b, side)
        label = f"{p}-{b}-{side}"
        for level in (0,) if side == "full" else (1, 2):
            code = codes[str(level or "main")]
            folder = out / "programs" / code
            verify_bundle(folder, code)
            tag = f"{label}-{level}"
            items = [q for q in qs if not level or q["level"] == level]
            if not (out / (tag + ".gz")).exists():
                parts = []
                for i in range(0, len(items), 72):
                    name = f"{tag}-part{i}"
                    block = items[i : i + 72]
                    if not (out / (name + ".gz")).exists():
                        data = run_block(folder, block, n)
                        record(out, name, data)
                    parts.extend(load(out, name))
                record(out, tag, parts)
            rows = load(out, tag)
            require([x["q"] for x in rows] == items, "incomplete faces")
            print(tag, len(rows), sum(x["delivered"] for x in rows), digest(rows), flush=True)
            verify_bundle(folder, code)


def results(out, p, b, side):
    return [x for lev in ((0,) if side == "full" else (1, 2)) for x in load(out, f"{p}-{b}-{side}-{lev}")]


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), sys.argv[4:])
