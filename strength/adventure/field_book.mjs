// A fresh party, local short rest and physical book custody. Isolate one
// next-turn check by the book's owner, out of combat and uninterrupted.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';

const [dir, taskFile] = process.argv.slice(2);
const task = JSON.parse(readFileSync(taskFile));
const load = n=>import(pathToFileURL(dir+'/adventure/'+n+'.mjs'));
const {openPartyBattle} = await load('party_battle');
const {createCastingInventory} = await load('casting_inventory');
const packet = JSON.parse(readFileSync(dir+'/packet.json'));
const ids = ['wizard','cleric','warlock','rogue'];
let h;
const clock = ()=>h?.session.now ?? 0;
const locate = id=>h?.session.position(id).at ?? 'camp';
const inventory = createCastingInventory({
  clock, locate, withinReach:({actorId,recipientId,at})=>locate(actorId)===(recipientId?locate(recipientId):at),
  accepts:()=>true, actors:ids.map(id=>({id,hands:2,canSpeak:true,wearingArmor:id!=='wizard',
    sourceRef:'field:pre-briefing-in-camp'})), items:[],
});
const evidence = {edition:'field-book-v1',sourceRef:'XPHB:Guidance',testRefs:['tests/test_adventure_field_challenges.py']};
let focus=null, rolled=null;
const cast = {...evidence,id:'self-guidance',propose:()=>[],
  precheck:(o,d)=>{
    assert.equal(o.actorId, 'warlock');
    assert.equal(d.spell, 'Guidance');
    assert(!h.party.actors[2].actor.con);
    return h.party.actors[2].io.plan(o,d);
  },
  begin:()=>({ok:true}),resolve:e=>({ok:e.paid,apply:!!e.paid}),
  apply:e=>{focus=Object.freeze({target:e.actorId, skill:task.skill, until:e.now+60});}};
const test = {...evidence, id:'single-check', propose:()=>[],
  precheck:(o,d)=>{
    assert.equal(o.actorId,'warlock');
    assert.equal(d.skill,task.skill);
    return {channel:'main',duration:6,payment:null};
  },begin:()=>({ok:true}),
  resolve:e=>{
    const s=e.own.state;
    assert(s.con==='Guidance' && focus?.target===e.actorId && focus.skill===e.attempt.skill
           && e.now<focus.until && !rolled && s.hp>0 && a.exhaust===0);
    const skill=e.attempt.skill;
    const rolls=[h.day.r.die(20)];
    const hostile=task.level===12;
    if(!!s.advantage[skill]!==hostile)rolls.push(h.day.r.die(20));
    const face=(hostile?Math.min:Math.max)(...rolls);
    const natural=Math.max(face,s.checkFloor[skill])+s.mod[skill];
    const guidance=h.day.r.die(4);
    return {ok:true,apply:true,payload:{rolls,natural,guidance,success:natural+guidance>=task.dc}};
  },
  apply:(_e,d)=>{rolled=d.payload;}};

const members = ids.map((id,i)=>({
  id, pick:task.picks[i], zone:'camp', inventory:inventory.forActor(id), lastLongRestFinished:null,
  ...(id==='cleric' && task.level>=10 ?
    {interventionHistory:{remainingLongRests:0,evidence:'controlled opening, no previous expenditure'}} : {}),
}));
h = openPartyBattle({members, seed:1293, scene:{
  zones:[{id:'camp',sourceRef:'field:single-workbench'}],
  adapters:[cast,test,...inventory.adapters({...evidence,timing:()=>({channel:'main',duration:6})})],
  geometry:{sense:()=>({at:'camp'})}}});
