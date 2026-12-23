"""Mixed level-one seats for the watch. No combat resources are fabricated."""

import json
import sys
from pathlib import Path
from unittest.mock import patch

from strength.storage import ROOT

from . import aftermath_edition as seat
from . import museum_watch_edition, party_edition, shaft_reference
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .live_pilot import sha
from .validation import encode

HERE = Path(__file__).parent
BASE = "daea5b13265dab011498bd599d70c90fd0b5e1fd11fe666c9d8db432f5ea363d"
ROSTER = "fda0fa55d2ce26377a2cee59018764283e4e5e2572a312487a06c0196961ce5c"
CLASSES = (
    "Wizard",
    "Cleric",
    "Warlock",
    "Rogue",
    "Bard",
    "Fighter",
    "Barbarian",
    "Sorcerer",
    "Paladin",
    "Ranger",
    "Druid",
    "Monk",
    "Artificer",
)
SEATS = ("examined", "one", "two", "three")
TEAMS = {
    "learned": ("Wizard", "Cleric", "Fighter"),
    "patrol": ("Bard", "Paladin", "Ranger"),
}


def pick(c):
    return c + ":1:0:0:0:0"


def qualify(work):
    require(not work.resolve().is_relative_to(ROOT.resolve()), "external")
    prev = museum_watch_edition.build(work, [pick("Rogue")] * 4)
    p = party_edition.build(work, [pick(c) for c in CLASSES])
    require((prev.name, p.name) == (BASE, ROSTER), "unreviewed card")
    files = opened(p)
    with patch.dict(seat.PINS, shaft_reference.PINS):
        key, ref, proof = seat.ordinary(files, 1, "examined")
    require(ref["profile"]["hp"] == 8 and key == pick("Ref"), "ordinary")
    native = seal(work, files)
    raw = json.loads(files["packet.json"])
    # Some native skill packet rows do not have a Sleight column.
    folder = ROOT / "docs/work-notes/base-class-trial"
    require(
        sha((folder / "cards.py").read_bytes())
        == "421083ac7037dcdd1dcb91a777c2de34bde322981226f25a640647c880ee846f",
        "class choice drift",
    )
    sys.path.insert(0, str(folder))
    try:
        import cards

        require(
            Path(cards.__file__).resolve() == folder / "cards.py", "wrong skill table"
        )
        stats = {}
        for name in (*CLASSES, "Ref"):
            sel = ref if name == "Ref" else raw["selections"][pick(name)]
            c = cards.Card(name, 1)
            require(
                sel["profile"]["stat"]
                == [c.stat(k) for k in ("str", "dex", "con", "int", "wis", "cha")],
                name + " abilities",
            )
            stats[name] = dict(
                selection=sel["sourceId"],
                sleight=c.mod("Sleight", "dex"),
                proficient=c.trained("Sleight"),
                tools=name in ["Rogue", "Artificer"],
                investigate=c.mod("Investigation", "int"),
                arcana=c.mod("Arcana", "int"),
                dex=c.stat("dex"),
                power=c.stat("str"),
            )
    finally:
        sys.path.pop(0)
    return prev, native, stats


def build(work):
    old, native, stats = qualify(work)
    files = opened(old)
    card = json.loads(files["card.json"])
    card.update(native=native.name, base=old.name, roles=stats, members=[], teams=TEAMS)
    files["card.json"] = encode(card)
    change(
        files,
        "museum.mjs",
        [
            (
                "openMuseum({condition='gala',seed=924}",
                "openMuseum({condition='gala',seed=924,subject='Rogue',team='learned'}",
            ),
            (
                "  const schedule=schedules[condition],dice=new Dice(seed),ids=card.members.map(m=>m.id);",
                """  const ids=['examined','one','two','three'];
  need(Object.hasOwn(card.roles,subject)&&Object.hasOwn(card.teams,team),'not a qualified seat');
  const names=[subject,...card.teams[team]],members=ids.map((id,i)=>({id,pick:names[i]+':1:0:0:0:0'}));
  const schedule=schedules[condition],dice=new Dice(seed);""",
            ),
            ("members:card.members.map(", "members:members.map("),
            (
                "a.identity==='Rogue'&&a.actor.p.level>=1&&a.actor.p.level<=4),'not one shared native Tier-1 Rogue party'",
                "a.identity===names[ids.indexOf(a.id)]&&a.actor.p.level===1),'unbound party'",
            ),
            (
                "  const info=party.information;",
                """  const talents={};
  for(const m of party.actors){
    const b=bases.get(m.id),s=card.roles[m.identity];
    need(m.selection===s.selection&&s.dex===m.actor.p.stat[1]&&b.investigate.modifier===s.investigate&&s.arcana===(m.actor.p.mod.Arcana??m.actor.p.stat[3]),'skills '+m.identity);
    for(const name of ['swap','unlatch'])b[name]={...b[name],modifier:s.sleight,skill:'Sleight of Hand',kind:'skill',field:'Dexterity and proficiency'};
    talents[m.id]={name:m.identity,...s};
  }
  const info=party.information;""",
            ),
            (
                "const player=Object.freeze({ids:",
                "const player=Object.freeze({talents,ids:",
            ),
        ],
    )
    return seal(work, files)


if __name__ == "__main__":
    print(build(Path(sys.argv[1])))
