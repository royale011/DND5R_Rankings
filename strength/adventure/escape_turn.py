"""Turn the rogue's actual bonus action into a Dash on a previously committed exit."""

import argparse
import json
from pathlib import Path

from . import coord_trials as source
from . import corridor_trials
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import ROOT, write
from .validation import digest, encode, verify_bundle

LAB = source.LAB


def child(parent):
    files = LAB.base.files(parent)
    record = json.loads(files["exit.json"])
    row = source.source.read("class/class-rogue.json")["classFeature"][27]
    require(
        row["name"] == "Cunning Action"
        and row["source"] == "XPHB"
        and row["level"] == 2,
        "bad feature",
    )
    record["rules"]["Cunning Action"] = {
        "ref": "5etools-src/data/class/class-rogue.json#/classFeature/27",
        "row": row,
        "sha256": digest(row),
    }
    files["exit.json"] = encode(record)
    install(
        files,
        "workshop_exit.mjs",
        [
            (
                "    const dash=simple(",
                """    const fast=simple('cunning-dash','Cunning Action','bonus',o=>{
      const id=o.actorId,a=actor(id);
      return id==='rogue' && c.active===id && able(id) && live() && a.p.cls==='Rogue' && a.p.level===17 &&
        at(id)==='11c' && a.bonus && c.free(id,'bonus') && !openMain(id) && disengaged && movement(id)>0?[{}]:[];
    },ctx=>{
      const id=ctx.actorId,a=actor(id),prior=left,feet=movement(id);
      a.bonus=false;left+=feet;
      logAt('cunning-dash',{id,action:ctx.actionId,prior,feet,available:left,remaining:a.bonus,disengaged});
    });
    const dash=simple(""",
            ),
            ("adapters:[study,rapid,", "adapters:[fast,study,rapid,"),
        ],
    )
    return LAB.base.seal(parent.parent, files)


def driver():
    files = source.driver()
    install(
        files,
        "driver.mjs",
        [
            (
                "        spend(find(t.round >= 4 ? 'withdraw-dash' : 'withdraw-disengage'));",
                """        if(id==='rogue' && here.room==='11c' && find('withdraw-disengage') && h.party.actors[3].actor.bonus) {
          assert.ok(spend(find('withdraw-disengage')));
          if(find('cunning-dash'))assert.ok(spend(find('cunning-dash')));
        }else spend(find(t.round >= 4 ? 'withdraw-dash' : 'withdraw-disengage'));""",
            ),
            (
                "['initiative-dice','vessel-test'",
                "['cunning-dash','pc-turn','initiative-dice','vessel-test'",
            ),
        ],
    )
    return files


def schedule():
    for who in source.trial.SEATS:
        for order in source.RINGS:
            for plan in ("direct", "clock"):
                yield who, order, plan, "51b"


def run(root, out, workers):
    require(
        not out.exists()
        and not out.is_relative_to(ROOT)
        and not root.is_relative_to(ROOT),
        "external only",
    )
    out.mkdir()
    spec = json.loads((root / "design.json").read_bytes())
    entry = LAB.base.seal(out, driver()) / "driver.mjs"
    versions = {}
    records = []
    for key in schedule():
        who = key[0]
        if who not in versions:
            parent = root / "bases/workshop_exit" / spec["actors"][who]
            verify_bundle(parent, parent.name)
            versions[who] = child(parent)
        rows = source.replay(entry, versions[who], source.query(*key, 64), workers)
        k = "-".join(key)
        write(out / (k + ".jsonl"), LAB.stone_days.lines(rows))
        records.append([k, digest(rows)])
        print(
            k,
            len(rows),
            sum(any(e["type"] == "cunning-dash" for e in b["effects"]) for b in rows),
            flush=True,
        )
    write(
        out / "complete.json",
        encode(
            {
                "rankEligible": False,
                "pins": corridor_trials.evidence(),
                "driver": entry.parent.name,
                "actors": {k: v.name for k, v in versions.items()},
                "rows": records,
            }
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    run(a.root.resolve(), a.out.resolve(), a.workers)
