import test from 'node:test';
import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
import {join} from 'node:path';

const {AdventureSession,Dice,openParty,createInformationState,createInformationResolver,bindRelocation,relocationEdition}=
  await import(pathToFileURL(join(process.env.RELOCATION_EDITION,'relocation.mjs')));
const W='Wizard:17:0:0:0:0',C='Cleric:17:0:0:0:0',N='Wizard:17:1:0:0:0',G='Cleric:20:0:0:0:0',L='Cleric:1:0:0:0:0';
const DD='Dimension Door',WR='Word of Recall',TP='Teleport',ref='public-relocation-regression#harbor';
const place={mode:'place',id:'harbor'},forward={mode:'offset',feet:[500,0,0]},back={mode:'offset',feet:[-500,0,0]};
const topology={market:0,chapel:5,gap:6,landing:500,'landing-side':505,station:510,similar:2000};
const position=(id,kind,zone,holder)=>({id,kind,...(holder?{holder}:{zone})});
const stationEdge={id:'escort',from:'landing-side',to:'station',sourceRef:ref};
const learnDurations={description:6,'glimpse-a':6,'glimpse-b':6,survey:600,inscription:6,relic:6};
const state=(s,id)=>s.member(id).io.snapshot().state;
const drop=(slots,...ranks)=>slots.map((n,i)=>n-ranks.filter(r=>r===i+1).length);
const roll=(dice,n,faces)=>Array.from({length:n},()=>dice.die(faces));
const sum=xs=>xs.reduce((a,b)=>a+b,0);

