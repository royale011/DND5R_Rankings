import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
const root=pathToFileURL(process.argv[2]+'/');
const {openDoomvault,sourceDecisions}=await import(new URL('doomvault.mjs',root));
const {chooseOne,walkTo,reachLaboratory,completeLocalMechanisms}=await import(new URL('doomvault_policy.mjs',root));
const PC=['wizard','cleric','warlock','rogue'],A='Dread Legion Outpost',B='Hall of Necromancy',T='Temples of Oppression';
const is=(id,fields={})=>d=>d.adapterId===id&&Object.entries(fields).every(([k,v])=>d[k]===v);
const open=o=>openDoomvault({seed:3,approach:'controlled-fixture',phaiaBargain:'life-preservation',...o});
const one=(s,id,op,args={})=>chooseOne(s.player,id,is(op,args));
const key=(s,id='rebel-key')=>s.result().keys.find(k=>k.id===id);
const actor=(s,id)=>s.party.actors.find(m=>m.id===id);
const at=(s,id)=>s.player.view(id).visible.at;
const good=s=>assert.deepEqual(s.result().coverage.execution.executionFaults,[]);
function enter(s){one(s,'wizard','interview',{target:'syranna'});one(s,'wizard','take',{item:'rebel-key'});
  for(const id of PC)assert(one(s,id,'entry-circle'));good(s);}
function whiteApproach(s){enter(s);for(const id of PC)for(const to of ['area33','area34','area35','white35-rim'])assert(walkTo(s.player,id,to));}
function study(s,id='wizard',gate='g31'){for(let n=0;n<8&&!s.player.view(id).facts.some(f=>f.predicate==='black-gate-nature');n++)one(s,id,'study-gate',{gate});
  assert(s.player.view(id).facts.some(f=>f.predicate==='black-gate-nature'));}
let passed=0;function test(name,fn){fn();passed++;console.log('ok',passed,name);}

test('same actual party, white gate, received contact, natural failed copy, paid healing, two nodes and a new follow-up portal',()=>{
  const s=open(),identities=s.party.actors.map(m=>[m.actor,m.io]),before=actor(s,'cleric').actor.slots.slice();
  completeLocalMechanisms(s.player);good(s);const r=s.result();
  assert.deepEqual(r.nodes.sort(),['g31','g33']);assert.equal(r.reusable,true);
  assert.equal(key(s).position.holder,'follow-lead');assert.deepEqual(key(s).zones,[A,B]);
  assert.equal(key(s,'phaia-key').destroyed,true);assert.deepEqual(key(s,'phaia-key').zones,[B,T]);
  assert.equal(r.checks.find(c=>c.operation==='copy').actor,'phaia');assert.equal(r.checks.find(c=>c.operation==='copy').modifier,7);
  assert.equal(r.damage.filter(h=>h.sourceRef.includes('/entries/6')&&['phaia','wizard'].includes(h.id)).length,2);
  assert.equal(actor(s,'cleric').actor.slots[0],before[0]-1);
  assert.equal(r.positions.find(p=>p.id==='kelson').hp,4);assert.equal(r.positions.find(p=>p.id==='kelson').prone,true);
  assert.equal(at(s,'wizard'),'gatehouse');for(const id of ['cleric','warlock','rogue'])assert.equal(at(s,id),'g33-rim');
  for(const id of ['follow-lead','follow-partner'])assert.equal(at(s,id),'g31-rim');
  assert.equal(r.gateEvents.filter(e=>e.kind==='portal-opened').length,2);
  assert.equal(r.gateEvents.find(e=>e.kind==='portal-closed').creator,'wizard');
  assert(r.communication.some(c=>c.method==='report'&&c.received.status==='received'));
  assert(!r.checks.some(c=>c.operation==='study')); // Syranna actually explained their nature.
  s.party.actors.forEach((m,i)=>{assert.equal(m.actor,identities[i][0]);assert.equal(m.io,identities[i][1]);});
  const final=s.finish();assert.equal(final.localOutcome.parts.find(p=>p.id==='nodes').value,1);
  assert.equal(final.localOutcome.parts.find(p=>p.id==='follow-up').value,true);
  assert.equal(final.cardAssessment.scorable,false);assert.equal(final.cardAssessment.value,null);assert.equal(final.coverage.rankEligible,false);
});

