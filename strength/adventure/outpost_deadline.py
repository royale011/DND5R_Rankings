"""Count from the first strike or from opening 13. Never discard the two paid turns."""

import argparse
import json
from pathlib import Path

from . import outpost_entry as gate
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import ROOT, write
from .validation import digest, encode, verify_bundle


def actor(parent):
    body = gate.LAB.base.files(parent)
    install(
        body,
        "workshop_exit.mjs",
        [
            ("c.entryAt+30;", "c.entryAt+42;"),
            (
                "if(++round===5)atLimit=snapshot();",
                "if(++round===7)atLimit=snapshot();",
            ),
            ("if(round===10)", "if(round===12)"),
        ],
    )
    return gate.LAB.base.seal(parent.parent, body)


def driver():
    body = gate.driver()
    install(
        body,
        "driver.mjs",
        [
            (
                "route('advance',t.round,id,",
                "route('advance',id==='rogue'?t.round:t.round-2,id,",
            ),
            ("by:24,cost:6", "by:36,cost:6"),
            ("t.round >= 4 ? 'withdraw-dash'", "t.round >= 6 ? 'withdraw-dash'"),
        ],
    )
    return body


def sample(who, mode):
    return [{**q, "gate": "after"} for q in gate.sample(who, "two", mode)]


def run(root, out, workers):
    require(
        not root.is_relative_to(ROOT)
        and not out.exists()
        and not out.is_relative_to(ROOT),
        "external directory only",
    )
    out.mkdir()
    spec = json.loads((root / "entry/complete.json").read_bytes())
    entry = gate.LAB.base.seal(out, driver()) / "driver.mjs"
    records = []
    for who in gate.SUBJECTS:
        base = root / "all/bases/workshop_exit" / spec["actors"][who]
        verify_bundle(base, base.name)
        folder = actor(base)
        rows = gate.expedition.execute(
            entry,
            folder,
            [
                q
                for mode in gate.expedition.grid_policy.MODES
                for q in sample(who, mode)
            ],
            workers,
        )
        verify_bundle(folder, folder.name)
        write(out / (who + ".jsonl"), gate.LAB.stone_days.lines(rows))
        records.append([who, folder.name, digest(rows)])
        print(who, len(rows), flush=True)
    write(
        out / "complete.json",
        encode(
            {"rankEligible": False, "driver": entry.parent.name, "records": records}
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    args = p.parse_args()
    run(args.root.resolve(), args.out.resolve(), args.workers)