// Ordinary observed harbor. The real binding runs with the Session and native
// party. The scene provides geometry and catches platform/consent countercases.
function scene(cfg={}){
  let session;
  const clock=()=>session?.now??0;
  const members=[{id:'mage',pick:cfg.magePick??W,zone:'market'},
    {id:'priest',pick:cfg.clericPick??C,zone:cfg.priestZone??'chapel',
      ...(cfg.clericPick===G?{interventionHistory:{remainingLongRests:0,evidence:ref+'#prelude'}}:{})}];
  const crew=Array.from({length:9},(_,i)=>'crew'+i);
  const entities=[position('book','item','market',cfg.noPhysicalBook?null:'mage'),position('bag','item',null,'priest'),
    position('cargo','item','chapel',cfg.objectHolder),position('evacuee','passenger',cfg.evacueeAt??'chapel',cfg.carried?'mage':null),
    position('harbormaster','passenger','station'),...crew.map(id=>position(id,'passenger','chapel'))];
  const zones=[...Object.keys(topology),'off',...crew.map((_,i)=>'space-'+i)].map(id=>({id,sourceRef:ref}));
  const receipts=new Map();
  const inventory=id=>({read(){
    const held=entities.filter(e=>e.kind==='item'&&(session?session.position(e.id).holder:e.holder)===id).map(e=>e.id);
    const canSpeak=!cfg.silent;
    return {held,canSpeak,revision:JSON.stringify([held,canSpeak])};
  },readableBook(){return this.read().held.includes('book');},allows(_spell,c){return (!c.verbal||this.read().canSpeak)&&!c.somatic&&!c.materials.length;}});
  const recoveryDice=new Dice(924);
  const party=openParty({members:members.map(m=>({...m,inventory:inventory(m.id),lastLongRestFinished:null})),clock,dice:recoveryDice,
    createInformationState,bindInformation:s=>createInformationResolver({state:s,adapters:{now:clock}})});
  const member=id=>party.actors.find(a=>a.id===id);
  const binding=bindRelocation({party,dice:new Dice(cfg.seed??924)});
  const at=(ctx,id=ctx.actorId)=>ctx.positions.find(p=>p.id===id).at;
  const geometry={
    sense(o){return {at:at(o),relocation:{
      targets:[...members.map(m=>({id:m.id,kind:'actor'})),...entities.map(({id,kind})=>({id,kind}))],
      door:[at(o)==='landing'?back:forward],teleport:cfg.publicSight?['harbor']:[],canDesignate:at(o)==='chapel',
      inquiries:at(o)==='market'?Object.entries(learnDurations).map(([id,duration])=>({id,duration})):[],
    }};},
    relocationTarget(ctx,id){
      if(cfg.noTargetGeometry===id)return undefined;
      const feet=cfg.distances?.[id]??Math.abs(topology[at(ctx,id)]-topology[at(ctx)]);
      return {feet,clearPath:cfg.cover!==id,visible:cfg.unseen!==id,willing:cfg.unwilling!==id,
        size:id==='cargo'?cfg.objectSize??'Large':'Large'};
    },
    relocationForce(_ctx,id){
      if(cfg.forceUnknown===id||!member(id))return undefined;
      return {sourceRef:ref+'#force-admission',modifiers:cfg.forceResistant===id?['resistance']:[]};
    },
    relocationDestination(ctx,target){
      if(target.mode==='offset'){
        const feet=Math.hypot(...target.feet),coordinate=topology[at(ctx)]+target.feet[0];
        const anchor=Object.keys(topology).find(id=>topology[id]===coordinate)??'unmapped-vector';
        return {status:'place',anchor,feet,samePlane:true};
      }
      if(target.id!=='harbor')return undefined;
      if(cfg.destination==='false')return {status:'false'};
      if(cfg.destination==='unmapped')return undefined;
      const samePlane=cfg.destination!=='far-plane';
      return {status:'place',anchor:'landing',samePlane,...(samePlane?{feet:Math.abs(topology.landing-topology[at(ctx)])}:{}),
        visible:cfg.publicSight??false,sigil:cfg.noCircle?null:'acquired harbor sigil'};
    },
    recallSite(ctx){
      const deity=cfg.wrongDeity?'Tempus':'Tymora';
      return {valid:at(ctx)==='chapel'&&ctx.actorId==='priest'&&deity==='Tymora',sourceRef:ref+'#scene-sanctuaries'};
    },
    learnRelocation(ctx){
      if(at(ctx)!=='market')return null;
      const witness=ctx.attempt.target,common={destination:'harbor',witness,sourceRef:ref+'#'+witness};
      if(witness==='description')return {...common,kind:'described'};
      if(witness.startsWith('glimpse'))return {...common,kind:'viewed'};
      if(witness==='survey')return {...common,kind:'studied'};
      if(witness==='inscription')return {...common,kind:'sigil',sigil:'acquired harbor sigil'};
      if(witness==='relic'){
        // This fixture uses UTC calendar dates with scene second 0 at the Unix
        // epoch. The short expiry case was taken six real months earlier,
        // rather than pretending that six months lasts nine seconds.
        const until=cfg.relicUntil??181*86400,taken=new Date(until*1000);
        taken.setUTCMonth(taken.getUTCMonth()-6);
        return {...common,kind:'linked',objectId:'cargo',takenAt:taken.getTime()/1000,until};
      }
      return null;
    },
    relocationLanding(ctx,r){
      if(cfg.noLanding)return undefined;
      if(r.spell===DD){
        if(r.anchor==='landing'&&(cfg.blocked||cfg.blockCompanion&&r.ids.length>1))return {status:'blocked'};
        if(!Object.hasOwn(topology,r.anchor))return undefined;
        const companion=r.anchor==='landing'?'landing-side':r.anchor==='market'?'chapel':null;
        if(r.ids.length>1&&!companion)return undefined;
        return {status:'arrival',places:r.ids.map(id=>id===ctx.actorId?{id,at:r.anchor}:{id,at:companion,feetFromAnchor:5})};
      }
      if(r.spell===WR){
        assert.equal(r.anchor,'chapel');
        // A caretaker occupies the designation spot at recall time.
        return {status:'arrival',places:r.ids.map((id,i)=>({id,at:i===0?'market':'space-'+(i-1)}))};
      }
      let point=r.anchor;
      if(r.outcome==='Off Target'){
        if(!cfg.offTarget||cfg.offTarget.miles!==r.miles||cfg.offTarget.direction!==r.direction)return undefined;
        point='off';
      }else if(r.outcome==='Similar Area'){
        if(!cfg.similar)return undefined;
        point='similar';
      }
      return {status:'arrival',places:r.ids.map((id,i)=>({id,at:i===0?point:i===1&&point==='landing'?'landing-side':'space-'+(i-1)}))};
    },
  };
  const method=(id,methods)=>({id,edition:relocationEdition.edition,sourceRef:ref,testRefs:['tests/adventure_relocation.mjs'],
    propose:()=>[],begin:()=>({ok:true}),...methods});
  const rest=method('long-rest',{propose:()=>[{}],precheck:()=>({channel:'exclusive',duration:28800,rest:'long',payment:null}),
    begin:()=>({ok:true,apply:true}),apply:ctx=>party.rests.begin(ctx.actorId,'long'),resolve:()=>({ok:true})});
  const turn=method('new-turn',{world:()=>({ok:true,apply:true}),apply:ctx=>member(ctx.attempt.member).actor.round()});
  const escort=method('receive-evacuee',{propose:o=>o.visible.at==='landing'? [{target:'evacuee'}]:[],
    precheck:(o,d)=>{assert.equal(o.visible.at,'landing');assert.equal(d.target,'evacuee');return {channel:'movement',duration:6,payment:null};},
    resolve(ctx){
      if(at(ctx,'evacuee')!=='landing-side'||at(ctx,'harbormaster')!=='station')return {ok:false,reason:'no reception'};
      return {ok:true,effects:[{kind:'transfer',mode:'movement',edgeId:stationEdge.id,from:stationEdge.from,to:stationEdge.to,
        ids:['evacuee'],loads:[{id:'evacuee',units:1}],capacity:1}]};
    }});
  const offer=method('put-down',{precheck:()=>({channel:'free',duration:0,payment:null}),resolve(ctx){
    assert.equal(ctx.positions.find(p=>p.id==='cargo').holder,ctx.actorId);
    return {ok:true,effects:[{kind:'custody',entityId:'cargo',fromHolder:ctx.actorId,toHolder:null,at:at(ctx)}]};
  }});
  session=new AdventureSession({sourceSnapshot:party.sourceSnapshot,zones,edges:[stationEdge],entities,geometry,briefing:{place:'Market and harbor'},
    knowledgeView:binding.knowledgeView,adapters:[...binding.adapters,rest,turn,escort,offer],
    verification:{sourceRef:ref},predicates:[{id:'received',kind:'delivery',sourceRef:ref,entityId:'evacuee',zone:'station'}],
    objectives:[{id:'evacuation',kind:'all',sourceRef:ref,predicates:['received']}],
    actors:members.map(m=>({id:m.id,zone:m.zone,identity:member(m.id).identity,io:{...member(m.id).io,finishRest(req){
      assert.equal(req.expectedVersion,member(m.id).io.snapshot().version);
      const applied=party.rests.apply(party.rests.finish(m.id).recovery);
      assert.equal(applied.status,'applied');receipts.set(req.actionId,applied.event);
      return {ok:true,recovery:applied.event.recoveryEvidence,completionEvent:applied.event};
    }}}))});
  const attempts=(id,spell)=>session.view(id).attempts.filter(p=>p.spell===spell);
  function declare(id,spell,choice={}){
    const {target=spell===DD?forward:spell===TP?place:{mode:'recall'},route='slot',rank={[DD]:4,[TP]:7,[WR]:6}[spell],
      companions=[],objectId}=choice;
    const p=attempts(id,spell).find(a=>a.route===route&&a.rank===rank);
    assert.ok(p,`${id} has no path ${spell}/${route}/${rank}`);
    return {adapterId:p.adapterId,grantId:p.grantId,spell,route,rank,target,...(objectId?{objectId}:{companions})};
  }
  function start(id,d){
    const qs=session.quotes(id,d);assert.equal(qs.length,1);
    const [q]=qs,aid=session.start(q),due=session.now+q.duration;
    return {aid,q,due};
  }
  function finish(run){
    session.advanceTo(run.due);
    return session.audit().filter(e=>e.actionId===run.aid).at(-1);
  }
  function turnOf(id){session.schedule({at:session.now+6,adapterId:turn.id,sourceRef:ref,member:id});session.advanceTo(session.now+6);}
  function cast(id,spell,choice){const e=finish(start(id,declare(id,spell,choice)));turnOf(id);return e;}
  function prepare(id,add,dropName='Bless'){
    const e=finish(start(id,{adapterId:rest.id}));assert.equal(e.type,'completion');
    const receipt=receipts.get(e.actionId);assert.equal(receipt.recoveryEvidence.method,'Actor.rest');
    assert.equal(session.preparationToken(e.actionId).id,receipt.id);
    const a=member(id);a.prepare(receipt,[...a.access().ordinaryPrepared.filter(n=>n!==dropName),...add]);return receipt;
  }
  return {session,party,member,attempts,declare,start,finish,turnOf,cast,prepare,
    learn:(id='description')=>finish(start('mage',{adapterId:'relocation:learn',target:id})),
    assessment:()=>binding.assessment(session),at:id=>session.position(id).at};
}
const outcome=e=>e.information.at(-1);
const payable=(s,id,spell)=>new Set(s.attempts(id,spell).map(a=>`${a.route}:${a.rank}`));
function seedFor(pred){for(let i=1;i<10000;i++)if(pred(new Dice(i)))return i;assert.fail('no native Dice seed');}

