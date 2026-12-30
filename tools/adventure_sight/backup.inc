// Counterexample only, never a new recommendation for 3A. The contingent
// instruction is issued between sorties. No earlier reservation is allowed.
const choiceProbe={asked:[],spent:null,read:[]};
recordBranch(()=>[choiceProbe],()=>{});
function handoff(r,v,choice){
  const lead=process.env.ACT0==='scout'?2:0;
  if((r.pc!==1&&r.pc!==lead)||clock()<=9509||choiceProbe.spent||frame.main||
     r.area!=='outside'||choice.bonus||!v.own.able||v.order.goal!=='intercept')return false;
  const foes=v.foes.filter(f=>f.aliveObserved&&f.visible&&!f.stuporObserved);
  const safe=foes.filter(f=>f.point[0]>30&&distance(f.point,r.xy)<=120&&distance(f.point,r.xy)>35&&
    !v.allies.some(a=>a.visible&&distance(a.point,f.point)<=35)&&
    foes.filter(b=>distance(b.point,f.point)<=20).length>=2);
  if(!safe.length)return false;
  const centre=safe[0].point;
  const companion=pcs[lead];
  const eligible=b=>b.actor.prepared.has('Fireball')&&b.actor.slots.slice(2).some(x=>x>0)&&
      !interrupted(b)&&!silenceAt(b.xy)&&stock.inventory.forActor(b.id).read().canSpeak&&
      spellReady(b.pc,'Fireball');
  // The declared lead may be elsewhere or prevented from answering.
  if(r.pc===1){
    const canAsk=near(r,companion,60)&&visible(r,companion)&&!silenceAt(r.xy)&&
      !blockedSound(r.xy,companion.xy)&&stock.inventory.forActor(r.id).read().canSpeak;
    const offered=canAsk&&eligible(companion);
    choiceProbe.asked.push([clock(),companion.id,canAsk,offered]);
    if(offered)return false;
    // This is the first dependence on the new capability, including an
    // unsuccessful lookup. It precedes targeting decisions and payment.
    choiceProbe.read.push([clock(),r.actor.slots.slice(2),r.actor.prepared.has('Fireball')]);
  }
  if(!eligible(r)||r.actor.slotTurn)return false;
  const prior=r.actor.slots.slice(),rank=cast(r,'Fireball',3);
  if(rank===null)return false;
  need(rank>=3&&prior[rank-1]===r.actor.slots[rank-1]+1,'unexpected level');
  const point=[...centre];
  const hits=a=>{
    const dx=Math.max(0,Math.abs(point[0]-a.xy[0])-a.width/2);
    const dy=Math.max(0,Math.abs(point[1]-a.xy[1])-a.width/2);
    const dz=Math.abs(point[2]-a.xy[2]);
    return Math.hypot(dx,dy,dz)<=20+EPS&&structuralSight(a,{xy:point,area:'outside'});
  };
  own(r,'Fireball',ref('Fireball'),()=>{
    // Certified open exterior test only. Abort a run if it includes a
    // friendly, hidden or an unbound kind, even after the caster commits.
    const affected=bodies().filter(o=>!o.actor.dead&&hits(o));
    need(affected.length>=2&&affected.every(o=>o.team==='steading'&&o.area==='outside'&&v.foes.some(f=>f.id===o.id)),
         'unsupported collateral in regression');
    const dice=Array.from({length:5+rank},()=>day.rd[r.pc].die(6)),amount=dice.reduce((n,v)=>n+v,0);
    const saves=affected.map(n=>{
       const q=save(n,1,r.actor.p.dc);
       const raw=q.passed?Math.floor(amount/2):amount;
       damage(n,raw,{type:'fire',cause:r.id});
       return [n.id,raw,q.passed];
    });
    choiceProbe.spent=[clock(),r.id,rank,prior[rank-1],r.actor.slots[rank-1],amount,saves];
    return {rank,centre:point,dice,saves};
  });
  return true;
}
