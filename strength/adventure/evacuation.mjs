// Authority entry of the addressed task. Only Session.view goes to decide().
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {basename,resolve} from 'node:path';
import {fileURLToPath} from 'node:url';

const check=(v,msg)=>{if(!v)throw new Error(msg);};
const hash=b=>createHash('sha256').update(b).digest('hex');
const here=new URL('./',import.meta.url),address=basename(fileURLToPath(here));
const read=n=>readFileSync(new URL(n,here));
const manifest=read('manifest.json');check(hash(manifest)===address,'wrong task address');
for(const [n,h] of Object.entries(JSON.parse(manifest)))check(hash(read(n))===h,'changed task file: '+n);
const card=JSON.parse(read('card.json'));
check(card.card==='4C' && card.publishable===false && card.purpose==='regression-scope' && /^[a-f0-9]{64}$/.test(card.native),'wrong card/dependency');
const lib=n=>import(new URL(`../${card.native}/adventure/${n}.mjs`,here));
const {AdventureSession}=await import('./session.mjs');
const {planeShiftAdapter,reception}=await import('./transport.mjs');
const {decide}=await import('./evacuation_policy.mjs');
const {loadEdition}=await lib('native_source'),{openParty}=await lib('party_source');
const {createInformationState,createInformationResolver}=await lib('information');
const {Dice}=await lib('native');
const E=loadEdition();check(E.address===card.native,'wrong loaded native dependency');
const spell='Plane Shift',print=E.index.print(spell),desc=E.index.describe(print,'slot');
check(desc?.rules.level===7 && desc.rules.baseTime.unit==='action' && desc.rules.baseTime.number===1,'unreviewed Plane Shift descriptor');
const [rod]=desc.components.materials;
check(desc.components.materials.length===1 && rod.minCp===25000 && !rod.focusOrPouchAllowed && !rod.consumed && /fork/i.test(rod.text) && /attuned/i.test(rod.text),'unreviewed fork specification');
const home='origin-circle',away='haven-circle',queue='staged-queue',shelter='receiving-hall';
const plane=z=>({[queue]:'origin',[home]:'origin',[away]:'haven',[shelter]:'haven'})[z];
const other=z=>z===home?away:z===away?home:null;
const testRefs=['tests/test_adventure_evacuation.py','tests/adventure_evacuation.mjs'];
const authored=address+'#staged-squad-regression';
const sameIds=(a,b)=>Array.isArray(a)&&a.length===b.length&&a.every((v,i)=>v===b[i]);
const canon=x=>Array.isArray(x)?x.map(canon):x&&typeof x==='object'?Object.fromEntries(Object.keys(x).sort().map(k=>[k,canon(x[k])])):x;
const equal=(x,y)=>JSON.stringify(canon(x))===JSON.stringify(canon(y));
const verdict=(ok,sourceRef=authored)=>({ok,sourceRef});
const method=(id,methods)=>({id,edition:address,sourceRef:authored,testRefs,propose:()=>[],begin:()=>({ok:true}),...methods});
const move=(ids,from,to)=>({kind:'transfer',mode:'movement',edgeId:from+'>'+to,from,to,ids,capacity:ids.length,loads:ids.map(id=>({id,units:1}))});
const movement=()=>({channel:'exclusive',duration:6,payment:null});

// One explicit lot per item. The named cases select starting physical ledgers,
// not a component permission. A ground item is not in the guide's custody.
function startingLots(set,id){
  check(['both','outward-only','unheld-return','cheap-return','none'].includes(set),'unknown starting equipment');
  const lot=(key,attunedPlane)=>({id:key,kind:'item',form:'forked metal rod',valueCp:25000,attunedPlane,holder:id});
  const out=lot('haven-fork','haven'),back=lot('origin-fork','origin');
  if(set==='none')return [];
  if(set==='outward-only')return [out];
  if(set==='cheap-return')back.valueCp=24999;
  if(set==='unheld-return')Object.assign(back,{holder:null,zone:home});
  return [out,back];
}

/** Authority/test harness. Starting a new case is not an action in the task.
 * No scheduled rests during evacuation. If necessary, a represented Cleric
 * may prepare at a separately timed, uninterrupted pre-mission long rest.
 */
