// Authority-side resource actions for the source-selected native Actor.
// The packet describes rules and maxima, never current balances. All balances
// (and the bonus action) are the native Actor's, even when a use is unresolved.
import {Actor} from './native.mjs';
import {check,digest} from './live_actor.mjs';

const same=(a,b)=>a && b && ['path','pointer','sha256','sourceId'].every(k=>a[k]===b[k]);
const balance=(n,max)=>Number.isSafeInteger(n) && n>=0 && n<=max;
const freezeRows=rows=>Object.freeze(rows.map(row=>Object.freeze(row)));

export function bindMartialResources({actor,sel,index,catalog,inventory,dice,rests,currentTurn}) {
  const p=actor.p,id=p.adventureActorId,profileRef=sel.sourceId;
  const {resources,ruleRefs}=sel.martial;
  check(actor instanceof Actor && p.cls===sel.identity && p.level===sel.level && !p.short && !p.publication && !p.named &&
    !actor.slots.length && !actor.prepared.size && !actor.arcanum.size, 'not the selected native martial Actor');
  check(typeof inventory?.read==='function' && typeof dice?.die==='function','missing martial inventory or dice authority');
  catalog.verifySource(sel.access.classRef);
  for(const ref of Object.values(ruleRefs))catalog.verifySource(ref);
  const byCounter=new Map();
  for(const r of resources){
    const {counter,featureRef,capacityRef,maximum,acquiredAt,resource}=r;
    check(['wind','rages','focus','surge'].includes(counter) && !byCounter.has(counter) &&
      same(featureRef,index.feature(p.cls,resource,acquiredAt)) && p.level>=acquiredAt &&
      sel.classFeatures.some(f=>same(f,featureRef)) && Number.isSafeInteger(maximum) && maximum>0 && actor[counter]===maximum,
      'martial feature ownership or native initial capacity mismatch');
    for(const ref of [featureRef,capacityRef,...Object.values(r.recoveryRefs),...(r.actionRef?[r.actionRef]:[])])catalog.verifySource(ref);
    check(same(r.recoveryRefs.short,ruleRefs['Short Rest']) && same(r.recoveryRefs.long,ruleRefs['Long Rest']) &&
      [1,'all'].includes(r.recovery.short) && r.recovery.long==='all','unbound martial recovery rule');
    if(r.use.kind==='self-heal')check(counter==='wind' && r.use.channel==='bonus' && same(r.actionRef,ruleRefs['Bonus Action']) &&
      r.use.dice[0]===1 && r.use.dice[1]===10 && r.use.add==='class-level','unbound martial self-heal');
    else check(r.use.kind==='unresolved','unreviewed martial action');
    byCounter.set(counter,r);
  }
  for(const k of ['wind','rages','focus','surge'])check(byCounter.has(k) || actor[k]===0,'native class balance without qualified source');

  let epoch=0;
  const issued=new WeakMap();
  const incapacitated=()=>actor.dead || actor.hp<=0 || !!actor.incapacitated || !!actor.special.incapacitated;
  const readResources=()=>freezeRows(resources.map(r=>({...r,current:actor[r.counter],
    status:r.use.kind==='unresolved'?'unresolved-effect-or-timing':currentTurn?'bound':'unresolved-turn-authority'})));
  function snapshot(){
    const inv=inventory.read();
    check(inv && (Number.isSafeInteger(inv.revision)||typeof inv.revision==='string'),'missing inventory revision');
    const {revision:inventoryRevision,...visibleInventory}=inv;
    const state=structuredClone({hp:actor.hp,maxHp:p.hp,dead:actor.dead,incapacitated:incapacitated(),temp:actor.temp,hd:actor.hd,
      exhaust:actor.exhaust,con:actor.con,level:p.level,mod:p.mod,stat:p.stat,advantage:p.adv,checkFloor:p.floor,speed:p.speed,
      resources:Object.fromEntries(resources.map(r=>[r.counter,actor[r.counter]])),slots:actor.slots,maxSlots:p.slots,
      prepared:[...actor.prepared],arcanum:[...actor.arcanum],used:[...actor.used],spent:actor.spent,slotTurn:!!actor.slotTurn,
      rageOn:actor.rageOn,bonus:actor.bonus,reaction:actor.react,inventory:visibleInventory});
    return {state,inventoryRevision,version:digest([profileRef,id,epoch,inventoryRevision,state])};
  }
  function available(r){
    return r.use.kind==='self-heal' && !incapacitated() && actor.bonus===true && balance(actor[r.counter],r.maximum) &&
      actor[r.counter]>0 && !rests().state(id).active;
  }
  // Only the trusted turn owner provides a stable identity for the *current*
  // native turn. Actor.bonus alone (true even on construction) is not a turn.
  const turn=()=>{const t=currentTurn?.(actor);return t && typeof t==='object'?t:null;};
  function enumerate(){
    const t=turn();if(!t)return Object.freeze([]);
    const at=rests().now(),{version}=snapshot();
    return freezeRows(resources.filter(available).map(r=>{
      const q={actorId:id,profileRef,resource:r.resource,sourceRef:r.featureRef,actionRef:r.actionRef,
        use:r.use,cost:1,remaining:actor[r.counter],at};
      issued.set(q,{t,version,r});
      return q;
    }));
  }
  function commit(quote){
    const q=issued.get(quote);
    if(!q || q.t!==turn() || quote.at!==rests().now() || q.version!==snapshot().version || !available(q.r))return false;
    const {r}=q,roll=dice.die(r.use.dice[1]);
    check(balance(roll,r.use.dice[1]) && roll>0,'invalid native healing roll');
    const before=actor.hp;
    const healed=Math.min(Math.max(0,p.hp-before),roll+p.level);
    actor[r.counter]--;actor.bonus=false;actor.hp+=healed;epoch++;
    issued.delete(quote);
    return Object.freeze({actorId:id,profileRef,resource:r.resource,sourceRef:r.featureRef,actionRef:r.actionRef,channel:r.use.channel,
      at:quote.at,spent:1,remaining:actor[r.counter],roll,healed,hpBefore:before,hpAfter:actor.hp});
  }
  // Only passed to RestAuthority, never exported on the member facade. Do not
  // call legacy Actor.rest: it spends Hit Dice automatically on a short rest
  // and constructs a temporary replacement Actor for long-rest recovery.
  function recover(req){
    const {kind}=req,long=kind==='long';
    if(req.actorId!==id || !['short','long'].includes(kind) || req.expectedRevision!==snapshot().version || actor.dead ||
       rests().state(id).active || turn() || actor.rageOn || actor.con || actor.bodies.length || actor.summon || actor.cannon ||
       !resources.every(r=>balance(actor[r.counter],r.maximum)))return {ok:false};
    const recovered=resources.map(r=>{
      const before=actor[r.counter],rule=r.recovery[kind];
      return {resource:r.resource,sourceRef:r.featureRef,before,after:rule==='all'?r.maximum:Math.min(r.maximum,before+rule)};
    });
    for(let i=0;i<resources.length;i++)actor[resources[i].counter]=recovered[i].after;
    if(long){
      actor.hp=p.hp;actor.hd=p.hitDieCount??p.level;actor.exhaust=Math.max(0,actor.exhaust-1);actor.temp=0;
      actor.failures=0;actor.successes=0;actor.stable=false;
    }
    epoch++;
    return {ok:true,evidence:{method:'in-place source martial recovery',kind,period:req.period.id,profileRef,
      ruleRef:ruleRefs[long?'Long Rest':'Short Rest'],resources:recovered,hitDiceSpent:0}};
  }
  return {martial:Object.freeze({resources:readResources,enumerate,commit}),io:{snapshot,enumerate:()=>[],commit:()=>false,
    plan:()=>check(false,'no spell-casting route for this selection'),recover,afterRecovery:()=>{}}};
}
