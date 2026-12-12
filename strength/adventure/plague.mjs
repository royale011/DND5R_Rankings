// Bounded source 3B logistics and individual contagion. The cave, regional
// severance and rejuvenation outcome have no executable success path here.
import {readFileSync} from 'node:fs';
import {openParty} from './party_source.mjs';
import {Actor,Dice} from './native.mjs';
import {AdventureSession} from './plague-session.mjs';
import {bindActionTiming,withCastingMagic} from './managed_action_timing.mjs';
import {registerOwnTurns} from './plague-own-turns.mjs';
import {healAmount} from './plague-native.mjs';
import {createCastingInventory} from './casting_inventory.mjs';
import {createInformationState,createInformationResolver} from './information.mjs';
import {bindAutomaticDrops} from './custody_events.mjs';
import {initialSupplyItems,bindPlagueSupplies,SUPPLY} from './plague_stock.mjs';
import {bindSaprophyticPlague} from './plague_disease.mjs';
const RULES=JSON.parse(readFileSync(new URL('./plague-rules.json',import.meta.url)));
const ZERO_HP=JSON.parse(readFileSync(new URL('./custody-event-rules.json',import.meta.url))).rules.zeroHp.ref.sourceId;
const CHOICES=JSON.parse(readFileSync(new URL('./plague-choices.json',import.meta.url)));
const need=(x,m)=>{if(!x)throw Error(m);},copy=x=>structuredClone(x),DAY=86400,HOUR=3600;
const REF='P2:3B-fixed-logistics-v1',TEST=['tests/adventure_plague.mjs'];
const REFKEY=k=>{need(RULES.rules[k],'missing source '+k);return RULES.rules[k].ref.sourceId;};
const ORIGINAL=['Wizard','Cleric','Warlock','Rogue'];
const SPELLS=new Set(['Heal','Lesser Restoration','Greater Restoration','Cure Wounds','Healing Word',
  'Purify Food and Drink','Create Food and Water','Goodberry','Mage Armor']);
const distance=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1]);