export function openEvacuation({forks='both',receiver='open',seed=924,reentryDrill=false,horizon=86400}={}){
  check(['open','refusing','five-places','late-diversion'].includes(receiver),'unknown receiver');
  check(Number.isSafeInteger(seed),'invalid seed');
  check(Number.isSafeInteger(horizon)&&horizon>0,'invalid mission seconds');
  // Authored stress case. A different column takes all but three remaining
  // places between the first and second arrivals. Nobody at launch knows it.
  const capacity=()=>receiver==='late-diversion'?(reports.length?reports[0].accepted.length+3:card.demand):
    {open:card.demand,refusing:0,'five-places':5}[receiver];
  const {id,pick}=card.member, expected=Array.from({length:card.demand},(_,i)=>'evacuee-'+String(i+1).padStart(4,'0'));
  const people=new Set(expected), lots=startingLots(forks,id);
  let session,formation=[],departed=0,notice=null,drilled=false,prepReceipt=null;
  const processed=new Set(),admitted=new Set(),reports=[],localGaps=new Set();
  const at=()=>session?session.position(id).at:home;
  const held=()=>lots.filter(l=>(session?session.position(l.id).holder:l.holder)===id).map(({id,form,valueCp,attunedPlane})=>({id,form,valueCp,attunedPlane}));
  const inventory={read(){const items=held();return {revision:JSON.stringify([at(),items]),items,canSpeak:true,freeHand:true};},
    allows(n,c,_g,req){
      if(n!==spell)return false; // deliberately no inventory model for other spells
      const dest=req?.attempt?.destination??other(at()),own=this.read();
      if(![home,away].includes(dest)||c.verbal&&!own.canSpeak||c.somatic&&!own.freeHand)return false;
      // An empty material list comes from the native effective cast, never
      // from the declaration. As-written casts need the exact local fork.
      return c.materials.every(m=>own.freeHand && equal(m,rod) && own.items.some(l=>l.form==='forked metal rod' && l.valueCp>=m.minCp && l.attunedPlane===plane(dest)));
    }};
  const clock=()=>session?.now??0;
  const party=openParty({clock,dice:new Dice(seed),members:[{id,pick,inventory,lastLongRestFinished:null,interventionHistory:card.interventionHistory}],
    createInformationState,bindInformation:state=>createInformationResolver({state,adapters:{now:clock}})});
  const [member]=party.actors,io=member.io,grants=member.access().grants.filter(g=>g.resource===spell);
  const bindings=member.sourceInventory.filter(x=>x.resource===spell && x.grantId && x.families?.length);
  const access=member.access();
  const prepareBeforeMission=!member.actor.prepared.has(spell)&&member.identity==='Cleric'&&access.fullLongPreparation&&
    bindings.some(g=>g.basis==='class-list')&&(access.ordinaryPrepared.length>0||member.occupancy.confirmedVacancies>0);
  const deadlineAt=horizon+(prepareBeforeMission?28800:0);
  // Enumerate on the ONE native Actor, without paying. For lookahead ask only
  // about the guide's OWN payment ingredients for each known circle; these
  // rows do not assert that travel is legal from the current location.
  let cached;
  function possibilities(snap){
    if(cached?.version===snap.version)return cached;
    const recipes={[home]:[],[away]:[]},balances={},s=snap.state;
    for(const destination of [away,home])for(const g of grants){
      const req={actorId:id,attempt:{destination},claim:{grantId:g.id,spell}};
      for(const {cost:c} of io.enumerate(req,snap)){
        let pool,quantity;
        if(c.channel!=='main'||c.duration!==6){localGaps.add('unimplemented timing: '+c.route);continue;}
        if(c.slotRank!==null){pool='slot:'+c.slotRank;quantity=s.slotTurn?0:s.slots[c.slotRank-1];}
        else if(c.route==='grand'){pool='Divine Intervention';quantity=Number(s.di && s.greater && !s.diLongRests);}
        else if(c.route==='arcanum'||c.route==='wishArcanum'){
          const resource=c.route==='wishArcanum'?'Wish':spell;pool='arcanum:'+resource;quantity=Number(!s.used.includes(resource));
        }else {localGaps.add('unimplemented forecast balance: '+c.route);continue;}
        balances[pool]=quantity;
        if(quantity)recipes[destination].push({grantId:g.id,route:c.route,rank:c.rank,pool});
      }
    }
    // Prefer the lower ordinary slot in ties; only forecast benefit can
    // justify burning the only material-exempt payment to make a round trip.
    for(const rs of Object.values(recipes))rs.sort((a,b)=>Number(b.route==='slot')-Number(a.route==='slot')||a.rank-b.rank||a.grantId.localeCompare(b.grantId));
    return cached={recipes,balances,version:snap.version};
  }
  function live(req,snap){
    if(req.actorId!==id || req.adapterId!=='spell:Plane Shift' || req.claim.spell!==spell || req.attempt.destination!==other(at()))return [];
    return io.enumerate(req,snap).filter(q=>!snap.state.slotTurn || q.cost.slotRank===null);
  }
  const bridge={snapshot(){const snap=io.snapshot(),s=snap.state,{recipes,balances}=possibilities(snap);
    return {version:snap.version,state:{hp:s.hp,dead:!!s.dead,incapacitated:!!s.incapacitated,slots:s.slots,prepared:s.prepared,slotTurn:s.slotTurn,
      di:!!s.di,diLongRests:s.diLongRests,inventory:s.inventory,recipes,balances}};
  },enumerate:live,commit(req,t){
    const snap=io.snapshot();if(snap.version!==t.expectedVersion)return false;
    const q=live(req,snap).find(q=>q.path===t.path && equal(q.cost,t.cost));
    // Session canonically orders wire keys. Give native IO the matching
    // native cost, not a different cost assembled out of declaration fields.
    return !!q && io.commit(req,{...t,cost:q.cost});
  },finishRest(req){
    check(req.kind==='long' && req.expectedVersion===io.snapshot().version,'stale preparation rest');
    const h=party.rests.finish(id).recovery;check(h,'no completed preparation rest');
    const result=party.rests.apply(h);check(result.status==='applied','preparation recovery refused');prepReceipt=result.event;
    return {ok:true,recovery:result.event.recoveryEvidence,completionEvent:result.event};
  }};

  const briefing={home,away,demand:expected.length,squad:8,deadlineAt,horizon,sourceRef:authored,knownCircles:[home,away],
    assumptions:'Staged squad queue, not mass initiative. One willing squad at a time walks an unobstructed marked lane (at most 30 feet at speed 30) and forms a linked ring with the stationary guide in six seconds. One intake walk of at most 30 feet per batch. Clear landing space at each known permanent circle; both sigil sequences briefed. No pursuers, rest or resupply during shuttle.'};
  function sense({positions}){
    const here=positions.find(p=>p.id===id).at;
    const inZone=z=>positions.filter(p=>p.kind==='passenger' && p.at===z).map(p=>p.id);
    return {at:here,next:here===home?inZone(queue).slice(0,Math.min(8,notice?.free??8)):[],staged:here===home?inZone(home):[],
      arrivals:here===away?inZone(away).filter(n=>!processed.has(n)):[],
      recheck:here===away && reentryDrill && !drilled?inZone(shelter).slice(0,1):[]};
  }
  const assemble=method('assemble',{
    propose:o=>o.visible.at===home && !o.visible.staged.length && o.visible.next.length?[{passengers:o.visible.next}]:[],
    precheck(o,d){check(o.visible.at===home && !o.visible.staged.length && d.passengers.length && sameIds(d.passengers,o.visible.next),'not this staged squad');return movement();},
    resolve(ctx){const ns=ctx.attempt.passengers;
      check(!formation.length && ns.every(n=>people.has(n) && ctx.positions.some(p=>p.id===n && p.at===queue)),'invalid assembly');
      return {ok:true,apply:true,effects:[move(ns,queue,home)]};},
    apply(ctx){formation=[id,...ctx.attempt.passengers];}
  });
  function offers(o){const {at,staged,arrivals}=o.visible,to=other(at);
    if(!to || at===home&&!staged.length || at===away&&arrivals.length)return [];
    return o.own.state.recipes[to].map(({grantId,route,rank})=>({grantId,route,rank,destination:to,passengers:at===home?staged:[]}));
  }
  const transport=planeShiftAdapter({sourceRef:{...print,level:desc.rules.level},edition:address,testRefs,casting:io,world:{publicOffers:offers,
    knownDestination:(o,to)=>to===other(o.visible.at) && o.briefing.knownCircles.includes(to),plane,
    linked:(ctx,ids)=>verdict(ctx.attempt.destination===home?sameIds(ids,[id]):sameIds(ids,formation)),
    willing:(_ctx,n)=>verdict(n===id||people.has(n)),
    destination:(ctx,to)=>({...verdict(to===other(ctx.positions.find(p=>p.id===id).at)),zone:to})}});
  const shift={...transport,precheck(o,d){check(offers(o).some(x=>x.grantId===d.grantId && x.route===d.route && x.rank===d.rank && x.destination===d.destination && sameIds(x.passengers,d.passengers)),'not an offered crossing');return transport.precheck(o,d);},
    resolve(ctx){const result=transport.resolve(ctx);return result.ok?{...result,apply:true}:result;},
    apply(ctx){if(ctx.attempt.destination===away){departed+=ctx.attempt.passengers.length;formation=[];}}
  };
  const intake=method('intake',{
    propose:o=>o.visible.arrivals.length?[{passengers:o.visible.arrivals}]:[],
    precheck(o,d){check(o.visible.at===away && d.passengers.length && sameIds(o.visible.arrivals,d.passengers),'no batch at receiving circle');return movement();},
    resolve(ctx){
      const ns=ctx.attempt.passengers;check(ns.every(n=>ctx.positions.some(p=>p.id===n && p.at===away && p.kind==='passenger')),'missing arrival');
      const occupied=ctx.positions.filter(p=>p.at===shelter && people.has(p.id)).length;
      const room=capacity(),accepted=ns.slice(0,Math.max(0,room-occupied));
      const receipt={sourceRef:authored,accepted,refused:ns.slice(accepted.length),free:room-occupied-accepted.length};
      return {ok:true,apply:true,information:[receipt],effects:accepted.length?[move(accepted,away,shelter)]:[]};
    },apply(ctx,d){[notice]=d.information;reports.push({at:ctx.now,...notice});for(const n of notice.accepted)admitted.add(n);for(const n of ctx.attempt.passengers)processed.add(n);}
  });
  // Optional witnessed re-entry control. Walk a real admitted person back to
  // the desk. A second successful hall entry must not mint a second evacuee.
  const recheck=method('recheck',{
    propose:o=>o.visible.recheck.length?[{passengers:o.visible.recheck}]:[],
    precheck(o,d){check(d.passengers.length===1 && sameIds(d.passengers,o.visible.recheck),'no requested recheck');return movement();},
    resolve:ctx=>({ok:true,apply:true,effects:[move(ctx.attempt.passengers,shelter,away)]}),
    apply(ctx){drilled=true;processed.delete(ctx.attempt.passengers[0]);}
  });
  const prelude=method('preparation-rest',{
    precheck(){check(!departed && !prepReceipt && clock()===0,'not the preparation prelude');return {channel:'exclusive',duration:28800,payment:null,rest:'long'};},
    begin:()=>({ok:true,apply:true}),apply(){party.rests.begin(id,'long');},resolve:()=>({ok:true})
  });
  // Turn starts are clock events, not a reset in the payment function. This
  // task has only main-action casts, each occupying an entire six seconds.
  let lastTurn=0;
  const turn=method('turn-boundary',{world(ctx){check(ctx.now%6===0 && ctx.now>lastTurn,'duplicate or off-grid turn');return {ok:true,apply:true};},
    apply(ctx){lastTurn=ctx.now;member.actor.slotTurn=false;}});
  session=new AdventureSession({actors:[{id,identity:member.identity,io:bridge,zone:home}],entities:[...expected.map(id=>({id,kind:'passenger',zone:queue})),...lots],
    zones:[queue,home,away,shelter].map(id=>({id,sourceRef:authored})),edges:[[queue,home],[away,shelter],[shelter,away]].map(([from,to])=>({id:from+'>'+to,from,to,sourceRef:authored})),
    predicates:expected.map(entityId=>({id:'accepted:'+entityId,kind:'delivery',entityId,zone:shelter,sourceRef:authored})),
    objectives:[{id:'received',kind:'fraction',predicates:expected.map(n=>'accepted:'+n),sourceRef:authored}],
    briefing,deadline:{at:deadlineAt,sourceRef:authored},sourceSnapshot:party.sourceSnapshot,
    knowledgeView:()=>({departed,notice}),geometry:{sense},adapters:[prelude,assemble,shift,intake,recheck,turn]});
  function complete(d){
    const [ticket]=session.quotes(id,d);check(ticket,'no current session payment');
    const action=session.start(ticket),end=session.now+ticket.duration;
    if(end<deadlineAt)session.schedule({at:end,adapterId:turn.id,sourceRef:authored});
    session.advanceTo(Math.min(end,deadlineAt));
    check(session.assessment().scorable,'task execution fault: '+JSON.stringify(session.assessment()));
    check(session.now===deadlineAt||session.trace(4).some(e=>e.actionId===action && e.type==='completion'),'declared action did not complete');
    return action;
  }
  if(prepareBeforeMission){
    const old=access.ordinaryPrepared;
    if(old.length || member.occupancy.confirmedVacancies>0){
      complete({adapterId:prelude.id});
      member.prepare(prepReceipt,[...old.slice(1),spell]);
    }else localGaps.add('no proved ordinary occupation to exchange or vacancy');
  }
  const missionStart=session.now,initial=bridge.snapshot().state;
  function result(){
    const actual=reception({expected,positions:expected.map(n=>session.position(n)),receives:p=>p.at===shelter && admitted.has(p.id)});
    const [objective]=session.outcome();
    check(equal([...objective.delivered].sort(),[...admitted].sort()),'admission history disagrees with Session delivery ledger');
    return {card:card.card,purpose:card.purpose,publishable:false,scope:card.scope,assumptions:briefing.assumptions,taskEdition:address,native:party.edition,
      selection:member.selection,pick,interventionHistory:card.interventionHistory,printRef:print,component:rod,bindings,missionStart,deadlineAt,elapsed:session.now-missionStart,
      actual,objective,receipts:[...reports],initial,final:bridge.snapshot().state,assessment:session.assessment(),
      sourceCoverage:party.attestSources(),gaps:[...localGaps,'Not head/rear combat or whole-class strength. Gate, other spells, movement, gear and other sources are not a resource census.',
        ...(!bindings.some(b=>b.families.includes('slot'))?['no represented ordinary Plane Shift payment']:[]),
        ...(!member.actor.prepared.has(spell)?['Plane Shift not prepared for ordinary casting']:[])],
      sourceGaps:[...party.gaps].map(x=>JSON.parse(x)).filter(g=>[spell,'Wish','Gate','Greater Divine Intervention'].includes(g.resource)),
      actions:session.audit().filter(e=>e.type==='completion').map(e=>({at:e.at,elapsed:e.elapsed,method:e.adapterId,declaration:e.declaration,effects:e.effects,paid:e.payment?.paid??false,cost:e.payment?.cost??null,delivered:e.delivered}))};
  }
  const view=()=>{const v=session.view(id);return session.now>=deadlineAt?{...v,attempts:[]}:v;};
  return {session,member,party,view,result,initial,complete(d){check(view().attempts.some(x=>equal(x,d)),'not a public offer');return complete(d);}};
}

