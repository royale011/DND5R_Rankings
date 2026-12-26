// Real Cold-generated Actors and original payment/rest IO. Only scene geometry,
// initial injuries/conditions and event schedules are authored test fixtures.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';

const [obstacle,battle,mode]=process.argv.slice(2);
const load=(dir,path)=>import(pathToFileURL(`${dir}/${path}`));
const packet=(dir,file)=>JSON.parse(readFileSync(`${dir}/${file}.json`));
const {openObstacles,exampleScene}=await load(obstacle,'obstacles.mjs');
if(mode==='--tampered'){
  await assert.rejects(openObstacles(),/changed edition member: .*healing\.mjs/);
  process.exit(0);
}
const op=packet(obstacle,'obstacle');
const {Actor}=await load(`${obstacle}/../${op.native}`,op.ownTurns.actor.path);
const {AdventureSession}=await load(obstacle,'session.mjs');
const ref='authored:turn-authority-regression';
const event=(actorId,at)=>({actorId,at,sourceRef:ref});
const own=(s,id,at)=>s.scheduleOwnTurn(event(id,at));
const owners=m=>m.actor.special.ownerTurns??0;
const snapshot=m=>m.io.snapshot();
const of=(s,type)=>s.audit().filter(e=>e.type===type);
const rest={adapterId:'rest',kind:'long'};
const open={adapterId:'open-object',target:'leaf'};
const A='member-1', B='member-2';

