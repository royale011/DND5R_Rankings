// Authority for the 2B project board. Only `player` is a controller interface.
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {basename} from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {isDeepStrictEqual as equal} from 'node:util';
import {cardContract} from './card_contracts.mjs';
import {evaluateObjectives} from './objectives.mjs';
import {choose} from './machines_policy.mjs';
import {workshopGuard,sentry,post} from './machines_charm.mjs';

const need=(v,m)=>{if(!v)throw Error(m);return v;};
const root=new URL('./',import.meta.url),read=n=>readFileSync(new URL(n,root));
const hash=b=>createHash('sha256').update(b).digest('hex');
const edition=basename(fileURLToPath(root)),manifest=read('manifest.json');
need(hash(manifest)===edition,'not an addressed machines edition');
for(const [n,h] of Object.entries(JSON.parse(manifest)))need(hash(read(n))===h,'changed task file '+n);
const binding=JSON.parse(read('binding.json')),crown=JSON.parse(read('crown.json'));
need(/^[a-f0-9]{64}$/.test(binding.native)&&hash(read(`../${binding.native}/manifest.json`))===binding.native,'changed party dependency');
const {openPartyBattle}=await import(new URL(`../${binding.native}/adventure/party_battle.mjs`,root));
const {ordinaryArenaSight}=await import(new URL(`../${binding.native}/adventure/visible_arena.mjs`,root));
const contract=cardContract('2B'),REF='project:2B-service-board-v2',BOOK='KftGV:Tockworth#';
const testRefs=['tests/adventure_machines.mjs','tests/test_adventure_machines.py','tests/adventure_machines_charm.mjs'];
const end=4200,windows=[12,24,36],nums=[1,2,3],ids=binding.picks.map((_,i)=>'member-'+(i+1));
const entry='entry',bank='switch-bank',store='warehouse',pad='landing',loft='loft',rune='symbol';
const key='security-key',map='mayor-map',cart='key-runner',socket='floor-box';
const stop='permanent-control',live='clockworks-running';
const obs=(subject,field,value)=>({kind:'observed',subject,field,value});
const row=(ps,id)=>need(ps.find(p=>p.id===id),'missing position '+id);
const eid=(from,to)=>from+'>'+to;
const yes=()=>({ok:true}),no=reason=>({ok:false,reason});
const item=(id,zone)=>({id,kind:'item',zone}),person=(id,zone)=>({id,kind:'passenger',zone});
const custody=(entityId,at,fromHolder,toHolder)=>({kind:'custody',entityId,at,fromHolder,toHolder});
const rules={
  map:'Project compression, not map 5.2. Entry -> dispatch warehouse 15 ft -> switch bank 15 ft (two sealable areas) -> workshop landing 15 ft. Landing to L9b safe up a 10-ft ladder costs 20 ft of movement; to L9a keyhole is 5 ft on the same floor. Service access bypasses the guarded front door; no permission or guardian defeat implied.',
  travel:'Ordinary walk costs distance at actual Actor speed, not one round per edge. Open the unbarred outer leaf during passage. Inner release and bank switches each take the acting member’s main action (commit at actuation, 6s until another main action). A jammed release may slip (Athletics DC15). A defender needs a round to enter the bay after a slip.',
  routes:'Three separate covered alleys to shelters beyond each hazard. One ground defender approach bridge per alley, not the bridge the residents must cross. Solid roofs, closed side walls and screened departure alcoves; no observer overhead access, sight or open side entrance on this board. Raising a bridge cuts only that ground approach; it does NOT disable defenders or stop flying observers in open streets. Front-door guardian and assembly armors remain on the other side of the service wall.',
  clock:'6s rounds. Depart at 7/19/31s if the approach is isolated or its clockworks are down; 15 ft in 4s to shelter. Otherwise hold behind cover and miss the departure. Exclusive deadlines 12/24/36. World wins ties. Control work horizon 4200s.',
  courier:'After an audible patrol report the runner collects the key at its post in round three (+12s), goes along a separate service stair (+18s), deposits at the other stop (+24s). The safe and dispatch drawer are possible stops. Screened service hatches; the runner knows the word. No picking the moving runner’s pocket.',
  procedure:'Warehouse speaking hatch in earshot of Ignus in his drill (Common). Petition DC14; he knows an imaginary friend’s name, not a password. Try an actually heard name within 5 ft of the safe. Listening to its combination takes a minute, DC16. A non-word opening alerts Tixie. The drawer can be searched in one action.',
  arena:'Watch and relief are separate posted Clockwork Defenders. Contact in a clear, lit 15-ft engagement bay requires all four present and no simultaneous task. The warehouse has the drill’s lights; the compressed switch-bank bay retains ordinary lighting, with no L6 power cut on this board. The three screened resident alleys and runner stair do not share the initiative floor. No continuation from a live/control-only enemy or cross-room engagement.',
  symbol:'Step from landing to the floor design and turn the inserted key clockwise, ending the design and Crown of Madness. Turn counterclockwise to latch the indefinite fail-safe. Someone waiting at the landing IS within 5 ft of the box; the switch bank is 20 ft away and the loft is on a different floor.',
  rest:'Bar both warehouse doors for one short rest. The second patrol goes to the switch bank. Outside time never stops.'
};
const gaps={alternatives:['Full benchmark roster and source skill/feature/gear/printing alternatives not verified.',
  'No general stealth, lure, Knock, demolition/repair, drill travel, Dash/extra actions, healing or split-team initiative planner. Not failed attempts.',
  'Workshop guard has local turns only; PC Crown with a creature in reach and general counterplay are not bound.',
  'Class-based cantrip/weapon dispatch and monster traits are bounded. Re-engagement with ongoing effects or living guards needs more turn/lifetime geometry.'],
  outside:['Jail, infirmary, mines, wandering monsters, Overlook mounts and L8 chase are off this corridor. A mental alarm actually summoning Tixie is NOT irrelevant.',
  'L6 station power affects lights, bridges and Slagline; it is not the L9a permanent automaton fail-safe.']};
