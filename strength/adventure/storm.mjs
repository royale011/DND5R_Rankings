// Conditional, source-bound 2D mechanism fixture. This is not the whole cove map
// and never certifies a ranking score for bypassing its unimplemented encounters.
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {basename} from 'node:path';
import {fileURLToPath} from 'node:url';
import {isDeepStrictEqual as equal} from 'node:util';
import {AdventureSession} from './session.mjs';
import {registerOwnTurns} from './own-turn-binding.mjs';
import {evaluateObjectives} from './objectives.mjs';
import {cardContracts} from './card_contracts.mjs';
import {rescuePolicy, evacuationPolicy} from './storm_policy.mjs';
import {createStormFire} from './storm_fire.mjs';

const check=(x,m)=>{if(!x)throw Error(m);};
const root=new URL('./',import.meta.url),read=n=>readFileSync(new URL(n,root));
const sha=x=>createHash('sha256').update(x).digest('hex');
const manifest=read('manifest.json'),edition=sha(manifest);
check(edition===basename(fileURLToPath(root)),'wrong Storm address');
for(const [file,h] of Object.entries(JSON.parse(manifest)))check(sha(read(file))===h,'changed Storm member '+file);
const binding=JSON.parse(read('storm.json')),{native,rules,growth,picks}=binding;
const lib=n=>import(new URL(`../${native}/adventure/${n}.mjs`,root));
const [{openParty},{Dice},{createInformationState,createInformationResolver}]=await Promise.all(
  ['party_source','native','information'].map(lib));
const REF='project:2D-conditional-storm-v2',TEST=['tests/test_adventure_storm.py','tests/adventure_storm.mjs'];
const ref=k=>rules[k].ref;
const observed=(subject,field,value)=>({kind:'observed',subject,field,value});
const victims=['pinned','unconscious','kitchen'],gems=['B6-gem','B13-gem'];
const pcIds=['wizard','cleric','warlock','rogue'];
const fields=['vitality','freedom','consciousness','fire','initiative','bucket','mount','visibility','briefing'];
const plain=x=>structuredClone(x);
export const assumptions=Object.freeze({
  fire:'Authored point map, 5-ft contact, clear rescue walking lanes, three exposed timber-fire boxes in a 40-ft hall, roof at z=10 and a separately walled kitchen. Rain uses actual origins, range, cube containment, exposure and Total Cover. Roof/kitchen/sealed-ember comparisons can remain burning despite a third-level cast. The damaged roof collapses at the end of round 3 (independent round-2/4 comparisons), even if flames were doused. Smoke is descriptive here. No action by any PC reproduces the printed three deaths; partial rescue after collapse has unbound injury/continuation. Post-collapse fire geometry is unbound.',
  initiative:'XPHB own turns: one action, one available bonus action, actual speed, one free object interaction. Existing bindOwnTurns calls the same Cold Actor.round/beginTurn/endTurn. Action casts resolve on the initiative slot; their source IO still pays the printed action cost. Identical Commoners share a rolled count but each has a distinct turn, state and position. Ties are resolved by the declared ID order. No default combat dispatcher or automatic Guidance.',
  equipment:'Explicit light-load scenario: every PC carries a 10-lb personal kit, one Crowbar (held), and each caster one Component Pouch; Rogue also carries Thieves Tools. These are the entire represented carried load; armor, shields, weapons and additional packs are left at lodging in this fixture. Purchased tools use an authored 150-GP allocation. Native profile AC is not an equipped-armor or Mage Armor proof and is unused. Crowbar leverage is available at this beam/frame. Strength scores come from original growth, not reversed modifiers. Nelida is an authored 130 lb, with an independent 90-lb comparison.',
  helpers:'Two cooperative Commoners with distinct half-cubic-foot Buckets start at the sea. Actual rescue work activates their water effort. An outside Influence attempt or water spell activates two distinct altruistic rescuers; a successful rally forms the bucket crew. Everyone shares Common here. Each helper moves, fills/throws or attempts rescue on its own turn. Water workers stop when the bound fire is doused. The source gives no quantitative bucket-extinguishing timetable, so ordinary bucket work leaves the aftermath timing unbound, rather than inventing a threshold or wait.',
  travel:'All branches share t=0 at 1 AM in lodging, an actual 8-hour Long Rest, then a 30-ft/6-second walk: fire arrival at 9:00:06 AM, nightfall at 6 PM (t=61200). Optional water preparation is fixed before any fire observation and replaces one ordinary preparation only on that receipt. Six miles each way at Normal coastal pace takes two hours each way. The single outbound safety window lasts exactly 3600 seconds from first arrival at the midpoint; later start/interruptions cannot manufacture an extra hour. Cove connectors use Slow pace. No cove rest is supplied. The printed return is uneventful.',
  cove:'Default stops at the unbound printed cove approach. Explicit layout="covered-fixture" enables a CONDITIONAL physical test corridor, not map 7.2: two 10-ft covered B6 segments, a 1200-ft/6-minute connector, and two 10-ft B13 segments behind solid stone trophy alcoves. It does not establish that those continuous covers/connectors or a bypass of B1/B2/B7–B12 exist in the printed adventure. Whole-card assessment therefore always leaves the vane component unscorable. Local B6 and B13 source guards remain present and every move/action is checked against their actual senses.',
  senses:'B6 has four Pirates, two Mages, an Assassin. B13 has the Adult Black Dragon 40 ft above the floor and three Darkmantles at the 80-ft ceiling. Total Cover blocks Blindsight; three-quarters cover within 60 ft does not. Passive Perception is compared to hiding only after a qualified perceptual channel exists. The named fixture audibility map excludes footsteps at entry alcoves and beyond the indicated 30-ft local contacts; this is an explicit project condition, NOT a RAW hearing limit or an inference from Total Cover. The audible comparison binds a hearing channel explicitly; unknown acoustics instead leaves a detection gap. No other sensory channel is silently invented. Darkness begins only with the unbound combat response.',
  installation:'The Mayor stays at the vane and helps. Authored fixed maintenance rungs reach the 20-ft eye sockets, 40 ft of climbing movement, not a source-granted Fly effect. Each distinct carried gem is actually placed in its socket through an object interaction; a second interaction can use Utilize on the SAME turn. No added installation DC, ritual or overnight wait.'
});

