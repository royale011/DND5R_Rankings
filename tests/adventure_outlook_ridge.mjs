import test from 'node:test';
import assert from 'node:assert/strict';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
const load=n=>import(pathToFileURL(resolve(process.argv[2],'adventure',n+'.mjs')));
const {openOutlookRidge:open}=await load('outlook_ridge');
const {nextRidgeAction}=await load('outlook_ridge_policy');
const W='Wizard', B='Bard', R='Rogue', S='Sorcerer', RIDGE='Carapace-Ridge';
const view=(h,id)=>h.seat(id).view();
const zone=(h,id)=>view(h,id).visible.position.zone;
const claim=(h,id,d)=>h.seat(id).quote(d);
function start(h,id,d){return h.seat(id).start(claim(h,id,d));}
function act(h,id,d){const q=start(h,id,d);h.advance(q.due);const e=h.audit().findLast(e=>e.actionId===q.key);
  assert.equal(e.type,'completion',JSON.stringify(e));assert.equal(e.payment,null);return e;}
const step=(h,id,to)=>act(h,id,{adapterId:'step',to});
const ask=h=>{act(h,B,{adapterId:'ask'});h.advance(h.now()+6);};
const trail=(h,id,method)=>act(h,id,{adapterId:'seek-trail',method});
function via(h,id,to,pace='normal'){
  const d=nextRidgeAction(view(h,id),{to,pace});assert(d,`${zone(h,id)} -> ${to}`);return act(h,id,d);
}
function land(h,id){
  if(id===S&&zone(h,R)==='Sanctum')step(h,R,[-2,-2]);
  const paths={[W]:[[0,0]],[B]:[[-1,1],[0,1],[0,0]],[R]:[[-1,-1],[0,-1],[0,0]],
    [S]:[[-3,-1],[-2,-1],[-1,-1],[0,-1],[0,0]]};
  for(const p of paths[id])step(h,id,p);for(const adapterId of ['cross','land'])act(h,id,{adapterId});
}
function lip(h,id,side='west'){
  for(const p of side==='west'?[[0,1],[-1,1],[-2,1],[-3,1]]:[[0,1],[1,1]])step(h,id,p);
}
function west(h,id){land(h,id);lip(h,id);via(h,id,'West Bench');via(h,id,'Cliff Foot');via(h,id,'West Sign');}
function fork(h,id){for(const to of ['Stone Bypass','North Trail','Fork'])via(h,id,to);}
function close(h){h.advance(h.report().ridge.observationSeconds);const result=h.report().objectives;
  assert.deepEqual(result.executionFaults,[]);return result;}
const has=(h,id,subject)=>view(h,id).facts.some(f=>f.subject===subject);