test('white key must remain applied; a partner owning it is not automatic party-wide passage',()=>{
  const s=open();whiteApproach(s);assert.equal(s.referee.gates.fieldActive('white35/32'),true);
  assert.equal(one(s,'cleric','cross-white'),null);assert(one(s,'wizard','apply-key',{gate:'white35/32'}));
  assert(one(s,'cleric','cross-white'));assert(one(s,'wizard','cross-white'));
  assert(walkTo(s.player,'wizard','area32'));assert.equal(s.referee.gates.fieldActive('white35/32'),true);
  assert.equal(one(s,'rogue','cross-white'),null);assert.equal(at(s,'rogue'),'white35-rim');
  assert(walkTo(s.player,'wizard','white32-rim'));assert(one(s,'wizard','apply-key',{gate:'white35/32'}));
  for(const id of ['warlock','rogue'])assert(one(s,id,'cross-white'));good(s);
});

test('physical key placed in a field, then truly retrieved from either rim',()=>{
  const s=open();whiteApproach(s);assert(one(s,'wizard','place-key-in-field',{key:'rebel-key',gate:'white35/32'}));
  assert.equal(key(s).position.at,'white-field');assert.equal(key(s).position.holder,null);
  assert.equal(s.referee.gates.fieldActive('white35/32'),false);assert(one(s,'cleric','cross-white'));
  assert(one(s,'cleric','retrieve-field-key',{key:'rebel-key',gate:'white35/32'}));
  assert.equal(key(s).position.holder,'cleric');assert(s.player.view('cleric').facts.some(f=>f.subject==='rebel-key'&&f.predicate==='glyph-zones'));
  assert.equal(s.referee.gates.fieldActive('white35/32'),false);assert(walkTo(s.player,'cleric','area32'));
  assert.equal(s.referee.gates.fieldActive('white35/32'),true);good(s);
});

test('black source field takes any key, destination permission is separate from current-zone disruption',()=>{
  const s=open({seed:1});reachLaboratory(s.player,{contact:false,copy:false});
  assert.deepEqual(key(s).zones,[A]);assert(walkTo(s.player,'wizard','g31-rim'));study(s);
  assert.equal(s.referee.gates.canDisrupt('wizard','g31'),false);
  assert(one(s,'wizard','apply-key',{gate:'g31'}));assert.equal(s.referee.gates.fieldActive('g31'),false);
  assert(one(s,'wizard','open-black',{gate:'g31',to:'g33'}));
  assert.equal(one(s,'wizard','open-black',{gate:'g31',to:'g101'}),null);good(s);
});

test('field application, original opener, endpoint-union and reverse destination contact are independent',()=>{
  const s=open({seed:1});reachLaboratory(s.player);for(const id of ['wizard','cleric'])assert(walkTo(s.player,id,'g31-rim'));
  one(s,'wizard','open-black',{gate:'g31',to:'g33'});const portal=s.referee.gates.portals()[0];
  one(s,'wizard','give',{item:'rebel-key',target:'cleric'});
  assert.equal(s.referee.gates.portals()[0].creator,'wizard');assert.equal(s.referee.gates.portals()[0].active,true);
  assert.equal(s.referee.gates.fieldActive('g31'),false);
  one(s,'cleric','cross-black');assert.equal(s.referee.gates.fieldActive('g31'),true);assert.equal(s.referee.gates.fieldActive('g33'),false);
  assert.equal(s.referee.gates.portals()[0].active,true);
  // Key contact on arrival permits the actual key holder to return through
  // the still-live portal; it does not grant that ability to a keyless body.
  one(s,'cleric','cross-black');assert.equal(at(s,'cleric'),'g31-rim');assert.equal(s.referee.gates.fieldActive('g31'),false);
  assert(s.result().gateEvents.some(e=>e.kind==='key-applied'&&e.actor==='cleric'&&e.gate==='g31'));
  assert(walkTo(s.player,'wizard','area31'));assert.equal(s.referee.gates.portals()[0].active,true);
  assert(walkTo(s.player,'wizard','area32'));assert.equal(s.referee.gates.portals()[0].active,false);
  assert.equal(s.referee.gates.portals()[0].id,portal.id);assert.equal(s.referee.gates.fieldActive('g31'),false);good(s);
});

test('the explicitly narrower origin-area reading closes on the opener crossing',()=>{
  const s=open({portalReading:'origin-area-only'});reachLaboratory(s.player,{copy:false});walkTo(s.player,'wizard','g31-rim');
  one(s,'wizard','open-black',{gate:'g31',to:'g33'});one(s,'wizard','cross-black');
  assert.equal(at(s,'wizard'),'g33-rim');assert.equal(s.referee.gates.portals()[0].active,false);good(s);
});

