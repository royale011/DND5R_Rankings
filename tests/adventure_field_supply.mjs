import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';

const [dir,...picks]=process.argv.slice(2), load=n=>import(pathToFileURL(`${dir}/adventure/${n}.mjs`));
const [{openParty},{fieldDesk},{Dice},{AdventureSession},info,{createCastingInventory},{result}]=await Promise.all([
  ...['party_source','field_bridge','native','session_core','information','casting_inventory'].map(load),
  import(pathToFileURL(`${dir}/runtime/standard/tier-adventure-days/field-trial/jobs.mjs`))]);
const ids=['worker','partner','guide','speaker','signer'];
const sourceRef='fixture:field-civil-tests';
const actor=(id,zone)=>({id,kind:'passenger',zone});
const item=(id,holder)=>({id,kind:'item',holder});
const edge=(id,from,to,feet=30)=>({id,from,to,feet,sourceRef});
const gp=(id,quantity,holder='worker')=>({id,holder,kind:'gold',quantity,valueCp:100,sourceRef});
const meat=(quantity,holder='worker')=>({id:'meat',holder,kind:'plain',quantity,uid:'field:meat',quantityUnit:'lb',sourceRef});
const prop=(id,holder)=>({id,kind:'plain',holder,held:true,sourceRef});
const kinds=f=>f.control.view().attempts.map(d=>d.kind);
const cues=f=>f.control.view().observed.cues;
const terminal=r=>r.events.filter(e=>e.type==='completion');

function setup({civil,entities,zones,at,items=[],sense,muted=[],deadline,blockedEdge,seed=42,predicates=[]}){
  let session;
  const dice=new Dice(seed),clock=()=>session?.now??0;
  const state={unseen:new Set(),muted:new Set(muted)};
  const loc=id=>session?.position(id).at??at[id];
  const inv=createCastingInventory({actors:ids.map(id=>({id,hands:2,canSpeak:true,sourceRef})),items,clock,locate:loc,
    canSpeakAt:id=>!state.muted.has(id),withinReach:({actorId,at})=>loc(actorId)===at,accepts:()=>true});
  const party=openParty({members:picks.map((pick,i)=>({id:ids[i],pick,inventory:inv.forActor(ids[i]),lastLongRestFinished:null})),
    clock,dice,createInformationState:info.createInformationState,
    bindInformation:s=>info.createInformationResolver({state:s,adapters:{now:clock}})});
  const members=Object.fromEntries(party.actors.map(m=>[m.id,m]));
  const desk=fieldDesk({party,dice,civil,sense:id=>({people:[],work:[],civil:sense(id,state,loc,clock())}),
    difficulty:()=>assert.fail('willing terms and authorized performance use no social roll')});
  session=new AdventureSession({actors:party.actors.map(m=>({id:m.id,identity:m.identity,io:m.io,zone:loc(m.id)})),
    entities,zones:zones.map(id=>({id,sourceRef})),edges:(civil.edges??[]).filter(e=>e.id!==blockedEdge),sourceSnapshot:party.sourceSnapshot,
    deadline:deadline===undefined?null:{at:deadline,sourceRef},knowledgeView:()=>[],geometry:{sense:()=>({})},predicates,
    adapters:[desk.adapter,...inv.adapters({edition:party.edition,sourceRef,testRefs:['tests/adventure_field_supply.mjs'],
      timing:()=>({channel:'free',duration:3})})]});
  inv.bindSession(session);desk.attach(session);
  const field=(id='worker',job=13,branch=0)=>result(desk.freeze(id),{job,branch});
  function start(f,kind,predicate=()=>true){
    const d=f.control.view().attempts.find(d=>d.kind===kind && predicate(d));
    assert.ok(d,`missing ${kind}: ${JSON.stringify(f.control.view().attempts)}`);
    return f.control.act(d);
  }
  const advance=n=>session.advanceTo(clock()+n);
  const act=(f,kind,n=6,predicate)=>{start(f,kind,predicate);advance(n);};
  return {desk,inv,session,members,field,start,act,advance,state,clock};
}
function umbrage(opts={}){
  const edges=[edge('return','mill','town',60),edge('fly','mill','sky')];
  return setup({...opts,civil:{kind:'umbrage',manticore:'beast',adabra:'adabra',harbin:'harbin',note:'paper',meatLb:3,flight:'fly',edges,before:opts.before},
    at:{worker:'mill',partner:'mill',guide:'town',speaker:'mill',signer:'mill'},zones:['mill','town','sky'],
    entities:[actor('beast','mill'),actor('adabra','mill'),actor('harbin','town'),actor('pretender','town'),item('paper','adabra')],
    predicates:[{id:'receipt',kind:'delivery',entityId:'paper',zone:'town',recipient:'harbin',sourceRef}],
    sense:(id,s)=>({contacts:['beast','adabra','harbin','pretender'].filter(x=>!s.unseen.has(x)).map(id=>({id,talk:true,touch:true,
      hiddenPlan:'not a public cue'})),exits:['return']})});
}