test('Door: exact spot at 500 feet, native costs, equipment, separate intake, no third-use cap',()=>{
  const s=scene({noPhysicalBook:true}),a=s.member('mage').actor,b=s.member('priest').actor;
  assert.ok(s.member('mage').sourceInventory.some(r=>r.resource===DD&&r.basis==='spellbook'));
  const before=state(s,'mage'),other=state(s,'priest');
  const first=s.cast('mage',DD,{companions:['priest']});
  assert.equal(outcome(first).outcome,'arrived');assert.deepEqual(first.delivered,[]);
  assert.equal(s.at('mage'),'landing');assert.equal(s.at('priest'),'landing-side');
  assert.equal(s.at('bag'),'landing-side');assert.equal(s.session.position('bag').holder,'priest');
  assert.equal(s.at('book'),'market');assert.deepEqual(state(s,'mage').slots,drop(before.slots,4));
  assert.deepEqual(state(s,'priest').slots,other.slots);assert.equal(state(s,'mage').hp,before.hp);
  for(const [i,rank] of [4,4,5,5].entries()){
    assert.equal(outcome(s.cast('mage',DD,{rank,target:i%2===0?back:forward,companions:['priest']})).outcome,'arrived');
  }
  assert.equal(s.member('mage').actor,a);assert.equal(s.member('priest').actor,b);
  assert.equal(state(s,'mage').spent,before.spent+5);
  assert.deepEqual(state(s,'mage').slots,drop(before.slots,4,4,4,5,5));
  assert.ok(!payable(s,'mage',DD).has('slot:4'));assert.ok(!payable(s,'mage',DD).has('slot:5'));
  const e=s.cast('mage',DD,{rank:6,target:{mode:'offset',feet:[-501,0,0]}});
  assert.equal(e.type,'failure');assert.equal(e.modelError,false);assert.equal(e.reason,'destination out of range');
  assert.deepEqual(state(s,'mage').slots,drop(before.slots,4,4,4,5,5,6));
  assert.equal(s.at('mage'),'landing');assert.equal(s.assessment().rankEligible,false);

  const receipt=scene();
  const transit=receipt.cast('mage',DD,{companions:['evacuee']});
  assert.equal(receipt.at('evacuee'),'landing-side');assert.deepEqual(transit.delivered,[]);
  assert.equal(receipt.session.outcome()[0].value,false);
  const received=receipt.finish(receipt.start('mage',{adapterId:'receive-evacuee',target:'evacuee'}));
  assert.deepEqual(received.delivered,['evacuee']);assert.equal(receipt.at('evacuee'),'station');
});

