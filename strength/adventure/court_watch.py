"""Area 32 from the same pre-court party and the published map's occupied cells."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import handoff_door, terms, truce_relief
from .chain_catalog import read, require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest, encode

HERE = Path(__file__).parent
DOC = "adventure/adventure-tftyp-dit.json"
PREFIX = "/adventureData/0/data/1/entries/"
MAPS = {
    "player": (
        "6/entries/11",
        "002-dit02.webp",
        "c0e2a403c070a8468cf49c12b60c1bc5e0e1b42da77aa75c02d936132e577998",
    ),
    "court": (
        "9/entries/2",
        "008-dit05.webp",
        "fff7d134d7f6d26a12e3114daab3075f89096ddb2a06c048cc4eb4dc013e9244",
    ),
}
# Clockwise around the court beginning at the NW corner. Internal labels are
# never exits or suggestions visible to the searcher. B* and C* are empty.
KEY = ("A", "B", "B*", "C", "C*", "C*", "D", "C", "C", "D", "C*", "C*")
HOMES = {"evoker": 1, "apprentice-cell": 3, "cell-southeast": 7, "cell-southwest": 8}


def inputs():
    out = {}
    for name, (path, file, sha) in MAPS.items():
        row = read(DOC, PREFIX + path)
        require(row["href"]["path"] == "adventure/TftYP-DiT/" + file, "new map")
        out[name] = {"ref": PREFIX + path, "meta": digest(row), "image": sha}
    for path in (
        "5/entries/4/entries/4",
        "5/entries/4/entries/5",
        "5/entries/5",
        "5/entries/6",
        "5/entries/7",
        "5/entries/9",
        "6/entries/10",
        "9/entries/5",
        "9/entries/6",
    ):
        out[PREFIX + path] = digest(read(DOC, PREFIX + path))
    return out


def files_at(base):
    require(base.name == truce_relief.PARENT, "old party")
    files = opened(base)
    files["ward.json"] = encode(dict(inputs=inputs(), key=KEY, guard=HOMES))
    scene = "doomvault_approach.mjs"
    raw = files[scene].decode()
    old = raw[
        raw.index("    if(area(id)==='32'&&guard") : raw.index(
            "    if(area(id)==='31'&&at('phaia')==="
        )
    ]
    change(
        files,
        scene,
        [
            (
                "  const keys=[];",
                """  // Project firing positions relative to the common approach, not a
  // full map. The 3 kneeling residents remain at the monument. Four
  // sleepers emerge through different doors or use the old assembly point.
  const recruits=['evoker','apprentice-cell','cell-southeast','cell-southwest'];
  const mounts=['cell32b','cell32c','cell32se','cell32sw'];
  const entryPoints=[[65,15],[55,25],[15,15],[15,-15]];
  const mouths=entryPoints.map(([x,y],i)=>{
    const id='mouth'+i;
    loc(id,'32',B,[x,y,0]);
    if(i>=2){loc(mounts[i],'32',B,[x-10,y,0]);link('post32',mounts[i],30);}
    else place(mounts[i]).xyz=[x+(i===0?10:0),y+(i?10:0),0];
    link(mounts[i],id,10);
    return id;
  });
  function bell(id,reason){
    if(area(id)!=='32'||armedCells.size)return;
    for(const g of recruits){
      const d=lane('cell',g).die(4);
      armedCells.set(g,clock()+6*(1+d));
      note('court-response',{source:id,reason,guard:g,home:at(g),die:d,due:armedCells.get(g)});
    }
  }
  const keys=[];""",
            ),
            (
                "    spawn('apprentice-cell','Thayan Apprentice','cell32c');",
                """    for(let i=1;i<4;i++)spawn(recruits[i],'Thayan Apprentice',mounts[i]);""",
            ),
            (
                old,
                "    if(w.proposal.deployment==='count'&&guard)bell(id,'visible intrusion');\n",
            ),
            ("fired=p.t;ammo--;", "bell(ctx.actorId,'shot');fired=p.t;ammo--;"),
            (
                "      applyHits(hits);if(u)settleUrn",
                "      bell(ctx.actorId,'guard attack');applyHits(hits);if(u)settleUrn",
            ),
            (
                "},apply(_ctx,{payload}){applyHits(payload.hits);}",
                "},apply(ctx,{payload}){bell(ctx.actorId,'spell');applyHits(payload.hits);}",
            ),
            (
                "if(armedCells.has(id)&&!r.ready&&clock()>=armedCells.get(id))return 'post32';",
                """if(armedCells.has(id)&&!r.ready&&clock()>=armedCells.get(id))
       return w.proposal.deployment==='doors'?mouths[recruits.indexOf(id)]:'post32';""",
            ),
            (
                "if(armedCells.has(ctx.actorId))hostile.get(ctx.actorId).ready=true;",
                """if(armedCells.has(ctx.actorId)){
        const id=ctx.actorId;
        if(!hostile.get(id).ready)note('court-awake',{guard:id,due:armedCells.get(id),foot:payload.to,origin:payload.from});
        hostile.get(id).ready=true;
      }""",
            ),
        ],
    )
    change(
        files,
        "doomvault_approach_policy.mjs",
        [
            (
                "evade:process.env.VAULT_POLICY.startsWith('defend-')?[]:['evoker','apprentice-cell']",
                "evade:process.env.VAULT_POLICY.startsWith('defend-')?[]:['evoker','apprentice-cell','cell-southeast','cell-southwest']",
            ),
        ],
    )
    return files


def build(root):
    require(not root.resolve().is_relative_to(ROOT.resolve()), "use external workspace")
    return seal(root / "vault", files_at(terms.build(root)))


def driver():
    v = terms.driver()
    require(
        v.count("proposal:{strict:") == 1
        and v.count("return {q,decision,activity,") == 1,
        "changed observer",
    )
    return v.replace(
        "proposal:{strict:", "proposal:{deployment:q.deployment,strict:"
    ).replace(
        "return {q,decision,activity,",
        """const responses=r.history.filter(e=>['court-response','court-awake'].includes(e.kind));
 const residents=r.positions.filter(e=>['evoker','apprentice-cell','cell-southeast','cell-southwest'].includes(e.id));
 const courtStart=audit.findIndex(e=>e.type==='completion'&&e.adapterId==='cross-white');
 const preCourt=hash(audit.slice(0,courtStart<0?audit.length:courtStart));
 const endRoom=r.positions.filter(e=>['thayan35','troll35'].includes(e.id)||/^(orc|gnoll)35-/.test(e.id)).map(e=>[e.id,e.at,e.hp,e.dead]);
 const scuffle=r.damage.filter(e=>/^(orc|gnoll)35-/.test(e.id)&&e.before.hp>0&&e.after.dead).map(e=>[e.at,e.id]);
 return {q,responses,residents,preCourt,endRoom,scuffle,decision,activity,""",
    )


def plans(label):
    require(label in ("count", "rally", "doors"), "unknown deployment")
    for q in terms.registered("assured"):
        yield q | dict(deployment=label)


if __name__ == "__main__":
    root = Path(sys.argv[1])
    handoff_door.execute(
        root,
        int(sys.argv[2]),
        build(root),
        driver(),
        "garrison",
        [q for label in sys.argv[3:] for q in plans(label)],
    )
