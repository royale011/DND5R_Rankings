// Addressed 4C child. Only each controller's own handles and view leave authority.
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {basename} from 'node:path';
import {fileURLToPath} from 'node:url';
const check=(b,m)=>{if(!b)throw Error(m);};
const read=n=>readFileSync(new URL(n,import.meta.url));
const hash=b=>createHash('sha256').update(b).digest('hex');
const address=basename(fileURLToPath(new URL('./',import.meta.url)));
const manifest=read('manifest.json');
check(hash(manifest)===address,'wrong column address');
for(const [n,h] of Object.entries(JSON.parse(manifest)))check(hash(read(n))===h,'changed column edition: '+n);
const {parent,refs,forkText}=JSON.parse(read('column.json'));
check(/^[a-f0-9]{64}$/.test(parent),'invalid parent address');
const lib=n=>import(new URL(`../${parent}/${n}.mjs`,import.meta.url));
const {openT5Episode}=await lib('evacuation_t5');
const {planeShiftAdapter,reception}=await lib('transport');
const {BANK,PEN,EATEN,CAMP,SITE,cell,transfer,travel,descentLength,halfway}=await lib('evacuation_t5_geometry');

const spell='Plane Shift', ORIGIN='briefed-origin-circle', APRON='alternate-circle', ALT='alternate-reception', SAFE='safe-destination';
const guardGroups=Object.freeze(Object.fromEntries(['vanguard','rearguard'].map(g=>[g,Object.freeze(
  Array.from({length:4},(_,i)=>`${g}-${i+1}`))])));
const tracks=[0,1],line=i=>cell(i,'line'),over=i=>cell(i,'over'),sill=i=>cell(i,'sill');
const WIDTH=SITE.passengerFiles,WAVE=6*WIDTH,shelf=i=>cell(i,'detour-shelf');
const testRefs=['tests/adventure_evacuation_column.mjs'];
const nat=n=>Number.isSafeInteger(n)&&n>=0;
const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
const matches=(a,b)=>Object.keys(a).length===Object.keys(b).length&&Object.keys(a).every(k=>same(a[k],b[k]));
const motion=duration=>({channel:'exclusive',duration,payment:null});
const indexed=(ids,at,z)=>ids.filter(id=>at(id)===z);

export function openColumn({capacity=1000,alternateCapacity=0,doorSeconds=72000,responseDelay=1,
  authorizer='rogue',pursuit=null,forks='none',unwilling=[],blockedSpellArrival=false,...t5}={}){
  check(nat(alternateCapacity)&&alternateCapacity<=1000&&nat(responseDelay)&&responseDelay>0&&responseDelay<=88000&&
    ['rogue','cleric','warlock','wizard'].includes(authorizer)&&['none','outward','both'].includes(forks)&&
    typeof blockedSpellArrival==='boolean'&&Array.isArray(unwilling)&&
    (pursuit===null||(tracks.includes(pursuit.track)&&nat(pursuit.at)&&nat(pursuit.until)&&pursuit.at<pursuit.until)),
    'invalid column scenario');
  // Project starting gear, not book treasure. Native inventory checks value,
  // custody and V/S/M; the spell handler checks the particular attunement.
  const rod=id=>({id,kind:'material',holder:'cleric',valueCp:25000,componentText:forkText,sourceRef:refs.shift});
  const items=[...(forks!=='none'?[rod('outlands-fork')]:[]),...(forks==='both'?[rod('spiral-fork')]:[])];
  return openT5Episode({...t5,capacity,doorSeconds},{items,responseDelay,
    authorizes:id=>id===authorizer,bind:env=>bindColumn(env,{alternateCapacity,authorizer,pursuit,unwilling,blockedSpellArrival})});
}