test('natural successful and ordinary failed copies pay the originating holder action and retain original permissions',()=>{
  for(const [seed,passedCopy,destroyed] of [[1,true,false],[5,false,false],[3,false,true]]){
    const s=open({seed});reachLaboratory(s.player);const q=s.result().checks.find(c=>c.operation==='copy');
    assert.equal(q.actor,'phaia');assert.equal(q.modifier,7);assert.equal(q.total>=15,passedCopy);
    assert.equal(key(s).zones.includes(T),passedCopy);assert.equal(key(s,'phaia-key').destroyed,destroyed);
    if(!destroyed)assert.equal(key(s,'phaia-key').position.holder,'phaia');
    const c=s.session.audit().find(e=>e.type==='completion'&&e.adapterId==='copy-key');assert.equal(c.actorId,'phaia');
    assert.throws(()=>s.referee.gates.copyAttunement('phaia','phaia-key','rebel-key',T,{total:30}),/foreign|mismatch/);
    assert.throws(()=>s.referee.gates.contactGrant({received:true,zone:T,keys:['rebel-key']}),/foreign/);
    assert.throws(()=>s.referee.gates.dispel('g31',{actor:'wizard',actionId:'made-up'}),/foreign/);good(s);
  }
});

test('a missing key on this actor blocks disruption; a true two-fact report can teach another actor the method',()=>{
  const s=open({seed:1});reachLaboratory(s.player,{copy:false});for(const id of ['wizard','cleric'])walkTo(s.player,id,'g31-rim');study(s);
  assert(s.referee.gates.canDisrupt('wizard','g31'));one(s,'wizard','give',{item:'rebel-key',target:'cleric'});
  assert.equal(s.referee.gates.canDisrupt('wizard','g31'),false);assert.equal(s.referee.gates.canDisrupt('cleric','g31'),false);
  assert(chooseOne(s.player,'wizard',d=>is('report',{to:'cleric'})(d)&&d.factIds.length===2&&d.factIds.every(id=>{
    const f=s.player.view('wizard').facts.find(f=>f.id===id);return ['need-disruption','black-gate-nature'].includes((f.predicate==='reportedClaim'?f.value:f).predicate);
  })));
  assert(s.referee.gates.canDisrupt('cleric','g31'));assert.equal(s.player.view('cleric').facts.filter(f=>f.value?.predicate==='need-disruption').length,1);
  assert(!s.player.view('cleric').facts.some(f=>f.value?.predicate==='lore'));assert(one(s,'cleric','disrupt',{gate:'g31'}));good(s);
});

test('four replies do not guarantee Vault knowledge; refusal and stable0 are genuine no-answer cases',()=>{
  for(const config of [{lore:'repeated'},{lore:'sector-only'},{phaiaBargain:'unestablished'},{}]){
    const s=open(config);reachLaboratory(s.player,{copy:false,heal:Object.keys(config).length>0});
    walkTo(s.player,'wizard','g31-rim');study(s);
    assert.equal(s.referee.gates.canDisrupt('wizard','g31'),false);
    if(!Object.keys(config).length){assert.equal(s.result().positions.find(p=>p.id==='kelson').hp,0);
      assert(s.result().communication.some(c=>c.event?.status==='no-answer'&&c.event?.target==='kelson')||
        s.result().communication.some(c=>c.event?.status==='no-answer'));}
    if(config.phaiaBargain){assert.equal(one(s,'phaia','give',{item:'phaia-key',target:'wizard'}),null);assert.equal(key(s,'phaia-key').position.holder,'phaia');}
    good(s);
  }
});

test('without actual cooperation, first room combat is a material gap and not a free entry victory',()=>{
  const s=open({approach:'unbound'});one(s,'wizard','interview',{target:'syranna'});one(s,'wizard','take',{item:'rebel-key'});one(s,'wizard','entry-circle');
  assert.equal(at(s,'wizard'),'gatehouse');assert(s.result().coverage.gaps.some(g=>g.reason.includes('attack-on-sight')));good(s);
});