const g=umbrage({items:[gp('first',12),gp('second',20)]});
const {actor:worker,io}=g.members.worker;
worker.hp-=2;worker.temp=1;worker.used.add('earlier-duty');worker.react=false;
const snap=io.snapshot();
const f=g.field();
assert.deepEqual(cues(f),[]);
assert(!JSON.stringify(f.control.view()).includes('hiddenPlan'));
assert(kinds(f).includes('open-tribute'));
assert.throws(()=>f.control.act({kind:'pay-tribute',medium:'gp'}),/visible/);
assert.throws(()=>f.control.act({kind:'ask-for-signature'}),/visible/);
assert.equal(g.inv.inspect('first').quantity,12);
assert(f.control.step());
assert.throws(()=>f.finish(),/progress/);
assert.deepEqual(kinds(f),[]);
g.advance(6);
assert.deepEqual(cues(f),[{kind:'willing-terms',target:'beast',gp:25,meatLb:3}]);
assert.equal(g.session.position('beast').at,'mill');
const other=g.field('partner');
assert.deepEqual(cues(other),[]);
assert(!kinds(other).includes('pay-tribute'));
assert.equal(other.finish().outcome.status,'missing-premise');
assert(f.control.step());
g.advance(5);
assert.equal(g.inv.inspect('second').quantity,20);
assert.equal(g.session.position('beast').at,'mill');
g.advance(1);
assert.equal(g.inv.inspect('first').alive,false);
assert.equal(g.inv.inspect('second').quantity,7);
assert.equal(g.session.position('beast').at,'sky');
assert.equal(g.session.position('paper').holder,'adabra');
assert(f.control.step());g.advance(6);
assert.equal(g.session.position('paper').holder,'worker');
assert(!kinds(f).includes('deliver-note')); // worker and recipient are in different zones
const signedOnly=f.finish();
assert.equal(signedOnly.outcome.status,'incomplete');
assert.deepEqual(signedOnly.effects.map(e=>[e.kind,e.at]),[['terms-accepted',6],['departed',12],['signed',18]]);
assert.deepEqual(signedOnly.payments.map(p=>[p.itemId,p.before,p.after,p.at]),[['first',12,0,12],['second',20,7,12]]);
assert.equal(terminal(signedOnly).length,3);
assert.deepEqual(terminal(signedOnly)[2].effects,[{kind:'custody',entityId:'paper',fromHolder:'adabra',toHolder:'worker',at:'mill'}]);
assert.equal(g.members.worker.actor,worker);assert.equal(g.members.worker.io,io);
const onwards=g.field();
assert.throws(()=>onwards.control.act({kind:'deliver-note',recipient:'pretender'}),/visible/);
g.act(onwards,'field-walk',Math.ceil(360/worker.p.speed));
assert.equal(g.session.position('paper').at,'town');
g.state.unseen.add('harbin');
assert(!kinds(onwards).includes('deliver-note')); // a substitute at the right location cannot receive it
g.state.unseen.delete('harbin');
g.start(onwards,'deliver-note');g.state.unseen.add('harbin');g.advance(6);
assert.equal(g.session.position('paper').holder,'worker');
assert(!g.session.audit().some(e=>e.delivered.includes('paper')));
g.state.unseen.delete('harbin');
assert(onwards.control.step());g.advance(6);
const r=onwards.finish();
assert.equal(r.outcome.status,'delivered');
assert.equal(r.outcome.signed.signer,'adabra');assert.equal(r.outcome.received.recipient,'harbin');
assert.equal(g.session.position('paper').holder,'harbin');
assert.equal(terminal(r).at(-1).actorId,'worker');
assert.deepEqual(terminal(r).at(-1).delivered,['paper']);
assert.deepEqual(terminal(r).at(-1).predicates,['receipt']);
assert.equal(r.payments.length,0);
assert.equal(r.rankEligible,false);assert.equal(r.score,null);
assert.equal(g.field().finish().effects.length,0);
for(const key of ['hp','temp','slots','used','reaction','prepared'])assert.deepEqual(io.snapshot().state[key],snap.state[key]);
assert.equal(g.session.assessment().scorable,true);

