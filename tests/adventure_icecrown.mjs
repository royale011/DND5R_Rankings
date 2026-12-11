import assert from 'node:assert/strict';
import {resolve,basename,dirname,join} from 'node:path';
import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
import {createHash} from 'node:crypto';
const root=resolve(process.argv[2]),mod=f=>import(pathToFileURL(join(root,'adventure',f)));
const {binding,openIcecrown}=await mod('icecrown.mjs'),{ids,D,L,real,dream}=await mod('icecrown_geometry.mjs');
const {healAmount,blessHealed,damagingCast}=await mod('f2-original.mjs');
const spellEvents=(h,k)=>h.frost.journal.filter(e=>e.kind===k);
const finish=(h,t=17)=>{h.session.advanceTo(t);assert.deepEqual(h.session.assessment().executionFaults,[]);
  assert.ok(Math.abs(3600*h.day.hours-h.session.now)<1e-8);return h;};
const run=(p,t)=>finish(openIcecrown(p),t);
let n=0;function check(name,fn){fn();console.log('ok',++n,name);}
const sha=b=>createHash('sha256').update(b).digest('hex');
check('source claims, correct coordinates and unmodified addressed parent',()=>{
  const base=join(dirname(root),binding.base),manifest=readFileSync(join(base,'manifest.json'));
  assert.equal(sha(manifest),basename(base));for(const [f,h] of Object.entries(JSON.parse(manifest)))assert.equal(sha(readFileSync(join(base,f))),h);
  assert.equal(binding.score,null);assert.equal(binding.rankEligible,false);assert.deepEqual(binding.weights,{dragon:45,threat:45,'quest-item':10});
  assert(binding.refs['initial-character'].ref.endsWith('/entries/11'));assert(binding.refs['initial-character-fact'].ref.endsWith('/entries/11/entries/1'));
  assert(binding.refs['life-crystals'].ref.endsWith('entries/4/entries/4'));assert.equal(sha(readFileSync('5etools-src/data/items.json')),binding.files['items.json']);
  assert.equal(binding.map4.printedScale,'1 Square = 5 Feet');assert.match(binding.objects.freed,/immediately/);
  assert.match(binding.objects.dream,/end of the character's next turn/);
});
const direct=openIcecrown({seed:1,plan:'mass',counters:false}),cl=direct.party.actors[1],header=direct.session.verificationHeader();
check('four enrolled Actors and seven registered entities, real entry positions and sources',()=>{
  assert.deepEqual(header.groups.party,ids);assert.deepEqual(header.groups.npc,[D,...L]);
  assert.equal(header.actors[D].state.hp,111);assert.equal(header.actors[D].state.maxHp,222);for(const id of L)assert.equal(header.actors[id].state.hp,315);
  assert.deepEqual(direct.party.actors.map((m,i)=>[m.id,m.actor===direct.day.party[i],m.actor.p.level,m.actor.hp,m.actor.p.ac]),
    [['Wizard',true,19,154,13],['Cleric',true,19,193,18],['Warlock',true,19,193,14],['Rogue',true,19,155,17]]);
  for(const m of direct.party.actors){assert.equal(m.actor.sccDay,direct.day);assert.equal(header.actors[m.id].version,m.io.snapshot().version);assert(m.actor.prepared instanceof Set);}
  assert.equal(direct.frost.space.portalReach,20);assert.equal(direct.frost.space.distance('Cleric',D),45);assert.equal(direct.frost.space.distance(D,L[0]),15);
  assert.equal(direct.frost.space.distance(D,L[1]),15);assert.equal(direct.coverage.rankEligible,false);
  assert(!direct.frost.space.move('Cleric',0,6,30));assert(!direct.frost.space.move('Cleric',0,2,30));
  assert.throws(()=>direct.frost.space.through('Cleric',dream,{x:0,y:0,w:1}),/doorway/);
});
check('Mass Heal paid by actual Cleric; stale quote refused; irreversible healing event before subsequent damage',()=>{
  const req={actorId:cl.id,claim:{spell:'Mass Heal',route:'slot',rank:9,grantId:cl.sourceInventory.find(g=>g.resource==='Mass Heal'&&g.families.includes('slot')).grantId}};
  const s=cl.io.snapshot(),[q]=cl.io.enumerate(req,s);assert(q);
  finish(direct);assert.equal(cl.io.commit(req,{...q,expectedVersion:s.version}),false);
  const j=direct.frost.journal,u=j.findIndex(e=>e.kind==='unbound');assert(u>0);assert.deepEqual([j[u-1].kind,j[u-1].to,j[u].to],['hp',222,222]);
  assert.equal(j.filter(e=>e.kind==='unbound').length,1);assert(j.slice(u+1).some(e=>e.kind==='hp'&&e.from===222&&e.to<222));
  assert.equal(direct.frost.dragon.bonds,'unbound');assert.equal(cl.actor.slots[8],s.state.slots[8]-1);
  const [h]=spellEvents(direct,'heal');assert.deepEqual([h.id,h.spell,h.plane,h.n,h.flat,h.max],['Cleric','Mass Heal',real,0,700,false]);
  assert.equal(cl.actor.spent,s.state.spent+1);const audit=direct.session.audit();assert(audit.some(e=>e.payments?.some(p=>p.actorId==='Cleric'&&p.spell==='Mass Heal'&&p.rank===9)));
  assert.equal(audit.find(e=>e.result?.status==='unfinished').result.rankEligible,false);
  assert(spellEvents(direct,'chain').every(e=>new Set(e.targets).size===e.targets.length&&e.targets.length<=4&&e.targets.includes(D)));
  assert(spellEvents(direct,'pc-damage').some(e=>e.id==='Rogue'));assert(direct.frost.monsters.every(e=>e.chain===0));
});
check('own initiative vs another creature’s end-of-turn window',()=>{
  const early=run({seed:36,plan:'mass',counters:false});for(const [h,first] of [[direct,2],[early,1]]){
    const main=spellEvents(h,'Rend').filter(e=>e.action==='Multiattack');assert.equal(main[0].round,first);assert(main.every(e=>e.owner===D&&e.reach<=15));
    assert.equal(main.filter(e=>e.round===first).length,3);
    const end=spellEvents(h,'Rend').filter(e=>e.action==='Pounce');assert(end.length&&end.every(e=>e.owner!==D));
  }
});
check('Atonement controlled interface on same dragon: 221 → 222 → 142; not a Discipline Party claim',()=>{
  const h=openIcecrown(),a={p:{short:'Discipline',level:19},special:{}},d=h.frost.dragon;
  d.temp=150;assert.equal(d.bonds,'bound');const healed=healAmount(d,110);blessHealed(a,d,healed,1);assert.equal(d.hp,221);
  assert.equal(damagingCast(a,['slot',1],true),1);assert.equal(d.bonds,'unbound');assert.equal(spellEvents(h,'unbound').length,1);
  // HP transaction input after mitigation (not a second demonstration of enemy damage rolls).
  d.hp-=80;assert.equal(d.hp,142);assert.equal(d.bonds,'unbound');healAmount(d,80);assert.equal(spellEvents(h,'unbound').length,1);
  d.hp=0;assert.equal(healAmount(d,222),0);assert(d.dead);assert(!cl.actor.p.short);
});
check('Dream: main entry + real BA, phase-local cohort, next action, then separate asynchronous returns',()=>{
  const h=openIcecrown({seed:1,plan:'dream',counters:false,hostiles:'boundary'}),s=h.session,cleric=h.party.actors[1].actor,slots=cleric.slots.slice();
  finish(h,5);assert.equal(s.position('Cleric').at,dream);assert.equal(h.frost.space.distance('Cleric',L[0]),Infinity);
  assert(!h.frost.space.targets('Cleric',60).includes('Rogue'));assert(h.frost.space.targets('Cleric',60).includes('Wizard'));
  assert(h.frost.space.targets('Rogue',60).includes(D));assert(!h.frost.space.targets('Rogue',60).includes('Cleric'));
  const [word]=spellEvents(h,'heal');assert.deepEqual([word.spell,word.rolled,word.flat,word.max,word.healed],['Healing Word',8,5,true,13]);
  assert.equal(cleric.slots[0],slots[0]-1);assert.equal(cleric.bonus,false);assert.equal(h.frost.dragon.hp,124);
  finish(h,9);assert.equal(s.position('Wizard').at,real);assert.equal(s.position('Cleric').at,dream);finish(h,10);
  const cure=spellEvents(h,'heal')[1];assert.deepEqual([cure.spell,cure.range,cure.rolled,cure.healed],['Cure Wounds',5,96,98]);assert.equal(cleric.slots[5],slots[5]-1);
  assert.equal(s.position('Cleric').at,real);assert.equal(h.frost.dragon.bonds,'unbound');assert.equal(s.position('Warlock').at,dream);
  assert(h.frost.journal.indexOf(cure)<h.frost.journal.findIndex(e=>e.kind==='return'&&e.id==='Cleric'));finish(h,11);assert.equal(h.frost.pending.size,0);
});
check('lane exit while a stay is pending, KO/incapacity/dead dragon: scheduled return survives all three',()=>{
  const h=openIcecrown({seed:1,plan:'dream',hostiles:'boundary',rounds:1,counters:false}),a=h.party.actors[1].actor;
  // Controlled post-entry state; not a scored hostile defeat or killing spell.
  finish(h,4);a.hp=0;a.stable=true;a.special.incapacitated=true;h.frost.dragon.hp=0;for(const e of h.frost.monsters)e.hp=0;
  finish(h,5);assert(!h.session.nativeActive);assert.equal(h.session.position('Cleric').at,dream);
  finish(h,9);assert.equal(h.session.position('Cleric').at,dream);finish(h,10);assert.equal(h.session.position('Cleric').at,real);
  assert(!spellEvents(h,'return').find(e=>e.id==='Cleric').combatLane);assert(!spellEvents(h,'heal').some(e=>e.round===2));
});
check('budget does not remove surviving enemies; fixed Heal, daily use, real counterpayment, CON and optional LR',()=>{
  const x=run({plan:'dream',hostiles:'boundary',rounds:1,counters:false});assert(spellEvents(x,'return').every(e=>e.combatLane));
  const f=run({seed:2,plan:'heal',counters:false});assert(spellEvents(f,'heal').some(e=>e.spell==='Heal'&&e.healed===70&&e.n===0));
  const yes=run({seed:36,rounds:1}),no=run({seed:36,rounds:1,lichLR:false});
  assert(yes.frost.monsters.some(e=>e.lr<4));assert(no.frost.monsters.every(e=>e.lr===4));assert.equal(spellEvents(no,'chain').length,2);
  assert.equal(spellEvents(no,'dragon-damage').length,1);assert(no.frost.monsters.every(e=>e.chain===0));assert.equal(no.party.actors[1].actor.slots[8],1);
  for(const h of [yes,no]){assert(spellEvents(h,'source-payment').some(e=>e.spell==='Counterspell'&&e.channel==='reaction'));
    assert(spellEvents(h,'counter').some(e=>L.includes(e.id)));assert(spellEvents(h,'counter').some(e=>ids.includes(e.id)));}
  assert(spellEvents(direct,'dragon-LR').length>0);const refuse=run({seed:1,resist:false,counters:false});assert.equal(refuse.frost.dragon.lr,4);
});
check('ordinary healing rolls, touch movement cost, real Rogue Evasion and trigger-only reaction IO',()=>{
  const word=run({plan:'word',hostiles:'boundary',counters:false}),cure=run({plan:'cure',hostiles:'boundary',counters:false});
  const [w]=spellEvents(word,'heal'),[c]=spellEvents(cure,'heal');assert.deepEqual([w.range,w.healed,w.max,w.rolled],[45,9,false,4]);
  assert.deepEqual([c.round,c.range,c.max,c.rolled,c.healed],[2,5,false,48,53]);assert.equal(cure.party.actors[1].actor.slots[5],1);
  for(const e of spellEvents(direct,'pc-damage').filter(e=>e.id==='Rogue'))assert.equal(e.amount,e.passed?0:Math.floor(e.raw/2));
  const m=direct.party.actors[0],g=m.sourceInventory.find(g=>g.resource==='Counterspell'&&g.families.includes('slot'));assert(g);
  assert.deepEqual(m.io.enumerate({actorId:m.id,claim:{spell:g.resource,route:'slot',grantId:g.grantId}},m.io.snapshot()),[]);
});
console.log(JSON.stringify({checks:n,edition:basename(root),parent:binding.base,rankEligible:false,massHp:spellEvents(direct,'hp').map(e=>e.to)}));