test('node progress, retained knowledge and received reusable rights are distinct; no handoff is no follow-up result',()=>{
  const s=open();completeLocalMechanisms(s.player,{deliver:false});const r=s.finish();
  assert.equal(r.localOutcome.parts.find(p=>p.id==='nodes').value,1);assert.equal(r.localOutcome.parts.find(p=>p.id==='follow-up').value,false);
  const t=open();completeLocalMechanisms(t.player,{secondNode:false});const q=t.finish();
  assert.equal(q.localOutcome.parts.find(p=>p.id==='nodes').value,0.5);assert.equal(q.localOutcome.parts.find(p=>p.id==='follow-up').value,true);
});

test('real missed, unintelligible or refused receipt cannot be replaced by a successful traversal',()=>{
  for(const config of [{receiverPresent:false},{receiverUnderstands:false},{receiverAccepts:false}]){
    const s=open(config);completeLocalMechanisms(s.player);assert.equal(s.result().reusable,false);
    if(config.receiverUnderstands===false){assert.equal(key(s).position.holder,'follow-lead');assert(s.result().communication.some(c=>c.method==='report'&&c.event.status==='failed'));}
    if(config.receiverAccepts===false)assert.equal(key(s).position.holder,'wizard');
    assert.equal(s.finish().localOutcome.parts.find(p=>p.id==='follow-up').value,false);good(s);
  }
});

test('current custody revokes a follow-up package; returning the real key does not require retelling already known instructions',()=>{
  const s=open();completeLocalMechanisms(s.player);one(s,'follow-lead','cross-black');assert.equal(at(s,'follow-lead'),'g33-rim');
  one(s,'follow-lead','give',{item:'rebel-key',target:'cleric'});
  assert.equal(s.result().reusable,false);assert.equal(key(s).position.holder,'cleric');
  one(s,'cleric','give',{item:'rebel-key',target:'follow-lead'});assert.equal(s.result().reusable,true);
  assert.equal(s.result().routeReceipts.length,1);good(s);
});

test('a received real A+B key, its telepathic zone names and actual source instructions form an alternative usable handoff',()=>{
  const s=open();completeLocalMechanisms(s.player,{report:false});assert.equal(s.result().routeReceipts.length,0);
  assert(s.result().keyReceipts.some(r=>r.actor==='follow-lead'&&r.from==='wizard'));
  assert.equal(s.result().reusable,true);assert.equal(at(s,'follow-lead'),'g31-rim');assert.equal(at(s,'follow-partner'),'g31-rim');
  assert.equal(s.finish().localOutcome.parts.find(p=>p.id==='follow-up').value,true);good(s);
});

test('first illegal entry damages on that actual own turn, every entry pushes10, and a later own turn damages again',()=>{
  const s=open();enter(s);const before=actor(s,'rogue').actor.hp;
  let chosenEntries=0;s.player.turn('rogue',v=>{
    if(chosenEntries>=2)return null;const d=v.attempts.find(is('enter-active-field',{gate:'g33'}));
    if(d){chosenEntries++;return d;}return v.attempts.find(is('walk',{to:'g33-rim'}))??null;
  });
  const e=s.result().gateEvents.filter(e=>e.kind==='field-intrusion');assert.equal(e.length,2);assert.deepEqual(e.map(x=>x.first),[true,false]);
  assert(e.every(x=>x.pushFeet===10));assert.equal(s.result().damage.length,1);assert.equal(at(s,'rogue'),'g33-back');
  const hp=actor(s,'rogue').actor.hp;s.advance(s.result().at+30);assert.equal(actor(s,'rogue').actor.hp,hp);
  s.player.turn('rogue',v=>v.attempts.find(is('walk',{to:'g33-rim'}))??v.attempts.find(is('enter-active-field',{gate:'g33'}))??null);
  assert(actor(s,'rogue').actor.hp<hp&&hp<before);assert.equal(s.result().damage.length,2);good(s);
});

test('forced push and lethal force damage drop a real held object at the resolved landing',()=>{
  const s=open();one(s,'wizard','interview',{target:'syranna'});one(s,'follow-lead','interview',{target:'syranna'});
  one(s,'follow-lead','take',{item:'player-map'});one(s,'follow-lead','entry-circle');
  for(let n=0;n<2&&s.result().positions.find(p=>p.id==='follow-lead').hp>0;n++){
    if(at(s,'follow-lead')==='g33-back')walkTo(s.player,'follow-lead','g33-rim');one(s,'follow-lead','enter-active-field',{gate:'g33'});
  }
  assert.equal(s.result().positions.find(p=>p.id==='follow-lead').dead,true);
  assert.equal(s.referee.position('player-map').holder,null);assert.equal(s.referee.position('player-map').at,'g33-back');good(s);
});

