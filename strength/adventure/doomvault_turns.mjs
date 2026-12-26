// Compose the reviewed source-PC turn authority with ordinary, source-profile
// NPC turns. There are no copied PC slots, class pools or recovery balances here.
const need=(v,m)=>{if(!v)throw Error(m);};
export function composeDoomvaultTurns(pc,npcs,clock){
  let readClock,serial=0;
  const rows=new Map(npcs.map(n=>[n.id,{npc:n,last:null,active:null,managed:false}]));
  const now=()=>{const n=clock();need(readClock?.()===n,'Doomvault competing NPC clock');return n;};
  return Object.freeze({evidence:pc.evidence,
    attach(actors,read){pc.attach(actors,read);readClock=read;
      for(const [id,r] of rows)need(actors.some(a=>a.id===id&&a.io===r.npc.io),'different NPC IO');},
    has:id=>pc.has(id)||rows.has(id),
    manage(id){if(pc.has(id))pc.manage(id);else rows.get(id).managed=true;},
    currentTurn:id=>pc.has(id)?pc.currentTurn(id):rows.get(id)?.active?.turn??null,
    lastOwnTurn:id=>pc.has(id)?pc.lastOwnTurn(id):rows.get(id)?.last??null,
    nextOwnTurnAt:id=>pc.has(id)?pc.nextOwnTurnAt(id):(rows.get(id)?.last?.at??-6)+6,
    closingAt:()=>Math.min(pc.closingAt(),...([...rows.values()].map(r=>r.active?.until??Infinity))),
    ending(at,closed){return [...pc.ending(at,closed),...[...rows].filter(([,r])=>r.active&&(closed||r.active.until===at)).map(([id])=>id)];},
    close(id){if(pc.has(id))return pc.close(id);const r=rows.get(id),old=r.active?.turn??null;r.active=null;now();return old;},
    start(id,at,conditions){
      if(pc.has(id))return pc.start(id,at,conditions);
      const r=rows.get(id);need(r&&at===now(),'wrong NPC turn');
      if(conditions.occupied||!conditions.able||r.active||at<(r.last?.at??-6)+6)return {ok:false,reason:'NPC unavailable/occupied'};
      const turn=Object.freeze({id:'doomvault-npc-turn-'+(++serial),actorId:id,at,kind:'exploration'});
      r.last=turn;r.active={turn,until:at+6,used:new Set()};return {ok:true,turn};
    },
    actionAllowed(id,plan){
      if(pc.has(id))return pc.actionAllowed(id,plan);
      const r=rows.get(id);if(!r?.managed)return true;
      if(plan.rest)return false;
      if(!['main','bonus','reaction'].includes(plan.channel))return true;
      return !!r.active&&!r.active.used.has(plan.channel)&&now()+plan.occupancy<=r.active.until;
    },
    actionStarted(id,plan){if(pc.has(id))pc.actionStarted(id,plan);else rows.get(id)?.active?.used.add(plan.channel);}
  });
}
