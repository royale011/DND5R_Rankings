import assert from 'node:assert/strict';
import {test} from 'node:test';
import {readFileSync} from 'node:fs';
import {join} from 'node:path';
import {pathToFileURL} from 'node:url';

const load=name=>import(pathToFileURL(join(process.argv[2],'adventure',name)));
const {openDismantle}=await load('dismantle.mjs');
const {expedition,blindTactics}=await load('dismantle_policy.mjs');
const {damageAgainst}=await load('dismantle_combat.mjs');
const {rules}=JSON.parse(readFileSync(join(process.argv[2],'adventure/dismantle-rules.json')));
const cave='Cave-of-Shattered-Reflection', hub='Vecnas-Grasp';
const open={tableMode:'open-hp',seed:2};
const rod={adapterId:'dismantle',payment:'rod-charge'};
const slot=rank=>({adapterId:'dismantle',payment:'eligible-slot',rank});
const chime={adapterId:'chime'};
const act=(s,id,adapterId,fields={})=>s.act(id,{adapterId,...fields});
const complete=(s,adapter)=>s.audit().filter(e=>e.type==='completion'&&e.adapterId===adapter);
const paid=(s,claim)=>s.audit().filter(e=>e.type==='payment'&&e.accepted&&e.payment.claim===claim);
const enter=s=>{
  for(const id of s.ids)s.start(s.quote(id,{adapterId:'entry'})[0]);
  s.advance(s.now()+6);
};
function kas(s){
  for(const id of ['approach-1','enter-1','walk-to-sun','kas-chamber','tell-kas-keoland'])
    assert.equal(act(s,'Paladin',id).type,'completion');
}
function checkSlotDebits(s){
  for(const e of paid(s,'eligible-slot')){
    const {actorId:id,payment:{cost:{rank}}}=e;
    assert.ok(rank>=7&&rank<=9);
    assert.deepEqual(e.after[id].state.slots,e.before[id].state.slots.map((n,i)=>n-Number(i===rank-1)));
    assert.equal(e.after[id].state.slotTurn,e.before[id].state.slotTurn);
  }
}

// Reuse actual declarations, never HP, payments, or dice from the trace.
const blind=expedition();
const starts=blind.scene.audit().filter(e=>e.type==='start').map(({at,actorId,declaration})=>({at,actorId,declaration}));
function replayUntil(options,stop){
  const scene=openDismantle(options);
  for(const {at,actorId,declaration} of starts){
    scene.advance(at);
    if(stop(scene.player,actorId,declaration))return scene;
    scene.start(scene.quote(actorId,declaration)[0]);
  }
  assert.fail('prefix did not reach the requested action');
}

test('open-HP control: all six orders, physical ejection and actual joint Chime result',()=>{
  for(const order of [[1,2,3],[1,3,2],[2,1,3],[2,3,1],[3,1,2],[3,2,1]]){
    const {scene:s,report:r}=expedition({...open,order});
    assert.equal(r.entry.tableMode,'open-hp');
    assert.equal(s.ownsOriginalIO(),true);
    assert.ok(Object.values(r.initial).every(a=>a.level===20));
    assert.equal(r.contract.value,1,`${order}: ${r.stopped}`);
    assert.equal(r.rankEligible,false);
    assert.deepEqual(r.contract.progress.map(p=>p.value),[true,true,true]);
    assert.equal(r.contract.parts.length,1);
    const dismantles=complete(s,'dismantle');
    assert.deepEqual(dismantles.map(e=>Number(e.effects.find(o=>o.field==='contact').subject.at(-1))),order);
    for(const [i,e] of dismantles.entries()){
      assert.equal(e.channel,'main');assert.ok(e.elapsed>0&&e.payment.paid);
      assert.notEqual(e.actorId,e.effects[0].value);
      for(const id of [...s.ids,'rod','chime'])
        assert.ok(e.changes.some(d=>d.id===id&&d.from===`demiplane${order[i]}`&&d.at===`mouth${order[i]}`));
    }
    assert.equal(paid(s,'rod-charge').length,2);
    assert.equal(paid(s,'eligible-slot').length,1);
    checkSlotDebits(s);
    const [ending]=complete(s,'chime');
    assert.equal(ending.actorId,'Rogue');assert.equal(ending.channel,'main');assert.ok(ending.elapsed>0);
    assert.equal(ending.payment.paid,true);
    assert.ok(ending.before.Vecna.state.hp>0&&ending.before.Vecna.state.hp<=50);
    for(const id of [...s.ids,'rod','chime'])assert.equal(r.positions[id].at,'Astral-Sea');
    assert.equal(r.positions.Vecna.at,'Oerth');assert.equal(r.chime.uses,0);
    assert.equal(paid(s,'chime-use').length,1);
  }
});

