// Run in the same temporary checkout/build as the original 9+8. Controlled current states, not awards.
import assert from 'node:assert/strict';
import {join,resolve} from 'node:path';import {pathToFileURL} from 'node:url';import {createHash} from 'node:crypto';
const load=f=>import(pathToFileURL(join(resolve(process.argv[2]),'adventure',f+'.mjs')));
const {openIcecrown:open,binding}=await load('icecrown'),{ids,L,D,real,dream}=await load('icecrown_geometry'),{automaticFailure}=await load('icecrown_policy');
const {createCastingInventory}=await load('casting_inventory'),{openPartyBattle}=await load('party_battle');
const groups={},findings=[];const ev=(h,k)=>h.frost.journal.filter(x=>x.kind===k),steps=h=>h.session.audit().filter(x=>x.type==='native-step');
const go=(h,t)=>{h.session.advanceTo(t);assert.deepEqual(h.session.assessment().executionFaults,[]);assert.equal(h.party.clock(),h.session.now);assert(Math.abs(h.day.hours*3600-h.session.now)<1e-7);};
const damage=(a)=>[a.hp,a.temp,a.stable,a.successes,a.failures,a.dead];
// 1: resistance before temp, zero after mitigation, and a living stable actor takes two actual bolts.
{
 const h=open({seed:1,counters:false});go(h,1);const a=h.day.party[3],die=h.day.rd[3];Object.assign(a,{hp:0,stable:true,temp:100,barrierPool:100});a.hit(1,die,false,true);const zero=damage(a);assert.deepEqual(zero,[0,100,true,0,0,false]);
 const bolts=[];for(const t of [2,3]){go(h,t);const e=ev(h,'pc-damage').filter(x=>x.id==='Rogue').at(-1);bolts.push([e.raw,e.automatic,...damage(a)]);}
 assert.deepEqual(bolts,[[47,true,0,77,false,0,1,false],[41,true,0,57,false,0,2,false]]);
 const w=h.day.party[0];Object.assign(w,{hp:0,temp:300,barrierPool:300,stable:true});w.hit(2*w.p.hp-1,die,false,true);const below=damage(w);assert.deepEqual(below,[0,147,false,0,2,false]);w.hit(1,die,true);assert(w.dead);
 const cl=h.day.party[1];Object.assign(cl,{hp:0,temp:500,barrierPool:500,stable:true});cl.hit(2*cl.p.hp,die);assert(cl.dead);groups.damage={zero,bolts,below,atMassive:damage(cl)};
}
// 2: no invented STR attack. STR predicate on actual body; DEX actual HP delta and separate player observation.
{
 const rows=[];for(const mode of ['awake','incapacitated','unconscious']){const h=open({seed:1,counters:false});go(h,1);const a=h.day.party[3];if(mode!=='awake')a.special[mode]=true;
 const view=h.session.view('Rogue').observation.visible.visible.includes(L[0]);const str=automaticFailure(a,'str'),dex=automaticFailure(a,'dex');assert.equal(str,mode==='unconscious');assert.equal(dex,str);let hp=a.hp;go(h,2);const e=ev(h,'pc-damage').find(x=>x.id==='Rogue');assert.equal(e.automatic,dex);assert.equal(hp-a.hp,mode==='awake'?(e.passed?0:e.raw>>1):e.passed?e.raw>>1:e.raw);rows.push({mode,str,view,raw:e.raw,passed:e.passed,lost:hp-a.hp});}
 if(rows[0].view&&!rows[1].view)findings.push('incapacitated-observation');
 // Adjacent real Rend on a current positive-HP Unconscious target. Matched inability to react.
 const rends={};for(const mode of ['incapacitated','unconscious']){const h=open({seed:1,hostiles:'boundary',counters:false}),e=h.frost.monsters[0];e[mode]=true;h.frost.dragon.hp=222;
 assert(h.frost.space.move(e.id,-3,11,5));assert(h.frost.space.move(e.id,-2,11,5));assert.equal(h.frost.space.distance(D,e.id),5);go(h,5);
 rends[mode]=ev(h,'Rend').filter(x=>x.id===e.id).map(x=>[x.owner,x.face,x.damage,x.reach]);}
 assert(rends.unconscious.some(x=>x[1]!==20&&x[2]>0));if(JSON.stringify(rends.unconscious)===JSON.stringify(rends.incapacitated))findings.push('adjacent-unconscious-Rend-uses-ordinary-attack');groups.conditions={saves:rows,rends};
}
function stockHost(voice,mat){const ref=binding.refs.f2.ref;let h;const stock=createCastingInventory({actors:ids.map(id=>({id,hands:2,wearingArmor:['Cleric','Rogue'].includes(id),canSpeak:id!=='Wizard'||voice,sourceRef:ref})),items:[...ids.map(id=>({id:id+'-pouch',kind:'component-pouch',holder:id,held:mat&&id==='Wizard',sourceRef:ref})),...(mat?[{id:'leather',kind:'material',componentText:'a piece of cured leather',holder:'Wizard',held:true,sourceRef:ref}]:[])],clock:()=>h?.session.now??0,locate:id=>h?.session.position(id).at??real,withinReach:()=>false,accepts:()=>false});
 h=openPartyBattle({members:ids.map((id,i)=>({id,pick:binding.picks[i],zone:real,lastLongRestFinished:null,inventory:stock.forActor(id)})),seed:36,f2:{rounds:2},scene:{zones:[real,dream].map(id=>({id,sourceRef:ref})),verification:{sourceRef:ref,groups:{guards:L,patient:[D]}}}});stock.bindSession(h.session);assert(h.session.startNative({zone:real,npcOperationId:'4a-f2'}));return h;}
