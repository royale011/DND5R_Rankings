// Authority for the compressed Sanctuary board. Only `player` crosses into
// decision code. The same four source Actors persist through every action.
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {basename} from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {isDeepStrictEqual as equal} from 'node:util';
import {cardContract} from './card_contracts.mjs';
import {evaluateObjectives} from './objectives.mjs';
import {choose} from './raid_policy.mjs';

const need=(x,m)=>{if(!x)throw Error(m);return x;};
const root=new URL('./',import.meta.url),read=n=>readFileSync(new URL(n,root));
const hash=b=>createHash('sha256').update(b).digest('hex'),edition=basename(fileURLToPath(root));
const manifest=read('manifest.json'); need(hash(manifest)===edition,'changed raid edition');
for(const [n,h] of Object.entries(JSON.parse(manifest)))need(hash(read(n))===h,'changed '+n);
const binding=JSON.parse(read('binding.json'));
need(/^[a-f0-9]{64}$/.test(binding.native)&&hash(read(`../${binding.native}/manifest.json`))===binding.native,'changed party dependency');
const {openPartyBattle}=await import(new URL(`../${binding.native}/adventure/party_battle.mjs`,root));
const {ordinaryArenaSight}=await import(new URL(`../${binding.native}/adventure/visible_arena.mjs`,root));
const REF='project:1D-sanctuary-route-v1', BOOK='HotDQ:Sanctuary#082', contract=cardContract('1D');
const testRefs=['tests/test_adventure_raid.py','tests/adventure_raid.mjs'];
const ids=binding.picks.map((_,i)=>'member-'+(i+1)),batches=['batch1','batch2'];
const end=180,obs=(subject,field,value)=>({kind:'observed',subject,field,value});
const row=(ps,id)=>need(ps.find(p=>p.id===id),'missing position '+id);
const yes=()=>({ok:true}),no=reason=>({ok:false,reason});
const pairs=[['approach','rear',15],['rear','temple',5],['rear','road30',30],['road30','road60',30],['road60','gate',30],['gate','shelter',5]];
const rules={
  map:'Project compressed board: smoke-screened speaking position 15 ft from rear door, 5 ft inside to the priest, rear door to keep gate 90 ft in three 30-ft stretches, then 5 ft to the admitted side. The scene opens with the straw crew attending to a challenge from that position; approaching it unseen is outside this route. This is not the complete published town map.',
  clock:'Six-second action cadence. Front doors breach at 24 s unless the ram group is actually diverted; a separate rear blockade arrives at 36 s. The blockade covers the rear junction, not the entire road or people already beyond it. Outcome horizon 180 s, not an iteration cutoff.',
  groups:'Two distinct batches of ten ambulatory villagers. The priest relays the plan and starts them six seconds apart. Each batch moves at its slowest member speed and takes its own Dash action each six seconds; no PC movement check teleports them. No transport spell or PC carrier is implied.',
  diversion:'The old project Deception DC13 becomes an actual six-second spoken lure. The rear straw crew investigates out of the corridor for 30 s; a separately heard interior feint pauses the ram crew for 18 s. A crew does not believe the same rejected or expired ploy again. These durations/reactions are authored encounter conditions, not universal social rules.',
  priest:'The calm priest Eadyan willingly helps. Calling him to unbar the rear door takes one action; briefing him inside takes another. It needs no Persuasion success; the source DC15 alternative commands panicked villagers directly and remains a separate unbound route.',
  battle:'Only an assembled whole-party rear engagement is currently bound, against the actual Group C of four cultists and four kobolds. The declared encounter is at the rear door, in the visible band (at most 15 ft through lightly obscuring smoke); no farther lines or changed lighting are bound. Live/control-only enemy continuation, front fighting while villagers are present and split initiative remain gaps, not fabricated victories.',
  report:'A member must reach the keep and spend an action reporting to a garrison still available to deploy. Departure may be learned at the keep; it is not revealed through remote action prices.'
};