test('touch and payment cannot be forged, and two claims cannot pay for one collapse',()=>{
  const s=openDismantle({rodCharges:1});
  assert.throws(()=>s.quote('Paladin',{adapterId:'descend'}),/group route/);
  act(s,'Wizard','entry');
  assert.throws(()=>s.quote('Wizard',{adapterId:'approach-1'}),/group route/);
  for(const id of s.ids.filter(id=>id!=='Wizard'))act(s,id,'entry');
  kas(s);
  assert.throws(()=>s.quote('Wizard',slot(7)),/actual toucher/);
  assert.throws(()=>s.quote('Wizard',{...slot(7),toucher:'Bard'}),/unknown declaration/);
  assert.throws(()=>s.quote('Paladin',{adapterId:'return-1'}),/group route/);
  act(s,'Wizard','touch');
  assert.deepEqual(s.quote('Paladin',slot(7)),[]);
  assert.deepEqual(s.quote('Rogue',slot(7)),[]);
  assert.deepEqual(s.quote('Wizard',slot(6)),[]);
  assert.deepEqual(s.quote('Bard',rod),[]);
  const [one]=s.quote('Wizard',slot(7)), [two]=s.quote('Paladin',rod);
  assert.throws(()=>s.start(JSON.parse(JSON.stringify(one))),/unknown or stale quote/);
  s.start(one);s.start(two);s.advance(s.now()+6);
  const [dismantle]=complete(s,'dismantle');
  assert.equal(complete(s,'dismantle').length,1);
  assert.equal(dismantle.actorId,'Wizard');assert.equal(dismantle.effects[0].value,'Wizard');
  assert.equal(paid(s,'eligible-slot').length,1);checkSlotDebits(s);
  assert.equal(paid(s,'rod-charge').length,0);
  assert.equal(s.report().rod.charges,1);
  assert.throws(()=>s.start(one),/unknown or stale quote/);
  act(s,'Paladin','return-1');
  const r=s.finish();assert.deepEqual(r.contract.progress.map(p=>p.value),[true,false,false]);
  assert.equal(r.contract.value,0);assert.equal(r.positions.Wizard.at,hub);
});

test('transfer does not transfer attunement; attunement and rest do not refill either item',()=>{
  const held=openDismantle({rodCharges:1,chimeUses:0});
  act(held,'Paladin','give',{item:'rod',to:'Bard'});
  enter(held);kas(held);act(held,'Rogue','touch');
  assert.deepEqual(held.quote('Paladin',rod),[]);
  assert.deepEqual(held.quote('Bard',rod),[]);
  assert.deepEqual(held.report().rod,{holder:'Bard',attuned:'Paladin',charges:1});
  const s=openDismantle({rodCharges:1,rodAttuned:null,chimeUses:0});
  const [q]=s.quote('Paladin',{adapterId:'attune'});
  s.start(q);s.advance(s.now()+3599);
  assert.equal(s.report().rod.attuned,null);
  s.advance(s.now()+1);
  assert.deepEqual(s.report().rod,{attuned:'Paladin',holder:'Paladin',charges:1});
  enter(s);kas(s);
  act(s,'Paladin','touch');s.act('Paladin',rod);act(s,'Paladin','return-1');
  act(s,'Paladin','short-rest');
  const r=s.report();
  assert.equal(r.rod.charges,0);assert.equal(r.chime.uses,0);
  assert.equal(r.rest.filter(e=>e.type==='recovery-applied').length,5);
  assert.throws(()=>s.quote('Paladin',{adapterId:'short-rest'}),/only one/);
  assert.throws(()=>s.quote('Wizard',{adapterId:'dawn'}),/unbound action/);
});

test('zero Rod charges use only eligible real slots, and change the blind combat choice',()=>{
  const {scene:s,report:r}=expedition({seed:2,rodCharges:0});
  assert.equal(r.contract.value,1);
  assert.equal(paid(s,'rod-charge').length,0);assert.equal(r.rod.charges,0);
  assert.equal(paid(s,'eligible-slot').length,3);checkSlotDebits(s);
  const [rest]=complete(s,'short-rest');
  assert.equal(rest.elapsed,3600);
  for(const id of s.ids)assert.deepEqual(rest.before[id].state.slots.slice(6),rest.after[id].state.slots.slice(6));
  const debits=paid(s,'eligible-slot');
  assert.ok(debits[0].at<rest.at&&rest.at<debits[1].at);
  // Slot casting pays at start, so completion.before is already post-debit.
  const firstMissile=scene=>scene.audit().find(e=>e.type==='start'&&e.declaration.name==='Magic Missile');
  const full=firstMissile(blind.scene), short=firstMissile(s);
  assert.ok(full.before.Wizard.state.slots[6]>0);
  assert.equal(full.declaration.rank,7);
  assert.equal(short.before.Wizard.state.slots[6],0);
  assert.equal(short.declaration.rank,6);
});

