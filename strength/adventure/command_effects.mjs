// Authority module. Keep this object and target records off the controller side.
// This binding handles two printed commands, not arbitrary spoken instructions.
const need=(x,m)=>{if(!x)throw Error(m);return x;};
const named=x=>typeof x==='string'&&x.length>0;
export const commandWords=Object.freeze(['Approach','Drop','Flee','Grovel','Halt']);
export const boundCommands=Object.freeze(['Drop','Halt']);
const able=a=>a.hp>0&&!a.dead&&!a.incapacitated&&!a.special?.incapacitated;

// A small declared strategy: choose the closest visible creature whenever
// current source IO and the real own main permit another Command.
// This is neither a forecast of failed saves nor exhaustive action search.
export function chooseCommand({word,available,targets}){
  if(!boundCommands.includes(word)||!available)return null;
  const target=targets.filter(t=>t.visible===true&&t.creature===true&&Number.isFinite(t.distance)&&t.distance<=60)
    .sort((a,b)=>a.distance-b.distance||a.id.localeCompare(b.id))[0];
  return target?Object.freeze({word,targetIds:Object.freeze([target.id]),rank:1}):null;
}

/** Install against the same native roster and the actual NPC turn authority.
 * ownMain owns the real current main action, save resolves with the world's
 * actual save statistics/RNG, and visible is actual targetability, not a belief
 * about private defenses. Neither a controller-supplied receipt nor a bool can
 * install an effect. No Incapacitated/stopped flag is written by this module.
 */
export function bindCommands({source,roster,targets,frame,visible,save,ownMain}){
  need(source?.name==='Command'&&source.source==='XPHB'&&source.level===1&&
    source.rangeFeet===60&&source.verbal===true&&source.concentration===false&&
    JSON.stringify(source.words)===JSON.stringify(commandWords)&&named(source.ref),'unreviewed Command binding');
  need(Array.isArray(roster)&&Array.isArray(targets)&&[frame,visible,save,ownMain].every(f=>typeof f==='function'),
    'missing source command authority');
  const byId=new Map(targets.map(t=>[t.id,t])),pending=new Map(),counts=new Map(),seen=new Map();
  need(byId.size===targets.length&&targets.every(t=>named(t.id)&&t.e),'duplicate or unbound Command target');
  const supported=word=>boundCommands.includes(word);
  function price(index,rank=1){
    const m=roster[index];if(!m||!able(m.actor)||!Number.isSafeInteger(rank)||rank<1||rank>9)return null;
    const bindings=(m.sourceInventory??[]).filter(g=>g.resource==='Command'&&g.families?.includes('slot'));
    if(!bindings.length)return null;
    need(bindings.every(g=>g.printRef?.sourceId==='XPHB:'+source.ref&&g.printRef.sha256===source.fileSha256),
      'Command payment has an unreviewed spell print');
    const q=m.actor.can('Command',rank,{adventureFamily:'slot'});
    return q?.[0]==='slot'&&q[1]===rank?q:null;
  }
  function cast(index,{word,targetIds,rank=1}){
    const f=frame(),m=roster[index];
    need(f?.boundary.kind==='turn'&&f.boundary.index===index&&m&&!f.paid,'Command outside an available actual own main');
    need(commandWords.includes(word),'not a printed Command option');
    need(supported(word),'Command movement or Prone/falling effect not yet bound');
    need(Array.isArray(targetIds)&&targetIds.length>0&&new Set(targetIds).size===targetIds.length&&targetIds.length<=rank,
      'Command target count exceeds paid spell slot');
    const chosen=targetIds.map(id=>need(byId.get(id),'unknown Command target'));
    need(chosen.every(t=>!t.e.dormant&&t.e.hp>0&&visible(index,t)===true),'Command needs an actual visible creature within range and effect line');
    // Simultaneous different outstanding commands need a reviewed combination
    // ruling. Do not silently refund, overwrite or invent an immunity.
    need(chosen.every(t=>!pending.has(t.id)),'overlapping Command effects not yet bound');
    const q=price(index,rank);if(!q)return false;
    ownMain(index,m.id,'Command',source.ref,()=>{
      need(m.actor.pay('Command',q),'unpaid Command effect');
      const results=chosen.map(t=>{
        const rolled=save(t,4,m.actor.p.dc);
        need(Number.isSafeInteger(rolled.face)&&rolled.face>=1&&rolled.face<=20&&typeof rolled.passed==='boolean',
          'unbound actual Command Wisdom save');
        if(!rolled.passed)pending.set(t.id,Object.freeze({word,casterId:m.id,rank,afterTurn:counts.get(t.id)??0,castAt:f.now}));
        return {id:t.id,save:rolled,affected:!rolled.passed};
      });
      return {word,rank,targets:results,concentration:false};
    });
    return true;
  }
  function nextTurn(id){
    const f=frame(),t=byId.get(id);
    need(t&&f?.boundary.kind==='turn'&&f.boundary.index===16+targets.indexOf(t),'Command checked outside target own turn');
    const stamp=JSON.stringify([f.now,f.boundary.round,f.boundary.index]);
    need(seen.get(id)!==stamp,'duplicate Command own-turn consumption');
    seen.set(id,stamp);const turn=(counts.get(id)??0)+1;counts.set(id,turn);
    const c=pending.get(id);if(!c)return null;
    need(turn===c.afterTurn+1,'missed Command target own turn');pending.delete(id);
    // The recipient still gets its actual start-of-turn events, including
    // recharge. Outside this own turn its reactions/passive traits are intact.
    return Object.freeze({...c,targetId:id,targetTurn:turn,sourceRef:source.ref,
      canMove:false,canAct:false,canUseBonusAction:false,endTurn:c.word==='Drop',dropHeld:c.word==='Drop',
      incapacitated:false,reactionsSuppressed:false,passivesSuppressed:false});
  }
  return Object.freeze({price,cast,nextTurn,supported,
    // Audit only; never feed this save-result/pending ledger to policy choices.
    audit:()=>Object.freeze([...pending].map(([targetId,e])=>Object.freeze({targetId,...e})))});
}
