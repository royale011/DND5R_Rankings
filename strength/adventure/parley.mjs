// 裁判入口。策略只拿本席的观察，不拿 NPC 工作表、骰子或结算器。
import {readFileSync} from 'node:fs';
import {openParty} from './party_source.mjs';
import {Dice} from './native.mjs';
import {AdventureSession} from './session_core.mjs';
import {createCastingInventory} from './casting_inventory.mjs';
import {createInformationState,createInformationResolver} from './information.mjs';
import {cardContract} from './card_contracts.mjs';
import {evaluateObjectives} from './objectives.mjs';

const json=name=>JSON.parse(readFileSync(new URL(name,import.meta.url)));
const evidence=json('./parley-rules.json'),{lockSkill}=json('./parley-origin.json');
const ref=k=>evidence.rules[k].ref.sourceId, PROJECT='P2:4B-two-embassies-v1';
const ids=['Wizard','Bard','Rogue','Sorcerer'], T='trade-authority', H='hostage-authority', G='warden', M='marshal';
const roster=['Iri','Fen'], posts={[T]:'river-watch',[H]:'grove-watch'}, sites={[T]:'market',[H]:'yard'};
const bonds={[T]:'toll-bond',[H]:'asylum-writ'}, goals={[T]:'trade',[H]:'release'};
const hour=3600, day=86400, dawn=8*hour+60;
export const times=Object.freeze({dawn,'trade-window':dawn+1800,second:dawn+5400,'hostage-window':dawn+9000,'next-day':dawn+day,end:dawn+day+180});
const contract=cardContract('4B');
const need=(v,m)=>{if(!v)throw Error(m);}, yes=()=>({ok:true}), mutate=()=>({ok:true,apply:true});
const read=(subject,field,value)=>({kind:'observed',subject,field,value});
const fields=(d,...allowed)=>need(Object.keys(d).every(k=>allowed.includes(k)),'unbound field');
const plan=(duration=6,extra={})=>({channel:'exclusive',duration,payment:null,...extra});
const pairs=[['camp','market',120],['market','yard',180],['yard','cell',10],['yard','refuge',60],['yard','infirmary',600],['yard','outside',60],['market','outside',60],['outside','infirmary',600]];
const edges=pairs.flatMap(([a,b,feet])=>[[a,b],[b,a]].map(([from,to])=>({id:from+'>'+to,from,to,feet,sourceRef:PROJECT})));
const edge=(a,b)=>edges.find(e=>e.from===a&&e.to===b);
const truceModes=['keep','expires','withdraw','limited','missed'];
const options={office:['delegate','principal','claimant','limited','revoked','expires'],release:['honor','renege'],night:['quiet','alarm'],border:['clear','incursion','outside'],brief:['lock','exchange'],attitude:['indifferent','friendly','hostile'],tradeTruce:truceModes,hostageTruce:truceModes};
function scenario(input){
  fields(input,...Object.keys(options),'seed');const cfg={seed:1,...input};
  for(const [k,allowed] of Object.entries(options)){cfg[k]??=allowed[0];need(allowed.includes(cfg[k]),'unreviewed '+k);}
  need(Number.isSafeInteger(cfg.seed),'invalid seed');return cfg;
}

