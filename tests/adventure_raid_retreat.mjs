import assert from 'node:assert/strict';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
import {test} from 'node:test';

const root=path.resolve(process.argv[2]);
const load=name=>import(pathToFileURL(path.join(root,name)));
const {openGuardedRetreat:open,playGuardedRetreat:play}=await load('raid_retreat.mjs');
const {chooseRetreat:choose}=await load('raid_retreat_policy.mjs');
const [P1,P2,P3,P4]=['member-1','member-2','member-3','member-4'];
const actor=(t,id)=>t.party.actors.find(m=>m.id===id).actor;
const at=(t,id)=>t.session.position(id).at;
const audit=(t,id,type='world')=>t.session.audit().filter(e=>e.type===type&&e.adapterId===id);
const action=(p,id,name,field,value)=>p.view(id).attempts.find(a=>a.adapterId===name&&(!field||a[field]===value));
function use(p,id,name,field,value){
  const d=action(p,id,name,field,value);assert.ok(d,`${id}: ${name} ${value??''} at ${p.now()}`);p.start(id,d);
}
function verified(t,r){
  assert.deepEqual(t.session.assessment().executionFaults,[]);
  assert.equal(r.gap,null);
  assert.equal(r.at,180);
  assert.equal(r.formalScore,null);
  assert.equal(r.coverage.rankEligible,false);
  assert.equal(t.player.now(),t.session.now);
  assert.equal(t.party.clock(),180);
  assert.ok(Math.abs(t.day.hours*3600-180)<1e-8);
}
function drive(t,visit){
  const p=t.player;
  for(let id=p.next();id!==null;id=p.next()){
    if(visit?.(p,id)!==false){
      for(let i=0;;i++){
        assert.ok(i<12,'fixed policy must spend a finite turn');
        const move=choose(p.view(id));if(!move)break;p.start(id,move);
      }
    }
    p.end(id);
  }
  return t.result();
}

test('one cold positive route: separated movers, real priest turns, independently received batches',()=>{
  const t=open({seed:1}),actors=t.party.actors.map(m=>m.actor),r=play(t);
  verified(t,r);
  assert.equal(r.assessment.value,1);
  assert.deepEqual(r.assessment.parts.map(p=>p.weight),[[90,1],[10,1]]);
  const ally=r.events.filter(e=>e.kind==='ally-action');
  assert.deepEqual(ally.map(e=>[e.id,e.action,e.at]),[['eadyan','unbar',12],['eadyan','relay',18]]);
  assert.equal(at(t,'eadyan'),'priest-alcove');
  assert.deepEqual(audit(t,'report','completion').map(e=>[e.actorId,e.at]),[[P4,18]]);
  assert.deepEqual(r.arrivals.map(a=>[a.id,a.at]),[['batch1',29],['batch2',35]]);
  for(const a of r.arrivals){
    assert.deepEqual(a.survivors,Array.from({length:10},(_,i)=>`${a.id}-${i+1}`));
    assert.ok(r.civilians[a.id].every(c=>c.zone==='shelter'&&c.hp===4));
    assert.ok(audit(t,'batch-dash').some(e=>e.declaration.batch===a.id&&e.at<a.at));
  }
  assert.equal(new Set(r.arrivals.flatMap(a=>a.survivors)).size,20);
  assert.deepEqual(actors,t.day.party);
  for(const [i,m] of t.party.actors.entries()){
    assert.equal(m.actor,actors[i]);assert.equal(m.actor,t.day.party[i]);assert.ok(t.session.ownsActorIO(m.id,m.io));
  }
  assert.ok(audit(t,'retreat-enter').some(e=>e.at===6&&e.declaration.id===P4&&e.declaration.to==='road30'));
  assert.ok(r.enemies.some(e=>e.name==='Ambush Drake'&&e.hp===22));
});

test('reception at 18 seconds loses the tie, not the independent civilian receipts',()=>{
  const early=open({seed:1,garrisonLeavesAt:18}),late=open({seed:1,garrisonLeavesAt:19});
  for(const id of early.player.ids)assert.deepEqual(early.player.view(id),late.player.view(id));
  for(const [t,received] of [[early,false],[late,true]]){
    const r=play(t);verified(t,r);
    assert.equal(r.state.reported,received);
    assert.equal(r.assessment.value,received?1:.9);
    assert.equal(audit(t,'report','completion').length,Number(received));
  }
});

