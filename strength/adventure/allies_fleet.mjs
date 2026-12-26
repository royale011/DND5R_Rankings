// Child mechanisms on the original Party, IO, Session and clock.
import {readFileSync} from 'node:fs';
import {openAlliesTransit} from './allies.mjs';
import {V4,BED,MOUTH} from './allies_transit.mjs';
import {check} from './live_actor.mjs';
import {SET,HOUR,B4,B5,CAPTAIN,CREW,TARGETS,conditions,operations,tr,passage,orderId} from './allies_fleet_policy.mjs';
import {cardContract} from './card_contracts.mjs';
import {evaluateObjectives} from './objectives.mjs';

const {rules}=JSON.parse(readFileSync(new URL('./allies-fleet.json',import.meta.url)));
const ref=k=>k==='project'?SET:rules[k].ref.sourceId;
const WEST='Trade portal west', HARBOR='Ala Harbor', BEACH='B1 west beach', GROVE='B9 secured exit';
const DOCKS=['Basilisk’s Gaze at Ala Harbor','Basilisk’s Gaze at Blackrock'];
const VOLL='Rensha Voll', MOIRA='Moira', RIVER='River', PILOT='Harbor manifest keeper', YEV='Darvyn Yev';
const BOAT="Basilisk's Gaze", LIST='Thrul’s parchment', MAP='Zultan’s map', GOLD='Zultan’s gold cart';
const FEE='18 GP rental purse', BONUS='150 GP cove purse';
const MILES=30, SAILING=MILES*HOUR/rules.keelboat.row.vehSpeed, DAYS=3, DAY=24*HOUR;
const names=rules.brief.row.entries.flatMap(x=>x?.items??[]).filter(x=>typeof x==='string'&&x.startsWith('{@i ')).map(x=>x.slice(4,-1));
const contract=cardContract('3C');
// Reuse the unchanged criteria, exposing the two existing equal shares.
const [mean,...shipTests]=contract.parts[1].test;
check(mean==='mean'&&shipTests.length===2,'unexpected 3C ship criteria');
const split={...contract,parts:[contract.parts[0],...shipTests.map((test,i)=>({id:`ship${i+1}`,weight:[25,1],test}))]};
const fail=reason=>({ok:false,reason});
const done=(effects=[],apply=false,information=[])=>({ok:true,effects,apply,information});
const give=(entityId,fromHolder,toHolder,at)=>({kind:'custody',entityId,fromHolder,toHolder,at});
const fact=(subject,predicate,value,sense='sight')=>({sense,subject,predicate,value});

export function openAlliesFleet({windows,knownIntel=[],funded=true,...transit}={}){
  const when=conditions(windows);
  check(Array.isArray(knownIntel)&&new Set(knownIntel).size===knownIntel.length&&knownIntel.every(n=>TARGETS.includes(n)),
    'known intel must be one of the reviewed manifests');
  check(typeof funded==='boolean'&&!Object.hasOwn(transit,'deadline')&&!Object.hasOwn(transit,'extension'),'invalid child conditions');
  const previouslyBriefed=[...knownIntel];
  return openAlliesTransit({...transit,deadline:when.deadline,
    extension:env=>fleet({...env,when,previouslyBriefed,funded,live:transit.route!=='notes'})});
}

