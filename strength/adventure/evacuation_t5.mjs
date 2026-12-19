// Addressed authority entry. Give each controller ONLY its own control(id).
import {readFileSync} from 'node:fs';
import {basename} from 'node:path';
import {fileURLToPath} from 'node:url';
import {createHash} from 'node:crypto';
import {AdventureSession} from './session.mjs';
import {registerOwnTurns} from './own-turn-binding.mjs';
import {cardContract} from './card_contracts.mjs';
import {evaluateObjectives} from './objectives.mjs';
import {reception} from './transport.mjs';
import {SITE,BANK,PEN,EATEN,CAMP,cell,edge,zones,links,transfer,travel,descentLength,halfway,fileFor,stepsWalked} from './evacuation_t5_geometry.mjs';
const check=(ok,m)=>{if(!ok)throw Error(m);},nat=n=>Number.isSafeInteger(n)&&n>=0;
const here=new URL('./',import.meta.url),address=basename(fileURLToPath(here));
const read=n=>readFileSync(new URL(n,here)),json=n=>JSON.parse(read(n));
const hash=b=>createHash('sha256').update(b).digest('hex');
check(hash(read('manifest.json'))===address,'invalid episode address');
for(const [n,h] of Object.entries(json('manifest.json')))check(hash(read(n))===h,'changed episode file: '+n);
const task=json('t5.json'),rules=json('evacuation_t5_sources.json');
const library=n=>import(new URL(`../${task.base}/adventure/${n}.mjs`,here));
const {openParty}=await library('party_source'),{Dice}=await library('native');
const {createCastingInventory}=await library('casting_inventory');
const {createInformationState,createInformationResolver}=await library('information');
const ref=k=>'ToFW:'+rules.path+'#'+rules.pins.find(r=>r[0]===k)[1];
const sourceRef=address+'#surveyed-T5-episode',yes=()=>({ok:true});
const ids=task.picks.map(p=>p.split(':')[0].toLowerCase());
const expected=Array.from({length:1000},(_,i)=>'column-'+String(i+1).padStart(4,'0'));
const tracks=[0,1],squads=tracks.map(i=>expected.slice(i*4,i*4+4));
const testRefs=['tests/adventure_evacuation_t5.mjs'];
const main={channel:'main',duration:6,payment:null};
const eq=(a,b)=>Object.keys(a).length===Object.keys(b).length&&Object.keys(a).every(k=>a[k]===b[k]);

export function openT5(options){return openT5Episode(options,null);}