// A reviewed sibling board may attach authority-side adapters to the same
// Session. It does not replace the roster, IO, scoring, or default route.
export function openRaid({seed=1,batchSpeeds=[30,30],secondDelay=6,rearBlockAt=36,garrisonLeavesAt=null,rearCredulous=true,...extra}={},extend=null){
  need(!Object.keys(extra).length&&batchSpeeds.length===2&&batchSpeeds.every(x=>[15,30].includes(x))&&
    Number.isSafeInteger(secondDelay)&&secondDelay>=6&&secondDelay<=60&&Number.isSafeInteger(rearBlockAt)&&rearBlockAt>=6&&rearBlockAt<end&&
    (garrisonLeavesAt===null||Number.isSafeInteger(garrisonLeavesAt)&&garrisonLeavesAt>=0&&garrisonLeavesAt<end)&&typeof rearCredulous==='boolean','invalid rescue board');
  let h,s,door=false,orders=false,rearUntil=0,frontUntil=0,breached=false,blocked=false,departed=false,reported=false,gap=null,contact=null,rearKilled=false;
  const attempts=new Set(),checks=[],deferred=[],fights=[],arrivals=[],due=new Map(),npcDash=new Map(),agenda=new Set();
  const at=id=>s.position(id).at,clock=()=>s.now,member=id=>h.party.actors.find(m=>m.id===id);
  const boardRef=extend?.sourceRef??REF;
  const missing=reason=>{gap??={at:clock(),sourceRef:boardRef,reason};};
  const stamp={sourceRef:REF,edition,testRefs,observes:['received','deployment','door','threat','action','orders']},adapters=[],events=[],edges=[];
  const schedule=(when,adapterId,detail={})=>({at:when,adapterId,sourceRef:REF,...detail});
  function later(when,id,detail={}){if(when<end)deferred.push(schedule(when,id,{sourceRef:boardRef,...detail}));}
  function move(ps,id,to){const p=row(ps,id),e=need(edges.find(e=>e.from===p.at&&e.to===to),'no route');
    return {kind:'transfer',mode:'movement',from:e.from,to,edgeId:e.id,ids:[id],capacity:batches.includes(id)?10:1,
      loads:ps.filter(q=>q.id===id||q.holder===id).map(q=>({id:q.id,units:q.kind==='item'?0:batches.includes(q.id)?10:1}))};}
  function action(id,offers,timing,resolve,apply,sourceRef=REF){
    const propose=o=>offers(o).filter(d=>board?.permits(id,o,d)??true);
    adapters.push({...stamp,id,sourceRef,propose,
      precheck(o,d){const {adapterId,...rest}=d;need(propose(o).some(x=>equal(x,rest)),'not personally declarable');return {...timing(o,d),...board?.timing,payment:null};},
      begin:()=>extend?{ok:true,apply:true}:yes(),resolve,
      ...(extend||apply?{apply(ctx,d){if(ctx.phase==='begin')board.spend(id,ctx);else apply?.(ctx,d);}}:{})});}
  function world(id,resolve,apply){adapters.push({...stamp,id,sourceRef:id.startsWith('retreat-')?boardRef:REF,propose:()=>[],world:resolve,...(apply&&{apply})});}
  const six=()=>({channel:'main',duration:6}),offer=x=>x?[{}]:[];
  const board=extend?.({ids,batches,end,at,clock,member,missing,move,action,world,later,six,obs,edges,rearBlockAt,
    session:()=>s,day:()=>h.day,drain,doors:()=>({door,breached}),rearUntil:()=>rearUntil});
  edges.push(...[...pairs,...(board?.pairs??[])].flatMap(([a,b,feet])=>[[a,b],[b,a]].map(([from,to])=>({id:from+'>'+to,from,to,feet,sourceRef:boardRef}))));
  function skill(id,name,dc){const a=member(id).actor,p=a.p,die=h.day.rd[a.sccIndex];
    need(Number.isFinite(p.mod[name]),'unbound skill');const faces=[die.die(20)];if(p.adv[name])faces.push(die.die(20));
    const total=Math.max(...faces,p.floor[name]??1)+p.mod[name]-2*a.exhaust;
    const r={sourceRef:member(id).selection,at:clock(),actorId:id,skill:name,dc,faces,total,success:total>=dc};checks.push(r);return r;}
  const rearQuiet=()=>board?.rearQuiet()??(rearKilled||clock()<rearUntil);
  world('initial',()=>({ok:true,effects:[obs('garrison','deployment','available'),obs('garrison','received','none'),obs('front','door','intact'),obs('rear','door','barred')]}));events.push(schedule(0,'initial'));
  world('garrison-departs',()=>({ok:true,apply:true,effects:[obs('garrison','deployment','departed')]}),()=>{departed=true;});
  if(garrisonLeavesAt!==null)events.push(schedule(garrisonLeavesAt,'garrison-departs'));
  if(!board){world('rear-blockade',()=>({ok:true,apply:true,effects:[obs('rear-route','threat','blocked')]}),()=>{blocked=true;});events.push(schedule(rearBlockAt,'rear-blockade'));}
  world('front-breach',ctx=>{
    if(ctx.now<frontUntil)return {ok:true,apply:true,payload:{delayed:true}};
    return {ok:true,apply:true,payload:{delayed:false},effects:[obs('front','door','breached')]};
  },(ctx,d)=>{if(d.payload.delayed)later(frontUntil,'front-breach');else{breached=true;
    if(board)return;
    if(batches.some(id=>at(id)==='temple'))missing('front raiders meet unarmed villagers: individual attacks/interference not yet bound');
    if(ids.some(id=>at(id)==='temple'))missing('front contact needs a separate native arena and civilian targeting');}});events.push(schedule(24,'front-breach'));
  world('depart-batch',ctx=>{
    const id=ctx.attempt.batch;if(at(id)!=='temple'||board?.empty(id))return yes();
    if(!door||(board?!board.batchCanStep(id,'temple','rear'):!rearQuiet()||blocked))return {ok:true,apply:true,payload:{waiting:true,id}};
    return {ok:true,apply:true,payload:{waiting:false,id},effects:[obs(id,'action','Dash')]};
  },(ctx,d)=>{if(d.payload.waiting){later(ctx.now+1,'depart-batch',{batch:d.payload.id});return;}
    const id=d.payload.id;npcDash.set(id,ctx.now);later(ctx.now+1,'batch-step',{batch:id,to:'rear'});later(ctx.now+6,'batch-dash',{batch:id});});
  const travelling=id=>at(id)!=='shelter'&&!board?.empty(id);
  world('batch-dash',ctx=>({ok:true,apply:true,effects:travelling(ctx.attempt.batch)?[obs(ctx.attempt.batch,'action','Dash')]:[]}),ctx=>{
    if(travelling(ctx.attempt.batch)){npcDash.set(ctx.attempt.batch,ctx.now);later(ctx.now+6,'batch-dash',{batch:ctx.attempt.batch});}});
  world('batch-step',ctx=>{
    const id=ctx.attempt.batch,z=at(id),to=ctx.attempt.to;
    if(board?.empty(id))return yes();
    const closed=board?!board.batchCanStep(id,z,to):z==='rear'&&(!rearQuiet()||blocked)||z==='temple'&&(!door||breached);
    if(closed)return {ok:true,apply:true,payload:{id,to,waiting:true}};
    need(npcDash.has(id)&&ctx.now-npcDash.get(id)<=6,'missing own Dash cadence');
    return {ok:true,apply:true,payload:{id,to,waiting:false},effects:[move(ctx.positions,id,to)]};
  },(ctx,d)=>{const {id,to,waiting}=d.payload;if(waiting){later(ctx.now+1,'batch-step',{batch:id,to});return;}
    if(to==='shelter'){arrivals.push({id,at:ctx.now,speed:batchSpeeds[batches.indexOf(id)],...board?.receipt(id)});return;}
    const next={rear:'road30',road30:'road60',road60:'gate',gate:'shelter'}[to],feet=to==='gate'?5:30;
    later(ctx.now+Math.ceil(6*feet/(2*batchSpeeds[batches.indexOf(id)])),'batch-step',{batch:id,to:next});});
  action('rear-diversion',o=>offer(o.visible.at==='approach'&&!o.visible.diversionTried),six,ctx=>{
    const r=skill(ctx.actorId,'Deception',13),success=r.success&&rearCredulous;
    return {ok:true,apply:true,payload:{success},information:[r],effects:[obs('rear-crew','threat',success?'investigating-lure':'watching')]};
  },(ctx,d)=>{attempts.add('rear');if(d.payload.success)rearUntil=ctx.now+30;});
  action('call-priest',o=>offer(o.visible.at==='rear'&&!o.visible.rearDoorOpen),six,()=>rearQuiet()?
    {ok:true,apply:true,effects:[obs('rear','door','open')]}:no('crew prevents contact'),()=>{door=true;},BOOK+'#084');
  action('instruct-priest',o=>offer(o.visible.at==='temple'&&!o.visible.orders),six,()=>({ok:true,apply:true,effects:[obs('priest','orders','evacuate-in-two-batches')]}),ctx=>{
    orders=true;later(ctx.now,'depart-batch',{batch:'batch1'});later(ctx.now+secondDelay,'depart-batch',{batch:'batch2'});},BOOK+'#084');
  action('front-diversion',o=>offer(o.visible.at==='temple'&&!o.visible.frontDiversionTried),six,ctx=>{
    const r=skill(ctx.actorId,'Deception',13);return {ok:true,apply:true,payload:{success:r.success},information:[r],effects:[obs('ram-crew','threat',r.success?'distracted':'battering')]};
  },(ctx,d)=>{attempts.add('front');if(d.payload.success)frontUntil=ctx.now+18;});
  if(!board){
    function exits(o){return edges.filter(e=>e.from===o.visible.at&&(e.to!=='temple'||o.visible.rearDoorOpen)).map(e=>({to:e.to}));}
    action('walk',exits,(o,d)=>({channel:'movement',duration:Math.ceil(6*edges.find(e=>e.from===o.visible.at&&e.to===d.to).feet/o.own.state.speed)}),ctx=>{
      const z=at(ctx.actorId),to=ctx.attempt.to;if((z==='temple'||to==='temple')&&!door)return no('rear door remains barred');
      if(z==='rear'&&to==='road30'&&blocked)return no('rear patrol blocks this edge');
      return {ok:true,effects:[move(ctx.positions,ctx.actorId,to)]};});
  }
  action('report',o=>offer(o.visible.at==='shelter'&&!o.visible.reported),six,()=>departed?no('garrison already deployed elsewhere'):
    {ok:true,apply:true,effects:[obs('garrison','received','appeal')]},()=>{reported=true;});
  function sense({actorId}){const z=at(actorId);return {at:z,diversionTried:attempts.has('rear'),
    ...(['approach','rear'].includes(z)&&{rearQuiet:rearQuiet(),rearDoorOpen:door}),
    ...(z==='temple'&&{rearDoorOpen:door,orders,frontDiversionTried:attempts.has('front'),frontDistracted:clock()<frontUntil}),
    ...(z==='rear'&&{orders,villagersOut:batches.every(id=>at(id)!=='temple'),villagersPast:batches.every(id=>!['temple','rear'].includes(at(id)))}),
    ...(z==='shelter'&&{reported,garrison:departed?'departed':'available'}),...board?.sense(actorId,z)};}
  const roles=Object.fromEntries(ids.map((id,i)=>[id,['diverter','leader','escort','messenger'][i]]));
  const members=binding.picks.map((pick,i)=>({id:ids[i],pick,zone:'approach',lastLongRestFinished:null,
    inventory:{read:()=>({revision:'unchanged',held:[],canSpeak:true,freeHand:true,wearingArmor:pick.startsWith('Rogue:')||pick.startsWith('Cleric:'),usingShield:false,componentPouch:true}),
      readableBook:()=>false,armorHistory:()=>({actorId:ids[i],donCount:0}),allows:(_n,c)=>c.materials.every(m=>m.focusOrPouchAllowed&&!m.consumed&&!m.minCp)}}));
  h=openPartyBattle({members,seed,scene:{entities:[...batches.map(id=>({id,kind:'passenger',zone:'temple'})),...(board?.entities??[])],edges,
    zones:[...new Set(edges.map(e=>e.from))].map(id=>({id,sourceRef:boardRef})),briefing:{rules:{...rules,...board?.rules},roles,horizon:end},geometry:{sense},
    deadline:{at:end,sourceRef:REF},verification:{sourceRef:REF},adapters,worldEvents:events}});s=h.session;
  for(const e of events)agenda.add(e.at);
  function settle(){
    for(const e of deferred.splice(0)){s.schedule(e);agenda.add(e.at);}
    if(board||gap||!s.assessment().scorable)return;
    if(contact){if(s.nativeActive)return;const e=s.audit().slice(contact.index).find(e=>e.type==='native-step'&&e.done),r=e?.result;
      if(!r||r.killed!==8||r.hp>0){missing('living rear crew: native continuation/withdrawal not bound');return;}
      rearKilled=true;fights.push({started:contact.at,at:clock(),result:r,sourceEvent:e.id});contact=null;}
    if(!rearQuiet()&&!rearKilled&&ids.some(id=>at(id)==='rear')){
      if(blocked){missing('rear blockade and straw crew require joint enemy positioning');return;}
      if(!ids.every(id=>at(id)==='rear'&&s.permitsRest(id))){missing('rear contact involves split party or concurrent task');return;}
      if(h.party.actors.some(m=>m.actor.hp<=0||m.actor.con)){missing('new rear engagement needs ongoing effect/downed continuation');return;}
      const names=[...Array(4).fill('Cultist'),...Array(4).fill('Kobold')];
      // Group C is clustered at this door. The printed smoke is heavy only
      // through more than 15 ft; the compressed rear cell, not the speaking
      // position or road, places both sides within that band.
      const sight=ordinaryArenaSight(REF+'#rear-door-smoke-band / HotDQ:Sanctuary',({day,attacker,defenderId,positions,boundary})=>
        !blocked&&day.combatReach===15&&attacker.m===day.w.monsters[names[boundary.index-16]]&&row(positions,defenderId).at==='rear');
      contact={at:clock(),index:s.audit().length};s.startNative({zone:'rear',names,
        arena:{sourceRef:BOOK+'#083-rear-only',testRefs,...sight,turnOffset:b=>Math.floor(6*b.ordinal/b.count),certify:({options})=>options.reach===15&&!blocked},
        options:{rounds:8,reach:15,needKill:true}});
    }
  }
  function drain(){
    do{settle();s.advanceTo(clock());}while(deferred.some(e=>e.at===clock()));
    settle();
  }
  s.advanceTo(0);settle();const stopped=()=>!!gap||!s.assessment().scorable||clock()>=end;
  function wait(to){need(Number.isSafeInteger(to)&&to>=clock()&&to<=end,'invalid wait');
    while(clock()<to&&!stopped()){
      const future=[...agenda,...due.values()].filter(t=>t>clock());
      // Timed rear return also requires a contact check even without an action.
      if(rearUntil>clock())future.push(rearUntil);
      const next=contact?clock()+1:Math.min(to,...future);s.advanceTo(next);drain();
    }return clock();}
  function view(id){const v=s.view(id);return {...v,attempts:stopped()||contact||(due.get(id)??0)>clock()?[]:v.attempts};}
  function start(id,d){need(view(id).attempts.some(x=>equal(x,d)),'not a personal declaration');const [q]=s.quotes(id,d);need(q,'no actual price');s.start(q);due.set(id,clock()+q.duration);return q.duration;}
  const player=Object.freeze({ids:Object.freeze([...ids]),view,start,wait,now:clock,stopped});
  const result=()=>({at:clock(),assessment:evaluateObjectives(s,contract,{missing:gap?[{part:'*',sourceRef:gap.sourceRef,reason:gap.reason}]:[]}),gap,arrivals:[...arrivals],checks:[...checks],fights:[...fights],
    state:{door,orders,breached,blocked:board?.blocked()??blocked,reported},coverage:{rankEligible:false,sources:binding.sources,sourceSnapshot:h.party.sourceSnapshot,
      limits:[...h.coverage.limits,...(board?.limits??['Only ambulatory batches and declared mundane route verified; spells, direct persuasion, individual casualties, alternative frontage and full benchmark roster still need bindings.'])]}});
  return {player,result,session:s,party:h.party,day:h.day};
}
export function playRaid(trial){const p=trial.player;
  while(!p.stopped()){
    for(const id of p.ids){const v=p.view(id);let d=choose(v);
      if(!d&&v.observation.visible.at==='rear'&&v.observation.visible.villagersOut)d=v.attempts.find(a=>a.adapterId==='walk'&&a.to==='road30');
      if(!d&&['road30','road60','gate'].includes(v.observation.visible.at)){
        const to={road30:'road60',road60:'gate',gate:'shelter'}[v.observation.visible.at];d=v.attempts.find(a=>a.adapterId==='walk'&&a.to===to);}
      if(d)p.start(id,d);
    }p.wait(p.now()+1);
  }return trial.result();
}
if(process.argv[1]&&pathToFileURL(process.argv[1]).href===import.meta.url){const t=openRaid();console.log(JSON.stringify(playRaid(t),null,2));}