import test from 'node:test';
import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';

const address=process.argv[2];
assert(address,'node tests/adventure_mountain_bridge.mjs ADDRESS');
const {openMountain,playMountain}=await import(pathToFileURL(`${address}/adventure/mountain.mjs`));
const {binding,ref}=await import(pathToFileURL(`${address}/adventure/mountain_turns.mjs`));
const events=(t,action)=>t.referee.registry.history.filter(e=>e.action===action);
const row=(t,id)=>t.referee.registry.rows.find(r=>r.id===id);
const slot=(t,id)=>16+t.referee.registry.rows.indexOf(row(t,id));
const sum=faces=>faces.reduce((a,b)=>a+b,0);
const open=(seed=786561,variant='card')=>openMountain({seed,variant,pace:'fast',returnFixture:'expedition'});
const through=(t,at)=>{assert(t.player.prepare());assert(t.player.enter());t.player.wait(at);return row(t,'Thark');};
const clean=r=>{assert.deepEqual(r.coverage.executionFaults,[]);assert.equal(r.score,null);assert.equal(r.coverage.rankEligible,false);};
const ledger=(t,action,id)=>t.session.audit().find(e=>e.detail?.action===action&&e.detail.id===id);

function hitSupport(t,action){
  const row=t.session.audit().find(e=>e.detail?.action==='cut-support-rope'&&e.at===action.at&&e.actorId===action.actorId);
  assert.equal(row.boundary.index,slot(t,action.actorId));
  assert.equal(row.boundary.kind,'turn');
  assert(row.payment.paid);
  assert.deepEqual(row.payment.cost,{main:1});
  assert.equal(row.payment.path,ref('rift'));
  assert(action.reach<=5);
  return row.boundary;
}

test('cold 786561: the first save preserves the messenger, not a free crossing or withdrawal',()=>{
  const arrivals={};
  for(const variant of ['card','early','book']){
    const t=open(786561,variant),thark=row(t,'Thark').e,r=playMountain(t,{until:110});clean(r);
    assert.deepEqual(r.coverage.material,[]);
    assert.equal(r.objectives.entrance.met,true);
    const [cut,miss]=events(t,'cut-support-rope'),[save]=events(t,'bridge-save');
    assert.deepEqual([cut.at,cut.actorId,cut.rope,cut.before,cut.after,cut.face,cut.raw],[31,'rope-cutter',0,8,0,10,12]);
    const boundary=hitSupport(t,cut);
    assert.deepEqual([save.at,save.id,save.cause,save.face,save.modifier,save.dc,save.passed],[31,'Thark','first-support',17,3,10,true]);
    assert.deepEqual(save.point,[133,0,0]);assert.equal(save.sourceRef,ref('rift'));assert.equal(save.ruleRef,ref('Saving Throw'));
    assert.deepEqual(ledger(t,'bridge-save','Thark').boundary,boundary);
    assert.equal(miss.after,miss.before);assert.equal(miss.hit,false);hitSupport(t,miss);
    assert.deepEqual(events(t,'bridge-support-severed').map(e=>[e.remaining,e.crossingDC]),[[1,12],[0,null]]);
    assert(!events(t,'bridge-wall-impact').length&&!events(t,'bridge-fall').length);
    const relay=events(t,'alarm-relay').find(e=>e.actorId==='Thark');
    assert(relay.at>save.at);assert.equal(t.session.position('Thark').at,'cave5');
    assert(events(t,'npc-movement').some(e=>e.id==='Thark'&&e.at===relay.at&&e.to===170&&e.cost<=e.budget));
    assert.equal(row(t,'Thark').e,thark);assert.equal(thark.hp,7);
    arrivals[variant]=events(t,'reinforcement-arrived').find(e=>e.id==='Yarrack')?.at??Infinity;
    assert(Math.abs(t.day.hours-r.at/3600)<1e-9);
    if(variant==='early'){
      assert.equal(r.at,110);assert.equal(r.objectives.withdrawal.met,false);
      assert.deepEqual(Object.keys(r.state.departed).sort(),['cleric','rogue','warlock']);
      assert(events(t,'Javelin').some(e=>e.actorId==='Yarrack'));
    }else{
      assert.equal(r.observation.nativeThrough,60);
      assert.equal(r.objectives.withdrawal.met,true);assert.equal(r.objectives.withdrawal.last,58);
    }
  }
  assert(arrivals.early<arrivals.card&&arrivals.card<arrivals.book);
});

