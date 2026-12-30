import {Actor, Day, battleSteps, advanceBarbs, observeDuring} from './native-battle.mjs';
import {bindOwnTurnOperations} from './battle_operations.mjs';

const must = (x, why) => { if (!x) throw new Error(why); };
const named = s => typeof s==='string' && s.length>0;
const integer = n => Number.isSafeInteger(n) && n>=0;
const SIX = 6;
const boolOptions = new Set(['pursuit','choke','forceClose','needKill','plants','air','urgent','healer']);
function options(input, ids) {
  const out={ids};
  for(const [k,v] of Object.entries(input)){
    if(boolOptions.has(k))must(typeof v==='boolean',`bad ${k}`);
    else if(k==='rounds')must(integer(v)&&v>0,'bad round limit');
    else if(k==='reach'||k==='until')must(Number.isFinite(v)&&v>=0,`bad ${k}`);
    else if(k==='job')must(named(v),'bad native job');
    else throw Error(`unbound battle option: ${k}`);
    out[k]=v;
  }
  return out;
}

// Roster and optional scene registry are installed by the edition authority.
// The encounter selects only an ID; a spec cannot provide NPC turn callbacks,
// foe objects for a registered scene, elapsed-time overrides, or action records.
export function nativeDayClock({day,members,edition,sourceRef,payRef,onElapsed,operations=[],npcRegistry=null}) {
  must(day instanceof Day && [edition,sourceRef,payRef].every(named),'missing native day/provenance');
  must(Array.isArray(members)&&members.length===day.party.length && members.length>0 && members.length<=4,
    'incomplete native party');
  const roster=members.map((m,i)=>{
    must(m.actor instanceof Actor && day.party[i]===m.actor && named(m.id)&&named(m.sourceRef)&&m.io,'native roster mismatch');
    return Object.freeze({id:m.id,io:m.io,actor:m.actor,sourceRef:m.sourceRef,payRef});
  });
  must(new Set(roster.map(m=>m.id)).size===roster.length&&new Set(roster.map(m=>m.actor)).size===roster.length,
    'duplicate native member');
  const ids=Object.freeze(roster.map((_,i)=>i));
  const operationFor=bindOwnTurnOperations(day,roster,operations);
  let attached=false,seconds=0,hours=day.hours;
  function sameParty(){must(roster.length===day.party.length&&roster.every((m,i)=>m.actor===day.party[i]),'shared Actor replaced');}
  return Object.freeze({edition,sourceRef,
    attach(rows){
      const all=[...roster,...(npcRegistry?.actors??[])];
      must(!attached && rows.length===all.length && all.every(m=>rows.some(s=>s.id===m.id&&s.io===m.io)),
        'session must enroll the actual native roster/IO');
      attached=true;
    },
    elapse(from,to){
      must(attached && from===seconds && integer(to)&&to>from && day.hours===hours,'competing native time owner');
      sameParty();
      advanceBarbs(day,to-from);
      hours+=(to-from)/3600; day.hours=hours; seconds=to;
      onElapsed?.({day,from,to});
    },
    // Arena is an authority geometry binding, never controller input. Only
    // installed operation IDs can select work. World events win same-time ties.
    open({zone,names,options:input={},arena,operationId,npcOperationId,...unknown},start,positions){
      must(!Object.keys(unknown).length,'unbound native encounter field');
      must(attached&&start===seconds&&hours===day.hours,'unsynchronized native clock');
      let npc=null;
      if(npcOperationId!==undefined){
        must(npcRegistry && names===undefined && arena===undefined && operationId===undefined && !Object.keys(input).length,
          'competing native NPC encounter binding');
        npc=npcRegistry.open(npcOperationId,zone,start,positions);
        arena=npc.arena;names=npc.foes;input=npc.options;
      }
      must(named(zone)&&Array.isArray(names)&&names.length && names.every(n=>typeof n==='string'?day.w.monsters[n]:n?.m&&Number.isFinite(n.hp)),
        'unsupported native encounter');
      must(named(arena?.sourceRef)&&Array.isArray(arena.testRefs)&&arena.testRefs.length&&arena.testRefs.every(named)&&
        typeof arena.certify==='function'&&typeof arena.turnOffset==='function','missing arena or joint timing binding');
      const o=options(input,ids);
      const foes=names.slice();
      const operation=operationId===undefined?null:operationFor(operationId,zone,arena);
      for(const key of ['position','windowReachable'])if(arena[key]!==undefined){
        must(typeof arena[key]==='function','invalid arena geometry');o[key]=arena[key].bind(arena);
      }
      const sightRef=arena.sightRef??arena.sourceRef,canSee=arena.canSeeAttacker?.bind?.(arena);
      must(named(sightRef)&&(arena.canSeeAttacker===undefined||typeof arena.canSeeAttacker==='function'),'invalid arena sight binding');
      let hitFrame=null;
      // Installed only after validating input options. The native reaction
      // calls this only on eligible hits after rerolls and other hit vetoes.
      const uncannyDodgeVisibility=({defender,attacker})=>{
        const member=roster.find(m=>m.actor===defender);
        must(hitFrame?.boundary.kind==='turn'&&member&&attacker?.m,'Uncanny Dodge hit outside native turn');
        const visible=canSee?.({...hitFrame,day,zone,defender,defenderId:member.id,attacker});
        must(typeof visible==='boolean',`Uncanny Dodge visibility unknown: ${member.id} vs ${attacker.m.name} [${sightRef}]`);
        return visible;
      };
      let edge=Object.freeze({kind:'encounter',round:0}), due=start, closed=false, receipt=null;
      function certify(now,positions){
        sameParty();must(day.hours===hours,'native hours advanced outside the session clock');
        must(roster.every(m=>!m.actor.away&&positions.find(p=>p.id===m.id)?.at===zone),'split party/geometry not bound');
        must(arena.certify({day,zone,now,positions,boundary:edge,options:o})===true,'native geometry, lifetime or joint action timing not certified');
        operation?.certifyTask(now);
      }
      certify(start,positions);
      const dispatch=npc?{...o,...npc.dispatch}:
        operation?{...o,operate:(_,i,r)=>operation.operate(i,r,seconds,row=>{receipt=row;})}:o;
      const it=battleSteps(day,foes,{...dispatch,uncannyDodgeVisibility},true);
      return Object.freeze({timingRef:arena.sourceRef,get due(){return due;},
        step(now,positions){
          must(!closed&&now===due&&now===seconds,'out-of-order native commit');certify(now,positions);
          const boundary=edge,payments=[];
          receipt=null;
          npc?.before(boundary,now,positions);
          let q;
          hitFrame={now,positions,boundary};
          try{q=observeDuring(roster,payments,()=>it.next());}finally{hitFrame=null;}
          const npcEvents=npc?.after();
          let result=null;
          if(q.done){
            closed=true;due=Infinity;
            const {won,blocked,killed,denied,safeRounds,turns,hp,initial}=q.value;
            result={won,blocked,killed,denied,safeRounds,turns,hp,initial};
          }else{
            edge=Object.freeze(q.value);
            const t=start+(edge.round-1)*SIX;
            // In the registered scene, the last initiative slot is at most +5s;
            // close after that slot, still in this round, never on deadline ties.
            const offset=edge.kind==='turn'?arena.turnOffset(edge):edge.kind==='round'?0:edge.kind==='round-end'?(npc?5:SIX):NaN;
            must(integer(offset)&&offset<=SIX&&(edge.kind!=='turn'||offset<SIX),'unbound native turn instant');
            due=t+offset;must(integer(due)&&due>=now,'native timing contradicts initiative');
          }
          return {boundary,done:q.done,result,payments,timingRef:arena.sourceRef,...(receipt && {operation:receipt}),...(npcEvents && {npcEvents})};
        },
        close(){try{if(!closed)it.return();}finally{closed=true;due=Infinity;}}
      });
    }
  });
}