function fleet({party,pcs,clock,at,able,aware,member,inventory,dice,knowledge,host,when,previouslyBriefed,funded,live}){
  for(const r of Object.values(rules))party.catalog.verifySource(r.ref);
  check(TARGETS.every(n=>names.includes(n)),'fixture targets no longer match the list');
  const make=(id,key,methods)=>({id,edition:party.edition,sourceRef:ref(key),testRefs:['tests/adventure_allies_fleet.mjs'],propose:()=>[],...methods});
  const pos=id=>host().position(id), own=id=>party.information.projectDecision(id).facts;
  const has=(id,s,p)=>own(id).some(f=>f.subject===s&&f.predicate===p);
  const restReceipts=new Map(), sleeping=id=>party.rests.state(id).active?.activity==='sleep';
  let lease=null,voyage=null,gate=null,consent=null;
  let privacy='private';
  const escort=new Set(), standoff=new Set(), gaps=new Set();
  const npcs=[{id:VOLL,zone:HARBOR,profile:'noble',key:'rental'},{id:MOIRA,zone:DOCKS[0],profile:'pirateCaptain',key:'rental'},
    {id:PILOT,zone:HARBOR,profile:'noble',key:'project'},{id:RIVER,zone:BEACH,profile:'noble',key:'lookouts'},
    {id:CAPTAIN,zone:B4,profile:'admiral',key:'captain'},...CREW.map(id=>({id,zone:B5,profile:'pirate',key:id.startsWith('Blade sailor')?'project':'blade'}))];
  const npcBodies=new Map();
  const fit=id=>pcs.includes(id)?able(id)&&!sleeping(id):(npcBodies.get(id)?.hp>0&&!npcBodies.get(id).dead&&!npcBodies.get(id).incapacitated);
  const ops=operations({when,make,at,pos,able:fit,speedMph:rules.sailing.row.vehSpeed});
  const actors=[...npcs,...ops.actors].map(({id,zone,profile,key})=>{
    const maxHp=rules[profile].row.hp.average, body={hp:maxHp,dead:false,incapacitated:false};npcBodies.set(id,body);
    return {id,zone,role:'npc',identity:{name:id,profile:ref(profile),individual:ref(key??'project')},
      io:Object.freeze({snapshot:()=>({version:JSON.stringify(body),state:{...body,maxHp}}),enumerate:()=>[],commit:()=>false})};
  });
  const entities=[...ops.entities,{id:LIST,kind:'item',holder:'wizard'},{id:MAP,kind:'item',zone:GROVE},{id:GOLD,kind:'item',zone:GROVE},
    {id:BOAT,kind:'item',holder:MOIRA},...[FEE,BONUS].map(id=>funded?{id,kind:'item',holder:'wizard'}:{id,kind:'item',zone:'Inactive escrow'})];
  const links=[[V4,WEST],[WEST,HARBOR],[HARBOR,DOCKS[0]],[BEACH,DOCKS[1]],DOCKS,[BEACH,B4],[B4,B5],[B4,GROVE]];
  const zones=[WEST,HARBOR,BEACH,GROVE,B4,B5,'Inactive escrow',...DOCKS].map(id=>({id,sourceRef:ref(id===WEST?'gate':id===GROVE?'treasure':'project')}));
  const edges=links.flatMap(([a,b])=>[[a,b],[b,a]].map(([from,to])=>({id:`${from} > ${to}`,from,to,sourceRef:SET})));
  const carried=ids=>entities.filter(e=>ids.includes(pos(e.id).holder)).map(e=>e.id);
  const movable=(ids,from,to)=>tr(ids,from,to,carried(ids));
  const coloc=(id,to)=>fit(to)&&at(id)===at(to);
  const holding=(id,item)=>pos(item).holder===id;
  const scriptReadable=id=>pcs.includes(id)&&clock()<10*DAY&&holding(id,LIST);
  const manifest=i=>({name:TARGETS[i],open:when.open[i],close:when.close[i],lane:`Narrows ${i+1}`});
  const manifestFact=i=>fact(TARGETS[i],'published-sailing',manifest(i));
  const learned=(ctx,rows)=>knowledge.observe(ctx.actorId,ctx.actionId,rows);
  const intel=(id,i)=>has(id,TARGETS[i],'listed-focus-transport')&&has(id,TARGETS[i],'published-sailing');
  const signed=(id,i)=>holding(id,orderId(i));
  const berth=()=>at(MOIRA);
  const freeHand=id=>inventory.forActor(id).read().freeHand;
  function action(id,key,duration,propose,resolve,{begin=()=>({ok:true}),apply=()=>{},channel='exclusive',...extra}={}){
    return make(id,key,{...extra,propose:o=>pcs.includes(o.actorId)&&!sleeping(o.actorId)&&!standoff.has(o.actorId)?propose(o):[],
      precheck(o,d){check(this.propose(o).some(x=>Object.keys(x).every(k=>x[k]===d[k])),'not a current local declaration');
        return {channel,duration,payment:null,...(extra.rest?{rest:extra.rest}:{})};},begin,resolve,apply});
  }
  const local=(z,p=()=>true)=>o=>o.visible.zone===z&&p(o.actorId)?[{}]:[];
  const openRental=()=>lease&&clock()<lease.until;
  const seats=()=>pcs.filter(id=>at(id)===berth());
  const hands=(id,...items)=>items.every(k=>holding(id,k))&&freeHand(id);
  const pricePaid=()=>holding(MOIRA,BONUS), captainPaid=()=>[MAP,GOLD,LIST].every(k=>holding(CAPTAIN,k));
  const briefingFacts=id=>own(id).filter(f=>['listed-focus-transport','published-sailing','pirate-identity'].includes(f.predicate));
  const partyProperty=[LIST,FEE,BONUS,MAP,GOLD];
  const adapters=[ops.adapter,
    action('road','project',1800,o=>[V4,WEST].includes(o.visible.zone)?[{to:o.visible.zone===V4?WEST:V4}]:[],
      ({actorId:id,attempt:{to}})=>done([movable([id],at(id),to)])),
    action('trade-gate','gate',6,o=>[WEST,HARBOR].includes(o.visible.zone)&&!gate?[{to:o.visible.zone===WEST?HARBOR:WEST}]:[],
      ({actorId:id,attempt:{to}})=>done([movable([id],at(id),to)],true),{begin:()=>done([],true),onInterrupt:true,
        interrupt:()=>done([],true),apply(ctx){gate=ctx.phase==='begin'?ctx.actorId:null;}}),
    action('hire-keelboat','rental',60,local(HARBOR,id=>!lease&&hands(id,FEE)),({actorId:id})=>
      coloc(id,VOLL)&&!lease&&hands(id,FEE)?done([give(FEE,id,VOLL,HARBOR)],true,[{sourceRef:ref('rental'),gp:6*DAYS,days:DAYS,payee:VOLL}]):fail('no paid rental'),
    {apply:ctx=>{lease={until:ctx.now+DAYS*DAY};}}),
    action('board-keelboat','keelboat',6,o=>{const i=[HARBOR,BEACH].indexOf(o.visible.zone);return i>=0&&openRental()&&!voyage&&
      DOCKS[i]===berth()&&!holding(o.actorId,GOLD)?[{to:DOCKS[i]}]:[];},({actorId:id,attempt:{to}})=>openRental()&&!voyage&&berth()===to&&seats().length<rules.keelboat.row.capPassenger?
      done([movable([id],at(id),to)]):fail('keelboat moved or seats unavailable')),
    action('disembark','keelboat',6,o=>{const i=DOCKS.indexOf(o.visible.zone);return i>=0&&!voyage?[{to:[HARBOR,BEACH][i]}]:[];},
      ({actorId:id,attempt:{to}})=>!voyage?done([movable([id],at(id),to)]):fail('keelboat underway')),
    action('hire-cove-passage','rental',60,local(DOCKS[0],id=>!voyage&&!pricePaid()&&hands(id,BONUS)),({actorId:id})=>
      openRental()&&coloc(id,MOIRA)&&!voyage&&hands(id,BONUS)?done([give(BONUS,id,MOIRA,DOCKS[0])],false,
        [{sourceRef:ref('rental'),gp:150,payee:MOIRA}]):fail('captain not hired for Blackrock')),
    action('sail-keelboat','keelboat',SAILING,o=>DOCKS.includes(o.visible.zone)&&openRental()&&pricePaid()&&!voyage&&
      clock()+SAILING<=lease.until?[{to:DOCKS.find(z=>z!==o.visible.zone)}]:[],ctx=>{
      const {from,to,riders}=voyage;
      if(!fit(MOIRA)||at(MOIRA)!==from||!riders.every(id=>at(id)===from)||ctx.now>lease.until){
        gaps.add('keelboat interruption/rescue unbound');return fail('voyage not completed');
      }
      return done([movable([MOIRA,...riders],from,to)],true,[{sourceRef:ref('cove'),miles:MILES,seconds:SAILING,riders}]);
    },{begin:()=>done([],true),onInterrupt:true,interrupt:()=>done([],true),apply(ctx){
      voyage=ctx.phase==='begin'?{from:berth(),to:ctx.attempt.to,riders:seats()}:null;
    }}),
    action('give-property','project',6,o=>partyProperty.filter(k=>hands(o.actorId,k)).flatMap(item=>
      pcs.filter(to=>to!==o.actorId&&coloc(o.actorId,to)&&freeHand(to)).map(to=>({item,to}))),({actorId:id,attempt:{item,to}})=>
      coloc(id,to)&&hands(id,item)&&freeHand(to)?done([give(item,id,to,at(id))]):fail('hand or listener no longer available')),
    action('meet-yev','project',60,local(V4,()=>live&&!consent),()=>{
      const state=host().view(YEV).observation.own.state;
      return at(YEV)===V4&&state.hp>0&&!state.incapacitated?done([],true,[{sourceRef:SET,contact:YEV,terms:'post-trial audience'}]):fail('no able Yev at audience');
    },{apply(ctx){consent=ctx.actionId;learned(ctx,[fact(YEV,'audience','Mavericks agree; transport separate','hearing')]);}}),
    action('read-list','script',6,o=>scriptReadable(o.actorId)&&!has(o.actorId,TARGETS[0],'listed-focus-transport')?[{}]:[],
      ({actorId:id})=>scriptReadable(id)?done([],true):fail('no readable parchment'),{apply:ctx=>learned(ctx,names.map(n=>fact(n,'listed-focus-transport',true)))}),
    action('read-manifest','project',60,o=>o.visible.zone===HARBOR?TARGETS.flatMap((name,i)=>has(o.actorId,name,'listed-focus-transport')&&
      !has(o.actorId,name,'published-sailing')?[{ship:i}]:[]):[],({actorId:id,attempt:{ship:i}})=>coloc(id,PILOT)&&has(id,TARGETS[i],'listed-focus-transport')?
      done([],true,[{sourceRef:SET,from:PILOT,ship:TARGETS[i]}]):fail('no manifest received'),{apply:ctx=>learned(ctx,[manifestFact(ctx.attempt.ship)])}),
    action('brief-companion','project',6,o=>briefingFacts(o.actorId).length?
      pcs.filter(id=>id!==o.actorId&&at(id)===o.visible.zone&&fit(id)).map(to=>({to})):[],ctx=>{
      const {actorId:id,attempt:{to}}=ctx;
      return coloc(id,to)?done([],true):fail('listener no longer present and awake');
    },{apply(ctx){const factIds=briefingFacts(ctx.actorId).map(f=>f.id);
      const receipt=knowledge.explain({...ctx,attempt:{to:ctx.attempt.to,factIds}});check(receipt.status==='received','speech not received');
    }}),
    action('parley-lookout','lookouts',6,local(BEACH,id=>!escort.has(id)),({actorId:id})=>{
      if(!coloc(id,RIVER))return fail('no lookout can hear');
      const a=member(id).actor,mod=a.p.mod.Persuasion,floor=a.p.floor.Persuasion;
      check(Number.isFinite(mod)&&Number.isInteger(floor)&&Number.isInteger(a.exhaust),'unbound Persuasion');
      const faces=[dice.die(20),...(a.p.adv.Persuasion===true?[dice.die(20)]:[])],total=Math.max(floor,...faces)+mod-2*a.exhaust;
      return done([],true,[{sourceRef:ref('lookouts'),faces,total,dc:15}]);
    },{channel:'main',apply(ctx,d){if(d.information[0].total>=15)escort.add(ctx.actorId);else{
      standoff.add(ctx.actorId);gaps.add('hostile B1 confrontation unbound');
    }}}),
    action('cove-walk','project',60,o=>{
      const z=o.visible.zone,id=o.actorId;
      const choices=z===BEACH&&escort.has(id)?[B4]:z===B4?[BEACH,B5,...(has(id,CAPTAIN,'terms')?[GROVE]:[])]:[B5,GROVE].includes(z)?[B4]:[];
      return choices.filter(to=>!holding(id,GOLD)||([GROVE,B4].includes(z)&&[GROVE,B4].includes(to)&&freeHand(id))).map(to=>({to}));
    },({actorId:id,attempt:{to}})=>!holding(id,GOLD)||freeHand(id)?done([movable([id],at(id),to)]):fail('no hand to move cart')),
    action('meet-sharlei','captain',60,local(B4,id=>escort.has(id)&&!has(id,'private host','pirate-identity')),ctx=>
      coloc(ctx.actorId,CAPTAIN)?done([],true):fail('no private audience'),
    {apply:ctx=>learned(ctx,[fact('private host','pirate-identity',CAPTAIN,'hearing')])}),
    action('explain-mission','captain',60,local(B4,id=>has(id,'private host','pirate-identity')&&scriptReadable(id)&&!has(id,CAPTAIN,'terms')),
      ({actorId:id})=>coloc(id,CAPTAIN)&&scriptReadable(id)?done([give(LIST,id,CAPTAIN,B4)],true):fail('captain did not receive the list'),
      {apply:ctx=>learned(ctx,[fact(CAPTAIN,'terms','Zultan’s gold and map','hearing')])}),
    action('take-cove-property','treasure',60,o=>o.visible.zone===GROVE&&freeHand(o.actorId)?
      [MAP,GOLD].filter(k=>pos(k).holder===null&&pos(k).at===GROVE).map(item=>({item})):[],
    ({actorId:id,attempt:{item}})=>freeHand(id)&&pos(item).holder===null&&at(id)===pos(item).at?done([give(item,null,id,at(id))]):fail('property no longer accessible')),
    action('disclose-to-moira','project',6,local(DOCKS[1],id=>!voyage&&has(id,'private host','pirate-identity')),ctx=>
      coloc(ctx.actorId,MOIRA)&&at(RIVER)===BEACH&&fit(RIVER)&&!voyage?done([],true,
        [{sourceRef:SET,recipient:MOIRA,overheardBy:RIVER,signal:'lookout closes sensitive audience via visible flag'}]):fail('no listeners'),
    {apply(){privacy='closed-by-lookout';}}),
    action('reconfirm-privacy','project',120,local(B4,id=>escort.has(id)&&has(id,'private host','pirate-identity')),
      ({actorId:id})=>privacy==='closed-by-lookout'&&coloc(id,CAPTAIN)&&at(RIVER)===BEACH&&fit(RIVER)?done([],true,
        [{sourceRef:SET,terms:'lookout signals hired captain remains outside'}]):fail('no exposed audience to reconfirm'),
    {apply(){privacy='private';}}),
    action('settle-cove-bargain','conclude',60,local(B4,id=>hands(id,MAP,GOLD)),({actorId:id})=>
      coloc(id,CAPTAIN)&&hands(id,MAP,GOLD)&&holding(CAPTAIN,LIST)&&privacy==='private'?
        done([give(MAP,id,CAPTAIN,B4),give(GOLD,id,CAPTAIN,B4)],true,[{sourceRef:ref('conclude'),gp:25000,map:MAP,payee:CAPTAIN}]):
        fail('bargain not accepted; list, gold, map and safe audience required'),{apply(ctx){learned(ctx,[fact(CAPTAIN,'bargain','accepted','hearing')]);}}),
    action('issue-sealed-order','blade',60,o=>o.visible.zone===B4&&has(o.actorId,CAPTAIN,'bargain')?TARGETS.flatMap((_,i)=>
      intel(o.actorId,i)&&holding(CAPTAIN,orderId(i))?[{ship:i}]:[]):[],ctx=>{
      const {actorId:id,attempt:{ship:i}}=ctx;
      if(!captainPaid()||privacy!=='private'||!coloc(id,CAPTAIN)||ctx.now>=10*DAY||!intel(id,i)||
        !holding(CAPTAIN,orderId(i))||ctx.now>=when.close[i])return fail('no live authenticated single-ship order');
      return done([give(orderId(i),CAPTAIN,id,B4)],false,[{sourceRef:SET,issuer:CAPTAIN,courier:id,ship:TARGETS[i]}]);
    }),
    action('deliver-sealed-order','blade',60,o=>o.visible.zone===B5?TARGETS.flatMap((_,i)=>signed(o.actorId,i)?[{ship:i}]:[]):[],ctx=>{
      const {actorId:id,attempt:{ship:i},now,actionId}=ctx;
      if(!signed(id,i)||!['Landor','Bitterstem'].every(to=>coloc(id,to))||ops.orders[i]||now>=when.close[i])return fail('no timely crew receipt');
      return done([give(orderId(i),id,'Landor',B5)],true,[{sourceRef:SET,courier:id,receivers:['Landor','Bitterstem'],ship:TARGETS[i],actionId}]);
    },{apply(ctx){ops.orders[ctx.attempt.ship]={at:ctx.now,actionId:ctx.actionId,courier:ctx.actorId};}}),
    action('overnight','longRest',8*HOUR,local(HARBOR,id=>!host().currentTurn(id)&&!party.rests.state(id).active&&
      (party.rests.state(id).lastLongRestFinished===null||clock()>=party.rests.state(id).lastLongRestFinished+16*HOUR)),()=>done(),
      {rest:'long',begin:()=>done([],true),onInterrupt:true,interrupt:()=>done([],true),apply(ctx){
        if(ctx.phase==='begin')party.rests.begin(ctx.actorId,'long');else party.rests.abandon(ctx.actorId);
      }})
  ];
  function visible(id){
    const zone=at(id);
    if([V4,BED].includes(zone))return null;
    const people=[...pcs,...npcBodies.keys()].filter(to=>at(to)===zone).map(to=>to===CAPTAIN?'private host':to);
    const objects=entities.filter(e=>holding(id,e.id)||pos(e.id).holder===null&&pos(e.id).at===zone||e.id===BOAT&&pos(e.id).at===zone).map(e=>e.id);
    return {zone,people,objects,...(DOCKS.includes(zone)&&{underway:!!voyage}),...(zone===BEACH&&{escorted:escort.has(id),standoff:standoff.has(id)})};
  }
  function finishRest({actorId:id}){
    const period=party.rests.finish(id);
    check(period.status==='finished','unfinished overnight');
    const result=party.rests.apply(period.recovery);
    check(result.status==='applied','long rest did not recover');
    restReceipts.set(id,result.event);
    return {ok:true,recovery:result.event.recoveryEvidence,completionEvent:result.event};
  }
  function transitEffects(d){
    if(!d.effects?.length)return d;
    const effects=d.effects.map(e=>e.kind==='transfer'?{...e,loads:[...e.loads,...carried(e.ids).map(id=>({id,units:0}))]}:e);
    if(effects.some(e=>e.kind==='transfer'&&e.to===MOUTH&&pcs.every(id=>e.ids.includes(id)||at(id)===MOUTH)))
      effects.push(passage('opened-for-party'));
    return {...d,effects};
  }
  return {adapters,actors,entities,events:ops.events,zones:[...zones,...ops.zones],edges:[...edges,...ops.edges],
    verification:{sourceRef:SET,times:{'ship1-window':when.close[0],'ship2-window':when.close[1]}},visible,transitEffects,
    mageConsent:()=>consent!==null,sleeping,asleepView(id){const o=host().view(id).observation;return {...o,visible:{zone:null,people:[],objects:[]}};},
    attach(){const rows=names.map(n=>fact(n,'listed-focus-transport',true));
      knowledge.observe('wizard','authenticated Thrul briefing',rows.concat(previouslyBriefed.map(n=>manifestFact(TARGETS.indexOf(n)))));},
    finishRest,prepare(id,spells){return member(id).prepare(restReceipts.get(id),spells);},safeBeyondNotes:()=>pcs.every(aware),
    authority:{fleet:ops.state,restReceipt:id=>restReceipts.get(id)??null,conditions:()=>structuredClone(when),
      outcome:()=>evaluateObjectives(host(),split,{missing:[...gaps].map(reason=>({part:'*',reason,sourceRef:SET}))})}
  };
}
