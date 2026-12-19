"""Separate legal choices made during character growth. Never change style during combat."""

import argparse
import json
from pathlib import Path

from . import pursuit_report as prior
from . import pursuit_support as support
from . import shelter_breach as attack
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import ROOT, write
from .validation import digest, encode, verify_bundle

LAB = attack.LAB
STYLES = ("duel", "finesse", "dual")


def profile(parent, style):
    require(style in STYLES, "undeclared growth")
    working = attack.child(parent, "Fighter", style == "finesse")
    files = LAB.base.files(working)
    pick = json.loads(files["workshop.json"])
    rows = attack.core.prior.field.burden_sheets.read("feats.json")["feat"]
    index = 298 if style == "dual" else 95
    feat = rows[index]
    require(
        feat["name"] == ("Two-Weapon Fighting" if style == "dual" else "Dueling")
        and feat["source"] == "XPHB"
        and feat["category"] == "FS",
        "style changed",
    )
    pick["rules"]["Style"] = {
        "row": feat,
        "ref": f"5etools-src/data/feats.json#/feat/{index}",
        "sha256": digest(feat),
    }
    files["workshop.json"] = encode(pick)
    install(
        files,
        "workshop_exit.mjs",
        [
            (
                "      const hits=[];\n      for(let n=0;n<kit.count&&column().hp>0;n++){",
                """      const style=rules.Style.row.name;
      const twin=style==='Two-Weapon Fighting';
      const gear=inventory.forActor(seat).read().held;
      need(twin ? gear.length===2 && gear.some(x=>x.id==='cleric-5'&&inventory.inspect(x.id).uid==='Shortsword|XPHB') :
         gear.length===1 && style==='Dueling','incompatible hands');
      // Shortsword opens the attack. The scimitar grants the Nick attack
      // once on the ordinary action. Vex requires a creature.
      const hits=[];
      const nick=twin&&!burst;
      for(let n=0;n<kit.count+Number(nick)&&column().hp>0;n++){""",
            ),
            (
                "const index=(burst?kit.count:0)+n;",
                "const index=n===3?6:(burst?kit.count:0)+n;",
            ),
            ("mod+(rage?4:0)", "mod+(twin?0:2)"),
            (
                "type:kit.type,radiant:light",
                "type:twin&&n===0?'piercing':kit.type,radiant:light",
            ),
            (
                "hits.push({index,faces,",
                "hits.push({blade:twin&&n===0?'Shortsword':kit.weapon,index,faces,",
            ),
            (
                "weapon:kit.weapon,hand:kit.item,mod,prof,",
                "weapon:kit.weapon,hand:kit.item,mod,prof,style,nick,",
            ),
        ],
    )
    return LAB.base.seal(working.parent, files)


def driver():
    files = attack.driver()
    install(
        files,
        "driver.mjs",
        [
            (
                "  mark('turn-corner');",
                """  mark('turn-corner');
  if(q.style==='dual')change('cleric','hold','cleric-5');""",
            )
        ],
    )
    return files


def schedule():
    for s in STYLES:
        for g in ("two", "now"):
            for arm in ("mixed", "physical"):
                yield "Fighter", g, s, arm


def sample(who, gate, style, opt, n=attack.core.prior.field.N):
    return [
        {**r, "style": style, **({"shopping": "rapier"} if style == "finesse" else {})}
        for r in attack.sample(who, gate, "linked", opt, n)
    ]


def run(root, out, workers, pilot=False):
    require(
        not root.is_relative_to(ROOT)
        and not out.is_relative_to(ROOT)
        and not out.exists(),
        "external only",
    )
    out.mkdir(parents=True)
    cfg = json.loads((root / "entry/complete.json").read_bytes())
    base = root / "all/bases/workshop_exit" / cfg["actors"]["Fighter"]
    verify_bundle(base, base.name)
    parent = support.version(base)
    require(
        parent.name
        == json.loads((prior.PUBLIC / "manifest.json").read_bytes())["extra"][
            "versions"
        ]["Fighter"],
        "changed fighter",
    )
    dr = LAB.base.seal(out, driver()) / "driver.mjs"
    versions = {s: profile(parent, s) for s in STYLES}
    records = []
    for key in schedule():
        if pilot and (key[1] != "two" or key[3] != "mixed"):
            continue
        qs = sample(*key, n=1 if pilot else attack.core.prior.field.N)
        rows = attack.core.prior.field.execute(dr, versions[key[2]], qs, workers)
        name = "-".join(key)
        write(out / (name + ".jsonl"), LAB.stone_days.lines(rows))
        records.append([name, digest(rows)])
        print(
            name, len(rows), sum(b["pillars"][0]["hp"] == 0 for b in rows), flush=True
        )
    for f in [dr.parent, *versions.values()]:
        verify_bundle(f, f.name)
    write(
        out / "complete.json",
        encode(
            {
                "rankEligible": False,
                "pilot": pilot,
                "driver": dr.parent.name,
                "versions": {k: v.name for k, v in versions.items()},
                "records": records,
            }
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--pilot", action="store_true")
    args = p.parse_args()
    run(args.root.resolve(), args.out.resolve(), args.workers, args.pilot)