inventory.bindSession(h.session);
const m = h.party.actors[2], a=m.actor, io=m.io;
const sel = packet.selections[task.picks[2]];
const initial = m.tome.view();
assert.equal(initial.invocations.unresolvedPositions,0);
assert.equal(initial.book,null);
assert.deepEqual(initial.invocations.known.map(x=>x.name),task.invocations);
assert.deepEqual(sel.tome.invocations.record.choices,task.journal);
assert.deepEqual(initial.invocations.known.map(x=>({
  invocation:x.name+'|XPHB',...(x.cantrip?{cantrip:x.cantrip}:{}), acquiredAt:x.acquiredAt
})),task.journal.levels.flatMap(x=>x.gained.map(y=>({...y,acquiredAt:x.level}))));
assert.deepEqual([...sel.tome.selection.classCantrips].sort(),
   task.journal.cantripHistory.flatMap(x=>x.gained).map(k=>k.split('|')[0]).sort());
const g = m.sourceInventory.find(g=>g.resource==='Guidance' && g.basis==='pact-tome');
assert(g);
const claim = {spell:'Guidance', grantId:g.grantId, route:'cantrip', rank:0};
const canCast = ()=>io.enumerate({actorId:m.id,claim},io.snapshot()).length>0;
assert(!canCast());
h.party.rests.begin(m.id,'short');
h.session.advanceTo(3600);
const e=h.party.rests.apply(h.party.rests.finish(m.id).recovery).event;
assert(e.completed && e.kind==='short-rest' && e.at===3600);
const made=m.tome.conjure(e,task.book);
assert.equal(m.tome.view().book.id,made.bookId);
assert(canCast());
assert.throws(()=>m.tome.conjure(e,task.book));
const own=()=>{
  const at=h.session.nextOwnTurnAt(m.id);
  h.session.scheduleOwnTurn({actorId:m.id, at, sourceRef:h.session.ownTurnEvidence().rules.yourTurn.sourceId});
  h.session.advanceTo(at);
};
own();
const before=io.snapshot().state;
const q=h.session.quotes(m.id,{adapterId:'self-guidance',...claim})[0];
assert(q);
const used=h.session.start(q);
h.session.advanceTo(3606);
assert(h.session.audit().some(x=>x.actionId===used && x.type==='completion'));
const at=clock();
assert.equal(at,3606);
assert.deepEqual(a.slots,before.slots);
assert(!before.con && a.hp>0 && !a.dead);
const state=io.snapshot().state;
assert.equal(state.con, 'Guidance');
const check={skill:task.skill,mod:state.mod[task.skill],advantage:!!state.advantage[task.skill],
  floor:state.checkFloor[task.skill],dc:task.dc};
assert(Number.isSafeInteger(check.mod) && Number.isSafeInteger(check.floor));
// Separate effect window: self, touch, one skill, no intervening damage,
// movement, further casting or loss of concentration. Nothing persists to another task.
const until=at+60;
assert.deepEqual(focus,{target:m.id,skill:task.skill,until});
own();
const checkTicket=h.session.quotes(m.id,{adapterId:'single-check',skill:task.skill})[0];
assert(checkTicket);
const checkId=h.session.start(checkTicket);
h.session.advanceTo(3612);
if(!rolled)throw Error(JSON.stringify(h.session.assessment()));
assert(rolled && h.session.audit().some(x=>x.actionId===checkId && x.type==='completion'));
assert(clock()<until && a.hp===before.hp && !a.dead);
const checkedAt=clock();
assert.equal(io.snapshot().state.con, 'Guidance');
own();
const give=h.session.quotes(m.id,{adapterId:'inventory:give',itemId:made.bookId,to:'rogue'})[0];
assert(give);
h.session.start(give);
h.session.advanceTo(3618);
assert.equal(inventory.inspect(made.bookId).holder,'rogue');
assert(!canCast() && !a.prepared.has('Guidance'));
assert.deepEqual(a.slots,before.slots);
assert.equal(h.session.assessment().scorable,true);
console.log(JSON.stringify({source:sel.sourceId, grant:claim.grantId, check, rest:e.id, made:made.bookId,
  cast:used, at, checkedAt, until, checkId, rolled, slots:a.slots, afterTransfer:canCast()}));