{
  const scene=exampleScene();
  scene.barriers[0].locks[1].kind='mundane';
  scene.events.push({kind:'shut',target:'leaf',at:28806,sourceRef:ref});
  scene.entities.push({id:'dispatch',kind:'item',holder:A});
  const h=await openObstacles({scene,turnEvents:[event(A,60)]}),s=h.session,[a,b]=h.party.actors;
  const refs=[a.actor,a.io,b.actor,b.io],fresh=snapshot(a).state;
  const custody=()=>['dispatch',...fresh.inventory.held.map(x=>x.id)].map(id=>s.position(id));
  const objects=custody();
  assert.ok(s instanceof AdventureSession && a.actor instanceof Actor && b.actor instanceof Actor);
  assert.equal(h.party.edition,op.native);
  assert.deepEqual(s.ownTurnEvidence(),op.ownTurns);
  assert.deepEqual(fresh.slots,a.actor.p.slots);
  assert.equal(fresh.hp,a.actor.p.hp);
  assert.throws(()=>own(s,A,60),/duplicate scheduled/);
  const r=h.start(A,rest);h.advanceTo(60);
  assert.match(of(s,'own-turn-skipped')[0].reason,/occupied or resting/);
  assert.equal(s.lastOwnTurn(A),null);
  h.advanceTo(r.end);
  h.prepare(A,r.actionId,[...a.access().ordinaryPrepared.slice(1),'Knock']);
  assert.ok(a.actor.prepared.has('Knock') && a.access().longBook.includes('Knock'));
  assert.deepEqual(snapshot(a).state.slots,fresh.slots);
  assert.equal(a.actor.hp,fresh.hp);assert.deepEqual(custody(),objects);
  assert.equal(s.currentTurn(A),null);assert.equal(s.lastOwnTurn(A),null);
  const knock=h.view(A).attempts.find(d=>d.spell==='Knock' && d.route==='slot' && d.rank===2 && d.target==='leaf');
  assert.ok(knock);assert.deepEqual(h.quotes(A,knock),[],'rest alone did not open an action window');

  const ticks=owners(a);own(s,A,28800);h.advanceTo(28800);
  const first=s.currentTurn(A);assert.equal(first.at,28800);assert.equal(owners(a),ticks+1);
  assert.equal(a.actor.special.onTurn,true);assert.equal(s.currentTurn(B),null);
  const state=snapshot(a),log=s.audit();
  const [q]=h.quotes(A,knock),[other]=h.quotes(A,{...knock,rank:3});
  for(let i=0;i<3;i++){h.view(A);h.view(B);assert.deepEqual(h.quotes(A,knock),[q]);}
  assert.deepEqual(snapshot(a),state);assert.deepEqual(s.audit(),log);assert.equal(owners(a),ticks+1);
  assert.equal(q.cost.spell,'Knock');assert.equal(q.cost.slotRank,2);assert.equal(other.cost.slotRank,3);
  const firstCast=s.start(q);
  assert.throws(()=>s.start(other),/stale|occupied|window/);
  assert.throws(()=>h.quotes(A,knock),/no observed compatible target or legal payment/);
  own(s,A,28801);h.advanceTo(28801);
  assert.equal(s.currentTurn(A),first);assert.equal(owners(a),ticks+1);
  assert.match(of(s,'own-turn-skipped').at(-1).reason,/occupied|elapsed/);
  h.advanceTo(28803);
  const [oldB]=h.quotes(B,open);assert.ok(oldB);
  own(s,B,28803);
  assert.throws(()=>s.start(oldB),/advance due own-turn events/);
  h.advanceTo(28803);
  assert.throws(()=>s.start(oldB),/stale/);
  const independently=s.currentTurn(B);assert.equal(independently.at,28803);
  assert.equal(s.currentTurn(A),first);assert.equal(owners(a),ticks+1);
  own(s,A,28806);h.advanceTo(28806);
  const tie=s.audit().filter(e=>e.at===28806);
  const ix=type=>tie.findIndex(e=>e.type===type);
  assert.ok(ix('world')>=0 && ix('world')<ix('completion') && ix('completion')<ix('own-turn-end') && ix('own-turn-end')<ix('own-turn-start'));
  assert.equal(tie[ix('completion')].actionId,firstCast);
  const renewal=tie[ix('own-turn-start')];
  assert.equal(renewal.before.state.slotTurn,true);assert.equal(renewal.after.state.slotTurn,false);
  const second=s.currentTurn(A);assert.notEqual(first.id,second.id);assert.equal(second.at,first.at+6);
  assert.equal(s.currentTurn(B),independently);assert.equal(owners(a),ticks+2);
  assert.deepEqual(h.barrier('leaf').locks.map(l=>l.engaged),[false,true]);
  assert.throws(()=>s.start(other),/stale/);
  const cast=h.start(A,knock);h.advanceTo(cast.end);
  assert.deepEqual(h.barrier('leaf').locks.map(l=>l.engaged),[false,false]);
  assert.equal(a.actor.slots[1],fresh.slots[1]-2);assert.equal(a.actor.slotTurn,true);
  assert.equal(of(s,'payment').filter(e=>e.accepted && e.actorId===A).length,2);
  assert.equal(s.currentTurn(A),null);assert.equal(s.currentTurn(B),null);
  assert.equal(a.actor.special.onTurn,false);assert.equal(b.actor.special.onTurn,false);
  assert.equal(owners(a),ticks+2);assert.deepEqual(h.quotes(A,open),[]);
  assert.deepEqual(s.assessment().executionFaults,[]);

  a.actor.hp-=7; // authored injury; the recovery itself is the live Actor.rest
  h.advanceTo(86400);
  assert.equal(a.actor.slotTurn,true);assert.equal(s.lastOwnTurn(A),second);
  const r2=h.start(A,rest);own(s,A,86406);h.advanceTo(r2.end);
  assert.equal(a.actor.hp,fresh.hp);assert.deepEqual(a.actor.slots,fresh.slots);
  assert.deepEqual(custody(),objects);assert.deepEqual(h.barrier('leaf').locks.map(l=>l.engaged),[false,false]);
  assert.deepEqual([a.actor,a.io,b.actor,b.io],refs);
  for(const [i,x] of refs.entries())assert.equal([a.actor,a.io,b.actor,b.io][i],x);
  assert.equal(s.lastOwnTurn(A),second);assert.equal(s.currentTurn(A),null);
  assert.deepEqual(h.quotes(A,open),[]);assert.deepEqual(s.assessment().executionFaults,[]);
  assert.equal(h.party.clock(),s.now);
}

{
  const h=await openObstacles({turnEvents:[event(A,0)]}),[a,b]=h.party.actors,s=h.session;
  const atoned=new Map([[b.actor,1]]);a.actor.special.atoned=atoned;
  const before=snapshot(a),count=owners(a);
  h.advanceTo(0);
  assert.equal(s.currentTurn(A),null);assert.equal(s.lastOwnTurn(A),null);
  assert.equal(owners(a),count);assert.equal(a.actor.special.atoned,atoned);assert.equal(atoned.get(b.actor),1);
  assert.deepEqual(snapshot(a),before);
  assert.match(s.assessment().executionFaults[0].reason,/unbound exploration turn lifetime.*Atonement/);
  assert.equal(s.assessment().scorable,false);assert.deepEqual(h.quotes(A,open),[]);
}

