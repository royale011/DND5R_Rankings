// The chapter-11 sequence runs on the original Party Actor/IO and Session.
import {readFileSync} from 'node:fs';
import {openParty} from './party_source.mjs';
import {Dice} from './native.mjs';
import {AdventureSession} from './session_core.mjs';
import {createCastingInventory} from './casting_inventory.mjs';
import {createInformationState,createInformationResolver} from './information.mjs';
import {digest} from './live_actor.mjs';
import {cardContract} from './card_contracts.mjs';
import {evaluateObjectives} from './objectives.mjs';
import {acOf,attack,createVecna,damageAgainst} from './dismantle_combat.mjs';

const read=name=>JSON.parse(readFileSync(new URL(name,import.meta.url)));
const {rules,projectCard}=read('./dismantle-rules.json'), {picks,parent}=read('./dismantle-origin.json');
const ref=k=>rules[k].ref.sourceId, row=k=>rules[k].row;
const ids=picks.map(p=>p.split(':')[0]);
const project=projectCard.path+'#'+projectCard.pointer;
const horizon=21600; // Project observation window, not a ritual timer or dawn.
const grasp='Vecnas-Grasp', cave='Cave-of-Shattered-Reflection', astral='Astral-Sea', sigil='Sigil';
const exile='harmless-demiplane';
const planes=[1,2,3], items=['rod','chime'];
const zones=[sigil,grasp,...planes.flatMap(i=>[`mouth${i}`,`demiplane${i}`]),cave,astral,'Oerth',exile];
const secretNames=['Sword of Kas',"Neverember's Crown",'Blue Feather of Habbakuk'];
const secretRefs=['kas','crown','feather'];
const spellKeys={'Hypnotic Pattern':'pattern','Magic Missile':'missile','Fire Bolt':'fire-bolt'};
const combatActions=['rod-attack','cast','chime','door','pass'];
const need=(ok,why)=>{if(!ok)throw new Error(why);};
const keys=(x,fields)=>need(Object.keys(x).every(k=>fields.includes(k)),'unknown declaration field');
const yes=()=>({ok:true}), mutate=()=>({ok:true,apply:true}), no=reason=>({ok:false,reason});
const observed=(subject,field,value)=>({kind:'observed',subject,field,value});
const plan=(duration,channel='main',claim=null,timing='success')=>({duration,channel,payment:claim===null?null:{claim,timing}});
const budget=(n,max)=>Number.isSafeInteger(n)&&n>=0&&n<=max;

