"""Preserve both grid rules. Index only known bodies for a single party-member plan."""

from pathlib import Path

import dispatch

from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import install, opened, seal

HERE = Path(__file__).parent


def derive(day, original):
    require(day == "2A", "expected street")
    source = dispatch.derive(day, original)
    files = opened(source)
    move = "adventure/giants_turns.mjs"
    install(
        files,
        move,
        [
            (
                " function blockAt(r,xy,known=null){",
                (HERE / "street.inc").read_text() + "\n function blockAt(r,xy,known=null){",
            ),
            (
                "planWalk(r,known,blockAt,hostile",
                "planWalk(r,known,streetPlan(r,known,budget),hostile",
            ),
            (
                """const distanceAt=xy=>range(riderReach?{...byId.get(r.rider),xy:xy.map((n,i)=>n+r.riderOffset[i])}:{...r,xy},goal.excavation?pit:goal);""",
                """const subject=riderReach?byId.get(r.rider):r;
  const foot={id:subject.id,width:subject.width,z:subject.z,xy:r.xy};
  const distanceAt=xy=>{
    foot.xy=riderReach?xy.map((n,i)=>n+r.riderOffset[i]):xy;
    return range(foot,goal.excavation?pit:goal);
  };""",
            ),
        ],
    )
    install(
        files,
        "adventure/aftermath_distance.mjs",
        [
            (
                """  assert.ok(
    x % 5 === 0 && y % 5 === 0 && z % 5 === 0,""",
                """  if(!(x % 5 === 0 && y % 5 === 0 && z % 5 === 0))assert.ok(false,""",
            )
        ],
    )
    geo = "adventure/giants_geometry.mjs"
    # Cache only corners. Recompute current cover, including all active obstacles.
    install(
        files,
        geo,
        [
            (
                "export function sight(a,b,obstacles){\n const corners=(r,mid=false)=>",
                """const lastCorners=new WeakMap();
function corners(r,mid=false){
 const x=r.xy[0],y=r.xy[1],z=r.z??0,w=r.width,h=r.height;
 let v=lastCorners.get(r);
 if(!v||v.x!==x||v.y!==y||v.z!==z||v.w!==w||v.h!==h){
   v={x,y,z,w,h};lastCorners.set(r,v);
 }
 const key=mid?'center':'full';
 if(v[key])return v[key];
 return v[key]=""",
            ),
            (
                " const target=corners(b),clear=(p,q)=>",
                "}\nexport function sight(a,b,obstacles){\n const target=corners(b),clear=(p,q)=>",
            ),
        ],
    )
    return seal(source.parent, files)