function bindColumn(env,{alternateCapacity,authorizer,pursuit,unwilling,blockedSpellArrival}){
  const {ref,adapters,expected,entities,clock,at,able,speed,wake,methods,main,ok,fail,
    capacity,blocked,rests,surveyed,deskUnderstandsGesture,passage}=env;
  const fixture=address+'#column-project-geometry';
  const links=[],zones=[SAFE,ORIGIN,APRON,ALT,...tracks.map(shelf)];
  const guards=new Set(Object.values(guardGroups).flat()),people=new Set(expected);
  check(unwilling.every(id=>people.has(id)),'unknown voluntary spell passenger');
  entities.push(...[...guards].map(id=>({id,kind:'passenger',zone:BANK})));
  const lane=tracks.map(()=>({crew:null,wave:[],crossDue:false,interruption:-1,screenedUntil:0,report:null,recent:null,returned:null}));
  const primary=new Set(),alternate=new Set();
  let hot=false;
  const rows=(i,z)=>indexed(lane[i].wave,at,z);
  const stamp=(id,source=fixture)=>({id,edition:address,sourceRef:source,testRefs});
  const info=(fields,source=fixture)=>({sourceRef:source,...fields});
  function event(id,world,apply,source){adapters.push({...stamp(id,source),propose:()=>[],world,...(apply&&{apply})});}
  function action(id,offer,timing,resolve,apply,source){adapters.push({...stamp(id,source),
    propose:o=>offer(o).map(p=>({kind:id,...p})),
    precheck(o,d){const {adapterId,...attempt}=d;check(this.propose(o).some(p=>matches(p,attempt)),'declaration no longer available');return timing(o,d);},
    begin:()=>({ok:true}),resolve,...(apply&&{apply})});}
  const add=(from,to)=>links.push([from,to]);
  const allAt=(ids,z)=>ids.every(id=>at(id)===z);
  const contested=i=>hot&&pursuit.track===i&&!(clock()<lane[i].screenedUntil&&allAt(guardGroups.rearguard,BANK));
  const exitReady=i=>lane[i].crew!==null&&at(lane[i].crew)===line(i)&&able(lane[i].crew);
  const blockedExit=i=>rows(i,shelf(i)).length||rows(i,over(i)).length||rows(i,cell(i,'landing')).length;
  const busy=i=>lane[i].returned!==null||['descending','sill','over','landing','line','detour-shelf'].some(z=>rows(i,cell(i,z)).length);
  const profile=(i,ids)=>({track:i,ids,files:ids.map((id,j)=>({id,row:Math.floor(j/WIDTH),file:j%WIDTH}))});
  function waiting(){
    const ids=[];
    for(const id of expected){const zone=at(id);if(zone===BANK||zone===PEN)ids.push(id);if(ids.length===WAVE)break;}
    return ids;
  }
  const clearance=i=>!busy(i)&&!contested(i);
  const settled=()=>['settled','performed','responded'].includes(passage().phase);
  const entryOffers=o=>surveyed&&o.visible.zone===BANK?tracks.filter(clearance):[];
  const feet=(id,n)=>travel(speed(id),n);
  const wakeLane=(i,t)=>wake(t,'resume-lane',{track:i});

  for(const i of tracks){
    add(PEN,cell(i,'descending'));add(BANK,sill(i));add(over(i),shelf(i));add(shelf(i),line(i));
    add(line(i),SAFE);add(line(i),ALT);
  }
  action('deploy-exit',o=>surveyed&&o.visible.zone===BANK?tracks.filter(i=>!lane[i].crew&&!contested(i)).map(track=>({track})):[],
    o=>motion(feet(o.actorId,descentLength)),ctx=>{
      const i=ctx.attempt.track;
      if(lane[i].crew||contested(i)||lane[i].interruption>ctx.startedAt||at(ctx.actorId)!==BANK)return fail('exit deployment route obstructed');
      return ok(transfer(BANK,sill(i),[ctx.actorId],1),[info({track:i,feet:descentLength,post:'exit crew'})]);
    },ctx=>{lane[ctx.attempt.track].crew=ctx.actorId;},ref('1fd'));
  action('cross-crew',o=>tracks.filter(i=>lane[i].crew===o.actorId&&o.visible.zone===sill(i)&&o.visible.open&&o.visible.suppressed&&!contested(i)).map(track=>({track})),
    ()=>main,ctx=>{
      const i=ctx.attempt.track,p=passage();
      return p.safe&&p.openedAt<=ctx.startedAt&&!contested(i)&&lane[i].interruption<=ctx.startedAt&&at(ctx.actorId)===sill(i)?
        ok(transfer(sill(i),over(i),[ctx.actorId],1),[info({track:i,until:p.until,feet:SITE.crossFeet},ref('201'))]):fail('veil closed or approach interrupted');
    },ctx=>wake(ctx.now+1,'crew-landing',{track:ctx.attempt.track}),ref('201'));
  event('crew-landing',ctx=>{const i=ctx.attempt.track,id=lane[i].crew;
    return allAt([id],over(i))?{ok:true,effects:transfer(over(i),cell(i,'landing'),[id],1)}:fail('no exit crew at shelf');},null,ref('201'));
  action('walk-exit',o=>tracks.filter(i=>lane[i].crew===o.actorId&&o.visible.zone===cell(i,'landing')).map(track=>({track})),
    o=>motion(feet(o.actorId,SITE.walkToLineFeet)),ctx=>{
      const i=ctx.attempt.track;return ok(transfer(cell(i,'landing'),line(i),[ctx.actorId],1));
    },ctx=>wakeLane(ctx.attempt.track,ctx.now+1));

  function dispatch(kind,choose){
    action(kind,o=>entryOffers(o).filter(i=>choose(i).length).map(track=>({track})),()=>main,ctx=>{
      const i=ctx.attempt.track,ids=choose(i),to=cell(i,'descending');
      if(at(ctx.actorId)!==BANK||!clearance(i)||!ids.length||lane[i].interruption>ctx.startedAt)return fail('dispatch lane not clear');
      return ok([BANK,PEN].flatMap(z=>transfer(z,to,indexed(ids,at,z),WAVE)),[info(profile(i,ids))]);
    },(ctx,d)=>{
      const i=ctx.attempt.track,ids=d.information[0].ids;
      lane[i].wave=ids;
      if(ids.some(id=>rests.has(id)))wake(ctx.now+travel(SITE.passengerSpeed,halfway),'column-rest',{track:i});
      wake(ctx.now+travel(SITE.passengerSpeed,descentLength+SITE.feet*(Math.ceil(ids.length/WIDTH)-1)), 'column-sill',{track:i});
    });
  }
  dispatch('dispatch-vanguard',i=>i===0&&settled()&&allAt(guardGroups.vanguard,BANK)?guardGroups.vanguard:[]);
  dispatch('dispatch-main',()=>settled()&&!allAt(guardGroups.vanguard,BANK)?waiting():[]);
  dispatch('dispatch-rearguard',()=>settled()&&!allAt(guardGroups.vanguard,BANK)&&allAt(guardGroups.rearguard,BANK)?guardGroups.rearguard:[]);
  event('column-rest',ctx=>{const i=ctx.attempt.track,from=cell(i,'descending');
    return {ok:true,effects:transfer(from,cell(i,'rest-landing'),rows(i,from).filter(id=>rests.has(id)),WAVE)};});
  event('column-sill',ctx=>{const i=ctx.attempt.track,from=cell(i,'descending');
    return ok(transfer(from,sill(i),rows(i,from),WAVE),[info({track:i,feet:descentLength,depth:SITE.depth})]);
  },ctx=>wakeLane(ctx.attempt.track,ctx.now+1));

  // A stalled lane wakes on a state change, not on every idle round. A reserved
  // shelf holds one row; following rows wait until all those bodies clear it.
  function kick(i,t){
    const q=lane[i];
    if(q.crossDue||!passage().safe||contested(i)||!exitReady(i)||!rows(i,sill(i)).length||blockedExit(i))return;
    q.crossDue=true;wake(t+6,'column-cross',{track:i,start:t});
  }
  event('resume-lane',()=>ok(),ctx=>kick(ctx.attempt.track,ctx.now));
  event('column-cross',ctx=>{
    const {track:i,start}=ctx.attempt,p=passage(),ids=rows(i,sill(i)).slice(0,WIDTH);
    if(!p.safe||p.openedAt>start||contested(i)||lane[i].interruption>start||!exitReady(i)||blockedExit(i)||!ids.length)
      return ok([],[info({track:i,hold:'closed, unsuppressed, contested or obstructed'})]);
    return ok(transfer(sill(i),over(i),ids,WIDTH),[info({...profile(i,ids),start,until:p.until,feet:SITE.crossFeet},ref('201'))]);
  },(ctx,d)=>{
    const i=ctx.attempt.track;lane[i].crossDue=false;
    if(d.effects.length)wake(ctx.now+1,'column-landing',{track:i});else kick(i,ctx.now+1);
  },ref('201'));
  event('column-landing',ctx=>{
    const i=ctx.attempt.track,from=over(i),ids=rows(i,from),clear=ids.filter(id=>!blocked.has(id)),held=ids.filter(id=>blocked.has(id));
    return ok([...transfer(from,cell(i,'landing'),clear,WIDTH),...transfer(from,shelf(i),held,WIDTH)],
      [info({track:i,landed:clear,held})]);
  },(ctx,d)=>{
    if(d.information[0].landed.length)wake(ctx.now+travel(SITE.passengerSpeed,SITE.walkToLineFeet),'column-line',{track:ctx.attempt.track});
  });
  event('column-line',ctx=>{
    const i=ctx.attempt.track,from=cell(i,'landing');return ok(transfer(from,line(i),rows(i,from),WIDTH));
  },ctx=>wakeLane(ctx.attempt.track,ctx.now+1));
  action('detour-shelf',o=>alternateCapacity?tracks.filter(i=>at(o.actorId)===line(i)&&rows(i,shelf(i)).length).map(track=>({track})):[],
    o=>motion(feet(o.actorId,120)),ctx=>{
      const i=ctx.attempt.track;return ok(transfer(shelf(i),line(i),rows(i,shelf(i)),WIDTH),[info({track:i,feet:120})]);
    },ctx=>wakeLane(ctx.attempt.track,ctx.now+1));

  if(pursuit){
    event('pursuit-start',()=>ok([],[info({track:pursuit.track,access:'contested'})]),ctx=>{
      hot=true;lane[pursuit.track].interruption=ctx.now;
    });
    event('pursuit-end',()=>ok([],[info({track:pursuit.track,access:'released'})]),ctx=>{hot=false;kick(pursuit.track,ctx.now+1);});
    wake(pursuit.at,'pursuit-start');wake(pursuit.until,'pursuit-end');
    action('screen-approach',o=>o.visible.zone===BANK&&contested(pursuit.track)&&allAt(guardGroups.rearguard,BANK)?[{track:pursuit.track}]:[],
      ()=>main,ctx=>{
        const i=ctx.attempt.track;
        return contested(i)&&allAt(guardGroups.rearguard,BANK)&&at(ctx.actorId)===BANK?
          ok([],[info({track:i,screen:guardGroups.rearguard,until:ctx.now+300})]):fail('no rear screen to deploy');
      },(ctx,d)=>{const i=ctx.attempt.track;lane[i].screenedUntil=d.information[0].until;
        wake(lane[i].screenedUntil,'screen-expires',{track:i});kick(i,ctx.now+1);});
    event('screen-expires',()=>ok(),ctx=>{if(hot)lane[ctx.attempt.track].interruption=ctx.now;});
  }

  // Requests name the people already at the desk; arrivals during the request
  // cannot be substituted in. Capacity/comprehension are decided at completion.
  const deskPeople=i=>[...new Set([...rows(i,line(i)),...(lane[i].returned?[lane[i].returned]:[])])];
  function desk(kind,group,actionTime,receive,{ownLane=false}={}){
    const asks=o=>tracks.flatMap(track=>{
      if(ownLane&&o.visible.zone!==line(track))return [];
      const applicants=group(track);
      return applicants.length?methods(o.actorId,track,o.own.state.inventory).map(method=>({track,method,applicants})):[];
    });
    action(kind,asks,actionTime,ctx=>{
      const {track:i,method,applicants}=ctx.attempt,present=new Set(group(i)),ns=applicants.filter(id=>present.has(id));
      if(!ns.length||!methods(ctx.actorId,i,ctx.own.state.inventory).includes(method)||ownLane&&at(ctx.actorId)!==line(i))
        return fail('applicants or communication channel lost');
      const reply=(dest,admitted,denied,from=line(i))=>ok(transfer(from,dest,admitted,WAVE),
        [info({track:i,receiver:dest,method,admitted,denied})]);
      if(method==='gesture'&&!deskUnderstandsGesture)return reply(null,[],ns);
      return receive(i,ns,reply);
    },(ctx,d)=>{
      const r=d.information[0],q=lane[r.track];q.report={...r,at:ctx.now};
      for(const id of r.admitted){
        if(r.receiver===CAMP){primary.add(id);q.recent=id;}
        else if(r.receiver===ALT)alternate.add(id);
        else if(kind==='leave-reception'){primary.delete(id);q.returned=id;q.recent=null;continue;}
        if(q.returned===id)q.returned=null;
      }
    });
  }
  function admit(dest,space){return (_i,ns,reply)=>reply(dest,ns.slice(0,space()),ns.slice(space()));}
  desk('request-entry',i=>deskPeople(i).filter(id=>people.has(id)&&!blocked.has(id)),()=>main,admit(CAMP,()=>capacity-primary.size));
  if(alternateCapacity)desk('request-alternate',i=>deskPeople(i).filter(id=>people.has(id))
    .sort((a,b)=>Number(blocked.has(b))-Number(blocked.has(a))),()=>motion(travel(SITE.passengerSpeed,90)+6),
    admit(ALT,()=>alternateCapacity-alternate.size),{ownLane:true});
  desk('request-guard-safety',i=>rows(i,line(i)).filter(id=>guards.has(id)),()=>main,(_i,ns,reply)=>reply(SAFE,ns,[]));
  desk('leave-reception',i=>lane[i].recent&&!busy(i)&&at(lane[i].recent)===CAMP?[lane[i].recent]:[],()=>main,
    (i,ns,reply)=>reply(line(i),ns,[],CAMP));

  bindShuttle({env,info,action,alternateCapacity,alternate,unwilling:new Set(unwilling),blockedSpellArrival,
    authorized:()=>settled()||passage().phase==='declined',add});
  return {zones,links,groups:guardGroups,openingChanged:()=>tracks.forEach(i=>kick(i,clock()+1)),
    briefing:{scope:'4C: surveyed T5 lanes, separated guards and optional Plane Shift',demand:expected.length,authorizer,knownCircles:[ORIGIN,APRON]},
    sense({actorId:id}){
      const zone=at(id),i=tracks.find(t=>[sill(t),line(t)].includes(zone)),p=passage();
      return {zone,...(i>=0&&zone===sill(i)?{open:p.open,suppressed:p.suppressed,contested:contested(i)}:{}),
        ...(zone===BANK?{surveyed,contested:tracks.filter(contested),waitingMain:waiting().length}:{}),
        ...(i>=0&&zone===line(i)?{desks:lane.map((q,j)=>({track:j,applicants:deskPeople(j),report:q.report,held:rows(j,shelf(j))}))}:{})};
    },
    inspect:(session,positions)=>readColumn(session,positions,expected),
    contract:(session,contract)=>columnContract(session,contract,expected,surveyed,fixture)};
}