test('786527: failed first save causes a real fatal fall; an already spent reaction cannot be reused',()=>{
  for(const spent of [false,true]){
    const t=open(786527);
    if(spent){
      const a=through(t,30);assert.equal(a.zone,'bridge');assert(a.react);
      a.react=false; // Controlled resource probe: only the existing reaction is unavailable.
      t.player.wait(110);
    }else playMountain(t,{until:110});
    const r=t.result();clean(r);assert.deepEqual(r.coverage.material,[]);
    const [cut]=events(t,'cut-support-rope'),[save]=events(t,'bridge-save'),[fall]=events(t,'bridge-fall');
    const boundary=hitSupport(t,cut);
    assert.equal(save.at,cut.at);assert(!save.passed);
    assert.equal(fall.at,cut.at);assert.equal(fall.feet,195);assert.equal(fall.faces.length,19);
    assert.equal(fall.amount,sum(fall.faces));assert.equal(fall.mode,'forced-movement');
    assert.equal(fall.sourceRef,ref('Falling'));
    const transfer=ledger(t,'bridge-fall','Thark');
    assert.deepEqual(transfer.boundary,boundary);
    assert(transfer.effects.some(e=>e.from==='bridge'&&e.to==='river'&&e.ids.includes('Thark')));
    assert.equal(t.session.position('Thark').at,'river');assert.equal(row(t,'Thark').e.hp,0);
    assert(!events(t,'alarm-relay').some(e=>e.actorId==='Thark'));
    assert(!events(t,'bridge-climb').length&&!events(t,'death-save').some(e=>e.id==='Thark'));
    assert(!events(t,'Opportunity Attack').some(e=>e.at===fall.at));
    if(spent){assert.equal(fall.water,null);assert(!events(t,'bridge-water-reaction').length);}
    else{
      const [water]=events(t,'bridge-water-reaction');
      assert.equal(water.dc,15);assert(!water.passed);assert.equal(water.reactionRemaining,false);
      assert.deepEqual(ledger(t,'bridge-water-reaction','Thark').boundary,boundary);
    }
  }
});

test('786706: a deck move under fire can stall; a later attack hit triggers its own save and water reaction',()=>{
  const t=open(786706),r=playMountain(t,{until:110});clean(r);
  const [check]=events(t,'bridge-crossing-check');
  assert.deepEqual([check.id,check.dc,check.face,check.modifier,check.passed],['Thark',10,7,1,false]);
  assert(events(t,'npc-movement').some(e=>e.id==='Thark'&&e.at===check.at&&e.cost===0&&e.from===e.to));
  assert(!events(t,'bridge-save').some(e=>e.at===check.at)); // failure by less than five
  const [fall]=events(t,'bridge-fall');
  assert.equal(fall.cause,'attack-hit');assert(fall.at>check.at);
  assert(events(t,'Shortbow').some(e=>e.target==='Thark'&&e.hit&&e.at===fall.at));
  assert(!events(t,'bridge-save').some(e=>e.at===25||e.at===30));
  assert(fall.water.passed);assert.equal(fall.amount,Math.floor(sum(fall.faces)/2));
  assert.equal(row(t,'Thark').e.hp,0);
});