export function openStorm({seed=1,collapseRound=3,nightfall=32400,layout='printed-map-unbound',
  b13Cover='total',nelidaWeight=130,crowbars=true,tools=true,pouches=true,helperResponse=true,prepareWater=false,fireLayout='open-hall',acoustics='fixture'}={}){
  check(Number.isSafeInteger(seed)&&seed>=0&&seed<=0xffffffff&&[2,3,4].includes(collapseRound)&&
    Number.isSafeInteger(nightfall)&&nightfall>collapseRound*6&&['printed-map-unbound','covered-fixture'].includes(layout)&&
    ['total','three-quarters'].includes(b13Cover)&&['fixture','audible','unbound'].includes(acoustics)&&[90,130].includes(nelidaWeight)&&
    [crowbars,tools,pouches,helperResponse,prepareWater].every(v=>typeof v==='boolean'),'unsupported Storm fixture');
  const fireAt=28806,nightAt=28800+nightfall;
  const flames=createStormFire(fireLayout);
  let session,party,turns,info,informationPermit=null,lease=null,serial=0,invRevision=0,fireStarted=false,collapsed=false,fireOut=false,
    helped=false,waterActive=false,rescuersActive=false,briefed=false,alarm=false,sensingGap=false,fireDone=false,restEnd=null,restPermit=null;
  const clock=()=>session?.now??0,dice=new Dice(seed),gaps=new Set(),checks=[],turnLog=[],restReceipts=[];
  const hidden=new Map(),carry=new Map(),held=new Map(),freeObjects=new Map(),restUsed=new Set(),known=new Map(),unresolved=new Set();
  const dialogueHandles=new Map(),speakerBusy=new Map(),dialogues=[];
  const npc=new Map(),initial=[],equipment=[];
  const coords={ 'fire-safe':[0,0,0],doorstep:[5,0,0],entry:[10,0,0],aisle:[15,0,0],beam:[20,0,0],
    'bar-half':[20,5,0],bar:[20,10,0],door:[30,0,0],kitchen:[35,0,0],sea:[-10,0,0],
    square:[-40,0,0],vane:[-40,0,20],lodging:[-30,0,0],offstage:[-1000,0,0],'rest-stop':[0,0,0],cove:[0,0,0],
    'B6-entry':[0,0,0],'B6-cover':[10,0,0],'B6-door':[20,0,0],'B6-room':[25,0,0],
    'B13-entry':[0,0,0],'B13-cover':[10,0,0],'B13-hoard':[20,0,0]};
  const fireZones=new Set(['doorstep','entry','aisle','beam','bar-half','bar','door','kitchen']);
  const paths=[['fire-safe','doorstep',5],['doorstep','entry',5],['entry','aisle',5],['aisle','beam',5],
    ['beam','bar-half',5],['bar-half','bar',5],['beam','door',10],['door','kitchen',5],
    ['fire-safe','sea',10],['fire-safe','square',40],['square','vane',20],['lodging','fire-safe',30],
    ['square','rest-stop',15840],['rest-stop','cove',15840],['cove','square',31680],
    ['cove','B6-entry',30],['B6-entry','B6-cover',10],['B6-cover','B6-door',10],['B6-door','B6-room',5],
    ['B6-entry','B13-entry',1200],['B13-entry','B13-cover',10],['B13-cover','B13-hoard',10]];
  const links=paths.flatMap(([a,b,ft])=>[[a,b,ft],[b,a,ft]]).map(([from,to,ft])=>({id:from+'>'+to,from,to,ft,sourceRef:REF}));
  const link=(from,to)=>links.find(e=>e.from===from&&e.to===to);
  const at=id=>session?session.position(id).at:initial.find(x=>x.id===id)?.zone??equipment.find(x=>x.id===id)?.zone??null;
  function addNpc(id,profile,zone,extra={}){
    const p=rules[profile].row,r={id,profile,zone,hp:p.hp.average,dead:false,unconscious:false,prone:false,
      pinned:false,locked:false,rev:0,speed:p.speed.walk,strength:p.str,initiative:Math.floor((p.dex-10)/2),...extra};
    r.stage={zone,unconscious:r.unconscious,prone:r.prone,pinned:r.pinned,locked:r.locked};
    r.unconscious=r.prone=r.pinned=r.locked=false;
    npc.set(id,r);
    const io=Object.freeze({snapshot:()=>({version:JSON.stringify([r.rev,r.hp,r.dead,r.unconscious,r.prone,r.pinned,r.locked]),
      state:{hp:r.hp,maxHp:p.hp.average,dead:r.dead,incapacitated:r.unconscious,speed:r.unconscious||r.pinned?0:r.speed,
        sourceRef:ref(profile)}}),enumerate:()=>[],commit:()=>false});
    initial.push({id,role:'npc',identity:profile,zone:extra.outsideFire?zone:'offstage',io});
  }
  addNpc('pinned','Commoner','beam',{name:'Brezo Breezewave',pinned:true});
  addNpc('unconscious','Commoner','bar',{name:'Nelida Adler',unconscious:true,prone:true});
  addNpc('kitchen','Knight','kitchen',{name:'Rubert Forrester',locked:true});
  for(const id of ['bucket-1','bucket-2','rescuer-1','rescuer-2'])addNpc(id,'Commoner','sea');
  addNpc('mayor','Noble','square',{name:'Mayor Gale Whittenby',outsideFire:true});
  const physical={};
  for(let i=0;i<pcIds.length;i++){
    const id=pcIds[i];held.set(id,[]);
    equipment.push({id:id+'-kit',kind:'item',holder:id});physical[id+'-kit']={name:'personal kit',lb:10};
    if(crowbars){equipment.push({id:id+'-crowbar',kind:'item',holder:id});physical[id+'-crowbar']={name:'Crowbar',lb:5};held.get(id).push(id+'-crowbar');}
    if(i<3&&pouches){equipment.push({id:id+'-pouch',kind:'item',holder:id});physical[id+'-pouch']={name:'Component Pouch',lb:2};}
    if(i===3&&tools){equipment.push({id:'rogue-tools',kind:'item',holder:id});physical['rogue-tools']={name:"Thieves' Tools",lb:1};}
  }
  for(const id of ['bucket-1','bucket-2']){
    equipment.push({id:id+'-pail',kind:'item',holder:id});physical[id+'-pail']={name:'Bucket',lb:2,water:0};held.set(id,[id+'-pail']);
  }
  const holder=id=>!gems.includes(id)&&!equipment.some(e=>e.id===id)?null:
    session?session.position(id).holder:equipment.find(e=>e.id===id)?.holder??null;
  const items=id=>equipment.filter(e=>holder(e.id)===id).map(e=>e.id);
  const load=id=>items(id).reduce((n,k)=>n+(physical[k]?.lb??0),0);
  const carries=id=>[...carry].find(([,carrier])=>carrier===id)?.[0]??null;
  const handCount=id=>(held.get(id)?.length??0)+Number(!!carries(id));
  const startZone='lodging';
  const members=pcIds.map((id,i)=>({id,pick:picks[i],zone:startZone,lastLongRestFinished:null,inventory:{
    read:()=>({revision:invRevision,canSpeak:true,freeHand:handCount(id)<2,
      held:(held.get(id)??[]).map(k=>({id:k})),carried:[...items(id),...gems.filter(g=>holder(g)===id)].map(k=>({id:k}))}),
    allows:(_spell,c)=>(!c.somatic||handCount(id)<2)&&c.materials.every(m=>
      !m.consumed&&!m.minCp&&holder(id+'-pouch')===id&&handCount(id)<2)
  }}));
  party=openParty({members,clock,dice,createInformationState,bindInformation:state=>info=createInformationResolver({state,
    opportunities:[{id:'interview',method:'interview',label:'Ask a rescued survivor',targets:victims},
      {id:'observe',method:'observe',label:'Observe actual visible people'}],adapters:{
      now:clock,quote:r=>({ok:!!informationPermit&&(r.method==='interview'||r.method==='observe'&&informationPermit.kind==='observation'),token:{actionId:informationPermit?.actionId??null}}),
      pay:({request,token,reservation})=>{
        const ok=!!informationPermit&&request.actor===informationPermit.actorId&&token.actionId===informationPermit.actionId&&
          reservation.actionId===informationPermit.actionId&&(informationPermit.kind==='observation'||
            informationPermit.phase==='resolve'&&clock()-informationPermit.startedAt===6);
        return {ok,costs:ok&&informationPermit.kind!=='observation'?[{actor:request.actor,exclusiveSeconds:6,actionId:token.actionId}]:[]};
      },time:(_r,charge)=>informationPermit?.kind==='observation'&&charge({actionId:informationPermit.actionId})?{status:'completed'}:{status:'denied'},
      geometry:({actor,op})=>op==='observe'?{ok:informationPermit?.kind==='observation'&&actor===informationPermit.actorId,scope:'Storm actual arrival',senses:['sight']}:
        {ok:op==='interview'&&informationPermit?.phase==='resolve'&&at(actor)==='fire-safe'&&at(informationPermit.attempt.target)==='fire-safe',scope:'Respite aftermath'},
      perceive:({observer})=>{
        check(informationPermit?.kind==='observation'&&observer===informationPermit.actorId,'unbound Storm sight event');
        return {observations:[...[...npc.keys()].filter(id=>canSeePerson(observer,id)).map(subject=>({sense:'sight',subject,predicate:'identity',value:true})),
          ...visible(observer).rescueSignals.map(s=>({sense:'sight',subject:s.id,predicate:'rescue-condition',value:rescueCondition(s)}))]};
      },
      contact:({actor,target,op,args})=>{
        const eligible=victims.includes(target)&&args.question==='What happened here?'&&fireOut&&able(target)&&at(target)==='fire-safe'&&at(actor)==='fire-safe';
        if(op==='assess')return {present:eligible,communicates:eligible,knows:eligible,willingness:eligible?'willing':'refuses',
          creatureType:'Humanoid',scope:'source rescued-survivor account'};
        check(op==='reply'&&eligible,'unbound survivor reply');
        return {claims:[target==='pinned'?{subject:'raid',predicate:'black-dragon-seen',value:true}:
          target==='unconscious'?{subject:'Sablewing',predicate:'rumor',value:'Killed prior followers and abandoned the old inland lair'}:
            {subject:'Sablewing',predicate:'reported-allies',value:'Three Darkmantles that create Darkness'}]};
      },skill:()=>({unsupported:'Only the printed willing rescued-survivor exchange is bound'})
    }})});
  turns=registerOwnTurns(party);
  const member=id=>party.actors.find(m=>m.id===id),able=id=>{
    const s=member(id)?.io.snapshot().state??initial.find(a=>a.id===id)?.io.snapshot().state;
    return !!s&&s.hp>0&&!s.dead&&!s.incapacitated&&!unresolved.has(id);
  };
  const baseSpeed=id=>member(id)?.actor.p.speed??npc.get(id).speed;
  const strength=id=>member(id)?growth[members.find(m=>m.id===id).pick].scores[0]:npc.get(id).strength;
  const speed=id=>{
    const n=npc.get(id);if(!able(id)||n?.pinned||carry.has(id))return 0;
    return carries(id)&&load(id)+nelidaWeight>strength(id)*15?Math.min(5,baseSpeed(id)):baseSpeed(id);
  };
  const leaseFor=id=>lease?.id===id&&lease.at===clock()?lease:null;
  const channelFree=(id,ch)=>{
    const t=leaseFor(id);if(!t||!able(id)||party.actors.some(m=>m.id===id)&&party.rests.state(id).active)return false;
    if(member(id))return turns.currentTurn(id)!==null&&turns.actionAllowed(id,{channel:ch,occupancy:0});
    return !t.used.has(ch);
  };
  const distance=(a,b)=>Math.hypot(...coords[a].map((v,i)=>v-coords[b][i]));
  const local=id=>fireZones.has(at(id))||at(id)==='fire-safe'||at(id)==='sea';
  const nearby=(a,b)=>at(a)===at(b)||local(a)&&local(b)&&distance(at(a),at(b))<=5;
  const canSeePerson=(a,b)=>at(a)===at(b)||local(a)&&local(b)&&
    !(npc.get('kitchen').locked&&(at(a)==='kitchen'||at(b)==='kitchen'))&&
    (fireZones.has(at(a))||['fire-safe','sea'].includes(at(a))&&['fire-safe','sea'].includes(at(b)));
  const physicalChecks=(id,skill,dc,adv=false)=>{
    const m=member(id),n=npc.get(id),p=m?.actor.p;
    let modifier=skill==='Tools'?growth[members.find(x=>x.id===id)?.pick]?.sleightModifier:
      m?p.mod[skill]:skill==='Athletics'?Math.floor((n.strength-10)/2):0;
    check(Number.isFinite(modifier),'missing actual skill modifier '+skill);
    const trained=m&&(skill==='Tools'?growth[members.find(x=>x.id===id).pick].sleightProficient:p.trained.has(skill));
    const floor=p?.cls==='Rogue'&&trained?10:1;
    const faces=[dice.die(20),...(adv?[dice.die(20)]:[])],raw=Math.max(...faces),face=Math.max(floor,raw),total=face+modifier;
    const result={actorId:id,at:clock(),skill,dc,faces,floor,face,modifier,total,passed:total>=dc,
      sourceRef:skill==='Tools'?ref('tools'):m?m.selection:ref(n.profile)};checks.push(result);return result;
  };
  const operation=(id,sourceRef,opts)=>({id,edition,sourceRef,testRefs:TEST,observes:fields,propose:()=>[],begin:()=>({ok:true}),...opts});
  const restCall=(method,args)=>{check(!restPermit,'nested Storm rest');restPermit=method;
    try{return party.rests[method](...args);}finally{restPermit=null;}};
  const clean=d=>{const {adapterId,...x}=d;return x;};
  function moveEffect(ids,from,to){
    const transported=[...ids,...equipment.filter(e=>ids.includes(holder(e.id))).map(e=>e.id),...gems.filter(g=>ids.includes(holder(g)))];
    return {kind:'transfer',mode:'movement',edgeId:from+'>'+to,from,to,ids,capacity:transported.length,
      loads:transported.map(id=>({id,units:1}))};
  }
  const custody=(id,fromHolder,toHolder,where)=>({kind:'custody',entityId:id,fromHolder,toHolder,at:where});
  const missing=(reason,part='vane')=>gaps.add(JSON.stringify({part,reason,sourceRef:REF}));
  const rescueCondition=s=>{const k={pinned:'pinned',unconscious:'unconscious',kitchen:'locked'}[s.id];
    check(k&&typeof s[k]==='boolean','missing observed rescue condition');return {[k]:s[k]};};
  function rescueHistory(id){
    const rows=new Map();
    for(const f of info.projectDecision(id).facts)if(f.predicate==='rescue-condition')rows.set(f.subject,{id:f.subject,...f.value,observedAt:f.at});
    return [...rows.values()];
  }
  function visible(id){
    const zone=at(id),t=leaseFor(id);
    return {at:zone,turn:t?{id:t.token,remainingFt:Math.max(0,t.movement-t.moved),main:channelFree(id,'main'),bonus:channelFree(id,'bonus')}:null,
      exits:links.filter(e=>e.from===zone&&(!fireZones.has(e.to)||!collapsed)&&
        (!(['door','kitchen'].includes(e.from)&&['door','kitchen'].includes(e.to))||!npc.get('kitchen').locked)&&
        (!( ['B6-door','B6-room'].includes(e.from)&&['B6-door','B6-room'].includes(e.to))||doorOpen)).map(e=>({to:e.to,ft:e.ft})),
      people:[...npc.values()].filter(n=>nearby(id,n.id)).map(n=>({id:n.id,name:n.name??n.id,unconscious:n.unconscious,pinned:n.pinned,
        locked:n.locked,prone:n.prone,at:at(n.id)})),
      seenPeople:[...npc.values()].filter(n=>canSeePerson(id,n.id)).map(n=>({id:n.id,distanceFt:distance(zone,at(n.id))})),
      rescueSignals:fireZones.has(zone)?[{id:'pinned',at:'beam',pinned:npc.get('pinned').pinned},
        {id:'unconscious',at:'bar',unconscious:npc.get('unconscious').unconscious},
        {id:'kitchen',at:'door',locked:npc.get('kitchen').locked}]:[],
      // Historical perception, not a current referee snapshot or an arrival
      // receipt. In this legacy field, "locked" means the jammed kitchen frame.
      rescueHistory:rescueHistory(id),
      objects:[...gems,...equipment.map(x=>x.id)].filter(k=>at(k)===zone).map(k=>({id:k,holder:holder(k),
        name:gems.includes(k)?'blue sapphire':physical[k].name,...(physical[k]?.water!==undefined?{water:physical[k].water}:{})})),
      cover:zone.startsWith('B6-')||zone==='B13-entry'?'total':zone.startsWith('B13-')?b13Cover:null,
      // Total Cover also blocks the PC's view. Referee contact records, with
      // true senses/perception, are not passed through this policy boundary.
      guards:zone.startsWith('B13-')&&!zone.endsWith('entry')&&b13Cover!=='total'?b13Guards.map(g=>({id:g.id,point:g.point})):[],
      sounds:zone.startsWith('B6-')?['drunken singing']:[],
      flames:local(id)&&clock()>=fireAt?flames.visible():[],
      fireOut:local(id)&&flames.visible().every(p=>p.out),collapsed,alarm,briefed:known.get(id)?.includes('mayor-request')??false};
  }
  function action(id,sourceRef,offers,resolve,apply=()=>{}){
    return operation(id,sourceRef,{propose:offers,precheck(o,d){
      check(offers(o).some(x=>equal(x,clean(d))),'no current '+id);
      return {channel:d.channel??'main',duration:0,occupancy:0,payment:null,turn:leaseFor(o.actorId).token};
    },begin:()=>({ok:true,apply:true}),resolve,apply(ctx,result){
      if(ctx.phase==='begin'){
        if(npc.has(ctx.actorId))lease.used.add(ctx.plan.channel);
        if(ctx.plan.channel==='free'&&['hold','stow','take','give','install','open-door'].includes(ctx.attempt.adapterId))freeObjects.set(ctx.actorId,lease.token);
        if(ctx.plan.channel==='bonus'&&member(ctx.actorId))member(ctx.actorId).actor.bonus=false;
      }else apply(ctx,result);
    }});
  }
  let unlocked=false,doorOpen=false;
  const b6Guards=[...Array.from({length:4},(_,i)=>({id:'pirate-'+(i+1),kind:'Pirate',point:[10,15+i*5,0]})),
    ...Array.from({length:2},(_,i)=>({id:'mage-'+(i+1),kind:'Mage',point:[10,35+i*5,0]})),{id:'assassin',kind:'Assassin',point:[20,20,0]}];
  const b13Guards=[{id:'Sablewing',kind:'Adult Black Dragon',point:[20,20,40]},
    ...Array.from({length:3},(_,i)=>({id:'darkmantle-'+(i+1),kind:'Darkmantle',point:[10+i*10,10,80]}))];
  const contactLog=[];
  function detection(id,zone){
    const group=zone.startsWith('B6-')?b6Guards:zone.startsWith('B13-')?b13Guards:[];
    if(!group.length)return {seen:false,uncertain:false,contacts:[]};
    const cover=zone.startsWith('B6-')||zone==='B13-entry'?'total':b13Cover;
    const checkDC=hidden.get(id)?.dc??null;
    const contacts=group.map(g=>{
      const p=rules[g.kind].row,d=Math.hypot(...g.point.map((v,i)=>v-coords[zone][i])),blind=(p.senses??[]).includes('Blindsight 60 ft.')&&d<=60;
      const auditory=acoustics==='unbound'?'unbound':acoustics==='audible'||!zone.endsWith('entry')&&d<=30?'available':'unavailable';
      const channels=[...(blind&&cover!=='total'?['blindsight']:[]),
        ...(checkDC===null&&cover!=='total'?['ordinary-sight']:[]),...(auditory==='available'?['hearing']:[])];
      const found=channels.includes('blindsight')||channels.includes('ordinary-sight')||
        channels.includes('hearing')&&(checkDC===null||p.passive>=checkDC);
      const uncertain=!found&&auditory==='unbound';
      return {id:g.id,sourceRef:ref(g.kind),distanceFt:d,cover,blindsight:blind,
        ordinaryFootstepsAudible:auditory==='unbound'?null:auditory==='available',auditory,channels,
        sensorySourceRef:REF,passive:p.passive,stealthDC:checkDC,found,uncertain};
    });
    return {seen:contacts.some(g=>g.found),uncertain:contacts.some(g=>g.uncertain),contacts};
  }
  function notice(id,zone){
    const d=detection(id,zone);if(!d.contacts.length)return;
    contactLog.push({actorId:id,at:clock(),zone,...d});
    if(d.seen){alarm=true;hidden.delete(id);missing('Actual guardian detection: combat, Darkmantle Darkness and subsequent escape unbound');}
    else if(d.uncertain){sensingGap=true;missing('Perceptual outcome unbound: no qualified audibility/other-sense binding; Passive Perception alone cannot locate the creature');}
  }
  const walk=action('move',REF,o=>{
    const id=o.actorId,t=leaseFor(id);if(!t||!able(id)||alarm||sensingGap||carry.has(id)||npc.get(id)?.prone)return [];
    return o.visible.exits.filter(e=>e.ft<1200&&e.to!=='square'&&e.from!=='square'&&
      (!['B6-entry','B6-cover','B6-door','B6-room','B13-entry','B13-cover','B13-hoard'].includes(e.to)||layout==='covered-fixture')&&
      e.ft*(carries(id)?2:1)*(e.to==='vane'||at(id)==='vane'?2:1)<=t.movement-t.moved).map(e=>({to:e.to,channel:'movement'}));
  },ctx=>{
    const from=at(ctx.actorId),to=ctx.attempt.to,target=carries(ctx.actorId),ids=[ctx.actorId,...(target?[target]:[])];
    const edges=[moveEffect(ids,from,to)];
    if(to==='fire-safe'&&target)edges.push(observed(target,'consciousness','awake'));
    return {ok:true,apply:true,effects:edges,payload:{ft:link(from,to).ft*(target?2:1)*(to==='vane'||from==='vane'?2:1),target,to}};
  },(ctx,{payload})=>{
    lease.moved+=payload.ft;
    if(payload.to==='fire-safe'&&payload.target){const n=npc.get(payload.target);n.unconscious=false;n.rev++;}
    notice(ctx.actorId,payload.to);
  });
  const stand=action('stand',ref('Prone'),o=>npc.get(o.actorId)?.prone&&leaseFor(o.actorId)&&able(o.actorId)&&
    !carry.has(o.actorId)&&lease.movement-lease.moved>=baseSpeed(o.actorId)/2?[{channel:'movement'}]:[],
  ()=>({ok:true,apply:true}),ctx=>{lease.moved+=baseSpeed(ctx.actorId)/2;npc.get(ctx.actorId).prone=false;npc.get(ctx.actorId).rev++;});
  const dash=action('dash',ref('Dash'),o=>{
    if(!leaseFor(o.actorId)||speed(o.actorId)<=0)return [];
    const ch=['main',...(member(o.actorId)?.actor.p.cls==='Rogue'?['bonus']:[])];
    return ch.filter(c=>channelFree(o.actorId,c)).map(channel=>({channel}));
  },()=>({ok:true,apply:true}),ctx=>{lease.movement+=speed(ctx.actorId);});
  const free=o=>leaseFor(o.actorId)&&freeObjects.get(o.actorId)!==lease.token;
  const objectChannels=o=>[...(free(o)?['free']:[]),...(channelFree(o.actorId,'main')?['main']:[])];
  const hold=action('hold',REF,o=>handCount(o.actorId)<2?items(o.actorId).filter(k=>!(held.get(o.actorId)??[]).includes(k))
    .flatMap(item=>objectChannels(o).map(channel=>({item,channel}))):[],()=>({ok:true,apply:true}),ctx=>{
      held.set(ctx.actorId,[...(held.get(ctx.actorId)??[]),ctx.attempt.item]);invRevision++;
    });
  const stow=action('stow',REF,o=>(held.get(o.actorId)??[]).flatMap(item=>objectChannels(o).map(channel=>({item,channel}))),
    ()=>({ok:true,apply:true}),ctx=>{held.set(ctx.actorId,held.get(ctx.actorId).filter(id=>id!==ctx.attempt.item));invRevision++;});
  const rescue=action('rescue',ref('rescue'),o=>channelFree(o.actorId,'main')&&!collapsed?
    o.visible.people.flatMap(n=>n.pinned?[{target:n.id,method:'beam'}]:n.id==='unconscious'&&n.unconscious?[{target:n.id,method:'wake'}]:
      n.id==='kitchen'&&n.locked?[{target:n.id,method:'door'}]:[]):[],ctx=>{
    const {target,method}=ctx.attempt,n=npc.get(target),dc=method==='beam'?12:15;
    const leverage=(held.get(ctx.actorId)??[]).some(k=>physical[k]?.name==='Crowbar');
    const roll=method==='wake'?null:physicalChecks(ctx.actorId,'Athletics',dc,leverage),ok=roll===null||roll.passed;
    return {ok:true,apply:true,payload:{ok,method,target},information:[{sourceRef:ref(method==='wake'?'bartender':method==='beam'?'beam':'kitchen'),
      roll,leverage}],effects:ok?[observed(target,method==='wake'?'consciousness':'freedom',method==='wake'?'awake':'free')]:[]};
  },(_ctx,{payload})=>{helped=true;waterActive=helperResponse;if(!payload.ok)return;
    const n=npc.get(payload.target);if(payload.method==='wake')n.unconscious=false;else if(payload.method==='beam')n.pinned=false;else n.locked=false;n.rev++;
  });
  const grab=action('grab',ref('Unarmed Strike'),o=>channelFree(o.actorId,'main')&&handCount(o.actorId)<2&&!carries(o.actorId)?
    o.visible.people.filter(n=>n.id==='unconscious'&&n.unconscious&&at(n.id)===at(o.actorId)&&!carry.has(n.id)&&load(o.actorId)+nelidaWeight<=strength(o.actorId)*30)
      .map(n=>({target:n.id})):[],ctx=>({ok:true,apply:true,information:[{sourceRef:ref('Unconscious'),
        failedSave:'automatic Strength/Dexterity failure',capacity:strength(ctx.actorId)*15,dragLimit:strength(ctx.actorId)*30,
        actualLoad:load(ctx.actorId)+nelidaWeight}]}),ctx=>{
      carry.set(ctx.attempt.target,ctx.actorId);invRevision++;
      // The current movement budget also respects a newly over-capacity load.
      lease.movement=Math.min(lease.movement,lease.moved+speed(ctx.actorId));helped=true;waterActive=helperResponse;
    });
  const release=action('release',ref('Grappling'),o=>leaseFor(o.actorId)&&carries(o.actorId)?[{target:carries(o.actorId),channel:'free'}]:[],
    ()=>({ok:true,apply:true}),ctx=>{carry.delete(ctx.attempt.target);invRevision++;});
  const rally=action('rally',ref('fire'),o=>channelFree(o.actorId,'main')&&at(o.actorId)==='fire-safe'&&!collapsed?
    [{skill:'Persuasion'},{skill:'Intimidation'}]:[],ctx=>{
      const roll=physicalChecks(ctx.actorId,ctx.attempt.skill,12);return {ok:true,apply:true,payload:{passed:roll.passed},information:[{sourceRef:ref('fire'),roll}]};
    },(_ctx,{payload})=>{helped=true;rescuersActive=helperResponse;if(payload.passed&&helperResponse)waterActive=true;});
  const bucket=action('bucket',ref('fire'),o=>channelFree(o.actorId,'main')?(held.get(o.actorId)??[]).filter(k=>physical[k]?.name==='Bucket')
    .flatMap(item=>at(o.actorId)==='sea'&&physical[item].water===0?[{item,method:'fill'}]:at(o.actorId)==='fire-safe'&&physical[item].water>0?[{item,method:'throw'}]:[]):[],
  ctx=>({ok:true,apply:true,effects:[observed(ctx.attempt.item,'bucket',ctx.attempt.method==='fill'?'filled':'thrown')],
    information:[{sourceRef:ref('Bucket'),cubicFeet:0.5}]}),ctx=>{physical[ctx.attempt.item].water=ctx.attempt.method==='fill'?0.5:0;invRevision++;});
  // Knock's source qualification is retained in the native inventory. Its
  // stuck->unstuck->opened door lifecycle is not bound by this scene; do not
  // execute the old shortcut which made an unstuck door automatically open.
  const spellNames=['Healing Word','Create or Destroy Water','Misty Step'];
  const casts=spellNames.map(spell=>operation('cast:'+spell,ref(spell),{
    propose(o){
      const m=member(o.actorId);if(!m||!leaseFor(o.actorId)||alarm||sensingGap)return [];
      if(spell==='Create or Destroy Water'&&collapsed)return []; // changed roof/debris geometry needs a new binding
      const targets=spell==='Healing Word'?o.visible.seenPeople.filter(n=>victims.includes(n.id)&&n.distanceFt<=60).map(n=>n.id):
        spell==='Create or Destroy Water'?local(o.actorId)?Object.keys(flames.origins()).filter(origin=>flames.canCast(origin,coords[at(o.actorId)],!npc.get('kitchen').locked)):[]:
          o.visible.exits.filter(e=>e.ft<=30&&e.to!=='kitchen'&&e.to!=='B6-room'&&
              ![...pcIds,...npc.keys()].some(id=>id!==o.actorId&&at(id)===e.to)).map(e=>e.to);
      return m.sourceInventory.filter(g=>g.resource===spell).flatMap(g=>m.io.enumerate({actorId:m.id,claim:{spell,grantId:g.grantId}},m.io.snapshot())
        .filter(q=>q.cost.duration===6&&['main','bonus'].includes(q.cost.channel)&&channelFree(m.id,q.cost.channel)&&['slot','intervention'].includes(q.cost.route))
        .flatMap(q=>targets.map(target=>({spell,grantId:g.grantId,route:q.cost.route,rank:q.cost.rank,target}))));
    },precheck(o,d){check(this.propose(o).some(x=>equal(x,clean(d))),'no legal Storm cast');
      const {spell,grantId,route,rank}=d,claim={spell,grantId,route,rank},m=member(o.actorId);
      const q=m.io.enumerate({actorId:o.actorId,claim},m.io.snapshot()).find(q=>q.cost.rank===rank);
      check(q&&q.cost.duration===6&&['main','bonus'].includes(q.cost.channel),'unbound Storm casting time');
      // This is the initiative timing adapter; qualification and all resource,
      // component, per-turn-slot and DI payment still belong to original IO.
      return {channel:q.cost.channel,duration:0,occupancy:0,payment:{timing:'start',claim},turn:lease.token};
    },begin:()=>({ok:true}),resolve(ctx){
      check(ctx.paid,'unpaid Storm spell');
      if(spell==='Healing Word'){
        const n=npc.get(ctx.attempt.target),amount=dice.sum(2*ctx.attempt.rank,4)+member(ctx.actorId).actor.p.prime;
        return {ok:true,apply:true,payload:{amount},information:[{sourceRef:ref(spell),amount,healed:Math.min(amount,rules[n.profile].row.hp.average-n.hp),
          doesNotEndHeadBlowUnconsciousness:true}]};
      }
      if(spell==='Misty Step')return {ok:true,apply:true,effects:[{...moveEffect([ctx.actorId],at(ctx.actorId),ctx.attempt.target),mode:'teleport'}]};
      if(spell==='Create or Destroy Water'){
        const geometry=flames.plan(ctx.attempt.target,ctx.attempt.rank,coords[at(ctx.actorId)],!npc.get('kitchen').locked);
        return {ok:true,apply:true,payload:{geometry},effects:geometry.rows.every(r=>r.alreadyOut||r.doused)?[observed('tavern','fire','doused')]:[],
          information:[{sourceRef:ref(spell),areaRef:ref('Area of Effect'),cubeRef:ref('Cube [Area of Effect]'),geometry}]};
      }
      return {ok:true,apply:true,information:[{sourceRef:ref(spell),rank:ctx.attempt.rank}]};
    },apply(ctx,result){
      hidden.delete(ctx.actorId); // all bound spells have a Verbal component
      if(spell==='Healing Word'){const n=npc.get(ctx.attempt.target);n.hp=Math.min(rules[n.profile].row.hp.average,n.hp+result.payload.amount);n.rev++;helped=true;}
      if(spell==='Create or Destroy Water'){helped=true;fireOut=flames.apply(result.payload.geometry,ctx.attempt.target,ctx.attempt.rank,coords[at(ctx.actorId)],!npc.get('kitchen').locked);
        if(helperResponse&&['fire-safe','sea'].includes(at(ctx.actorId))){waterActive=true;rescuersActive=true;}}
      if(spell==='Misty Step'&&carries(ctx.actorId)){carry.delete(carries(ctx.actorId));invRevision++;}
      notice(ctx.actorId,at(ctx.actorId));
    }
  }));
  const hide=action('hide',ref('Hide'),o=>{
    if(!leaseFor(o.actorId)||!o.visible.cover||alarm||sensingGap)return [];
    // Permission is read from observable sight/cover, never hidden HP/defenses.
    if(o.visible.cover!=='total'&&at(o.actorId).startsWith('B13-'))return [];
    return ['main',...(member(o.actorId)?.actor.p.cls==='Rogue'?['bonus']:[])].filter(c=>channelFree(o.actorId,c)).map(channel=>({channel}));
  },ctx=>{const roll=physicalChecks(ctx.actorId,'Stealth',15);return {ok:true,apply:true,payload:{roll},information:[{sourceRef:ref('Hide'),roll}]};},
  (ctx,{payload})=>{if(payload.roll.passed)hidden.set(ctx.actorId,{dc:payload.roll.total});else hidden.delete(ctx.actorId);notice(ctx.actorId,at(ctx.actorId));});
  const unlock=action('unlock',ref('B6'),o=>channelFree(o.actorId,'main')&&at(o.actorId)==='B6-door'&&!unlocked&&!alarm&&!sensingGap&&
    (held.get(o.actorId)??[]).includes('rogue-tools')?[{target:'B6-lock'}]:[],ctx=>{
      const g=growth[members.find(m=>m.id===ctx.actorId).pick],roll=physicalChecks(ctx.actorId,'Tools',20,g.toolsProficient&&g.sleightProficient);
      return {ok:true,apply:true,payload:{passed:roll.passed},information:[{sourceRef:ref('B6'),roll}]};
    },(ctx,{payload})=>{if(payload.passed)unlocked=true;notice(ctx.actorId,at(ctx.actorId));});
  const openDoor=action('open-door',binding.ownTurns.rules.yourTurn.sourceId,o=>unlocked&&!doorOpen&&!alarm&&!sensingGap&&
    ['B6-door','B6-room'].includes(at(o.actorId))?objectChannels(o).map(channel=>({channel})):[],
    ()=>({ok:true,apply:true}),()=>{doorOpen=true;});
  const take=action('take',REF,o=>handCount(o.actorId)<2&&!alarm&&!sensingGap?o.visible.objects.filter(x=>gems.includes(x.id)&&x.holder===null)
    .flatMap(x=>objectChannels(o).map(channel=>({item:x.id,channel}))):[],ctx=>({ok:true,apply:true,effects:[custody(ctx.attempt.item,null,ctx.actorId,at(ctx.actorId))]}),
  ctx=>{invRevision++;notice(ctx.actorId,at(ctx.actorId));});
  const give=action('give',REF,o=>handCount(o.actorId)<2&&!alarm&&!sensingGap?gems.filter(g=>holder(g)===o.actorId).flatMap(item=>pcIds
    .filter(id=>id!==o.actorId&&at(id)===at(o.actorId)&&able(id)&&handCount(id)<2).flatMap(target=>objectChannels(o).map(channel=>({item,target,channel})))):[],
    ctx=>({ok:true,apply:true,effects:[custody(ctx.attempt.item,ctx.actorId,ctx.attempt.target,at(ctx.actorId))]}),()=>{invRevision++;});
  const install=action('install',ref('conclusion'),o=>handCount(o.actorId)<2&&at(o.actorId)==='vane'&&briefed&&
    able('mayor')&&at('mayor')==='square'&&clock()<nightAt?
    gems.filter(g=>holder(g)===o.actorId).flatMap(item=>objectChannels(o).map(channel=>({item,channel}))):[],ctx=>({ok:true,apply:true,
      effects:[custody(ctx.attempt.item,ctx.actorId,null,'vane'),observed(ctx.attempt.item,'mount','installed')]}),()=>{invRevision++;});
  const transfer=operation('journey',ref('travel'),{propose(o){
    if(!pcIds.includes(o.actorId)||(!fireDone&&!(at(o.actorId)==='lodging'&&clock()===28800))||lease||party.rests.state(o.actorId).active||alarm||sensingGap)return [];
    return links.filter(e=>e.from===at(o.actorId)&&!fireZones.has(e.to)&&e.to!=='sea'&&e.to!=='vane'&&
      (e.ft>=1200||e.from==='lodging'&&e.to==='fire-safe'||e.from==='fire-safe'&&e.to==='square'||e.from==='cove'&&e.to==='B6-entry'||e.to==='cove'&&e.from==='B6-entry')&&
      (e.to!=='rest-stop'||briefed)&&(e.to!=='B6-entry'||layout==='covered-fixture')&&
      (e.to!=='B13-entry'||layout==='covered-fixture')).map(e=>({to:e.to}));
  },precheck(o,d){check(this.propose(o).some(x=>equal(x,clean(d))),'no current journey');
    const e=link(at(o.actorId),d.to),duration=e.ft===15840?3600:e.ft===31680?7200:e.ft===1200?360:Math.ceil(e.ft/5);
    check(speed(o.actorId)>=30&&!carries(o.actorId),'unbound slow/heavy journey');return {channel:'exclusive',duration,payment:null};
  },resolve(ctx){return {ok:true,apply:true,effects:[moveEffect([ctx.actorId],at(ctx.actorId),ctx.attempt.to)]};},
  apply(ctx){if(ctx.attempt.to==='rest-stop'&&restEnd===null)restEnd=ctx.now+3600;}});
  const mayor=operation('mayor',ref('mayor'),{propose:o=>fireDone&&fireOut&&at(o.actorId)==='square'&&at('mayor')==='square'&&able('mayor')&&!briefed?[{}]:[],
    precheck(o){check(fireOut&&at(o.actorId)==='square'&&at('mayor')==='square'&&able('mayor')&&!briefed,'no source aftermath Mayor audience');return {channel:'exclusive',duration:6,payment:null};},
    resolve:()=>({ok:able('mayor')&&at('mayor')==='square',apply:true,effects:[observed('mayor','briefing','request-heard')],information:[{sourceRef:ref('mayor'),
      facts:['two blue sapphire eyes stolen','six-mile cove directions','restore before nightfall'],reportedBy:'Mayor Gale Whittenby'}]}),
    apply(){briefed=true;for(const id of pcIds)if(at(id)==='square'&&able(id))known.set(id,['mayor-request']);}});
  const talk=operation('survivor-talk',ref('ashes'),{propose:o=>fireDone&&fireOut&&at(o.actorId)==='fire-safe'?
    o.visible.people.filter(p=>victims.includes(p.id)&&able(p.id)&&!speakerBusy.has(p.id)).map(p=>({target:p.id,question:'What happened here?'})):[],
    precheck(o,d){check(this.propose(o).some(x=>equal(x,clean(d))),'no current survivor exchange');
      return {channel:'exclusive',duration:6,payment:null,onInterrupt:true};},
    begin:()=>({ok:true,apply:true}),resolve:()=>({ok:true,apply:true}),interrupt:()=>({ok:true,apply:true}),
    apply(ctx){check(!informationPermit,'nested survivor dialogue');informationPermit=ctx;
      try{
        if(ctx.phase==='begin'){
          const p=info.prepare({actor:ctx.actorId,opportunity:'interview',args:{target:ctx.attempt.target,question:ctx.attempt.question}});
          check(p.status==='pending','source interview did not reserve its interval: '+JSON.stringify(p));dialogueHandles.set(ctx.actionId,p.handle);speakerBusy.set(ctx.attempt.target,ctx.actionId);
        }else{
          const h=dialogueHandles.get(ctx.actionId);check(h,'missing source interview handle');dialogueHandles.delete(ctx.actionId);speakerBusy.delete(ctx.attempt.target);
          if(ctx.phase==='resolve')check(info.charge(h,{actionId:ctx.actionId}),'unpaid source interview');
          const event=info.finish(h,{status:ctx.phase==='resolve'?'completed':'interrupted'});
          check(['resolved','no-answer','failed','interrupted'].includes(event.status),'source interview execution gap');dialogues.push(event);
        }
      }finally{informationPermit=null;}
    }});
  const rest=operation('short-rest',ref('Short Rest'),{propose:o=>at(o.actorId)==='rest-stop'&&!lease&&!restUsed.has(o.actorId)&&restEnd!==null&&clock()+3600<=restEnd?[{}]:[],
    precheck(o){check(at(o.actorId)==='rest-stop'&&!restUsed.has(o.actorId)&&!lease&&restEnd!==null&&clock()+3600<=restEnd,'no actual safe rest opportunity');
      return {channel:'exclusive',duration:3600,payment:null,rest:'short',onInterrupt:true};},
    begin:()=>({ok:true,apply:true}),resolve:()=>({ok:true}),interrupt:()=>({ok:true,apply:true}),
    apply(ctx){if(ctx.phase==='begin'){restCall('begin',[ctx.actorId,'short']);restUsed.add(ctx.actorId);}
      else restCall('abandon',[ctx.actorId]);}});
  const morning=operation('morning-rest',ref('Long Rest'),{propose:o=>clock()===0&&at(o.actorId)==='lodging'?[{}]:[],
    precheck(o){check(clock()===0&&at(o.actorId)==='lodging','no initial long-rest setup');
      return {channel:'exclusive',duration:28800,payment:null,rest:'long'};},begin:()=>({ok:true,apply:true}),resolve:()=>({ok:true}),
    apply(ctx){restCall('begin',[ctx.actorId,'long']);}});
  const system=operation('storm-world',REF,{world(ctx){
    const event=ctx.attempt.event;
    if(event==='sight')return {ok:true,apply:true,payload:{event,observer:ctx.attempt.actor},information:[{sourceRef:REF,sense:'actual-arrival-sight'}]};
    if(event==='arrival')return {ok:true,apply:true,payload:{event},
      information:[{sourceRef:ref('opening'),stageEntry:'Printed morning aftermath is admitted now, not eight hours of prior burning or an executed Corsair raid.'}],
      effects:[...initial.filter(n=>!npc.get(n.id).outsideFire).map(n=>moveEffect([n.id],'offstage',npc.get(n.id).stage.zone)),
        ...victims.flatMap(id=>[observed(id,'vitality','alive'),observed(id,'consciousness',npc.get(id).stage.unconscious?'unconscious':'awake')]),
        ...gems.map(id=>observed(id,'mount','loose'))]};
    if(event==='collapse')return {ok:true,apply:true,interruptActors:initial.filter(x=>fireZones.has(at(x.id))).map(x=>x.id),
      effects:[observed('tavern','fire','roof-collapsed'),...(!helped?victims.map(id=>observed(id,'vitality','dead')):[])],payload:{event}};
    return {ok:true,effects:[observed(ctx.attempt.actor,'initiative',event)],information:[{sourceRef:ref('initiative'),...ctx.attempt.detail}]};
  },apply(_ctx,{payload}){
    if(payload.event==='sight'){
      check(!informationPermit,'nested sight event');informationPermit={..._ctx,actorId:payload.observer,kind:'observation'};
      try{check(info.resolve({actor:payload.observer,opportunity:'observe',args:{}}).status==='resolved','Storm sight receipt failed');}
      finally{informationPermit=null;}return;
    }
    if(payload.event==='arrival'){for(const n of npc.values()){Object.assign(n,n.stage);n.rev++;}return;}
    collapsed=true;if(!helped){for(const id of victims){const n=npc.get(id);n.dead=true;n.hp=0;n.rev++;}}
    else if(victims.some(id=>fireZones.has(at(id))))missing('Post-collapse injuries and further rescue of remaining victims are unbound');
    for(const id of [...pcIds,...npc.keys()])if(fireZones.has(at(id)))unresolved.add(id);
    if(pcIds.some(id=>unresolved.has(id)))missing('Post-collapse PC injury/continuation is unbound');}});
  const entities=[...equipment,...gems.map((id,i)=>({id,kind:'item',zone:i?'B13-hoard':'B6-room'}))];
  session=new AdventureSession({sourceSnapshot:party.sourceSnapshot,actors:[...party.actors.map(m=>({id:m.id,identity:m.identity,zone:startZone,io:m.io})),...initial],
    entities,zones:Object.keys(coords).map(id=>({id,sourceRef:REF})),edges:[...links,
      ...['beam','bar','kitchen','sea'].map(to=>({id:'offstage>'+to,from:'offstage',to,sourceRef:ref('opening')}))],turnAuthority:turns,
    deadline:{at:nightAt,sourceRef:REF},verification:{sourceRef:REF,times:{collapse:fireAt+collapseRound*6,nightfall:nightAt}},
    adapters:[walk,stand,dash,hold,stow,rescue,grab,release,rally,bucket,...casts,hide,unlock,openDoor,take,give,install,transfer,mayor,talk,rest,morning,system],
    geometry:{sense:({actorId})=>visible(actorId)},knowledgeView:id=>[...info.projectDecision(id).facts,
      ...(known.get(id)??[]).map(value=>({subject:id,predicate:'heard',value,sourceRef:ref('mayor')}))],
    finishRest(req){check(req.expectedVersion===member(req.actorId).io.snapshot().version,'stale real rest');
      const receipt=restCall('apply',[restCall('finish',[req.actorId]).recovery]);check(receipt.status==='applied','no actual rest recovery');
      restReceipts.push(receipt.event);return {ok:true,recovery:receipt.event.recoveryEvidence,completionEvent:receipt.event};},
    worldEvents:[{at:fireAt,adapterId:system.id,event:'arrival',sourceRef:REF},{at:fireAt+collapseRound*6,adapterId:system.id,event:'collapse',sourceRef:REF}]});
  session.advanceTo(0);
  for(const method of ['begin','resume','finish','apply','abandon']){
    const original=party.rests[method].bind(party.rests);
    Object.defineProperty(party.rests,method,{value:(...args)=>{check(!lease&&restPermit===method,'unbound Storm rest context');return original(...args);}});
  }
  function emitTurn(id,event,detail={}){session.schedule({at:clock(),adapterId:system.id,sourceRef:ref('initiative'),event,actor:id,detail});session.advanceTo(clock());}
  function observeArrival(id){
    if(![...pcIds,'rescuer-1','rescuer-2'].includes(id)||clock()>=nightAt||!able(id)||
      pcIds.includes(id)&&party.rests.state(id).active?.activity==='sleep')return;
    const known=info.projectDecision(id).facts.filter(f=>f.predicate==='identity'&&f.value===true).map(f=>f.subject);
    const history=rescueHistory(id);
    const changed=visible(id).rescueSignals.some(s=>{const last=history.find(h=>h.id===s.id),value=rescueCondition(s);
      return !last||Object.entries(value).some(([k,v])=>last[k]!==v);});
    if(changed||[...npc.keys()].some(target=>canSeePerson(id,target)&&!known.includes(target)))emitTurn(id,'sight');
  }
  function execute(id,declaration){
    const d=typeof declaration==='string'?session.view(id).attempts.find(d=>d.adapterId===declaration):declaration;
    check(d,'missing current action '+declaration);const [q]=session.quotes(id,d);check(q,'no payable current action');
    const actionId=session.start(q);session.advanceTo(q.at+q.duration);notice(id,at(id));
    for(const observer of new Set([...pcIds,id]))observeArrival(observer);return actionId;
  }
  function ownTurn(id,atTime,policy){
    check(!lease&&atTime>=clock()&&atTime<nightAt,'invalid Storm turn');session.advanceTo(atTime);
    if(pcIds.includes(id)){
      session.scheduleOwnTurn({actorId:id,at:atTime,sourceRef:ref('initiative')});session.advanceTo(atTime);
      if(!turns.currentTurn(id)){emitTurn(id,'skipped');return;}
    }
    const n=npc.get(id);lease={id,at:clock(),token:'storm-turn-'+(++serial),used:new Set(),movement:speed(id),moved:0};
    const record={id,at:clock(),token:lease.token,able:able(id),actions:0};turnLog.push(record);emitTurn(id,'started');
    observeArrival(id);
    try{
      if(able(id)){
        const budget=()=>({at:clock(),main:channelFree(id,'main'),bonus:channelFree(id,'bonus'),
          object:freeObjects.get(id)!==lease.token,moved:lease.moved,carried:carries(id)});
        for(;;){
          const view=session.view(id),d=policy(view);
          if(!d)break;check(view.attempts.some(x=>equal(x,d)),'policy fabricated Storm action');
          const before=budget();execute(id,d);const after=budget();record.actions++;
          check(after.at>before.at||after.moved>before.moved||before.main&&!after.main||before.bonus&&!after.bonus||
            before.object&&!after.object||before.carried&&!after.carried,'Storm action made no resource, movement, interaction or release progress');
          if(after.at>before.at||alarm||sensingGap)break;
        }
      }
    }finally{
      record.moved=lease.moved;record.movementBudget=lease.movement;lease=null;if(member(id))turns.close(id);emitTurn(id,'ended');
    }
  }
  let order=null;
  function runFire({policy=rescuePolicy,skip=[]}={}){
    check(!fireStarted,'fire initiative already consumed');fireStarted=true;
    if(clock()===0)morningSetup();
    check(clock()===fireAt,'fire arrival/setup clock mismatch');
    const commonerFace=dice.die(20);
    order=[...party.actors.map(m=>({id:m.id,face:dice.die(20),modifier:m.actor.p.stat[1]})),
      ...[...npc.values()].filter(n=>!n.outsideFire).map(n=>({id:n.id,face:n.profile==='Commoner'?commonerFace:dice.die(20),modifier:n.initiative}))]
      .map(x=>({...x,total:x.face+x.modifier})).sort((a,b)=>b.total-a.total||a.id.localeCompare(b.id));
    for(const roll of order)emitTurn(roll.id,'rolled',{...roll,profileRef:member(roll.id)?.selection??ref(npc.get(roll.id).profile)});
    for(let round=1;round<=collapseRound;round++)for(const [i,r] of order.entries()){
      const when=fireAt+(round-1)*6+Math.floor(6*i/order.length);
      const actorPolicy=pcIds.includes(r.id)?skip.includes(r.id)?()=>null:policy:
        r.id.startsWith('bucket-')?v=>waterActive&&!fireOut?bucketPolicy(v):null:
          r.id.startsWith('rescuer-')?v=>rescuersActive?rescuePolicy(v):null:evacuationPolicy;
      ownTurn(r.id,when,actorPolicy);
    }
    session.advanceTo(fireAt+collapseRound*6);fireDone=true;return result();
  }
  function bucketPolicy(v){
    const {attempts:a,observation:o}=v;const useful=a.find(d=>d.adapterId==='bucket');if(useful)return useful;
    const water=o.visible.objects.find(x=>x.holder===o.actorId&&x.name==='Bucket')?.water;
    const to=water>0&&o.visible.at==='sea'?'fire-safe':water===0&&o.visible.at==='fire-safe'?'sea':null;
    return a.find(d=>d.adapterId==='move'&&d.to===to);
  }
  function sceneTurn(id,policy){
    check(fireDone&&!alarm&&!sensingGap&&!unresolved.has(id),'scene turn unavailable or source state unbound');
    const next=Math.max(clock(),turns.nextOwnTurnAt(id));ownTurn(id,next,policy);return result();
  }
  function journey(ids,to){
    const qs=ids.map(id=>{const d=session.view(id).attempts.find(d=>d.adapterId==='journey'&&d.to===to);check(d,'no journey '+id+' to '+to);return session.quotes(id,d)[0];});
    for(const q of qs)session.start(q);session.advanceTo(Math.max(...qs.map(q=>q.at+q.duration)));
    // Resolve perception at the COMMITTED arrival, not at the old zone read
    // inside apply before Session installs the transfer effects.
    for(const id of ids){if(clock()<nightAt&&at(id)===to)notice(id,to);observeArrival(id);}return result();
  }
  function restAll(){
    const qs=pcIds.map(id=>{const d=session.view(id).attempts.find(d=>d.adapterId==='short-rest');check(d,'no rest '+id);return session.quotes(id,d)[0];});
    for(const q of qs)session.start(q);session.advanceTo(clock()+3600);return result();
  }
  function result(){
    const localScore=evaluateObjectives(session,cardContracts['2D']);
    const coverageGaps=[...gaps].map(JSON.parse);
    if(fireDone&&!fireOut)coverageGaps.push({part:'vane',sourceRef:ref('ashes'),reason:'Remaining flames / unquantified bucket-extinguishing time: source aftermath and Mayor transition not yet established'});
    // A local-route fixture cannot silently become proof of traversing map 7.2.
    coverageGaps.push({part:'vane',sourceRef:ref('cove'),reason:'Whole printed cove traversal/encounters are not bound; conditional local-room corridor only'});
    const gearCp=equipment.reduce((n,e)=>n+(rules[physical[e.id].name]?.row.value??0),0);
    return {at:clock(),fireAt,nightAt,seed,collapseRound,layout,sourceSnapshot:party.sourceSnapshot,localScore,
      equipmentAllocation:{initialCp:15000,spentCp:gearCp,remainingCp:15000-gearCp},
      cardAssessment:evaluateObjectives(session,cardContracts['2D'],{missing:coverageGaps}),
      victims:victims.map(id=>({id,name:npc.get(id).name,at:at(id),hp:npc.get(id).hp,dead:npc.get(id).dead,
        unconscious:npc.get(id).unconscious,pinned:npc.get(id).pinned,locked:npc.get(id).locked,
        healthCurrent:!unresolved.has(id)||npc.get(id).dead})),
      gems:gems.map(id=>session.position(id)),fireOut,fireGeometry:{current:!collapsed||fireOut,assumptions:flames.assumptions,patches:flames.all()},collapsed,alarm,sensingGap,restReceipts:plain(restReceipts),
      coverage:{complete:false,rankEligible:false,strategyComplete:false,
        alternativeEffects:['Prepared Wizard/Warlock Dimension Door: reuse relocation target/clearPath/willing/landing and NPC Force-damage bindings; not connected here',
          'Knock: source eligibility remains, but unstuck/unlocked is not opened; kitchen jammed/open and B6 locked/open transitions require an effect binding',
          'Other spell/class effects and passive bystander hearing are not exhaustively bound'],
        gaps:coverageGaps,execution:session.assessment()},assumptions};
  }
  function morningSetup(){
    check(clock()===0,'no unconsumed morning setup');
    const qs=pcIds.map(id=>session.quotes(id,session.view(id).attempts.find(d=>d.adapterId==='morning-rest'))[0]);
    for(const q of qs)session.start(q);session.advanceTo(28800);
    if(prepareWater){const cleric=member('cleric'),old=cleric.access().ordinaryPrepared;
      cleric.prepare(restReceipts.find(e=>e.actorId==='cleric'&&e.kind==='long-rest'),['Create or Destroy Water',...old.slice(1)]);}
    journey(pcIds,'fire-safe');return result();
  }
  return Object.freeze({party,session,runFire,sceneTurn,journey,restAll,execute,result,morningSetup,
    finish:()=>{session.advanceTo(Math.max(clock(),nightAt));return result();},
    view:id=>session.view(id),checks:()=>plain(checks),turns:()=>plain(turnLog),initiative:()=>plain(order),
    contacts:()=>plain(contactLog),dialogues:()=>plain(dialogues),binding,assumptions});
}