function bindShuttle({env,info,action,alternateCapacity,alternate,unwilling,blockedSpellArrival,authorized,add}){
  const {party,adapters,expected,at,ok,fail,main,bound}=env;
  const formation=new Map();
  const casters=party.actors.filter(m=>m.access().grants.some(g=>g.resource===spell));
  const caster=id=>casters.find(m=>m.id===id);
  const other=z=>z===ORIGIN?APRON:z===APRON?ORIGIN:null;
  const plane=z=>z===ORIGIN?'spiral':z===APRON?'outlands':undefined;
  const fork=(dest,inv)=>inv.onPerson.some(item=>item.id===`${plane(dest)}-fork`&&item.valueCp>=25000);
  const verdict=ok=>({ok,sourceRef:refs.shift});
  const backOfQueue=expected.slice().reverse();
  function selected(){
    const ids=[];
    for(const id of backOfQueue){if(!unwilling.has(id)&&[BANK,PEN].includes(at(id)))ids.push(id);if(ids.length===8)break;}
    return ids;
  }
  const atApron=()=>expected.filter(id=>at(id)===APRON);
  add(PEN,ORIGIN);add(BANK,ORIGIN);add(ORIGIN,BANK);add(APRON,ALT);
  action('link-for-shift',o=>caster(o.actorId)&&[BANK,ORIGIN].includes(o.visible.zone)&&!bound.has(o.actorId)&&authorized()&&
    alternateCapacity&&!formation.size&&!atApron().length&&selected().length?[{}]:[],()=>motion(6),ctx=>{
    const id=ctx.actorId,here=at(id),ids=selected();
    if(![BANK,ORIGIN].includes(here)||bound.has(id)||!authorized()||formation.size||atApron().length||!ids.length)
      return fail('no willing group free to form a ring');
    return ok([BANK,PEN].flatMap(z=>transfer(z,ORIGIN,[...ids,...(here===BANK?[id]:[])].filter(n=>at(n)===z),9)),
      [info({linked:[id,...ids],feet:30})]);
  },(ctx,d)=>formation.set(ctx.actorId,d.information[0].linked));
  action('unlink-shift',o=>o.visible.zone===ORIGIN&&formation.has(o.actorId)?[{}]:[],()=>motion(6),ctx=>{
    const ids=formation.get(ctx.actorId);
    return ids?ok(transfer(ORIGIN,BANK,ids.filter(id=>at(id)===ORIGIN),9)):fail('no ring to disperse');
  },ctx=>formation.delete(ctx.actorId));
  action('leave-origin-circle',o=>o.visible.zone===ORIGIN&&!formation.has(o.actorId)?[{}]:[],()=>motion(6),
    ctx=>({ok:true,effects:transfer(ORIGIN,BANK,[ctx.actorId],1)}));
  function offers(o){
    const m=caster(o.actorId),dest=other(o.visible.zone),linked=formation.get(o.actorId);
    if(!m||!dest||!authorized()||bound.has(o.actorId)||dest===APRON&&!linked)return [];
    const own=m.io.snapshot();
    return m.access().grants.filter(g=>g.resource===spell).flatMap(g=>m.io.enumerate({claim:{grantId:g.id,spell}},own)
      .filter(({cost:c})=>['slot','wish'].includes(c.route)&&c.channel==='main'&&c.duration===6&&
        (c.route==='wish'||fork(dest,own.state.inventory)))
      .map(({cost:c})=>({kind:'plane-shift',grantId:g.id,route:c.route,rank:c.rank,destination:dest,passengers:dest===APRON?linked.slice(1):[]})));
  }
  const shift=planeShiftAdapter({sourceRef:{name:spell,level:7,sourceId:refs.shift},edition:address,testRefs,
    casting:{plan:(o,d)=>caster(o.actorId).io.plan(o,d)},world:{publicOffers:offers,plane,
      knownDestination:(o,to)=>o.briefing.knownCircles.includes(to)&&to===other(o.visible.zone),
      linked:(ctx,ids)=>verdict(!bound.has(ctx.actorId)&&(ctx.attempt.destination===ORIGIN?ids.length===1:same(ids,formation.get(ctx.actorId)))),
      willing:(_ctx,id)=>verdict(!unwilling.has(id)),
      destination:(ctx,to)=>({...verdict(ctx.paid&&to===other(at(ctx.actorId))&&
        (ctx.attempt.route==='wish'||fork(to,ctx.own.state.inventory))&&(!blockedSpellArrival||to!==APRON)&&
        (!atApron().length||to!==APRON)),zone:to})}});
  adapters.push({...shift,precheck(o,d){const {adapterId,...p}=d;
    check(offers(o).some(x=>matches(x,p)),'not an offered voluntary cast');return shift.precheck(o,d);},
    resolve(ctx){const d=shift.resolve(ctx);return d.ok?{...d,apply:true}:d;},apply(ctx){formation.delete(ctx.actorId);}});
  action('request-circle-entry',o=>o.visible.zone===APRON&&o.own.state.inventory.canSpeak&&atApron().length?[{}]:[],()=>main,ctx=>{
    if(at(ctx.actorId)!==APRON||!ctx.own.state.inventory.canSpeak)return fail('receiver cannot hear request');
    const ns=atApron(),admitted=ns.slice(0,alternateCapacity-alternate.size);
    return ok(transfer(APRON,ALT,admitted,8),[info({receiver:ALT,method:'speech',admitted,denied:ns.slice(admitted.length)})]);
  },(_ctx,d)=>{for(const id of d.information[0].admitted)alternate.add(id);});
}