// Fresh worlds: alternate tender, unpaid acceptance, missing legitimacy, and no replay before a completed opening.
const m=umbrage({items:[meat(3),gp('purse',30)]});
const fm=m.field(); m.act(fm,'open-tribute');m.act(fm,'pay-tribute',6,d=>d.medium==='meat');
assert.equal(m.inv.inspect('meat').alive,false);assert.equal(m.inv.inspect('purse').quantity,30);
assert.equal(fm.finish().payments[0].unit,'lb');
const poor=umbrage({items:[meat(2),gp('purse',24),gp('friend',100,'partner'),{...prop('fake','worker'),uid:'GP',quantity:25,quantityUnit:'gp'}]});
const fp=poor.field();poor.act(fp,'open-tribute');
assert(!kinds(fp).includes('pay-tribute'));assert.equal(fp.finish().outcome.status,'payment-unavailable');
assert.equal(poor.inv.inspect('friend').quantity,100);assert.equal(poor.inv.inspect('fake').quantity,25);
const blind=umbrage({items:[gp('purse',100)]});const fb=blind.field();blind.start(fb,'open-tribute');
blind.state.unseen.add('beast');blind.advance(6);
assert(!kinds(fb).includes('open-tribute'));assert.deepEqual(cues(fb),[]);
assert.deepEqual(fb.finish().payments,[]);
assert.equal(blind.field().finish().outcome.status,'missing-premise');
const lost=umbrage({items:[gp('purse',25)]});const fl=lost.field();lost.act(fl,'open-tribute');lost.start(fl,'pay-tribute');
const [drop]=lost.session.quotes('worker',{adapterId:'inventory:drop',itemId:'purse'});lost.session.start(drop);lost.advance(6);
const losing=fl.finish();assert.equal(losing.outcome.status,'payment-unavailable');assert.deepEqual(losing.payments,[]);
assert.equal(lost.inv.inspect('purse').holder,null);assert.equal(lost.inv.inspect('purse').quantity,25);
assert.equal(lost.session.position('beast').at,'mill');assert.equal(lost.session.assessment().scorable,true);
const noFlight=umbrage({items:[gp('purse',25)],blockedEdge:'fly'});const nf=noFlight.field();
noFlight.act(nf,'open-tribute');noFlight.act(nf,'pay-tribute');
assert.equal(nf.finish().outcome.status,'missing-premise');assert.equal(noFlight.inv.inspect('purse').quantity,25);
const late=umbrage({items:[gp('purse',25)],deadline:12});const ft=late.field();late.act(ft,'open-tribute');late.act(ft,'pay-tribute');
const timeout=ft.finish();assert.equal(timeout.outcome.status,'incomplete');assert.equal(timeout.events.at(-1).type,'interruption');
assert.equal(late.inv.inspect('purse').quantity,25);
const latePaper=umbrage({items:[meat(3)],before:18+Math.ceil(360/worker.p.speed)+6});const lp=latePaper.field();
for(const kind of ['open-tribute','pay-tribute','ask-for-signature'])latePaper.act(lp,kind);
latePaper.act(lp,'field-walk',Math.ceil(360/worker.p.speed));latePaper.act(lp,'deliver-note');
assert.equal(lp.finish().outcome.status,'incomplete');assert.equal(latePaper.session.position('paper').holder,'worker');
console.log('Umbrage: willing terms, real split GP/meat, signed original, travel, authorized receipt, lost stock/contact and deadlines');