test('on entry into a threatened cell, an actual swing or a paid withdrawal is possible, not both',()=>{
  for(const disengage of [false,true]){
    const t=open({seed:1}),p=t.player;assert.equal(p.next(),P1);
    assert.equal(p.view(P1).observation.visible.foes.length,8);
    assert.equal(action(p,P1,'unarmed'),undefined); // visible at 15 ft, not in reach
    use(p,P1,'walk','to','rear');
    assert.equal(at(t,P1),'rear');assert.equal(p.view(P1).observation.visible.feet,15);
    assert.throws(()=>p.start(P4,{adapterId:'dash'}),/actor turn/);
    actor(t,P1).hp=1; // referee fixture: same original Rogue, already wounded
    if(disengage)use(p,P1,'disengage');else use(p,P1,'unarmed','target','C-1');
    assert.equal(action(p,P1,'dodge'),undefined);
    use(p,P1,'walk','to','approach');
    const r=t.result(),hits=r.events.filter(e=>e.kind==='strike'&&e.reaction);
    if(disengage){assert.equal(hits.length,0);assert.equal(at(t,P1),'approach');}
    else{
      assert.deepEqual(r.events.filter(e=>e.kind==='unarmed').map(e=>[e.id,e.target,e.face]),[[P1,'C-1',14]]);
      assert.equal(r.partyLife[P1].hp,0);
      assert.equal(at(t,P1),'rear');assert(hits.some(e=>e.hit&&e.target===P1));
      assert.deepEqual(p.view(P1).observation.visible,{});assert.deepEqual(p.view(P1).attempts,[]);
    }
    assert.equal(p.now(),0);p.end(P1);
  }
});

test('same-clock blockade, returning crew, and interrupted threshold guard',()=>{
  const t=open({seed:1,secondDelay:24,patrolRearAt:30,rearBlockAt:30,garrisonLeavesAt:18});
  let interrupted=false;
  const r=drive(t,(p,id)=>{
    if(id===P1&&p.now()===30){
      assert.equal(at(t,P1),'threshold');
      actor(t,P1).special.incapacitated=true; // positive HP: no action and no screen
      assert.equal(actor(t,P1).hp,10);
      assert.deepEqual(p.view(P1).attempts,[]);
      assert.equal(p.view(P1).observation.visible.at,'threshold');
      interrupted=true;return false;
    }
  });
  verified(t,r);assert(interrupted);
  assert.deepEqual(r.arrivals.map(a=>[a.id,a.at]),[['batch1',29]]);
  assert.equal(r.assessment.value,.45);
  assert.deepEqual(r.events.filter(e=>e.kind==='blockade-entry').map(e=>[e.id,e.at]),[['D-1',30],['D-2',30]]);
  for(const group of ['B','C'])assert(r.events.some(e=>e.kind==='hostile-step'&&e.id.startsWith(group+'-')&&e.to==='rear'&&e.at===30));
  assert(r.events.some(e=>e.kind==='hostile-step'&&e.id.startsWith('A-')&&e.to==='temple'));
  const slain=r.events.filter(e=>e.kind==='civilian-killed');
  assert(slain.length>0);assert.equal(new Set(slain.map(e=>e.id)).size,slain.length);
  assert(slain.every(e=>e.batch==='batch2'));
  assert(r.civilians.batch2.filter(c=>c.hp===0).every(c=>c.fell.zone==='temple'&&c.zone==='temple'));
});

test('a refused lure and no rest window: no fictitious plan or first receipt',()=>{
  const t=open({seed:1,rearCredulous:false}),p=t.player;
  actor(t,P4).hp=7;
  for(const kind of ['short','long'])assert.throws(()=>t.party.rests.begin(P4,kind),/no rest window/);
  assert.deepEqual(t.party.rests.history(),[]);
  const r=play(t);verified(t,r);
  assert.equal(r.assessment.value,0);
  assert.equal(r.partyLife[P4].hp,7);
  assert.deepEqual(r.arrivals,[]);
  assert.deepEqual(r.events.filter(e=>e.kind==='ally-action').map(e=>e.action),['withdraw']);
  assert.equal(r.civilians.batch1.filter(c=>c.hp===0).length,10);
  assert.equal(r.civilians.batch2.filter(c=>c.hp===0).length,10);
  assert.equal(p.active(),null);
});