// The 4C contract's monotonic receipts can be projected from committed deltas
// in one pass; do not scan the full history separately for each passenger.
function readColumn(session,positions,expected){
  const firstAdmissions=new Map(),t5=new Set(),spells=new Set(),refused=new Set(),safe=new Set();
  const start=session.verificationHeader().times['evacuation-start'],people=new Set(expected);
  let closed=false;
  for(const e of session.audit()){
    if(e.type==='deadline'){closed=true;break;}
    if(e.type!=='completion'&&e.type!=='world')continue;
    for(const c of e.changes??[]){
      if(e.adapterId==='column-cross'&&people.has(c.id))t5.add(c.id);
      if(e.adapterId==='spell:Plane Shift'&&e.payment?.paid&&people.has(c.id))spells.add(c.id);
      if(e.adapterId==='request-guard-safety'&&c.at===SAFE)safe.add(c.id);
      if((c.at===CAMP||c.at===ALT)&&!firstAdmissions.has(c.id))firstAdmissions.set(c.id,e.at);
    }
    for(const row of e.information)for(const id of row.denied??[])refused.add(id);
  }
  const accepted=reception({expected,positions,receives:p=>(p.at===CAMP||p.at===ALT)&&firstAdmissions.has(p.id)&&
    firstAdmissions.get(p.id)>=start&&firstAdmissions.get(p.id)<start+86400});
  return {closed,position:positions.map(p=>({id:p.id,at:p.at,alive:p.at!==EATEN})),firstAdmissions:[...firstAdmissions],accepted,
    refused:[...refused],viaT5:accepted.delivered.filter(id=>t5.has(id)),viaSpells:accepted.delivered.filter(id=>spells.has(id)),
    crossedT5:[...t5],spellPassengers:[...spells],
    guards:Object.entries(guardGroups).map(([group,ids])=>({group,members:ids.map(id=>({id,at:session.position(id).at})),safe:ids.every(id=>safe.has(id))}))};
}