function quote(m,spell){const req={actorId:m.id,claim:{grantId:m.sourceInventory.find(g=>g.resource===spell&&g.families.includes('slot')).grantId,spell,route:'slot'}};const s=m.io.snapshot();return {s,req,q:m.io.enumerate(req,s)[0]};}
// 3: actual same material hand, actual speechless S-only responder, observer reversed, not merely a catalogue lookup.
{
 const h=stockHost(true,true),w=h.party.actors[0],{s,req,q}=quote(w,'Mage Armor');assert(!s.state.inventory.freeHand&&q);assert(w.io.commit(req,{...q,expectedVersion:s.version}));go(h,0);const west=steps(h)[0];assert(!west.events.some(e=>e.kind.startsWith('counter')&&e.id==='Wizard'));const v=stockHost(false,false),wiz=v.party.actors[0];wiz.actor.invisible=true;assert(!quote(wiz,'Mage Armor').q);go(v,0);const vs=steps(v)[0];assert(vs.events.some(e=>e.kind==='counter'&&e.id===L[0]&&e.caster==='Wizard'));assert(vs.payments.some(p=>p.actorId==='Wizard'&&p.rank===3));
 const d=open({seed:1,plan:'dream',hostiles:'boundary'});go(d,5);assert.equal(d.session.position('Cleric').at,dream);assert.equal(d.frost.space.distance('Cleric',L[0]),Infinity);assert(!d.frost.visible(L[0],'Cleric',60));assert(ev(d,'heal').some(e=>e.id==='Cleric'));assert(!ev(d,'counter').some(e=>e.caster==='Cleric'));
 groups.casting={materialHeld:s.state.inventory.held.map(x=>x.id),materialPaid:s.state.slots[0]-w.actor.slots[0],silentWest:vs.payments.filter(p=>p.family==='slot').map(p=>[p.actorId,p.rank]),trueSightDistance:v.frost.space.distance('Wizard',L[0]),dreamCleric:d.session.position('Cleric').at};
}
// 4: reconstruct every slot balance and reaction (interrupted attempts too). Count non-vacuous cross-turn uses.
{
 const h=open({seed:36,rounds:3});go(h,17);const ledger=[];let n=0;for(const s of steps(h)){const {actorId:owner,round}=s.boundary;const slots=s.payments.filter(x=>x.family==='slot');for(const id of ids){const p=slots.filter(x=>x.actorId===id);assert(p.length<=1);assert(p.every(x=>x.kind==='Actor.pay'));assert.deepEqual(s.after[id].state.slots,s.before[id].state.slots.map((v,i)=>v-Number(p[0]?.rank===i+1)));}
 for(const id of [...ids,...L]){const uses=s.events.filter(e=>e.id===id&&['Shield','counter','counter-interrupted'].includes(e.kind));let available=owner===id||s.before[id].state.reaction;for(const e of uses){assert(available);available=false;n++;}assert.equal(s.after[id].state.reaction,available);}
 if(slots.length)ledger.push([round,owner,...slots.map(x=>[x.actorId,x.rank])]);}assert(n&&ledger.some(row=>row.length===4));groups.turns={steps:steps(h).length,reactions:n,ledger};
}
const hash=v=>createHash('sha256').update(JSON.stringify(v)).digest('hex');
const semantic=s=>[s.at,s.boundary,s.before,s.after,s.events,s.payments];
// 5: 8 max per authorization, so compare overlapping uninterrupted windows, not a fictitious rounds:20.
{
 const opts={seed:3,plan:'dream',counters:false,hostiles:'boundary'},parts=[[8,1,8,3],[1,1,1,8,8,1]],hs=parts.map(p=>open({...opts,rounds:p[0]}));const refs=hs.map(h=>h.party.actors.map(m=>({actor:m.actor,io:m.io,prep:m.actor.prepared,items:m.io.snapshot().state.inventory.onPerson})));const cuts=parts.map(p=>p.map((_,i)=>p.slice(0,i+1).reduce((a,b)=>a+b,0)));
 for(const h of hs)h.day.party[1].special.incapacitated=true;
 for(let r=1;r<=20;r++){for(const [i,h] of hs.entries()){const k=cuts[i].indexOf(r-1);if(k>=0){assert(h.frost.paused);go(h,119);assert.equal(h.session.now,(r-1)*6-1);h.frost.resume(parts[i][k+1]);}go(h,r*6-1);assert.equal(h.session.now,r*6-1);h.party.actors.forEach((m,j)=>{const x=refs[i][j];assert.equal(x.actor,h.day.party[j]);assert.equal(x.io,m.io);assert.equal(x.prep,m.actor.prepared);assert(h.session.ownsActorIO(m.id,x.io));assert.deepEqual(x.items,m.io.snapshot().state.inventory.onPerson);});}
 assert.deepEqual([...hs[0].frost.pending],[...hs[1].frost.pending]);assert.deepEqual(hs[0].frost.journal,hs[1].frost.journal);assert.deepEqual(steps(hs[0]).slice(-7).map(semantic),steps(hs[1]).slice(-7).map(semantic));for(const id of ids)assert.deepEqual(hs[0].session.position(id),hs[1].session.position(id));}
 const a=hs[0],returns=ev(a,'return');assert(returns.some(e=>e.at===49&&e.id==='Wizard'));assert.equal(steps(a).length,140);
 const c=open({seed:1,plan:'dream',hostiles:'boundary',rounds:1,counters:false});go(c,4);for(const e of c.frost.monsters)e.hp=0;go(c,5);const due=[...c.frost.pending].map(([id,p])=>[id,p.dueTurn]);go(c,12);assert.deepEqual(ev(c,'return').map(e=>e.id).sort(),due.map(x=>x[0]).sort());assert(ev(c,'heal').some(e=>e.at===10&&e.healed===98));
 const p=open({seed:3,plan:'dream',rounds:1,counters:false}),b=open({seed:3,plan:'dream',rounds:3,counters:false});go(p,5);p.frost.resume(2);go(p,17);go(b,17);assert(p.frost.dragon.dead);assert.deepEqual(steps(p).map(semantic),steps(b).map(semantic));groups.resume={parts,steps:140,semanticHash:hash(steps(a).map(semantic)),clock:a.session.now,returns:returns.length,return49:true,clearDue:due,clear:ev(c,'return').map(e=>[e.at,e.id]),deadReturns:ev(p,'return').map(e=>[e.at,e.id])};
}
console.log(JSON.stringify({groups,findings}));