const edgePairs=[[entry,store,15],[store,bank,15],[bank,pad,15],[pad,loft,20],[pad,rune,5],['watch',store,15],['watch',bank,15],['reserve',bank,15],[loft,'runner-stair',15],[store,'runner-stair',15]];
for(const i of nums)edgePairs.push(['shelter'+i,'crossing'+i,1],['crossing'+i,'past-lane'+i,15]);
const edgesFor=pairs=>pairs.flatMap(([a,b,feet])=>[[a,b],[b,a]].map(([from,to])=>({from,to,feet,id:eid(from,to),sourceRef:REF})));

export function openMachines({seed=821,presecured=false,staged=false,jammed=false,reportAt=null,damaged=false,postedGuard=false,...extra}={}){
  need(!Object.keys(extra).length && [presecured,staged,jammed,damaged,postedGuard].every(x=>typeof x==='boolean') &&
    (reportAt===null || Number.isSafeInteger(reportAt)&&reportAt>=0&&reportAt<end-24),'invalid board');
  const startZone=presecured?bank:entry,startKey=staged?store:loft;
  let h,s,alarm=null,mode=damaged?'broken':live,inner=presecured,outer=presecured,drawer=false,safe=false,runeOff=false,installed=false;
  let barred=false,restUsed=false,gap=null,contact=null,resting=false,approaching=false;
  const raised=[false,false,false],groups=nums.map(()=> 'waiting'),destroyed=new Set(),heard=new Map(ids.map(id=>[id,[]]));
  const adapters=[],events=[],deferred=[],checks=[],due=new Map(),mainUntil=new Map(),fights=[],emptySafe=new Set(),tried=new Map(ids.map(id=>[id,[]]));
  const stamp={sourceRef:REF,edition,testRefs},fields=['hazard','mode','status','position','alarm','symbol','bolt','engagement','charm','guard-action'];
  const at=id=>s.position(id).at,holder=id=>s.position(id).holder,clock=()=>s.now;
  const member=id=>h.party.actors.find(m=>m.id===id),gapAt=reason=>{gap??={at:clock(),reason,sourceRef:REF};};
  function action(id,offers,timing,resolve,apply,sourceRef=REF){adapters.push({...stamp,id,sourceRef,observes:fields,propose:offers,
    precheck(o,d){const {adapterId,...p}=d;need(offers(o).some(q=>equal(p,q)),'not currently declarable: '+id);return {...timing(o,d),payment:null};},
    begin:yes,resolve,...(apply&&{apply})});}
  function world(id,decide,apply,sourceRef=REF){adapters.push({...stamp,id,sourceRef,propose:()=>[],observes:fields,world:decide,...(apply&&{apply})});}
  const schedule=(at,adapterId,detail={})=>({at,adapterId,sourceRef:REF,...detail});
  const hazard=i=>mode===stop||raised[i-1]?'safe':'exposed';
  const hazardReading=i=>obs('lane'+i,'hazard',hazard(i));
  const local=(o,z)=>o.visible.at===z,offer=p=>p?[{}]:[];
  const act=()=>({channel:'main',duration:6}),switching=()=>({channel:'main',duration:0,occupancy:6});
  function roll(id,field,dc,save=false){const a=member(id).actor,p=a.p;
    const mod=save?p.save[4]:p.mod[field],floor=save?1:(p.floor[field]??1),adv=!save&&p.adv[field];
    need(Number.isInteger(mod)&&Number.isInteger(floor),'unrepresented '+field);
    const dice=h.day.rd[a.sccIndex],faces=[dice.die(20)];if(adv)faces.push(dice.die(20));
    const total=Math.max(floor,...faces)+mod;
    const r={at:clock(),id,sourceRef:save?crown.sources.design.ref:member(id).selection,field,dc,faces,mod,floor,total,success:total>=dc};checks.push(r);return r;}
  function report(now){if(alarm!==null)return;alarm=now;h.day.alarm++;
    for(const [dt,id] of [[12,'collect'],[18,'carry'],[24,'deposit']])if(now+dt<end)deferred.push(schedule(now+dt,id));}
  const guard=postedGuard?workshopGuard({rules:crown,world,at,obs,move,report,gapAt,pad,rune,end,
    enqueue:(at,id,sourceRef)=>deferred.push(schedule(at,id,{sourceRef})),actors:()=>h.party.actors,dice:()=>h.day.r}):null;
  const edges=edgesFor([...edgePairs,...(guard?.edges??[])]);
  function move(ps,id,to){const from=row(ps,id).at,e=need(edges.find(e=>e.from===from&&e.to===to),'no authored path');
    const loads=ps.filter(p=>p.id===id||p.holder===id).map(p=>({id:p.id,units:p.kind==='item'?0:1}));
    return {kind:'transfer',mode:'movement',edgeId:e.id,from,to,ids:[id],capacity:1,loads};}
  world('brief',()=>({ok:true,effects:[custody(map,startZone,'mayor',ids[0]),obs('town-controller','mode',mode),...nums.map(hazardReading)]}));events.push(schedule(0,'brief'));
  world('patrol-report',ctx=>({ok:true,apply:true,effects:[obs('watch','alarm','reported'),...(at('patrol')==='watch'&&!approaching&&mode!==stop?[move(ctx.positions,'patrol',bank)]:[])]}),ctx=>report(ctx.now));
  if(reportAt!==null)events.push(schedule(reportAt,'patrol-report'));
  world('collect',()=>({ok:true,effects:holder(key)===null&&at(key)===at(cart)?[custody(key,at(cart),null,cart)]:[]}));
  world('carry',ctx=>({ok:true,effects:[move(ctx.positions,cart,'runner-stair')]}));
  world('deposit',ctx=>{const to=staged?loft:store;return {ok:true,effects:[move(ctx.positions,cart,to),...(holder(key)===cart?[custody(key,to,cart,null)]:[])]};});
  world('reserve-march',ctx=>({ok:true,effects:[move(ctx.positions,'relief',bank)]}));
  world('enter-bay',ctx=>({ok:true,apply:true,effects:mode!==stop&&!barred?[move(ctx.positions,'patrol',store)]:[]}),()=>{approaching=false;});
  world('residents',ctx=>{const {i,phase}=ctx.attempt,id='residents'+i;
    if(at(id)!==(phase==='depart'?'shelter':'crossing')+i)return yes();
    const pass=hazard(i)==='safe',status=pass?(phase==='depart'?'crossing':'arrived'):'missed';
    return {ok:true,apply:true,payload:{i,status},effects:[hazardReading(i),obs(id,'status',status),...(pass?[move(ctx.positions,id,(phase==='depart'?'crossing':'past-lane')+i)]:[])]};
  },(_,d)=>{groups[d.payload.i-1]=d.payload.status;});
  for(const i of nums)for(const [phase,dt] of [['depart',5],['arrive',1]])events.push(schedule(windows[i-1]-dt,'residents',{i,phase}));
  action('raise',o=>local(o,bank)?nums.filter(i=>!o.visible.raised[i-1]).map(bridge=>({bridge})):[],switching,
    ctx=>({ok:true,apply:true,effects:[obs('bridge'+ctx.attempt.bridge,'position','raised'),obs('lane'+ctx.attempt.bridge,'hazard','safe')]}),ctx=>{raised[ctx.attempt.bridge-1]=true;},BOOK+'1c0');
  function exits(o){const v=o.visible,z=v.at;
    const dest=z===entry?[store]:z===store?[entry,...(v.innerOpen?[bank]:[])]:z===bank?[...(v.innerOpen?[store]:[]),pad]:z===pad?[bank,loft,...(v.runeOff?[rune]:[])]:z===loft||z===rune?[pad]:[];
    return dest.filter(to=>!(v.barred&&[to,z].includes(store))).map(to=>({to}));}
  action('walk',exits,(o,d)=>({channel:'movement',duration:Math.ceil(6*edges.find(e=>e.from===o.visible.at&&e.to===d.to).feet/o.own.state.speed)}),ctx=>{
    const z=at(ctx.actorId),to=ctx.attempt.to;if([z,to].includes(store)&&(barred||[z,to].includes(bank)&&!inner))return no('shutter closed');
    return {ok:true,apply:z===entry||to===entry,effects:[...(z===entry||to===entry?[obs('outer','bolt','open')]:[]),move(ctx.positions,ctx.actorId,to)]};},()=>{outer=true;});
  action('search-drawer',o=>offer(local(o,store)),act,ctx=>({ok:true,apply:true,effects:holder(key)===null&&at(key)===store?[custody(key,store,null,ctx.actorId)]:[]}),()=>{drawer=true;});
  action('petition',o=>offer(local(o,store)&&!o.visible.testimony.length),act,ctx=>{
    const r=roll(ctx.actorId,'Persuasion',14);return {ok:r.success,apply:r.success,reason:'Ignus remains in his drill',information:[r]};
  },ctx=>{for(const id of ids)if(at(id)===store&&member(id).actor.hp>0)heard.get(id).push({sourceRef:BOOK+'1e4',at:ctx.now,speaker:'Ignus',name:'Poots',fact:'imaginary friend, not a confirmed combination'});},BOOK+'1e4');
  action('release-latch',o=>offer(local(o,store)&&!o.visible.innerOpen&&!o.visible.barred),switching,ctx=>{
    const r=jammed?roll(ctx.actorId,'Athletics',15):null,ok=!r||r.success;
    return {ok:true,apply:true,payload:{open:ok},information:r?[r]:[],effects:[obs('inner','bolt',ok?'open':'jammed'),...(!ok?[obs('watch','alarm','reported')]:[])]};
  },(ctx,d)=>{inner=d.payload.open;if(!inner){report(ctx.now);if(!approaching&&at('patrol')==='watch'&&ctx.now+6<end){approaching=true;deferred.push(schedule(ctx.now+6,'enter-bay'));}}});
  action('speak-name',o=>local(o,loft)&&!o.visible.safeOpen?o.visible.names.map(word=>({word})):[],act,
    ctx=>({ok:true,apply:true,effects:[obs('safe','bolt',ctx.attempt.word==='Poots'||safe?'open':'locked')]}),ctx=>{tried.get(ctx.actorId).push(ctx.attempt.word);safe||=ctx.attempt.word==='Poots';},BOOK+'1d5');
  action('listen-safe',o=>local(o,loft)&&!o.visible.safeOpen?['Perception','Sleight of Hand'].filter(k=>Number.isInteger(o.own.state.mod[k])).map(skill=>({skill})):[],()=>({channel:'exclusive',duration:60}),ctx=>{
    if(safe)return yes();const r=roll(ctx.actorId,ctx.attempt.skill,16);return {ok:r.success,apply:r.success,information:[r],reason:'combination not opened',effects:r.success?[obs('safe','bolt','open'),obs('safe','alarm','mental-alarm')]:[]};
  },()=>{safe=true;gapAt('Tixie responds by Dimension Door; boss arrival/turns not bound');},BOOK+'1d5-1d6');
  action('take-key',o=>offer(local(o,loft)&&o.visible.looseKey),act,ctx=>holder(key)===null&&at(key)===loft&&safe?
    {ok:true,effects:[custody(key,loft,null,ctx.actorId)]}:no('key no longer within reach'));
  action('inspect-safe',o=>offer(local(o,loft)&&o.visible.safeOpen&&!o.visible.looseKey&&!o.visible.sawEmptySafe),act,()=>({ok:true,apply:true}),ctx=>{if(holder(key)!==null||at(key)!==loft)emptySafe.add(ctx.actorId);});
  action('pass-key',o=>o.visible.carrier===o.actorId?o.visible.people.filter(to=>to!==o.actorId).map(to=>({to})):[],act,ctx=>{
    const z=at(ctx.actorId),to=ctx.attempt.to;return holder(key)===ctx.actorId&&at(to)===z&&member(to).actor.hp>0?{ok:true,effects:[custody(key,z,ctx.actorId,to)]}:no('handoff requires both parties');});
  action('disarm-symbol',o=>offer(local(o,pad)&&o.visible.carrier===o.actorId&&o.own.state.speed>=5),()=>({channel:'exclusive',duration:6}),ctx=>{
    if(holder(key)!==ctx.actorId||at(ctx.actorId)!==pad||runeOff)return no('missing key at active landing');
    const r=roll(ctx.actorId,'Wisdom save',crown.dc,true),near=ctx.positions.some(p=>p.id!==ctx.actorId&&p.kind==='actor'&&[rune,pad].includes(p.at))||guard?.inReachOfBox();
    const reason=!r.success&&near?'failed Crown save: creature in reach, forced action/ongoing charm unresolved':mode==='broken'?'broken receiver; no bound reconstruction':null;
    return {ok:true,apply:true,information:[r],payload:{reason},effects:[move(ctx.positions,ctx.actorId,rune),...(reason?[]:[
      custody(key,rune,ctx.actorId,null),obs(socket,'engagement','key-inserted'),obs('floor-design','symbol','deactivated'),...(guard?.deactivate(ctx.now)??[])])]};
  },(_,d)=>{if(d.payload.reason)gapAt(d.payload.reason);else {installed=runeOff=true;guard?.disable();}},crown.sources.device.ref);
  action('turn-left',o=>offer(local(o,rune)&&o.visible.runeOff&&o.visible.socketOccupied&&!o.visible.stopped),act,ctx=>{
    if(!installed||!runeOff||holder(key)!==null||at(key)!==at(socket)||at(ctx.actorId)!==at(socket)||mode!==live)return no('no engaged intact mechanism');
    return {ok:true,apply:true,effects:[obs('town-controller','mode',stop),...nums.map(i=>obs('lane'+i,'hazard','safe'))]};},()=>{mode=stop;},crown.sources.device.ref);
  action('bar-warehouse',o=>offer(local(o,store)&&!o.visible.barred&&o.visible.people.length===4&&!o.visible.restUsed),act,
    ()=>ids.every(id=>at(id)===store)?{ok:true,apply:true,effects:[obs('inner','bolt','barred'),obs('outer','bolt','barred')]}:no('party not sheltered'),()=>{inner=outer=false;barred=true;});
  action('unbar',o=>offer(local(o,store)&&o.visible.barred),act,()=>({ok:true,apply:true,effects:[obs('outer','bolt','released'),obs('inner','bolt','closed')]}),()=>{barred=false;});

  function sense({actorId,positions:ps,now}){const z=row(ps,actorId).at,people=ids.filter(id=>row(ps,id).at===z),k=row(ps,key),testimony=heard.get(actorId),seen=guard?.visible(z,now);
    return {at:z,people,carrier:people.includes(k.holder)?k.holder:null,looseKey:(z===loft?safe:z===store&&drawer)&&k.at===z&&k.holder===null,
      names:[...new Set(['Tixie',...testimony.map(t=>t.name)])],testimony,tried:tried.get(actorId),bellAt:alarm,sawEmptySafe:emptySafe.has(actorId),
      ...(seen&&{workshopGuard:seen}),...(z===bank&&{raised}),...([store,bank].includes(z)&&{innerOpen:inner}),...(z===store&&{drawerOpen:drawer,approaching,restUsed}),
      ...([store,entry,bank].includes(z)&&{barred}),...(z===entry&&{outerOpen:outer}),...(z===loft&&{safeOpen:safe}),
      ...([pad,rune].includes(z)&&{runeOff,socketOccupied:installed&&k.at===rune&&k.holder===null,stopped:mode===stop}),
      guards:['patrol','relief'].filter(id=>row(ps,id).at===z&&!destroyed.has(id)&&mode!==stop)};}
  const members=binding.picks.map((pick,i)=>{const id=ids[i],cls=pick.split(':')[0];
    function read(){const held=s?[map,key].filter(n=>holder(n)===id):[];return {revision:JSON.stringify(held),held,canSpeak:true,freeHand:true,
      wearingArmor:cls==='Cleric'||cls==='Rogue',usingShield:false,componentPouch:true};}
    return {id,pick,zone:startZone,lastLongRestFinished:null,inventory:{read,readableBook:()=>false,armorHistory:()=>({actorId:id,donCount:0}),
      allows:(_n,c)=>c.materials.every(m=>m.focusOrPouchAllowed&&!m.consumed&&!m.minCp)}};});
  const entities=[person('mayor',startZone),{kind:'item',id:map,holder:'mayor'},item(key,startKey),person(cart,startKey),item(socket,rune),
    person('patrol','watch'),person('relief','reserve'),...nums.map(i=>person('residents'+i,'shelter'+i)),...(guard?[person(sentry,post)]:[])];
  const briefing={rules,startZone,lead:ids[0],stations:[ids[2],ids[1],ids[0]],latchOperator:ids[1],spokesperson:ids[3],windows,horizon:end};
  h=openPartyBattle({members,seed,scene:{entities,edges,zones:[...new Set(edges.map(e=>e.from))].map(id=>({id,sourceRef:REF})),
    verification:{sourceRef:REF,times:Object.fromEntries(nums.map(i=>['lane'+i+'-window',windows[i-1]]))},deadline:{at:end,sourceRef:REF},
    briefing,geometry:{sense},adapters,worldEvents:events}});s=h.session;
  const agenda=new Set(events.map(e=>e.at));
  function settle(){if(!s.assessment().scorable||gap)return;
    guard?.notice(clock());
    for(const e of deferred.splice(0)){s.schedule(e);agenda.add(e.at);}
    if(contact){if(s.nativeActive)return;
      const step=s.audit().slice(contact.index).find(e=>e.type==='native-step'&&e.done),r=step?.result;
      if(!r||r.killed!==contact.foes.length||r.hp>0){gapAt('living or control-only guard: no native continuation');return;}
      for(const id of contact.foes)destroyed.add(id);fights.push({at:clock(),...contact,result:r,sourceEvent:step.id});contact=null;}
    if(mode===stop)return;
    const foes=['patrol','relief'].filter(id=>!destroyed.has(id)&&ids.some(p=>at(p)===at(id)));if(!foes.length)return;
    const zone=at(foes[0]);
    if(!ids.every(id=>at(id)===zone&&s.permitsRest(id))||!foes.every(id=>at(id)===zone)||resting){gapAt('split or simultaneous party/guard geometry not bound');return;}
    if(h.party.actors.some(m=>m.actor.con||m.actor.hp<=0)){gapAt('ongoing effect or downed party at new contact');return;}
    const bayRef=REF+'#isolated-watch-bay';
    // Same bay only: light from the drill in printed L11, or the authored
    // lit switch-bank bay. No sight through a shutter or screen.
    const sight=ordinaryArenaSight(bayRef,({day,attacker,defenderId,boundary,positions})=>{
      const guard=foes[boundary.index-16];
      return guard&&[store,bank].includes(zone)&&day.combatReach===15&&attacker.m===day.w.monsters['Clockwork Defender']&&
        row(positions,guard).at===zone&&row(positions,defenderId).at===zone;
    });
    const arena={sourceRef:bayRef,testRefs,...sight,turnOffset:b=>Math.floor(6*b.ordinal/b.count),certify:({positions,options})=>
      [store,bank].includes(zone)&&options.reach===15&&foes.every(id=>row(positions,id).at===zone)&&
      ['patrol','relief'].every(id=>foes.includes(id)||destroyed.has(id)||row(positions,id).at!==zone)};
    contact={index:s.audit().length,foes,zone,started:clock()};s.startNative({zone,names:foes.map(()=> 'Clockwork Defender'),arena,options:{rounds:3,reach:15,needKill:true}});
  }
  s.advanceTo(0);settle();const stopped=()=>!!gap||!s.assessment().scorable||clock()===end;
  function wait(t){need(Number.isSafeInteger(t)&&t>=clock()&&t<=end,'bad wait');while(clock()<t&&!stopped()){
    const next=contact?clock()+1:Math.min(t,...[...agenda,...due.values()].filter(n=>n>clock()));s.advanceTo(next);settle();}return clock();}
  function view(id){const v=s.view(id);return {...v,attempts:stopped()||contact||resting||(due.get(id)??0)>clock()?[]:v.attempts.filter(a=>(mainUntil.get(id)??0)<=clock()||a.adapterId==='walk')};}
  function start(id,decl){need(view(id).attempts.some(a=>equal(a,decl)),'not a personal declaration');const [q]=s.quotes(id,decl);need(q,'no current quote');
    s.start(q);due.set(id,clock()+q.duration);if(q.channel!=='movement')mainUntil.set(id,clock()+q.occupancy);
    if(!q.duration){s.advanceTo(clock());settle();}return q.duration;}
  function shortRest(){need(!stopped()&&!contact&&barred&&!restUsed&&clock()+3600<end&&ids.every(id=>at(id)===store&&member(id).actor.hp>0&&s.permitsRest(id)),'not a secured hour');
    resting=restUsed=true;for(const id of ids)h.party.rests.begin(id,'short');const e=schedule(clock()+6,'reserve-march');agenda.add(e.at);s.schedule(e);wait(clock()+3600);
    if(stopped())return;for(const id of ids){const p=h.party.rests.finish(id);need(p.status==='finished'&&h.party.rests.apply(p.recovery).status==='applied','no rest receipt');}resting=false;}
  const player=Object.freeze({view,start,wait,shortRest,now:clock,ids:Object.freeze([...ids]),stopped});
  function result(){return {assessment:evaluateObjectives(s,contract,{missing:gap?[{part:'*',sourceRef:REF,reason:gap.reason}]:[]}),at:clock(),mode,groups:[...groups],alarm,
    key:s.position(key),map:s.position(map),installed,checks:[...checks],fights:[...fights],gap,...(guard&&{workshopGuard:guard.result(clock())}),coverage:{rankEligible:false,fullRosterVerified:false,
      sourceSnapshot:h.party.sourceSnapshot,sources:binding.sources,attest:h.party.attestSources(),nativeLimits:h.coverage.limits,sourceGaps:[...h.party.gaps].map(x=>JSON.parse(x)),...gaps}};}
  return {player,result,session:s,party:h.party,day:h.day}; // except player: authority only
}
export function playMachines(trial){const p=trial.player;
  for(let elapsed=0;!p.stopped()&&elapsed<160;elapsed++){
    let finished=false;
    for(const id of p.ids){const v=p.view(id);finished||=v.observation.visible.stopped===true;const d=choose(v);if(d)p.start(id,d);}
    if(finished){p.wait(end);break;}p.wait(p.now()+1);
  }return trial.result(); // policy budget is not an authored deadline
}
if(process.argv[1]&&pathToFileURL(process.argv[1]).href===import.meta.url){const t=openMachines(),r=playMachines(t);
  console.log(JSON.stringify({at:r.at,groups:r.groups,mode:r.mode,gap:r.gap,assessment:r.assessment,rankEligible:false,
    timeline:t.session.audit().filter(e=>e.changes?.length||e.effects?.length).map(({at,actorId,adapterId,changes,effects})=>({at,actorId,adapterId,changes,readings:effects.filter(e=>e.kind==='observed')}))},null,2));}