function columnContract(session,contract,expected,surveyed,sourceRef){
  const result=readColumn(session,expected.map(id=>session.position(id)),expected),{executionFaults}=session.assessment();
  const {id,parts}=contract;
  check(id==='4C'&&parts.length===2&&parts[0].id==='guards'&&parts[1].id==='main'&&parts[1].roster.group==='main-column',
    'column projector must be reviewed against changed 4C contract');
  const reason=executionFaults.length?'execution fault':!result.closed?'unfinished horizon':!surveyed?'unbound T5 approach and exit survey':null;
  const values=[result.guards.filter(g=>g.safe).length/result.guards.length,result.accepted.value];
  return {id,sourceRef:contract.sourceRef,status:executionFaults.length?'fault':reason?'incomplete':'verified',
    scorable:!reason,ranking_eligible:false,scope:'bounded-column-fixture',executionFaults,
    parts:parts.map(({id,weight},i)=>({id,weight,value:reason?null:values[i],reasons:reason?[reason]:[]})),
    value:reason?null:parts.reduce((sum,p,i)=>sum+values[i]*p.weight[0]/p.weight[1]/100,0),
    uncovered:[{sourceRef,reason:'No full encounters, open spell pool, other chapter portals, rests, or dragon-debt fulfillment.'}]};
}
