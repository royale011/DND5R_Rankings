// One addressed, continuous 3E route. Only the personal Session view and
// declarations cross into decision code, never the operation registry.
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {basename} from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {isDeepStrictEqual as equal} from 'node:util';
import {openPartyBattle} from './party_battle.mjs';
import {REF,ENTRY,CUTOFF,stations,officiants,obs} from './ritual_turns.mjs';
import {cardContract} from './card_contracts.mjs';
import {evaluateObjectives} from './objectives.mjs';

const need=(x,m)=>{if(!x)throw Error(m);return x;};
const root=new URL('../',import.meta.url),edition=basename(fileURLToPath(root)),read=n=>readFileSync(new URL(n,root));
const hash=b=>createHash('sha256').update(b).digest('hex'),manifest=read('manifest.json');
need(hash(manifest)===edition,'changed 3E edition');
for(const [f,h] of Object.entries(JSON.parse(manifest)))need(hash(read(f))===h,'changed 3E file '+f);
const binding=JSON.parse(read('adventure/ritual-binding.json')),ref=k=>binding.refs[k].ref;
const contract=cardContract('3E'),testRefs=['tests/adventure_ritual.mjs'];
const ids=binding.picks.map((_,i)=>'member-'+(i+1));
const prisoners=Array.from({length:10},(_,i)=>`commoner-${i+1}`);
export const times=Object.freeze({assault:ENTRY,'temple-entry':ENTRY,cutoff:CUTOFF});
const limits=Object.freeze([
  'Bounded area 17 escort and black-chapel entry, not all hundreds of prisoners, earlier march, all dragons, allied fronts, alternate entries, a pre-assault short-rest schedule, or a complete battlefield map.',
  'Project approach distances, allied deployment and withdrawal time are authored conditions; the book specifies effective rounds, not a two-minute global ritual deadline. A recoverable rite at withdrawal is not permanent success.',
  'Single-target native PC combat: legacy damage/defenses, profile attacks, generic cantrips, saves, reactions and spell approximations remain named limits; no full geometry, modern equipment, split party, Tiamat phase, or optimized strategy census.',
  'Source enemy identity, AC/HP/save/init and selected actions only. Does not implement full NPC spells, Mage Armor defaults, Counterspell/Shield, Rath’s Illusory Self/items, Severin’s ignition/legendary actions/mask interactions, or all cult guard traits.',
  'Spire placement uses the 50-ft flight layer, active pre-cast Fly, damage concentration/fall and grounded chapel continuation. The rite itself specifies own actions, not a concentrating spell. No Fly recast, renewed air placement, or other relocation/isolation geometry.',
  'Only Command: Halt is bound as a native action-denial cause on this board. Generic stopped counters, hypothetical wall isolation and unverified conditions are not equivalent to incapacitation.',
  'Default chooseSpell damage selection uses certified visible target handles, actual owned spell candidates and declared neutral forecasts. Control, special alternatives and physical fallback remain separately bounded/truth-aware; predictions are not scores.',
  'Prisoner source batch uses the ten ambulatory Commoners at area 17 with a Harper guide. The second column’s arrival and allied diversion are bound; an unresolved contact is not simulated combat.'
]);

