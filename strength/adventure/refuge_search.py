"""Reachability of the bedside after sustained quiet. Do not assign a kill or a capture."""

import sys
from pathlib import Path

from . import refuge_relief as relief
from . import rejoin, roving
from .chain_catalog import read, require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest, encode

PARENT = "87d9203cfc018980f2366310953b7bcc5f39dc347b3a5fa7aaa7c1b6577e6f0d"


def build(root):
    p = root / "vault" / PARENT
    if not p.exists():
        p = relief.build(root)
    require(p.name == PARENT, "wrong witness")
    f = opened(p)
    doors = read(roving.BOOK, roving.ZONE + "/5/entries/4/entries/5/entries/4")
    require(doors["name"] == "Normal Doors", "different door")
    f["search.json"] = encode(doors)
    change(
        f,
        relief.camp.DAY,
        [
            (
                "    closeRescue:full.closeRescue,",
                "    investigate:full.investigate,closeRescue:full.closeRescue,",
            ),
        ],
    )
    change(
        f,
        relief.camp.ROOM,
        [
            (
                "  function newArrival(ordinary,yes){",
                """
  const scout='west-0',door='lab-approach';
  loc(door,'32',B,[0,0,0]);
  for(const k of closeLanes)edges.push({id:k+'>'+door,from:k,to:door,feet:5,carryOnly:true,sourceRef:REF});
  edges.push({id:door+'>area31',from:door,to:'area31',feet:30,carryOnly:true,sourceRef:REF});
  let checkedDoor=false;
  function investigate(){
    if(!formation||mist||!able(scout)||pcIds.some(g=>able(g)&&visible(scout,g)))return false;
    if(!checkedDoor){
      act(scout,['relief-approach','relief-door']);
      if(!checkedDoor||at(scout)!==door)throw Error('missing search');
      return false;
    }
    act(scout,['relief-enter']);
    if(at(scout)!=='area31')throw Error('not entered');
    note('relief-found',{scout,room:at(scout),found:pcIds.filter(g=>visible(scout,g)),prone:prone.has(owner),
        hp:body(owner).hp,point:at(owner)});
    return true;
  }
  function checkDoor(npcAction,yes){
    npcAction('relief-approach',REF,id=>id===scout&&able(id)&&!checkedDoor&&closeLanes.includes(at(id))?[{}]:[],
      ctx=>{
        const a=coords(scout);
        const free=[[0,0,0],[0,5,0],[0,-5,0]].find(pt=>!pcIds.some(i=>inCourt(i)&&eqCell(pt,coords(i))));
        if(!free)throw Error('no square');
        const path=line(a,free),feet=rule.walk(path).feet;
        if(feet>body(scout).speed||path.slice(1).some(t=>pcIds.some(i=>inCourt(i)&&eqCell(t,coords(i)))))throw Error('blocked approach');
        return yes([move([scout],at(scout),door)],{path,feet,atDoor:free});
      },(ctx,{payload:r})=>{
        formation.places.set(scout,r.atDoor);
        note('relief-approach',r);
      },'movement');
    npcAction('relief-door',REF,id=>id===scout&&able(id)&&!checkedDoor&&at(id)===door?[{}]:[],
      ()=>yes(),()=>{checkedDoor=true;note('relief-door',{scout,door});});
    npcAction('relief-enter',REF,id=>id===scout&&able(id)&&checkedDoor&&at(id)===door&&body(id).speed>=30?[{}]:[],
      ()=>yes([move([scout],door,'area31')]),()=>note('relief-enter',{scout,feet:30}),'movement');
  }
  function newArrival(ordinary,yes){""",
            ),
            (
                "    newArrival(ordinary,yes);",
                "    newArrival(ordinary,yes);\n    checkDoor(npcAction,yes);",
            ),
            (
                "  const thisApproach={closeRescue,",
                "  const thisApproach={investigate,closeRescue,",
            ),
        ],
    )
    change(
        f,
        relief.camp.POLICY,
        [
            (
                "  if(!atCourt().length)return lookForParty(p,options);",
                """  if(!atCourt().length){
    // The patrol has seen the fall and has reason to believe the exchange is over.
    // The extra delay is an explicit pressure control. No future wake is read.
    for(let i=0;i<options.searchAfter;i++)p.waitRound();
    p.waitRound();
    if(p.investigate())throw Error('no free search');
    if(up(p,'cleric')){if(!select(p,'cleric','ward-read'))throw Error('missed chance');}
    p.waitRound();
    if(!p.investigate())return 'no witnessed search';
    options.check('found at bedside');
    return 'contact at bed';
  }""",
            ),
        ],
    )
    return seal(root / "vault", f)


def driver():
    return relief.driver().replace(
        "const settings={message:q.message",
        "const settings={searchAfter:q.searchAfter,message:q.message",
    )


def cases(root, inputs):
    for q in relief.cases(root, inputs):
        if q["censure"]:
            for delay in (0, 3, 4):
                yield q | {"searchAfter": delay}


if __name__ == "__main__":
    root = Path(sys.argv[1])
    b = build(root)
    print(b.name, digest(driver()), flush=True)
    rejoin.execute(
        root,
        int(sys.argv[2]),
        b,
        driver(),
        "inspect",
        list(cases(root, rejoin.frozen())),
    )
