// Referee for ONE frozen courier fixture, not a module or a Day score.
import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
import {choose} from './matched_party_policy.mjs';
const recipe=JSON.parse(readFileSync(new URL('./recipe.json',import.meta.url)));
const load=n=>import(new URL(`../${recipe.parent}/adventure/${n}.mjs`,import.meta.url));
const [{openParty},{Dice,Actor},{AdventureSession},{createCastingInventory,bindQuantityInventory},info]=await Promise.all(
  ['party_source','native','session_core','casting_inventory','information'].map(load));
const spell='Comprehend Languages', print=recipe.rules[spell], edition=recipe.version;
const ref=edition+'#archive-fixture', ids=['focal','keeper','receiver'];
const home=id=>id==='receiver'?'town':'archive';
const sheets=[{id:'packet-a',mark:'Larch',seal:'signed-current'}, {id:'packet-b',mark:'Ash',seal:'cancelled'}];
const register='Release the packet marked Larch.'; // literal prose, NOT a cipher
const stamp='signed-current', distance=300;
const testRefs=['tests/test_adventure_matched_party.py'];
function require(ok,msg){if(!ok)throw Error(msg);}
const sameRef=(a,b)=>a&&b&&['path','pointer','sha256'].every(k=>a[k]===b[k]);
const sameAction=(a,b)=>Object.keys(a).length===Object.keys(b).length&&Object.keys(a).every(k=>a[k]===b[k]);