function minchar(words,{muted=[],hands=false,seed}={}){
  const edges=[edge('enter','hall','chamber'),edge('back','chamber','hall')];
  return setup({muted,seed,civil:{kind:'minchar',edges,minchar:'minchar',chamber:'chamber',clues:[{id:'report',zone:'hall',words}]},
    at:{speaker:'hall',signer:'hall',worker:'chamber',partner:'hall',guide:'hall'},entities:[actor('minchar','chamber')],
    zones:['hall','chamber'],items:hands?[prop('one','signer'),prop('two','signer')]:[],
    sense:(id,state)=>({clues:state.unseen.has('report')?[]:['report'],exits:['enter','back'],sign:true})});
}
const correct=minchar('Know my hunger',{seed:1}), wrong=minchar('Open the way',{seed:999});
assert.deepEqual(correct.desk.preparation('speaker'),wrong.desk.preparation('speaker'));
const fc=correct.field('speaker',13,1), fw=wrong.field('speaker',13,1);
assert.deepEqual(fc.control.view(),fw.control.view());
assert(!JSON.stringify(fc.control.view()).includes('Know my hunger'));
assert.throws(()=>fc.control.act({kind:'perform-passphrase',ref:'report',method:'speak'}),/visible/);
for(const [x,duty,words] of [[correct,fc,'Know my hunger'],[wrong,fw,'Open the way']]){
  assert(duty.control.step());x.advance(6);
  assert.deepEqual(cues(duty),[{kind:'recalled-words',ref:'report',words}]);
  assert(!kinds(duty).includes('perform-passphrase')); // words outside C4 do not operate the restraint
  x.act(duty,'field-walk',Math.ceil(180/x.members.speaker.actor.p.speed));
}
assert.deepEqual(fc.control.view().attempts,fw.control.view().attempts); // resolver, not the menu, checks the phrase
const forgery=correct.field('signer',13,1);
assert(!JSON.stringify(forgery.control.view()).includes('Know my hunger'));
assert.equal(forgery.finish().outcome.status,'missing-premise');
correct.act(fc,'perform-passphrase',6,d=>d.method==='speak');wrong.act(fw,'perform-passphrase',6,d=>d.method==='speak');
const yes=fc.finish(), no=fw.finish();
assert.equal(yes.outcome.status,'performed');assert.equal(yes.outcome.bound,false);assert.equal(yes.outcome.released.target,'minchar');
assert.equal(yes.outcome.released.actorId,'speaker');assert.equal(yes.payments.length,0);
assert.equal(no.outcome.status,'incomplete');assert.equal(no.outcome.bound,undefined);assert.equal(no.events.at(-1).type,'failure');
assert.equal(wrong.session.assessment().scorable,true);
assert(!kinds(correct.field('speaker',13,1)).includes('perform-passphrase'));
const sign=minchar('Know my hunger',{muted:['signer']}), fs=sign.field('signer',13,1);
sign.act(fs,'study');sign.act(fs,'field-walk',Math.ceil(180/sign.members.signer.actor.p.speed));
assert.deepEqual(fs.control.view().attempts.filter(d=>d.kind==='perform-passphrase').map(d=>d.method),['sign']);
sign.act(fs,'perform-passphrase');assert.equal(fs.finish().outcome.released.method,'sign');
const noHands=minchar('Know my hunger',{muted:['signer'],hands:true}), fh=noHands.field('signer',13,1);
noHands.act(fh,'study');noHands.act(fh,'field-walk',Math.ceil(180/noHands.members.signer.actor.p.speed));
assert(!kinds(fh).includes('perform-passphrase'));assert.equal(fh.finish().outcome.status,'incomplete');
const interrupted=minchar('Know my hunger'), fi=interrupted.field('speaker',13,1);
interrupted.act(fi,'study');interrupted.act(fi,'field-walk',Math.ceil(180/interrupted.members.speaker.actor.p.speed));
interrupted.start(fi,'perform-passphrase',d=>d.method==='speak');
interrupted.members.speaker.actor.hp=0;interrupted.advance(6);
assert.equal(fi.finish().events.at(-1).type,'interruption');
assert(!interrupted.field('speaker',13,1).finish().outcome.released);
console.log('Minchar: actor-specific clue, wrong/no clue, wrong room, voice and hands, signing, interruption and actual release');