test('Door: blocked vs missing map, same public choices and price, 4d6 to caster AND companion',()=>{
  const open=scene(),blocked=scene({blockCompanion:true}),missing=scene({noLanding:true});
  for(const s of [blocked,missing])assert.deepEqual(s.session.view('mage'),open.session.view('mage'));
  const d=open.declare('mage',DD,{companions:['priest']});
  const qs=[open,blocked,missing].map(s=>s.session.quotes('mage',d)[0]);
  for(const q of qs.slice(1))assert.deepEqual(q,qs[0]);
  const before=state(blocked,'mage'),partner=state(blocked,'priest');
  const e=blocked.finish(blocked.start('mage',d)),rolls=outcome(e).rolls;
  assert.equal(outcome(e).outcome,'blocked arrival');assert.deepEqual(rolls[0].damage,roll(new Dice(924),4,6));
  assert.equal(state(blocked,'mage').hp,before.hp-rolls[0].force);assert.equal(state(blocked,'priest').hp,partner.hp-rolls[0].force);
  assert.equal(blocked.at('mage'),'market');assert.equal(blocked.at('priest'),'chapel');
  assert.deepEqual(state(blocked,'mage').slots,drop(before.slots,4));assert.deepEqual(blocked.assessment().gaps,[]);
  const gap=missing.finish(missing.start('mage',d));assert.equal(outcome(gap).outcome,'coverage gap');
  assert.equal(missing.at('mage'),'market');assert.equal(missing.assessment().gaps.length,1);
  assert.deepEqual(state(missing,'mage').slots,drop(before.slots,4));
  const unwilling=scene({unwilling:'priest'});
  assert.deepEqual(unwilling.session.view('mage'),open.session.view('mage'));
  const r=unwilling.finish(unwilling.start('mage',d));
  assert.equal(r.information[0].reason,'unwilling companion');assert.equal(unwilling.at('priest'),'chapel');assert.equal(unwilling.at('mage'),'landing');
  const carried=scene({carried:true});carried.cast('mage',DD);
  assert.equal(carried.at('evacuee'),'market');assert.equal(carried.session.position('evacuee').holder,null);
  const far=scene({priestZone:'gap'});
  assert.equal(far.cast('mage',DD,{companions:['priest']}).information[0].reason,'out of range');
  assert.throws(()=>open.session.quotes('mage',{...d,companions:['priest','evacuee']}),/companion count/);
});

