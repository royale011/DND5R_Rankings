"""The same spell and the same initiative. A witnessed collapse can motivate a sidestep."""

from pathlib import Path

from . import road_edition as ed
from .continuity_edition import opened, seal
from .convoy_edition import change

HERE = Path(__file__).parent


def build(root, parent):
    files = opened(parent)
    files["adventure/road_sight.mjs"] = (HERE / "road_sight.mjs").read_bytes()
    change(
        files,
        ed.TURNS,
        [
            (
                "import {readFileSync}",
                "import {describe,seek} from './road_sight.mjs';\nimport {readFileSync}",
            ),
            (" const medical=[];", " const medical=[];let patient=null;"),
            (
                "  note({action:'damage',id:r.id",
                """  if(r.team==='party'&&r!==pcs[1]&&witnesses.includes(pcs[1])&&before.hp>0&&!a.hp&&!a.dead)
    patient={id:r.id,at:clock(),point:r.xy.slice()};
  note({action:'damage',id:r.id""",
            ),
            (
                "  const v=view(i);let choice=chooseSteading(v);",
                """  if(i===1&&patient){
    const v0=view(i),seen=v0.allies.find(t=>t.id===patient.id);
    if(seen?.visible)patient=null;
    else if(r.area==='outside' && v0.own.bonus&& v0.spells.includes('Healing Word')&&orders[r.id].main==='auto'&&
       distance(r.xy,geometry.points.junction)<=90 && clock()-patient.at<=30 &&
       !v0.allies.some(t=>t.visible&&t.down)){
      const obstacles=bodies().filter(b=>b!==r&&visible(r,b)).map(describe);
      const risk=process.env.STEADING_RESPONSE==='exposed'?1:0;
      const path=seek({eye:r.xy,patient,obstacles,budget,risk});
      note({action:'seek-patient',id:r.id,from:r.xy,patient,obstacles,budget,risk,path});
      if(path){
        const cost=moveBody(r,path.to,budget,{area:'outside'});
        budget-=cost;
        const known=visible(r,byId.get(patient.id));
        note({action:'sight-after-move',id:r.id,cost,budget,point:r.xy,known});
        if(known)patient=null;
        if(!able(a)||gaps.size)return true;
      }
    }
  }
  const v=view(i);let choice=chooseSteading(v);""",
            ),
        ],
    )
    return seal(root / "units", files)
