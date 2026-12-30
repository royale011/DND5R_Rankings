import {decide} from './retry_rules.mjs';
// Downstream comparison ONLY. These controls assume the same intervening
// guards have been dealt with. No cost or victory is inferred for that gap.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {openReseal} from './reseal.mjs';
import {walkTogether,enterPrison,perform,opposeKas} from './reseal_policy.mjs';

function run(q){
  const s=openReseal({seed:q.seed},q.mode==='legacy'?null:{mode:q.mode,record:q.record});
  const team=s.party.actors;
  const balances=()=>team.map(({actor:a,id})=>[id,a.hp,a.hd,a.wind,a.slots.slice(),[...a.used].sort()]);
  const opening=balances();
  // No assumed hour and no unearned testimony from Vaeve. This comparison
  // tests the existing, conditional tower route after the screening battle.
  walkTogether(s,'Approach');
  const f=s.seat('Fighter');
  const pulls=[];
  let stop=null;
  for(const zone of ['X1','X2']){
    walkTogether(s,zone,['Fighter']);
    while(!f.view().own.state.incapacitated && f.view().visible.anchors.length)
      perform(s,'Fighter','cut-anchor',{anchor:f.view().visible.anchors[0]});
    if(f.view().own.state.incapacitated){stop='fallen-at-'+zone;break;}
  }
  if(!stop){
    walkTogether(s,'X1',['Fighter']);
    walkTogether(s,'Approach',['Fighter']);
    s.advance(s.now()+60);
    enterPrison(s,{dispel:true});
    let last=null,worst=0;
    while(f.view().visible.portal==='wedged open'){
      const v=f.view(),hp=v.own.state.hp,now=s.now();
      const intent={action:'pull-rod',target:'rod',who:'Fighter',place:'Y7'};
      const decision=decide(last,{...intent,now,next:last?last.at+6:now,cost:6,
        same:v.visible.zone==='Y7',mode:'usual',pressure:'live',count:pulls.length,
        available:!!v.own.state.inventory.freeHand&&!v.own.state.incapacitated,
        changed:!!v.visible.target,renew:hp>worst});
      if(!['first','retry'].includes(decision))break;
      perform(s,'Fighter','pull-rod',{tacticalMind:true});
      assert.equal(s.now(),now+6);
      const after=f.view().own.state.hp;
      worst=Math.max(worst,hp-after);
      const signal=f.view().visible.portal==='closed'?'success':'failure';
      pulls.push([now,hp,after,signal]);last={...intent,at:now,signal,sequence:pulls.length};
    }
    if(f.view().visible.portal==='closed'){
      const rest=f.start(f.quote({adapterId:'short-rest'}));
      const anchors=team.map(k=>s.seat(k.id));
      while(s.now()<rest.due && !anchors.some(a=>a.view().visible.target))s.advance(s.now()+1);
    } else stop='no-seal-yet';
    if(!stop)opposeKas(s);
  }
  const r=s.report();
  assert.deepEqual(r.objectives.executionFaults,[]);
  const magic=s.audit().filter(e=>e.type==='payment'&&e.accepted&&e.payment?.cost).map(e=>[e.at,e.actorId,e.payment.cost.spell,e.payment.cost.slotRank]);
  const told=r.notes.filter(x=>x.kind==='Kas-spoke');
  const retreat=r.prison.sealedAt!==null;
  return {key:q.key,seed:q.seed,mode:q.mode,pulls,changes:s.changes,opening,end:balances(),elapsed:s.now(),
    stop,informed:told.some(x=>x.listeners.length>0),sealed:retreat,magic,
    wind:r.notes.filter(e=>e.kind==='second-wind').length,
    town:r.notes.filter(e=>e.kind==='tower-hit-citadel').length,
    trace:createHash('sha256').update(JSON.stringify([r.notes,r.party,r.rests])).digest('hex'),
    gap:'ridge-skirmish-and-guards',rankEligible:false};
}
for(const q of JSON.parse(process.argv[2]))console.log(JSON.stringify(run(q)));