export function openRitual({seed=1,variant='assault',evacuation='near',...extra}={}){
  need(!Object.keys(extra).length&&['near','far'].includes(evacuation),'unbound 3E scene options');
  const path=[['briefing','pens',30],['pens','threshold',30],['threshold','temple',5],
    ['pens','exit-tunnel',30],['exit-tunnel','safe',evacuation==='near'?30:600],
    ['reserve','junction',30],['junction','pens',30],['allies-camp','junction',30],
    ...stations.filter(x=>x.height===50).map(x=>[x.zone,'floor-'+x.number,50])];
  const edges=path.map(([from,to,feet])=>({id:`${from}>${to}`,from,to,feet,sourceRef:REF}));
  const zones=[...new Set([...path.flatMap(p=>p.slice(0,2)),...stations.map(x=>x.zone)])].map(id=>({id,sourceRef:REF}));
  const piece=(id,zone)=>({id,zone,kind:'passenger'});
  const held=(id,holder,kind='item')=>({id,holder,kind});
  const force=['dragonfang',...Array.from({length:5},(_,i)=>`reserve-claw-${i+1}`),'drake-1','drake-2'];
  const entities=[piece('scout','briefing'),piece('allies','briefing'),piece('harper-guide','pens'),piece('cult-custody','pens'),
    piece('harper-detachment','allies-camp'),...force.map(id=>piece(id,'reserve')), ...prisoners.map(id=>held(id,'cult-custody','passenger')),
    held('intel','scout'),held('dragon-mask','severin')];
  let h,s,combatAt=null,dispatched=false,engaged=false,reinforcementsAt=null,released=false;
  const at=id=>s.position(id).at,holder=id=>s.position(id).holder,clock=()=>s.now;
  const due=new Map(),pending=[],adapters=[],events=[],gaps=[];
  const stamp={edition,sourceRef:REF,testRefs,observes:['received','engagement','custody','deployment']};
  const ok=(effects=[])=>({ok:true,effects}),apply=(effects=[],payload=null)=>({ok:true,apply:true,effects,payload});
  const no=reason=>({ok:false,reason});
  const event=(id,at,data={})=>({adapterId:id,at,sourceRef:REF,...data});
  const later=(id,t,data)=>{if(t<CUTOFF)pending.push(event(id,t,data));};
  const state=()=>h.npcRegistry.state();
  function movement(from,to,roots,ps){
    const edge=need(edges.find(e=>e.from===from&&e.to===to),'unbound 3E route edge');
    const loads=ps.filter(p=>roots.includes(p.id)||roots.includes(p.holder)).map(p=>({id:p.id,units:p.kind==='item'?0:1}));
    return {kind:'transfer',mode:'movement',from,to,edgeId:edge.id,ids:roots,capacity:loads.reduce((n,p)=>n+p.units,0),loads};
  }
  const custody=(entityId,fromHolder,toHolder,at)=>({kind:'custody',entityId,fromHolder,toHolder,at});
  function action(id,offer,resolve,{duration=()=>6,channel='main',onApply,sourceRef=REF}={}){
    adapters.push({...stamp,id,sourceRef,propose:offer,precheck(o,d){const {adapterId,...args}=d;
      need(offer(o).some(q=>equal(q,args)),'3E action not locally available');return {channel,duration:duration(o,args),payment:null};},
      begin:()=>({ok:true}),resolve,...(onApply&&{apply:onApply})});
  }
  function world(id,resolve,onApply,sourceRef=REF){adapters.push({...stamp,id,sourceRef,propose:()=>[],world:resolve,...(onApply&&{apply:onApply})});}
  const offer=x=>x?[{}]:[];
  world('initial',()=>ok([obs('allies','received','none'),obs('allies','engagement','uncommitted'),
    ...prisoners.map(id=>obs(id,'custody','cult'))]));
  events.push(event('initial',0));
  action('receive-scout-report',o=>offer(o.visible.at==='briefing'&&o.visible.intel==='scout'),ctx=>holder('intel')==='scout'?
    ok([custody('intel','scout',ctx.actorId,'briefing')]):no('scout already conveyed this report'),{sourceRef:ref('assign')});
  action('deliver-intelligence',o=>offer(o.visible.at==='briefing'&&o.visible.intel===o.actorId&&o.now+6<ENTRY),ctx=>{
    if(ctx.now>=ENTRY||holder('intel')!==ctx.actorId)return no('not the bearer or report too late');
    return apply([custody('intel',ctx.actorId,'allies','briefing'),obs('allies','received','intelligence')]);
  },{sourceRef:ref('assign'),onApply:ctx=>{dispatched=true;later('allied-march',ctx.now+6);}});
  world('allied-march',ctx=>ok([movement('allies-camp','junction',['harper-detachment'],ctx.positions),
    obs('harper-detachment','deployment','at-junction')]),null,ref('assign'));
  world('reserve-march',ctx=>{
    need(force.every(id=>at(id)==='reserve'),'column no longer at its departure');
    return ok([movement('reserve','junction',force,ctx.positions),obs('allies','engagement','column-at-junction')]);
  },null,ref('pens'));
  world('reserve-arrives',ctx=>{
    need(force.every(id=>at(id)==='junction'),'reserve not assembled');
    if(dispatched&&at('harper-detachment')==='junction')return apply([obs('allies','engagement','reinforcements')],{intercept:true});
    return apply([movement('junction','pens',force,ctx.positions),obs('allies','engagement','column-reached-pens')],{intercept:false});
  },(ctx,d)=>{engaged=d.payload.intercept;reinforcementsAt=ctx.now;
    if(engaged)return;
    if(ids.some(id=>at(id)==='pens')){
      // The temple run can still supply diagnostic initiative, but it no longer
      // certifies a route outcome on an unproved post-contact party state.
      gaps.push({part:'stop',sourceRef:ref('pens'),reason:'Party met the unbound hostile column before temple entry'});
      gaps.push({part:'prisoners',sourceRef:ref('pens'),reason:'Party met the unbound hostile column in the prisoner lane'});
    }else if(released&&at('harper-guide')==='pens')
      gaps.push({part:'prisoners',sourceRef:ref('pens'),reason:'In-transit encounter of prisoner escort with hostile column is unbound'});
  },ref('pens'));
  const exits=o=>edges.filter(e=>e.from===o.visible.at&&['briefing','pens','threshold','temple'].includes(e.to)&&
    (e.to==='pens'||e.to==='threshold'&&o.visible.escortDefeated||e.to==='temple'&&o.now===ENTRY-1)).map(e=>({to:e.to}));
  action('walk',exits,ctx=>{
    const from=at(ctx.actorId),to=ctx.attempt.to;
    if(to==='temple'&&ctx.now!==ENTRY)return no('not joint temple entry');
    return ok([movement(from,to,[ctx.actorId],ctx.positions)]);
  },{channel:'movement',duration:(o,d)=>Math.ceil(6*edges.find(e=>e.from===o.visible.at&&e.to===d.to).feet/o.own.state.speed)});
  action('take-prisoners-into-escort',o=>offer(o.visible.at==='pens'&&o.visible.escortDefeated&&!o.visible.released),ctx=>{
    if(!state().escortDefeated||prisoners.some(id=>holder(id)!=='cult-custody'))return no('escort not defeated or custody changed');
    if(force.some(id=>at(id)==='pens'))return no('hostile column controls this approach');
    return apply(prisoners.flatMap(id=>[custody(id,'cult-custody','harper-guide','pens'),obs(id,'custody','harper-guide')]));
  },{sourceRef:ref('pens'),onApply:ctx=>{released=true;later('escort-walk',ctx.now+6,{to:'exit-tunnel'});}});
  world('escort-walk',ctx=>{
    const to=ctx.attempt.to,from=at('harper-guide');
    need(prisoners.every(id=>holder(id)==='harper-guide')&&['exit-tunnel','safe'].includes(to),'escort custody lost');
    return apply([movement(from,to,['harper-guide'],ctx.positions),...(to==='safe'?prisoners.map(id=>obs(id,'custody','admitted-at-safety')):[])],{to});
  },(ctx,d)=>{if(d.payload.to==='exit-tunnel')later('escort-walk',ctx.now+Math.ceil(6*path.find(([f,t])=>f==='exit-tunnel'&&t==='safe')[2]/binding.commonerSpeed),{to:'safe'});},ref('exit'));
  const members=binding.picks.map((pick,i)=>({id:ids[i],pick,zone:'briefing',lastLongRestFinished:null,
    inventory:{read:()=>({revision:'unchanged',held:[],canSpeak:true,freeHand:true,wearingArmor:/^(Rogue|Cleric):/.test(pick),usingShield:false,componentPouch:true}),
      readableBook:()=>false,armorHistory:()=>({actorId:ids[i],donCount:0}),allows:(_n,c)=>c.materials.every(m=>m.focusOrPouchAllowed&&!m.consumed&&!m.minCp)}}));
  h=openPartyBattle({members,seed,ritual:{variant,edition},scene:{zones,edges,entities,adapters,worldEvents:events,damagePolicy:true,
    briefing:{clock:'Assault at 96 s, allied breach detail withdraws at 216 s. No award for mere postponement at withdrawal.',route:'Area 17 via the black chapel; scout can supply a report for the allied detachment.'},
    geometry:{sense:({actorId})=>{const z=at(actorId);return {at:z,...(z==='briefing'&&{intel:holder('intel')}),
      ...(['pens','threshold'].includes(z)&&{escortDefeated:state().escortDefeated,released})};}},
    verification:{sourceRef:REF,times,groups:{officiants,prisoners}},deadline:{at:CUTOFF,sourceRef:REF+'#allied-withdrawal'}}});
  s=h.session;s.advanceTo(0);
  const stopped=()=>clock()>=CUTOFF;
  function drain(){for(const w of pending.splice(0))s.schedule(w);}
  function wait(to){
    need(Number.isInteger(to)&&to>=clock()&&to<=CUTOFF,'invalid 3E wait');
    drain();
    while(clock()<to){s.advanceTo(clock()+1);drain();
      if(clock()===ENTRY&&ids.every(id=>at(id)==='temple')&&!state().started){
        s.startNative({zone:'temple',npcOperationId:'3e-temple'});s.advanceTo(clock());
      }
    }
    return clock();
  }
  function fightEscort(){
    need(combatAt===null&&clock()<ENTRY-12&&ids.every(id=>at(id)==='pens'),'not an assembled approach to the printed escort');
    combatAt=clock();
    s.schedule(event('reserve-march',clock()+6));s.schedule(event('reserve-arrives',clock()+12));
    return s.startNative({zone:'pens',npcOperationId:'3e-escort'});
  }
  function view(id){need(ids.includes(id),'only party observations are public');const v=s.view(id);
    return {...v,attempts:s.nativeActive||stopped()||(due.get(id)??0)>clock()?[]:v.attempts};}
  function start(id,d){need(view(id).attempts.some(a=>equal(a,d)),'not a legal personal 3E declaration');
    const [q]=s.quotes(id,d);need(q,'3E action unavailable');s.start(q);due.set(id,clock()+q.duration);return q.duration;}
  const player=Object.freeze({ids:Object.freeze([...ids]),view,start,wait,stopped,now:clock,fightEscort});
  function result(){
    const st=state(),missing=[...gaps];
    if(!st.started)missing.push({part:'*',sourceRef:REF,reason:'Group did not enter at the bound temple assault'});
    else if(!st.summoned&&!st.lost&&!st.everUnknown)missing.push({part:'stop',sourceRef:ref('ritual'),reason:'At withdrawal five or more officiants could still resume; no lasting interruption verified'});
    const assessment=evaluateObjectives(s,contract,{missing});
    return {at:clock(),assessment,rounds:h.npcRegistry.history(),state:{...st,released,dispatched,engaged,reinforcementsAt},
      coverage:{rankEligible:false,complete:false,routeVerified:assessment.scorable,sourceSnapshot:h.enrollment.sourceSnapshot,
        binding:binding.refs,limits:[...h.coverage.limits,...limits],material:missing,route:'area-17-to-black-chapel'}};
  }
  return Object.freeze({player,result,session:s,day:h.day,party:h.party,nativeFoes:h.npcRegistry.nativeFoes});
}