test('Force admission and cross-plane Door metrics are explicit gaps, not unsafe-cast refusals',()=>{
  const control=scene({blocked:true}),d=control.declare('mage',DD,{companions:['priest']});
  for(const option of ['forceUnknown','forceResistant']){
    const s=scene({blocked:true,[option]:'priest'}),before=state(s,'mage'),other=state(s,'priest');
    assert.deepEqual(s.session.view('mage'),control.session.view('mage'));
    assert.deepEqual(s.session.quotes('mage',d),control.session.quotes('mage',d));
    const e=s.finish(s.start('mage',d)),r=outcome(e);
    assert.equal(r.outcome,'coverage gap');assert.match(r.reason,/Force damage authority: priest/);
    assert.equal(state(s,'mage').hp,before.hp-r.rolls[0].force);assert.equal(state(s,'priest').hp,other.hp);
    assert.deepEqual(state(s,'mage').slots,drop(before.slots,4));assert.equal(s.at('priest'),'chapel');
    assert.equal(s.assessment().gaps.length,1);
  }
  const far=scene({destination:'far-plane'}),near=scene();far.learn();near.learn();
  const aim=near.declare('mage',DD,{target:place});
  assert.deepEqual(far.session.view('mage'),near.session.view('mage'));
  assert.deepEqual(far.session.quotes('mage',aim),near.session.quotes('mage',aim));
  const before=state(far,'mage');
  const result=outcome(far.finish(far.start('mage',aim)));
  assert.equal(result.outcome,'coverage gap');assert.match(result.reason,/cross-plane feet metric/);
  assert.equal(far.at('mage'),'market');assert.equal(far.assessment().gaps.length,1);
  assert.deepEqual(state(far,'mage').slots,drop(before.slots,4));
});

test('Native stable companion: temporary HP is not absence of damage at 0 HP',()=>{
  const success=seedFor(d=>{const n=d.die(20);return n>=10&&n<20;}),fail=seedFor(d=>{const n=d.die(20);return n>1&&n<10;});
  const maximum=state(scene({clericPick:L}),'priest').maxHp;
  for(const {amount,temp,dead} of [
    {amount:maximum-1,temp:maximum,dead:false},
    {amount:maximum-1,temp:maximum-2,dead:false},
    {amount:maximum,temp:maximum+1,dead:true},
    {amount:maximum,temp:0,dead:true},
  ]){
    const seed=seedFor(d=>sum(roll(d,4,6))===amount),s=scene({clericPick:L,blocked:true,seed}),a=s.member('priest').actor;
    // Actual native injury and three successful saves, not a hand-written
    // stable flag. Prior consent is this authored scene's adjudication.
    a.hit(a.hp,new Dice(924));assert.equal(a.hp,0);assert.equal(a.dead,false);
    a.deathSave(new Dice(fail));for(let i=0;i<3;i++)a.deathSave(new Dice(success));
    assert.equal(a.stable,true);assert.equal(a.successes,3);assert.equal(a.failures,1);
    a.temp=temp; // Already-held temporary HP; this is not healing.
    const e=s.cast('mage',DD,{companions:['priest']});
    assert.equal(outcome(e).outcome,'blocked arrival');assert.equal(outcome(e).rolls[0].force,amount);
    assert.equal(a.hp,0);assert.equal(a.temp,Math.max(0,temp-amount));
    assert.equal(a.stable,false);assert.equal(a.successes,0);assert.equal(a.failures,1);assert.equal(a.dead,dead);
    if(!dead){a.deathSave(new Dice(success));assert.equal(a.successes,1);assert.equal(a.stable,false);}
  }
});

