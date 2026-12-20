"""After a real knockout, test whether the last lethal ray is essential."""

import base64
import gzip
import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import chime_knock as older
from .chain_catalog import read, require
from .continuity_edition import install, opened, seal
from .stone_days import NODE, jobs
from .validation import digest, encode, verify_bundle

# The reaction to a failed Wisdom save is declared before the scene.
MODES = {"no-ray": (0, False), "four": (4, False), "shape": (4, True)}


def edition(root, base):
    files = opened(older.edition(root, base, "strict"))
    beast = read("bestiary/bestiary-xmm.json", "/monster/160")
    require(
        beast["name"] == "Frog"
        and str(beast["cr"]) == "0"
        and beast["hp"]["average"] == 1
        and not any("Legendary Resistance" in t["name"] for t in beast["trait"]),
        "unsupported form",
    )
    install(
        files,
        older.NPC,
        [
            (
                "ac:acOf(row),dead:hp===0,banished,incapacitated,legendary});",
                "ac:shape?11:acOf(row),dead:hp===0,banished,incapacitated,legendary:shape?0:legendary,suspended:shape?legendary:0,temp:Number(shape)});",
            ),
            ("...result,legendaryRemaining:legendary", "...result,legendaryRemaining:shape?0:legendary"),
            ("x,banished,incapacitated,legendary])", "x,banished,incapacitated,legendary,shape])"),
            (
                "  let asleep=false;",
                """  let asleep=false,shape=false;
  function changed(){
    if(shape&&pc('Bard').con!=='Polymorph')throw Error('must restore the previous form before proceeding');
    return shape;
  }""",
            ),
            ("=>({asleep,called:5-legendary,", "=>({asleep,shape:changed(),called:5-legendary,"),
            (
                "if(!asleep||hp!==1||name!=='Disintegrate'||conf.stat!=='dex')",
                "if(!asleep||hp!==1||shape||!['Polymorph','Disintegrate'].includes(name))",
            ),
            (
                "    const previous=legendary;",
                """    if(name==='Polymorph'){
      // Unconscious makes only the Str and Dex saves automatic failures.
      // This remains a real Wisdom save by the original stat block.
      const prior=legendary,die=dice.begin('save',id,name).die(20),bonus=Number(row.save.wis);
      const failed=die+bonus<playerDC;
      const change=failed&&decline&&prior===1;
      const spend=failed&&!change;
      if(spend)--legendary;
      if(!change)a.con='';
      else{
        if(id!=='Bard'||a.con!=='Polymorph')throw Error('shape without paid concentration');
        shape=true;
      }
      note('challenged',{id,round,turn,name,rank,dc:playerDC,prior,beforeHp:hp,denied:false,
        bonus,stat:'wis',die,failed,tolerate:change,spend,left:legendary,afterHp:hp,
        form:change?'Frog':null,temp:Number(change)});
      return;
    }
    const previous=legendary;""",
            ),
            ("const tolerate=decline&&legendary===1;", "const tolerate=false;"),
            (
                "    return resolve({id,hp,remaining:legendary,usesLeft,",
                """    if(changed()){
      if(hp!==1||legendary!==1||id!=='Rogue')throw Error('invalid replacement');
      // The creature's own HP, not the temporary HP of its form.
      return {...resolve({id,hp,remaining:0,usesLeft,policy:'strict',save:null,bonus:-4}),
        changed:true,suspended:legendary};
    }
    return resolve({id,hp,remaining:legendary,usesLeft,""",
            ),
        ],
    )
    install(
        files,
        older.POLICY,
        [
            ("function play(s,{forecast,", "function play(s,{limit,forecast,"),
            ("export function expedition({forecast=", "export function expedition({limit=4,forecast="),
            ("play(scene.player,{forecast,", "play(scene.player,{limit,forecast,"),
            ("if(id==='Wizard'&&rays&&confirmedRays<5)", "if(id==='Wizard'&&rays&&confirmedRays<limit)"),
            (
                "            if((!rays||confirmedRays===5)&&v.chime>0",
                """            if(id==='Bard'&&confirmedRays===limit&&!target.shape&&target.called<5){
              const rank=[4,5,6,7,8,9].find(j=>v.own.state.slots[j-1]);
              if(rank&&cast(s,id,'Polymorph',rank))continue;
            }
            if((target.shape||target.called===5)&&v.chime>0""",
            ),
        ],
    )
    return seal(root, files)


def questions(k):
    limit, decline = MODES[k]
    return [dict(q, limit=limit, decline=decline, maxRounds=28) for q in older.questions("guarded")]


def run(root, out, n):
    require(
        1 <= n <= 16 and all(not v.resolve().is_relative_to(ROOT.resolve()) for v in (root, out)),
        "external folders",
    )
    out.mkdir()
    parent = older.suite.original.dismantle_edition.build(root)
    p = edition(root, parent)
    for k in MODES:
        qs = questions(k)
        lines = jobs([*NODE, str(p / "adventure/chime_target.mjs")], qs, n, 3)
        rows = [json.loads(gzip.decompress(base64.b64decode(a, validate=True))) for a in lines]
        require([v["q"] for v in rows] == qs, "unpaired")
        (out / (k + ".gz")).write_bytes(gzip.compress(encode({"program": p.name, "trials": rows}), mtime=0))
        print(k, len(rows), sum(v["won"] for v in rows), digest(rows), flush=True)
        verify_bundle(p, p.name)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