{
  const scene=exampleScene();scene.deadline={at:8,sourceRef:ref};
  const h=await openObstacles({scene,turnEvents:[event(A,4)]}),s=h.session,[a]=h.party.actors;
  assert.throws(()=>own(s,A,8),/invalid trusted own-turn schedule/);
  h.advanceTo(4);const turn=s.currentTurn(A),count=owners(a);
  h.advanceTo(8);
  assert.equal(s.currentTurn(A),null);assert.equal(s.lastOwnTurn(A),turn);
  assert.equal(owners(a),count);assert.equal(a.actor.special.onTurn,false);
  assert.deepEqual(s.audit().filter(e=>e.at===8).map(e=>e.type),['deadline','own-turn-end']);
  assert.throws(()=>own(s,A,9),/invalid trusted own-turn schedule/);
  assert.deepEqual(h.quotes(A,open),[]);
}

const bp=packet(battle,'packet');
const {openPartyBattle}=await load(battle,'adventure/party_battle.mjs');
const {Actor:BattleActor,Dice:BattleDice}=await load(battle,bp.nativePath);
const {healAmount}=await load(battle,bp.ownTurns.healing.path);
const zone='hall',W='Wizard',C='Cleric',R='Rogue';
const members=Object.keys(bp.selections).sort((a,b)=>['Wizard','Cleric','Warlock','Rogue'].indexOf(a.split(':')[0])-
  ['Wizard','Cleric','Warlock','Rogue'].indexOf(b.split(':')[0])).map(pick=>({pick,id:pick.split(':')[0],zone,
  lastLongRestFinished:null,inventory:{read:()=>({revision:0,held:[],canSpeak:true,freeHand:true,wearingArmor:!pick.startsWith('Wizard:'),usingShield:false}),
    allows:(_n,components)=>components.materials.length===0}}));
const stamp=(id,methods)=>({id,edition:battle.split('/').at(-1),sourceRef:ref,testRefs:['tests/adventure_turn_authority.mjs'],
  begin:()=>({ok:true}),resolve:()=>({ok:true}),propose:()=>[{}],...methods});
const move=stamp('cross-three-seconds',{precheck:()=>({channel:'movement',duration:3,payment:null})});
const scene={zones:[{id:zone,sourceRef:ref}],geometry:{sense:()=>({})},adapters:[move]};
const arena={sourceRef:ref,testRefs:move.testRefs,certify:({zone:z,positions})=>z===zone && positions.every(p=>p.at===z),
  turnOffset:e=>e.ordinal<4?2:5,canSeeAttacker:()=>true};
const spec={zone,names:Array(4).fill('Orog'),arena,options:{reach:15,rounds:1}};

