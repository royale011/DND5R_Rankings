// Authority in the addressed task edition. The controller receives only trial.player.
import {readFileSync} from 'node:fs';
import {basename, dirname, resolve} from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {createHash} from 'node:crypto';
import {isDeepStrictEqual, parseArgs} from 'node:util';
import {AdventureSession} from './session.mjs';
import {cardContract} from './card_contracts.mjs';
import {evaluateObjectives} from './objectives.mjs';
import {play} from './museum_script.mjs';

const dir=dirname(fileURLToPath(import.meta.url)), edition=basename(dir);
const hash=b=>createHash('sha256').update(b).digest('hex');
function need(x,msg){if(!x)throw new Error(msg);return x;}
const manifest=readFileSync(resolve(dir,'manifest.json'));
need(hash(manifest)===edition,'not the addressed museum edition');
for(const [n,h] of Object.entries(JSON.parse(manifest)))need(hash(readFileSync(resolve(dir,n)))===h,'changed task file '+n);
const card=JSON.parse(readFileSync(resolve(dir,'card.json')));
need(/^[a-f0-9]{64}$/.test(card.native),'bad native edition address');
const nativeDir=resolve(dir,'..',card.native);
need(hash(readFileSync(resolve(nativeDir,'manifest.json')))===card.native,'wrong native dependency');
const load=n=>import(pathToFileURL(resolve(nativeDir,'adventure',n+'.mjs')).href);
const {openParty}=await load('party_source'), {Actor,Dice}=await load('native');
const {createInformationState,createInformationResolver}=await load('information');

const REF='project:museum-bounded-pursuit-v2', CARD='docs/work-notes/tier-adventure-days/cards.md#1C';
const book='5etools-src/data/adventure/adventure-kftgv.json#', V9=book+'057', pedestal=book+'067', guards=book+'027';
const fall='5etools-src/data/trapshazards.json#/hazard/22', life='5etools-src/data/book/book-xphb.json#0ab-0af';
const TEST=['tests/test_adventure_museum_native.py','tests/adventure_museum_native.mjs','tests/test_adventure_museum.py','tests/adventure_museum.mjs'];
const reserve=3600, close=7200, end=14400, egg='murkmire-egg', receiver='recipient', jade='jade';
// Contract symbols bind to the existing ledger identities, not duplicates.
const bind=n=>Array.isArray(n)?n.map(bind):n==='egg'?egg:n==='receiver'?receiver:n;
const contract=cardContract('1C'), bound={...contract,parts:contract.parts.map(p=>({...p,test:bind(p.test)}))};
export const assumptions={sourceRef:REF,notRAW:true,
  clock:'Card clock: 20:00 admission, 22:00 closing, exclusive midnight cutoff. The source gala starts earlier. Last hour before closing is for survey or rest.',
  quiet:'Retain the project screened bay, 5-minute DC12 survey, DC14 one-minute non-destructive catch and unobserved service departure. This project catch disarms the pedestal; it is not the V9 jade case. No invented tools.',
  layout:'Six seconds per projected adjacent zone. Bay abstracts the V13 cleaning passage to V9 plus the quiet service route. V13 vent leads to V12, not the street. The alternative crosses via the V12/V8 secret passage, then the exhibit floor to V9, staying away from statues. Ward-free connecting segments and patrol approach times are project geometry.',
  window:'Card break-window alternative: an exposed second-floor pane above a dry street, project 30-foot drop, not a glass case around the egg. Jumping is voluntary; an ordinary failed climb does not deal fall damage. Standing costs a separate movement interval.',
  alarm:'Smashing V9 glass attracts the local patrol; it does not magically lock V13. Unprotected removal/failed swap locks V13 doors including the secret door. In this layout the slamming doors or breaking window raise a guard call and divert the receiver.',
  pursuit:'One responder per represented station. Arrival, individual challenge, following a witnessed departure, securing custody and escort take separate intervals. During a challenge one can give up or slip away. Stealth DC15 from the project alarm route, not a blanket escape roll. Travel distances, response priorities and action times are project parameters, not RAW.',
  contact:'Local badge observation then twelve seconds together to verify and box the egg. Berths, travel times and schedules are project conditions.',
  checks:'Use a represented skill total or the actual native ability modifier only. These checks are not a complete feature/tool census.',
  dying:'After a fall, native death saves occur every six seconds on the bearer’s continuing personal cadence. Three successes stabilize; actual 1d4-hour recovery follows. Death ends this bounded patrol model without a score. Guard custody does not itself stabilize or heal.',
  returnCondition:'The old route diagnostic asks for four able people outside. Only the separate card contract tests detention.'};