// Authority-side integration runner. It does not replace any effect with a
// success flag: each leg chooses an offered declaration and consumes a quote.
// This conditional itinerary is deliberately NOT a complete map solver.
export function playStorm(s,{takeSecond=true,install=true,rest=true,finish=true,returnDelay=0,fire={}}={}){
  check(Number.isSafeInteger(returnDelay)&&returnDelay>=0,'invalid real return delay');
  s.runFire({policy:v=>{
    const water=!v.observation.visible.fireOut?v.attempts.find(d=>d.adapterId==='cast:Create or Destroy Water'&&d.route==='slot'&&d.rank===3&&d.target==='center'):null;
    return water??rescuePolicy(v);
  },...fire});
  const r=s.result();
  if(!r.fireOut||r.victims.some(v=>v.at!=='fire-safe')||pcIds.some(id=>s.session.position(id).at!=='fire-safe'))return finish?s.finish():r;
  // Optional chosen exchange, not a new objective prerequisite. Only the real
  // interviewer receives the resolver's reportedClaim; passive listeners are
  // not promoted to separate witnesses by this bounded dialogue adapter.
  s.execute('wizard',s.view('wizard').attempts.find(d=>d.adapterId==='survivor-talk'&&d.target==='pinned'));
  const late=()=>s.session.now>=s.result().nightAt;
  s.journey(pcIds,'square');if(late())return s.result();
  s.execute('wizard','mayor');s.journey(pcIds,'rest-stop');if(late())return s.result();
  if(rest)s.restAll();
  if(late())return s.result();s.journey(pcIds,'cove');if(late())return s.result();
  if(r.layout!=='covered-fixture')return finish?s.finish():s.result();
  s.journey(['rogue'],'B6-entry');
  if(s.result().alarm||s.result().sensingGap)return finish?s.finish():s.result();
  const once=(adapter,match=()=>true)=>v=>v.attempts.find(d=>d.adapterId===adapter&&match(d));
  const turnTo=(id,to)=>{
    s.sceneTurn(id,v=>{
      if(v.observation.visible.at===to)return null;
      return v.attempts.find(d=>d.adapterId==='move'&&d.to===to)??
        v.attempts.find(d=>d.adapterId==='dash'&&d.channel==='bonus')??v.attempts.find(d=>d.adapterId==='dash');
    });
  };
  s.sceneTurn('rogue',once('hide',d=>d.channel==='bonus'));
  s.sceneTurn('rogue',once('hold',d=>d.item==='rogue-tools'&&d.channel==='free'));
  turnTo('rogue','B6-cover');if(s.result().alarm||s.result().sensingGap)return finish?s.finish():s.result();
  turnTo('rogue','B6-door');if(s.result().alarm||s.result().sensingGap)return finish?s.finish():s.result();
  s.sceneTurn('rogue',once('unlock'));
  s.sceneTurn('rogue',once('open-door',d=>d.channel==='free'));
  if(!s.view('rogue').observation.visible.exits.some(e=>e.to==='B6-room'))return finish?s.finish():s.result();
  turnTo('rogue','B6-room');
  s.sceneTurn('rogue',once('stow',d=>d.item==='rogue-tools'&&d.channel==='free'));
  s.sceneTurn('rogue',once('take',d=>d.item==='B6-gem'&&d.channel==='free'));
  for(const to of ['B6-door','B6-cover','B6-entry'])turnTo('rogue',to);
  if(takeSecond){
    s.journey(['rogue'],'B13-entry');
    for(const to of ['B13-cover','B13-hoard']){
      turnTo('rogue',to);if(s.result().alarm||s.result().sensingGap)return finish?s.finish():s.result();
    }
    s.sceneTurn('rogue',once('take',d=>d.item==='B13-gem'&&d.channel==='free'));
    for(const to of ['B13-cover','B13-entry'])turnTo('rogue',to);
    s.journey(['rogue'],'B6-entry');
  }
  s.journey(['rogue'],'cove');
  if(returnDelay)s.session.advanceTo(s.session.now+returnDelay);
  if(late())return s.result();s.journey(pcIds,'square');if(late())return s.result();
  if(install){
    turnTo('rogue','vane');
    // Both source-authorized object interactions can finish on this SAME turn.
    s.sceneTurn('rogue',v=>v.attempts.find(d=>d.adapterId==='install'&&d.channel==='free')??
      v.attempts.find(d=>d.adapterId==='install'&&d.channel==='main'));
  }
  return finish?s.finish():s.result();
}
