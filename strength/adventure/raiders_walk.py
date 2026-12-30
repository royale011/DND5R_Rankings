"""Compare paths to the same square. This overlay cannot appoint a new victim as a destination."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import raiders_duty as raid
from . import raiders_groups as groups
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change

HERE = Path(__file__).parent
PLANS = ("pass/line", "pass/sweep")


def alter(parent, root):
    files = opened(parent)
    files["adventure/raid_paths.mjs"] = (HERE / "raiders_paths.mjs").read_bytes()
    files[raid.FILE] = (
        b"import {tieBreak} from './raid_paths.mjs';\n" + files[raid.FILE]
    )
    change(
        files,
        raid.FILE,
        [
            ("const unitRolls=[];", "const unitRolls=[],shifts=[];"),
            ("unitRolls:()=>unitRolls,", "shifts:()=>shifts,unitRolls:()=>unitRolls,"),
            (
                "  let walked=0,spent=0;",
                (HERE / "raiders_paths.js.inc").read_text()
                + "\n  let walked=0,spent=0;",
            ),
        ],
    )
    (root / "programs").mkdir(parents=True, exist_ok=True)
    return seal(root / "programs", files)


def driver():
    return (
        groups.driver()
        .replace(
            "  process.env.STREET_AREA=arts==='both'?'same':arts;",
            "  process.env.RAID_PATH=arts;\n  process.env.STREET_AREA='same';",
        )
        .replace(
            "    unitRolls:h.referee.registry.unitRolls(),",
            "    shifts:h.referee.registry.shifts(),unitRolls:h.referee.registry.unitRolls(),",
        )
    )


def cases(source, base, root):
    require(not root.resolve().is_relative_to(ROOT.resolve()), "external root")
    root.mkdir(parents=True, exist_ok=True)
    runner = root / "raid.mjs"
    if not runner.exists():
        runner.write_text(driver())
    require(runner.read_text() == driver(), "different observer")
    versions = {}
    for q, folder, _, where in groups.cases(source, base, root.parent / "s1"):
        if folder not in versions:
            versions[folder] = alter(folder, root)
        dest = versions[folder]
        yield q, dest, where, root / "results" / dest.name / where.name


if __name__ == "__main__":
    source, base, root = map(Path, sys.argv[1:4])
    raid.run(
        source,
        base,
        root,
        int(sys.argv[4]),
        int(sys.argv[5]) if len(sys.argv) > 5 else 0,
        PLANS,
        cases,
    )
