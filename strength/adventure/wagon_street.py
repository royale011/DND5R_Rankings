"""Optional Chapter 2 street encounter after custody has passed to the store."""

import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import wagon_return as retreat
from .chain_catalog import read, require
from .continuity_edition import install, opened, seal
from .ritual_trials import load, record
from .validation import digest, encode

trial = retreat.trial
ed = trial.ed
HERE = Path(__file__).parent
RULES = {
    "village": (ed.MOD, "/adventureData/0/data/2/entries/7"),
    "arrival": (ed.MOD, "/adventureData/0/data/2/entries/4/entries/4"),
    "inn": (ed.MOD, "/adventureData/0/data/2/entries/6/entries/3/entries/1"),
    "Redbrand Ruffian": ("bestiary/bestiary-pabtso.json", "/monster/46"),
}
TIMES = ("evening", "morning")


def inputs():
    return {
        k: {"ref": f"5etools-src/data/{p}#{loc}", "sha256": digest(read(p, loc))}
        for k, (p, loc) in RULES.items()
    }


def build(dest, parent):
    dest.mkdir(exist_ok=True)
    files = opened(parent)
    data = json.loads(files[ed.ed.BIND])
    refs = inputs()
    require(refs == json.loads((HERE / "wagon_town.json").read_text()), "changed town")
    data["refs"].update(refs)
    name = "Redbrand Ruffian"
    obj = read(*RULES[name])
    require(
        obj["name"] == name
        and obj["ac"][0]["ac"] == 11
        and obj["hp"]["average"] == 16
        and obj["action"][0]["name"] == "Shortsword",
        "wrong opponent",
    )
    data["monsters"][name] = {
        "name": name,
        "ac": 11,
        "hp": 16,
        "dex": 0,
        "init": 0,
        "cr": 0.5,
        "save": [1, 0, 1, -1, -1, 0],
        "size": "M",
        "source": "PaBTSO",
        "speed": 30,
        "strength": 14,
        "type": "humanoid",
        "sourceRef": refs[name]["ref"],
    }
    files[ed.ed.BIND] = encode(data)
    install(
        files,
        "adventure/well_floor.mjs",
        [
            ("assert.ok(room==='road'||room==='h6');", "assert.ok(['road','h6','village'].includes(room));"),
            ("const last=room==='road'?60:20;", "const last=room==='h6'?20:60;"),
        ],
    )
    install(
        files,
        ed.ROOM,
        [
            ("const encounters={road:", "const encounters={village:{started:false,finished:false},road:"),
            (
                "const all=[...road,...den]",
                """const street=[-10,-5,5,10].map((y,i)=>make('Redbrand Ruffian','red-'+i,'village',[15,y,0]));
  const all=[...road,...den,...street]""",
            ),
            (
                "const local=()=>current==='road'?road:den",
                "const local=()=>current==='village'?street:current==='road'?road:den",
            ),
            (
                "n===2?'Multiattack':melee?'Scimitar':'Javelin'",
                "current==='village'?'Shortsword':n===2?'Multiattack':melee?'Scimitar':'Javelin'",
            ),
            (
                "    if(current==='road'&&retreat(r,round)){",
                """    if(current==='village'&&active().length===1){
      const speed=r.e.m.speed-(r.speedUntil===null?0:10),goal=[60,0,0];
      const threatened=day.party.some((a,j)=>able(a)&&near(pc[j],r.xy));
      own(frame.boundary.index,r.id,threatened?'Disengage':'Dash',ref(threatened?'Disengage':'Dash'),()=>{
        const next=frontMove(r.id,r.xy,goal,speed*(threatened?1:2),0,threatened);
        r.xy=next.point;
        if(near(r.xy,goal,0)){
          r.escaped=true;e.sceneDeparted=true;r.zone='manor';
          frame.events.push({adapterId:'ambush-source',effects:[transfer('village','manor',[r.id],frame.positions)],detail:{action:'manor-flight',id:r.id}});
        }
        return {feet:next.feet,escaped:r.escaped};
      });return true;
    }
    if(current==='road'&&retreat(r,round)){""",
            ),
            (
                "['road','h6'].includes(which)&&zone===(which==='road'?'junction':'h6')",
                "['road','h6','village'].includes(which)&&zone===(which==='road'?'junction':which)",
            ),
            ("need(which==='road'||lightUntil()>now", "need(which!=='h6'||lightUntil()>now"),
            (
                "certify:({now:t})=>which==='road'||lightUntil()>t",
                "certify:({now:t})=>which!=='h6'||lightUntil()>t",
            ),
            ("    status:()=>({road:", "    status:()=>({village:{...encounters.village},road:"),
        ],
    )
    install(
        files,
        ed.DAY,
        [
            ("  const edges=[", "  const edges=[['village','manor',60],"),
            (
                "  function acceptGoods(returning){",
                (HERE / "wagon_street.js.inc").read_text() + "  function acceptGoods(returning){",
            ),
            (
                "      overnight('village');",
                """      if(deal.street==='evening'&&!confront())return false;
      overnight('village');
      if(deal.street==='morning'&&!confront())return false;
      return true;""",
            ),
            (
                "      p.acceptGoods(true);",
                """      if(!p.acceptGoods(true))return stop('street-open');
      retrieve();""",
            ),
            (
                "    const score=evaluateObjectives(s,cardContracts['1A'],{missing:material});",
                """    if(trip.street&&!trip.street.marched)material.push({part:'guide',reason:'Town casualties or contest',sourceRef:ref('village')});
    const score=evaluateObjectives(s,cardContracts['1A'],{missing:material});""",
            ),
        ],
    )
    return seal(dest, files)


def run(root, base, out, n):
    require(1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "external")
    out.mkdir(exist_ok=True)
    codes = {k: build(out / "programs", root / "programs" / v).name for k, v in load(root, "links").items()}
    if (out / "links.gz").exists():
        require(load(out, "links") == codes, "drift")
    else:
        record(out, "links", codes)
    for timing in TIMES:
        for side in trial.SIDES:
            key = timing + "-" + side
            qs = [
                dict(x["q"], street=timing)
                for x in load(base, "deliver-" + side)
                if x["haul"]["received"] is not None
            ]
            if (out / (key + ".gz")).exists():
                continue
            print(key, len(qs), flush=True)
            raw = ed.ed.grid.play(out, codes, qs, side, n)
            record(out, key, raw)
            print(key, sum(x["delivered"] for x in raw), flush=True)


if __name__ == "__main__":
    run(*(Path(a) for a in sys.argv[1:4]), int(sys.argv[4]))