test('Recall: RestAuthority preparation, prior paid designation, correct scene site, nearest spaces',()=>{
  const s=scene({evacueeAt:'landing'}),wrong=scene({wrongDeity:true,evacueeAt:'landing'}),priest=s.member('priest').actor;
  assert.equal(payable(s,'priest',WR).size,0);assert.equal(payable(s,'priest',DD).size,0);
  assert.throws(()=>s.member('priest').prepare({},[WR]),/completed rest/);
  assert.ok(s.member('priest').sourceInventory.some(r=>r.resource===WR&&r.basis==='class-list'&&!r.families.includes('intervention')));
  for(const x of [s,wrong])x.prepare('priest',[WR]);
  assert.equal(s.member('priest').actor,priest);assert.ok(state(s,'priest').prepared.includes(WR));
  const before=state(s,'priest');
  assert.equal(s.cast('priest',WR).reason,'no previously designated sanctuary');
  assert.equal(wrong.cast('priest',WR).reason,'no previously designated sanctuary');
  assert.deepEqual(s.session.view('priest'),wrong.session.view('priest'));
  const choice={target:{mode:'designate'},rank:7};
  const d=s.declare('priest',WR,choice);assert.deepEqual(s.session.quotes('priest',d),wrong.session.quotes('priest',d));
  assert.equal(wrong.cast('priest',WR,choice).reason,'invalid sanctuary site');
  assert.equal(wrong.cast('priest',WR,{rank:8}).reason,'no previously designated sanctuary');
  assert.deepEqual(state(wrong,'priest').slots,drop(before.slots,6,7,8));
  assert.equal(outcome(s.cast('priest',WR,choice)).outcome,'sanctuary designated');
  assert.equal(s.at('priest'),'chapel');s.cast('mage',DD,{companions:['priest']});assert.equal(s.at('priest'),'landing-side');
  const r=s.cast('priest',WR,{rank:8,companions:['evacuee','mage']});
  assert.equal(outcome(r).outcome,'arrived');assert.equal(s.at('priest'),'market');assert.equal(s.at('bag'),'market');
  assert.equal(s.at('evacuee'),'space-0');assert.equal(s.at('mage'),'space-1');assert.deepEqual(r.delivered,[]);
  assert.deepEqual(state(s,'priest').slots,drop(before.slots,6,7,8));
  assert.equal(state(s,'priest').hp,before.hp);assert.equal(state(s,'priest').di,before.di);
  const six=['crew0','crew1','crew2','crew3','crew4','crew5'];
  assert.throws(()=>s.session.quotes('priest',{...s.declare('priest',WR,{rank:9}),companions:six}),/companion count/);
  const full=scene();full.prepare('priest',[WR]);full.cast('priest',WR,{target:{mode:'designate'}});
  assert.equal(outcome(full.cast('priest',WR,{rank:7,companions:six.slice(0,5)})).places.length,6);
  assert.equal(full.at('crew5'),'chapel');
});

