// Local, same-room protection in the 17th-level workshop. No attack/choice
// is offered to a controller using a hidden target, roll or future injury.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';

export function protection(c, seed, log, slowed, prone) {
  const seat = 'cleric'; // Stable id for the second seat, independent of class.
  const actor = id => c.member(id).actor;
  const a = actor(seat);
  const is = name => a.p.cls === name;
  const active = id => c.able(id) && c.active === id && c.phase === 'segment';
  const dodging = new Set();
  let aid;
  const offset = id => aid.progress.get(id) ?? 0;
  const feet = (id,t) => c.at(id) === c.at(t) ? Math.abs(offset(id)-offset(t)) : Infinity;
  const contact = (id,t) => feet(id,t) <= 5 && !c.blockedSight[c.at(id)]?.includes(t);
  const aura = id => is('Paladin') && c.able(seat) && feet(id,seat)<=10 ? Math.max(1,a.p.stat[5]) : 0;
  const counts = new Map();
  // Counterfactuals must not move another action's draw. The fixed selection
  // has no other saving bonus, class reroll or Silvery Barbs in this lane.
  function extra(tag,n) {
    const scope = [c.clock(),window,tag].join("/");
    const ix = counts.get(scope) ?? 0;
    counts.set(scope,ix+1);
    const key = ['life',seed,scope,ix].join('/');
    return new c.dice.constructor(createHash('sha256').update(key).digest().readUInt32LE() || 1).die(n);
  }
  assert.equal(a.p.level,17);
  if(is('Paladin')) {
    assert.equal(a.p.stat[5],5);
    assert.deepEqual(a.p.save,[10,5,7,4,10,16]);
    assert.equal(a.lay,85);
  }
  if(is('Barbarian')) assert.ok(a.p.speed===40 && a.rages===6);
  if(is('Fighter')) assert.ok(a.wind===4 && a.surge===2);
  let defy=3, dc=10;
  const evasive = id => dodging.has(id) && c.able(id) && !slowed.has(id);
  function save(id,ability,target) {
    const b=actor(id);
    const plus=aura(id);
    // The printed build already includes its own +5 in all six saves.
    const modifier=b.p.save[ability]-(b===a && is('Paladin') ? 5:0)+plus;
    if(ability===1&&!c.able(id))return {face:null,modifier,dc:target,success:false};
    const raw=extra('save/'+id+'/'+ability+'/'+target,20);
    const adv=ability===1&&(evasive(id)||(b===a&&is('Barbarian')&&c.able(id)));
    let face=adv?Math.max(raw,extra('dex/'+id,20)):raw;
    let add=0;
    if(face+modifier<target && b===a && is('Fighter') && defy>0 && c.able(id)) {
      face=extra('indomitable',20);add=17;defy--;
      log('indomitable',{id,raw,face,target,remaining:defy});
    }
    const success=face+modifier+add>=target;
    if(plus) log('aura',{id,face,modifier,target,changed:success&&face+modifier-plus<target,
      source:c.at(seat),room:c.at(id),feet:feet(id,seat)});
    return {face,modifier:modifier+add,dc:target,success};
  }
  function death(id) {
    const b=actor(id),plus=aura(id);
    if(b.stable)return;
    const face=extra("death/"+id,20);
    if(face===20)b.hp=1;
    else if(face===1)b.failures+=2;
    else if(face+plus>=10)b.successes++;
    else b.failures++;
    if(b.failures>=3)b.dead=true;
    if(b.successes>=3)b.stable=true;
    if(b.stable||b.hp>0)b.failures=b.successes=0;
    log(plus?'death-aura':'death-roll',{id,face,plus,changed:face>1&&face<10&&face+plus>=10,feet:feet(id,seat)});
  }
  function hit(id,amount,physical) {
    const b=actor(id),raging=b===a&&is('Barbarian')&&b.rageOn;
    const applied=physical&&raging?Math.floor(amount/2):amount;
    if(applied!==amount)log('resist',{id,amount,applied});
    b.hit(applied,c.dice);
    if(!b.hp && raging && !b.dead) {
      const face=extra('relentless',20);
      const success=face+b.p.save[2]>=dc;
      log('relentless',{id,face,dc,success});dc+=5;
      if(success){b.hp=34;b.rageOn=true;}
    }
    if(!b.hp)dodging.delete(id);
    return applied;
  }
  function adapters(helpers, simple) {
    aid=helpers;
    const bonus=(name,who,apply)=>simple(name,name,'bonus',o=>{
      if(o.actorId!==seat || !active(seat)||!a.bonus||!c.free(seat,'bonus'))return [];
      return who().map(target=>({target}));
    },ctx=>apply(ctx.attempt.target,ctx.actionId));
    return [
      bonus('Lay on Hands',()=>is('Paladin')&&a.lay>0?c.roster.filter(t=>t!==seat&&!actor(t).dead&&!actor(t).hp&&contact(seat,t)):[],
        (t,action)=>{
          assert.ok(contact(seat,t)&&!actor(t).hp&&!actor(t).dead);
          const cost=Math.min(25,a.lay);
          a.lay-=cost;a.bonus=false;
          const healed=c.healAmount(actor(t),cost);
          assert.ok(healed>0);prone.add(t);
          log('lay',{id:seat,t,action,cost,healed,left:a.lay,feet:feet(seat,t)});
        }),
      bonus('Rage',()=>is('Barbarian')&&a.rages>0&&!a.rageOn&&['13','11c'].includes(c.at(seat))?[seat]:[],
        (id,action)=>{
          assert.ok(!a.con);a.rages--;a.bonus=false;a.rageOn=true;
          log('rage',{id,action,left:a.rages});
        }),
      bonus('Second Wind',()=>is('Fighter')&&a.hp<=a.p.hp-17&&a.wind>0?[seat]:[],
        (id,action)=>{
          const m=c.member(id).martial;
          const offer=m.enumerate().find(x=>x.resource==='Second Wind');
          assert.ok(offer);const result=m.commit(offer);
          assert.ok(result&&result.hpAfter===a.hp&&!a.bonus);
          log('wind',{id,action,healed:result.healed,left:a.wind});
        }),
      simple('life-dodge','Dodge','main',o=>active(o.actorId)&&c.free(o.actorId,'main')?[{}]:[],ctx=>{
        dodging.add(ctx.actorId);log('dodge',{id:ctx.actorId});
      }),
    ];
  }
  // A hit, critical, or disadvantage on sword #1 must not perturb #2.
  // Original initiative windows still own all other draws.
  let window;
  function swing(id,type) {
    const slot='swing/'+c.clock()+'/'+window+'/'+id+'/'+type;
    const key=slot+'/'+(counts.get(slot)??0);
    counts.set(slot,(counts.get(slot)??0)+1);
    return (reason,n,size)=>Array.from({length:n},()=>extra(key+'/'+reason,size));
  }
  return {adapters,save,death,hit,evasive,swing,extra,begin:id=>{window=id;dodging.delete(id);}};
}