// Authority-only opt-in for an addressed child. The child can bind a different
// route to the same opening, enrolled actors, inventory, and Session clock.
export function openT5Episode({seed=924,capacity=5,mealPolicy='dragon',doorSeconds=600,opens=true,suppresses=true,
  surveyed=true,silent=[],deaf=[],eyestalkSight=true,restAtHalf=[],blockedLandings=[],deadline=88000,
  handsBound=[],deskHearingFeet=25,deskSightUntil=null,deskUnderstandsGesture=true}={},extension){
  check(Number.isSafeInteger(seed)&&nat(capacity)&&capacity<=1000&&nat(doorSeconds)&&doorSeconds<=86400&&
    [opens,suppresses,surveyed,eyestalkSight,deskUnderstandsGesture].every(v=>typeof v==='boolean')&&['dragon','none'].includes(mealPolicy)&&
    [silent,deaf,handsBound].every(a=>Array.isArray(a)&&a.every(id=>ids.includes(id)))&&[restAtHalf,blockedLandings].every(a=>Array.isArray(a)&&a.every(id=>(extension?expected:squads.flat()).includes(id)))&&
    nat(deskHearingFeet)&&(deskSightUntil===null||nat(deskSightUntil))&&nat(deadline)&&deadline>0,'invalid T5 scenario');
  const bound=new Set(handsBound),unheard=new Set(deaf),mute=new Set(silent),rests=new Set(restAtHalf),blocked=new Set(blockedLandings),dice=new Dice(seed);
  let session,party,permit,route;
  const clock=()=>session?.now??0,at=id=>session?session.position(id).at:BANK;
  const member=id=>party.actors.find(m=>m.id===id);
  const able=id=>{const a=member(id).actor;return a.hp>0&&!a.dead&&!a.incapacitated&&!a.special.incapacitated&&!a.away;};
  const inventory=createCastingInventory({clock,locate:at,withinReach:({actorId,at:z})=>at(actorId)===z,accepts:()=>false,
    actors:ids.map(id=>({id,hands:2,canSpeak:!mute.has(id),sourceRef})),items:[{id:'book',kind:'spellbook',owner:'wizard',holder:'wizard',sourceRef},...(extension?.items??[])]});
  party=openParty({clock,dice,currentTurn:a=>session?.currentTurn(a.p.adventureActorId)??null,
    members:ids.map((id,i)=>({id,pick:task.picks[i],inventory:inventory.forActor(id),lastLongRestFinished:null,
      ...(id==='cleric'?{interventionHistory:{remainingLongRests:1,evidence:sourceRef}}:{}),
      ...(id==='warlock'?{cunningHistory:{usedSinceLastLongRest:true,sourceRef}}:{})})),
    createInformationState,bindInformation:state=>createInformationResolver({state,opportunities:[{id:'local',method:'observe',label:'Witness the local reply'}],adapters:{now:clock,
      quote:({actor})=>({ok:actor===permit?.id,token:permit?.event??null}),time:(_r,charge)=>({status:charge({id:permit.event})?'completed':'denied'}),
      pay:({request,token,reservation})=>({ok:request.actor===permit?.id&&token===permit.event&&reservation.id===token,costs:[]}),
      geometry:({actor})=>({ok:actor===permit?.id&&able(actor)&&permit.audible.includes(at(actor)),scope:at(actor),senses:['hearing']}),
      perceive:()=>({observations:[permit.fact]})}})});
  check(party.edition===task.base,'wrong party');
  // Conditional opening snapshot, NOT a cast/payment receipt.
  for(const {id,actor:a} of party.actors){a.hp-=3;if(['cleric','wizard'].includes(id)){check(a.slots[0]>0,'missing historical slot');a.slots[0]--;}}
  const lineZones=tracks.map(i=>cell(i,'line'));
  const heard=(zone,ctx,subject,predicate,value)=>{const audible=lineZones.includes(zone)?lineZones:[zone];for(const id of ids){
    if(!able(id)||!audible.includes(at(id))||unheard.has(id))continue;
    permit={id,audible,event:ctx.actionId,fact:{sense:'hearing',subject,predicate,value}};
    try{const e=party.information.resolve({actor:id,opportunity:'local',args:{}});check(e.status==='resolved','unbound hearing: '+JSON.stringify(e));}finally{permit=null;}
  }};
  const canTalk=id=>at(id)===BANK&&eyestalkSight&&!unheard.has(id)&&able(id)&&inventory.forActor(id).read().canSpeak;
  const turn=registerOwnTurns(party),adapters=[],queue=[],stops=new Set(),handles=new WeakMap();
  let phase='unasked',price=null,tried=false,speaker=null,agreement=null,debt=null,open=false,suppressed=false,openedAt=null,until=null;
  const eaten=[],refusals=new Set(),groups=[null,null],visits=new Map();
  const wake=(t,adapterId,fields={})=>{if(t<deadline)queue.push({at:t,adapterId,sourceRef,...fields});};
  const stamp=(id,k)=>({id,sourceRef:ref(k),testRefs,edition:address});
  function world(id,k,resolve,apply){adapters.push({...stamp(id,k),propose:()=>[],world:resolve,...(apply&&{apply})});}
  function action(kind,k,offers,timing,resolve,apply,extra={}){adapters.push({...stamp(kind,k),
    propose:o=>offers(o).map(p=>({kind,...p})),precheck(o,d){const {adapterId,...p}=d;
      check(this.propose(o).some(x=>eq(x,p)),'declaration no longer available');return timing(o,d);},
    begin:yes,resolve,...(apply&&{apply}),...extra});}
  const ok=(effects=[],information=[])=>({ok:true,apply:true,effects,information});
  const fail=reason=>({ok:false,reason});
  const observe=(s,field,value)=>({sourceRef:s,field,value});
  // Amount is part of the declaration. A concurrent reduction cannot change
  // the terms of an already-issued acceptance ticket or inflight response.
  const speech=(kind,visible,resolve,apply)=>action(kind,'213',o=>canTalk(o.actorId)&&visible(o)?[kind==='hail'?{}:{price}]:[],()=>main,
    ctx=>canTalk(ctx.actorId)&&(kind==='hail'||ctx.attempt.price===price)&&visible({actorId:ctx.actorId,facts:party.information.projectDecision(ctx.actorId).facts})?resolve(ctx):fail('contact or terms changed'),apply);
  const heardPrice=o=>phase==='quoted'&&o.facts.some(f=>f.subject==='Gzemnid'&&f.predicate==='price'&&f.value===price);
  speech('hail',()=>phase==='unasked',()=>ok(),ctx=>{phase='hailed';wake(ctx.now+1,'demand');});
  world('demand','213',()=>phase==='hailed'?ok([],[observe(ref('213'),'demand',500)]):fail('not hailed'),ctx=>{
    price=500;phase='quoted';heard(BANK,ctx,'Gzemnid','price',price);
  });
  speech('bargain',o=>heardPrice(o)&&!tried,ctx=>{
    const a=member(ctx.actorId).actor,{mod,floor,adv}=a.p,modifier=mod.Persuasion,minimum=floor.Persuasion;
    check(Number.isInteger(modifier)&&Number.isInteger(minimum)&&minimum>=1&&minimum<=20,'unbound Persuasion profile');
    const faces=[dice.die(20),...(adv.Persuasion?[dice.die(20)]:[])];
    const total=Math.max(minimum,...faces)+modifier-2*a.exhaust;
    return ok([],[{sourceRef:ref('213'),skill:'Charisma (Persuasion)',dc:20,modifier,minimum,faces,exhaustion:a.exhaust,total,success:total>=20}]);
  },(ctx,d)=>{tried=true;if(d.information[0].success)price=250;heard(BANK,ctx,'Gzemnid','price',price);});
  speech('decline',heardPrice,()=>ok(),ctx=>{phase='declined';heard(BANK,ctx,'column','terms','declined');});
  const actsAt=t=>t+(extension?.responseDelay??1);
  for(const kind of ['accept-price','promise-dragon'])speech(kind,o=>heardPrice(o)&&(!extension||extension.authorizes(o.actorId,kind)),()=>ok(),ctx=>{
    phase='considering';speaker=ctx.actorId;wake(ctx.now+1,'god-reply',{kind});});
  world('god-reply','213',ctx=>phase==='considering'?ok([],[observe(ref('213'),'response',ctx.attempt.kind==='accept-price'||mealPolicy==='dragon'?'accepted':'refused')]):fail('no outstanding offer'),(ctx,d)=>{
    if(d.information[0].value==='refused'){phase='quoted';heard(BANK,ctx,'Gzemnid','promise','refused');return;}
    agreement={at:ctx.now,debtor:speaker,creditor:'Gzemnid',godPromises:'open passage and suppress the rift',terms:ctx.attempt.kind,price:ctx.attempt.kind==='accept-price'?price:null};
    heard(BANK,ctx,'Gzemnid','terms','accepted');
    if(ctx.attempt.kind==='promise-dragon'){debt={...agreement,meal:'a dragon',outstanding:true};phase='settled';wake(actsAt(ctx.now),'god-acts');}
    else{phase='feeding';wake(ctx.now+6,'feed');}
  });
  world('feed','213',()=>{
    if(phase!=='feeding')return fail('no sacrifice agreement');
    const row=expected.slice(8+eaten.length,8+Math.min(price,eaten.length+25));
    return row.length&&row.every(id=>at(id)===PEN)?ok(transfer(PEN,EATEN,row,25)):fail('rank not present');
  },(ctx,d)=>{eaten.push(...d.effects[0].ids);if(eaten.length===price){phase='settled';wake(actsAt(ctx.now),'god-acts');}else wake(ctx.now+6,'feed');});
  world('god-acts','201',()=>phase==='settled'&&agreement&&(debt||eaten.length===agreement.price)?ok([],[{sourceRef:ref('201'),opens,suppresses,seconds:doorSeconds}]):fail('terms unfulfilled'),ctx=>{
    open=opens&&doorSeconds>0;suppressed=suppresses&&doorSeconds>0;until=ctx.now+doorSeconds;phase=open&&suppressed?'performed':'responded';
    if(open)openedAt=ctx.now;if(doorSeconds)wake(until,'close');heard(BANK,ctx,'Gzemnid','safe-edge',open&&suppressed);
    route?.openingChanged();
  });
  world('close','201',()=>ok(),ctx=>{open=false;suppressed=false;heard(BANK,ctx,'Gzemnid','safe-edge',false);});
  const safe=()=>phase==='performed'&&open&&suppressed&&clock()<until;
  const speed=id=>member(id).actor.p.speed-5*member(id).actor.exhaust;
  // Both editions use the same reception communication checks.
  function methods(id,track,inv){
    const lane=lineZones.indexOf(at(id));
    if(lane<0||!able(id))return [];
    const feet=Math.hypot(SITE.campStepFeet,(lane-track)*SITE.feet);
    return [...(inv.canSpeak&&feet<=deskHearingFeet?['speech']:[]),
      ...(inv.freeHand&&!bound.has(id)&&(deskSightUntil===null||clock()<deskSightUntil)?['gesture']:[])];
  }
  world('order','210',ctx=>ok([],[observe(ref('210'),'evacuation-start','reactivated X01 orders withdrawal')]),ctx=>heard(BANK,ctx,'X01','order','withdraw'));
  const actorRows=party.actors.map(m=>({id:m.id,io:m.io,identity:m.identity,zone:BANK}));
  const entities=expected.map((id,i)=>({id,kind:'passenger',zone:i<8?BANK:PEN}));
  let briefing={scope:'two tracks of four ambulatory passengers; not a whole evacuation',demand:1000},sense;
  if(extension){
    route=extension.bind({address,sourceRef,ref,adapters,party,inventory,expected,tracks,entities,clock,at,able,speed,wake,heard,methods,
      main,ok,fail,capacity,blocked,rests,surveyed,deadline,deskUnderstandsGesture,bound,
      passage:()=>({phase,open,suppressed,openedAt,until,safe:safe()})});
    ({briefing,sense}=route);
  }else{
    const trackOf=id=>groups.findIndex(g=>g?.guide===id);
    const inZone=(i,station)=>squads[i].filter(id=>at(id)===cell(i,station));
    const assigned=(i,movers)=>movers.map(id=>fileFor(i,id,squads[i],groups[i]?.guide??movers.at(-1)));
    const moversAt=(i,station)=>[...inZone(i,station),...(at(groups[i].guide)===cell(i,station)?[groups[i].guide]:[])];
    const motion=(i,from,to,movers)=>transfer(cell(i,from),cell(i,to),movers,SITE.passengerFiles+1);
    function stationTracks(id,station){const i=trackOf(id);return i>=0&&at(id)===cell(i,station)?[i]:[];}
    action('descend','1fd',o=>surveyed&&o.visible.zone===BANK?tracks.filter(i=>!groups[i]&&squads[i].every(id=>at(id)===BANK)).map(track=>({track})):[],
      o=>({channel:'exclusive',duration:0,occupancy:travel(speed(o.actorId),descentLength),payment:null}),ctx=>{
        const i=ctx.attempt.track,movers=[...squads[i],ctx.actorId];return ok(transfer(BANK,cell(i,'descending'),movers,5),[{sourceRef,feet:descentLength,files:assigned(i,movers)}]);
      },ctx=>{const i=ctx.attempt.track;groups[i]={guide:ctx.actorId,start:ctx.now,arrive:ctx.now+ctx.plan.occupancy,speed:speed(ctx.actorId)};
        if(squads[i].some(id=>rests.has(id)))wake(ctx.now+travel(speed(ctx.actorId),halfway),'fall-behind',{track:i});wake(groups[i].arrive,'reach-sill',{track:i});});
    world('fall-behind','1fd',ctx=>{const i=ctx.attempt.track,movers=inZone(i,'descending').filter(id=>rests.has(id));return {ok:true,
      effects:motion(i,'descending','rest-landing',movers),information:[{sourceRef,feet:halfway,stopped:movers}]};});
    world('reach-sill','201',ctx=>{const i=ctx.attempt.track,movers=moversAt(i,'descending');return surveyed&&groups[i].arrive===ctx.now&&able(groups[i].guide)?
      {ok:true,effects:motion(i,'descending','sill',movers),information:[{sourceRef,files:assigned(i,movers),depth:SITE.depth}]}:fail('descent interrupted');});
    action('cross','201',o=>stationTracks(o.actorId,'sill').map(track=>({track})),()=>main,ctx=>{
      const i=ctx.attempt.track,movers=moversAt(i,'sill');
      if(!safe()||openedAt>ctx.startedAt||!surveyed||!movers.includes(ctx.actorId))return fail('hold at lip: closed or destructive rift');
      return ok(motion(i,'sill','over',movers),[{sourceRef:ref('201'),open,suppressed,until,crossFeet:SITE.crossFeet,files:assigned(i,movers)}]);
    },ctx=>wake(ctx.now+1,'install-landing',{track:ctx.attempt.track}),{begin(ctx){return {ok:true,information:[{sourceRef:ref('201'),open,suppressed,files:assigned(ctx.attempt.track,moversAt(ctx.attempt.track,'sill'))}]};}});
    world('install-landing','201',ctx=>{const i=ctx.attempt.track,movers=moversAt(i,'over'),land=movers.filter(id=>!blocked.has(id));
      return movers.length?{ok:true,effects:motion(i,'over','landing',land),information:[{sourceRef,files:assigned(i,land),blocked:movers.filter(id=>blocked.has(id))}]}:fail('no landing bodies');});
    action('walk-to-line','201',o=>stationTracks(o.actorId,'landing').map(track=>({track})),o=>({channel:'exclusive',duration:travel(speed(o.actorId),SITE.walkToLineFeet),payment:null}),ctx=>{
      const i=ctx.attempt.track;return {ok:true,effects:motion(i,'landing','line',moversAt(i,'landing')),information:[{sourceRef,feet:SITE.walkToLineFeet}]};});
    const atCamp=()=>squads.flat().filter(id=>at(id)===CAMP).length;
    function deskAction(kind,applicants,resolve){
      action(kind,'201',o=>{
        const i=lineZones.indexOf(at(o.actorId));
        return i<0?[]:[i,1-i].flatMap(track=>methods(o.actorId,track,o.own.state.inventory)
          .flatMap(method=>applicants(track).map(detail=>({track,method,...detail}))));
      },()=>main,ctx=>{
        const {track,method,target}=ctx.attempt;
        if(!methods(ctx.actorId,track,ctx.own.state.inventory).includes(method))return fail('request channel lost');
        if(!applicants(track).some(d=>d.target===target))return fail('applicants no longer in place');
        const reply=(response,effects=[],detail={})=>ok(effects,[{sourceRef,receiver:'ravine-camp',method,response,...detail}]);
        if(method==='gesture'&&!deskUnderstandsGesture)return reply('refused',[],{reason:'unrecognized gesture'});
        return resolve(track,target,reply);
      },(ctx,d)=>{const r=d.information[0];for(const id of r.denied??[])refusals.add(id);
        heard(at(ctx.actorId),ctx,'camp','response',r.response);});
    }
    deskAction('request-entry',i=>inZone(i,'line').length?[{}]:[],(i,_,reply)=>{
      const arrivals=inZone(i,'line'),free=capacity-atCamp(),admitted=arrivals.slice(0,free),denied=arrivals.slice(free);
      return reply(denied.length?'refused':'admitted',transfer(cell(i,'line'),CAMP,admitted,4),{admitted,denied});
    });
    for(const [kind,leaving] of [['leave-camp',true],['request-reentry',false]])deskAction(kind,i=>squads[i].filter(id=>
      leaving?at(id)===CAMP:at(id)===cell(i,'line')&&visits.has(id)).map(target=>({target})),(i,target,reply)=>{
      if(!leaving&&atCamp()>=capacity)return fail('camp full');
      const line=cell(i,'line');return reply(leaving?'departed':'readmitted',transfer(leaving?CAMP:line,leaving?line:CAMP,[target],1));
    });
    sense=({actorId:id})=>{const i=trackOf(id),zone=at(id);return {zone,canAddressGod:canTalk(id),
      ...(zone===BANK?{surveyed,staged:squads.flat().filter(n=>at(n)===BANK)}:{}),...(i>=0&&zone===cell(i,'sill')?{open,suppressed,waiting:inZone(i,'sill')}:{}) ,
      ...(lineZones.includes(zone)?{applicants:tracks.flatMap(j=>inZone(j,'line'))}:{}),
      ...(i>=0&&zone===cell(i,'descending')?{walkedFeet:stepsWalked(groups[i].speed,clock()-groups[i].start,descentLength)}:{})};};
  }
  session=new AdventureSession({actors:actorRows,entities,
    zones:[...zones,...(route?.zones??[])].map(id=>({id,sourceRef})),edges:[...links,...(route?.links??[])].map(([from,to])=>({from,to,id:edge(from,to),sourceRef})),
    deadline:{at:deadline,sourceRef},verification:{sourceRef,groups:{'main-column':expected,...route?.groups},times:{'evacuation-start':0}},
    adapters,sourceSnapshot:party.sourceSnapshot,turnAuthority:turn,briefing,
    knowledgeView:id=>party.information.projectDecision(id).facts,geometry:{sense}});
  inventory.bindSession(session);
  let cursor=0;
  function flush(){while(queue.length){const w=queue.shift();session.schedule(w);stops.add(w.at);}}
  function advance(t){check(nat(t)&&clock()<=t&&t<=deadline,'bad observation horizon');flush();
    do{const next=Math.min(t,...[...stops].filter(at=>at<=t));stops.delete(next);session.advanceTo(next);
      if(!route){const count=session.totals().events;
        for(const e of session.trace(count-cursor))if(['completion','world'].includes(e.type))for(const c of e.changes??[])
          if(c.at===CAMP&&!visits.has(c.id))visits.set(c.id,e.at);
        cursor=count;}
      flush();if(clock()===t&&!stops.has(t))break;
    }while(true);
    check(session.assessment().scorable,'T5 execution fault: '+JSON.stringify(session.assessment()));}
  function window(){check(clock()<deadline,'episode closed');for(const id of ids)if(!session.currentTurn(id)&&session.nextOwnTurnAt(id)<=clock())
    session.scheduleOwnTurn({actorId:id,at:clock(),sourceRef});advance(clock());}
  wake(0,'order');advance(0);window();
  function control(id){check(ids.includes(id),'not a party member');return Object.freeze({
    view:()=>session.view(id).observation,
    candidates(){return session.view(id).attempts.flatMap(d=>session.quotes(id,d).map(q=>{
      const h=Object.freeze({...d});handles.set(h,{id,q});return h;}));},
    execute(h){const row=handles.get(h);check(row?.id===id,'foreign, copied or used handle');handles.delete(h);
      const actionId=session.start(row.q);stops.add(clock()+row.q.duration);advance(clock());return {actionId,due:clock()+row.q.duration};}
  });}
  function inspect(){const positions=expected.map(id=>session.position(id));
    const data={now:clock(),phase,price,tried,agreement,debt,eaten,open,suppressed,openedAt,until,rankEligible:false};
    if(route)return structuredClone({...data,...route.inspect(session,positions)});
    const accepted=reception({expected,positions,receives:p=>p.at===CAMP&&visits.has(p.id)&&visits.get(p.id)<86400});
    return structuredClone({...data,position:positions.map(p=>({id:p.id,at:p.at,alive:p.at!==EATEN})),refused:[...refusals],firstAdmissions:[...visits],accepted});}
  const contract=()=>route?route.contract(session,cardContract('4C',17)):evaluateObjectives(session,cardContract('4C',17),{missing:[{part:'guards',sourceRef,reason:'two safety rosters and pursuit not executed'},...(!surveyed?[{part:'main',sourceRef,reason:'necessary path to veil and landing not surveyed'}]:[])]});
  return Object.freeze({control,authority:Object.freeze({advance,window,inspect,contract,party,inventory,session})});
}