const gate=edge('approach','camp','gate');
const s=setup({civil:{kind:'sentinel',sentinel:'golem',destination:'gate',edges:[gate],clues:[{id:'translation',zone:'camp',words:'Hamukai'}]},
  zones:['camp','gate'],entities:[actor('golem','camp')],at:Object.fromEntries(ids.map(id=>[id,'camp'])),
  sense:()=>({contacts:[{id:'golem',talk:true,follow:true}],clues:['translation'],exits:['approach']})});
const sg=s.field('guide',13,1);s.act(sg,'study');s.act(sg,'say-name');
assert.equal(sg.finish().outcome.status,'incomplete');assert.equal(s.session.position('golem').at,'camp');
s.state.muted.add('guide'); // already bonded; following does not require talking again
const sg2=s.field('guide',13,1);assert(sg2.control.step());
s.advance(6+Math.ceil(180/Math.min(30,s.members.guide.actor.p.speed)));const guided=sg2.finish();
assert.equal(guided.outcome.status,'performed');assert.equal(s.session.position('golem').at,'gate');
assert.equal(s.session.position('guide').at,'gate');assert.equal(guided.outcome.bond.actorId,'guide');
assert.deepEqual(terminal(guided)[0].effects[0].ids,['guide','golem']);

function rubble(before){
  return setup({civil:{kind:'rubble',pile:'workface',heap:'dump',rehandle:'dump-run',workSeconds:9,chunks:['small','large'],before,
    edges:[edge('dump-run','workface','dump',5)]},zones:['workface','dump'],at:Object.fromEntries(ids.map(id=>[id,'workface'])),
    entities:['small','large'].map(id=>({id,kind:'item',zone:'workface'})),sense:()=>({work:['small','large']})});
}
const partial=rubble(18), fr=partial.field('worker',15,1);
partial.act(fr,'clear-stone',9);partial.act(fr,'clear-stone',9);const pr=fr.finish();
assert.deepEqual(pr.outcome,{status:'incomplete',cleared:['small'],remaining:['large']});
assert.equal(partial.session.position('large').at,'workface');assert.equal(pr.events.at(-1).type,'failure');
const enough=rubble(28), fe=enough.field('worker',15,1), colleague=enough.field('partner',15,1);
assert(fe.control.step());assert(colleague.control.step());enough.advance(9);
const duplicate=colleague.finish();assert.equal(duplicate.events.at(-1).type,'failure');assert.deepEqual(duplicate.effects,[]);
assert(fe.control.step());enough.advance(9);
const rr=fe.finish();assert.equal(rr.outcome.status,'cleared');assert.deepEqual(rr.payments,[]);assert.equal(rr.score,null);
assert(rr.effects.every(e=>e.kind==='stone-cleared'));assert.deepEqual(rr.outcome.cleared,['small','large']);
assert.equal(enough.session.position('large').at,'dump');assert.deepEqual(kinds(enough.field('worker',15,1)),[]);
console.log('Sentinel: recognized name, bond, actual guided movement; rubble: ordinary work, real relocation, duplicate and exact deadline');