test('damage comes from attack rolls and dice; no Chime win with obscured holder or empty Chime',()=>{
  const {row:vecna}=rules.vecna;
  assert.equal(damageAgainst(vecna,'cold',13,true),6);
  assert.equal(damageAgainst(vecna,'bludgeoning',13,false),0);
  assert.equal(damageAgainst(vecna,'bludgeoning',13,true),13);
  const r=blind.report;
  const logs=r.notes.filter(n=>n.kind==='damage-to-Vecna');
  assert.ok(logs.length>1);
  let hp=vecna.hp.average;
  for(const n of logs){
    assert.equal(n.before,hp);
    for(const d of n.damage)assert.equal(d.applied,damageAgainst(vecna,d.type,d.raw,d.magical));
    hp=Math.max(0,hp-n.damage.reduce((total,d)=>total+d.applied,0));
    assert.equal(n.after,hp);
  }
  assert.equal(r.vecna.hp,hp);
  for(const n of r.notes.filter(n=>n.kind==='rod-attack')){
    assert.equal(n.ac,vecna.ac[0].ac);assert.equal(n.range,5);
    assert.equal(n.hit,n.faces[0]===20||n.faces[0]!==1&&n.faces[0]+n.bonus>=n.ac);
    assert.ok(n.remainingMovement>=0);
  }
  assert.ok(r.notes.some(n=>n.kind==='dread-counterspell'));
  assert.ok(r.notes.some(n=>n.kind==='afterthought'));
  assert.ok(r.notes.some(n=>n.kind==='amplified-hum'));
  for(const settings of [{holdBack:true},{chimeUses:0}]){
    const {scene,report}=expedition({...open,...settings});
    assert.ok(report.vecna.hp>0&&report.vecna.hp<=50);
    assert.deepEqual(report.contract.progress.map(p=>p.value),[true,true,true]);
    assert.equal(report.contract.value,0);assert.equal(paid(scene,'chime-use').length,0);
    assert.equal(report.positions.Vecna.at,cave);assert.equal(report.chime.uses,settings.holdBack?1:0);
    if(settings.holdBack)assert.equal(scene.view('Rogue').visible.Vecna,undefined);
  }
});

function checkChimeQuote(s){
  const p=s.player;
  for(const key of ['audit','report','finish','entry','vecna'])assert.equal(key in p,false);
  assert.throws(()=>p.view('Vecna'),/party member/);
  assert.deepEqual(Object.keys(p.view('Rogue').visible.Vecna),['witnessedRodHits']);
  const n=s.audit().length, quotes=p.quote('Rogue',chime);
  assert.equal(quotes.length,1);
  assert.deepEqual(quotes,[{duration:1,channel:'main',path:'chime',cost:{item:'chime',uses:1,sourceRef:rules.chime.ref.sourceId}}]);
  assert.deepEqual(p.quote('Rogue',chime),quotes);
  assert.equal(s.audit().length,n);assert.equal(p.view('Rogue').chime,1);
  return quotes[0];
}