test('disrupted gates still transport, but their active field uses the explicit3d6 value',()=>{
  const s=open();completeLocalMechanisms(s.player,{deliver:false});
  one(s,'wizard','return-gatehouse',{key:'rebel-key'});assert.equal(s.referee.gates.fieldActive('g33'),true);
  one(s,'rogue','enter-active-field',{gate:'g33'});const entry=s.result().gateEvents.filter(e=>e.kind==='field-intrusion').at(-1);
  assert.deepEqual(entry.damageDice,[3,6]);assert.match(entry.ruling,/conflicts with general 2d4/);good(s);
});

test('prepared Dispel uses real IO, preserves same-turn slot limits and expires after the actual one-minute window',()=>{
  const s=open();reachLaboratory(s.player,{copy:false});for(const id of ['wizard','cleric'])walkTo(s.player,id,'g31-rim');study(s);
  const c=actor(s,'cleric'),slots=c.actor.slots.slice();let castAt;
  s.player.turn('cleric',v=>{if(castAt!==undefined){assert(!v.attempts.some(d=>d.adapterId==='cast-dispel-magic'&&d.route==='slot'));return null;}
    const d=v.attempts.find(d=>is('cast-dispel-magic',{target:'g31',route:'slot',rank:3})(d));if(d)castAt=v.now;return d;});
  assert.equal(c.actor.slots[2],slots[2]-1);assert(s.referee.gates.advantage('g31'));assert(!s.referee.gates.advantage('g33'));
  s.advance(castAt+60);assert(s.referee.gates.advantage('g31'));s.advance(castAt+61);assert(!s.referee.gates.advantage('g31'));
  assert(one(s,'cleric','cast-dispel-magic',{target:'g31',route:'slot',rank:3}));assert.equal(c.actor.slots[2],slots[2]-2);
  one(s,'wizard','disrupt',{gate:'g31'});assert.equal(s.result().checks.filter(c=>c.operation==='disrupt').at(-1).advantage,true);good(s);
});

test('copy/nature checks get no Dispel advantage and Divine Intervention has its own actual one-use payment',()=>{
  const s=open({level:10,seed:1});reachLaboratory(s.player,{copy:false});for(const id of ['wizard','cleric'])walkTo(s.player,id,'g31-rim');
  const c=actor(s,'cleric'),slots=c.actor.slots.slice();assert(one(s,'cleric','cast-dispel-magic',{target:'g31',route:'intervention',rank:3}));
  assert.deepEqual(c.actor.slots,slots);assert.equal(one(s,'cleric','cast-dispel-magic',{target:'g31',route:'intervention',rank:3}),null);
  one(s,'wizard','study-gate',{gate:'g31'});assert.equal(s.result().checks.at(-1).advantage,false);
  walkTo(s.player,'wizard','area31');one(s,'phaia','copy-key',{source:'phaia-key',target:'rebel-key',zone:T});
  assert.equal(s.result().checks.filter(c=>c.operation==='copy').at(-1).advantage,false);
  assert.equal(s.referee.gates.advantage('g33'),false);assert(!s.result().nodes.length);good(s);
});

test('occupied hands block S, not V-only healing; legal full-health healing still really spends its slot',()=>{
  const s=open({seed:1});reachLaboratory(s.player,{copy:false});
  one(s,'wizard','give',{item:'rebel-key',target:'cleric'});one(s,'cleric','draw',{item:'cleric-pouch'});
  const c=actor(s,'cleric'),before=c.actor.slots.slice(),hp=c.actor.hp;
  assert.equal(one(s,'cleric','cast-dispel-magic',{target:'g31',route:'slot',rank:3}),null);
  assert(one(s,'cleric','cast-healing-word',{target:'cleric',route:'slot',rank:1}));
  assert.equal(c.actor.hp,hp);assert.equal(c.actor.slots[0],before[0]-1);assert.equal(c.actor.slots[2],before[2]);
  one(s,'cleric','stow',{item:'cleric-pouch'});assert(one(s,'cleric','cast-dispel-magic',{target:'g31',route:'slot',rank:3}));good(s);
});

