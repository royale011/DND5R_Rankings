"""Change only the Initiative roll for groups of identical monsters."""

import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import captive_runs as trial
from .chain_catalog import read, require
from .continuity_edition import install, opened, seal
from .ritual_trials import load, record
from .validation import digest, encode, verify_bundle

ed = trial.ed
ARMS = ("ordinary", "blunt", "able", "adapt", "close", "unguided")
RULE = "/bookData/0/data/1/entries/16/entries/2/entries/2"


def authority():
    r = read("book/book-xphb.json", RULE)
    require(
        r["name"] == "Initiative" and "a group of identical creatures" in r["entries"][0],
        "changed initiative",
    )
    return {"ref": "5etools-src/data/book/book-xphb.json#" + RULE, "sha256": digest(r)}


def build(out, program):
    files = opened(program)
    out.mkdir(exist_ok=True)
    data = json.loads(files[ed.BIND])
    data["refs"]["initiative-group"] = authority()
    files[ed.BIND] = encode(data)
    install(
        files,
        ed.ROOM,
        [
            (
                "  const cp=settings(deal.captive);",
                """  const initiativeGroups=new Map();
  function grouped(room,unit,who,penalty,draw){
    // Retain the first member's ordinary event address. A surprised
    // subgroup cannot impose Disadvantage on an alert neighbor.
    const type=unit?.name??who;
    const key=JSON.stringify([room,type,penalty]);
    if(!initiativeGroups.has(key))initiativeGroups.set(key,{source:who,result:draw()});
    const {source,result}=initiativeGroups.get(key);
    (observed.initiative??=[]).push({room,who,type,penalty,source,faces:result.v});
    return result;
  }
  const cp=settings(deal.captive);""",
            ),
            (
                "const r=edgeRoll('initiative',false,disadvantage,who);",
                """const single=()=>edgeRoll('initiative',false,disadvantage,who);
          const r=member?single():grouped(which,room[i],who,disadvantage,single);""",
            ),
            (
                "const first=d.die(20);\n        return kind==='pc'&&which==='road'?Math.min(first,d.die(20)):first;",
                """if(kind!=='pc')return grouped(which,rs[i],who,false,()=>{
          const value=d.die(20);return {v:[value],value};
        }).value;
        const first=d.die(20);
        return which==='road'?Math.min(first,d.die(20)):first;""",
            ),
        ],
    )
    return seal(out, files)


def run(source, out, n):
    require(
        1 <= n <= 16 and all(not f.resolve().is_relative_to(ROOT.resolve()) for f in (source, out)),
        "external",
    )
    out.mkdir(exist_ok=True)
    codes = {
        k: build(out / "programs", source / "programs" / v).name for k, v in load(source, "links").items()
    }
    if (out / "links.gz").exists():
        require(load(out, "links") == codes, "different execution")
    else:
        record(out, "links", codes)
    parents = {}
    for name in ARMS:
        for side in trial.SIDES:
            prior = parents.get((trial.POLICIES[name][0], side))
            qs = trial.questions(side, name, prior)
            key = name + "-" + side
            print(key, len(qs), flush=True)
            if (out / (key + ".gz")).exists():
                raw = load(out, key)
            else:
                raw = ed.grid.play(out, codes, qs, side, n)
                record(out, key, raw)
            rows = trial.combine(side, name, prior, raw)
            if name in ("ordinary", "blunt"):
                parents[name, side] = rows
            print(key, len(raw), sum(x["delivered"] for x in rows.values()), flush=True)
    for code in codes.values():
        verify_bundle(out / "programs" / code, code)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