export function run(options){const h=openEvacuation(options);
  for(;;){if(h.session.now>=h.result().deadlineAt)break;const {declaration}=decide(h.view());if(!declaration)break;h.complete(declaration);}
  return h.result();
}
export function summarizeRun(result){
  const {delivered,total,value,unit}=result.actual;
  check(total===1000 && new Set(delivered).size===delivered.length &&
    value===delivered.length/total && result.publishable===false,'invalid shuttle receipt');
  const scorable=result.assessment.scorable===true;
  return {status:scorable?'complete':'unscorable',
    measurement:{unit,scope:result.scope,value:scorable?value:null,scorable,ranking_eligible:false},
    admitted:delivered.length,elapsedSeconds:result.elapsed,coverageGaps:result.gaps,
    crossings:result.actions.filter(row=>row.method==='spell:Plane Shift'&&row.paid).length};
}
if(process.argv[1] && resolve(process.argv[1])===fileURLToPath(import.meta.url)){
  const opts={};for(let i=2;i<process.argv.length;i+=2){const key=process.argv[i].slice(2),value=process.argv[i+1];check(['receiver','forks','seed'].includes(key)&&value!==undefined,'expected --receiver/--forks/--seed value');opts[key]=key==='seed'?Number(value):value;}
  console.log(JSON.stringify(run(opts)));
}