export function openParley(input={}){
  const cfg=scenario(input),dice=new Dice(cfg.seed),notes=[],windows=new Map();
  let session,party,info,permit=null;
  const now=()=>session?.now??0, pos=id=>session.position(id).at, holder=id=>session.position(id).holder;
  const member=id=>party.actors.find(m=>m.id===id), facts=id=>ids.includes(id)?info.projectDecision(id).facts:[];
  const note=(kind,d)=>notes.push({at:now(),kind,...structuredClone(d)});
  const inventory=createCastingInventory({actors:ids.map(id=>({id,hands:2,canSpeak:true,sourceRef:PROJECT})),
    clock:now,locate:()=> 'camp',withinReach:()=>false,accepts:()=>false,
    items:[{kind:'spellbook',id:'field-book',owner:'Wizard',holder:'Wizard',sourceRef:PROJECT},
      {kind:'plain',id:'tools',uid:"Thieves' Tools|XPHB",holder:'Rogue',held:true,sourceRef:ref('tools')}]});
  party=openParty({clock:now,dice,members:ids.map(id=>({id,pick:`${id}:17:0:0:0:0`,inventory:inventory.forActor(id),lastLongRestFinished:null,
    ...(id==='Wizard'?{scribing:{bookId:'field-book',workZone:'camp',sourceRef:PROJECT}}:{})})),createInformationState,
    bindInformation:state=>info=createInformationResolver({state,opportunities:[{id:'observe',method:'observe',label:'现场取得的见闻'}],adapters:{now,
      quote:r=>({ok:permit?.id===r.actor,token:{id:permit?.key}}),
      pay:({request,token,reservation})=>({ok:permit?.id===request.actor&&permit.key===token.id&&token.id===reservation.id,costs:[]}),
      time:(_r,pay)=>permit&&pay({id:permit.key})?{status:'completed'}:{status:'denied'},
      geometry:r=>({ok:permit?.id===r.actor&&r.op==='observe',scope:PROJECT,senses:['hearing','sight']}),perceive:()=>({observations:[permit.fact]})}})});
  function observe(ctx,subject,predicate,value){
    permit={id:ctx.actorId,key:ctx.actionId,fact:{subject,predicate,value,sense:'hearing'}};
    try{need(info.resolve({actor:ctx.actorId,opportunity:'observe',args:{}}).status==='resolved','missing local observation');}finally{permit=null;}
  }
  const origins={[T]:'market',[H]:'yard',[M]:cfg.office==='claimant'?'outside':'market',claimant:'market',[G]:'yard',inspector:'market',
    [posts[T]]:cfg.tradeTruce==='missed'?'outside':'market',[posts[H]]:cfg.hostageTruce==='missed'?'outside':'yard',intruder:'outside'};
  const npcs=Object.entries(origins).map(([id,zone])=>({id,role:'npc',identity:id,zone,io:{snapshot:()=>({version:0,state:{hp:12,dead:false,incapacitated:false,speed:30}})}}));
  const entities=[...roster.map(id=>({kind:'passenger',id,zone:'cell'})),...Object.values(bonds).map(id=>({kind:'item',id,zone:'camp'})),{kind:'item',id:'cell-key',holder:G}];
  const all=[...ids,...Object.keys(origins)], occupied=new Map(), transit=new Set(), reservations=new Set(), wakes=new Set();
  const adapters=[],initialEvents=[],pending=[],jobs=[];
  const stamp={sourceRef:PROJECT,edition:'4B-parley-v2',testRefs:['tests/adventure_parley.mjs']};
  function action(id,body,sourceRef=PROJECT){adapters.push({...stamp,sourceRef,id,propose:()=>[],begin:yes,...body});}
  function event(at,adapterId,details={}){if(at<times.end)(session?pending:initialEvents).push({at,adapterId,sourceRef:PROJECT,...details});}
  function job(id,op,d={},at=now()){if(at<times.end)jobs.push({id,op,d,at});}
  const here=(a,b)=>!transit.has(a)&&!transit.has(b)&&pos(a)===pos(b);
  function arrive(ctx,to,roots){const from=pos(roots[0]);return {kind:'transfer',mode:'movement',edgeId:edge(from,to).id,from,to,ids:roots,capacity:roots.length,
    loads:ctx.positions.filter(p=>roots.includes(p.id)||roots.includes(p.holder)).map(p=>({id:p.id,units:roots.includes(p.id)?1:0}))};}
  const custody=(id,fromHolder,toHolder)=>({kind:'custody',entityId:id,fromHolder,toHolder,at:pos(id)});

  let locked=true,door=false,guardDuty=true,commission=null;
  const barriers=new Set(), orders=new Map(), received=new Map(), failed=new Map();
  const armed=new Set(Object.values(posts)), inspected=new Map();
  const truceMode=id=>id===T?cfg.tradeTruce:cfg.hostageTruce;
  const safe=z=>![...armed,'intruder'].some(id=>pos(id)===z);
  const guarded=()=>pos(G)==='yard'&&guardDuty;
  const canEnter=()=>!locked&&door&&!guarded();
  const released=(person,to)=>to==='refuge'&&roster.every(p=>p===person||pos(p)==='refuge');
  function check(id,skill,dc,attitude='indifferent'){
    const m=member(id),a=m.actor,p=a.p;
    let adv=!!p.adv[skill]||attitude==='friendly',floor=p.floor[skill],modifier=p.mod[skill];
    if(skill==='Sleight of Hand'){
      need(lockSkill.selection===m.selection&&p.mod.Tools===p.stat[1]+p.pb&&lockSkill.trained,'unbound lock check');
      modifier=p.stat[1]+p.pb*(1+Number(lockSkill.expertise));
      adv=true; // Already proficient with the actual tools AND this skill; no second PB.
      floor=p.floor.Tools; // Reliable Talent applies to this tool-proficient check.
    }
    const dis=attitude==='hostile',faces=[dice.die(20)];if(adv!==dis)faces.push(dice.die(20));
    need(Number.isFinite(floor)&&Number.isFinite(modifier),'unbound check');
    const total=Math.max(floor,(dis&&!adv?Math.min:Math.max)(...faces))+modifier-2*a.exhaust;
    return {skill,dc,attitude,faces,modifier,floor,total,passed:total>=dc,source:m.selection};
  }
  function audience(target){return target===T?now()>=dawn&&now()<times['trade-window']:target===H?now()>=times.second&&now()<times['hostage-window']:now()>=dawn;}
  function addressed(id,target){return here(id,target)&&audience(target)&&inventory.forActor(id).read().canSpeak;}
  action('consult',{precheck(o,d){fields(d,'adapterId');need(pos(o.actorId)==='camp'&&now()+6<dawn,'clerk has left');return plan();},resolve:mutate,
    apply(ctx){observe(ctx,'clerk','account',cfg.brief==='lock'?'A single mundane lock closes the cell; the two named captives can walk.':'Each embassy accepts its own surety; neither bond promises the other power’s performance.');}});
  action('ask-terms',{precheck(o,d){fields(d,'adapterId','target');need([T,H].includes(d.target)&&addressed(o.actorId,d.target),'no local audience');return plan();},
    resolve:ctx=>addressed(ctx.actorId,ctx.attempt.target)?mutate():{ok:false,reason:'audience ended'},apply(ctx){const t=ctx.attempt.target;observe(ctx,t,'terms',bonds[t]);}});
  action('take-bond',{precheck(o,d){fields(d,'adapterId','item');need(Object.values(bonds).includes(d.item)&&pos(d.item)===pos(o.actorId)&&holder(d.item)===null,'no such bond here');return plan();},
    resolve:({actorId:id,attempt:{item}})=>holder(item)===null?{ok:true,effects:[custody(item,null,id)]}:{ok:false,reason:'bond already taken'}});
  action('offer-bond',{precheck(o,d){fields(d,'adapterId','target');need([T,H].includes(d.target)&&addressed(o.actorId,d.target)&&holder(bonds[d.target])===o.actorId,'actual bond and recipient required');return plan();},
    resolve:({actorId:id,attempt:{target:t}})=>addressed(id,t)&&holder(bonds[t])===id?{ok:true,effects:[custody(bonds[t],id,t)]}:{ok:false,reason:'missed exchange'}});
  function retryKey(id,{target,request,approach}){return [id,target,request,approach,bonds[target]&&holder(bonds[target])===target].join(':');}
  action('urge',{precheck(o,d){fields(d,'adapterId','target','request','approach');const {target:t,request:r,approach:a}=d;
    need([T,H,G].includes(t)&&addressed(o.actorId,t)&&((t===G&&r==='fetch-medicine')||(t!==G&&[goals[t],'ceasefire'].includes(r)))&&['persuade','threaten'].includes(a),'no such request or audience');
    need((failed.get(retryKey(o.actorId,d))??0)<=now(),'same urging must wait');return plan();},
    resolve({actorId:id,attempt:{target:t,approach:a}}){if(!addressed(id,t))return {ok:false,reason:'audience ended'};
      const disposition=a==='threaten'?'unwilling':t===G||holder(bonds[t])===t?'willing':'hesitant';
      const roll=disposition==='hesitant'?check(id,'Persuasion',Math.max(15,t===T?16:14),cfg.attitude):null;
      return {ok:true,apply:true,payload:{disposition,check:roll,accepted:roll?.passed??(disposition==='willing')}};},
    apply(ctx,{payload:p}){const {target:t,request:r}=ctx.attempt;note('reply',{actor:ctx.actorId,target:t,request:r,...p});observe(ctx,t,r,p.accepted?'agrees':'declines');
      if(!p.accepted){if(p.check)failed.set(retryKey(ctx.actorId,ctx.attempt),now()+day);return;}
      if(t===G)job(G,'walk',{to:'infirmary'});else job(t,'issue',{request:r});}},ref('influence'));

  // The same lanes, custody ledger and door apply to the warden and PCs.
  // Reserve the individual walker, not the whole roster or a rescue flag.
  function passage(id,to,person){const from=pos(id);
    if((from==='cell'||to==='cell')&&!canEnter())return false;
    if(!person)return true;
    return roster.includes(person)&&pos(person)===from&&!guarded()&&(id!==G||!guardDuty)&&
      ((from==='cell'&&to==='yard')||(from==='yard'&&to==='refuge'));
  }
  action('walk',{precheck(o,d){fields(d,'adapterId','to','person');const id=o.actorId,e=edge(pos(id),d.to);need(e,'not adjacent');
    need(passage(id,d.to,d.person)&&!reservations.has(d.person),'guard, closed door or unavailable captive');
    if(ids.includes(id))need(now()>=dawn,'embassy roads open at dawn');
    const speed=ids.includes(id)?member(id).actor.p.speed-5*member(id).actor.exhaust:30;
    need(speed>0,'no walking speed');return plan(Math.ceil(6*e.feet/Math.min(speed,d.person?30:Infinity)),{onInterrupt:true});},
    begin:mutate,interrupt:mutate,observes:['custody'],resolve(ctx){const {to,person}=ctx.attempt,moved=passage(ctx.actorId,to,person);
      const effects=moved?[arrive(ctx,to,[ctx.actorId,...(person?[person]:[])])]:[];
      if(moved&&person&&released(person,to))effects.push(read('hostage','custody','released'));
      return {ok:true,apply:true,effects,payload:{moved}};},
    apply(ctx,d){const {actorId:id,attempt:{person,to}}=ctx;
      if(ctx.phase==='begin'){transit.add(id);if(person)reservations.add(person);return;}
      transit.delete(id);if(person)reservations.delete(person);
      if(ctx.phase!=='resolve'||!d.payload.moved)return;
      if(id===G&&to==='infirmary')job(G,'walk',{to:'yard'},now()+600);
      if(id==='inspector')job(id,'inspect');
    }});
  const accessible=id=>pos(id)==='yard'&&(id===G?!guardDuty:!guarded());
  action('unlock',{precheck(o,d){fields(d,'adapterId','method');const id=o.actorId;need(pos(id)==='yard'&&locked,'no locked door here');
    if(d.method==='knock'){
      const g=member(id)?.sourceInventory.find(g=>g.resource==='Knock'&&g.families?.includes('slot'));
      need(g,'no source-qualified grant');return plan(6,{payment:{timing:'start',claim:{spell:'Knock',route:'slot',grantId:g.grantId}}});}
    need(accessible(id)&&(d.method==='key'?holder('cell-key')===id:d.method==='tools'&&inventory.inspect('tools').held&&inventory.inspect('tools').holder===id),'guard, key or tools missing');return plan();},
    resolve(ctx){const {actorId:id,attempt:{method}}=ctx;
      if(!locked||method!=='knock'&&!accessible(id))
        return {ok:true,apply:true,payload:{check:null,unlocked:false,skipped:locked?'blocked':'already-unlocked'}};
      const roll=method==='tools'?check(id,'Sleight of Hand',15):null;return {ok:true,apply:true,payload:{check:roll,unlocked:roll?.passed??true}};},
    apply(ctx,{payload:p}){note('lock',{id:ctx.actorId,method:ctx.attempt.method,ticket:ctx.actionId,...p});if(p.unlocked)locked=false;
      if(ctx.attempt.method==='knock')note('knock-sound',{rangeFt:300,source:ref('knock')});}},ref('lock'));
  action('open-door',{precheck(o,d){fields(d,'adapterId');need(accessible(o.actorId)&&!locked&&!door,'locked, guarded or already open');return plan();},
    resolve:ctx=>accessible(ctx.actorId)&&!locked?mutate():yes(),apply(){door=true;}},ref('utilize'));

  // A principal issues a specific mandate. Speech reaches a named recipient;
  // the recipient's subsequent actions have their own completion times.
  const authField='trade-authorization',full='agreed-scope-in-force',active='ceasefire-in-force';
  action('issue',{observes:['orders',authField],precheck:o=>{need([T,H].includes(o.actorId),'not a principal');return plan();},
    resolve(ctx){const id=ctx.actorId,r=ctx.attempt.request;let effects=[];
      if(r==='ceasefire')effects=[read(id,'orders',truceMode(id)==='limited'?'restricted-bank':active)];
      if(r==='trade'&&cfg.office!=='principal')effects=[read(M,authField,cfg.office==='limited'?'east-only':full)];
      return {ok:true,apply:true,effects};},
    apply(ctx,{effects}){const id=ctx.actorId,task=ctx.attempt.request,serial=ctx.actionId;
      if(task==='trade'){
        const to=cfg.office==='principal'?T:M;
        commission=to===M?{serial,to,scope:effects[0].value}:null;
        job(id,'deliver',{task,to,serial});
        if(cfg.office==='expires')event(now()+17,'expire-commission',{serial});
        if(cfg.office==='revoked')job(T,'revoke',{serial},now()+11);
      }else if(task==='release'){
        job(id,'deliver',{task,to:G,serial});
        if(cfg.release==='renege')job(H,'countermand',{serial});
      }else{
        orders.set(id,{serial,scope:effects[0].value});job(id,'deliver',{task,to:posts[id],serial});
        if(truceMode(id)==='expires')event(times['next-day'],'end-order',{id,serial});
        if(truceMode(id)==='withdraw')job(id,'withdraw',{serial},times['next-day']+60);
      }
    }});
  function endCommission(ctx,value){return commission?.serial===ctx.attempt.serial?{ok:true,apply:true,effects:[read(M,authField,value)]}:yes();}
  action('expire-commission',{observes:[authField],world:ctx=>endCommission(ctx,'expired'),apply(){commission=null;}});
  action('revoke',{observes:[authField],precheck:()=>plan(),resolve:ctx=>endCommission(ctx,'revoked'),apply(){commission=null;}});
  function endOrder(id,serial,value){return orders.get(id)?.serial===serial?{ok:true,apply:true,effects:[read(id,'orders',value)]}:yes();}
  function cancelOrder(id){orders.delete(id);job(posts[id],'resume-watch');}
  action('end-order',{observes:['orders'],world:ctx=>endOrder(ctx.attempt.id,ctx.attempt.serial,'expired'),apply:ctx=>cancelOrder(ctx.attempt.id)});
  action('withdraw',{observes:['orders'],precheck:()=>plan(),resolve:ctx=>endOrder(ctx.actorId,ctx.attempt.serial,'withdrawn'),apply:ctx=>cancelOrder(ctx.actorId)});
  action('resume-watch',{observes:['inspection'],precheck:()=>plan(),resolve(ctx){const z=pos(ctx.actorId);
    const invalidated=inspected.has('yard')&&inspected.get(z)===true;
    return {ok:true,apply:true,effects:invalidated?[read('protected-area','inspection','danger-after-inspection')]:[]};},apply:ctx=>armed.add(ctx.actorId)});
  action('deliver',{precheck:()=>plan(),resolve(ctx){const {task,to,serial}=ctx.attempt;
    return {ok:true,apply:true,payload:{task,to,serial,received:here(ctx.actorId,to)}};},apply(ctx,{payload:p}){
    note('delivery',{from:ctx.actorId,...p});
    if(!p.received){
      // Overhearing an order addressed to the absent marshal doesn't transfer the named commission.
      if(p.task==='trade'&&cfg.office==='claimant'&&here(ctx.actorId,'claimant'))liftBoth('claimant',p.serial);
      return;
    }
    received.set(p.to+':'+p.task,{issuer:ctx.actorId,serial:p.serial});
    if(p.task==='trade')liftBoth(p.to,p.serial);
    else if(p.task==='ceasefire')job(p.to,'stand-down',{serial:p.serial});
    else job(G,'stand-aside',{serial:p.serial});
  }});
  function liftBoth(id,serial){for(const gate of ['east','west'])job(id,'lift',{gate,serial});}
  action('lift',{precheck:()=>plan(),observes:['access'],resolve(ctx){const id=ctx.actorId,{gate,serial}=ctx.attempt;
    if(pos(id)!=='market'||barriers.has(gate))return yes();
    if(id!=='claimant'&&received.get(id+':trade')?.serial!==serial)return yes();
    if(id===M&&!(commission?.serial===serial&&commission.to===id&&(commission.scope===full||gate==='east')))return yes();
    return {ok:true,apply:true,effects:[read('trade-road','access',barriers.size===1?'agreed-scope':gate+'-only')]};},apply:ctx=>barriers.add(ctx.attempt.gate)});
  action('stand-down',{precheck:()=>plan(),resolve(ctx){const id=ctx.actorId,r=received.get(id+':ceasefire'),o=orders.get(r?.issuer);
    return r&&posts[r.issuer]===id&&o?.serial===ctx.attempt.serial&&o.scope===active?mutate():yes();},apply:ctx=>armed.delete(ctx.actorId)});
  const releaseReceived=serial=>received.get(G+':release')?.serial===serial;
  action('countermand',{precheck:()=>plan(),resolve:ctx=>releaseReceived(ctx.attempt.serial)&&here(H,G)?mutate():yes(),apply(){
    note('countermand',{by:H,receivedBy:G});received.delete(G+':release');guardDuty=true;}});
  action('stand-aside',{precheck:()=>plan(),resolve:ctx=>releaseReceived(ctx.attempt.serial)?mutate():yes(),apply(){
    guardDuty=false;
  }});
  // A received order survives a competing errand. Recheck each leg on site,
  // including any rescue already in progress. Never use a prequeued empty
  // return leg to skip the stay at the infirmary.
  function nextEscort(){
    if(guardDuty||!received.has(G+':release')||occupied.has(G))return;
    const at=pos(G);
    if(at==='infirmary')return; // its own timed return is already scheduled
    const waiting=z=>roster.find(p=>pos(p)===z&&!reservations.has(p));
    if(at==='refuge')return {op:'walk',d:{to:'yard'}};
    if(at==='cell'){
      const person=waiting('cell');
      return {op:'walk',d:{to:'yard',...(person?{person}:{})}};
    }
    if(at!=='yard')return;
    const person=waiting('yard');
    if(person)return {op:'walk',d:{to:'refuge',person}};
    if(!waiting('cell'))return;
    if(locked)return {op:'unlock',d:{method:'key'}};
    if(!door)return {op:'open-door',d:{}};
    return {op:'walk',d:{to:'cell'}};
  }
  action('patrol-hour',{world:mutate,apply(){for(const [id,watch] of Object.entries(posts))if(armed.has(watch)&&pos(watch)==='outside')job(watch,'walk',{to:sites[id]});
    if(cfg.border!=='clear')job('intruder','walk',{to:cfg.border==='incursion'?'yard':'infirmary'});}});
  action('inspect',{observes:['inspection'],precheck:o=>{need(o.actorId==='inspector'&&now()>=times['next-day'],'wrong inspection');return plan();},
    resolve(ctx){const z=pos(ctx.actorId),clear=safe(z);let effects=[];
      if(z==='yard'&&inspected.has('market'))effects=[read('protected-area','inspection',clear&&inspected.get('market')&&safe('market')?'safe-agreed-scope':'danger-in-scope')];
      return {ok:true,apply:true,payload:{z,clear},effects};},apply(ctx,{payload:{z,clear}}){inspected.set(z,clear);note('inspection',{sector:z,clear});if(z==='market')job(ctx.actorId,'walk',{to:'yard'});}});
  action('baseline',{observes:['access','orders','custody','inspection',authField],world:()=>({ok:true,effects:[read('trade-road','access','barred'),read('hostage','custody','detained'),
    read('protected-area','inspection','not-inspected'),...[T,H].map(id=>read(id,'orders','none')),...all.map(id=>read(id,authField,'none'))]})});
  event(0,'baseline');event(times['next-day']-60,'patrol-hour');job('inspector','inspect',{},times['next-day']);

  function applyRecovery(id,receipt){if(receipt){const r=party.rests.apply(receipt);need(r.status==='applied','rest IO refused');windows.set(id,r.event);}}
  for(const kind of ['short','long'])action(kind+'-rest',{precheck(o,d){fields(d,'adapterId');const id=o.actorId,s=party.rests.state(id);
    need(['camp','market','refuge'].includes(pos(id))&&!s.active,'no restful site');const interrupted=kind==='long'&&s.paused;
    need(!s.paused||interrupted,'abandon or resume prior long rest');need(kind!=='long'||interrupted||s.lastLongRestFinished===null||now()>=s.lastLongRestFinished+16*hour,'too soon to start long rest');
    const duration=interrupted?Math.max(8*hour+interrupted.interruptions*hour-interrupted.rested,6*hour-interrupted.slept):kind==='long'?8*hour:hour;
    return plan(duration,{resume:!!interrupted,onInterrupt:true});},begin:mutate,interrupt:mutate,resolve:mutate,
    apply(ctx){const id=ctx.actorId;if(ctx.phase==='begin'){if(ctx.plan.resume)party.rests.resume(id);else party.rests.begin(id,kind);}
      else if(ctx.phase==='interrupt'){if(ctx.reason==='initiative')applyRecovery(id,party.rests.interrupt(id,{kind:'initiative',sourceRef:PROJECT}));else party.rests.abandon(id);}
      else {const r=party.rests.finish(id);need(r.status==='finished','rest incomplete');applyRecovery(id,r.recovery);}}},ref(kind));
  let lastAlarm=null;
  action('alarm',{world:()=>({ok:true,apply:true,interruptActors:ids,reason:'initiative'}),apply(){lastAlarm=now();for(const id of ids){
    occupied.delete(id);note('initiative',{id,face:dice.die(20),modifier:member(id).actor.p.stat[1]});}}});
  if(cfg.night==='alarm')event(600,'alarm');

  const publicOps=new Set(['consult','ask-terms','take-bond','offer-bond','urge','walk','unlock','open-door','short-rest','long-rest']);
  function visible(id){const z=pos(id);return {zone:z,exits:edges.filter(e=>e.from===z).map(e=>e.to),
    people:[...Object.keys(origins),...roster].filter(k=>here(id,k)&&!reservations.has(k)),items:Object.values(bonds).filter(k=>pos(k)===z).map(k=>({id:k,holder:holder(k)})),
    ...(z==='yard'||z==='cell'?{locked,doorOpen:door,guardOnDuty:guarded()}:{}),...(z==='market'?{openGates:[...barriers]}:{})};}
  session=new AdventureSession({actors:[...party.actors.map(({id,io,identity})=>({id,identity,io,zone:'camp'})),...npcs],entities,adapters,edges,
    zones:[...new Set(edges.map(e=>e.from))].map(id=>({id,sourceRef:PROJECT})),sourceSnapshot:party.sourceSnapshot,verification:{sourceRef:PROJECT,times,groups:{captives:roster}},
    deadline:{at:times.end,sourceRef:PROJECT},briefing:{times,roster,sites,bonds,mission:'解除两处路障、释放名册上的人，并保持市场及院落次日安全。'},
    knowledgeView:facts,geometry:{sense:({actorId})=>visible(actorId)},worldEvents:initialEvents});inventory.bindSession(session);

  function start(id,q){const key=session.start(q),due=now()+q.duration;windows.delete(id);occupied.set(id,due);wakes.add(due);return {key,due};}
  function pump(){
    for(const [id,at] of occupied)if(at<=now())occupied.delete(id);
    for(const w of pending.splice(0)){session.schedule(w);wakes.add(w.at);}
    function dispatch(j){
      if((j.op==='walk'&&(!edge(pos(j.id),j.d.to)||!passage(j.id,j.d.to,j.d.person)||reservations.has(j.d.person)))||
        (j.op==='open-door'&&(!accessible(j.id)||locked||door))||(j.op==='unlock'&&(!accessible(j.id)||!locked))){note('obsolete-task',j);return;}
      const [q]=session.quotes(j.id,{adapterId:j.op,...j.d});start(j.id,q);
    }
    for(let i=0;i<jobs.length;){
      const j=jobs[i];
      if(j.at>now()||occupied.has(j.id)){i++;continue;}
      jobs.splice(i,1);
      dispatch(j);
    }
    // Previously promised errands get their turn first.
    const escort=nextEscort();
    if(escort)dispatch({id:G,at:now(),...escort});
    need(!session.assessment().executionFaults.length,'episode fault: '+JSON.stringify(session.assessment()));
  }
  for(const w of initialEvents)wakes.add(w.at);
  function advance(to,stopOnAlarm=false){need(Number.isSafeInteger(to)&&now()<=to&&to<=times.end,'invalid episode time');
    const priorAlarm=lastAlarm;
    do{const next=Math.min(to,...wakes,...jobs.map(j=>j.at).filter(at=>at>now()));session.advanceTo(next);wakes.delete(next);if(next<times.end)pump();
      if(stopOnAlarm&&lastAlarm!==priorAlarm)break;
    }while(now()<to);
    return now();}
  advance(0);
  const seats=new Map(ids.map(id=>{const tickets=new WeakSet(),m=member(id);
    return [id,Object.freeze({view(){const event=windows.get(id),a=m.access();return {...session.view(id).observation,rest:party.rests.state(id),busy:(occupied.get(id)??0)>now(),
      preparation:event?.at===now()?event.kind:null,book:a.longBook,ordinaryPrepared:a.ordinaryPrepared};},quote(d){need(publicOps.has(d.adapterId),'gap: no such player mechanism');
      const [q]=session.quotes(id,d);need(q,'no currently payable path');tickets.add(q);return q;},start(q){need(tickets.has(q),'foreign or copied ticket');tickets.delete(q);return start(id,q);},
      prepare(names){m.prepare(windows.get(id),names);windows.delete(id);note('prepared',{id,names});},abandonRest(){const s=party.rests.state(id);need(s.active||s.paused,'no rest to abandon');
        if(s.active){session.interrupt(id,'abandon',PROJECT);occupied.delete(id);}else party.rests.abandon(id);windows.delete(id);}})];}));
  function report(){const objectives=evaluateObjectives(session,contract);return {edition:'4B-parley-v2',criteria:contract.criteriaRevision.id,rankEligible:false,objectives,
    outcomes:objectives.parts.map(({id,value,witness,reasons})=>({id,status:value===null?'UNRESOLVED':'RECORDED',value,witness,reasons})),
    positions:Object.fromEntries([...all,...roster].map(id=>[id,pos(id)])),notes:structuredClone(notes),rests:party.rests.history(),
    unbound:['其他法术与强制手段、非步行转移、战斗及后续战役；不作失败记录。']};}
  return Object.freeze({seat:id=>{need(seats.has(id),'no NPC seat');return seats.get(id);},party,inventory,now,advance,audit:()=>session.audit(),ownsIO:(id,io)=>session.ownsActorIO(id,io),report});
}
