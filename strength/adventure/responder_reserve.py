"""Try two pool guards, one bodyguard, and only then the last sluice operator.
The published day and die engines remain the parents of this matched control.
"""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import responder_exact as exact
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import digest, verify_bundle

run = exact.west.run
BEHAVIORS = ("join", "report")


def binding(root, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external")
    folder = out / "programs"
    folder.mkdir(parents=True, exist_ok=True)
    codes = {}
    for group in ("aid", "faces"):
        for k, code in load(root / group, "links").items():
            files = opened(root / group / "programs" / code)
            run.k.p.I.trial.ed.change(
                files,
                "adventure/responder_paths.mjs",
                [
                    (
                        "export const priority={",
                        "export const priority={\n  reserve:['pool-b','pool-a','guard-a','courier'],",
                    )
                ],
            )
            codes[group + "-" + k] = seal(folder, files).name
    if not (out / "links.gz").exists():
        record(out, "links", codes)
    require(load(out, "links") == codes, "different reserve experiment")
    return codes


def tasks(root):
    for b in BEHAVIORS:
        for s in run.SIDES:
            rolled = [
                x["q"]
                for c in run.CASES
                for arm in run.RULES
                for x in load(root / "source", f"{b}-call-{c}-{s}-{arm}")
            ]
            for group, rows in (("aid", rolled), ("faces", exact.queries(root, "call", b, s))):
                for level in (0,) if s == "full" else (1, 2):
                    yield (
                        f"{b}-{s}-{group}-{level}",
                        s,
                        group + "-" + str(level or "main"),
                        [dict(q, relay="reserve") for q in rows if not level or q["level"] == level],
                    )


def play(root, n):
    out = root / "reserve"
    require(1 <= n <= 16, "physical")
    codes = binding(root, out)
    for tag, s, key, qs in tasks(root):
        code = codes[key]
        folder = out / "programs" / code
        verify_bundle(folder, code)
        if not (out / (tag + ".gz")).exists():
            data = exact.run_block(folder, qs, n)
            record(out, tag, data)
        data = load(out, tag)
        require([x["q"] for x in data] == qs, "unmatched rotation")
        print(tag, len(data), sum(x["delivered"] for x in data), digest(data), flush=True)
        verify_bundle(folder, code)


if __name__ == "__main__":
    play(Path(sys.argv[1]), int(sys.argv[2]))
