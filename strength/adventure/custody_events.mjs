// Source-qualified loss-of-grip boundary, not a general condition/armor engine.
// Providers are private scene authorities reading current state. apply() never
// accepts a player-supplied "unconscious" or "certified" flag.
import {readFileSync} from 'node:fs';
import {check} from './live_actor.mjs';
import {bindCustodyEventInventory} from './casting_inventory.mjs';
const rules=JSON.parse(readFileSync(new URL('./custody-event-rules.json',import.meta.url)));
const text=x=>typeof x==='string'&&x.trim().length>0;
const gap=reason=>({status:'gap',reason,scope:'unbound physical custody event; no held object changed'});

export function bindAutomaticDrops({inventory,actor,session,catalog,physicalState,unconsciousState}){
  check(typeof physicalState==='function'&&typeof unconsciousState==='function'&&typeof catalog?.verifySource==='function',
    'current private body/condition authorities and source catalogue are required');
  for(const r of Object.values(rules.rules))catalog.verifySource(r.ref);
  const current=(p,c)=>p&&p.actor===c.actor&&p.session===c.session&&p.at===c.at&&text(p.sourceRef);
  return bindCustodyEventInventory({inventory,actor,session,assess(c){
    const a=c.actor;
    if(!Number.isSafeInteger(a.hp)||a.hp<0||typeof a.dead!=='boolean'||!Number.isSafeInteger(a.p.hp)||a.p.hp<0||
      !a.dead&&(a.p.hp===0||a.hp>a.p.hp)||!Number.isSafeInteger(a.exhaust)||a.exhaust<0||
      a.exhaust>6||a.exhaust===6&&!a.dead)return gap('Actual native life/Exhaustion state is unknown or unsynchronized.');
    let condition=null,cause=null,refs=[];
    if(a.dead){cause='death';refs=[rules.rules.dead.ref.sourceId];}
    else{
      condition=unconsciousState(c);
      if(!current(condition,c)||!['active','inactive','unknown'].includes(condition.status))return gap('No current actor/session-bound Unconscious evidence.');
      if(condition.status==='active'){cause='source-unconscious';refs=[rules.rules.unconscious.ref.sourceId,condition.sourceRef];}
      else if(a.hp>0){
        if(condition.status==='unknown')return gap('Current Unconscious state is unknown; Incapacitated alone is not proof.');
        return {status:'unchanged',reason:'No confirmed loss of consciousness; positive-HP Incapacitated alone does not drop items.'};
      }
    }
    const body=physicalState(c);
    if(!current(body,c)||!['T','S','M','L','H','G'].includes(body.size)||body.hands!==c.hands||
      body.holdingModel!=='separate-items'||body.dropExceptions!=='none')
      return gap('Current size, hand/holding model or loss-of-grip exceptions are not fully established.');
    if(cause==='death'&&body.deathGrip!=='releases-loose-items')return gap('Current death grip boundary is unbound.');
    if(!cause){
      check(a.hp===0&&!a.dead,'unexpected loss-of-consciousness branch');
      if(!['unconscious','conscious-exception'].includes(body.zeroHpResponse)||!text(body.zeroHpSourceRef))return gap('Zero-HP consciousness exception is unresolved.');
      if(body.zeroHpResponse==='unconscious'){cause='zero-hp';refs=[rules.rules.zeroHp.ref.sourceId,rules.rules.unconscious.ref.sourceId,body.zeroHpSourceRef];}
      else{
        if(condition.status==='unknown')
          return gap('The conscious-at-zero exception has no current additional-condition evidence.');
        if(condition.status==='inactive')return {status:'unchanged',reason:'A sourced conscious-at-zero exception applies; no independent Unconscious condition.'};
      }
    }
    if(!Array.isArray(body.held)||body.held.length!==c.held.length||new Set(body.held.map(x=>x?.id)).size!==c.held.length||
      c.held.some(x=>!body.held.some(y=>y?.id===x.id)))return gap('The complete actual held collection was not classified.');
    const ids=[],retainedIds=[];
    for(const item of c.held){
      const p=body.held.find(x=>x.id===item.id);
      if(!text(p.sourceRef)||!['loose','equipped-shield'].includes(p.mode))return gap('A held object has unresolved grip/equipment status: '+item.id);
      if(item.shield){
        if(typeof p.shieldEquipped!=='boolean'||p.shieldEquipped!==(p.mode==='equipped-shield'))
          return gap('The actual shield equipment state is not established: '+item.id);
      }else if(p.mode==='equipped-shield')return gap('A non-shield cannot be silently retained as equipped armor: '+item.id);
      if(p.mode==='equipped-shield'&&p.retention!=='secured-without-grip')
        return gap('Equipped shield retention needs a sourced attachment that remains secure without grip: '+item.id);
      if(p.mode==='equipped-shield')retainedIds.push(item.id);else ids.push(item.id);
      refs.push(p.sourceRef);
    }
    refs.push(body.sourceRef);
    if(c.held.some(x=>x.shield))refs.push(rules.rules.shieldTiming.ref.sourceId);
    return {status:'drop',ids,retainedIds,cause,sourceRefs:[...new Set(refs)]};
  }});
}