export function openPlague({seed=1,layout='near-line',medicalDemand='reserve',foodPounds=120,medicineDoses=2,
  contaminatedFood=false,includeNutritionWitness=false,voice=true,actionTiming='turn-point'}={}){
  need(['near-line','split-line'].includes(layout)&&['reserve','patients'].includes(medicalDemand)&&
    typeof contaminatedFood==='boolean'&&typeof includeNutritionWitness==='boolean','unreviewed project variant');
  const ids=[...ORIGINAL,...(includeNutritionWitness?['Druid']:[])],dice=new Dice(seed);
  const miles=layout==='near-line'?{archive:-12,base:0,clinic:2,granary:3,cave:4}:
    {archive:-12,base:0,clinic:-2,granary:10,cave:11};
  const places=Object.fromEntries(Object.entries(miles).map(([id,x])=>[id,{id,center:[x*5280,0],sourceRef:REF}]));
  places['clinic-mid']={id:'clinic-mid',center:[miles.clinic*5280,20],sourceRef:REF};
  places.ward={id:'ward',center:[miles.clinic*5280,40],sourceRef:REF};
  const stationIds=Object.keys(miles),roadPairs=stationIds.flatMap(a=>stationIds.filter(b=>a!==b).map(b=>[a,b]));
  for(const [a,b] of roadPairs)places[`road:${a}>${b}`]={id:`road:${a}>${b}`,center:[0,0],sourceRef:REF};
  const edges=roadPairs.flatMap(([a,b])=>[{id:`depart:${a}>${b}`,from:a,to:`road:${a}>${b}`,sourceRef:REF},
    {id:`arrive:${a}>${b}`,from:`road:${a}>${b}`,to:b,sourceRef:REF}]);
  for(const [a,b] of [['clinic','clinic-mid'],['clinic-mid','ward']])for(const [from,to] of [[a,b],[b,a]])
    edges.push({id:from+'>'+to,from,to,sourceRef:REF,feet:20});
  let session,party,info,stock,disease,activeEffect=null,infoPermit=null,worldSerial=0;
  const pending=[],worldTokens=new Map(),records=[],gaps=[],moving=new Map(),poses=new Map(),groundPoints=new Map(),
    movementUse=new Map(),objectUse=new Map(),prone=new Set(),conditions=new Map(),independent=new Map(),
    sourceCasts=new Map(),armor=new Map(),contacts=new Set(),accepted=new Map(),initialPatientTokens=new Map(),
    nutrition=new Map(),lastRestEvents=new Map(),positionsUnknown=new Set(),occupations=new Map(),meals=new Map(),recipientBusy=new Map(),
    restApplying=new Set(),recoveryOwners=new WeakMap();
  const clock=()=>session?.now??0,meta={edition:'source-plague-logistics-v1',sourceRef:REF,testRefs:TEST};
  const offset=id=>{const i=ids.indexOf(id);return i>=0?[[-5,0],[0,5],[5,0],[0,-5],[5,5]][i]:[0,0];};
  const note=(kind,details={})=>records.push({at:clock(),kind,...copy(details)});
  const markGap=(reason,details={})=>{gaps.push({at:clock(),reason,...copy(details)});note('execution-gap',{reason,...details});};
  const queue=data=>{need(Number.isSafeInteger(data.at)&&data.at>=clock(),'invalid source world time');
    const token='plague-world-'+(++worldSerial),r={...copy(data),...(data.token?{tokenOfInfection:data.token}:{}),token};worldTokens.set(token,r);
    pending.push({at:r.at,adapterId:'plague:world',sourceRef:REF,token});return token;};
  const npc=new Map();
  function addNpc(id,zone,point,{hp=4,infected=false}={}){
    const a={id,p:{cls:'NPC',hp:4,speed:30,save:[0,0,0,0,0,0],stat:[0,0,0,0,0,0]},hp,dead:false,exhaust:0,temp:0,
      stable:false,failures:0,successes:0,incapacitated:false,rev:0,sourceRef:REFKEY('MM:Commoner'),initialInfected:infected};
    npc.set(id,a);poses.set(id,point);conditions.set(id,new Set());
    const io=Object.freeze({snapshot:()=>({version:JSON.stringify([a.hp,a.dead,a.exhaust,a.incapacitated,a.rev]),
      state:{hp:a.hp,maxHp:4,dead:a.dead,incapacitated:a.dead||a.hp<=0||a.incapacitated,speed:Math.max(0,30-5*a.exhaust),
        sourceRef:a.sourceRef}}),enumerate:()=>[],commit:()=>false});
    return {id,identity:'Commoner',role:'npc',zone,io};
  }
  const npcRows=[addNpc('clinic-intake','clinic',[0,0]),addNpc('granary-intake','granary',[0,0]),
    ...(medicalDemand==='patients'?[addNpc('patient-a','ward',[0,0],{hp:2,infected:true}),
      addNpc('patient-b','ward',[10,0],{hp:2,infected:true})]:[])];
  const members=()=>party?.actors??[],member=id=>members().find(m=>m.id===id),body=id=>member(id)?.actor??npc.get(id);
  const zone=id=>session?session.position(id).at:npcRows.find(n=>n.id===id)?.zone??'archive';
  function actorPosition(id){
    if(positionsUnknown.has(id))return {zone:zone(id),point:null,known:false};
    const m=moving.get(id);
    if(m){const f=Math.min(1,Math.max(0,(clock()-m.start)/(m.due-m.start)));
      return {zone:zone(id),point:m.fromPoint.map((n,i)=>n+(m.toPoint[i]-n)*f),known:true};}
    const c=places[zone(id)].center,o=poses.get(id)??offset(id);
    return {zone:zone(id),point:[c[0]+o[0],c[1]+o[1]],known:true};
  }
  function position(id){
    if(body(id))return actorPosition(id);
    const x=inventory.inspect(id);need(x,'unknown actual object');
    if(x.holder!==null)return actorPosition(x.holder);
    const c=places[x.zone]?.center;need(c,'actual object zone is unbound');
    return {zone:x.zone,point:groundPoints.get(id)??c.slice(),known:true};
  }
  const within=(a,b,n)=>{const x=position(a),y=position(b);return x.known&&y.known&&distance(x.point,y.point)<=n+1e-7;};
  const able=id=>{const a=body(id);if(!a)return false;
    need(Number.isSafeInteger(a.hp)&&a.hp>=0&&Number.isSafeInteger(a.p.hp)&&a.p.hp>0&&a.hp<=a.p.hp&&typeof a.dead==='boolean'&&
      Number.isSafeInteger(a.exhaust)&&a.exhaust>=0&&a.exhaust<=6&&(a.exhaust<6||a.dead),
      'execution gap: actual life/Exhaustion state is inconsistent');
    return !a.dead&&a.hp>0&&!a.incapacitated&&!a.special?.incapacitated&&!positionsUnknown.has(id);};
  const visible=(a,b)=>{const x=position(a),y=position(b);return x.known&&y.known&&!conditions.get(a)?.has('Blinded')&&distance(x.point,y.point)<=120;};
  const items=initialSupplyItems(ids,REFKEY,{foodPounds,medicineDoses});
  // The finite 168-lb/120-gallon follow-up reserve is allocated, not enlarged.
  // Each local NPC starts with an accessible two-day portion at its own site.
  const baseFood=items.find(x=>x.id==='base-food'),baseWater=items.find(x=>x.id==='base-water');
  baseFood.contents.amount-=32*npc.size;baseWater.contents.amount-=16*npc.size;
  for(const row of npcRows){
    items.push({id:'care-food:'+row.id,uid:'Rations|XPHB',kind:'plain',zone:row.zone,emptyWeightLb:0,
      sourceRef:'P2:allocated-finite-site-care',ownerNpc:row.id,contents:{...copy(baseFood.contents),amount:32}});
    items.push({id:'care-water:'+row.id,uid:'Existing Water Vessel|P2',kind:'plain',zone:row.zone,emptyWeightLb:1,
      sourceRef:'P2:allocated-finite-site-care',ownerNpc:row.id,contents:{...copy(baseWater.contents),amount:16}});
    const c=places[row.zone].center,p=poses.get(row.id);
    groundPoints.set('care-food:'+row.id,[c[0]+p[0],c[1]+p[1]]);groundPoints.set('care-water:'+row.id,[c[0]+p[0],c[1]+p[1]]);
    nutrition.set(row.id,{day:0,food:1,water:8,daysWithoutFood:0,foodLocked:0,waterLocked:0});
  }
  items.push({id:'library-book',kind:'plain',uid:'Xanthoria|CM',zone:'archive',hands:1,weightLb:3,sourceRef:REFKEY('book-access')},
    {id:'wizard-book',kind:'spellbook',owner:'Wizard',holder:'Wizard',weightLb:3,sourceRef:'P2:existing-owned-source-Wizard-book'});
  for(const id of ids){
    if(id!=='Rogue')items.push({id:'pouch:'+id,kind:'component-pouch',holder:id,weightLb:2,sourceRef:'P2:existing-ordinary-component-pouch'});
    items.push({id:'clothes:'+id,kind:'plain',holder:id,weightLb:4,sourceRef:'P2:ordinary-travel-clothes'});
  }
  items.push({id:'cleric-armor',kind:'plain',uid:'Scale Mail|XPHB',holder:'Cleric',weightLb:45,sourceRef:'P2:source-normal-armor'},
    {id:'cleric-shield',kind:'plain',uid:'Shield|XPHB',holder:'Cleric',held:true,shield:true,weightLb:6,
      securedWithoutGrip:true,sourceRef:'P2:actual-equipped-secured-shield'},
    {id:'rogue-armor',kind:'plain',uid:'Studded Leather Armor|XPHB',holder:'Rogue',weightLb:13,sourceRef:'P2:source-normal-armor'},
    {id:'warlock-armor',kind:'plain',uid:'Studded Leather Armor|XPHB',holder:'Warlock',weightLb:13,sourceRef:'P2:source-normal-armor'},
    {id:'diamond-dust',kind:'material',holder:'Cleric',quantity:4,valueCp:10000,componentText:'diamond dust worth 100+ GP, which the spell consumes',unitWeightLb:0.1,sourceRef:'P2:four-actual-100GP-dust-packets'},
    {id:'ruby-dust',kind:'material',holder:'Wizard',valueCp:150000,componentText:'ruby dust',weightLb:0.1,sourceRef:'P2:one-actual-1500GP-ruby-packet'},
    {id:'holy-reliquary',kind:'material',holder:'Cleric',valueCp:100000,componentText:'reliquary',weightLb:1,sourceRef:'P2:one-actual-1000GP-reliquary'},
    {id:'revivify-diamond',kind:'material',holder:'Cleric',valueCp:30000,componentText:'diamonds',weightLb:0.1,sourceRef:'P2:actual-300GP-diamonds'},
    {id:'familiar-incense',kind:'material',holder:'Warlock',valueCp:1000,componentText:'burning incense',weightLb:0.1,sourceRef:'P2:one-actual-10GP-incense'},
    {id:'seeing-powder',kind:'material',holder:'Warlock',valueCp:2500,componentText:'mushroom powder',weightLb:0.1,sourceRef:'P2:one-actual-25GP-powder'},
    {id:'coins',kind:'gold',holder:'Cleric',quantity:200,valueCp:100,unitWeightLb:0.02,sourceRef:'P2:finite-200GP'});
  const initialIds=items.map(x=>x.id);
  const inventory=createCastingInventory({clock,locate:zone,actors:ids.map(id=>({id,hands:2,canSpeak:voice,
    wearingArmor:id!=='Wizard',sourceRef:'P2:fixed-source-human-body-and-equipment'})),items,
    withinReach:({actorId,itemId,recipientId})=>within(actorId,recipientId??itemId,5),
    accepts:to=>able(to)&&(!party.rests.state(to).active||party.rests.state(to).active.activity==='light')});
  let informationHandle=0;
  party=openParty({clock,dice,members:ids.map(id=>({id,pick:`${id}:${id==='Druid'?1:16}:0:0:0:0`,inventory:inventory.forActor(id),
    lastLongRestFinished:null,...(id==='Wizard'?{scribing:{bookId:'wizard-book',workZone:'archive',sourceRef:'P2:actual-personal-book'}}:{}),
    ...(id==='Cleric'?{interventionHistory:{remainingLongRests:0,evidence:'P2:initial-unused-Divine-Intervention'}}:{})})),
    createInformationState,bindInformation:state=>info=createInformationResolver({state,
      opportunities:[{id:'observe',method:'observe',label:'Actually completed observation'},
        {id:'report',method:'report',label:'Actually executed report',targets:ids}],adapters:{
        now:clock,quote:r=>({ok:!!infoPermit&&r.actor===infoPermit.actorId,token:{id:infoPermit?.id}}),
        pay:({request,token,reservation})=>({ok:!!infoPermit&&request.actor===infoPermit.actorId&&token.id===infoPermit.id&&reservation.id===token.id,costs:[]}),
        time:(_r,charge)=>infoPermit&&charge({id:infoPermit.id})?{status:'completed'}:{status:'denied'},
        geometry:({actor,op,recipient})=>({ok:!!infoPermit&&actor===infoPermit.actorId&&(op==='observe'||
          op==='speech'&&able(actor)&&able(recipient)&&within(actor,recipient,60)&&inventory.forActor(actor).read().canSpeak),scope:REF,senses:['sight','hearing']}),
        perceive:()=>{need(infoPermit?.observations,'no actual observation');return {observations:infoPermit.observations};},
        communication:({actor,recipient,op})=>({ok:op==='executeSpeech'&&!!infoPermit&&within(actor,recipient,60)&&able(recipient)&&
          !conditions.get(recipient)?.has('Deafened')&&inventory.forActor(actor).read().canSpeak})
      }})});
  for(const m of members()){
    conditions.set(m.id,new Set());independent.set(m.id,false);
    const a=m.actor;need(a instanceof Actor&&!Object.hasOwn(a,'incapacitated'),'unexpected native condition property');
    Object.defineProperty(a,'incapacitated',{enumerable:true,configurable:false,
      get:()=>independent.get(m.id)||party.rests.state(m.id).active?.activity==='sleep'||conditions.get(m.id).has('Paralyzed'),
      set:v=>{need(typeof v==='boolean','invalid independent incapacity');independent.set(m.id,v);}});
    nutrition.set(m.id,{day:0,food:1,water:8,daysWithoutFood:0,foodLocked:0,waterLocked:0});
    let level=a.exhaust;
    Object.defineProperty(a,'exhaust',{enumerable:true,configurable:false,get:()=>level,set:next=>{
      need(Number.isSafeInteger(next)&&next>=0&&next<=6,'unbound actual Exhaustion write');
      if(restApplying.has(m.id)&&next<level){const n=nutrition.get(m.id);next=Math.max(next,Math.min(level,n.foodLocked+n.waterLocked));}
      level=next;
    }});
  }
  const turns=withCastingMagic(registerOwnTurns(party),id=>!body(id).con);
  for(const id of ids)turns.manage(id);
  const timing=bindActionTiming(actionTiming,turns,id=>!moving.has(id)&&!occupations.has(id));
  const permit=ctx=>activeEffect===ctx;
  const effect=(ctx,fn)=>{need(!activeEffect,'nested source effect');activeEffect=ctx;try{return fn();}finally{activeEffect=null;}};
  const observe=(ctx,id,facts)=>{
    need(permit(ctx)&&!infoPermit,'unexecuted source observation');
    infoPermit={id:'plague-observation-'+(++informationHandle),actorId:id,observations:facts};
    try{need(info.resolve({actor:id,opportunity:'observe',args:{}}).status==='resolved','source observation failed');}finally{infoPermit=null;}
  };
  const knows=(id,predicate)=>info.projectDecision(id).facts.some(f=>f.subject==='xanthoria-book'&&f.predicate===predicate&&f.value===true);
  const inventoryIds=()=>[...new Set([...initialIds,...inventory.history().flatMap(e=>e.created?.map(x=>x.itemId)??[]),
    ...ids.flatMap(id=>inventory.forActor(id).read().onPerson.map(x=>x.id))])];
  const load=id=>inventory.forActor(id).read().onPerson.map(x=>inventory.inspect(x.id)).reduce((n,x)=>{
    const w=x.contents?(x.emptyWeightLb??0)+x.contents.amount*x.contents.unitWeightLb:
      Number.isFinite(x.weightLb)?x.weightLb:Number.isFinite(x.unitWeightLb)?x.unitWeightLb*x.quantity:
      x.kind==='book-of-shadows'?3:null;
    need(Number.isFinite(w),'execution gap: carried object mass is unbound: '+x.id);return n+w;},0);
  const speed=id=>Math.max(0,body(id).p.speed-5*body(id).exhaust);
  const ordinary=id=>able(id)&&!party.rests.state(id).active&&!positionsUnknown.has(id);
  const moveEffect=(id,from,to,edgeId)=>({kind:'transfer',mode:'movement',edgeId,from,to,ids:[id],capacity:1,loads:[{id,units:1}]});
  const saving=(id,dc,_ability,ctx)=>{
    const a=body(id);need(a&&Number.isSafeInteger(a.exhaust)&&a.exhaust>=0&&a.exhaust<=5&&Number.isFinite(a.p.save[2]),'unbound current Constitution save');
    const face=dice.die(20),total=face+a.p.save[2]-2*a.exhaust;
    const r={face,modifier:a.p.save[2],exhaustion:a.exhaust,total,dc,success:total>=dc};note('constitution-save',{actorId:id,...r});return r;
  };
  const drops=new Map();
  function dropNow(id){
    const p=actorPosition(id),r=drops.get(id).apply();need(r.status!=='gap','execution gap: '+r.reason);
    for(const itemId of r.ids??[])if(p.known)groundPoints.set(itemId,p.point.slice());
    return r;
  }
  function actualExhaust(ctx,id,n,cause){
    need(permit(ctx)&&Number.isSafeInteger(n)&&n>=0,'unexecuted Exhaustion');const a=body(id);
    a.exhaust=Math.min(6,a.exhaust+n);if(a.exhaust===6){a.dead=true;a.hp=0;if(member(id))dropNow(id);}
    const trip=moving.get(id);
    if(trip?.road&&(a.dead||speed(id)===0||trip.pace!=='slow'&&speed(id)<=a.p.speed/2)){
      if(clock()<trip.due)queue({at:clock(),kind:'road-pace-lost',subject:id,actionId:trip.actionId});
      else trip.paceChangedAtEnd=true; // final interval was already walked at the prior speed
    }
    if(npc.has(id))a.rev++;note('exhaustion',{subject:id,cause,level:a.exhaust,dead:a.dead});
  }
  function contact(ctx){
    if(!disease)return;
    const all=[...ids,...npc.keys()];
    let added;
    do{added=false;
      for(const source of all)for(const target of all){if(source===target)continue;
        const key=source+'>'+target,inside=disease.contagious(source)&&!body(target).dead&&within(source,target,10);
        if(inside&&!contacts.has(key)){contacts.add(key);added=true;disease.expose(ctx,target,'creature:'+source);}
        else if(!inside)contacts.delete(key);
      }
    }while(added);
  }
  const adapters=[];
  const adapter=(id,sourceRef,methods)=>({id,sourceRef,edition:meta.edition,testRefs:TEST,propose:()=>[],begin:()=>({ok:true}),...methods});

  // The remaining adapters are installed below; all their effects run through
  // effect(ctx,...), and source IO remains the original Party facade.
  adapters.push(adapter('plague:study',REFKEY('book-knowledge'),{
    propose:o=>ordinary(o.actorId)&&zone(o.actorId)==='archive'?[{}]:[],
    precheck(o,d){need(ordinary(o.actorId)&&zone(o.actorId)==='archive'&&within(o.actorId,'library-book',10),
      'not at the actual available Common-language source book');
      return {channel:'exclusive',duration:1800,payment:null,onInterrupt:true};},
    begin:()=>({ok:true,apply:true}),resolve:()=>({ok:true,apply:true}),interrupt:()=>({ok:true,apply:true}),
    apply(ctx){effect(ctx,()=>{
      if(ctx.phase==='begin'){occupations.set(ctx.actorId,{kind:'study',actionId:ctx.actionId});return;}
      occupations.delete(ctx.actorId);
      if(ctx.phase==='interrupt'){note('study-interrupted',{actorId:ctx.actorId,actionId:ctx.actionId});return;}
      need(zone(ctx.actorId)==='archive'&&within(ctx.actorId,'library-book',10)&&able(ctx.actorId),'source book access changed');
      observe(ctx,ctx.actorId,[{sense:'sight',subject:'xanthoria-book',predicate:'read',value:true},
        {sense:'sight',subject:'xanthoria-book',predicate:'forest-location',value:true},
        {sense:'sight',subject:'xanthoria-book',predicate:'research-into-lichdom',value:true}]);
      note('book-read',{actorId:ctx.actorId,actionId:ctx.actionId,sourceRef:REFKEY('book-knowledge'),
        notLearned:['exact cave map','Bunny fate','Thunderwing successful phylactery identity','enemy private statistics']});
    });}}));

  // The scene's first civil midnight is t14400, then every DAY. Count only
  // road time actually traversed by this traveler; waiting and others' legs do not count.
  const midnight=4*HOUR,roadTime=new Map();
  function* roadIntervals(id,start,end){
    const prev=roadTime.get(id);
    for(let at=start;at<end;){
      const day=1+Math.floor((at-midnight)/DAY),until=Math.min(end,midnight+day*DAY);
      yield {at,day,before:prev?.day===day?prev.seconds:0,elapsed:until-at};
      at=until;
    }
  }
  function confirmRoadTime(id,m){
    for(const {day,before,elapsed} of roadIntervals(id,m.start,clock()))roadTime.set(id,{day,seconds:before+elapsed});
  }
  function scheduleTravelSaves(id,m){
    for(const {day,at,before,elapsed} of roadIntervals(id,m.start,m.due)){
      for(let hour=Math.max(9,Math.floor(before/HOUR)+1);hour*HOUR<=before+elapsed;hour++)
        queue({at:at+hour*HOUR-before,kind:'extended-travel',subject:id,actionId:m.actionId,day,hour});
    }
  }
  function travelFacts(id,d){
    need(ordinary(id)&&!moving.has(id)&&stationIds.includes(zone(id))&&stationIds.includes(d.to)&&d.to!==zone(id),
      'ordinary road endpoints or actual actor state unavailable');
    need(['slow','normal','fast'].includes(d.pace),'declare a source travel pace');
    need(load(id)<=CHOICES.bodyScores[id][0]*15,'actual carried load exceeds source carrying capacity');
    need(speed(id)>0,'zero Speed cannot traverse this road');
    if(speed(id)<=body(id).p.speed/2)need(d.pace==='slow','XDMG slower-traveler rule requires Slow pace');
    const crawl=prone.has(id);need(!crawl||d.mode==='crawl','ordinary walking requires standing; crawl is a separate legal mode');
    const from=zone(id),length=Math.abs(miles[from]-miles[d.to]),mph={slow:2,normal:3,fast:4}[d.pace]*(crawl?0.5:1);
    return {from,to:d.to,road:`road:${from}>${d.to}`,length,mph,duration:Math.ceil(length/mph*HOUR),crawl};
  }
  adapters.push(adapter('plague:travel',REFKEY('XDMG:Travel Pace'),{
    precheck(o,d){const f=travelFacts(o.actorId,d);return {channel:'movement',duration:f.duration,payment:null,onInterrupt:true};},
    begin:()=>({ok:true,apply:true}),resolve:ctx=>{const m=moving.get(ctx.actorId);need(m?.actionId===ctx.actionId,'no actual route');
      return {ok:true,apply:true,effects:[moveEffect(ctx.actorId,m.road,m.to,`arrive:${m.from}>${m.to}`)]};},
    interrupt:()=>({ok:true,apply:true}),apply(ctx){effect(ctx,()=>{
      if(ctx.phase==='begin'){
        const f=travelFacts(ctx.actorId,ctx.attempt),p=actorPosition(ctx.actorId),o=offset(ctx.actorId),c=places[f.to].center;
        const m={...f,pace:ctx.attempt.pace,actionId:ctx.actionId,start:clock(),due:clock()+ctx.plan.duration,
          fromPoint:p.point.slice(),toPoint:[c[0]+o[0],c[1]+o[1]]};
        moving.set(ctx.actorId,m);
        scheduleTravelSaves(ctx.actorId,m);
        queue({at:clock(),kind:'depart',subject:ctx.actorId,actionId:ctx.actionId});
        note('road-start',{actorId:ctx.actorId,actionId:ctx.actionId,...f,loadLb:load(ctx.actorId),
          normalProfileSpeed:body(ctx.actorId).p.speed,currentSpeed:speed(ctx.actorId),paceDisadvantages:ctx.attempt.pace==='fast'?['Perception','Survival','Stealth']:ctx.attempt.pace==='normal'?['Stealth']:[]});
        return;
      }
      const m=moving.get(ctx.actorId);
      confirmRoadTime(ctx.actorId,m);
      if(ctx.phase==='interrupt'){
        const at=actorPosition(ctx.actorId),elapsed=clock()-m.start,milesWalked=m.length*elapsed/(m.due-m.start);
        moving.delete(ctx.actorId);positionsUnknown.add(ctx.actorId);
        const prefix={actorId:ctx.actorId,actionId:ctx.actionId,elapsed,milesWalked,lastConfirmedPoint:at.point};
        note('road-interrupted',prefix);
        markGap('Interrupted road needs a new waypoint/pace; no destination arrival credited.',prefix);return;
      }
      need(m&&load(ctx.actorId)<=CHOICES.bodyScores[ctx.actorId][0]*15,'changed route/load before arrival');
      need(m.paceChangedAtEnd||!(speed(ctx.actorId)<=body(ctx.actorId).p.speed/2&&m.pace!=='slow'),'execution gap: Speed changed during the road stage');
      moving.delete(ctx.actorId);poses.set(ctx.actorId,offset(ctx.actorId));
      note('road-arrived',{actorId:ctx.actorId,actionId:ctx.actionId,to:m.to,miles:m.length});
      queue({at:clock(),kind:'contacts'});
    });}}));

  const movementRemaining=id=>{
    const t=session.currentTurn(id);if(!t)return 0;
    const used=movementUse.get(id);return speed(id)-(used?.turn===t.id?used.spent:0);
  };
  // The same geometric segment supplies the quote, turn debit and interpolation.
  function localPath(id,d){
    const from=zone(id),fromPoint=actorPosition(id).point;
    need(ordinary(id)&&!moving.has(id)&&!from.startsWith('road:')&&load(id)<=CHOICES.bodyScores[id][0]*15,'no actual local route');
    let to=from,toPoint;
    if(d.adapterId==='plague:walk'){
      need(edges.some(e=>e.from===from&&e.to===d.to&&e.feet),'no authored adjacent route');
      to=d.to;toPoint=places[to].center.map((x,i)=>x+offset(id)[i]);
    }else{
      need(Array.isArray(d.point)&&d.point.length===2&&d.point.every(Number.isFinite)&&distance(places[from].center,d.point)<=30,'unbound local placement');
      toPoint=d.point.slice();
    }
    need([...ids,...npc.keys()].every(other=>{const p=actorPosition(other);return other===id||body(other).dead||!p.known||
      Math.abs(p.point[0]-toPoint[0])>=5||Math.abs(p.point[1]-toPoint[1])>=5;}),'cannot finish in another living creature space');
    const feet=distance(fromPoint,toPoint),cost=feet*(prone.has(id)?2:1),turn=session.currentTurn(id),duration=Math.ceil(cost/speed(id)*6);
    need(feet>0&&turn,'positive local movement needs an actual own turn');
    if(movementRemaining(id)<cost||clock()+duration>turn.at+6){
      const message=movementRemaining(id)<cost?'insufficient actual own-turn movement':'timing gap: this integral-second movement segment does not fit before window close';
      throw Object.assign(Error(message),{code:'PLAGUE_LOCAL_WINDOW'});
    }
    return {from,to,fromPoint,toPoint,feet,cost,turn:turn.id,duration};
  }
  const localPrecheck=(o,d)=>({channel:'movement',duration:localPath(o.actorId,d).duration,payment:null,onInterrupt:true});
  function beginLocal(ctx){
    const id=ctx.actorId,p=localPath(id,ctx.attempt),old=movementUse.get(id);
    movementUse.set(id,{turn:p.turn,spent:(old?.turn===p.turn?old.spent:0)+p.cost});
    moving.set(id,{...p,actionId:ctx.actionId,start:clock(),due:clock()+p.duration,local:true});
    for(let dt=1;dt<=p.duration;dt++)queue({at:clock()+dt,kind:'contacts'});
    note('local-movement-paid',{actorId:id,actionId:ctx.actionId,fromPoint:p.fromPoint,toPoint:p.toPoint,feet:p.feet,movementCost:p.cost,turn:p.turn});
  }
  adapters.push(adapter('plague:walk',REFKEY('XPHB:Travel Pace'),{
    precheck:localPrecheck,
    begin:()=>({ok:true,apply:true}),resolve:ctx=>{
      const m=moving.get(ctx.actorId);need(m?.actionId===ctx.actionId,'no actual local path');
      return {ok:true,apply:true,effects:[moveEffect(ctx.actorId,m.from,m.to,m.from+'>'+m.to)]};},
    interrupt:()=>({ok:true,apply:true}),apply(ctx){effect(ctx,()=>{
      if(ctx.phase==='begin')return beginLocal(ctx);
      if(ctx.phase==='interrupt'){
        const p=actorPosition(ctx.actorId);moving.delete(ctx.actorId);positionsUnknown.add(ctx.actorId);
        markGap('Interrupted local path has a confirmed prefix but no continuation binding.',{actorId:ctx.actorId,point:p.point});return;
      }
      moving.delete(ctx.actorId);poses.set(ctx.actorId,offset(ctx.actorId));queue({at:clock(),kind:'contacts'});
    });}}));
  adapters.push(adapter('plague:stand',REFKEY('XPHB:Prone'),{
    propose:o=>able(o.actorId)&&prone.has(o.actorId)?[{}]:[],
    precheck(o){const n=Math.floor(speed(o.actorId)/2),light=party.rests.state(o.actorId).active?.activity==='light';
      need(able(o.actorId)&&!moving.has(o.actorId)&&!occupations.has(o.actorId)&&prone.has(o.actorId)&&speed(o.actorId)>0&&
        (light||ordinary(o.actorId)&&movementRemaining(o.actorId)>=n),
      'cannot currently pay standing movement');return {channel:'movement',duration:3,payment:null};},
    begin:()=>({ok:true,apply:true}),resolve:()=>({ok:true,apply:true}),apply(ctx){effect(ctx,()=>{
      if(ctx.phase==='begin'){const t=session.currentTurn(ctx.actorId),old=movementUse.get(ctx.actorId),n=Math.floor(speed(ctx.actorId)/2);
        if(t)movementUse.set(ctx.actorId,{turn:t.id,spent:(old?.turn===t.id?old.spent:0)+n});
        occupations.set(ctx.actorId,{kind:'stand',actionId:ctx.actionId});
        note('stand-movement-paid',{actorId:ctx.actorId,cost:n,turn:t?.id??null,lightActivity:!!party.rests.state(ctx.actorId).active,seconds:3});}
      else{occupations.delete(ctx.actorId);prone.delete(ctx.actorId);note('stood',{actorId:ctx.actorId,actionId:ctx.actionId});}
    });}}));
  adapters.push(adapter('plague:step',REFKEY('XPHB:Travel Pace'),{
    precheck:localPrecheck,
    begin:()=>({ok:true,apply:true}),resolve:()=>({ok:true,apply:true}),interrupt:()=>({ok:true,apply:true}),
    apply:ctx=>effect(ctx,()=>{
      if(ctx.phase==='begin')return beginLocal(ctx);
      if(ctx.phase==='interrupt'){const p=actorPosition(ctx.actorId);moving.delete(ctx.actorId);positionsUnknown.add(ctx.actorId);
        markGap('Interrupted local step needs its continuation adjudicated.',{actorId:ctx.actorId,lastConfirmedPoint:p.point});return;}
      const c=places[zone(ctx.actorId)].center;moving.delete(ctx.actorId);poses.set(ctx.actorId,ctx.attempt.point.map((x,i)=>x-c[i]));
    })}));

  function claimOf(d){return {spell:d.spell,grantId:d.grantId,route:d.route,...(d.rank===undefined?{}:{rank:d.rank})};}
  function castPrices(id,d){
    const m=member(id);need(m&&ordinary(id),'actual caster cannot act in this context');
    need(SPELLS.has(d.spell),'execution gap: this legally selectable spell has no bound effect in the logistics slice');
    const prices=m.io.enumerate({actorId:id,claim:claimOf(d)},m.io.snapshot());
    need(prices.length,'no current source casting payment');return prices;
  }
  const exactClaim=({cost:{spell,grantId,route,rank}})=>({spell,grantId,route,rank});
  function currentCast(id,d){
    need(d.route!=null,'choose a concrete casting route');
    // A specified family without a rank defaults to the first payable rank.
    // The plan passed back to Session always has *both* selectors filled in.
    const [q]=castPrices(id,d);
    if(['Heal','Lesser Restoration','Greater Restoration','Cure Wounds','Healing Word','Mage Armor'].includes(d.spell)){
      need(body(d.target)&&!body(d.target).dead,'target is not a current living creature');
      const range=['Heal','Healing Word'].includes(d.spell)?60:5;
      need(within(id,d.target,range)&&(!['Heal','Healing Word'].includes(d.spell)||visible(id,d.target)),'actual source range/sight unavailable');
      if(d.spell==='Mage Armor')need(d.target==='Wizard'&&!inventory.forActor('Wizard').read().wearingArmor,'only this actual unarmored willing Wizard armor target is bound');
    }
    if(d.spell==='Greater Restoration')need(d.mode==='exhaustion','execution gap: choose this bound Exhaustion removal, not an unimplemented curse/ability effect');
    if(d.spell==='Lesser Restoration')need(['plague','Blinded','Deafened','Paralyzed','Poisoned'].includes(d.mode),'choose the actual treatment');
    if(d.spell==='Purify Food and Drink')need(Array.isArray(d.point)&&d.point.length===2&&d.point.every(Number.isFinite)&&
      distance(actorPosition(id).point,d.point)<=10,'actual purification center is outside ten feet');
    if(d.spell==='Create Food and Water')need(places[d.at]&&!d.at.startsWith('road:')&&Array.isArray(d.point)&&d.point.length===2&&d.point.every(Number.isFinite)&&
      distance(actorPosition(id).point,d.point)<=30&&distance(places[d.at].center,d.point)<=30,
      'execution gap: food must be placed on the actual nearby authored open ground');
    return {claim:exactClaim(q),cost:q.cost};
  }
  adapters.push(adapter('plague:cast',REFKEY('individual-cures'),{
    castClaims:(id,d)=>castPrices(id,d).map(exactClaim),
    castingContinues:(id,actionId)=>able(id)&&sourceCasts.get(actionId)?.marker===body(id).con,
    precheck(o,d){const c=currentCast(o.actorId,d);return timing.cast(o.actorId,c.cost,{channel:c.cost.channel,duration:c.cost.duration,
      payment:{timing:'start',claim:c.claim},onInterrupt:true});},
    begin:()=>({ok:true,apply:true}),resolve:()=>({ok:true,apply:true}),interrupt:()=>({ok:true,apply:true}),
    apply(ctx){effect(ctx,()=>{
      const m=member(ctx.actorId),a=m.actor,d=ctx.attempt;
      if(ctx.phase==='begin'){
        need(ctx.paid,'unpaid source spell');
        const marker=ctx.plan.castingMagic?{kind:'plague-casting',actionId:ctx.actionId}:null;
        if(marker){need(!a.con,'execution gap: replacing an existing unbound concentration effect');a.con=marker;
          occupations.set(m.id,{kind:'casting',actionId:ctx.actionId});}
        sourceCasts.set(ctx.actionId,{actorId:m.id,marker,claim:ctx.plan.payment.claim});
        note('spell-paid',{actorId:m.id,actionId:ctx.actionId,claim:ctx.plan.payment.claim});return;
      }
      const paid=sourceCasts.get(ctx.actionId);need(paid&&paid.actorId===m.id&&ctx.paid,'missing same-action source payment');
      if(paid.marker){need(a.con===paid.marker||ctx.phase==='interrupt','casting concentration was lost');
        if(a.con===paid.marker)a.con=null;occupations.delete(m.id);}
      sourceCasts.delete(ctx.actionId);
      if(ctx.phase==='interrupt'){note('spell-interrupted',{actorId:m.id,actionId:ctx.actionId,claim:paid.claim,paid:true});return;}
      if(d.target){const target=body(d.target),range=['Heal','Healing Word'].includes(d.spell)?60:5;
        if(!target||target.dead||!within(m.id,d.target,range)||['Heal','Healing Word'].includes(d.spell)&&!visible(m.id,d.target)){
          note('spell-target-lost',{actorId:m.id,actionId:ctx.actionId,target:d.target,paymentRetained:true});return;}
      }
      const rank=paid.claim.rank;
      if(['Heal','Cure Wounds','Healing Word'].includes(d.spell)){
        const t=body(d.target),before={hp:t.hp,exhaust:t.exhaust},faces=[];
        let amount=70+10*(rank-6);
        if(d.spell!=='Heal'){const sides=d.spell==='Cure Wounds'?8:4;for(let i=0;i<2*rank;i++)faces.push(dice.die(sides));
          amount=faces.reduce((n,x)=>n+x,0)+a.p.prime;}
        const healed=healAmount(t,amount);
        if(d.spell==='Heal'){
          for(const k of ['Blinded','Deafened','Poisoned'])conditions.get(d.target).delete(k);
          disease.cure(ctx,d.target,'Heal');
        }
        if(npc.has(d.target))t.rev++;
        note('healed',{actorId:m.id,actionId:ctx.actionId,target:d.target,spell:d.spell,rank,faces,amount,healed,before,after:{hp:t.hp,exhaust:t.exhaust}});
      }else if(d.spell==='Lesser Restoration'){
        if(d.mode==='plague')disease.cure(ctx,d.target,'Lesser Restoration');
        else conditions.get(d.target).delete(d.mode);
        note('lesser-restoration',{actorId:m.id,actionId:ctx.actionId,target:d.target,mode:d.mode});
      }else if(d.spell==='Greater Restoration'){
        const t=body(d.target),before=t.exhaust,n=nutrition.get(d.target);
        if(!n||n.foodLocked+n.waterLocked<t.exhaust)t.exhaust=Math.max(0,t.exhaust-1);
        note('exhaustion-treated',{actorId:m.id,actionId:ctx.actionId,target:d.target,before,after:t.exhaust,infectionUnaffected:true,
          nutritionBlocked:before>0&&before===t.exhaust});
      }else if(d.spell==='Purify Food and Drink'){
        if(distance(actorPosition(m.id).point,d.point)>10){note('spell-center-lost',{actionId:ctx.actionId,paymentRetained:true});return;}
        const result=stock.purify(ctx,d.point);
        note('food-purified',{actorId:m.id,actionId:ctx.actionId,point:d.point,...result});
        if(result.unresolved.length){
          const reason='execution gap: undetermined purification of '+result.unresolved.map(x=>`${x.id} (${x.reason})`).join(', ');
          markGap(reason,{actionId:ctx.actionId,paymentRetained:true,determined:result.items,sourceRef:REFKEY('XPHB:Purify Food and Drink')});
          throw Error(reason);
        }
      }else if(['Create Food and Water','Goodberry'].includes(d.spell)){
        const where=d.spell==='Goodberry'?zone(m.id):d.at;
        if(d.spell==='Create Food and Water'&&distance(actorPosition(m.id).point,d.point)>30){note('spell-center-lost',{actionId:ctx.actionId,paymentRetained:true});return;}
        const created=stock.createFood(ctx,d.spell,where);for(const id of created)groundPoints.set(id,d.spell==='Goodberry'?actorPosition(m.id).point.slice():d.point.slice());
        note('food-created',{actorId:m.id,actionId:ctx.actionId,items:created,delivery:false});
      }else if(d.spell==='Mage Armor'){
        const t=body('Wizard');if(inventory.forActor('Wizard').read().wearingArmor){note('spell-target-lost',{actionId:ctx.actionId,paymentRetained:true});return;}
        const until=clock()+8*HOUR;armor.set('Wizard',{until,actionId:ctx.actionId});t.p.ac=13+t.p.stat[1];
        queue({at:until,kind:'armor-expiry',subject:'Wizard',actionId:ctx.actionId});note('mage-armor',{actionId:ctx.actionId,until,ac:t.p.ac});
      }
    });}}));

  function receiveBatch(ctx,w){
    const {line,target,items:offered,offerId,sourceActor}=w,deadline=line==='medicine'?48600:55800;
    need(recipientBusy.get(target)===offerId,'recipient was not assigned this actual inspection');recipientBusy.delete(target);
    if(!able(target)){note('offer-not-received',{offerId,target});return;}
    const actual=offered.map(id=>inventory.inspect(id));
    if(actual.some(x=>!x?.alive||x.holder!==null||!x.contents||!within(target,x.id,5))){note('offer-goods-lost',{offerId,target});return;}
    const newly=[],witnesses=ids.filter(id=>able(id)&&within(id,target,60)&&visible(id,target)&&!conditions.get(id)?.has('Deafened'));
    for(const x of actual){
      // Custody/placement can change; the original NPC care allocation is not
      // a contribution from the party, even after a round trip or in a mixed batch.
      if(x.ownerNpc){note('receiver-existing-care',{itemId:x.id,ownerNpc:x.ownerNpc,target,offerId});continue;}
      if(accepted.has(x.id))continue; // historical first receipt; later quality changes cannot rewrite it
      if(['spoiled','fungal-mass','vanished'].includes(x.contents.state)){note('receiver-obvious-refusal',{itemId:x.id,target});continue;}
      const units=line==='medicine'?stock.medicine(x,clock()):stock.nutrition(x,clock());
      accepted.set(x.id,{itemId:x.id,line,receiver:target,actionId:ctx.actionId,offerId,sourceActor,at:clock(),before:deadline,witnesses,
        quantity:x.contents.amount,contentsUid:x.contents.uid,qualifiedUnits:units,inTime:clock()<deadline,
        sourceRef:x.contents.sourceRef,stateRevision:x.stateRevision??0});newly.push(x.id);
    }
    for(const id of witnesses)observe(ctx,id,[{sense:'hearing',subject:target,predicate:'received-items',value:newly}]);
    note('actual-receipt',{actorId:sourceActor,actionId:ctx.actionId,offerId,recipient:target,line,items:newly});
  }
  adapters.push(adapter('plague:offer',REF,{
    precheck(o,d){need(ordinary(o.actorId)&&['medicine','provisions'].includes(d.line)&&Array.isArray(d.items)&&d.items.length>0&&new Set(d.items).size===d.items.length,
      'declare actual offered object identities');
      const target=d.line==='medicine'?'clinic-intake':'granary-intake';
      need(able(target)&&within(o.actorId,target,5)&&!recipientBusy.has(target),'actual recipient is unavailable or already inspecting a batch');
      need(d.items.every(id=>{const x=inventory.inspect(id);return x?.alive&&x.contents&&x.holder===null&&within(target,id,5);}),
        'goods must actually be deposited within recipient reach');
      return {channel:'main',duration:6,payment:null,onInterrupt:true};},
    begin:()=>({ok:true,apply:true}),resolve:()=>({ok:true}),interrupt:()=>({ok:true,apply:true}),
    apply:ctx=>effect(ctx,()=>{
      if(ctx.phase==='interrupt'){note('offerer-interrupted',{actorId:ctx.actorId,actionId:ctx.actionId,npcInspectionContinues:true});return;}
      need(ctx.phase==='begin','unexpected offer phase');
      const d=ctx.attempt,target=d.line==='medicine'?'clinic-intake':'granary-intake';recipientBusy.set(target,ctx.actionId);
      queue({at:clock()+6,kind:'receive-batch',line:d.line,target,items:d.items,offerId:ctx.actionId,sourceActor:ctx.actorId});
      note('recipient-inspection-start',{recipient:target,offerId:ctx.actionId,duration:6});
    })}));

  adapters.push(adapter('plague:administer',REFKEY('XDMG:Using a Potion'),{
    precheck(o,d){const x=inventory.inspect(d.itemId);need(ordinary(o.actorId)&&body(o.actorId).bonus&&x?.alive&&x.holder===o.actorId&&
      x.held&&stock.usable(x)&&x.contents.uid===SUPPLY.elixir&&body(d.target)&&!body(d.target).dead&&within(o.actorId,d.target,5),
      'no actual held curative dose, target contact or Bonus Action');return timing.item(o.actorId,'plague:administer',
        {channel:'bonus',duration:6,payment:null,onInterrupt:true});},
    begin:()=>({ok:true,apply:true}),resolve:()=>({ok:true,apply:true}),interrupt:()=>({ok:true,apply:true}),apply(ctx){effect(ctx,()=>{
      if(ctx.phase==='begin'){body(ctx.actorId).bonus=false;stock.consume(ctx,ctx.attempt.itemId,1,'administer-dose');
        sourceCasts.set(ctx.actionId,{item:true,actorId:ctx.actorId,target:ctx.attempt.target});return;}
      const p=sourceCasts.get(ctx.actionId);need(p?.item&&p.actorId===ctx.actorId,'no actual consumed potion');sourceCasts.delete(ctx.actionId);
      if(ctx.phase==='interrupt'||body(p.target).dead||!within(ctx.actorId,p.target,5)){note('potion-target-lost',{actionId:ctx.actionId,doseRetainedAsSpent:true});return;}
      const result=disease.cure(ctx,p.target,'Elixir of Health');
      for(const k of ['Blinded','Deafened','Paralyzed','Poisoned'])conditions.get(p.target).delete(k);
      note('potion-administered',{actionId:ctx.actionId,target:p.target,cured:result.cured});
    });}}));

  const eaterReady=id=>able(id)&&!moving.has(id)&&(npc.has(id)||
    (['light',undefined].includes(party.rests.state(id).active?.activity)&&inventory.forActor(id).read().freeHand));
  function mealReady(id,d){
    const r=party.rests.state(id).active;
    need(eaterReady(id)&&!occupations.has(id),
      'ordinary eating needs the actual awake, stationary person and a free hand');
    if(r)need(r.kind==='short'||r.light+clock()-r.at+1200<=2*HOUR,'this dedicated meal would exceed the actual long-rest light allowance');
    need(typeof d.foodId==='string'&&Array.isArray(d.waterIds)&&d.waterIds.length&&new Set(d.waterIds).size===d.waterIds.length,
      'name actual food and water objects');
    const food=inventory.inspect(d.foodId),water=d.waterIds.map(x=>inventory.inspect(x));
    need(food?.contents?.uid!==SUPPLY.berry,'use the actual Bonus Action to eat a Goodberry, not the ordinary meal');
    need(stock.mealDays(food)>=1&&within(id,d.foodId,5)&&water.every(x=>stock.mealPortion(x)&&x.contents.uid===SUPPLY.water&&within(id,x.id,5))&&
      water.reduce((n,x)=>n+x.contents.amount,0)>=8,'insufficient reachable meal and water');
  }
  function recordMeal(ctx,id,r){const n=nutrition.get(id);need(n,'unbound source nutrition subject');
    n.food+=r.foodDays;n.water+=r.waterPints;if(n.food>=1)n.foodLocked=0;if(n.water>=8)n.waterLocked=0;
    note('actual-meal',{actorId:id,actionId:ctx.actionId,foodDays:r.foodDays,waterPints:r.waterPints,day:n.day});
    if(r.infectedFood){
      const origin='food:'+r.infectedFood,result=disease.expose(ctx,id,origin);
      note('ingested-infected-food',{actorId:id,actionId:ctx.actionId,itemId:r.infectedFood,result,sourceRef:REFKEY('food-decay')});
      if(result.status==='infected')queue({at:clock(),kind:'contacts'});
    }
  }
  function stopMeal(r,cause){
    meals.delete(r.reservation); // terminal job; do NOT clear the physical reservation or estimate the leftovers
    markGap('Interrupted dedicated meal has unresolved partial consumption; its real reserved contents remain unavailable.',
      {actorId:r.subject,actionId:r.reservation,elapsed:clock()-r.startedAt,foodId:r.foodId,waterIds:r.waterIds,cause});
  }
  adapters.push(adapter('plague:meal',REFKEY('XPHB:Malnutrition'),{
    movingStock(){
      for(const r of meals.values())if([r.foodId,...r.waterIds].some(id=>moving.has(inventory.inspect(id)?.holder)))return true;
      return false;
    },
    checkMeals(cancel){
      for(const r of meals.values()){
        const cause=!eaterReady(r.subject)?'eater cannot continue':!stock.mealAvailable(r)?'reserved supplies no longer available within reach':null;
        if(!cause)continue;
        if(npc.has(r.subject))stopMeal(r,cause); // NPC start/finish are world events rather than Session actions
        else cancel(r.reservation,cause);
      }
    },
    precheck(o,d){mealReady(o.actorId,d);return {channel:'exclusive',duration:1200,payment:null,onInterrupt:true};},
    begin:()=>({ok:true,apply:true}),resolve:()=>({ok:true,apply:true}),interrupt:()=>({ok:true,apply:true}),
    apply(ctx){effect(ctx,()=>{
      if(ctx.phase==='begin'){const r=stock.reserveMeal(ctx,ctx.actorId,ctx.attempt.foodId,ctx.attempt.waterIds);
        meals.set(ctx.actionId,r);occupations.set(ctx.actorId,{kind:'meal',actionId:ctx.actionId});return;}
      occupations.delete(ctx.actorId);const r=meals.get(ctx.actionId);need(r,'missing actual meal reservation');
      if(ctx.phase==='interrupt')return stopMeal(r,ctx.reason);
      const result=stock.meal(ctx,r);meals.delete(ctx.actionId);recordMeal(ctx,ctx.actorId,result);
      if(party.rests.state(ctx.actorId).active)party.rests.sync(ctx.actorId);
    });}}));
  adapters.push(adapter('plague:refill',REFKEY('XPHB:Waterskin'),{
    precheck(o,d){const x=inventory.inspect(d.itemId);need(ordinary(o.actorId)&&x?.holder===o.actorId&&x.contents?.uid===SUPPLY.water&&
      x.capacityPints>x.contents.amount&&within(o.actorId,'base-water',5),'no actual refill at the finite base water');
      return {channel:'main',duration:6,payment:null};},resolve:()=>({ok:true,apply:true}),
    apply:ctx=>effect(ctx,()=>stock.fill(ctx,ctx.attempt.itemId))}));
  adapters.push(adapter('plague:eat-berry',REFKEY('XPHB:Goodberry'),{
    precheck(o,d){const x=inventory.inspect(d.itemId);need((d.target===undefined||d.target===o.actorId)&&ordinary(o.actorId)&&body(o.actorId).bonus&&x?.holder===o.actorId&&
      x.held&&x.contents?.uid===SUPPLY.berry&&stock.usable(x),'only the able eater can eat their own held usable berry with a Bonus Action');
      return timing.item(o.actorId,'plague:eat-berry',{channel:'bonus',duration:6,payment:null,onInterrupt:true});},begin:()=>({ok:true,apply:true}),
    resolve:()=>({ok:true,apply:true}),interrupt:()=>({ok:true,apply:true}),apply:ctx=>effect(ctx,()=>{
      if(ctx.phase==='begin'){body(ctx.actorId).bonus=false;return;}
      const x=inventory.inspect(ctx.attempt.itemId);
      if(ctx.phase==='interrupt'||!able(ctx.actorId)||x?.holder!==ctx.actorId||!x.held||!stock.usable(x)){
        note('berry-not-eaten',{actorId:ctx.actorId,actionId:ctx.actionId,bonusSpent:true});return;
      }
      const bite=stock.consume(ctx,x.id,1,'eat-berry');
      const healed=healAmount(body(ctx.actorId),1);recordMeal(ctx,ctx.actorId,bite);
      note('berry-eaten',{actorId:ctx.actorId,actionId:ctx.actionId,healed,oneCreatureDay:true});
    })}));

  const itemAdapters=inventory.adapters({...meta,timing:({actorId,kind,itemId})=>{
    need(!moving.has(actorId),'execution gap: manipulations during an unfinished road/local path need their own activity binding');
    const r=party.rests.state(actorId).active;
    if(r){need(r.activity==='light'&&['hold','stow','drop','take'].includes(kind),'execution gap: this inventory operation is not bound during the current rest activity');
      return {channel:'free',duration:0};}
    need(session.currentTurn(actorId),'ordinary object interaction needs an actual exploration window');
    if(itemId==='cleric-shield')return {channel:'main',duration:6};
    return objectUse.get(actorId)===session.currentTurn(actorId).id?{channel:'main',duration:6}:{channel:'free',duration:0};
  }}).map(a=>({...a,
    precheck(o,d){
      need(d.itemId!=='library-book','execution gap: library custody/collection-ward theft is not part of this slice; ordinary reading is available');
      need(!accepted.has(d.itemId),'execution gap: reclaiming already accepted mission stock needs a recipient/custody binding');
      const x=inventory.inspect(d.itemId);
      need(!x?.contents?.reservedBy,'actual contents are reserved for unfinished work');
      need(!x?.immovable&&!x?.looseLiquid,'execution gap: this bulk store or loose liquid cannot be taken as a one-hand object');
      if(d.itemId==='cleric-shield')need(o.actorId==='Cleric'&&['inventory:hold','inventory:stow'].includes(a.id),
        'execution gap: changed shield wielder or loose/secured attachment needs another physical binding');
      if(a.id==='inventory:drop'&&d.point!==undefined)need(Array.isArray(d.point)&&d.point.length===2&&d.point.every(Number.isFinite)&&
        distance(actorPosition(o.actorId).point,d.point)<=5,'actual ordinary placement must be within reach');
      return a.precheck(o,d);
    },
    begin:()=>({ok:true,apply:true}),apply(ctx,d){effect(ctx,()=>{
      if(ctx.phase==='begin'){const t=session.currentTurn(ctx.actorId);if(t&&ctx.plan.channel==='free')objectUse.set(ctx.actorId,t.id);return;}
      const point=actorPosition(ctx.actorId).point.slice();a.apply(ctx,d);
      if(a.id==='inventory:drop')groundPoints.set(ctx.attempt.itemId,ctx.attempt.point?.slice()??point);
      if(ctx.attempt.itemId==='cleric-shield')body('Cleric').p.ac=16+(inventory.inspect('cleric-shield').held?2:0);
      note('actual-item-operation',{actorId:ctx.actorId,actionId:ctx.actionId,itemId:ctx.attempt.itemId,operation:a.id,point});
    });}}));
  adapters.push(...itemAdapters);

  adapters.push(adapter('plague:world',REF,{
    precheck(){throw Error('source world events are not player declarations');},resolve:()=>({ok:false}),
    world(ctx){const w=worldTokens.get(ctx.attempt.token);need(w&&w.at===clock(),'foreign or replayed world event');
      if(w.kind==='road-pace-lost'&&moving.get(w.subject)?.actionId===w.actionId)
        return {ok:true,apply:true,interruptActors:[w.subject],reason:'current traveler cannot continue at the declared pace'};
      if(w.kind==='depart'){const m=moving.get(w.subject);if(!m||m.actionId!==w.actionId)return {ok:true,apply:true};
        return {ok:true,apply:true,effects:[moveEffect(w.subject,m.from,m.road,`depart:${m.from}>${m.to}`)]};}
      return {ok:true,apply:true};},
    apply(ctx){effect(ctx,()=>{
      const w=worldTokens.get(ctx.attempt.token);need(w&&w.at===clock(),'stale source world token');worldTokens.delete(w.token);
      if(w.kind==='initial-patient'){
        need(disease.initial(ctx,w.subject),'initial case must create an infection');
        initialPatientTokens.set(w.subject,disease.actual(w.subject).infection.token);
      }
      else if(w.kind==='road-pace-lost'){/* interruption handled by the Session after this event */}
      else if(w.kind==='extended-travel'){
        const m=moving.get(w.subject);
        if(m?.actionId===w.actionId&&!body(w.subject).dead){
          const roll=saving(w.subject,10+w.hour-8,'Constitution',ctx);
          note('extended-travel-save',{actorId:w.subject,actionId:m.actionId,day:w.day,hour:w.hour,point:actorPosition(w.subject).point,
            ...roll,sourceRef:REFKEY('XDMG:Travel Pace')});
          if(!roll.success)actualExhaust(ctx,w.subject,1,'extended-travel');
        }
      }
      else if(w.kind==='contacts')contact(ctx);
      else if(w.kind==='food-exposure')stock.contaminate(ctx,stock.all().filter(x=>x.cargo==='provisions'&&position(x.id).known&&
        distance(position(x.id).point,places.base.center)<=20).map(x=>x.id),dice);
      else if(w.kind==='food-decay')stock.decay(ctx,w.itemId,w.expected);
      else if(w.kind==='food-expiry')stock.expire(ctx,w.itemId,w.expected);
      else if(w.kind==='receive-batch')receiveBatch(ctx,w);
      else if(w.kind==='npc-meal-start'){
        const foodId='care-food:'+w.subject,waterId='care-water:'+w.subject,
          food=inventory.inspect(foodId),water=inventory.inspect(waterId);
        if(!able(w.subject)||!stock.usable(food)||!stock.usable(water)||stock.nutrition(food)<1||water.contents.amount<8){
          note('npc-meal-unavailable',{subject:w.subject});
        }else{
          const r=stock.reserveMeal(ctx,w.subject,foodId,[waterId]);meals.set(ctx.actionId,r);
          queue({at:clock()+1200,kind:'npc-meal-finish',subject:w.subject,reservationId:ctx.actionId});
          note('npc-meal-start',{subject:w.subject,actionId:ctx.actionId,duration:1200});
        }
        queue({at:clock()+DAY,kind:'npc-meal-start',subject:w.subject});
      }else if(w.kind==='npc-meal-finish'){
        const r=meals.get(w.reservationId);
        if(!r)return; // an interrupted NPC job is terminal; its reserved stock is not a live receipt
        const result=stock.meal(ctx,r);meals.delete(w.reservationId);recordMeal(ctx,w.subject,result);
      }
      else if(w.kind==='disease-symptoms'||w.kind==='disease-agency'){
        const r=disease.tick(ctx,w.kind,w.subject,w.tokenOfInfection);
        if(r.agency){positionsUnknown.add(w.subject);markGap('Uncured 24-hour compulsive behaviour needs a new movement/agency binding; no Zombie type or Incapacitated was invented.',{subject:w.subject});}
      }else if(w.kind==='armor-expiry'){
        if(armor.get(w.subject)?.actionId===w.actionId){armor.delete(w.subject);body(w.subject).p.ac=10+body(w.subject).p.stat[1];note('mage-armor-expired',{subject:w.subject});}
      }else if(w.kind==='calendar'){
        for(const id of nutrition.keys()){const n=nutrition.get(id);if(n.day>=w.day||body(id).dead)continue;
          if(n.water<4){actualExhaust(ctx,id,1,'dehydration');n.waterLocked++;}
          if(n.food===0){n.daysWithoutFood++;if(n.daysWithoutFood>=5){actualExhaust(ctx,id,1,'malnutrition');n.foodLocked++;}}
          else{n.daysWithoutFood=0;if(n.food<0.5&&!saving(id,10,'Constitution',ctx).success){actualExhaust(ctx,id,1,'malnutrition');n.foodLocked++;}}
          n.day=w.day;n.food=0;n.water=0;
        }
        queue({at:clock()+DAY,kind:'calendar',day:w.day+1});note('civil-day-boundary',{day:w.day});
      }else if(w.kind==='window'){note('supply-window-closed',{line:w.line});}
      else need(w.kind==='depart','unbound source world event kind');
    });}}));

  session=new AdventureSession({actors:[...members().map(m=>({id:m.id,identity:m.identity,io:m.io,zone:'archive'})),...npcRows],
    zones:Object.values(places),edges,sourceSnapshot:party.sourceSnapshot,turnAuthority:turns,
    mechanismEvents:()=>pending.splice(0),adapters,
    knowledgeView:id=>info.projectDecision(id).facts,geometry:{sense:(_id)=>[]},
    verification:{sourceRef:REF,groups:{medicine:initialIds.filter(id=>id.startsWith('medicine:')).length?
      initialIds.filter(id=>id.startsWith('medicine:')):['clinic-intake'],provisions:ids.map(id=>'food:'+id)},
      times:{'medicine-window':48600,'provisions-window':55800}},
    evidenceIdentities:initialIds.filter(id=>id.startsWith('medicine:')||id.startsWith('food:')).map(id=>inventory.evidenceIdentity(id))});
  inventory.bindSession(session);
  stock=bindPlagueSupplies({inventory,initialIds,members:members(),session,catalog:party.catalog,rules:RULES,clock,position,within,permit,queue});stock.registerInitial();
  disease=bindSaprophyticPlague({subjects:[...ids,...npc.keys()],clock,dice,body,
    creature:id=>({type:'Humanoid',diseaseImmune:false,sourceRef:member(id)?'P2:fixed-Human-species':REFKEY('MM:Commoner')}),
    save:saving,queue,permit,exhaust:actualExhaust,record:e=>records.push(copy(e)),sourceRef:REFKEY('plague')});
  for(const m of members())drops.set(m.id,bindAutomaticDrops({inventory:inventory.forActor(m.id),actor:m.actor,session,catalog:party.catalog,
    unconsciousState:c=>({actor:m.actor,session,at:clock(),status:party.rests.state(m.id).active?.activity==='sleep'?'active':'inactive',sourceRef:REFKEY('XPHB:Long Rest')}),
    physicalState:c=>({actor:m.actor,session,at:clock(),size:'M',hands:2,holdingModel:'separate-items',dropExceptions:'none',
      sourceRef:'P2:fixed-Human-separate-hands',zeroHpResponse:'unconscious',zeroHpSourceRef:ZERO_HP,deathGrip:'releases-loose-items',
      held:c.held.map(x=>({id:x.id,mode:x.shield?'equipped-shield':'loose',shieldEquipped:x.shield===true,
        ...(x.shield?{retention:'secured-without-grip'}:{}),sourceRef:inventory.inspect(x.id).sourceRef}))})}));
  // Normalize the source profile's intended Mage Armor to actual unbuffed AC.
  const wizard=member('Wizard').actor;
  need(wizard.p.ac===13+wizard.p.stat[1],'changed standard Wizard profile AC');wizard.p.ac=10+wizard.p.stat[1];
  function sleepPreflight(id){
    need(!moving.has(id)&&!occupations.has(id)&&!session.currentTurn(id)&&!positionsUnknown.has(id),
      'actual action/movement must finish before this rest boundary');
    const a=body(id);need(Number.isSafeInteger(a.exhaust)&&a.exhaust>=0&&a.exhaust<=5&&!a.dead&&a.hp>0,'invalid actual rest body');
    for(const h of inventory.forActor(id).read().held){const x=inventory.inspect(h.id);
      need(!x.shield||x.id==='cleric-shield'&&id==='Cleric'&&x.securedWithoutGrip===true,
        'execution gap: held shield attachment must be established before entering sleep');}
  }
  const originalRest={begin:party.rests.begin.bind(party.rests),resume:party.rests.resume.bind(party.rests),
    activity:party.rests.activity.bind(party.rests),finish:party.rests.finish.bind(party.rests),apply:party.rests.apply.bind(party.rests)};
  Object.defineProperties(party.rests,{
    begin:{value(id,kind,{activity=kind==='long'?'sleep':'light'}={}){
      need(!moving.has(id)&&!occupations.has(id)&&!session.currentTurn(id),'actual work must end before a rest');
      if(activity==='sleep')sleepPreflight(id);
      const result=originalRest.begin(id,kind,{activity});
      if(activity==='sleep'){prone.add(id);dropNow(id);}
      note('actual-rest-start',{actorId:id,kind,activity});return result;
    }},
    resume:{value(id,{activity='sleep'}={}){
      if(activity==='sleep')sleepPreflight(id);
      const result=originalRest.resume(id,{activity});if(activity==='sleep'){prone.add(id);dropNow(id);}
      note('actual-rest-resume',{actorId:id,activity});return result;
    }},
    activity:{value(id,next){
      if(next==='sleep')sleepPreflight(id);
      const result=originalRest.activity(id,next);if(next==='sleep'){prone.add(id);dropNow(id);}
      note('actual-rest-activity',{actorId:id,activity:next});return result;
    }},
    finish:{value(id){
      const kind=party.rests.state(id).active?.kind,result=originalRest.finish(id);
      if(result.recovery)recoveryOwners.set(result.recovery,{id,kind:result.status==='interrupted'?'short':kind});
      return result;
    }},
    apply:{value(receipt){const owner=recoveryOwners.get(receipt);if(owner?.kind==='long')restApplying.add(owner.id);
      let r;try{r=originalRest.apply(receipt);}finally{if(owner)restApplying.delete(owner.id);}
      if(r.status==='applied'){
      lastRestEvents.set(r.event.actorId,r.event);note('actual-rest-recovered',{actorId:r.event.actorId,event:r.event});}
      return r;
    }}
  });
  // Initial conditions are actual source-world events, never player flags or
  // a hidden preparation reset. All later events share this same Session.
  for(const row of npcRows){if(npc.get(row.id).initialInfected)queue({at:0,kind:'initial-patient',subject:row.id});
    queue({at:57600,kind:'npc-meal-start',subject:row.id});}
  queue({at:0,kind:'contacts'});queue({at:14400,kind:'calendar',day:1});
  if(contaminatedFood)queue({at:45000,kind:'food-exposure'});
  queue({at:48600,kind:'window',line:'medicine'});queue({at:55800,kind:'window',line:'provisions'});
  session.advanceTo(0);

  function ownTurn(id){
    const current=session.currentTurn(id);if(current)return current;
    need(ordinary(id),'no ordinary actor turn while resting, dead, or in an unresolved physical state');
    const at=session.nextOwnTurnAt(id);session.scheduleOwnTurn({actorId:id,at,sourceRef:'P2:authored-six-second-exploration-action-window'});
    session.advanceTo(at);return session.currentTurn(id);
  }
  const settle=id=>{const t=session.currentTurn(id);if(t)session.advanceTo(t.at+6);};
  function claim(id,spell,{route='slot',rank}={}){
    const m=member(id);need(m,'actual caster required');
    const grants=m.sourceInventory.filter(g=>g.resource===spell&&g.families?.includes(route)&&g.grantId);
    need(grants.length,'no qualified source grant for requested spell family');
    return {spell,grantId:grants[0].grantId,route,...(rank===undefined?{}:{rank})};
  }
  function start(id,attempt,{turn=true}={}){
    // Only this actual execution request may request a new own turn. Queries,
    // views and source price enumeration never advance or refresh it.
    session.advanceTo(clock());
    if(turn&& !['plague:study','plague:travel','plague:meal'].includes(attempt.adapterId)&&!party.rests.state(id).active)ownTurn(id);
    const q=session.quotes(id,attempt)[0];need(q,'no currently executable declaration');
    const actionId=session.start(q);return {actionId,due:clock()+q.duration,duration:q.duration};
  }
  function act(id,attempt,options){const r=start(id,attempt,options);session.advanceTo(r.due);
    const e=session.audit().findLast(e=>e.actionId===r.actionId&&['completion','failure','interrupted'].includes(e.type));
    return {actionId:r.actionId,at:clock(),status:e?.type??'pending'};}
  function prepare(id,event,ordinaryPrepared){
    need(knows(id,'read'),'this example informed-preparation request needs the actually read source brief');
    member(id).prepare(event,ordinaryPrepared);note('actual-preparation',{actorId:id,eventId:event.id,ordinaryPrepared});
  }
  function publicView(id){
    const me=actorPosition(id),visibleBodies=[...ids,...npc.keys()].filter(x=>x!==id&&visible(id,x)).map(x=>({id:x,
      zone:zone(x),point:actorPosition(x).point,dead:body(x).dead,wounded:body(x).hp<body(x).p.hp,
      symptoms:disease.publicSymptoms(x),prone:prone.has(x)}));
    return copy({now:clock(),actorId:id,own:session.view(id).observation.own,position:me,prone:prone.has(id),
      knowledge:info.projectDecision(id),visibleBodies,
      supplies:stock.all().filter(x=>x.holder===id||position(x.id).known&&visible(id,x.id)).map(x=>stock.publicItem(x,id)),
      briefing:{layout,medicalDemand,medicineDeadline:48600,provisionsDeadline:55800,ordinaryFoodDemand:120,
        sites:Object.fromEntries(['archive','base','clinic','granary'].map(id=>[id,places[id].center.slice()])),
        normalization:'one Medium-creature day of source-proven nourishment per demand unit',initialPriorDayNutritionSatisfied:true,
        lighting:'P2: bright reading/receiving areas; the known good roads have at least clear-moon dim light during the initial night. No darkness/navigation encounter is silently resolved.'},
      ownMeal:nutrition.get(id),received:[...accepted.values()].filter(r=>r.witnesses.includes(id)).map(r=>({itemId:r.itemId,line:r.line,recipient:r.receiver,at:r.at})),
      supportedEffects:[...SPELLS],coverage:'logistics/individual-contagion slice only; all cave and regional completion remain unbound'});
  }
  function report(){
    const receipts=[...accepted.values()],medicine=receipts.filter(x=>x.line==='medicine'&&x.inTime).reduce((n,x)=>n+x.qualifiedUnits,0),
      provisions=receipts.filter(x=>x.line==='provisions'&&x.inTime).reduce((n,x)=>n+x.qualifiedUnits,0);
    const medicalCures=disease.history().filter(e=>e.kind==='individual-cure'&&e.cured);
    const currentPatients=medicalDemand==='patients'&&['patient-a','patient-b'].every(id=>
      medicalCures.some(e=>e.subject===id&&e.token===initialPatientTokens.get(id)&&e.at<48600));
    return copy({complete:false,rankEligible:false,medicalDemand,now:clock(),sourceSnapshot:party.sourceSnapshot,
      partial:{medicineReserve:medicine>=2,medicineReserveUnits:medicine,provisions:provisions>=120,nourishmentUnits:provisions,
        currentPatientsTreated:currentPatients,supplyLine:(medicalDemand==='patients'?currentPatients:medicine>=2)||provisions>=120},
      unbound:['L1/L3/L7 investigators and rescue','both L9 guards','L11 full encounter','Thunderwing consent and expiry',
        'regional severance and later recurrence confirmation','other legal spell/item/effect methods without a qualified handler'],
      executionGaps:gaps,sessionAssessment:session.assessment(),receipts,medicalCures:[...medicalCures],
      health:[...ids,...npc.keys()].map(id=>({id,hp:body(id).hp,exhaust:body(id).exhaust,dead:body(id).dead})),
      disease:disease.history(),inventory:inventory.history(),records});
  }
  return Object.freeze({party,session,inventory,dice,stock,disease,body,position,records,ownTurn,settle,claim,start,act,prepare,
    lastRestEvent:id=>lastRestEvents.get(id)??null,publicView,report,choices:copy(CHOICES),
    scope:{sourceRules:RULES,actionTiming,rankEligible:false,complete:false,
      timeResolutionSeconds:1,localMovement:'actual integral-second path positions; six-second own action windows, not general out-of-combat turns',
      berryWeightLb:0.01,tomeWeightLb:3,cargoContainer:'Actual 30-lb-capacity Backpacks (5 lb each), an explicit ordinary-loan correction from the design sacks; no floating unheld sack assumption.',
      foodExposure:'Optional P2 spores in the actual 20-ft base receiving court at fixed t45000, using current physical points, not last Session waypoint labels.',
      initialNpcCare:'Finite two-day portions allocated out of the same 168-lb/120-gallon reserve.',
      targetEffects:'Healing preserves independent Incapacitated and Prone; individual cure is not regional severance.',
      sourceAgency:'Uncured 24-hour compelled movement is an explicit active execution gap, not a Zombie conversion or ordinary failure.'}});
}