test('Book and preparation are distinct; Wish and Greater DI spend native, different resources',()=>{
  const plain=scene({magePick:N,publicSight:true});
  assert.ok(!plain.member('mage').access().longBook.includes(DD));assert.equal(payable(plain,'mage',DD).size,0);assert.equal(payable(plain,'mage',TP).size,0);
  assert.throws(()=>plain.prepare('mage',[DD],'Shield'),/invalid represented occupations/);
  const silent=scene({silent:true,publicSight:true});assert.equal(payable(silent,'mage',DD).size,0);assert.equal(payable(silent,'mage',TP).size,0);
  const s=scene({publicSight:true,seed:seedFor(d=>d.die(100)>=25)});
  const d=s.declare('mage',TP);
  s.prepare('mage',['True Seeing'],TP);
  assert.ok(s.member('mage').access().longBook.includes(TP));assert.ok(!state(s,'mage').prepared.includes(TP));
  assert.throws(()=>s.session.quotes('mage',d),/no current source payment path/);
  assert.deepEqual(payable(s,'mage',TP),new Set(['wish:7']));
  const before=state(s,'mage'),wish=s.cast('mage',TP,{route:'wish'});
  assert.equal(outcome(wish).outcome,'arrived');assert.equal(wish.payment.cost.slotRank,9);
  assert.deepEqual(state(s,'mage').slots,drop(before.slots,9));assert.equal(state(s,'mage').di,before.di);
  assert.equal(payable(s,'mage',TP).size,0);
  assert.throws(()=>s.session.quotes('mage',{...d,route:'helm'}),/coverage gap: unsupported relocation invocation family/);

  const g=scene({clericPick:G});
  assert.deepEqual(payable(g,'priest',WR),new Set(['grand:6']));
  assert.deepEqual(payable(g,'priest',DD),new Set(['grand:4']));
  const gb=state(g,'priest'),result=g.cast('priest',WR,{route:'grand',target:{mode:'designate'}});
  assert.equal(outcome(result).outcome,'sanctuary designated');assert.equal(result.payment.cost.slotRank,null);
  assert.deepEqual(state(g,'priest').slots,gb.slots);assert.equal(state(g,'priest').di,false);
  assert.equal(state(g,'priest').diLongRests,sum(roll(new Dice(924),2,4)));
  assert.equal(payable(g,'priest',DD).size,0);assert.equal(payable(g,'priest',WR).size,0);
});

test('Teleport: same observations under hidden changes, repeat 3d10 and d100, mapped similar/off-target outcomes',()=>{
  function twoMishaps(d){if(d.die(100)>43)return false;roll(d,3,10);if(d.die(100)>43)return false;roll(d,3,10);return d.die(100)>=74;}
  const seed=seedFor(twoMishaps),s=scene({seed}),unknown=scene({seed,noLanding:true});
  assert.equal(payable(s,'mage',TP).size,0);
  const fake={adapterId:'relocation:Teleport',spell:TP,target:place,route:'slot',rank:7,companions:[]};
  assert.throws(()=>s.session.quotes('mage',fake),/unobserved/);
  assert.equal(s.learn().type,'completion');unknown.learn();
  assert.deepEqual(s.session.view('mage'),unknown.session.view('mage'));
  const d=s.declare('mage',TP,{companions:['priest']});
  assert.deepEqual(s.session.quotes('mage',d),unknown.session.quotes('mage',d));
  const before=state(s,'mage'),other=state(s,'priest'),e=s.cast('mage',TP,{companions:['priest']});
  const rng=new Dice(seed),expected=[{roll:rng.die(100),outcome:'Mishap',damage:roll(rng,3,10)},
    {roll:rng.die(100),outcome:'Mishap',damage:roll(rng,3,10)},{roll:rng.die(100),outcome:'On Target'}];
  for(const r of expected)if(r.damage)r.force=sum(r.damage);
  assert.equal(outcome(e).familiarity,'Viewed once or described');assert.deepEqual(outcome(e).rolls,expected);
  const force=expected[0].force+expected[1].force;
  assert.equal(state(s,'mage').hp,before.hp-force);assert.equal(state(s,'priest').hp,other.hp-force);
  assert.deepEqual(state(s,'mage').slots,drop(before.slots,7));assert.equal(s.at('bag'),'landing-side');
  const gap=unknown.cast('mage',TP,{companions:['priest']});assert.equal(outcome(gap).outcome,'coverage gap');
  assert.equal(state(unknown,'mage').hp,before.hp-force);assert.equal(unknown.at('mage'),'market');assert.equal(unknown.assessment().gaps.length,1);

  const falseSeed=seedFor(d=>d.die(100)>50),f=scene({seed:falseSeed,destination:'false',similar:true}),t=scene({seed:falseSeed,similar:true});
  f.learn();t.learn();assert.deepEqual(f.session.view('mage'),t.session.view('mage'));
  const falseResult=outcome(f.cast('mage',TP));assert.equal(falseResult.familiarity,'False destination');
  assert.equal(falseResult.tableOutcome,'Similar Area');assert.equal(f.at('mage'),'similar');
  const offSeed=seedFor(d=>{const q=d.die(100);return q>=54&&q<=73;});
  const offRng=new Dice(offSeed);offRng.die(100);const distanceDice=roll(offRng,2,12),bearing=offRng.die(8);
  const direction=['east','southeast','south','southwest','west','northwest','north','northeast'][bearing-1],miles=sum(distanceDice);
  const off=scene({seed:offSeed,offTarget:{direction,miles}});off.learn();const landed=off.cast('mage',TP);
  assert.equal(outcome(landed).tableOutcome,'Off Target');assert.equal(off.at('mage'),'off');
  assert.deepEqual(landed.information[0].distanceDice,distanceDice);assert.equal(landed.information[0].bearing,bearing);
  const unmappedOff=scene({seed:offSeed});unmappedOff.learn();assert.equal(outcome(unmappedOff.cast('mage',TP)).outcome,'coverage gap');
});