test('ordinary Dispel exhausts the actual rank3 pool; waiting alone never replenishes it',()=>{
  const s=open();reachLaboratory(s.player,{copy:false});const c=actor(s,'cleric'),initial=c.actor.slots[2];
  for(let n=0;n<initial;n++)assert(one(s,'cleric','cast-dispel-magic',{target:'g31',route:'slot',rank:3}));
  assert.equal(c.actor.slots[2],0);s.advance(s.result().at+120);
  assert.equal(one(s,'cleric','cast-dispel-magic',{target:'g31',route:'slot',rank:3}),null);
  assert.equal(c.actor.slots[2],0);assert(one(s,'cleric','cast-dispel-magic',{target:'g31',route:'slot',rank:4}));good(s);
});

test('three genuine one-hour group rests close only the authored physical exit; book4h alert remains a separate clock',()=>{
  const s=open();enter(s);for(const id of PC)walkTo(s.player,id,'area33');const start=s.result().at;
  for(let n=0;n<3;n++)s.rest();assert.equal(s.result().alerts.project,3);assert.equal(s.result().restReceipts.length,12);
  assert.equal(s.result().alerts.book,0);assert.equal(s.result().alerts.physicalExitOpen,false);
  assert(s.result().coverage.gaps.some(g=>g.reason.includes('merger')));
  walkTo(s.player,'wizard','g33-rim');assert(one(s,'wizard','return-gatehouse',{key:'rebel-key'}));
  assert.equal(one(s,'wizard','physical-exit'),null);assert(one(s,'wizard','entry-circle'));assert.equal(at(s,'wizard'),'g33-rim');
  s.advance(start+14400);assert.equal(s.result().alerts.book,1);assert.equal(s.result().alerts.project,3);
  assert.throws(()=>s.party.rests.apply({kind:'short-rest',completed:true}),/unbound/);good(s);
});

test('zone security remains authoritative without pretending unimplemented relocation effects are zero-value',()=>{
  const s=open();for(const method of ['dimension-door','teleport','passwall','ethereal','incorporeal']){
    assert.equal(s.referee.barrier(method,'area33','area35').allowed,true);
    assert.equal(s.referee.barrier(method,'area35','area32').allowed,false);
  }
  assert.equal(s.referee.barrier('passwall','area35','area32').partial,'tunnel ends halfway');
  assert.equal(s.referee.barrier('dimension-door','area35','area32').casterLearnsWhy,true);
  assert(s.result().coverage.candidates.some(x=>x.includes('Dimension Door')));assert.match(sourceDecisions.nodes,/six-other-gates/);
});

test('views and quotes do not create knowledge, advance clocks or refresh native turn/payment state; controller sees no referee timers',()=>{
  const s=open(),before=actor(s,'cleric').io.snapshot(),audit=s.session.audit().length,facts=s.player.view('cleric').facts;
  for(let i=0;i<4;i++){const v=s.session.view('cleric');for(const d of v.attempts)s.session.quotes('cleric',d);}
  assert.deepEqual(actor(s,'cleric').io.snapshot(),before);assert.equal(s.result().at,0);assert.equal(s.session.audit().length,audit);
  assert.deepEqual(s.player.view('cleric').facts,facts);assert.equal(s.player.referee,undefined);assert.equal(s.player.party,undefined);
  const source=readFileSync(new URL('doomvault_policy.mjs',root),'utf8');assert(!/\.referee|lifeRecovery|deathDue|\.actor\b|\.hp\b|\.slots/.test(source));
  assert(!JSON.stringify(s.player.view('wizard')).includes('stable-recovery'));good(s);
});

test('an alive Incapacitated target-key holder need not act while the source holder pays the copy action',()=>{
  const s=open({seed:1});assert(reachLaboratory(s.player,{copy:false}));
  const m=actor(s,'wizard'),original=m.actor,io=m.io,source=s.referee.body('phaia');
  // Explicit condition boundary, not an implemented control-acquisition route.
  // Incapacitated alone does not drop held items or imply Unconscious.
  original.special.incapacitated=true;
  assert(original.hp>0&&!original.dead);assert.equal(at(s,'wizard'),at(s,'phaia'));
  assert.equal(key(s).position.holder,'wizard');assert(s.referee.held('wizard').includes('rebel-key'));
  const start=s.session.audit().length;
  assert(one(s,'phaia','copy-key',{source:'phaia-key',target:'rebel-key',zone:T}));
  const event=s.result().gateEvents.find(e=>e.kind==='attunement-copy');assert(event);
  assert.equal(event.actor,'phaia');assert.equal(event.recipient,'wizard');assert.equal(event.roll.modifier,7);
  const completion=s.session.audit().slice(start).find(e=>e.type==='completion'&&e.adapterId==='copy-key');
  assert(completion);assert.equal(completion.actorId,'phaia');assert.equal(completion.channel,'main');
  assert(!s.session.audit().slice(start).some(e=>e.type==='own-turn-start'&&e.actorId==='wizard'));
  assert.equal(actor(s,'wizard').actor,original);assert.equal(actor(s,'wizard').io,io);assert.equal(s.referee.body('phaia'),source);
  assert.equal(original.special.incapacitated,true);assert.equal(key(s).position.holder,'wizard');good(s);
});

