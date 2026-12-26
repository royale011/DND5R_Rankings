"""What the actual 17th-level parties can pay before attempting to enter 11c."""

import argparse
import json
from pathlib import Path

from . import coord_trials as sim
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import ROOT, write
from .validation import digest, encode, verify_bundle

HERE = Path(__file__).parent
BORDER = "Etherealness"
SPELLS = {BORDER: 125, "Dimension Door": 99}
SEATS = ("wizard", "cleric", "warlock", "rogue")
LAB = sim.LAB


def child(folder):
    files = LAB.base.files(folder)
    cfg = json.loads(files["workshop.json"])
    spells = sim.source.read("spells/spells-xphb.json")["spell"]
    for name, i in SPELLS.items():
        spell = spells[i]
        require(spell["name"] == name and spell["source"] == "XPHB", "changed resource")
        cfg["rules"][name] = {
            "ref": f"5etools-src/data/spells/spells-xphb.json#/spell/{i}",
            "row": spell,
            "sha256": digest(spell),
        }
    files["workshop.json"] = encode(cfg)
    install(
        files,
        "workshop.mjs",
        [
            (
                "  const armor=cast(",
                """  const border=cast('border','Etherealness',o=>phase==='prior'?[o.actorId]:[],()=>({ok:true,apply:true}),()=>{});
  const transfer=cast('transfer','Dimension Door',o=>phase==='prior'?[o.actorId]:[],()=>({ok:true,apply:true}),()=>{});
  const armor=cast(""",
            ),
            ("adapters:[link,call,", "adapters:[border,transfer,link,call,"),
        ],
    )
    return LAB.base.seal(folder.parent, files)


def requests(who):
    for rank in (7, 8, 9):
        for pos in (0, 1):
            yield {"who": who, "actors": [pos], "request": [[pos, "border", rank]]}
    for who0 in (0, 1, 2):
        yield {
            "who": who,
            "actors": [who0],
            "request": [[who0, "transfer", 5 if who0 == 2 else 4]],
        }
    for rank in (8, 9):
        yield {
            "who": who,
            "actors": [0],
            "request": [[0, "prior-link", 5], [0, "border", rank]],
        }


def trial(root, actors):
    rows = []
    for who, parent in actors.items():
        child0 = child(parent)
        verify_bundle(child0, child0.name)
        qs = list(requests(who))
        data = LAB.stone_days.jobs(
            [*LAB.stone_days.NODE, str(HERE / "workshop_scout.mjs"), str(child0)],
            qs,
            1,
            11,
        )
        rows.append([who, child0.name, data])
        print(who, data[0]["data"][1], flush=True)
    write(root / "probe.json", encode(rows))


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("out", type=Path)
    args = cli.parse_args()
    dest = args.out.resolve()
    require(
        not dest.exists() and not dest.is_relative_to(ROOT),
        "outside the source tree only",
    )
    parties, _ = sim.build(dest)
    trial(dest, parties)