export function playRitual(trial,{deliver=true,escort=true}={}){
  const p=trial.player;
  function act(id,adapterId,to){const d=p.view(id).attempts.find(a=>a.adapterId===adapterId&&(!to||a.to===to));
    return p.start(id,need(d,`no ${adapterId} declaration for ${id}`));}
  function walk(to){p.wait(p.now()+Math.max(...p.ids.map(id=>act(id,'walk',to))));}
  const [lead]=p.ids;
  if(deliver){p.wait(p.now()+act(lead,'receive-scout-report'));p.wait(p.now()+act(lead,'deliver-intelligence'));}
  walk('pens');need(p.fightEscort(),'failed to open printed escort initiative');
  while(trial.session.nativeActive&&p.now()<ENTRY-15)p.wait(p.now()+1);
  const release=p.view(lead).attempts.find(a=>a.adapterId==='take-prisoners-into-escort');
  if(escort&&release)p.wait(p.now()+p.start(lead,release));
  if(p.view(lead).attempts.some(a=>a.to==='threshold')){walk('threshold');p.wait(ENTRY-1);walk('temple');}
  p.wait(CUTOFF);return trial.result();
}

if(process.argv[1]&&pathToFileURL(process.argv[1]).href===import.meta.url)console.log(JSON.stringify(playRitual(openRitual()),null,2));