test('real conversation, observed theft, delayed split-seat pursuit and living handoff on the original clock',()=>{
  const h=open({extraSeconds:3600,litTorch:R,replySeconds:6}), party=h.party, inv=h.inventory;
  const {actor,io}=party.actors.find(a=>a.id===R), token=inv.evidenceIdentity('travel-torch');
  h.advance(3580);ask(h);assert(has(h,B,'Malaina-secret'));
  land(h,R);lip(h,R);assert.equal(h.report().ridge.arrivals.length,0);assert.equal(zone(h,R),'Outlook');
  const d={adapterId:'travel',to:'West Bench'}, q=claim(h,R,d);
  assert.throws(()=>h.seat(B).start(q),/foreign/);
  const descent=h.seat(R).start(q);assert.equal(descent.due-h.now(),20);
  h.advance(h.now()+10);assert.equal(view(h,R).visible.position.elevationFt,125);assert.equal(zone(h,R),'Outlook');
  h.advance(descent.due);assert.equal(zone(h,R),'West Bench');assert.equal(view(h,R).visible.position.elevationFt,100);
  via(h,R,'Cliff Foot');via(h,R,'West Sign');trail(h,R,'tracks');assert(has(h,R,'Kas-trail'));assert(!has(h,W,'Kas-trail'));
  assert.throws(()=>claim(h,R,{adapterId:'seek-trail',method:'tracks'}),/already examined/);
  fork(h,R);via(h,R,'Screened Spur');const e=via(h,R,RIDGE);
  const r=h.report(), [a]=r.ridge.arrivals;
  assert.equal(a.eventId,e.id);assert.equal(a.id,R);assert.equal(a.at,h.now());assert.equal(a.encounter,null);
  assert(a.at>3600);assert.equal(zone(h,B),'Sanctum');assert(has(h,R,RIDGE));assert(!has(h,B,RIDGE));
  assert.equal(r.ridge.geyserRound,0);assert.equal(r.ridge.encounters.length,0);
  assert.equal(r.ridge.next.opponents.length,4);assert.equal(r.ridge.next.vaeve.hasSpoken,false);
  assert(!JSON.stringify(view(h,R)).includes('Vaeve'));
  assert.equal(r.objectives.value,null);assert.equal(r.rankEligible,false);
  assert.equal(h.party,party);assert.equal(h.inventory,inv);assert.equal(inv.evidenceIdentity('travel-torch'),token);
  assert.equal(h.party.actors.find(a=>a.id===R).actor,actor);assert(h.ownsIO(R,io));
  assert.equal(r.torchFuel[0].end.cause,'wind');assert.equal(a.flames[0][1],false);
  assert.equal(r.rests.length,0);for(const id of [W,B,R,S])assert.deepEqual(r.party[id].state,r.initial[id].state);
  const custody=h.audit().find(e=>e.effects?.some(o=>o.value==='stolen-by-Kas'));
  assert(custody.at<r.milestone.at&&r.milestone.at<a.at);assert.equal(r.milestone.id,R);
  assert.deepEqual(close(h).parts.map(p=>[p.id,p.value]),[['pursuit',true],['secret',true]]);
  assert.equal(h.report().objectives.value,1);
});

test('a shelf and a wrong fork do not count, and results cannot be supplied by seats',()=>{
  const h=open({deaf:[W,B,R,S],replySeconds:6});ask(h);
  assert.deepEqual(h.report().secrets,[]);assert.throws(()=>claim(h,W,{adapterId:'seek-trail',method:'bodies'}),/accessible/);
  land(h,W);assert.throws(()=>claim(h,W,{adapterId:'travel',to:RIDGE}),/adjacent/);
  assert.throws(()=>claim(h,W,{adapterId:'travel',to:'West Bench',arrived:true}),/unbound field/);
  assert.throws(()=>claim(h,W,{adapterId:'cast',name:'Fly'}),/unbound/);
  lip(h,W);assert.throws(()=>claim(h,W,{adapterId:'seek-trail',method:'listen'}),/accessible/);
  via(h,W,'West Bench');via(h,W,'Cliff Foot');via(h,W,'West Sign');via(h,W,'Stone Bypass');via(h,W,'North Trail');via(h,W,'Blind Cleft','slow');
  assert(!JSON.stringify(view(h,W)).includes(RIDGE));assert.equal(h.report().ridge.arrivals.length,0);
  assert.deepEqual(close(h).parts.map(p=>p.value),[false,false]);
});