const schedules={gala:{start:'quay'},diverted:{start:'quay',at:close,to:'annex'},'changed-berth':{start:'quay',at:close+600,to:'annex'},'late-contact':{start:'approach',at:end+1,to:'annex'},'near-watch':{start:'quay',approachSeconds:6,signalSeconds:30}};
const links=[['gallery','bay'],['bay','gallery'],['bay','ore'],['ore','bay'],['bay','street'],['predators','fossils'],['fossils','ore'],['street','quay'],['quay','annex'],['annex','quay']];
const stations={'ore-guard':'ore','wing-guard':'gallery','predators-guard':'predators','fossils-guard':'fossils'};
const outside=['street','quay','annex'];
const edges=[...links,['gallery','predators'],['gallery','street'],...Object.entries(stations).map(([g,z])=>[g+'-post',z]),...new Set(links.flat())].map(e=>typeof e==='string'?[e,'watch']:e);
const edge=(from,to)=>from+'>'+to;
const find=(rows,id)=>need(rows.find(p=>p.id===id),'no position for '+id);
const yes=()=>({ok:true}), no=reason=>({ok:false,reason}), apply=()=>({ok:true,apply:true});
const offered=ok=>ok?[{}]:[];
const key=s=>String(s).toLowerCase().replace(/[^a-z]/g,'');
const wire=x=>JSON.parse(JSON.stringify(x,(_k,v)=>v instanceof Set?[...v]:v instanceof Map?Object.fromEntries(v):v));
function checkBasis(a,skill,ability,index){
  const p=a.actor.p, represented=Object.entries(p.mod??{}).find(([k])=>key(k)===key(skill));
  if(represented&&Number.isSafeInteger(represented[1]))return {skill,kind:'skill',sourceRef:a.selection,field:'mod.'+represented[0],nativeValue:represented[1],modifier:represented[1],ability};
  need(p.stat?.length===6&&Number.isSafeInteger(p.stat[index]),'missing native ability');
  return {skill:null,kind:'ability-only',sourceRef:a.selection,field:'stat.'+index,nativeValue:p.stat[index],modifier:p.stat[index],ability};
}
function transfer(ctx,id,to){const from=find(ctx.positions,id).at;
  const loads=ctx.positions.filter(p=>p.id===id||p.holder===id).map(p=>({id:p.id,units:p.kind==='item'?0:1}));
  return {kind:'transfer',mode:'movement',edgeId:edge(from,to),ids:[id],from,to,capacity:1,loads};}
const custody=(entityId,at,fromHolder,toHolder)=>({kind:'custody',entityId,at,fromHolder,toHolder});
const reading=(subject,field,value)=>({kind:'observed',subject,field,value});
const routeFact=f=>f.subject==='service-bay'&&f.predicate==='routeKnown'&&f.value===true;
const passageFact=f=>f.subject==='cleaning-passage'&&f.predicate==='routeKnown'&&f.value===true;
const identity=(facts,id)=>facts.some(f=>f.subject===id&&f.predicate==='identity'&&f.value===true);
const rolls={investigate:['Investigation','Intelligence',3,REF],wall:['Perception','Wisdom',4,book+'033'],unlatch:['Sleight of Hand','Dexterity',1,REF],
  swap:['Sleight of Hand','Dexterity',1,pedestal],force:['Athletics','Strength',0,pedestal],vent:['Athletics','Strength',0,book+'068'],evade:['Stealth','Dexterity',1,REF]};