export function openDismantle(options={}){
  keys(options,['seed','rodHolder','rodAttuned','rodCharges','chimeHolder','chimeUses','passages','npcPolicy','legendaryPolicy','tableMode']);
  const {seed=2,rodHolder='Paladin',rodAttuned=rodHolder,rodCharges=2,chimeHolder='Rogue',chimeUses=1,
    passages='conditional',npcPolicy='dagger',legendaryPolicy='spend',tableMode='blind'}=options;
  need(Number.isSafeInteger(seed)&&ids.includes(rodHolder)&&ids.includes(chimeHolder)&&
    (rodAttuned===rodHolder||rodAttuned===null)&&budget(rodCharges,row('rod').charges)&&budget(chimeUses,1)&&
    ['conditional','unresolved'].includes(passages)&&['dagger','rotten-fate'].includes(npcPolicy)&&
    ['spend','conserve'].includes(legendaryPolicy)&&['blind','open-hp'].includes(tableMode),'invalid entry fixture');
  const entry={seed,rodHolder,rodAttuned,rodCharges,chimeHolder,chimeUses,passages,npcPolicy,tableMode,legendaryPolicy,secretsKept:0,
    condition:'Ch. 10 location known; each PC has Vecna’s Link. Recovered assembled Rod and Chime already held; no acquisition or prior uses reconstructed.'};
  let rod=rodCharges, chime=chimeUses, attuned=rodAttuned;
  let session, party, vecna, encounter=null, stopped=null, won=false, shortRest=false, nextTurn=null, slot=0;
  const dice=new Dice(seed), clock=()=>session?.now??0;
  const pos=id=>session.position(id), zone=id=>pos(id).at;
  const holder=item=>pos(item).holder, held=(id,item)=>holder(item)===id;
  const hands=id=>items.filter(item=>held(id,item)).length;
  const pc=id=>party.actors.find(a=>a.id===id)?.actor;
  const able=id=>pc(id)?.hp>0&&!pc(id).dead&&!pc(id).incapacitated&&!pc(id).special?.incapacitated;
  const allAt=z=>ids.every(id=>zone(id)===z), fit=()=>ids.every(able);
  const outer=new Set([sigil,grasp,'mouth1','mouth2','mouth3']);
  const notes=[], adapters=[], active=new Map(), broken=new Set(), central=new Set();
  const local=new Map(ids.map(id=>[id,'entry']));
  const note=(kind,detail={})=>notes.push({kind,at:clock(),...structuredClone(detail)});
  const pnum=id=>/^demiplane[123]$/.test(zone(id))?Number(zone(id).at(-1)):0;
  const together=(z,at)=>allAt(z)&&ids.every(id=>local.get(id)===at);
  const see=id=>pc(id)?.hp>0&&!pc(id).dead&&zone(id)===cave&&central.has(id)&&zone('Vecna')===cave;
  const armor=id=>id==='Paladin'?row('plate').ac:(id==='Rogue'?row('leather').ac:10)+pc(id).p.stat[1];
  let group=null, contact=null, offered=false, crowd=false, feather=false, pattern=null;
  let dreadHP=150, astralRound=0;
  const inventory=createCastingInventory({clock,locate:id=>session?zone(id):sigil,
    actors:ids.map(id=>({id,hands:2,canSpeak:true,sourceRef:project})),
    items:ids.filter(id=>id!=='Rogue').map(id=>({id:`pouch:${id}`,holder:id,kind:'component-pouch',sourceRef:project})),
    withinReach:()=>false,accepts:()=>false});

  // Child-only extension installed before the original Party binds its IO.
  // Raw slot use is not casting; no fake spell or access grant is needed.
  function extendPayment({id,actor,io}){
    const direct=new Set(['eligible-slot','rod-charge','chime-use']);
    const snapshot=()=>{
      const inner=io.snapshot();
      const expedition=session?[rod,chime,attuned,holder('rod'),holder('chime')]:null;
      return {...inner,version:digest([inner.version,expedition])};
    };
    function enumerate(req,s){
      if(req.actorId!==id||s.version!==snapshot().version)return [];
      if(!direct.has(req.claim))return io.enumerate(req,io.snapshot());
      if(!able(id))return [];
      const a=req.attempt;
      if(req.claim==='chime-use')return req.adapterId==='chime'&&canChime(id)&&chime>0?
        [{path:'chime',cost:{item:'chime',uses:1,sourceRef:ref('chime')}}]:[];
      if(req.adapterId!=='dismantle'||a.payment!==req.claim||!canDismantle(id))return [];
      if(req.claim==='rod-charge')return held(id,'rod')&&attuned===id&&rod>0?
        [{path:'rod',cost:{item:'rod',charges:1,sourceRef:ref('rod')}}]:[];
      return Number.isSafeInteger(a.rank)&&a.rank>=7&&a.rank<=9&&actor.slots[a.rank-1]>0?
        [{path:`slot:${a.rank}`,cost:{rank:a.rank,units:1,sourceRef:ref('dismantling')}}]:[];
    }
    function commit(req,ticket){
      const s=snapshot();
      if(ticket.expectedVersion!==s.version||!enumerate(req,s).some(p=>p.path===ticket.path&&digest(p.cost)===digest(ticket.cost)))return false;
      if(!direct.has(req.claim))return io.commit(req,{...ticket,expectedVersion:io.snapshot().version});
      const before=req.claim==='chime-use'?chime:req.claim==='rod-charge'?rod:actor.slots[ticket.cost.rank-1];
      if(req.claim==='rod-charge')rod--;
      else if(req.claim==='chime-use')chime--;
      else {
        const prior=actor.slots.slice(), slotTurn=actor.slotTurn;
        if(!actor.pay(null,['slot',ticket.cost.rank]))return false;
        actor.slotTurn=slotTurn; // Preserve the cast-with-slot flag; 4e1 isn't a spell.
        need(actor.slots.every((v,i)=>v===prior[i]-Number(i===ticket.cost.rank-1)&&v>=0),'native slot debit mismatch');
      }
      note('expended',{id,claim:req.claim,cost:ticket.cost,before,remaining:before-1,actionId:ticket.actionId});
      return true;
    }
    return {snapshot,enumerate,commit};
  }
  party=openParty({clock,dice,extendPayment,createInformationState,
    bindInformation:state=>createInformationResolver({state,opportunities:[],adapters:{now:clock}}),
    members:ids.map((id,i)=>({id,pick:picks[i],lastLongRestFinished:null,inventory:inventory.forActor(id)}))});

  function readySecret(i){
    if(i===1)return offered;
    if(i===2)return !!pattern&&clock()<pattern.until&&pc(pattern.caster).con==='Hypnotic Pattern'&&able(pattern.caster);
    return i===3&&feather;
  }
  function canDismantle(id){
    const i=pnum(id);
    return i>0&&!broken.has(i)&&contact?.plane===i&&able(contact.id)&&zone(contact.id)===zone(id)&&
      local.get(id)==='secret'&&local.get(contact.id)==='secret'&&readySecret(i);
  }
  function canChime(id){
    return able(id)&&held(id,'chime')&&see(id)&&vecna.alive()&&vecna.inRange(id,row('banishment').range.distance.amount);
  }
  function move(from,to,roots,mode='teleport'){
    const load=[...roots,...items.filter(item=>roots.includes(holder(item)))];
    return {kind:'transfer',mode,edgeId:`${from}>${to}`,from,to,ids:roots,
      capacity:load.length,loads:load.map(id=>({id,units:1}))};
  }
  function add(id,source,handler){
    const {fields=[],observes=[],check,resolve=mutate,apply=()=>{},isGroup=false,beginWork,world}=handler;
    adapters.push({id,sourceRef:ref(source),edition:'dismantle-4e20-v2',testRefs:['tests/adventure_dismantle.mjs'],
      observes,propose:()=>[],apply,...(world&&{world}),...(check&&{
        precheck(o,a){
          keys(a,['adapterId',...fields]);
          const id=o.actorId;
          need(!stopped&&!won&&!group&&!active.has(id),'actor or expedition busy, or episode ended');
          need(able(id),'actor dead or incapacitated');
          if(isGroup)need(!active.size&&fit(),'whole-party travel or rest requires all members ready');
          if(encounter)need(inTurn(id)&&combatActions.includes(a.adapterId),'not your turn or unbound combat action');
          return check(id,a,o);
        },
        begin(ctx){active.set(ctx.actorId,ctx.actionId);if(isGroup)group=ctx.actionId;beginWork?.(ctx);return yes();},resolve
      })});
  }
  const route=(id,from,to,seconds,source,guard,landing='entry',mode='movement')=>add(id,source,{
    isGroup:true,check:()=>{need(allAt(from)&&guard(),'group route not available');return plan(seconds,'movement');},
    resolve:()=>({ok:true,apply:true,effects:[move(from,to,ids,mode)]}),
    apply:()=>{for(const id of ids)local.set(id,landing);note('party-route',{from,to,seconds,mode});}});
  add('entry','link',{observes:['dawn'],check:id=>{need(zone(id)===sigil,'Link entry is from Sigil');return plan(6);},
    resolve:({actorId:id})=>({ok:true,effects:[move(sigil,grasp,[id]),observed('cave-expedition','dawn','no-dawn-since-entry')]})});
  function recoverShort(id){
    const {recovery}=party.rests.finish(id);
    need(party.rests.apply(recovery).status==='applied','native rest not applied');
  }
  add('attune','attune-rest',{check:id=>{
    need(zone(id)===sigil&&held(id,'rod')&&attuned!==id,'hold the identified Rod at Sigil to spend a focused hour');
    return plan(3600,'exclusive');},
    beginWork:({actorId:id})=>party.rests.begin(id,'short'),
    apply:({actorId:id})=>{recoverShort(id);attuned=id;note('attuned',{id});}});
  add('give','utilize',{fields:['item','to'],check:(id,a)=>{
    need(items.includes(a.item)&&ids.includes(a.to)&&id!==a.to&&held(id,a.item)&&able(a.to)&&
      outer.has(zone(id))&&zone(id)===zone(a.to)&&!active.has(a.to),'handoff needs the actual item and a nearby ready recipient');return plan(6);
  },resolve:({actorId:id,attempt:{item,to}})=>held(id,item)&&able(to)&&!active.has(to)&&zone(id)===zone(to)?
    {ok:true,effects:[{kind:'custody',entityId:item,fromHolder:id,toHolder:to,at:zone(id)}]}:no('handoff no longer possible')});
  add('short-rest','short-rest',{isGroup:true,check:()=>{
    need(allAt(grasp)&&!shortRest,'only one outer-cave Short Rest is bound');return plan(3600,'exclusive');},
    beginWork:()=>{for(const id of ids)party.rests.begin(id,'short');},apply:()=>{
      for(const id of ids)recoverShort(id);
      shortRest=true;note('outer-short-rest',{rod,chime});
    }});
  for(const i of planes){
    const mouth=`mouth${i}`, plane=`demiplane${i}`;
    route(`approach-${i}`,grasp,mouth,12,'tunnels',()=>!broken.has(i));
    route(`return-${i}`,mouth,grasp,12,'hub',()=>true);
    route(`enter-${i}`,mouth,plane,12,'tunnels',()=>!broken.has(i),'entry','teleport');
  }
  add('walk-to-sun','sun',{isGroup:true,check:()=>{
    need(together('demiplane1','entry'),'all must travel toward the hanging sun');return plan(3600,'movement');},
    apply:()=>{for(const id of ids)local.set(id,'bailey');note('followed-sunset');}});
  add('kas-chamber','kas-room',{isGroup:true,check:()=>{
    need(together('demiplane1','bailey')&&passages==='conditional','unresolved passage past Cadaver Collectors');return plan(30,'movement');},
    apply:()=>{for(const id of ids)local.set(id,'secret');note('conditional-bailey-passage');}});
  add('tell-kas-keoland','kas',{check:id=>{need(pnum(id)===1&&local.get(id)==='secret'&&!offered,'not near imagined Kas');return plan(6);},
    apply:()=>{offered=true;note('kas-offered-sword',{reason:'the party tells Kas this ruined keep is his home in Keoland'});}});
  add('address-crowd','neverwinter',{check:id=>{need(pnum(id)===2&&!crowd,'not in the square or already distracted');return plan(6);},
    apply:({actorId:id})=>{
      const a=pc(id), face=dice.die(20), bonus=a.p.mod.Persuasion, floor=a.p.floor?.Persuasion??0;
      const total=Math.max(face,floor)+bonus;crowd=total>=15;
      note('crowd-persuasion',{id,face,bonus,floor,dc:15,total,distracted:crowd});
      if(!crowd)stopped='wights-undistracted';
    }});
  add('balcony','neverwinter',{isGroup:true,check:()=>{
    need(crowd&&together('demiplane2','entry'),'distract the wights first');return plan(6,'movement');},
    apply:()=>{for(const id of ids)local.set(id,'secret');note('climbed-ten-foot-balcony');}});
  add('watch-arekanz','dead-gods',{isGroup:true,check:()=>{
    need(together('demiplane3','entry')&&dreadHP>0,'need the observation position beyond Donjon Visit reach');
    return plan(6,'exclusive');},apply:()=>{
    astralRound++;
    for(let i=0;i<6&&dreadHP>0;i++){
      const roll=attack(dice,9,acOf(row('arekanz'))), raw=roll.hit?dice.sum(roll.critical?4:2,6)+5:0;
      const damage=damageAgainst(row('arekanz'),'piercing',raw,false);dreadHP=Math.max(0,dreadHP-damage);
      note('eye-monger-bite',{i,round:astralRound,...roll,raw,damage,hp:dreadHP});
    }
    if(dreadHP===0)note('donjon-ejected-detritus');
  }});
  add('sift-detritus','detritus',{isGroup:true,check:()=>{
    need(allAt('demiplane3')&&dreadHP===0&&!feather,'donjon debris has not been ejected');return plan(3618,'exclusive');},
    apply:({actorId:id})=>{feather=true;for(const k of ids)local.set(k,'secret');note('feather-found',{id});}});
  add('touch','glow',{check:id=>{
    const i=pnum(id);
    need(i&&readySecret(i)&&local.get(id)==='secret'&&hands(id)<2,'live, reachable secret and a free hand required');return plan(6);
  },resolve:({actorId:id})=>readySecret(pnum(id))&&hands(id)<2?mutate():no('contact no longer possible'),
    apply:({actorId:id})=>{const i=pnum(id);contact={id,plane:i};note('touched',{id,plane:i,object:secretNames[i-1],sourceRef:ref(secretRefs[i-1])});}});
  add('dismantle','dismantling',{fields:['payment','rank'],observes:['contact','structure'],check:(id,a)=>{
    need(canDismantle(id),'payer and actual toucher must be at the accessible secret');
    need(a.payment==='eligible-slot'||a.payment==='rod-charge'&&a.rank===undefined,'unknown dismantling payment');
    return plan(6,'main',a.payment);
  },resolve:({actorId:id})=>{
    if(!canDismantle(id))return no('secret contact/access lost before the expenditure');
    const i=pnum(id),from=zone(id), inside=ids.filter(k=>zone(k)===from);
    return {ok:true,apply:true,payload:i,effects:[observed(`secret${i}`,'contact',contact.id),
      observed(from,'structure','dismantled'),move(from,`mouth${i}`,inside)]};
  },apply:(_,d)=>{
    const i=d.payload;broken.add(i);contact=null;
    if(i===2&&pattern){pc(pattern.caster).con='';pattern=null;}
    for(const id of ids)local.set(id,'entry');note('unreality-ejected',{plane:i,tunnelMouth:`mouth${i}`});
  }});

  route('descend',grasp,cave,6*Math.ceil(500/(Math.min(...ids.map(id=>pc(id).p.speed))/2)),
    'pit',()=>broken.size===3&&passages==='conditional','r2');
  add('r2-ruby','ruby',{isGroup:true,check:()=>{
    need(together(cave,'r2')&&passages==='conditional','party not at the R2 ruby');return plan(6);},
    beginWork:ctx=>{nextTurn=ctx.now+6;},
    apply:()=>{for(const id of ids)local.set(id,'A2-ruby');note('r2-ruby-used',{ids});}});
  add('door','maze',{check:id=>{need(inTurn(id)&&local.get(id)==='A2-ruby'&&!central.has(id),'need the R3 A2 ruby, Link and own turn');
    return plan(1);},apply:({actorId:id})=>{central.add(id);local.set(id,'center');note('A2-ruby-used',{id});}});
  add('rod-attack','attack',{fields:['strikes'],check:(id,a)=>{
    need(inTurn(id)&&held(id,'rod')&&attuned===id&&vecna.ready(id),'need the Rod, attunement, turn and reach');
    need(a.strikes===1||a.strikes===2&&id==='Paladin','unavailable number of attacks');return plan(1);},
    apply:({actorId:id,attempt:{strikes}})=>vecna.rodStrike(id,strikes)});
  const allowedSpell=(id,name)=>encounter?see(id)&&vecna.alive()&&name!=='Hypnotic Pattern':
    name==='Hypnotic Pattern'&&pnum(id)===2&&local.get(id)==='secret'&&crowd&&!readySecret(2)&&!active.size&&contact===null;
  add('cast','magic',{fields:['name','rank','grant'],check:(id,a)=>{
    need(Object.hasOwn(spellKeys,a.name)&&allowedSpell(id,a.name)&&hands(id)<2,'no bound target or free casting hand');
    const level=row(spellKeys[a.name]).level;
    need(Number.isSafeInteger(a.rank)&&a.rank>=level&&a.rank<=9&&(level>0||a.rank===0),'invalid cast rank');
    return plan(encounter?1:6,'main',{spell:a.name,grantId:a.grant,route:a.rank?'slot':'cantrip',rank:a.rank},'start');
  },apply:({actorId:id,attempt:{name,rank}})=>{
    if(encounter){vecna.spell(id,name,rank);return;}
    pc(id).slotTurn=false; // The nonoverlapping 6-second balcony turn ended.
    const dk=row('death-knight'), faces=[dice.die(20),dice.die(20)], total=Math.max(...faces)+Number(dk.save.wis);
    const dc=8+pc(id).p.pb+pc(id).p.prime;
    note('neverember-pattern-save',{id,faces,total,dc});
    if(total<dc){pattern={caster:id,until:clock()+60};return;}
    pc(id).con='';
    // Printed MM Death Knight: Magic Resistance, no Legendary Resistance.
    // Local response after a successful save: Multiattack the adjacent caster.
    for(let i=0;i<3&&able(id);i++){
      const roll=attack(dice,11,armor(id)), n=roll.critical?2:1;
      const raw=roll.hit?dice.sum(n,8)+5+dice.sum(4*n,8):0;
      pc(id).hit(raw,dice);note('neverember-longsword',{id,...roll,raw});
    }
    if(!able(id))stopped='neverwinter-party-incapacitated';
  }});
  add('pass','initiative',{check:id=>{need(inTurn(id),'not in combat turn');return plan(1);},resolve:yes});
  add('chime','chime',{observes:['visibility','plane'],check:id=>{
    need(inTurn(id)&&canChime(id),'need actual holder, clear sight and a living target in range');
    return plan(1,'main','chime-use','completion');
  },beginWork:({actorId:id})=>{pc(id).con='';}, // Casting a Concentration spell ends earlier concentration.
  resolve:({actorId:id,paid})=>{
    need(paid,'item spell must be paid before resolving');
    // No components: the sound is the effect, not a perceptible casting.
    const result=vecna.resolveChime(id), effects=[observed('Vecna','visibility','clearly-seen-by-acting-holder')];
    if(result.outcome==='ritual-ended'){
      need(broken.size===3,'R3 reached without dismantling all three unrealities');
      effects.push(observed('Vecna','plane','banished'),move(cave,'Oerth',['Vecna']),move(cave,astral,ids));
    }else if(result.outcome==='temporary-exile'){
      effects.push(observed('Vecna','plane','temporary-exile'),move(cave,exile,['Vecna']));
    }
    return {ok:true,apply:true,payload:result,effects};
  },apply:({actorId:id},{payload:result})=>{
    vecna.applyChime(result);
    if(result.outcome==='ritual-ended'){
      won=true;note('ritual-ended-links-vanished',{banishedTo:'Oerth',party:astral});
    }else if(result.outcome==='temporary-exile'){
      pc(id).con='Banishment';stopped='banishment-return-unresolved';
      note('temporary-exile',{caster:id,maxUntil:clock()+60,sourceRef:ref('banishment')});
    }
  }});

  // Fixed Initiative scores, with one-second resolution slots in each six-
  // second round. NPC and turn-start effects run even when PCs don't declare.
  const initiative=id=>id==='Vecna'?Math.floor((row('vecna').dex-10)/2):pc(id).p.stat[1];
  const order=[...ids,'Vecna'].sort((a,b)=>initiative(b)-initiative(a));
  const inTurn=id=>encounter?.id===id&&encounter.at===clock();
  add('turn','initiative',{world:()=>mutate(),apply:ctx=>{
    const {slot}=ctx.attempt, index=slot%order.length, id=order[index];
    encounter={at:clock(),id,round:Math.floor(slot/order.length)};
    vecna.beginTurn(id,encounter.round);
    if(id==='Vecna')vecna.npcTurn();
  }});
  add('conditions','running',{observes:['contact','structure','visibility','plane','dawn'],world:()=>({ok:true,effects:[
    ...planes.flatMap(i=>[observed(`secret${i}`,'contact','none'),observed(`demiplane${i}`,'structure','intact')]),
    observed('Vecna','visibility','not-clearly-seen-by-acting-holder'),observed('Vecna','plane','present'),
    observed('cave-expedition','dawn','not-yet-entered')]} )});
  vecna=createVecna({row:row('vecna'),dice,npcPolicy,legendaryPolicy,pc,ids,note,see,armor,rodAttackBonus:Number(row('rod').bonusWeapon),
    hum:id=>zone(id)===cave&&['A2-ruby','center'].includes(local.get(id)),drops:id=>note('dropped-to-zero',{id})});
  const edges=[[grasp,cave],...planes.flatMap(i=>[[grasp,`mouth${i}`],[`mouth${i}`,grasp]])]
    .map(([from,to])=>({id:`${from}>${to}`,from,to,sourceRef:project}));
  session=new AdventureSession({actors:[...party.actors.map(({id,identity,io})=>({id,identity,io,zone:sigil})),
    {id:'Vecna',role:'npc',io:vecna.io,identity:{sourceRef:ref('vecna')},zone:cave}],
    entities:[{id:'rod',kind:'item',holder:rodHolder},{id:'chime',kind:'item',holder:chimeHolder}],
    adapters,zones:zones.map(id=>({id,sourceRef:project})),edges,sourceSnapshot:party.sourceSnapshot,verification:{sourceRef:project},
    deadline:{at:horizon,sourceRef:project},briefing:'Follow the three secret glows in any order; the crystals block the lower cave.',
    knowledgeView:id=>{const i=pnum(id);return i?[{subject:`secret${i}`,glow:true,
      ...(local.get(id)==='secret'?{object:secretNames[i-1]}:{})}]:[];},
    geometry:{sense:({actorId:id})=>({location:local.get(id),...(see(id)?{Vecna:vecna.observe(id,tableMode)}:{})})},
    worldEvents:[{at:0,adapterId:'conditions',sourceRef:ref('running')}]});
  inventory.bindSession(session);
  session.advanceTo(0);
  const snapshots=()=>Object.fromEntries(party.actors.map(({id,io})=>[id,io.snapshot().state]));
  const initial=snapshots();
  let cursor=0;
  function after(){
    const audit=session.audit();
    for(const e of audit.slice(cursor))if(['completion','failure','interruption'].includes(e.type)){
      if(active.get(e.actorId)===e.actionId)active.delete(e.actorId);
      if(group===e.actionId)group=null;
    }
    cursor=audit.length;
    if(encounter&&!won&&!stopped&&!vecna.alive())stopped='vecna-slain-without-chime';
    if(encounter&&!won&&!stopped&&!ids.some(able)&&ids.every(id=>pc(id).dead||pc(id).stable))stopped='no-acting-party';
    if(attuned&&pc(attuned).dead)attuned=null;
    need(session.assessment().executionFaults.length===0,'session execution fault');
  }
  function advance(to){
    need(Number.isSafeInteger(to)&&to>=clock()&&to<=horizon,'invalid observation time');
    while(nextTurn!==null&&nextTurn<=to&&nextTurn<horizon&&!won&&!stopped){
      const at=nextTurn;
      session.advanceTo(at);after();
      if(won||stopped)break;
      session.schedule({at,slot,adapterId:'turn',sourceRef:ref('initiative')});
      session.advanceTo(at);after();slot++;nextTurn=at+(slot%order.length===0?2:1);
    }
    session.advanceTo(to);after();return clock();
  }
  // Keep native versioned tickets (including shared-state digests) and event
  // snapshots on the authority. The controller gets the same receipt type for
  // a completed casting regardless of whether the target saved.
  const declarations=new Set(adapters.filter(a=>a.precheck).map(a=>a.id)), tickets=new WeakMap();
  const quote=(id,attempt)=>{
    need(ids.includes(id),'party member required');need(declarations.has(attempt.adapterId),'unbound action');
    return session.quotes(id,attempt).map(ticket=>{
      const q=Object.freeze({duration:ticket.duration,channel:ticket.channel,path:ticket.path,cost:ticket.cost});
      tickets.set(q,ticket);return q;
    });
  };
  const start=q=>{const id=session.start(tickets.get(q));after();return id;};
  function perform(q){
    const actionId=start(q);advance(clock()+q.duration);
    const event=session.audit().find(e=>e.actionId===actionId&&['completion','failure','interruption'].includes(e.type));
    return {type:event.type};
  }
  function act(id,attempt){
    const [q]=quote(id,attempt);need(q,'no eligible actual payment');return perform(q);
  }
  const view=id=>{
    need(ids.includes(id),'party member required');
    const o=session.view(id).observation, m=party.actors.find(a=>a.id===id);
    return {...o,zone:zone(id),knownSpells:m.access().grants.filter(g=>g.acquisition!=='eligible'&&
      ['prepared','direct'].includes(g.route)&&Object.hasOwn(spellKeys,g.resource)).map(g=>({name:g.resource,grant:g.id})),
      ...(held(id,'rod')&&{rod:{charges:rod,attuned:attuned===id}}),...(held(id,'chime')&&{chime})};
  };
  const uncovered=[
    ['bailey','Conditional K1 passage; no Cadaver Collector turns, pursuit or castle stealth.'],
    ['neverwinter','Bounded crowd/balcony attempt; no general wight combat or other Neverember tactics.'],
    ['detritus','Observation outside Donjon Visit range; no rescue, feeding, or route inside the Donjon.'],
    ['pit','Conditional secured climbing and R1/R2/maze passage; Death Knight and Mirror Shade turns unbound.'],
    ['secrets-kept','Zero prior campaign secrets; no other secret-count effects inferred.'],
    ['vecna','Two declared Vecna tactics; no full spell repertoire, open maze pursuit or later Undying timeline.'],
    ['banishment','Temporary exile stops at transport: no subsequent concentration, return square or resumed ritual bound.'],
    ['rod','No alternative artifact spells, Sigil Long Rest or reconstructed acquisition/charges.']
  ].map(([k,reason])=>({sourceRef:ref(k),reason}));
  function report(at=clock()){
    const missing=stopped?.endsWith('unresolved')?[{part:'banishment',sourceRef:stopped==='banishment-return-unresolved'?ref('banishment'):project,reason:stopped}]:[];
    return structuredClone({parent,entry,at,won,stopped,initial,contract:evaluateObjectives(session,cardContract('4E',20),{missing}),
      rankEligible:false,uncovered,partyGaps:[...party.gaps],rod:{charges:rod,attuned,holder:holder('rod')},
      chime:{uses:chime,holder:holder('chime')},positions:Object.fromEntries([...ids,'Vecna',...items].map(id=>[id,pos(id)])),
      party:snapshots(),vecna:vecna.read(),rest:party.rests.history(),notes});
  }
  function finish(reason='controller-ended-run'){
    need(!active.size,'finish at an action boundary');
    const at=clock();if(!won&&!stopped)stopped=reason;
    session.advanceTo(horizon);after();return report(at);
  }
  const player=Object.freeze({ids:Object.freeze([...ids]),now:clock,view,quote,start,advance,act,perform,
    turn:()=>encounter&&{...encounter},next:()=>won||stopped?null:nextTurn});
  return Object.freeze({...player,player,finish,report,audit:()=>session.audit(),
    ownsOriginalIO:()=>party.actors.every(({id,io})=>session.ownsActorIO(id,io))});
}
