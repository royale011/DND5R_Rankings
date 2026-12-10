// Conditional rooms 33/31 mechanism composition. Guard combat, the approach
// hazards and the selected NPC leverage/lore allocation remain material gaps.
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {basename} from 'node:path';
import {fileURLToPath} from 'node:url';
import {isDeepStrictEqual as equal} from 'node:util';
import {AdventureSession} from './session.mjs';
import {registerOwnTurns} from './own-turn-binding.mjs';
import {composeDoomvaultTurns} from './doomvault_turns.mjs';
import {bindKeyedGates} from './keyed_gates.mjs';
import {evaluateObjectives} from './objectives.mjs';
import {cardContracts} from './card_contracts.mjs';
import {healAmount} from './doomvault-native.mjs';
const root=new URL('./',import.meta.url),read=n=>readFileSync(new URL(n,root));
const sha=x=>createHash('sha256').update(x).digest('hex'),need=(v,m)=>{if(!v)throw Error(m);return v;};
const manifest=read('manifest.json'),edition=sha(manifest);
need(edition===basename(fileURLToPath(root)),'wrong Doomvault address');
for(const [file,h] of Object.entries(JSON.parse(manifest)))need(sha(read(file))===h,'changed Doomvault member '+file);
const binding=JSON.parse(read('doomvault.json')),{rules,native}=binding;
const lib=n=>import(new URL(`../${native}/adventure/${n}.mjs`,root));
const [{openParty},{Actor,Dice},{createInformationState,createInformationResolver}]=await Promise.all(
  ['party_source','native','information'].map(lib));
const REF='project:2E-rooms33-31-mechanisms-v1',TEST=['tests/test_adventure_doomvault.py','tests/adventure_doomvault.mjs'];
const A='Dread Legion Outpost',B='Hall of Necromancy',T='Temples of Oppression';
const pcIds=['wizard','cleric','warlock','rogue'],scouts=['follow-lead','follow-partner'];
const ref=k=>rules[k].ref,obs=(subject,field,value)=>({kind:'observed',subject,field,value});
const copy=x=>structuredClone(x),clean=d=>{const {adapterId,...args}=d;return args;};
const absent=reason=>({ok:false,reason}),yes=(effects=[],payload=null,information=[])=>({ok:true,apply:true,effects,payload,information});
export const sourceDecisions=Object.freeze({
  nodes:'Area33 Cavern Guard Post / Dread Legion Outpost and Area31 Undying Laboratory / Hall of Necromancy. Their soul-energy disruption is separate from transport function. Two local targets never unlock the six-other-gates Phylactery Vault condition.',
  approach:'The numbered route is 33->34->35->white35/32->32->31. Local distances and three 5-ft monument tiers are authored. In the controlled fixture, present creatures in each numbered room have clear, lit same-room sight/speech and spell lanes within60ft (120ft for Dispel); this is not a whole-map visibility rule. Source guards, Shard Storm, room hazards, guard merger and their full actions are not cleared by this mechanism runner. controlled-fixture is an explicit external-control prerequisite, not a battle victory or a score.',
  knowledge:'Phaia and Kelson each have two pieces, not four guaranteed Vault facts. vault-sequence assigns the first two Vault entries to Phaia and the last two to Kelson as a reviewed project knowledge allocation. Repeated/other-category/no-bargain alternatives retain their actual replies. Disruption reads the individual actual need/procedure knowledge, never a count of interviews or four personal lore counters. This initial briefing does not supply the Vault need fact; other genuinely learned/reported need facts are valid without replaying these NPCs or this lore order.',
  cooperation:'Phaia is alive at her printed 66 HP. The life-preservation bargain is an independent explicit fixture condition plus an actual dialogue, not an effect of a safe corridor. She retains her original key and uses her own Arcana+7/action when sharing it. Kelson is the printed Commoner-derived half-elf, stable0/4 HP, normal healing, no free combat/check assistance.',
  portal:'Project endpoint-area-union reading: crossing to the opposite endpoint does not end the connection; leaving both endpoint numbered areas does, even if still in the same zone. origin-area-only is a separately labeled narrower comparison. Applied keys, destination suppression and original-creator location are distinct.',
  handling:'Ordinary take/draw/give/stow uses the actual object interaction or Utilize action. Holding an already drawn key to a field is the source gate trigger, without an invented main-action upkeep. Copy and disruption are actual main actions. Syranna\'s complete, actually heard explanation of white barriers/black teleportation grants their general nature. The touched-rim DC10 Study is an alternative acquisition route, never an extra mandatory gate tax.',
  gatehouse:'Returning via the any-possessed-glyph-key exception is bound for that real creature and its carried objects; no gatehouse attunement is invented. Group gatehouse transport without individual keys is not asserted. Initial and follow-up Syranna circle admissions go to the selected legal entry33, never directly to31. Follow-up receipt accepts either actual route speech plus the real usable key, or an actual key handoff/telepathic zone names plus actually heard gate instructions and entry permission; a mandatory report string is not added.',
  alert:'Book wall time inside numbered Doomvault areas: +1 per4h; continuous outside: -1 per24h, floor0 (the continuous-period counter is a project clock binding). Project first exposure is documented but its source guard perception trigger remains unbound. The card charges each choice to rest for an hour: +1 when an actual group rest reservation begins, without awaiting recovery or charging every member. The two authored resting positions are gatehouse and controlled area33. Project alert2 records a merger material gap; alert3 closes only the explicitly opened gatehouse physical emergency exit. Other authorized black routes remain available.',
  damage:'General active-field intrusion2d4/push10ft; disrupted-field operative3d6; failed disruption2d6. The printed instead-of2d6 comparison is retained as an inconsistency, not used to change general2d4. In this self-entry slice, damage is once per actual actor turn per physical gate; every illegal entry pushes10ft, with no start-turn damage.',
  restrictions:'Character item-attunement slots/short rests do not control zone attunements. Dispel Magic only gives the specific subsequent disruption advantage for up to60s; it does not close/destroy gates, teach their nature or help copying. No default soul binding, replacement character, extra rest or ally resource refill.'
});