export function openMuseum({condition='gala',seed=924}={}){
  need(Object.hasOwn(schedules,condition)&&Number.isSafeInteger(seed),'unknown condition or invalid seed');
  const schedule=schedules[condition],dice=new Dice(seed),ids=card.members.map(m=>m.id);
  const history=[],checks=[],pending=new Map(),spec=[],worldEvents=[],occupied=new Map();
  const stages=new Map(Object.keys(stations).map(id=>[id,{phase:'posted'}]));
  const surrendered=new Set(),detained=new Set(),prone=new Set(),downTurns=new Set();
  let session,party,frame=null,opened=false,onPedestal=true,caseBroken=false,locked=false,alarm=false,windowBroken=false,encounter=null;
  const clock=()=>session?.now??0, pos=id=>session.position(id),at=id=>pos(id).at;
  const member=id=>need(party.actors.find(a=>a.id===id),'not an original participant: '+id);
  const snapshot=id=>member(id).io.snapshot();
  const able=id=>{const s=snapshot(id).state;return s.hp>0&&!s.dead&&!s.incapacitated;};
  const available=id=>!detained.has(id)&&!surrendered.has(id);
  const checked=(actor,method,dc)=>{const basis=bases.get(actor)[method],roll=dice.sum(1,20),total=roll+basis.modifier;
    const row={actor,at:clock(),method,sourceRef:rolls[method][3],basis,dc,roll,total,success:total>=dc};checks.push(row);return row;};
  const localIds=(actor,rows)=>rows.filter(p=>p.at===find(rows,actor).at&&(ids.includes(p.id)||p.id===receiver)).map(p=>p.id);
  const opportunities=['observe','investigate','report'].map(method=>({id:method,label:method,method,...(method==='report'?{targets:ids}:{})}));
  function bindInformation(state){return createInformationResolver({state,opportunities,adapters:{now:clock,
    quote:r=>({ok:!!frame&&r.actor===frame.actorId&&r.method===frame.attempt.adapterId&&!r.rules,token:frame.actionId}),
    pay:({request,token,reservation})=>{const ok=frame?.phase==='resolve'&&frame.actionId===token&&reservation.id===token&&request.actor===frame.actorId&&frame.now-frame.startedAt===frame.plan.duration;
      return {ok,costs:ok?[{exclusiveSeconds:frame.plan.duration,actor:request.actor,actionId:token}]:[]};},
    geometry:({actor,op,recipient})=>({ok:op==='observe'||op==='investigate'&&['gallery','predators'].includes(at(actor))||op==='speech'&&ids.includes(recipient)&&at(recipient)===at(actor),scope:at(actor),senses:['sight']}),
    skill:({actor,op})=>{if(op!=='investigate')return {unsupported:'no influence adjudication'};
      const r=checked(actor,at(actor)==='predators'?'wall':op,12);return {ok:r.success,source:r.sourceRef};},
    perceive:({observer,scope})=>{need(scope===at(observer),'stale observation');const fact=(subject,predicate)=>({sense:'sight',subject,predicate,value:true});
      const observations=localIds(observer,frame.positions).map(id=>fact(id,'identity'));
      if(frame.attempt.adapterId==='investigate')observations.push(fact(scope==='gallery'?'service-bay':'cleaning-passage','routeKnown'));
      if(scope==='ore'&&pos(jade).holder===null&&at(jade)==='ore')observations.push(fact('green-sample','matchesStone'));
      return {observations};},
    communication:({actor,recipient,op,scope})=>({ok:op==='executeSpeech'&&able(actor)&&able(recipient)&&at(actor)===scope&&at(recipient)===scope})
  }});}
  party=openParty({members:card.members.map(m=>({...m,lastLongRestFinished:null,inventory:{read:()=>{
    const holdingEgg=session?.position(egg).holder===m.id,holdingJade=session?.position(jade).holder===m.id;
    return {revision:Number(holdingEgg)+2*Number(holdingJade),holdingEgg,holdingJade};},allows:()=>false}})),dice,clock,createInformationState,bindInformation});
  need(party.actors.every(a=>a.actor instanceof Actor&&a.actor.w===party.actors[0].actor.w&&a.identity==='Rogue'&&a.actor.p.level>=1&&a.actor.p.level<=4),'not one shared native Tier-1 Rogue party');
  const bases=new Map(party.actors.map(a=>[a.id,Object.fromEntries(Object.entries(rolls).map(([m,[skill,ability,i]])=>[m,checkBasis(a,skill,ability,i)]))]));
  const info=party.information;
  const candidates=new Map(party.actors.map(a=>[a.id,a.sourceInventory.map(r=>({resource:r.resource,sourceRef:typeof r.sourceRef==='string'?r.sourceRef:r.sourceRef?.sourceId??null,grantId:r.grantId??null,families:r.families??[],taskStatus:'not an executable museum feature method'}))]));
  const stamp={edition,sourceRef:REF,testRefs:TEST};
  function action(id,seconds,offers,callbacks={},plan={}){
    spec.push({...stamp,id,propose:offers,precheck(o,d){const {adapterId,...decl}=d;
      need(adapterId===id&&offers(o).some(p=>isDeepStrictEqual(p,decl)),'not a current '+id+' declaration');
      return {payment:null,channel:'exclusive',duration:typeof seconds==='function'?seconds(o):seconds,...plan};},begin:yes,resolve:yes,...callbacks});}
  function infoAction(method,seconds,offers){action(method,seconds,offers,{begin:apply,resolve:apply,interrupt:apply,
    apply(ctx){need(frame===null,'nested information callback');frame=ctx;
      try{if(ctx.phase==='begin'){const {to,factIds}=ctx.attempt,args=method==='report'?{to,factIds}:{};
        const p=info.prepare({actor:ctx.actorId,opportunity:method,args});need(p.status==='pending','information declaration not prepared');pending.set(ctx.actionId,p.handle);
      }else{const h=need(pending.get(ctx.actionId),'no pending information action');pending.delete(ctx.actionId);
        const status=ctx.phase==='interrupt'?'interrupted':'completed';if(status==='completed')need(info.charge(h,{id:ctx.actionId}),'unpaid information');
        const event=info.finish(h,{status});history.push({kind:method,actor:ctx.actorId,at:clock(),actionId:ctx.actionId,event,received:method==='report'&&event.status==='resolved'?info.receive(event):null});
        need(['resolved','failed','interrupted'].includes(event.status),'unbound information operation');}
      }finally{frame=null;}}},{onInterrupt:true});}
  infoAction('observe',6,()=>[{}]);
  infoAction('investigate',o=>o.visible.at==='gallery'?300:6,o=>{
    if(o.visible.at==='gallery'&&o.now+300<=close)return [{basis:bases.get(o.actorId).investigate}];
    if(o.visible.at==='predators')return [{basis:bases.get(o.actorId).wall}];return [];});
  infoAction('report',6,o=>o.visible.people.filter(to=>to!==o.actorId&&ids.includes(to)&&identity(o.facts,to)).flatMap(to=>{
    const factIds=o.facts.filter(f=>routeFact(f)||passageFact(f)).map(f=>f.id);return factIds.length?[{to,factIds}]:[];}));

  // Defer scheduling until outside the non-reentrant Session callback. Even a
  // wait straight to midnight drains the actual intermediate actions in order.
  const inbox=[],ticks=new Set();
  function later(adapterId,delay,args={}){const t=clock()+delay;if(t<end)inbox.push({adapterId,at:t,sourceRef:spec.find(a=>a.id===adapterId).sourceRef,started:clock(),...args});}
  function world(id,sourceRef,world,apply,observes=[]){spec.push({...stamp,id,sourceRef,propose:()=>[],world,apply,observes});}
  function trip(){if(!alarm){alarm=true;later('alarm-signal',schedule.signalSeconds??6);}}
  function alert(g){const s=stages.get(g);if(s.phase==='posted'){s.phase='approaching';later('patrol-arrives',schedule.approachSeconds??18,{g});}}
  function challenge(g,target){stages.set(g,{phase:'challenging',target,trail:null});later('intercept',12,{g,target});}
  function gap(actors,reason){encounter??={at:clock(),actors,sourceRef:guards,status:'unsupported-combat-continuation',reason:'unbound guard encounter: no source-qualified turn handler; '+reason};}
  function traveled(id,from,to,hidden=false){for(const [g,s] of stages){
    if(s.phase==='challenging'&&s.target===id&&at(g)===from)s.trail=hidden?null:to;
    if(s.phase==='watching'&&at(g)===to&&!outside.includes(to)&&available(id))challenge(g,id);
  }
    if(to==='predators'||to==='fossils')alert(to+'-guard');
  }
  const walkOptions=o=>o.now+6>reserve&&o.now<close?[]:links.filter(([from,to])=>from===o.visible.at&&
    (from!=='gallery'||o.facts.some(routeFact))&&(!(from==='bay'&&to==='gallery')||o.now>=close)&&
    (from!=='predators'||o.facts.some(passageFact))&&!((from==='gallery'||to==='gallery')&&o.visible.barred)).map(([,to])=>({to}));
  function move(ctx,to){const id=ctx.actorId,from=at(id);if(locked&&[edge('bay','gallery'),edge('gallery','bay')].includes(edge(from,to)))return no('door shut before passage');
    return {ok:true,apply:true,payload:{from,to},effects:[transfer(ctx,id,to)]};}
  const onMove=(ctx,d)=>traveled(ctx.actorId,d.payload.from,d.payload.to,!!d.payload.hidden);
  function checkedMove(ctx,to,method,dc,reason){const r=checked(ctx.actorId,method,dc);if(!r.success)return {...no(reason),information:[r]};
    const d=move(ctx,to);return {...d,...(d.ok?{payload:{...d.payload,hidden:method==='evade'}}:{}),information:[r]};}
  action('walk',6,walkOptions,{resolve(ctx){return ['predators','fossils'].includes(at(ctx.actorId))?checkedMove(ctx,ctx.attempt.to,'evade',15,'still behind cover; patrol blocks crossing'):move(ctx,ctx.attempt.to);},apply:onMove});
  action('unlatch',60,o=>o.now>=close&&o.visible.caseOpen===false&&o.visible.display&&o.facts.some(routeFact)?[{basis:bases.get(o.actorId).unlatch}]:[],{
    resolve(ctx){if(opened||!onPedestal)return no('case no longer available');const r=checked(ctx.actorId,'unlatch',14);return {ok:r.success,apply:r.success,reason:'catch slipped',information:[r]};},apply(){opened=true;}});
  action('lift',6,o=>offered(o.now>=close&&o.visible.caseOpen&&o.visible.display),{resolve(ctx){return opened&&onPedestal?{ok:true,apply:true,effects:[custody(egg,'gallery',null,ctx.actorId)]}:no('already removed');},apply(){onPedestal=false;}});
  const matched=o=>o.facts.some(f=>f.subject==='green-sample'&&f.predicate==='matchesStone'&&f.value===true);
  action('break-case',6,o=>offered(o.now>=close&&o.visible.jadeCase==='closed'&&matched(o)),{sourceRef:V9,
    resolve:()=>caseBroken?no('case already broken'):apply(),apply(){caseBroken=true;alert('ore-guard');}});
  action('take-jade',6,o=>offered(o.visible.jadeCase==='broken'&&o.visible.sample&&matched(o)),{sourceRef:V9,
    resolve:ctx=>at(jade)==='ore'&&pos(jade).holder===null?{ok:true,effects:[custody(jade,'ore',null,ctx.actorId)]}:no('sample already taken')});
  for(const method of ['snatch','swap'])action(method,6,o=>offered(o.now>=close&&o.visible.display&&(method==='snatch'||o.own.state.inventory.holdingJade)),{sourceRef:pedestal,
    resolve(ctx){if(!onPedestal||method==='swap'&&pos(jade).holder!==ctx.actorId)return no('stone no longer available');
      const r=method==='swap'?checked(ctx.actorId,'swap',10):null;
      // Failure to avoid the lock still exchanges both stones.
      return {ok:true,apply:true,payload:{trip:!opened&&!r?.success},information:r?[r]:[],effects:[...(r?[custody(jade,'gallery',ctx.actorId,null)]:[]),custody(egg,'gallery',null,ctx.actorId)]};},
    apply(ctx,d){onPedestal=false;if(d.payload.trip){locked=true;trip();alert('wing-guard');}}});
  action('force-door',6,o=>offered(o.visible.barred),{sourceRef:pedestal,resolve(ctx){if(!locked)return no('already open');const r=checked(ctx.actorId,'force',20);return {ok:r.success,apply:r.success,reason:'door holds',information:[r]};},apply(){locked=false;}});
  action('climb-vent',6,o=>offered(o.now>=close&&o.visible.at==='gallery'),{sourceRef:book+'068',resolve:ctx=>checkedMove(ctx,'predators','vent',10,'did not reach vent'),apply:onMove});
  action('break-window',6,o=>offered(o.now>=close&&o.visible.pane==='intact'),{sourceRef:CARD,resolve:()=>windowBroken?no('already open'):apply(),apply(){windowBroken=true;trip();alert('wing-guard');}});
  action('jump-window',6,o=>offered(o.visible.pane==='open'),{sourceRef:fall,resolve(ctx){const damage=dice.sum(3,6);return {...move(ctx,'street'),payload:{from:'gallery',to:'street',damage},information:[{sourceRef:fall,feet:30,damage}]};},
    apply(ctx,d){onMove(ctx,d);const a=member(ctx.actorId).actor;a.hit(d.payload.damage,dice);prone.add(ctx.actorId);
      if(!able(ctx.actorId)){
        later('dropped-load',0,{target:ctx.actorId});
        if(a.dead)gap([ctx.actorId],'instant death: later corpse/custody behavior not bound');
        else if(!downTurns.has(ctx.actorId)){downTurns.add(ctx.actorId);later('death-save',6,{target:ctx.actorId});}
      }}});
  action('stand',6,o=>offered(o.visible.prone),{resolve:apply,apply:ctx=>prone.delete(ctx.actorId)});
  action('recover-egg',6,o=>offered(o.visible.looseEgg),{sourceRef:CARD,resolve(ctx){const p=pos(egg);return !onPedestal&&p.at===at(ctx.actorId)&&p.holder===null?{ok:true,effects:[custody(egg,p.at,null,ctx.actorId)]}:no('egg no longer within reach');}});
  action('pass-egg',6,o=>o.visible.holding?o.visible.people.filter(to=>ids.includes(to)&&to!==o.actorId&&identity(o.facts,to)).map(to=>({to})):[],{
    resolve(ctx){const to=ctx.attempt.to,id=ctx.actorId;return pos(egg).holder===id&&at(to)===at(id)&&available(to)&&able(to)?{ok:true,effects:[custody(egg,at(id),id,to)]}:no('handover not completed');}});
  action('receipt',12,o=>o.visible.holding&&o.visible.people.includes(receiver)&&identity(o.facts,receiver)?[{target:receiver}]:[],{
    sourceRef:book+'074',resolve(ctx){const p=pos(egg);return p.holder===ctx.actorId&&p.at===at(receiver)?{ok:true,effects:[custody(egg,p.at,ctx.actorId,receiver)]}:no('carrier and identified receiver must finish together');}});
  action('short-rest',3600,o=>offered(o.visible.at==='bay'&&o.now+3600<=close),{sourceRef:'r1/variantrule/XPHB/Short%20Rest',begin:apply,interrupt:apply,
    apply(ctx){if(ctx.phase==='begin')party.rests.begin(ctx.actorId,'short');else party.rests.abandon(ctx.actorId);}}, {rest:'short',onInterrupt:true});

  const facing=id=>[...stages].find(([g,s])=>s.phase==='challenging'&&s.target===id&&at(g)===at(id));
  action('surrender',1,o=>offered(o.visible.challenged),{sourceRef:guards,resolve:ctx=>facing(ctx.actorId)?apply():no('no guard here'),apply:ctx=>surrendered.add(ctx.actorId)});
  action('resist',6,o=>offered(o.visible.challenged),{sourceRef:guards,resolve:ctx=>facing(ctx.actorId)?apply():no('no guard here'),apply:ctx=>gap([ctx.actorId],'resistance would enter initiative')});
  action('evade',6,o=>o.visible.challenged?walkOptions(o):[],{resolve:ctx=>facing(ctx.actorId)?checkedMove(ctx,ctx.attempt.to,'evade',15,'still in sight'):no('guard no longer present'),apply:onMove});
  // Source-native death saves on the same six-second personal cadence. A
  // downed bearer is not frozen for the remaining hours of the scene.
  const lifeState=a=>({hp:a.hp,dead:a.dead,stable:a.stable,successes:a.successes,failures:a.failures});
  world('death-save',life,()=>({ok:true,apply:true}),ctx=>{
    const id=ctx.attempt.target,a=member(id).actor,before=lifeState(a);
    if(a.hp>0||a.dead||a.stable){downTurns.delete(id);return;}
    a.deathSave(dice);
    if(a.stable){a.successes=0;a.failures=0;}
    history.push({kind:'death-save',sourceRef:life,actor:id,at:clock(),before,after:lifeState(a)});
    if(a.dead){downTurns.delete(id);gap([id],'death: later corpse/custody behavior not bound');}
    else if(a.stable){downTurns.delete(id);const hours=dice.die(4);
      history.push({kind:'stable-recovery-scheduled',sourceRef:life,actor:id,at:clock(),hours,due:clock()+3600*hours});
      later('stable-recovery',3600*hours,{target:id});}
    else if(a.hp>0)downTurns.delete(id);
    else later('death-save',6,{target:id});
  });
  world('stable-recovery',life,()=>({ok:true,apply:true}),ctx=>{
    const a=member(ctx.attempt.target).actor;
    if(a.hp===0&&a.stable&&!a.dead){a.hp=1;a.stable=false;a.successes=0;a.failures=0;
      history.push({kind:'stable-recovery',sourceRef:life,actor:ctx.attempt.target,at:clock(),hp:1});}
  });
  world('admission',CARD,()=>({ok:true,effects:[reading(egg,'shell','unhatched-intact'),...ids.map(id=>reading(id,'detention','free'))]}),undefined,['shell','detention']);
  world('closing',REF,ctx=>{const seen=ids.filter(id=>['gallery','ore'].includes(find(ctx.positions,id).at));return {ok:true,apply:!!seen.length,payload:{seen},interruptActors:seen,reason:'exposed at closing'};},(_ctx,d)=>gap(d.payload.seen,'exposed closing confrontation requires turns'));
  world('recipient-walk',REF,ctx=>({ok:true,effects:at(receiver)===schedule.to?[]:[transfer(ctx,receiver,schedule.to)]}));
  world('alarm-signal',CARD,ctx=>({ok:true,effects:at(receiver)==='quay'?[transfer(ctx,receiver,'annex')]:[]}));
  world('dropped-load',fall,ctx=>{const id=ctx.attempt.target;return {ok:true,effects:able(id)?[]:ctx.positions.filter(p=>p.holder===id).map(p=>custody(p.id,p.at,id,null))};});
  const seenAt=z=>ids.find(id=>at(id)===z&&available(id))??null;
  function watch(g,z,target=null){const seen=target??(!outside.includes(z)&&seenAt(z));
    if(seen)challenge(g,seen);else stages.set(g,{phase:'watching'});}
  world('patrol-arrives',guards,ctx=>{const {g,started}=ctx.attempt,to=stations[g],target=seenAt(to);
    return {ok:true,apply:true,payload:{to,target},effects:[transfer(ctx,g,to)],information:[{sourceRef:guards,guard:g,target,travelSeconds:ctx.now-started}]};},(ctx,d)=>watch(ctx.attempt.g,d.payload.to,d.payload.target));
  world('intercept',guards,ctx=>{const {g,target,started}=ctx.attempt,s=stages.get(g),z=at(g);
    if(s.phase!=='challenging'||s.target!==target)return yes();
    const here=z===at(target)&&!detained.has(target);
    const mode=here?(surrendered.has(target)||!able(target)?'custody':'combat'):s.trail?'follow':'lost';
    const effects=mode==='follow'?[transfer(ctx,g,s.trail)]:mode==='custody'?[reading(target,'detention','detained'),...ctx.positions.filter(p=>p.holder===target).map(p=>custody(p.id,z,target,g))]:[];
    return {ok:true,apply:true,payload:{mode,to:s.trail??z},effects,information:[{sourceRef:guards,guard:g,target,mode,seconds:ctx.now-started}],interruptActors:here?[target]:[],reason:'guard intercept'};},(ctx,d)=>{
    const {g,target}=ctx.attempt,{mode,to}=d.payload;
    if(mode==='combat')gap([target],'contact with an able non-surrendering individual');
    else if(mode==='custody'){detained.add(target);stages.set(g,{phase:'escorting',target});later('escort',12,{g,target});}
    else watch(g,to,mode==='follow'&&at(target)===to&&!detained.has(target)?target:null);
  },['detention']);
  world('escort',guards,ctx=>{const {g,target}=ctx.attempt;need(detained.has(target)&&at(g)===at(target),'lost escort custody');
    return {ok:true,apply:true,effects:[transfer(ctx,target,'watch'),transfer(ctx,g,'watch')]};},ctx=>stages.set(ctx.attempt.g,{phase:'at-watch'}));

  const timed=(at,adapterId,sourceRef)=>{worldEvents.push({at,adapterId,sourceRef});ticks.add(at);};
  timed(0,'admission',CARD);timed(close,'closing',REF);
  if(schedule.at!=null&&schedule.at<end)timed(schedule.at,'recipient-walk',REF);
  const actors=party.actors.map(a=>({id:a.id,identity:a.identity,zone:'gallery',io:{...a.io,snapshot:()=>wire(a.io.snapshot()),finishRest(req){
    if(req.expectedVersion!==a.io.snapshot().version)return {ok:false};const period=party.rests.finish(a.id);if(period.status!=='finished')return {ok:false};
    const r=party.rests.apply(period.recovery);if(r.status!=='applied')return {ok:false};return {ok:true,recovery:r.event.recoveryEvidence,completionEvent:r.event};}}}));
  session=new AdventureSession({actors,entities:[{kind:'item',id:egg,zone:'gallery'},{kind:'item',id:jade,zone:'ore'},{kind:'passenger',id:receiver,zone:schedule.start},...Object.keys(stations).map(id=>({kind:'passenger',id,zone:id+'-post'}))],
    zones:[...new Set([...edges.flat(),'approach'])].map(id=>({id,sourceRef:REF})),edges:edges.map(([from,to])=>({id:edge(from,to),from,to,sourceRef:REF})),
    deadline:{at:end,sourceRef:CARD},adapters:spec,worldEvents,sourceSnapshot:party.sourceSnapshot,verification:{sourceRef:CARD,times:{midnight:end}},
    predicates:[{id:'received',kind:'delivery',entityId:egg,recipient:receiver,before:end,sourceRef:CARD}],objectives:[{id:'handoff',kind:'all',predicates:['received'],sourceRef:CARD}],
    briefing:{reserve,close,end,possibleBerths:['quay','annex'],goal:'Box the intact egg with the badged receiver before midnight. No companion detained.'},knowledgeView:id=>info.projectDecision(id).facts,
    geometry:{sense({actorId,positions}){const me=find(positions,actorId),p=find(positions,egg),z=me.at,gallery=z==='gallery';return {at:z,people:localIds(actorId,positions),
      caseOpen:gallery?opened:null,display:gallery&&onPedestal,barred:['gallery','bay'].includes(z)&&locked,pane:gallery?(windowBroken?'open':'intact'):null,
      jadeCase:z==='ore'?(caseBroken?'broken':'closed'):null,sample:z==='ore'&&find(positions,jade).holder===null&&find(positions,jade).at===z,
      looseEgg:!onPedestal&&p.at===z&&p.holder===null,holding:p.holder===actorId,prone:prone.has(actorId),challenged:!!facing(actorId),detained:detained.has(actorId)};}}});
  session.advanceTo(0);ticks.delete(0);
  const initial=Object.fromEntries(ids.map(id=>[id,wire(snapshot(id).state)]));
  const stopped=()=>!!encounter||!session.assessment().scorable||clock()===end;
  function view(id){const v=session.view(id),busy=(occupied.get(id)??0)>clock();return {...v,attempts:stopped()||busy||!available(id)?[]:v.attempts.filter(a=>!prone.has(id)||['stand','surrender','resist','pass-egg'].includes(a.adapterId)),represented:structuredClone(candidates.get(id))};}
  function wait(t){need(Number.isSafeInteger(t)&&t>=clock()&&t<=end,'invalid wait');
    while(!stopped()){
      for(const w of inbox.splice(0)){session.schedule(w);ticks.add(w.at);}
      const b=Math.min(t,...[...ticks].filter(n=>n>=clock()),...[...occupied.values()].filter(n=>n>clock()));
      ticks.delete(b);session.advanceTo(b);if(clock()===t&&!inbox.length)break;
    }return clock();}
  function start(id,d){need(view(id).attempts.some(a=>isDeepStrictEqual(a,d)),'not on current personal menu');const [q]=session.quotes(id,d);need(q,'no current quote');session.start(q);
    occupied.set(id,clock()+q.occupancy);return Math.min(end,clock()+q.duration);}
  const player=Object.freeze({ids:Object.freeze([...ids]),now:clock,view,start,wait,stopped});
  function result(){const assessment=session.assessment(),complete=clock()===end&&!encounter&&assessment.scorable;
    const participants=ids.map(id=>({id,selection:member(id).selection,position:pos(id),detained:detained.has(id),outsideAtEvaluation:complete?able(id)&&outside.includes(at(id)):null,state:wire(snapshot(id).state)}));
    const held=pos(egg),handoff=session.outcome()[0],coverageGaps=[...party.gaps].map(x=>JSON.parse(x));
    coverageGaps.push(...['no combat turn binding for split rooms, patrols, shared time and custody','no full patrol rotation, backup, city chase, watch release or Influence','no thieves-tool custody/lockpicking, pass cards, statue/net encounters or whole-map geometry','no egg pulses, subsequent damage while dying, healing/Help rescue, dead-body patrol behavior, bag or feature/advantage/check-floor census','bounded incident scripts, not a ranking or strategy search'].map(reason=>({sourceRef:REF,reason})));if(encounter)coverageGaps.push(encounter);
    return {card:'1C',purpose:'regression-scope',publishable:false,ranking_eligible:false,edition,nativeEdition:card.native,sourceSnapshot:party.sourceSnapshot,seed,condition,assumptions,authoritySchedule:schedule,at:clock(),deadline:end,assessment,encounter,initial,participants,object:held,recipient:pos(receiver),alarm,locked,jade:pos(jade),guards:Object.fromEntries([...stages].map(([g,s])=>[g,{...s,position:pos(g)}])),shell:held.holder===receiver?'boxed':clock()===end?'hatched':'unhatched-intact',
      goals:evaluateObjectives(session,bound),observedHandoff:handoff.delivered.includes(egg),
      // Compatibility diagnostic ONLY for the old four-person quiet route.
      diagnostic:complete?{intactHandoff:handoff.value&&held.holder===receiver,everyoneOut:participants.every(p=>p.outsideAtEvaluation),detentionAssessed:false,routeCompleted:!!handoff.value&&held.holder===receiver&&participants.every(p=>p.outsideAtEvaluation)}:null,
      checks,information:history,events:session.audit().map(({before,after,...e})=>e),rests:party.rests.history(),coverageGaps,sourceCandidates:Object.fromEntries(candidates)};}
  return {player,result};
}
if(process.argv[1]&&pathToFileURL(resolve(process.argv[1])).href===import.meta.url){
  const {values}=parseArgs({options:{seed:{type:'string',default:'924'},condition:{type:'string',default:'gala'},route:{type:'string',default:'quiet'}}});
  const trial=openMuseum({seed:Number(values.seed),condition:values.condition});play(trial.player,{route:values.route});console.log(JSON.stringify(trial.result()));
}