test('copy offers and resolution reject an unable source, dead recipient, missing grip or lost contact',()=>{
  for(const condition of ['source-incapacitated','recipient-dead','target-stowed','separated']){
    const s=open({seed:1});assert(reachLaboratory(s.player,{copy:false}));
    if(condition==='source-incapacitated')s.referee.body('phaia').incapacitated=true;
    if(condition==='recipient-dead'){
      // Retain the stale grip evidence deliberately: a dead body is still
      // not another living creature qualified to hold the target key.
      const a=actor(s,'wizard').actor;a.hp=0;a.dead=true;
    }
    if(condition==='target-stowed')assert(one(s,'wizard','stow',{item:'rebel-key'}));
    if(condition==='separated')assert(walkTo(s.player,'wizard','area32'));
    const count=s.result().checks.length;
    assert.equal(s.referee.gates.canCopy('phaia','phaia-key','rebel-key',T),false,condition);
    assert.throws(()=>s.referee.gates.copyEligibility('phaia','phaia-key','rebel-key',T),/mismatch/);
    assert.equal(one(s,'phaia','copy-key',{source:'phaia-key',target:'rebel-key',zone:T}),null,condition);
    assert.equal(s.result().checks.length,count);assert(!key(s,'phaia-key').destroyed);good(s);
  }
});

test('natural failed copying keeps damage, dropped keys and destroyed source before the zero-HP continuation gap',()=>{
  const s=open({seed:3});assert(reachLaboratory(s.player,{copy:false}));
  const m=actor(s,'wizard'),original=m.actor,io=m.io,source=s.referee.body('phaia'),sourceHP=source.hp;
  // Explicit current-HP boundary after genuine arrival/cooperation. The
  // natural check, damage, original bodies and real custody are unchanged.
  original.hp=1;
  assert(one(s,'phaia','copy-key',{source:'phaia-key',target:'rebel-key',zone:T}));
  const r=s.result(),copies=r.gateEvents.filter(e=>e.kind==='attunement-copy');assert.equal(copies.length,1);
  assert(copies[0].roll.total<=10);assert.equal(copies[0].passed,false);assert.equal(copies[0].destroyed,true);
  const hits=r.damage.filter(h=>h.sourceRef===s.binding.rules.keys.ref);assert.equal(hits.length,2);
  assert.equal(source.hp,sourceHP-hits.find(h=>h.id==='phaia').amount);
  assert.equal(original.hp,0);assert.equal(original.dead,false);assert.equal(original.stable,false);
  assert(r.positions.find(p=>p.id==='wizard').prone);assert.deepEqual(s.referee.held('wizard'),[]);
  for(const id of ['rebel-key','phaia-key']){assert.equal(key(s,id).position.holder,null);assert.equal(key(s,id).position.at,'area31');}
  assert.equal(key(s,'phaia-key').destroyed,true);assert.equal(key(s).zones.includes(T),false);
  const completion=s.session.audit().find(e=>e.type==='completion'&&e.adapterId==='copy-key');assert(completion);
  assert.equal(completion.effects.filter(e=>e.kind==='custody').length,2);
  assert(r.coverage.gaps.some(g=>g.reason.includes('Unstable zero-HP own-turn death saves')));
  assert.equal(r.cardAssessment.scorable,false);assert.equal(r.cardAssessment.value,null);
  assert.equal(actor(s,'wizard').actor,original);assert.equal(actor(s,'wizard').io,io);assert.equal(s.referee.body('phaia'),source);good(s);
});

console.log(JSON.stringify({sourceDoomvaultChecks:passed,scope:'conditional 33/31 mechanisms; no whole-card score or guard-combat claim'}));
