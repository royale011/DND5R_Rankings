"""Bind the first-level Rogue's actual Sleight of Hand and isolate check sequences."""

import json
import sys
from pathlib import Path

from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha
from .validation import digest, encode, verify_bundle


def origin(base):
    card = json.loads((base / "card.json").read_bytes())
    gear = base.parent / card["native"]
    verify_bundle(gear, gear.name)
    require(
        all(x["pick"] == "Rogue:1:0:0:0:0" for x in card["members"]),
        "not the selected crew",
    )
    selected = json.loads((gear / "packet.json").read_bytes())["selections"][
        card["members"][0]["pick"]
    ]
    path = "docs/work-notes/base-class-trial/cards.py"
    pin = sha((ROOT / path).read_bytes())
    require(
        pin == "421083ac7037dcdd1dcb91a777c2de34bde322981226f25a640647c880ee846f",
        "unreviewed selection",
    )
    sys.path.insert(0, str((ROOT / path).parent))
    try:
        import cards

        require(Path(cards.__file__).resolve() == ROOT / path, "different card import")
    finally:
        sys.path.pop(0)
    hero = cards.Card(selected["identity"], selected["level"])
    p = selected["profile"]
    require(
        hero.cls == "Rogue"
        and hero.lv == 1
        and not hero.gear
        and not p["gear"]
        and hero.trained("Sleight")
        and not hero.expert("Sleight")
        and hero.prof == p["pb"] == 2
        and hero.stat("dex") == p["stat"][1] == 3
        and hero.mod("Sleight", "dex") == 5,
        "unsupported bonus",
    )
    return {
        "source": path,
        "sha256": pin,
        "selection": selected["sourceId"],
        "trained": True,
        "expertise": False,
        "modifier": 5,
    }


def upgrade(base, paired):
    files = {x: (base / x).read_bytes() for x in verify_bundle(base, base.name)}
    files["qualification.json"] = encode(origin(base))
    install(
        files,
        "museum.mjs",
        [
            (
                "  const info=party.information;",
                """  const applied=JSON.parse(readFileSync(resolve(dir,'qualification.json')));
  for(const pc of party.actors){
    const skills=bases.get(pc.id);
    need(pc.selection===applied.selection && pc.actor.p.level===1 && pc.actor.p.stat[1]===3,'unverified rogue');
    for(const method of ['unlatch','swap']){
      need(skills[method].kind==='ability-only','already applied');
      skills[method]={...skills[method],kind:'skill',skill:'Sleight of Hand',modifier:applied.modifier,
        field:'stat.1 + proficiency',proof:applied.sha256};
    }
  }
  const info=party.information;""",
            )
        ],
    )
    if paired:
        install(
            files,
            "museum.mjs",
            [
                (
                    "  const checked=(actor,method,dc)=>",
                    """  const ordinal=new Map();
  function personal(actor,method){
    const key=actor+'/'+method;
    const n=1+(ordinal.get(key)??0);
    ordinal.set(key,n);
    for(let j=0;j<32;j++){
      const prefix=JSON.stringify(['1C/check',seed,actor,method,n,j]);
      const face=createHash('sha256').update(prefix).digest().readUInt32BE();
      if(face < 2**32 - (2**32%20))return 1+face%20;
    }
    throw Error('invalid draw');
  }
  const checked=(actor,method,dc)=>""",
                ),
                (
                    "roll=dice.sum(1,20),total=roll+basis.modifier",
                    "roll=personal(actor,method),total=roll+basis.modifier",
                ),
            ],
        )
    return seal(base.parent, files)


def compare(root, workers):
    from . import retry_local as local

    root = Path(root).resolve()
    require(
        not root.is_relative_to(ROOT) and not root.exists(), "fresh external directory"
    )
    target, _ = local.prepare("1C", root)
    app = target["museum"]
    schedule = local.plan("1C")["museum"]
    meta = []
    for label, paired in (("trained", False), ("aligned", True)):
        batch = [x for x in schedule if paired or x["path"] == "latch"]
        folder = upgrade(app, paired)
        data = local.stone_days.jobs(
            [*local.stone_days.NODE, str(HERE / "retry_museum.mjs"), str(folder)],
            batch,
            workers,
            3,
        )
        verify_bundle(folder, folder.name)
        meta.append([label, folder.name, digest(batch), digest(data)])
        local.write(
            root / (label + ".jsonl"), b"".join(encode(x) + b"\n" for x in data)
        )
        print(label, len(data), flush=True)
    local.write(root / "seal.json", encode(meta))


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("work", type=Path)
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    compare(args.work, args.workers)
