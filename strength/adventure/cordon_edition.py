"""Attach the seven paid pursuit turns to a copy of the exact two-room session."""

from pathlib import Path

from . import recontact_trials as parent
from .cove_eye_edition import install

SEAL = parent.SEAL
HERE = Path(__file__).parent


def actor(base):
    files = SEAL.files(base)
    for name in ("cordon_turns.mjs", "cordon_air.mjs"):
        files[name] = (HERE / name).read_bytes()
    files["life_runtime.mjs"] = (HERE / "life_runtime.mjs").read_bytes()
    install(
        files,
        "burden_reaction.mjs",
        [
            (
                "return {hit,begin:id=>",
                """const cast=id=>resolve(id,'Shield',(_,commit)=>{
          const rank=commit();wards.add(id);return rank;
        });
        const interrupt=id=>resolve(id,'Counterspell',(_,commit)=>commit());
        return {hit,cast,interrupt,up:id=>wards.has(id),begin:id=>""",
            )
        ],
    )
    install(
        files,
        "workshop.mjs",
        [
            ("zone(id)==='11a'?'retreat-safe'", "['11a','border-north'].includes(zone(id))?'retreat-safe'"),
            (
                "  const partyHop=cast(",
                """  const evadeNorth=cast('escape-north','Etherealness',o=>
          phase==='segment'&&o.actorId==='wizard'&&exit.escapeReady()?['north']:[],
          ctx=>{
            need(ctx.paid&&ctx.attempt.rank===9&&exit.escapeReady(),'unverified rescue');
            return {ok:true,apply:true,effects:roster.map(id=>doorMove(id,'border-north'))};
          },ctx=>exit.reportEscape(ctx.actionId));
  const partyHop=cast(""",
            ),
            ("adapters:[seal,mend,", "adapters:[evadeNorth,seal,mend,"),
        ],
    )
    install(
        files,
        "workshop_exit.mjs",
        [
            ("import {watch,", "import {pursuit as fly} from './cordon_turns.mjs';\nimport {watch,"),
            (
                "  let firstClear=null;",
                """  let firstClear=null;
  let wing=null, crossed=null;
  const wingLog=[];
  const escapeReady=()=>!!wing && !crossed && c.active==='wizard' &&
      wing.spot('wizard') && c.roster.every(k=>arrived(k)&&able(k));
  const reportEscape=action=>{
    need(!crossed && escapeReady(),'not together at departure');
    crossed={action,at:clock(),round};
  };
  function releaseWing(config){
    need(!wing&&!close&&actor('wizard').con!=='Wall of Force'&&round<5,'different release');
    wing=fly(config,{actor,able,site,ward:shield,support,drop:()=>aid.sync(),open:()=>!closing});
  }""",
            ),
            (
                "  function recordLoss(id,edge) {",
                """  function recordLoss(id,edge) {
    if(wing)wing.witness(edge);""",
            ),
            (
                "    if(c.roster.every(aid.safe)) {",
                """    if(crossed){need(c.roster.every(k=>site(k)==='border-north'),'not together after transfer');finish('sheltered');return;}
    if(!wing&&actor('wizard').con==='Wall of Force'&&c.roster.every(aid.safe)) {""",
            ),
            (
                "      if(round===12){finish('observation-limit');return;}",
                """      if(round===6){finish('observed');return;}
      if(wing){
        need(!c.active&&!c.pending,'pending action at flight');
        const before=c.roster.map(i=>actor(i).hp);
        const state=wing.round(round);
        wingLog.push({...state,before,dead:c.roster.map(i=>!!actor(i).dead)});
        aid.sync();
      }""",
            ),
            (
                "return {kind:able(id)&&(at(id)!==SAFE||landing(id)||needsAid)?",
                "return {kind:able(id)&&(at(id)!==SAFE||landing(id)||needsAid||wing&&arrived(id)&&wing.spot(id))?",
            ),
            ("[...passages,SAFE,'11a','vestibule']", "[...passages,SAFE,'11a','vestibule','border-north']"),
            (
                "  return {noteAttempt,extra:support.extra,",
                """  return {escapeReady,reportEscape,noteAttempt,extra:support.extra,""",
            ),
            (
                "end(){turnDone();},api:{audit}",
                """end(){turnDone();},api:{audit,releaseWing,
        air:()=>({turns:structuredClone(wingLog),crossed,stock:wing?.read().slots??null,
                    trace:c.roster.map(i=>[i,site(i),actor(i).hp,!!actor(i).dead,!!actor(i).stable])})}""",
            ),
            (
                "const noteAttempt=d=>{",
                "const noteAttempt=d=>{if(wing&&c.active&&d.spell)wing.mark(c.active);",
            ),
        ],
    )
    return SEAL.seal(base.parent, files)


def driver(out):
    files = SEAL.files(parent.driver(out).parent)
    install(
        files,
        "driver.mjs",
        [
            (
                "      prefix.response.suffix=[];",
                """      prefix.response.suffix=[];
      const charged=prefix.response.volley.log.map(e=>Number(!e.slotSpent));
      assert.equal(charged.length,6);
      h.releaseWing({seed:q.seed,grid:q.grid,plan:q.pursuit,version:q.volley,flames:[...charged,1]});""",
            ),
            (
                "    if(pad==='11a'){",
                """    if(pad==='11a'&&id==='wizard'&&q.evade){
      const op=find('escape-north',d=>d.rank===9);
      if(op && spend(op)){h.end();return;}
    }
    if(pad==='11a'){""",
            ),
            (
                "aid(choice.filter(k=>k!=='aid-lift'));\n      h.end();return;",
                """aid(choice.filter(k=>k!=='aid-lift'));
      if(prefix.response?.loss)spend(find('life-dodge'));
      h.end();return;""",
            ),
            (
                "  observation.sites=h.where();",
                """  observation.sites=h.where();
  observation.air=h.air();""",
            ),
            ("{q,watch:b.watch,", "{q,air:b.air,watch:b.watch,"),
        ],
    )
    return SEAL.seal(out, files) / "driver.mjs"