test('Teleport: acquired circles, study and objects, precise sight/range, plane and count',()=>{
  const casualSeed=seedFor(d=>{const q=d.die(100);return q>=54&&q<=73;});
  const repeated=scene({seed:casualSeed});repeated.learn('glimpse-a');repeated.learn('glimpse-a');
  assert.equal(repeated.session.view('mage').observation.facts.length,1);
  repeated.learn('glimpse-b');assert.equal(outcome(repeated.cast('mage',TP)).familiarity,'Seen casually');
  const studied=scene({seed:casualSeed});studied.learn('survey');assert.equal(outcome(studied.cast('mage',TP)).familiarity,'Very familiar');
  const circle=scene({seed:seedFor(d=>d.die(100)<=5),unseen:'priest',distances:{evacuee:11,crew0:10}});
  circle.learn('inscription');
  const nine=Array.from({length:9},(_,i)=>'crew'+i),base=circle.declare('mage',TP);
  assert.throws(()=>circle.session.quotes('mage',{...base,companions:nine}),/companion count/);
  const e=circle.cast('mage',TP,{companions:['priest','evacuee','crew0']});
  assert.deepEqual(e.information.slice(0,2).map(i=>i.reason),['not visible','out of range']);
  assert.equal(outcome(e).familiarity,'Permanent circle');assert.equal(outcome(e).rolls[0].outcome,'On Target');assert.equal(circle.at('crew0'),'landing-side');
  const full=scene();full.learn('inscription');const group=full.cast('mage',TP,{companions:nine.slice(0,8)});
  assert.equal(outcome(group).places.length,9);assert.equal(full.at('crew8'),'chapel');
  const plane=scene({destination:'far-plane'});plane.learn('inscription');
  const planeResult=plane.cast('mage',TP);assert.equal(planeResult.reason,'destination on another plane');assert.equal(planeResult.modelError,false);
  assert.deepEqual(plane.assessment().gaps,[]);

  const held=scene({objectHolder:'mage'});held.learn('relic');
  const obj=held.cast('mage',TP,{objectId:'cargo'});assert.equal(outcome(obj).familiarity,'Linked object');
  assert.equal(held.at('cargo'),'landing');assert.equal(held.at('mage'),'market');assert.equal(held.at('priest'),'chapel');
  assert.equal(held.session.position('cargo').holder,null);assert.equal(held.session.position('book').holder,'mage');
  const lost=scene({seed:casualSeed,objectHolder:'mage'});lost.learn('relic');
  lost.finish(lost.start('mage',{adapterId:'put-down'}));assert.equal(outcome(lost.cast('mage',TP)).rolls.at(-1).outcome,'Off Target');
  const expired=scene({seed:casualSeed,objectHolder:'mage',relicUntil:9});expired.learn('relic');expired.session.advanceTo(9);
  assert.equal(outcome(expired.cast('mage',TP)).rolls.at(-1).outcome,'Off Target');
  for(const [cfg,reason] of [[{objectHolder:'priest',unwilling:'priest'},'unwilling holder'],
    [{objectSize:'Huge'},'object larger than Large'],[{unseen:'cargo'},'not visible'],[{cover:'cargo'},'total cover'],
    [{distances:{cargo:11}},'out of range']]){
    const t=scene(cfg);t.learn('inscription');const before=state(t,'mage');
    const e=t.cast('mage',TP,{objectId:'cargo'});assert.equal(e.reason,reason);assert.equal(t.at('cargo'),'chapel');
    assert.deepEqual(state(t,'mage').slots,drop(before.slots,7));assert.deepEqual(t.assessment().gaps,[]);
  }
});