export function openMission(identity,seed,{deadline=180,considerTime=false}={}){
  require(Number.isSafeInteger(deadline)&&deadline>=6&&deadline<=180&&typeof considerTime==='boolean',
    'unreviewed closing time or policy');
  const selected=recipe.selections[identity];require(selected,'not in this addressed selection');
  let session,paper;const clock=()=>session?.now??0, dice=new Dice(seed);
  const inv=createCastingInventory({actors:ids.map(id=>({id,hands:2,canSpeak:true,sourceRef:ref})),
    items:[{id:'pinch',kind:'material',holder:'focal',quantity:1,componentText:'a pinch of soot and salt',sourceRef:print.sourceId},
      {id:'blank',kind:'plain',uid:'Paper|XPHB',quantityUnit:'sheet',quantity:1,holder:'focal',held:true,sourceRef:recipe.rules.Paper.sourceId}],
    clock,locate:home,withinReach:(a,b)=>session.position(a).at===session.position(b).at,accepts:()=>false});
  const party=openParty({members:ids.map(id=>({id,pick:(id==='focal'?selected:recipe.selections[recipe.support[id]]).pick,
    inventory:inv.forActor(id),lastLongRestFinished:null})),clock,dice,createInformationState:info.createInformationState,
    bindInformation:state=>info.createInformationResolver({state,adapters:{now:clock}})});
  const [focal]=party.actors;
  for(const m of party.actors){const s=recipe.selections[m.identity];require(m.actor instanceof Actor && m.selection===s.sourceId &&
    m.actor.p.level===recipe.level && m.identity===(m.id==='focal'?identity:recipe.support[m.id]),'wrong native seat');}
  const skill='Investigation', state=()=>focal.io.snapshot().state, initialSlots=[...state().slots];
  const knowledge=new Map(ids.map(id=>[id,[]]));
  const learn=(id,kind,mark,via)=>knowledge.get(id).push({kind,mark,via,at:clock()});
  let studied=false,activeUntil=null,check=null,cast=null,paperReceipt=null;
  const ownAt=id=>session.position(id).at;
  function localQuotes(){
    if(!focal.actor.prepared.has(spell))return [];
    const rows=[];
    for(const g of focal.sourceInventory){
      if(g.resource!==spell||!sameRef(g.printRef,print)||!g.families?.includes('slot'))continue;
      const claim={spell,grantId:g.grantId,route:'slot'};
      for(const {cost} of focal.io.enumerate({actorId:'focal',claim},focal.io.snapshot())){
        if(cost.route==='slot'&&cost.channel==='main'&&cost.duration===6&&cost.slotRank===cost.rank&&sameRef(cost.printRef,print))
          rows.push({kind:'cast',grantId:g.grantId,rank:cost.rank});
      }
    }
    return rows.sort((a,b)=>a.rank-b.rank);
  }
  const adapter={id:'courier',edition,sourceRef:ref,testRefs,
    propose(o){const {actorId:id,visible:v,facts}=o;
      if(id==='focal'){
        if(v.page && !studied && activeUntil===null)return [...localQuotes(),...(paper.view().quantity>0?[{kind:'study'}]:[])];
        if(v.page && !studied && activeUntil!==null && o.now<activeUntil)return [{kind:'read-page'}];
        const found=facts.find(f=>f.kind==='identified');
        if(found && v.keeper && !facts.some(f=>f.kind==='requested'))return [{kind:'request',mark:found.mark}];
        if(v.held.length && v.road)return [{kind:'walk'}];
      }
      if(id==='keeper' && v.focal){const mark=facts.find(f=>f.kind==='request-heard')?.mark;
        return v.held.filter(x=>x.mark===mark).map(x=>({kind:'release',sheet:x.id}));}
      if(id==='receiver' && v.focal)return v.presented.filter(x=>x.seal===stamp).map(x=>({kind:'accept',sheet:x.id}));
      return [];
    },
    precheck(o,{adapterId,...a}){
      require(adapter.propose(o).some(p=>sameAction(p,a)),'not currently offered to this actor');
      if(a.kind==='cast')return {channel:'main',duration:6,payment:{timing:'start',claim:{spell,grantId:a.grantId,route:'slot',rank:a.rank}}};
      const duration=a.kind==='walk'?6*Math.ceil(distance/o.own.state.speed):a.kind==='read-page'?60:6;
      return {channel:'exclusive',duration,payment:null};
    },begin:e=>({ok:true,apply:e.attempt.kind==='study'}),
    resolve(e){const {kind,mark,sheet}=e.attempt,id=e.actorId;
      const here=ownAt(id),pair=other=>ownAt(other)===here;
      if(kind==='cast')return {ok:e.paid&&id==='focal',apply:true};
      if(kind==='read-page'){
        // One page in clear light; the open stand can be touched throughout.
        if(here!=='archive'||activeUntil===null||e.now>=activeUntil)return {ok:false,reason:'page or spell unavailable'};
        const found=sheets.find(x=>register===`Release the packet marked ${x.mark}.`);
        return {ok:true,apply:true,found:found?.mark??null};
      }
      if(kind==='study'){
        if(here!=='archive'||!paperReceipt||sheets.some(x=>session.position(x.id).at!==here))return {ok:false,reason:'impression or sample unavailable'};
        const s=e.own.state,mod=s.mod[skill],floor=s.checkFloor[skill]??1;
        require(Number.isInteger(mod)&&Number.isInteger(floor)&&Number.isInteger(focal.actor.exhaust),'unbound Investigation');
        const rolls=[dice.die(20)];if(s.advantage[skill])rolls.push(dice.die(20));
        const total=Math.max(floor,...rolls)+mod-2*focal.actor.exhaust;
        return {ok:true,apply:true,roll:{skill,rolls,floor,mod,exhaustion:focal.actor.exhaust,total,dc:14},
          found:total>=14?sheets.find(s=>s.seal===stamp).mark:null};
      }
      if(kind==='request')return {ok:pair('keeper')&&knowledge.get(id).some(f=>f.kind==='identified'&&f.mark===mark),apply:true};
      if(kind==='release'||kind==='accept'){
        const issuing=kind==='release',from=issuing?'keeper':'focal',to=issuing?'focal':'receiver',x=sheets.find(x=>x.id===sheet);
        if(!x||!pair(to)||!pair(from)||session.position(sheet).holder!==from || (issuing?
          !knowledge.get(id).some(f=>f.kind==='request-heard'&&f.mark===x.mark):x.seal!==stamp))return {ok:false,reason:'no authenticated handover here'};
        return {ok:true,effects:[{kind:'custody',entityId:sheet,fromHolder:from,toHolder:to,at:here}]};
      }
      if(kind==='walk')return {ok:true,effects:[{kind:'transfer',mode:'movement',edgeId:'road',from:'archive',to:'town',ids:[id],
        loads:[{id,units:1},...sheets.filter(x=>session.position(x.id).holder===id).map(x=>({id:x.id,units:1}))],capacity:2}]};
      throw Error('unknown operation');
    },apply(e,d){const {kind,mark}=e.attempt;
      if(kind==='study'&&e.phase==='begin'){
        const q=paper.quote({itemId:'blank',quantity:1});require(q.status==='quoted','no blank impression sheet');
        const p=paper.commit(q.ticket);require(p.status==='paid','sheet debit refused');paperReceipt=p.receipt;
      }else if(kind==='cast'){require(e.paid,'unpaid effect');activeUntil=e.now+3600;cast={at:e.now,until:activeUntil};}
      else if(kind==='study'||kind==='read-page'){studied=true;check=d.roll??null;if(d.found)learn('focal','identified',d.found,kind);}
      else if(kind==='request'){learn('keeper','request-heard',mark,'focal');learn('focal','requested',mark,'speech');}
      else throw Error('unbound mutation');
    }};
  session=new AdventureSession({sourceSnapshot:party.sourceSnapshot,actors:party.actors.map(m=>({id:m.id,identity:m.identity,io:m.io,zone:home(m.id)})),
    entities:sheets.map(x=>({id:x.id,kind:'item',holder:'keeper'})),zones:['archive','town'].map(id=>({id,sourceRef:ref})),
    edges:[{id:'road',from:'archive',to:'town',sourceRef:ref}],briefing:'Return the current signed original to the town desk before closing.',
    deadline:{at:deadline,sourceRef:ref},predicates:[{id:'received',kind:'delivery',entityId:'packet-a',zone:'town',recipient:'receiver',before:deadline,sourceRef:ref}],
    objectives:[{id:'signed-original',kind:'all',predicates:['received'],sourceRef:ref}],knowledgeView:id=>knowledge.get(id),
    geometry:{sense:({actorId:id,positions})=>{const pos=x=>positions.find(p=>p.id===x),here=pos(id).at;
      return {page:here==='archive',road:here==='archive',keeper:pos('keeper').at===here,focal:pos('focal').at===here,
        held:sheets.filter(x=>pos(x.id).holder===id).map(({id,mark})=>({id,mark})),
        presented:id==='receiver'?sheets.filter(x=>pos(x.id).holder==='focal'&&pos(x.id).at===here):[]};}},adapters:[adapter]});
  inv.bindSession(session);
  paper=bindQuantityInventory({inventory:inv.forActor('focal'),actor:focal.actor,session,
    definition:{unit:'sheet',uids:['Paper|XPHB'],sourceRefs:[recipe.rules.Paper.sourceId,ref]}});
  const openingQuotes=localQuotes();
  function step(id){
    const {attempts,observation}=session.view(id);
    const attempt=choose(attempts,id==='focal'?{considerTime,roadFeet:distance,
      speed:observation.own.state.speed,timeLeft:deadline-clock()}:null);
    if(!attempt)return false;
    const ticket=session.quotes(id,attempt).find(q=>attempt.kind!=='cast'||q.cost.slotRank===attempt.rank);
    require(ticket,'no current ticket for offered declaration');session.start(ticket);session.advanceTo(Math.min(deadline,clock()+ticket.duration));return true;}
  function report(){
    const events=session.audit(),[objective]=session.outcome();
    require(session.assessment().scorable,'session execution fault: '+JSON.stringify(session.assessment().executionFaults));
    const trace=events.filter(e=>['payment','completion','failure','interruption'].includes(e.type)).map(e=>({event:e.type,at:e.at,actor:e.actorId,
      action:e.declaration.kind,...(e.reason?{reason:e.reason}:{}),...(e.payment&&e.type==='payment'?{paid:e.accepted,rank:e.payment.cost.slotRank,
        slotBefore:e.before.focal.state.slots,slotAfter:e.after.focal.state.slots,grantId:e.payment.cost.grantId,
        components:e.payment.cost.cast.components,ruleRef:e.payment.cost.ruleRef,printRef:e.payment.cost.printRef}:{}),
      ...(e.effects?.length?{effects:e.effects}:{}),...(e.delivered?.length?{delivered:e.delivered}:{})}));
    return {seed,sourceSnapshot:party.sourceSnapshot,openingSlotRoute:openingQuotes.length?'quoted':focal.actor.prepared.has(spell)?'no-verified-slot-quote':'not-prepared',
      check,cast,paperReceipt,blankSheets:paper.view().quantity,trace,knowledge:Object.fromEntries(knowledge),objective,original:session.position('packet-a'),
      slotsBefore:initialSlots,slotsAfter:state().slots,materialRemaining:inv.inspect('pinch').quantity,elapsed:clock()};
  }
  return {session,step,report};
}

export function play(identity,seed,settings={}){const m=openMission(identity,seed,settings);
  const {deadline=180}=settings;
  for(let n=0;n<10 && m.session.now<deadline;n++){
    let progress=false;for(const id of ids)if(m.session.now<deadline&&m.step(id))progress=true;
    if(!progress)return m.report();
  }
  return m.report();
}
if(process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href){
  const [identity,seed,count,options='{}']=process.argv.slice(2);
  const settings=JSON.parse(options);
  const trials=[];for(let i=0;i<Number(count);i++)trials.push(play(identity,Number(seed)+i,settings));
  console.log(JSON.stringify(trials));
}
