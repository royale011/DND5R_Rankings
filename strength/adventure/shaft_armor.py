"""The exposed party can protect its own unarmored wizard after the ambush, at actual cost."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import crag_runs, shaft_edition, shaft_revision
from .chain_catalog import read, require
from .continuity_edition import install, opened, seal
from .ritual_trials import load, record
from .validation import digest, verify_bundle

ROUTES = ("shelf", "second", "last")


def edition(work, base):
    work.mkdir(exist_ok=True)
    data = opened(base)
    entry = read("spells/spells-xphb.json", "/spell/216")
    require(
        entry["name"] == "Mage Armor" and entry["duration"][0]["duration"] == {"type": "hour", "amount": 8},
        "armor",
    )
    install(
        data,
        shaft_edition.SCENE,
        [
            (
                "    if(!go('threshold')||!act('light')",
                """    // At this point the party has been ambushed and found a trail.
    // Use the actual source-bound adapter when the wizard can pay.
    act('self-mage-armor');
    if(!go('threshold')||!act('light')""",
            )
        ],
    )
    install(
        data,
        "adventure/check-start.mjs",
        [
            (
                "      reactions:a.filter",
                """      armor:a.filter(e=>e.adapterId==='self-mage-armor'&&['payment','completion'].includes(e.type)).map(e=>[e.type,e.at,e.actorId,
        e.before?.wizard?.state.slots,e.after?.wizard?.state.slots,e.after?.wizard?.state.defense??null]),
      reactions:a.filter""",
            )
        ],
    )
    return seal(work, data)


def run(work, n, keys):
    require(
        not work.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16 and set(keys) <= set(ROUTES),
        "external only",
    )
    if not (work / "armor.gz").exists():
        folders = {k: edition(work / "armor", work / "trigger" / v) for k, v in load(work, "react").items()}
        home = folders["main"] / "adventure"
        starts = list(crag_runs.field_window.cases("1A"))
        old = crag_runs.jobs([*crag_runs.NODE, str(home / "check-start.mjs"), str(home)], starts, n, 2)
        require([x["q"] for x in old] == starts, "changed first cases")
        record(work, "armor-start", old)
        record(work, "armor", {k: v.name for k, v in folders.items()})
        print(len(old), digest(old), flush=True)
    for tag in keys or ROUTES:
        folder = work / "armor" / load(work, "armor")["main" if tag == "shelf" else "offshoot"]
        verify_bundle(folder, folder.name)
        out = crag_runs.work(folder, shaft_revision.questions(tag), n)
        record(work, "armor-" + tag, out)
        print(tag, len(out), sum(x["reason"] == "delivered" for x in out), digest(out), flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3:])