test('last support: live grip and paid self-extraction, or fatal impact with no save for the dead',()=>{
  for(const survives of [true,false]){
    const t=open(786561,survives?'early':'card'),a=through(t,31),enemy=a.e;
    // Controlled life and mobility after the first save; the original NPC,
    // ropes, native clock, PC policy and all remaining dice are unchanged.
    assert.equal(a.zone,'bridge');assert.equal(enemy.hp,7);
    enemy.m.speed=0;
    if(survives)enemy.hp=15;
    t.player.wait(44);
    const [impact]=events(t,'bridge-wall-impact'),cut=events(t,'cut-support-rope').find(e=>e.at===impact.at);
    assert.equal(impact.faces.length,2);assert.equal(impact.amount,8);assert.equal(impact.amount,sum(impact.faces));
    assert.deepEqual(impact.from,[133,0,0]);assert.deepEqual(impact.point,[110,0,-23]);
    assert.deepEqual(ledger(t,'bridge-wall-impact','Thark').boundary,hitSupport(t,cut));
    if(!survives){
      assert.equal(enemy.hp,0);assert.equal(t.session.position('Thark').at,'river');
      const [fall]=events(t,'bridge-fall');assert.equal(fall.feet,172);assert.deepEqual(fall.faces,[]);assert.equal(fall.water,null);
      assert(!events(t,'bridge-save').some(e=>e.cause==='second-support'));
      t.player.wait(60);assert(!events(t,'bridge-climb').length);
    }else{
      const save=events(t,'bridge-save').find(e=>e.cause==='second-support');
      assert.equal(save.dc,12);assert.equal(save.at,impact.at);assert(save.passed);
      assert.equal(enemy.hp,7);assert.equal(t.session.position('Thark').at,'bridge');
      assert(!events(t,'bridge-climb').length&&!events(t,'bridge-fall').length);
      enemy.m.speed=20; // Explicit mobility probe: 23 feet at double cost takes two turns.
      t.player.wait(48);
      assert.deepEqual(a.point,[110,0,-3]);assert.equal(t.session.position('Thark').at,'bridge');
      t.player.wait(54);assert.equal(t.session.position('Thark').at,'fort');
      const [start,exit]=events(t,'bridge-climb');
      assert.deepEqual([start.at,start.feet,start.cost,start.budget,start.escaped],[48,20,40,40,false]);
      assert.deepEqual([exit.at,exit.feet,exit.cost,exit.budget,exit.escaped],[54,3,6,20,true]);
      const paid=t.session.audit().filter(e=>e.actorId==='Thark'&&e.detail?.purpose==='climb hanging bridge');
      assert.equal(paid.length,1);assert.equal(paid[0].at,start.at);assert.deepEqual(paid[0].payment.cost,{main:1});
      assert(paid[0].payment.paid);assert.equal(paid[0].boundary.index,slot(t,'Thark'));
      const transfer=t.session.audit().find(e=>e.detail?.action==='bridge-climb'&&e.detail.escaped);
      assert(transfer.effects.some(e=>e.from==='bridge'&&e.to==='fort'&&e.ids.includes('Thark')));
      t.player.wait(110);
      assert(!events(t,'alarm-relay').some(e=>e.actorId==='Thark'));assert.equal(enemy.hp,7);
    }
    assert.equal(row(t,'Thark').e,enemy);clean(t.result());assert.deepEqual(t.result().coverage.material,[]);
  }
});

test('a nonfatal fall leaves a real living NPC in the river and an explicit unbound continuation',()=>{
  const t=open(786527),a=through(t,30);
  // High-HP boundary probe only, not an alternative printed Orc stat block.
  a.e.hp=a.e.m.hp=100;
  t.player.wait(110);
  const r=t.result(),[fall]=events(t,'bridge-fall'),[swept]=events(t,'bridge-swept-away');clean(r);
  assert.equal(a.e.hp,100-fall.amount);assert(a.e.hp>0);assert(swept.prone);
  assert.equal(t.session.position('Thark').at,'river');assert.equal(swept.at,fall.at);
  assert.equal(r.runState,'implementation-gap');assert(r.observation.nativeThrough<110);
  assert(r.coverage.material.some(e=>e.reason.includes('downstream geography')&&e.sourceRef===ref('rift')));
  assert.equal(r.objectives.entrance.met,null);assert.equal(r.objectives.withdrawal.met,null);
  assert(!events(t,'bridge-climb').length&&!events(t,'alarm-relay').some(e=>e.actorId==='Thark'));
  assert.equal(binding.refs.Falling.sha256,'e6b1728f7cf8f4a24d5c3893d521383d8378562fa99b52ab62f9c960e8154bb1');
});