{
  const t=openPartyBattle({members,seed:821,scene}),s=t.session,[w,,,rogue]=t.party.actors;
  assert.ok(w.actor instanceof BattleActor);
  assert.deepEqual(s.ownTurnEvidence(),bp.ownTurns);
  w.actor.special.incapacitated=true; // IO cannot offer exploration actions; native still dispatches a turn
  assert.ok(w.actor.hp>0 && snapshot(w).state.incapacitated);
  const wCount=owners(w),rCount=owners(rogue),wStream=t.day.rd[0].x;
  // A different actor's three-second work occupies its real channel, but does
  // not impose a fictitious six-second turn on legacy/native entry.
  const [q]=s.quotes(R,{adapterId:move.id});s.start(q);
  own(s,R,2);s.advanceTo(2);assert.match(of(s,'own-turn-skipped')[0].reason,/occupied/);
  assert.equal(owners(rogue),rCount);
  s.advanceTo(3);assert.equal(of(s,'completion').at(-1).at,3);
  assert.equal(s.startNative(spec),true);
  own(s,W,4);s.advanceTo(4);assert.match(of(s,'own-turn-skipped').at(-1).reason,/occupied/);
  while(s.nativeActive)s.nextEvent();
  const finished=s.now,last=s.lastOwnTurn(W),rLast=s.lastOwnTurn(R);
  assert.deepEqual(s.assessment().executionFaults,[]);
  assert.equal(last.kind,'native');assert.equal(rLast.kind,'native');assert.equal(owners(w),wCount+1);
  const ownStep=of(s,'native-step').find(e=>e.boundary.kind==='turn' && e.boundary.index===0);
  assert.equal(ownStep.before[W].state.spent,ownStep.after[W].state.spent);
  assert.ok(ownStep.payments.every(e=>e.actorId!==W),'incapacitated caster does not act');
  const initiativeOnly=new BattleDice(1);initiativeOnly.x=wStream;initiativeOnly.die(20);
  assert.equal(t.day.rd[0].x,initiativeOnly.x,'after the real initiative roll, incapacitated Wizard did not roll a cantrip or weapon attack');
  assert.equal(bp.incapacitationRule.sourceRef.path,'5etools-src/data/conditionsdiseases.json');
  assert.equal(owners(rogue),rCount+1);
  assert.equal(last.at,of(s,'native-step').find(e=>e.boundary.kind==='turn' && e.boundary.index===0).at);
  assert.ok(finished<last.at+6);
  assert.equal(s.currentTurn(W),null);assert.equal(w.actor.special.onTurn,false);
  const steps=of(s,'native-step'),reactions=steps.filter(e=>e.before[R].state.reaction && !e.after[R].state.reaction);
  assert.ok(reactions.length>0,'an actual Uncanny Dodge must spend a reaction');
  assert.ok(reactions.every(e=>e.boundary.index>=16 && e.after[R].state.hp<e.before[R].state.hp));
  assert.equal(new Set(reactions.map(e=>e.id<steps.find(q=>q.boundary.kind==='turn' && q.boundary.index===3).id)).size,reactions.length,
    'at most one native reaction before and one after the Rogue own turn');
  own(s,W,last.at+5);own(s,W,last.at+6);
  s.advanceTo(last.at+6);
  assert.match(of(s,'own-turn-skipped').at(-2).reason,/elapsed/);
  assert.match(of(s,'own-turn-skipped').at(-1).reason,/unable/);
  assert.equal(s.lastOwnTurn(W),last);assert.equal(owners(w),wCount+1);
  delete w.actor.special.incapacitated;
  own(s,W,s.now);s.advanceTo(s.now);
  assert.equal(s.currentTurn(W).at,last.at+6);assert.equal(s.currentTurn(W).kind,'exploration');
  assert.equal(owners(w),wCount+2);assert.equal(s.lastOwnTurn(R),rLast);assert.equal(s.currentTurn(R),null);
  assert.deepEqual(s.assessment().executionFaults,[]);
  assert.equal(s.startNative(spec),false);assert.match(s.assessment().executionFaults.at(-1).reason,/exploration turn has not elapsed/);
  assert.equal(t.day.party[0],w.actor);assert.equal(t.party.clock(),s.now);
  assert.ok(Math.abs(t.day.hours*3600-s.now)<1e-8);
}

{
  const h=openPartyBattle({members,seed:821,bindScene({party,day}){
    const c=party.actors.find(m=>m.id===C);
    const g=c.access().grants.find(g=>g.resource==='Healing Word' && g.route==='prepared');
    assert.ok(g && c.actor.prepared.has(g.resource));
    const claim={spell:g.resource,grantId:g.id,route:'slot',rank:1};
    const bonus=stamp('self-healing-word',{
      precheck(o){assert.equal(o.actorId,C);return {channel:'bonus',duration:6,payment:{timing:'start',claim}};},
      resolve:()=>({ok:true,apply:true}),apply:()=>healAmount(c.actor,day.rd[1].sum(2,4)+c.actor.p.prime)});
    return {scene:{...scene,adapters:[bonus],turnEvents:[event(C,0),event(C,6)]}};
  }});
  const s=h.session,c=h.party.actors.find(m=>m.id===C),d={adapterId:'self-healing-word'},hp=c.actor.hp-=16,slots=c.actor.slots[0];
  s.advanceTo(0);const first=s.currentTurn(C);
  const [q]=s.quotes(C,d),[duplicate]=s.quotes(C,d);assert.equal(q.cost.channel,'bonus');
  s.start(q);assert.equal(c.actor.bonus,false);assert.equal(c.actor.slots[0],slots-1);
  assert.throws(()=>s.start(duplicate),/stale|occupied|window/);assert.deepEqual(s.quotes(C,d),[]);
  s.advanceTo(6);assert.ok(c.actor.hp>hp);assert.equal(c.actor.bonus,true);
  assert.notEqual(s.currentTurn(C).id,first.id);
  const [q2]=s.quotes(C,d);s.start(q2);assert.equal(c.actor.bonus,false);assert.equal(c.actor.slots[0],slots-2);
  s.advanceTo(12);assert.equal(s.currentTurn(C),null);assert.equal(c.actor.bonus,false);
  assert.equal(of(s,'payment').filter(e=>e.accepted).length,2);
  assert.deepEqual(s.assessment().executionFaults,[]);
}
console.log('Live Cold own turns: two paid Knocks, native initiative/Uncanny Dodge, paid bonus, pure quotes, actor-local windows and recovery/tie/gap guards.');