test('vent count 20 damages the actual Wizard; a branch around it costs different time and no HP',()=>{
  const h=open({seed:1,continualFlameOnPouch:W});west(h,W);
  assert.equal(view(h,W).visible.light,'bright');
  const before=view(h,W).own.state.hp, slots=view(h,W).own.state.slots;
  via(h,W,'Vent Approach');const at=h.now();assert.equal(h.report().ridge.geyserStart,at);
  via(h,W,'Vent Mouth');assert.equal(h.now(),at+5);assert.equal(view(h,W).own.state.hp,before);
  h.advance(at+6);const e=h.report().notes.find(n=>n.kind==='eruption');
  assert.equal(e.vent,1);assert.equal(e.dc,18);assert.equal(e.hits[0].id,W);assert(e.hits[0].amount>0);
  assert.equal(view(h,W).own.state.hp,before-e.hits[0].amount);
  assert.deepEqual(view(h,W).own.state.slots,slots);via(h,W,'North Bank');via(h,W,'North Trail');
  via(h,W,'Fork','slow');via(h,W,'Screened Spur');via(h,W,RIDGE);
  assert(h.report().ridge.arrivals[0].entryConditions.hp<before);
  const other=open({seed:1});west(other,W);fork(other,W);via(other,W,'Screened Spur');via(other,W,RIDGE);
  assert.equal(other.report().ridge.geyserStart,null);assert.equal(view(other,W).own.state.hp,before);
  assert.notEqual(other.now(),h.now());
});

test('the exposed Outlook route can trigger the four printed demons, instead of awarding a path',()=>{
  const h=open({seed:1});west(h,S);via(h,S,'Cliff Foot');via(h,S,'Open Foot','normal');
  const [e]=h.report().ridge.encounters;assert.equal(e.scene,'cliff-demons');
  assert.deepEqual(e.opponents.map(o=>o.name),['Degloth','Degloth','Vlazok','Vlazok']);
  assert.equal(e.order.length,5);assert.equal(h.report().ridge.arrivals.length,0);
  assert.throws(()=>claim(h,S,{adapterId:'travel',to:'East Sign',pace:'slow'}),/tactical handoff/);
  assert.equal(close(h).parts[0].value,null);
});

test('actual Stealth changes exposure and the Ridge has its own distinct encounter',()=>{
  const h=open({seed:1});west(h,R);via(h,R,'Cliff Foot');via(h,R,'Open Foot','slow');via(h,R,'East Sign','slow');trail(h,R,'bodies');
  assert(has(h,R,'Kas-trail'));assert.equal(h.report().ridge.encounters.length,0);
  assert.match(view(h,R).facts.find(f=>f.subject==='Kas-trail').value,/Three mangled/);
  const e=open({seed:1});west(e,S);fork(e,S);via(e,S,'Open Spur');via(e,S,RIDGE);
  const r=e.report(),[handoff]=r.ridge.arrivals,[enc]=r.ridge.encounters;
  assert.equal(handoff.encounter,'carapace-bunker');assert.equal(enc.scene,handoff.encounter);
  assert.deepEqual(enc.opponents.map(o=>o.name),['Quavilithku Spyder-Fiend',...Array(3).fill('Kakkuu Spyder-Fiend')]);
  assert.equal(enc.order.length,5);assert.notDeepEqual(handoff.feet,[-515,595,0]);
  assert.throws(()=>claim(e,S,{adapterId:'ask'}),/tactical handoff/);
  assert.deepEqual(close(e).parts.map(p=>p.value),[true,false]);
});

test('slippery approach can fail without advancing and a reverse climb reserves its actual landing',()=>{
  const h=open({seed:1});land(h,W);lip(h,W,'east');
  const d=start(h,W,{adapterId:'travel',to:'East Bench'});
  h.advance(h.now()+10);assert.equal(view(h,W).visible.position.elevationFt,150);
  h.advance(d.due);assert.equal(zone(h,W),'Outlook');
  const r=h.report().notes.find(n=>n.kind==='traversal');assert(r.roll.total<15);assert.equal(r.feet,0);
  for(const to of [[0,1],[-1,1],[-2,1],[-3,1]])step(h,W,to);
  via(h,W,'West Bench');land(h,B);for(const to of [[0,1],[-1,1],[-2,1]])step(h,B,to);
  const up=start(h,W,{adapterId:'travel',to:'Outlook'});
  assert.throws(()=>claim(h,B,{adapterId:'step',to:[-3,1]}),/occupied/);
  h.advance(up.due);assert.equal(zone(h,W),'Outlook');assert.deepEqual(view(h,W).visible.position.cell,[-3,1]);
});