test('blind opening: same view and quote before payment; optional resistance and ordinary exile are not ritual endings',()=>{
  const firstVisible=(p,id)=>id==='Rogue'&&!!p.view(id).visible.Vecna;
  let observation,quote;
  for(const legendaryPolicy of ['spend','conserve']){
    const s=replayUntil({legendaryPolicy},firstVisible), p=s.player, v=p.view('Rogue');
    assert.equal(v.zone,cave);assert.deepEqual(v.visible.Vecna,{witnessedRodHits:0});
    const q=checkChimeQuote(s);
    if(observation){assert.deepEqual(v,observation);assert.deepEqual(q,quote);}
    observation=v;quote=q;
    const at=p.now();p.start(q);
    // One occupied action; no saving throw or item debit until the spell is cast.
    assert.equal(p.view('Rogue').chime,1);assert.deepEqual(paid(s,'chime-use'),[]);
    assert.throws(()=>p.quote('Rogue',chime),/busy/);
    p.advance(at+q.duration);
    const [end]=complete(s,'chime'), [debit]=paid(s,'chime-use');
    assert.equal(debit.phase,'completion');assert.equal(debit.actionId,end.actionId);
    assert.equal(end.elapsed,1);assert.equal(end.channel,'main');assert.equal(end.payment.paid,true);
    assert.equal(end.before.Vecna.state.hp,rules.vecna.row.hp.average);
    assert.deepEqual(end.before.Rogue.state.slots,end.after.Rogue.state.slots);
    const r=s.finish(), save=r.notes.find(n=>n.kind==='chime-resolution');
    assert.equal(r.chime.uses,0);assert.equal(r.won,false);
    assert.ok(save.face>=1&&save.face<=20);assert.equal(save.bonus,3);assert.equal(save.dc,20);
    assert.equal(save.total,save.face+save.bonus);
    assert.deepEqual(r.contract.progress.map(p=>p.value),[true,true,true]);
    for(const id of [...s.ids,'rod','chime'])assert.equal(r.positions[id].at,cave);
    assert.equal(r.notes.some(n=>n.kind==='ritual-ended-links-vanished'),false);
    if(save.total<20&&legendaryPolicy==='conserve'){
      assert.equal(save.outcome,'temporary-exile');assert.equal(r.vecna.legendary,5);
      assert.equal(r.positions.Vecna.at,'harmless-demiplane');assert.equal(r.vecna.incapacitated,true);
      assert.equal(r.party.Rogue.con,'Banishment');assert.equal(r.stopped,'banishment-return-unresolved');
      assert.equal(r.contract.value,null);
      assert.ok(r.contract.parts[0].reasons.some(reason=>reason.includes(rules.banishment.ref.sourceId)));
    }else{
      assert.equal(save.outcome,save.total<20?'legendary-resistance':'saved');
      assert.equal(r.vecna.legendary,5-Number(save.total<20));assert.equal(r.vecna.banished,false);
      assert.equal(r.contract.value,0);assert.equal(r.positions.Vecna.at,cave);
    }
  }
});

test('blind: same counted blows can produce a paid early cast or chapter victory',()=>{
  // Wizard conserves slots in the second replay. No HP or future rolls are
  // consulted to decide whether to stop attacking, to quote, or to ring.
  const low=replayUntil({},(_p,_id,a)=>a.adapterId==='chime');
  const high=replayUntil({},(_p,_id,a)=>a.adapterId==='door');
  const p=high.player;
  for(let i=0;i<100;i++){
    assert.notEqual(p.next(),null);
    const {id,at}=p.turn();
    if(id==='Vecna'||at!==p.now()){p.advance(p.next());continue;}
    const v=p.view(id), target=v.visible.Vecna;
    if(v.own.state.incapacitated){p.advance(p.next());continue;}
    if(!target){act(p,id,'door');continue;}
    const {ring,strikes}=blindTactics(target);
    if(id==='Rogue'&&ring)break;
    if(id==='Paladin'&&!ring)act(p,id,'rod-attack',{strikes});
    else act(p,id,'pass');
  }
  assert.deepEqual(p.view('Rogue').visible,low.view('Rogue').visible);
  assert.deepEqual(p.view('Rogue').visible.Vecna,{witnessedRodHits:4});
  const early=checkChimeQuote(high), joint=checkChimeQuote(low);
  assert.deepEqual(early,joint);
  assert.deepEqual(p.perform(early),{type:'completion'});
  assert.deepEqual(low.player.perform(joint),{type:'completion'});
  const hr=high.finish(),lr=low.finish();
  assert.ok(hr.vecna.hp>50);assert.equal(hr.contract.value,0);
  assert.ok(lr.vecna.hp>0&&lr.vecna.hp<=50);assert.equal(lr.contract.value,1);
  assert.equal(lr.entry.tableMode,'blind');assert.equal(lr.chime.uses,0);assert.equal(hr.chime.uses,0);
  assert.equal(lr.notes.find(n=>n.kind==='chime-resolution').automaticFailure,true);
  assert.equal(lr.positions.Vecna.at,'Oerth');assert.equal(hr.positions.Vecna.at,cave);
  assert.equal(blind.report.contract.value,lr.contract.value);
});

test('uncovered passage stops unscored, not as a manufactured success or failure',()=>{
  const {scene,report}=expedition({seed:2,passages:'unresolved'});
  assert.equal(report.stopped,'bailey-passage-unresolved');
  assert.equal(report.contract.value,null);
  assert.equal(report.won,false);
  assert.equal(complete(scene,'dismantle').length,0);
});