export function openDoomvault({level=9,seed=1,approach='unbound',phaiaBargain='unestablished',lore='vault-sequence',
  syrannaAvailable=true,receiverPresent=true,receiverUnderstands=true,receiverAccepts=true,portalReading='endpoint-union',horizon=28800}={}){
  need([9,10].includes(level)&&Number.isSafeInteger(seed)&&seed>=0&&seed<=0xffffffff&&
    ['unbound','controlled-fixture'].includes(approach)&&['unestablished','life-preservation'].includes(phaiaBargain)&&
    ['vault-sequence','repeated','sector-only'].includes(lore)&&[syrannaAvailable,receiverPresent,receiverUnderstands,receiverAccepts].every(x=>typeof x==='boolean'),'unbound Doomvault configuration');
  need(Number.isSafeInteger(horizon)&&horizon>=60&&horizon<=259200,'unbound observation horizon');
  const dice=new Dice(seed);let session,party,turns,gates,info,permit=null,turnLease=null,inventoryRevision=0,
    introDone=false,bargainDone=false,materialStop=false,restPermit=null,bookAlert=0,projectAlert=0,insideSeconds=0,outsideSeconds=0,
    accrued=0,exitOpen=true,serial=0;
  const gaps=new Set(),history=[],checks=[],damage=[],communication=[],knowledgeEvents=[],loreRevealed=new Set(),pending=new Map(),queue=[];
  const proofs=new WeakMap(),contactReceipts=new WeakMap(),dispelReceipts=new WeakMap(),speechPending=new Map();
  const restPeriods=new Map(),chargedRestGroups=new Set(),entryGrants=new Set(),routeReceipts=new Map(),keyReceipts=new Map(),loreReplies=new Map();
  const held=new Map([...pcIds,'phaia','kelson',...scouts].map(id=>[id,new Set()]));
  const objectUse=new Map(),lifeRecovery=new Map(),deathDue=new Map(),prone=new Set(['kelson']),speakerBusy=new Map();
  const restReceipts=[],receivedEntries=new Map(),lastSight=new Map();let reusable=false,lastReconcile=null;
  const clock=()=>session?.now??0;
  // Numbered room membership and zone membership are deliberately separate.
  const places={};
  const loc=(id,area,zone,xyz=[0,0,0])=>places[id]={id,area,zone,xyz};
  loc('gatehouse','gatehouse','gatehouse');loc('exterior','exterior','outside');loc('supply','supply','outside');
  for(const [room,zone] of [[33,A],[34,A],[35,A],[32,B],[31,B],[101,T]])loc('area'+room,String(room),zone);
  for(const [id,room,zone] of [['g33',33,A],['g31',31,B],['g101',101,T]]){
    loc(id+'-rim',String(room),zone,[0,0,0]);loc(id+'-field',String(room),zone,[5,0,0]);loc(id+'-back',String(room),zone,[-5,0,0]);
  }
  loc('white35-rim','35',A);loc('white32-rim','32',B,[10,0,0]);loc('white-field','white35/32','gate-boundary',[5,0,0]);
  loc('white35-back','35',A,[-5,0,0]);loc('white32-back','32',B,[15,0,0]);
  loc('stone32','32',B,[0,0,15]);loc('stone35','35',A,[0,0,0]);
  const connections=[['gatehouse','exterior',20],['area33','g33-rim',10],['g33-rim','g33-back',5],
    ['area33','area34',30],['area34','area35',60],['area35','white35-rim',10],['white32-rim','area32',10],
    ['area32','stone32',30],['area35','stone35',10],['area32','area31',40],['area31','g31-rim',10],['g31-rim','g31-back',5],
    ['area101','g101-rim',10],['g101-rim','g101-back',5],['white35-rim','white35-back',5],['white32-rim','white32-back',5]];
  const edges=connections.flatMap(([a,b,feet])=>[[a,b,feet],[b,a,feet]]).map(([from,to,feet])=>({id:from+'>'+to,from,to,feet,sourceRef:REF}));
  for(const [from,to] of [['white35-rim','white32-rim'],['white32-rim','white35-rim'],['white35-rim','white-field'],['white-field','white35-rim'],
    ['white32-rim','white-field'],['white-field','white32-rim'],...['g33','g31','g101'].flatMap(g=>[[g+'-rim',g+'-field'],[g+'-field',g+'-rim']])])edges.push({id:from+'>'+to,from,to,feet:from.startsWith('white')&&to.endsWith('-rim')&&from.endsWith('-rim')?10:5,sourceRef:REF});
  for(const [from,to] of [['white-field','white35-back'],['white-field','white32-back'],...['g33','g31','g101'].map(g=>[g+'-field',g+'-back'])])
    edges.push({id:from+'>'+to,from,to,feet:10,sourceRef:ref('gate-features')});
  const white=[{id:'white35/32',zones:[A,B],rims:['white35-rim','white32-rim'],field:'white-field',ref:ref('area35')}];
  const black=[{id:'g33',zone:A,area:'33',rims:['g33-rim'],field:'g33-field',ref:ref('area33')},
    {id:'g31',zone:B,area:'31',rims:['g31-rim'],field:'g31-field',ref:ref('area31')},
    {id:'g101',zone:T,area:'101',rims:['g101-rim'],field:'g101-field',ref:ref('area101')}];
  const initialItems=[{id:'rebel-key',kind:'item',zone:'supply'},{id:'phaia-key',kind:'item',holder:'phaia'},
    {id:'player-map',kind:'item',zone:'supply'},...pcIds.slice(0,3).map(id=>({id:id+'-pouch',kind:'item',holder:id})),
    {id:'wizard-book',kind:'item',holder:'wizard'}];
  held.get('phaia').add('phaia-key');
  const npc=new Map();
  const add=(id,profile,zone,opts={})=>{
    const r={id,profile,zone,hp:profile==='Necromancer'?66:4,maxHp:profile==='Necromancer'?66:4,dead:false,stable:false,
      failures:0,successes:0,incapacitated:false,speed:30,arcana:profile==='Necromancer'?7:0,rev:0,...opts};
    r.p={hp:r.maxHp,cls:'NPC'};r.temp=0;
    const io=Object.freeze({snapshot:()=>({version:JSON.stringify([r.rev,r.hp,r.dead,r.stable,r.failures,r.successes,r.incapacitated]),
      state:{hp:r.hp,maxHp:r.maxHp,dead:r.dead,incapacitated:r.hp<=0||r.dead||r.incapacitated,speed:r.speed,sourceRef:ref(profile)}}),enumerate:()=>[],commit:()=>false});
    npc.set(id,r);return {id,identity:id,role:'npc',zone,io};
  };
  const npcRows=[add('phaia','Necromancer','area31'),add('kelson','Commoner','area31',{hp:0,stable:true}),
    ...scouts.map(id=>add(id,'Commoner',receiverPresent?'gatehouse':'exterior'))];
  const rows=()=>session?session.verificationHeader().positions.map(p=>session.position(p.id)):[];
  const position=id=>session?session.position(id):initialItems.find(p=>p.id===id)??{id,at:npc.get(id)?.zone??'gatehouse',holder:null};
  const at=id=>position(id).at??position(id).zone;
  const area=id=>places[at(id)]?.area;
  const zone=id=>places[at(id)]?.zone;
  const member=id=>party?.actors.find(m=>m.id===id),body=id=>member(id)?.actor??npc.get(id);
  const health=id=>{const a=body(id);return {hp:a.hp,maxHp:a.p?.hp??a.maxHp,dead:a.dead,stable:!!a.stable,failures:a.failures??0,successes:a.successes??0};};
  const able=id=>{const a=body(id);return !!a&&a.hp>0&&!a.dead&&!a.incapacitated&&!a.special?.incapacitated;};
  // Every registered body here is a source-backed creature. Being alive and
  // holding an item is distinct from permission to perform an action.
  const livingCreature=id=>{const a=body(id);return !!a&&!a.dead;};
  const onPerson=(item,actor)=>{
    let p=position(item);const seen=new Set();while(p.holder!==null&&p.holder!==undefined){if(p.holder===actor)return true;
      need(!seen.has(p.holder),'inventory cycle');seen.add(p.holder);p=position(p.holder);}return false;
  };
  const heldBy=(item,actor)=>held.get(actor)?.has(item)&&onPerson(item,actor);
  const handFree=id=>(held.get(id)?.size??0)<2;
  const members=pcIds.map((id,i)=>({id,pick:`${['Wizard','Cleric','Warlock','Rogue'][i]}:${level}:0:0:0:0`,zone:'gatehouse',lastLongRestFinished:null,
    inventory:{read:()=>({revision:JSON.stringify([inventoryRevision,...initialItems.map(x=>[x.id,position(x.id).holder]),gates?.revision()??0]),
      canSpeak:able(id),freeHand:handFree(id),held:[...(held.get(id)??[])].map(id=>({id})),
      carried:initialItems.filter(x=>onPerson(x.id,id)).map(x=>({id:x.id}))}),
      readableBook:()=>id==='wizard'&&onPerson('wizard-book',id),
      allows:(_n,c)=>(!c.verbal||able(id))&&(!c.somatic||handFree(id))&&c.materials.every(m=>
        !m.consumed&&!m.minCp&&onPerson(id+'-pouch',id)&&handFree(id))}}));
  const allocations=lore==='vault-sequence'?{phaia:['vault1','vault2'],kelson:['vault3','vault4']}:
    lore==='repeated'?{phaia:['vault1','vault2'],kelson:['vault1','vault2']}:{phaia:['sector1','sector2'],kelson:['sector3','sector4']};
  const loreFacts={vault1:{subject:'vault',predicate:'lore',value:'Kazit Gul beneath the Doomvault'},
    vault2:{subject:'vault',predicate:'lore',value:'Szass Tam repurposed the vault'},
    vault3:{subject:'vault',predicate:'lore',value:'Elite lich phylacteries are protected there'},
    vault4:{subject:'black-gates',predicate:'need-disruption',value:true},
    sector1:{subject:'Abyssal Prisons',predicate:'rumor',value:'Maze of Undoing has no easy exit'},
    sector2:{subject:'Far Realm Cysts',predicate:'rumor',value:'Creatures guard a powerful shrine'},
    sector3:{subject:'Forests of Slaughter',predicate:'rumor',value:'Hunters steal glyph keys'},
    sector4:{subject:'Predator Pools',predicate:'rumor',value:'A hag seeks allies'}};
  function actualFacts(id){return info.projectDecision(id).facts;}
  function content(f){return f.predicate==='reportedClaim'?f.value:f;}
  const knows=(id,predicate)=>actualFacts(id).some(f=>{const c=content(f);return c.subject==='black-gates'&&c.predicate===predicate&&c.value===true;});
  const local=(a,b)=>area(a)===area(b);
  const hear=(a,b)=>able(a)&&(b==='syranna'?at(a)==='gatehouse'&&syrannaAvailable:able(b)&&local(a,b));
  party=openParty({members,clock,dice,createInformationState,bindInformation:state=>info=createInformationResolver({state,
    opportunities:[{id:'observe',method:'observe',label:'Actual contact or observation'},
      {id:'interview',method:'interview',label:'Actual source conversation',targets:['syranna','phaia','kelson']},
      {id:'report',method:'report',label:'Actual report to a present listener',targets:[...pcIds,...scouts]}],adapters:{
      now:clock,quote:r=>({ok:!!permit&&r.actor===permit.actorId,token:{actionId:permit?.actionId??null}}),
      pay:({request,token,reservation})=>{const ok=!!permit&&request.actor===permit.actorId&&token.actionId===permit.actionId&&
        reservation.actionId===permit.actionId&&(permit.kind==='observation'||permit.phase==='resolve'&&permit.now-permit.startedAt===permit.plan.duration);
        return {ok,costs:ok&&permit.kind!=='observation'?[{actor:request.actor,actionId:permit.actionId,seconds:permit.plan.duration}]:[]};},
      time:(_r,charge)=>permit?.kind==='observation'&&charge({actionId:permit.actionId})?{status:'completed'}:{status:'denied'},
      geometry:({actor,op,recipient})=>op==='observe'?{ok:permit?.kind==='observation'&&actor===permit.actorId,scope:permit?.scope??REF,senses:['sight','hearing','touch']}:
        {ok:permit?.phase==='resolve'&&(op==='interview'?able(actor)&&(permit.attempt.target==='syranna'?at(actor)==='gatehouse':local(actor,permit.attempt.target)):
          op==='speech'&&hear(actor,recipient)&&(!scouts.includes(recipient)||receiverUnderstands)),scope:REF},
      perceive:()=>{need(permit?.kind==='observation','unbound Doomvault perception');return {observations:permit.observations};},
      contact:({actor,target,op,args})=>{
        const available=target==='syranna'?syrannaAvailable&&at(actor)==='gatehouse'&&(!scouts.includes(actor)||receiverUnderstands):hear(actor,target)&&
          (target==='phaia'?approach==='controlled-fixture'&&phaiaBargain==='life-preservation':target==='kelson'&&body(target).hp>0);
        if(op==='assess')return {present:available,communicates:available,knows:available,willingness:available?'willing':'refuses',creatureType:'Humanoid',scope:REF};
        need(op==='reply'&&available,'unbound source reply');
        if(target==='syranna')return {claims:[{subject:'gates',predicate:'use-instructions',value:true},
          {subject:'black-gates',predicate:'black-gate-nature',value:true},{subject:'map',predicate:'entry-point',value:'33'}]};
        const selected=allocations[target].filter(id=>!id.startsWith('vault')||Number(id.slice(5))<=1||
          Array.from({length:Number(id.slice(5))-1},(_,i)=>'vault'+(i+1)).every(prior=>loreRevealed.has(prior)||allocations[target].indexOf(prior)<allocations[target].indexOf(id)&&allocations[target].includes(prior)));
        loreReplies.set(permit.actionId,selected);return {claims:selected.map(id=>loreFacts[id])};
      },skill:()=>({unsupported:'Only source-permitted conditional conversations are bound; no generic loyalty check'}),
      communication:({actor,recipient,op})=>({ok:op==='executeSpeech'&&[...pcIds,...scouts].includes(recipient)&&hear(actor,recipient)&&(!scouts.includes(recipient)||receiverUnderstands)})
    }})});
  const pcTurns=registerOwnTurns(party);turns=composeDoomvaultTurns(pcTurns,npcRows,clock);
  const gap=(reason,part='*',sourceRef=REF)=>gaps.add(JSON.stringify({part,reason,sourceRef}));
  const notes=(kind,value)=>history.push({at:clock(),kind,...copy(value)});
  function observe(ctx,actorId,observations,scope=REF){
    if(!observations.length)return;need(!permit,'nested observation');permit={...ctx,actorId,kind:'observation',observations,scope};
    try{need(info.resolve({actor:actorId,opportunity:'observe',args:{}}).status==='resolved','unreceived observation');}
    finally{permit=null;}
  }
  const identityFacts=id=>[...pcIds,...npc.keys()].filter(other=>other!==id&&local(id,other)).map(subject=>({sense:'sight',subject,predicate:'identity',value:true}));
  function touchKnowledge(ctx,actorId,kid){
    need(gates.keyLive(kid)&&((heldBy(kid,actorId))||local(actorId,position(kid).holder??kid)),'no actual key touch');
    observe(ctx,actorId,[{sense:'touch',subject:kid,predicate:'glyph-zones',value:gates.attunements(kid)}]);
  }
  function arcana(ctx,details,advantage=false){
    need(ctx.phase==='resolve'&&turns.currentTurn(ctx.actorId)&&ctx.plan.channel==='main','Arcana requires the actual source main action');
    const m=member(ctx.actorId),mod=m?m.actor.p.mod.Arcana:npc.get(ctx.actorId).arcana;
    need(Number.isFinite(mod),'missing actual Arcana source modifier');
    const floor=m?m.actor.p.floor.Arcana:1,faces=[dice.die(20),...(advantage?[dice.die(20)]:[])],face=Math.max(floor,...faces);
    const roll={actor:ctx.actorId,at:ctx.now,faces,floor,modifier:mod,total:face+mod,advantage,sourceRef:m?.selection??ref(npc.get(ctx.actorId).profile)};
    checks.push({...roll,...details});const proof=Object.freeze({});proofs.set(proof,{...details,actor:ctx.actorId,actionId:ctx.actionId,roll});return {proof,roll};
  }
  gates=bindKeyedGates({keys:[{id:'rebel-key',zones:[A],sourceRef:ref('introduction')},{id:'phaia-key',zones:[B,T],sourceRef:ref('area31')}],
    white,black,places,clock,portalReading,refs:{features:ref('gate-features'),black:ref('black-gates'),barriers:ref('barriers'),dispel:ref('Dispel Magic')},world:{
      position,onPerson,held:heldBy,able,livingCreature,currentTurn:id=>turns.currentTurn(id),knows,
      keysTouch:(a,b)=>{const x=position(a).holder,y=position(b).holder;return x&&y&&at(x)===at(y);},
      consumeArcana(proof,expected){const p=proofs.get(proof);if(!p||Object.entries(expected).some(([k,v])=>p[k]!==v))return null;proofs.delete(proof);return p.roll;},
      consumeContact(receipt){const p=contactReceipts.get(receipt);if(!p||p.at!==clock())return null;contactReceipts.delete(receipt);return p;},
      consumeDispel(proof,gate){const p=dispelReceipts.get(proof);if(!p||p.gate!==gate||p.at!==clock())return false;dispelReceipts.delete(proof);return true;}
    }});
  const moveEffect=(ids,from,to,mode='movement')=>{
    const moving=rows().filter(p=>{let id=p.id;for(;;){if(ids.includes(id))return true;
      if(position(id).holder===null)return false;id=position(id).holder;}}).map(p=>p.id);
    return {kind:'transfer',mode,edgeId:from+'>'+to,from,to,ids,capacity:moving.length,loads:moving.map(id=>({id,units:1}))};
  };
  const custody=(id,from,to,where)=>({kind:'custody',entityId:id,fromHolder:from,toHolder:to,at:where});
  const mutation=(id,sourceRef,options)=>({id,edition,sourceRef,testRefs:TEST,observes:['power','access','received','alert','field','portal','key','entry'],propose:()=>[],begin:()=>({ok:true}),...options});
  const allActors=[...pcIds,...npc.keys()];
  const current=id=>turns.currentTurn(id);
  // NPC state queries do not use the party's rest table.
  const resting=id=>pcIds.includes(id)&&!!party.rests.state(id).active;
  const canAct=id=>able(id)&&!materialStop&&!resting(id)&&!speakerBusy.has(id)&&id!=='kelson'&&(id!=='phaia'||bargainDone);
  const free=id=>current(id)&&objectUse.get(id)!==current(id).id;
  const channel=(id,ch)=>current(id)&&turns.actionAllowed(id,{channel:ch,occupancy:0});
  function objectChannels(id){return [...(free(id)?['free']:[]),...(channel(id,'main')?['main']:[])];}
  const adapters=[];
  function ordinary(id,sourceRef,offers,resolve,apply,{interaction=false,duration=0,kind='main'}={}){
    const permitted=actor=>canAct(actor)&&(actor!=='phaia'||['touch-key','copy-key'].includes(id));
    adapters.push(mutation(id,sourceRef,{propose:o=>permitted(o.actorId)?offers(o):[],precheck(o,d){
      need(permitted(o.actorId)&&offers(o).some(x=>equal(x,clean(d))),'no current '+id);
      const ch=d.channel??kind;need(current(o.actorId)||ch==='exclusive','missing actual actor turn');
      return {channel:ch,duration,occupancy:duration,payment:null,onInterrupt:false};
    },begin:()=>({ok:true,apply:interaction}),resolve,
    apply(ctx,result){if(ctx.phase==='begin'){if(ctx.plan.channel==='free')objectUse.set(ctx.actorId,current(ctx.actorId).id);return;}
      apply?.(ctx,result);
    }}));
  }
  function stageHits(hits,extraDrops=[],afterPush={}){
    const drop=new Set(extraDrops);
    for(const h of hits){const a=body(h.id);need(a&&!a.dead,'invalid force target');
      if(member(h.id))need(!a.barrierPool&&!a.prayer&&!a.rageOn&&!a.con,'unbound force modifier/concentration');
      if(a.hp>0&&h.amount-Math.min(a.temp??0,h.amount)>=a.hp)for(const id of held.get(h.id))drop.add(id);
    }
    return [...drop].filter(id=>position(id).holder!==null).map(id=>custody(id,position(id).holder,null,afterPush[position(id).holder]??at(id)));
  }
  function applyHits(hits){
    for(const h of hits){const a=body(h.id),before=health(h.id);
      if(pcIds.includes(h.id)){
        if(resting(h.id))restCall('interrupt',[h.id,{kind:'damage',damage:h.amount,sourceRef:h.sourceRef}]);
        if(a.hp>0)a.hit(h.amount,dice);
        else if(h.amount>0){a.temp-=Math.min(a.temp,h.amount);if(a.stable){a.stable=false;a.failures=0;a.successes=0;}
          a.failures++;a.dead=a.failures>=3||h.amount>=a.p.hp;}
      }else{
        a.hp=Math.max(0,a.hp-h.amount);if(a.hp===0&&h.id!=='kelson')a.dead=true;
        else if(a.hp===0&&h.amount>0){a.stable=false;a.failures++;a.dead=a.failures>=3||h.amount>=a.maxHp;}
        a.rev++;
      }
      if(a.hp===0){prone.add(h.id);held.get(h.id).clear();inventoryRevision++;}
      damage.push({at:clock(),...h,before,after:health(h.id)});
    }
  }
  function restCall(method,args){need(!restPermit,'nested rest');restPermit=method;try{return party.rests[method](...args);}finally{restPermit=null;}}
  const knownKeyZones=id=>{
    const all=new Map();for(const f of actualFacts(id))if(f.predicate==='glyph-zones')all.set(f.subject,f.value);return all;
  };
  const hereKeys=id=>gates.keys().filter(k=>gates.keyLive(k.id)&&at(k.id)===at(id));
  const rims=id=>[...white,...black].filter(g=>g.rims.includes(at(id)));
  const stepCost=(id,feet)=>prone.has(id)?feet*2:feet;
  const moveBudget=id=>turnLease?.actorId===id?turnLease.movement-turnLease.moved:0;
  ordinary('take',REF,o=>handFree(o.actorId)?initialItems.filter(x=>position(x.id).holder===null&&at(x.id)===at(o.actorId)&&
    (!['rebel-key','phaia-key'].includes(x.id)||gates.keyLive(x.id))).flatMap(x=>objectChannels(o.actorId).map(channel=>({item:x.id,channel}))):[],
    ctx=>yes([custody(ctx.attempt.item,null,ctx.actorId,at(ctx.actorId))]),ctx=>{
      held.get(ctx.actorId).add(ctx.attempt.item);inventoryRevision++;
      if(['rebel-key','phaia-key'].includes(ctx.attempt.item))touchKnowledge(ctx,ctx.actorId,ctx.attempt.item);
    },{interaction:true});
  ordinary('draw',REF,o=>handFree(o.actorId)?initialItems.filter(x=>onPerson(x.id,o.actorId)&&!heldBy(x.id,o.actorId))
    .flatMap(x=>objectChannels(o.actorId).map(channel=>({item:x.id,channel}))):[],ctx=>yes(),ctx=>{
      held.get(ctx.actorId).add(ctx.attempt.item);inventoryRevision++;
      if(['rebel-key','phaia-key'].includes(ctx.attempt.item)&&gates.keyLive(ctx.attempt.item))touchKnowledge(ctx,ctx.actorId,ctx.attempt.item);
    },{interaction:true});
  ordinary('stow',REF,o=>[...held.get(o.actorId)].flatMap(item=>objectChannels(o.actorId).map(channel=>({item,channel}))),
    ()=>yes(),ctx=>{held.get(ctx.actorId).delete(ctx.attempt.item);inventoryRevision++;},{interaction:true});
  ordinary('give',REF,o=>[...held.get(o.actorId)].flatMap(item=>allActors.filter(id=>id!==o.actorId&&at(id)===at(o.actorId)&&able(id)&&handFree(id)&&
    (pcIds.includes(id)||scouts.includes(id)&&receiverAccepts)).flatMap(target=>objectChannels(o.actorId).map(channel=>({item,target,channel})))),
    ctx=>yes([custody(ctx.attempt.item,ctx.actorId,ctx.attempt.target,at(ctx.actorId))]),ctx=>{
      held.get(ctx.actorId).delete(ctx.attempt.item);held.get(ctx.attempt.target).add(ctx.attempt.item);inventoryRevision++;
      if(['rebel-key','phaia-key'].includes(ctx.attempt.item))queue.push({event:'key-received',actor:ctx.attempt.target,
        from:ctx.actorId,key:ctx.attempt.item,sourceActionId:ctx.actionId});
    },{interaction:true});
  ordinary('touch-key',ref('keys'),o=>hereKeys(o.actorId).filter(k=>position(k.id).holder===o.actorId||position(k.id).holder==='phaia'&&bargainDone)
    .flatMap(k=>objectChannels(o.actorId).map(channel=>({key:k.id,channel}))),ctx=>yes(),ctx=>touchKnowledge(ctx,ctx.actorId,ctx.attempt.key),{interaction:true});
  ordinary('place-key-in-field',ref('white-gates'),o=>rims(o.actorId).flatMap(g=>gates.keys().filter(k=>gates.canApply(o.actorId,k.id,g.id))
    .flatMap(k=>objectChannels(o.actorId).map(channel=>({key:k.id,gate:g.id,channel})))),ctx=>{
      const g=gates.gate(ctx.attempt.gate),kid=ctx.attempt.key;
      return yes([custody(kid,ctx.actorId,null,at(ctx.actorId)),moveEffect([kid],at(ctx.actorId),g.field)]);
    },ctx=>{gates.applyKey(ctx.actorId,ctx.attempt.key,ctx.attempt.gate);held.get(ctx.actorId).delete(ctx.attempt.key);inventoryRevision++;},{interaction:true});
  ordinary('retrieve-field-key',ref('white-gates'),o=>handFree(o.actorId)?rims(o.actorId).flatMap(g=>gates.keys().filter(k=>gates.keyLive(k.id)&&position(k.id).holder===null&&at(k.id)===g.field)
    .flatMap(k=>objectChannels(o.actorId).map(channel=>({key:k.id,gate:g.id,channel})))):[],ctx=>{
      const g=gates.gate(ctx.attempt.gate),kid=ctx.attempt.key;return yes([moveEffect([kid],g.field,at(ctx.actorId)),custody(kid,null,ctx.actorId,at(ctx.actorId))]);
    },ctx=>{held.get(ctx.actorId).add(ctx.attempt.key);inventoryRevision++;queue.push({event:'touch-held',actor:ctx.actorId,key:ctx.attempt.key});},{interaction:true});
  ordinary('apply-key',ref('gate-features'),o=>current(o.actorId)?rims(o.actorId).flatMap(g=>gates.keys().filter(k=>gates.canApply(o.actorId,k.id,g.id)&&
    !gates.applications().some(a=>a.key===k.id&&a.gate===g.id&&a.active)).map(k=>({key:k.id,gate:g.id,channel:'free'}))):[],
    ctx=>yes(),ctx=>{gates.applyKey(ctx.actorId,ctx.attempt.key,ctx.attempt.gate);touchKnowledge(ctx,ctx.actorId,ctx.attempt.key);});
  ordinary('open-black',ref('black-gates'),o=>current(o.actorId)?black.filter(g=>g.rims.includes(at(o.actorId))).flatMap(g=>gates.keys()
    .filter(k=>gates.canApply(o.actorId,k.id,g.id)).flatMap(k=>black.filter(to=>to.id!==g.id&&(knownKeyZones(o.actorId).get(k.id)??[]).includes(to.zone))
      .map(to=>({key:k.id,gate:g.id,to:to.id,channel:'free'})))):[],ctx=>{
      const p=gates.preparePortal(ctx.actorId,ctx.attempt.key,ctx.attempt.gate,ctx.attempt.to);
      return p.gap?yes([], {gap:p.gap}):yes([], {portal:p});
    },(ctx,{payload})=>{
      if(payload.gap){gap(payload.gap);materialStop=true;return;}
      const p=gates.openPortal(payload.portal);observe(ctx,ctx.actorId,[{sense:'sight',subject:p.id,predicate:'portal-route',value:{from:p.from,to:p.to}}]);
    });
  ordinary('cross-white',ref('white-gates'),o=>rims(o.actorId).filter(g=>g.zones&&!gates.fieldActive(g.id)&&moveBudget(o.actorId)>=10)
    .map(g=>({gate:g.id,channel:'movement'})),ctx=>{
      const p=gates.whiteCrossing(ctx.actorId,ctx.attempt.gate);if(p.blocked)return absent(p.blocked);
      return yes([moveEffect([ctx.actorId],at(ctx.actorId),p.landing)],{feet:10});
    },(ctx,{payload})=>{turnLease.moved+=payload.feet;});
  ordinary('cross-black',ref('black-gates'),o=>gates.portals().filter(p=>p.active).flatMap(p=>[p.from,p.to].filter(g=>gates.gate(g).rims.includes(at(o.actorId)))
    .filter(g=>!gates.crossing(o.actorId,p.id,g).blocked).map(g=>({portal:p.id,gate:g,channel:'movement'}))).filter(()=>moveBudget(o.actorId)>=5),ctx=>{
      const p=gates.crossing(ctx.actorId,ctx.attempt.portal,ctx.attempt.gate);if(p.blocked)return absent(p.blocked);
      if(p.to==='g101')return yes([],{gap:'Area101 guards, ooze walls and arrival consequences have no current scene binding'});
      return yes([moveEffect([ctx.actorId],at(ctx.actorId),p.landing,'teleport')],{feet:5,route:p});
    },(ctx,{payload})=>{if(payload.gap){gap(payload.gap,'*',ref('area101'));materialStop=true;return;}turnLease.moved+=payload.feet;
      if(payload.route.applyOnArrival)queue.push({event:'arrival-key',actor:ctx.actorId,key:payload.route.applyOnArrival,gate:payload.route.to});
      if(['g33','g31'].includes(payload.route.from)&&['g33','g31'].includes(payload.route.to))queue.push({event:'route-witness',actor:ctx.actorId,route:payload.route});
    });
  ordinary('return-gatehouse',ref('gatehouse'),o=>rims(o.actorId).filter(g=>g.kind==='black'||g.zone).flatMap(g=>gates.owned(o.actorId)
    .map(key=>({key,gate:g.id,channel:'free'}))),ctx=>yes([moveEffect([ctx.actorId],at(ctx.actorId),'gatehouse','teleport')]),
    ctx=>gates.returnGatehouse(ctx.actorId,ctx.attempt.key,ctx.attempt.gate));
  ordinary('walk',REF,o=>current(o.actorId)?edges.filter(e=>e.from===at(o.actorId)&&places[e.from].zone===places[e.to].zone&&
    !e.from.endsWith('-field')&&!e.to.endsWith('-field')&&e.to!=='white-field'&&!e.from.startsWith('white-field')&&
    stepCost(o.actorId,e.feet)<=moveBudget(o.actorId)&&(e.to!=='exterior'||exitOpen))
    .map(e=>({to:e.to,channel:'movement'})):[],ctx=>{
      const e=edges.find(e=>e.from===at(ctx.actorId)&&e.to===ctx.attempt.to);return yes([moveEffect([ctx.actorId],e.from,e.to)],{feet:stepCost(ctx.actorId,e.feet)});
    },(_ctx,{payload})=>{turnLease.moved+=payload.feet;});
  ordinary('dash',ref('Dash'),o=>current(o.actorId)&&channel(o.actorId,'main')?[{}]:[],()=>yes(),ctx=>{turnLease.movement+=body(ctx.actorId).p?.speed??npc.get(ctx.actorId).speed;});
  ordinary('stand',ref('Prone'),o=>prone.has(o.actorId)&&moveBudget(o.actorId)>=15?[{channel:'movement'}]:[],()=>yes(),ctx=>{prone.delete(ctx.actorId);turnLease.moved+=15;});
  ordinary('study-gate',ref('gate-features'),o=>channel(o.actorId,'main')?rims(o.actorId).map(g=>({gate:g.id})):[],ctx=>{
      const q=arcana(ctx,{operation:'study',gate:ctx.attempt.gate,dc:10});pending.set(ctx.actionId,q);
      return yes([],null,[{sourceRef:ref('gate-features'),roll:q.roll,dc:10,passed:q.roll.total>=10}]);
    },ctx=>{const q=pending.get(ctx.actionId);pending.delete(ctx.actionId);proofs.delete(q.proof);
      if(q.roll.total>=10&&gates.gate(ctx.attempt.gate).kind==='black')observe(ctx,ctx.actorId,[{sense:'touch',subject:'black-gates',predicate:'black-gate-nature',value:true}]);});
  ordinary('copy-key',ref('keys'),o=>channel(o.actorId,'main')&&(o.actorId!=='phaia'||bargainDone)?gates.keys().filter(k=>heldBy(k.id,o.actorId))
    .flatMap(source=>gates.keys().filter(target=>position(target.id).holder!=='phaia'||bargainDone).flatMap(target=>(knownKeyZones(o.actorId).get(source.id)??[])
      .filter(zone=>gates.canCopy(o.actorId,source.id,target.id,zone))
      .map(zone=>({source:source.id,target:target.id,zone})))):[],ctx=>{
      const d=ctx.attempt,other=gates.copyEligibility(ctx.actorId,d.source,d.target,d.zone);
      const q=arcana(ctx,{operation:'copy',source:d.source,target:d.target,zone:d.zone,dc:15}),hits=q.roll.total<15?
        [ctx.actorId,other].map(id=>({id,amount:dice.die(4),type:'force',sourceRef:ref('keys')})):[];
      const destroyed=q.roll.total<=10?[d.source]:[];pending.set(ctx.actionId,{q,hits,destroyed});
      return yes(stageHits(hits,destroyed),null,[{sourceRef:ref('keys'),roll:q.roll,dc:15,holders:[ctx.actorId,other],hits,destroyed}]);
    },ctx=>{
      const p=pending.get(ctx.actionId);pending.delete(ctx.actionId);const d=ctx.attempt;
      const r=gates.copyAttunement(ctx.actorId,d.source,d.target,d.zone,p.q.proof);applyHits(p.hits);
      for(const id of p.destroyed)for(const h of held.values())h.delete(id);inventoryRevision++;
      for(const id of [d.source,d.target])if(gates.keyLive(id))touchKnowledge(ctx,position(id).holder,id);
      notes('copy',r);
    });
  ordinary('disrupt',ref('black-gates'),o=>channel(o.actorId,'main')?black.filter(g=>gates.canDisrupt(o.actorId,g.id)&&!gates.disrupted().includes(g.id)).map(g=>({gate:g.id})):[],ctx=>{
      need(gates.canDisrupt(ctx.actorId,ctx.attempt.gate),'disruption prerequisites changed');
      const q=arcana(ctx,{operation:'disrupt',gate:ctx.attempt.gate,dc:15},gates.advantage(ctx.attempt.gate));
      const hits=q.roll.total<15?[{id:ctx.actorId,amount:dice.sum(2,6),type:'force',sourceRef:ref('black-gates')}]:[];
      pending.set(ctx.actionId,{q,hits});return yes([...stageHits(hits),...(q.roll.total>=15&&['g33','g31'].includes(ctx.attempt.gate)?
        [obs(ctx.attempt.gate==='g33'?'node1':'node2','power','disabled')]:[])],null,[{sourceRef:ref('black-gates'),roll:q.roll,dc:15,hits}]);
    },ctx=>{const p=pending.get(ctx.actionId);pending.delete(ctx.actionId);const r=gates.disrupt(ctx.actorId,ctx.attempt.gate,p.q.proof);applyHits(p.hits);
      if(r.passed)observe(ctx,ctx.actorId,[{sense:'touch',subject:ctx.attempt.gate,predicate:'disrupted',value:true}]);});
  ordinary('enter-active-field',ref('gate-features'),o=>current(o.actorId)&&moveBudget(o.actorId)>=5?rims(o.actorId).filter(g=>gates.fieldActive(g.id)&&
    !gates.keys().some(k=>heldBy(k.id,o.actorId)&&(g.zone||g.zones.some(z=>k.zones.includes(z))))).map(g=>({gate:g.id,channel:'movement'})):[],ctx=>{
      const g=gates.gate(ctx.attempt.gate),entry=gates.intrusion(ctx.actorId,g.id),back=g.kind==='white'?
        at(ctx.actorId)==='white35-rim'?'white35-back':'white32-back':g.id+'-back';
      const hits=entry.first?[{id:ctx.actorId,amount:dice.sum(...entry.damageDice),type:'force',sourceRef:entry.sourceRef}]:[];
      pending.set(ctx.actionId,{hits});return yes([moveEffect([ctx.actorId],at(ctx.actorId),g.field),moveEffect([ctx.actorId],g.field,back),...stageHits(hits,[],{[ctx.actorId]:back})],
        null,[{sourceRef:entry.sourceRef,...entry,hits}]);
    },ctx=>{turnLease.moved+=5;applyHits(pending.get(ctx.actionId).hits);pending.delete(ctx.actionId);});
  // Conversations occupy an actual, authored six-second exchange. Merely
  // inspecting an opportunity never grants lore, a map or an attunement.
  for(const method of ['interview','report'])adapters.push(mutation(method,ref(method==='interview'?'lore':'contact-stones'),{
    propose(o){if(!canAct(o.actorId)||!pcIds.includes(o.actorId)&&!scouts.includes(o.actorId))return [];
      if(method==='interview')return ['syranna','phaia','kelson'].filter(target=>target==='syranna'?at(o.actorId)==='gatehouse':
        local(o.actorId,target)&&!speakerBusy.has(target)).map(target=>({target,question:target==='syranna'?'Explain the entry and glyph keys.':'What can you actually tell me about the Doomvault?'}));
      const facts=o.facts.filter(f=>['reportedClaim','black-gate-nature','usable-route','glyph-zones','portal-route'].includes(f.predicate));
      const methodFacts=[...new Map(facts.filter(f=>['need-disruption','black-gate-nature'].includes(content(f).predicate))
        .map(f=>{const c=content(f);return [JSON.stringify([c.subject,c.predicate,c.value]),f];})).values()];
      const groups=[facts,methodFacts,facts.filter(f=>f.predicate==='usable-route')]
        .map(fs=>fs.map(f=>f.id)).filter(fs=>fs.length);
      const distinct=[...new Map(groups.map(fs=>[JSON.stringify(fs),fs])).values()];
      return [...pcIds,...scouts].filter(to=>to!==o.actorId&&local(o.actorId,to)&&able(to)).flatMap(to=>distinct.map(factIds=>({to,factIds})));
    },precheck(o,d){need(this.propose(o).some(x=>equal(x,clean(d))),'no current conversation');
      return {channel:'exclusive',duration:6,payment:null,onInterrupt:true};},
    begin:()=>yes(),resolve:()=>yes(),interrupt:()=>yes(),
    apply(ctx){need(!permit,'nested source conversation');permit=ctx;
      try{
        if(ctx.phase==='begin'){
          const {target,question,to,factIds}=ctx.attempt;
          const r=info.prepare({actor:ctx.actorId,opportunity:method,args:method==='interview'?{target,question}:{to,factIds}});
          need(r.status==='pending','unbound information reservation: '+JSON.stringify(r));speechPending.set(ctx.actionId,r.handle);
          if(method==='interview'&&ctx.attempt.target!=='syranna')speakerBusy.set(ctx.attempt.target,ctx.actionId);
        }else{
          const h=speechPending.get(ctx.actionId);need(h,'missing speech interval');speechPending.delete(ctx.actionId);
          if(method==='interview')speakerBusy.delete(ctx.attempt.target);
          if(ctx.phase==='resolve')need(info.charge(h,{actionId:ctx.actionId}),'unpaid speech interval');
          const event=info.finish(h,{status:ctx.phase==='resolve'?'completed':'interrupted'});
          need(['resolved','no-answer','failed','interrupted'].includes(event.status),'unbound source speech: '+JSON.stringify(event));
          const received=method==='report'&&event.status==='resolved'?info.receive(event):null;
          if(method==='report'&&event.status==='resolved')need(received?.status==='received','unreceived causal speech boundary');
          communication.push({at:clock(),actionId:ctx.actionId,method,actor:ctx.actorId,event,received});
          if(method==='interview'&&event.status==='resolved'){
            if(ctx.attempt.target==='syranna'){
              queue.push({event:'entry-permission',actor:ctx.actorId,group:pcIds.includes(ctx.actorId)?pcIds:scouts});
              if(!introDone)queue.push({event:'intro-gift',actor:ctx.actorId});
            }else{
              for(const id of loreReplies.get(ctx.actionId)??[])loreRevealed.add(id);
              loreReplies.delete(ctx.actionId);if(ctx.attempt.target==='phaia')bargainDone=true;
            }
          }
          if(received?.status==='received'&&scouts.includes(ctx.attempt.to)&&received.facts.some(f=>f.predicate==='usable-route'))
            routeReceipts.set(ctx.attempt.to,{at:clock(),actionId:ctx.actionId,sourceEvent:event.id,facts:received.facts});
        }
      }finally{permit=null;}
    }
  }));
  adapters.push(mutation('contact-stone',ref('contact-stones'),{
    propose:o=>canAct(o.actorId)&&['stone32','stone35'].includes(at(o.actorId))&&gates.owned(o.actorId).length?
      [{keys:gates.owned(o.actorId)}]:[],
    precheck(o,d){need(this.propose(o).some(x=>equal(x,clean(d))),'no actual stone contact/key');
      return {channel:'exclusive',duration:6,payment:null,onInterrupt:false};},
    resolve(ctx){const received=syrannaAvailable&&['stone32','stone35'].includes(at(ctx.actorId))&&
        ctx.attempt.keys.every(id=>gates.onPerson(id,ctx.actorId));
      return yes([], {received,zone:zone(ctx.actorId)},[{sourceRef:ref('contact-stones'),receiver:'syranna',received}]);},
    apply(ctx,{payload}){
      const row={id:ctx.actionId,actor:ctx.actorId,receiver:'syranna',at:clock(),zone:payload.zone,keys:ctx.attempt.keys,received:payload.received};
      communication.push({method:'contact-stone',...row});if(!payload.received)return;
      const receipt=Object.freeze({});contactReceipts.set(receipt,row);gates.contactGrant(receipt);
      // The owner actually touches each pendant to read the received names.
      for(const id of ctx.attempt.keys)touchKnowledge(ctx,ctx.actorId,id);
    }
  }));
  for(const spell of ['Healing Word','Dispel Magic'])adapters.push(mutation('cast-'+spell.toLowerCase().replaceAll(' ','-'),ref(spell),{
    propose(o){const m=member(o.actorId);if(!m||!canAct(o.actorId)||!current(o.actorId))return [];
      // A legal healing target is not filtered by private exact missing HP.
      // A full-health target may still receive a paid, wasted casting.
      const targets=spell==='Healing Word'?allActors.filter(id=>local(id,o.actorId)&&!body(id).dead):
        black.filter(g=>area(o.actorId)===g.area).map(g=>g.id);
      return m.sourceInventory.filter(g=>g.resource===spell).flatMap(g=>m.io.enumerate({actorId:m.id,claim:{spell,grantId:g.grantId}},m.io.snapshot())
        .filter(q=>q.cost.duration===6&&['main','bonus'].includes(q.cost.channel)&&channel(m.id,q.cost.channel)&&['slot','intervention'].includes(q.cost.route))
        .flatMap(q=>targets.map(target=>({spell,grantId:g.grantId,route:q.cost.route,rank:q.cost.rank,target}))));
    },precheck(o,d){need(this.propose(o).some(x=>equal(x,clean(d))),'no actual prepared/paid/targeted Doomvault spell');
      const {spell,grantId,route,rank}=d,claim={spell,grantId,route,rank},m=member(o.actorId);
      const q=m.io.enumerate({actorId:m.id,claim},m.io.snapshot()).find(q=>q.cost.rank===rank);
      need(q&&q.cost.duration===6,'unsupported casting time');
      return {channel:q.cost.channel,duration:0,occupancy:0,payment:{timing:'start',claim}};
    },resolve(ctx){need(ctx.paid,'unpaid Doomvault spell');
      if(spell==='Healing Word'){
        const amount=dice.sum(2*ctx.attempt.rank,4)+member(ctx.actorId).actor.p.prime;
        return yes([], {amount},[{sourceRef:ref(spell),amount,target:ctx.attempt.target,actualRoomLane:'clear, visible, within60ft'}]);
      }
      return yes([],null,[{sourceRef:ref(spell),target:ctx.attempt.target,actualRoomLane:'clear, within120ft',effect:'gate-specific disruption advantage only'}]);
    },apply(ctx,{payload}){
      if(spell==='Healing Word'){
        const id=ctx.attempt.target,a=body(id),before=health(id),healed=healAmount(a,payload.amount);
        if(npc.has(id))a.rev++;if(a.hp>0){lifeRecovery.delete(id);deathDue.delete(id);}
        notes('healing',{actor:ctx.actorId,target:id,before,after:health(id),healed,prone:prone.has(id),droppedObjectsRestored:false});
      }else{
        const proof=Object.freeze({actor:ctx.actorId,actionId:ctx.actionId});dispelReceipts.set(proof,{gate:ctx.attempt.target,at:clock()});gates.dispel(ctx.attempt.target,proof);
      }
    }
  }));
  ordinary('entry-circle',ref('entries'),o=>at(o.actorId)==='gatehouse'&&entryGrants.has(o.actorId)&&current(o.actorId)?[{channel:'free'}]:[],
    ctx=>approach==='controlled-fixture'?yes([moveEffect([ctx.actorId],'gatehouse','g33-rim','teleport')]):
      yes([], {gap:'Area33 attack-on-sight Thayan Warrior, five gnolls and five orcs have no executed combat binding'}),
    (ctx,{payload})=>{if(payload?.gap){gap(payload.gap,'*',ref('area33'));materialStop=true;return;}
      receivedEntries.set(ctx.actorId,{at:clock(),entry:'33',sourceRef:ref('entries')});});
  ordinary('physical-exit',ref('gatehouse'),o=>current(o.actorId)&&exitOpen&&['gatehouse','exterior'].includes(at(o.actorId))&&moveBudget(o.actorId)>=20?
    [{to:at(o.actorId)==='gatehouse'?'exterior':'gatehouse',channel:'movement'}]:[],ctx=>
      yes([moveEffect([ctx.actorId],at(ctx.actorId),ctx.attempt.to)],{feet:20}),(_ctx,{payload})=>{turnLease.moved+=payload.feet;});
  adapters.push(mutation('short-rest',ref('Short Rest'),{
    propose:o=>pcIds.includes(o.actorId)&&able(o.actorId)&&!materialStop&&!turnLease&&!resting(o.actorId)&&['gatehouse','area33'].includes(at(o.actorId))&&
      clock()+3600<horizon?[{}]:[],
    precheck(o,d){need(this.propose(o).some(x=>equal(x,clean(d))),'no real rest interval');
      return {channel:'exclusive',duration:3600,payment:null,rest:'short',onInterrupt:true};},
    begin:()=>yes(),resolve:()=>({ok:true}),interrupt:()=>yes(),
    apply(ctx){if(ctx.phase==='begin'){restCall('begin',[ctx.actorId,'short']);restPeriods.set(ctx.actorId,{start:clock(),end:clock()+3600});
        const key=clock()+':'+(clock()+3600);if(!chargedRestGroups.has(key)){chargedRestGroups.add(key);projectAlert++;}}
      else{restCall('abandon',[ctx.actorId]);restPeriods.delete(ctx.actorId);}}
  }));
  const world=mutation('doomvault-world',REF,{
    world(ctx){const d=ctx.attempt;
      if(d.event==='initial-state')return yes([obs('node1','power','active'),obs('node2','power','active'),obs('passage','access','unavailable'),obs('follow-up','received','none')],d);
      if(d.event==='intro-gift')return yes(introDone?[]:[moveEffect(['rebel-key','player-map'],'supply','gatehouse','teleport')],{...d});
      if(d.event==='reconcile')return yes([obs('passage','access',d.reusable?'reusable':'unavailable'),
        obs('doomvault','alert',`book:${bookAlert}/project:${projectAlert}`),obs('emergency-exit','access',exitOpen?'open':'closed'),
        ...(d.received?[obs('follow-up','received','usable-route')]:[])],d);
      if(d.event==='life')return yes([],d);
      return yes([],d);
    },apply(ctx,{payload:d}){
      if(d.event==='intro-gift'){introDone=true;notes('intro-gift',{actor:d.actor,entry:'33',items:['rebel-key','player-map']});return;}
      if(d.event==='entry-permission'){
        for(const id of d.group)if(at(id)==='gatehouse'&&able(id)&&!resting(id)){
          entryGrants.add(id);observe(ctx,id,[{sense:'hearing',subject:'syranna',predicate:'entry-permission',value:'33'},
            {sense:'hearing',subject:'black-gates',predicate:'black-gate-nature',value:true}]);
        }return;
      }
      if(d.event==='reconcile'){gates.sync();return;}
      if(d.event==='arrival-key'){gates.applyKey(d.actor,d.key,d.gate);touchKnowledge(ctx,d.actor,d.key);return;}
      if(d.event==='touch-held'){need(heldBy(d.key,d.actor),'no completed real key retrieval');touchKnowledge(ctx,d.actor,d.key);return;}
      if(d.event==='key-received'){
        need(heldBy(d.key,d.actor)&&gates.keyLive(d.key),'no completed real key handoff');touchKnowledge(ctx,d.actor,d.key);
        keyReceipts.set(d.actor+'|'+d.key,{at:clock(),actor:d.actor,key:d.key,from:d.from,actionId:d.sourceActionId});return;
      }
      if(d.event==='sight'){
        if(!able(d.actor)||resting(d.actor))return;
        const observations=identityFacts(d.actor);
        if(at(d.actor)==='gatehouse')observations.push({sense:'sight',subject:'syranna',predicate:'identity',value:true});
        for(const g of rims(d.actor))observations.push({sense:'sight',subject:g.id,predicate:'gate-location',value:{area:area(d.actor),zone:zone(d.actor)}});
        observe(ctx,d.actor,observations);return;
      }
      if(d.event==='route-witness'){
        observe(ctx,d.actor,[{sense:'sight',subject:'passage',predicate:'usable-route',value:{entry:'33',endpoints:['g33','g31'],zones:[A,B],
          condition:'A recipient must actually possess the required key, enter33 with Syranna permission and open a new connection',traversal:d.route}}]);return;
      }
      if(d.event==='life'){
        const a=body(d.actor);if(!a||a.dead||a.hp>0||lifeRecovery.get(d.actor)!==d.due)return;
        // The source's normal stable recovery is a genuine elapsed 1d4h,
        // private to the referee; it is never a controller wait/replan input.
        if(a.stable){a.hp=1;a.stable=false;a.failures=a.successes=0;if(npc.has(d.actor))a.rev++;lifeRecovery.delete(d.actor);
          notes('stable-recovery',{actor:d.actor,amount:1,sourceRef:ref('life')});}
      }
    }
  });adapters.push(world);
  // Transfers are only installed after the caller has separately certified a
  // gate/circle operation. These edges do not appear as ordinary walking.
  const transportEdges=[['supply','gatehouse'],['gatehouse','g33-rim'],...black.map(g=>[g.rims[0],'gatehouse']),
    ...black.flatMap(a=>black.filter(b=>b.id!==a.id).map(b=>[a.rims[0],b.rims[0]]))].map(([from,to])=>({id:from+'>'+to,from,to,sourceRef:REF}));
  session=new AdventureSession({sourceSnapshot:party.sourceSnapshot,
    actors:[...party.actors.map(m=>({id:m.id,identity:m.identity,zone:'gatehouse',io:m.io})),...npcRows],entities:initialItems,
    zones:Object.keys(places).map(id=>({id,sourceRef:REF})),edges:[...edges,...transportEdges],turnAuthority:turns,
    deadline:{at:horizon,sourceRef:REF},verification:{sourceRef:REF,times:{'observation-end':horizon}},adapters,
    geometry:{sense:({actorId})=>({at:at(actorId),area:area(actorId),zone:zone(actorId),
      people:allActors.filter(id=>id!==actorId&&local(id,actorId)).map(id=>({id,conscious:able(id),prone:prone.has(id)})),
      exits:edges.filter(e=>e.from===at(actorId)&&!e.to.includes('field')).map(e=>({to:e.to,feet:e.feet})),
      held:[...held.get(actorId)],prone:prone.has(actorId),
      gates:rims(actorId).map(g=>({id:g.id,kind:g.zone?'black':'white',fieldActive:gates.fieldActive(g.id),
        portals:gates.portals().filter(p=>p.active&&[p.from,p.to].includes(g.id))})),
      remainingMovement:moveBudget(actorId)})},knowledgeView:id=>actualFacts(id),
    finishRest(req){need(req.expectedVersion===member(req.actorId).io.snapshot().version,'stale Doomvault rest');
      const r=restCall('apply',[restCall('finish',[req.actorId]).recovery]);need(r.status==='applied','no actual native rest recovery');
      restReceipts.push(r.event);const interval=restPeriods.get(req.actorId);need(interval?.end===clock(),'no matching physical rest period');
      restPeriods.delete(req.actorId);return {ok:true,recovery:r.event.recoveryEvidence,completionEvent:r.event};}
  });
  for(const method of ['begin','resume','finish','apply','abandon','interrupt']){
    const original=party.rests[method].bind(party.rests);Object.defineProperty(party.rests,method,{value:(...args)=>{
      need(restPermit===method,'unbound Doomvault rest context');return original(...args);}});
  }
  function emit(d){session.schedule({at:clock(),adapterId:world.id,sourceRef:world.sourceRef,...d});session.advanceTo(clock());}
  function accrue(to){const dt=to-accrued;need(dt>=0,'Doomvault clock reversal');if(!dt)return;
    const inside=[...pcIds,...scouts].some(id=>/^\d+$/.test(area(id)));
    if(inside){insideSeconds+=dt;outsideSeconds=0;while(insideSeconds>=14400){insideSeconds-=14400;bookAlert++;}}
    else{outsideSeconds+=dt;while(outsideSeconds>=86400){outsideSeconds-=86400;bookAlert=Math.max(0,bookAlert-1);}}
    accrued=to;
  }
  function reconcile(){
    while(queue.length)emit(queue.shift());
    const next=scouts.some(id=>able(id)&&entryGrants.has(id)&&gates.owned(id).some(k=>[A,B].every(z=>gates.attunements(k).includes(z))&&
      (routeReceipts.has(id)||keyReceipts.has(id+'|'+k)&&knows(id,'black-gate-nature')&&[A,B].every(z=>(knownKeyZones(id).get(k)??[]).includes(z)))));
    if(projectAlert>=2)gap('Project guard merger requires actual source guard movement/actions; not executed in this local mechanism fixture');
    if(projectAlert>=3)exitOpen=false;
    const stamp=JSON.stringify([next,bookAlert,projectAlert,exitOpen]);
    const stale=gates.applications().some(a=>!a.active)||gates.portals().some(p=>!p.active&&!p.closed);
    if(clock()<horizon&&(lastReconcile!==stamp||stale)){
      // This is the actual final permission/custody/receipt boundary of the
      // usable package, not a replay of an old speech as a new conversation.
      const received=next&&!reusable;reusable=next;lastReconcile=stamp;
      emit({event:'reconcile',reusable,received,receiptEvents:[...routeReceipts.values()].map(r=>r.sourceEvent),keyReceiptActions:[...keyReceipts.values()].map(r=>r.actionId)});
    }
    for(const id of allActors){const a=body(id);
      if(a.hp===0&&!a.dead){
        if(a.stable&&!lifeRecovery.has(id)){
          const due=clock()+dice.die(4)*3600;lifeRecovery.set(id,due);
          if(due<horizon)session.schedule({at:due,adapterId:world.id,sourceRef:ref('life'),event:'life',actor:id,due});
        }else if(!a.stable){gap('Unstable zero-HP own-turn death saves after gate damage are not connected in this slice','*',ref('life'));materialStop=true;}
      }
    }
  }
  function advance(to){need(Number.isSafeInteger(to)&&to>=clock()&&to<=horizon,'invalid Doomvault advance');
    while(clock()<to){const event=session.nextEventAt(),t=Math.min(to,event??to);accrue(t);session.advanceTo(t);reconcile();}
    session.advanceTo(to);if(to<horizon)reconcile();return {at:clock()};
  }
  function sight(id){if(clock()>=horizon||!able(id)||resting(id))return;
    const stamp=JSON.stringify([at(id),identityFacts(id),rims(id).map(g=>g.id)]);
    if(lastSight.get(id)===stamp)return;lastSight.set(id,stamp);emit({event:'sight',actor:id});}
  function publicView(id){const {observation,attempts}=session.view(id);return {...observation,attempts};}
  function execute(id,declaration){
    const v=session.view(id),d=typeof declaration==='string'?v.attempts.find(x=>x.adapterId===declaration):declaration;
    need(d&&v.attempts.some(x=>equal(x,d)),'declaration was not offered to this actor');const [q]=session.quotes(id,d);need(q,'no current source payment/window');
    const actionId=session.start(q);advance(q.at+q.duration);
    for(const observer of allActors)sight(observer);reconcile();return actionId;
  }
  function ownTurn(id,policy){need(allActors.includes(id)&&!turnLease&&clock()<horizon,'invalid Doomvault actor turn');
    advance(Math.max(clock(),turns.nextOwnTurnAt(id)));session.scheduleOwnTurn({actorId:id,at:clock(),sourceRef:binding.ownTurns.rules.yourTurn.sourceId});session.advanceTo(clock());
    if(!current(id))return {at:clock()};turnLease={actorId:id,at:clock(),movement:body(id).p?.speed??npc.get(id).speed,moved:0};
    sight(id);let steps=0;
    try{for(;;){const v=publicView(id),d=policy(v);if(!d)break;
      const before=JSON.stringify([clock(),turnLease.moved,turnLease.movement,objectUse.get(id),gates.revision(),inventoryRevision,v.facts.length,channel(id,'main'),channel(id,'bonus'),at(id),introDone,materialStop]);
      execute(id,d);steps++;
      const after=JSON.stringify([clock(),turnLease.moved,turnLease.movement,objectUse.get(id),gates.revision(),inventoryRevision,actualFacts(id).length,channel(id,'main'),channel(id,'bonus'),at(id),introDone,materialStop]);
      need(before!==after,'Doomvault policy made no actual progress');
      if(clock()>turnLease.at||materialStop)break;
      need(steps<256,'Doomvault diagnostic policy bound, not a character failure');
    }}finally{const end=turnLease.at+6;turnLease=null;if(clock()<Math.min(end,horizon))advance(Math.min(end,horizon));}
    return {at:clock()};
  }
  function rest(ids=pcIds){need(!turnLease&&ids.length&&ids.every(id=>pcIds.includes(id)),'invalid resting group');
    const qs=ids.map(id=>{const d=session.view(id).attempts.find(x=>x.adapterId==='short-rest');need(d,'no actual short-rest opportunity');return need(session.quotes(id,d)[0],'rest unavailable');});
    for(const q of qs)session.start(q);advance(Math.max(...qs.map(q=>q.at+q.duration)));return result();
  }
  function result(){
    const coverageGaps=[{part:'*',sourceRef:REF,reason:'Conditional local mechanism fixture: printed guards, room hazards, Phaia life-preservation leverage and chosen lore allocation are not whole-adventure execution'},...[...gaps].map(JSON.parse)];
    return {at:clock(),seed,level,sourceSnapshot:party.sourceSnapshot,positions:allActors.map(id=>({id,at:at(id),...health(id),prone:prone.has(id)})),
      keys:gates.keys().map(k=>({...k,position:position(k.id),heldBy:[...held].filter(([,s])=>s.has(k.id)).map(([id])=>id)})),
      nodes:gates.disrupted(),reusable,entryGrants:[...entryGrants],receivedEntries:[...receivedEntries],routeReceipts:[...routeReceipts],keyReceipts:[...keyReceipts.values()],
      alerts:{book:bookAlert,project:projectAlert,insideRemainder:insideSeconds,outsideRemainder:outsideSeconds,physicalExitOpen:exitOpen},
      localOutcome:evaluateObjectives(session,cardContracts['2E']),cardAssessment:evaluateObjectives(session,cardContracts['2E'],{missing:coverageGaps}),
      coverage:{complete:false,rankEligible:false,strategyComplete:false,gaps:coverageGaps,execution:session.assessment(),
        preparedEffectGaps:party.actors.map(m=>({actor:m.id,spells:m.access().ordinaryPrepared.filter(n=>!['Healing Word','Dispel Magic'].includes(n)),
          meaning:'Real current preparation candidates only; local effects are unbound, with casting route, components, time and targeting still required'})),
        candidates:['Same-zone Dimension Door uses the existing relocation authority but has no local targeting/effect adapter here; cross-zone barriers still apply',
          'Passwall, ethereal travel, incorporeal movement and Detect Magic: source boundary recorded, effect/target binding remains absent',
          'Other class/skill/spell benefits are not exhaustive; the illustrative ordinary Dash route is not a class maximum',
          'Kelson leaving with a genuinely supplied key is source-legal but his departure/escort is not connected here',
          'Guard fights/first-exposure detection, alternate NPC lore/library research, six-gate Vault endgame, unconfigured remote stone parties and group keyless gatehouse transport remain unbound']},
      sourceDecisions,history:copy(history),checks:copy(checks),damage:copy(damage),communication:copy(communication),restReceipts:copy(restReceipts),gateEvents:gates.events()};
  }
  session.advanceTo(0);emit({event:'initial-state'});queue.push({event:'touch-held',actor:'phaia',key:'phaia-key'});reconcile();for(const id of allActors)sight(id);
  const publicStatus=()=>({at:clock(),complete:false,rankEligible:false});
  const player=Object.freeze({view:publicView,turn:(id,policy)=>{ownTurn(id,policy);return publicStatus();},execute,
    rest:ids=>{rest(ids);return publicStatus();},result:publicStatus});
  return Object.freeze({player,party,session,turn:ownTurn,execute,rest,advance,result,binding,
    finish:()=>{advance(horizon);return result();},
    referee:Object.freeze({gates,info,body,position,held:id=>[...held.get(id)],checks:()=>copy(checks),
      barrier:(method,from,to)=>gates.barrier(method,from,to)})});
}
