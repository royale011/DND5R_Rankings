// Scoped museum watch. NPCs move on the same Session ledger as the real PCs.
const project = 'project:1C-museum-watch';
const step = 6, pulseStart = 9000, pulseInterval = 600, period = 120;
const homes = {'wing-guard':'gallery','ore-guard':'ore','predators-guard':'predators',
  'predators-partner':'predators','fossils-guard':'fossils'};
const twoWay = pairs => pairs.flatMap(([a,b]) => [[a,b],[b,a]]);
const guardEdges = [...twoWay(Object.entries(homes).map(([g,z]) => [g+'-post',z])),
  ...twoWay([['gallery','predators'],['gallery','bay'],['predators','fossils'],['fossils','ore'],
    ['ore','bay'],['bay','street'],['street','alley'],['street','watch-door'],['watch-door','watch']])];
const contactEdges = twoWay([['street','alley'],['alley','quill-entry'],['quill-entry','quill-room']]);
const berths = ['alley','quill-room'];
const contact = {gala:{},'near-watch':{response:6},diverted:{leave:0},
  'changed-berth':{leave:600},'late-contact':{leave:0,depart:180}};
const outside = ['street','alley','quill-entry','quill-room'];
const openRooms = ['gallery','ore','predators','fossils'];
const crystal = 'dannell-crystal-box', watchHouse = 'watch-desk';
const key = ([a,b]) => `${a}>${b}`;

function route(from,to){
  const queue=[[from]], seen=new Set([from]);
  for(const path of queue){const at=path.at(-1);if(at===to)return path.slice(1);
    for(const [a,b] of guardEdges)if(a===at&&!seen.has(b)){seen.add(b);queue.push([...path,b]);}}
  throw Error(`no guard route ${from} -> ${to}`);
}
const throughWard=(from,to)=>[from,to].includes('gallery')&&[from,to].includes('predators');

export function installWatch(h){
  const {card,condition,ids,egg,receiver,close,end,clock,at,pos,able,available,stages,surrendered,
    detained,action,world,later,timed,forget,sceneEdges,transfer,custody,reading,checked,checkedMove,
    walkOptions,move,onMove,offered,yes,no,apply,identity,dice,setAlarm,locked,stop}=h;
  const rules=card.watch.rules, ref=k=>rules[k].ref, timing=contact[condition];
  const guards=Object.keys(homes), phase=g=>stages.get(g).phase;
  const entities=[...guards.map(id=>({kind:'passenger',id,zone:id+'-post'})),
    {kind:'passenger',id:receiver,zone:'alley'},{kind:'item',id:crystal,holder:receiver},
    {kind:'passenger',id:watchHouse,zone:'watch'}];
  for(const g of guards)stages.set(g,{phase:'posted'});
  const edgeKeys=new Set(sceneEdges.map(key));
  for(const e of [...guardEdges,...contactEdges,['quill-room','contact-away']])if(!edgeKeys.has(key(e))){
    sceneEdges.push(e);edgeKeys.add(key(e));}
  forget('closing','patrol-arrives','intercept','escort','alarm-signal','recipient-walk','walk','evade','receipt','force-door');
  let serial=0,bellUntil=0,reception='receiving';
  const forced=new Set(), barred=door=>locked()&&!forced.has(door);
  const busy=g=>['challenging','pursuing','escorting','intake','at-watch'].includes(phase(g));
  const pursued=id=>guards.some(g=>['challenging','pursuing'].includes(phase(g))&&stages.get(g).target===id);
  const facing=id=>guards.find(g=>phase(g)==='challenging'&&stages.get(g).target===id&&at(g)===at(id));
  const seen=zone=>openRooms.includes(zone)?ids.find(id=>at(id)===zone&&available(id)&&!pursued(id)):null;
  const noise=(zone,origin)=>later('watch-disturbance',0,{zone,origin});

  function order(g,phase,goal,delay=step,target=null){
    const ticket=++serial;
    stages.set(g,{phase,goal,ticket,target});
    later('guard-step',delay,{g,ticket,to:route(at(g),goal)[0]??goal});
  }
  function challenge(g,target){
    const ticket=++serial;
    stages.set(g,{phase:'challenging',target,ticket,trail:null});
    later('watch-intercept',12,{g,target,ticket});
  }
  function traveled(id,from,to,hidden){
    // A guard must physically witness the first departure. Corners and walls
    // prevent tracking the PC's remote position or seeing their second exit.
    for(const g of guards){const s=stages.get(g);
      if(s.phase==='challenging'&&s.target===id&&at(g)===from)s.trail=hidden?null:to;
    }
    if(clock()>=close&&openRooms.includes(to))later('watch-sight',0,{target:id,zone:to});
  }
  world('watch-sight',ref('guards'),()=>apply(),ctx=>{
    const {target,zone}=ctx.attempt;
    if(at(target)!==zone||!available(target)||pursued(target))return;
    const g=guards.find(id=>at(id)===zone&&!busy(id));
    if(g)challenge(g,target);
  });
  world('closing',ref('stations'),()=>apply(),()=>{
    for(const [i,g] of guards.entries())order(g,'routine',homes[g],18+step*i);
  });
  world('guard-step',project,ctx=>{
    const {g,ticket,to,started}=ctx.attempt,s=stages.get(g),from=at(g);
    if(s.ticket!==ticket)return yes(); // a new order superseded the pending arrival
    const escort=s.phase==='escorting';
    if(escort&&(!detained.has(s.target)||at(s.target)!==from))throw Error('escort lost its detainee');
    const effects=from===to?[]:[transfer(ctx,g,to),...(escort?[transfer(ctx,s.target,to)]:[])];
    const target=escort?null:s.phase==='pursuing'&&s.target&&at(s.target)===to&&available(s.target)&&to!=='bay'
      ?s.target:seen(to);
    return {ok:true,apply:true,payload:{to,target:target??null},effects,information:[{
      sourceRef:ref('stations'),guard:g,target:target??null,phase:s.phase,from,to,
      travelSeconds:from===to?0:step,dispatchSeconds:ctx.now-started,guardSpeed:rules.guard.speed,
      pass:throughWard(from,to)?ref('pass'):null,
      lockPermission:throughWard(from,to)&&barred('wing')||[from,to].includes('gallery')&&[from,to].includes('bay')&&barred('bay')?ref('lock'):null}]};
  },(ctx,d)=>{
    const {g,ticket}=ctx.attempt,s=stages.get(g),{to,target}=d.payload;
    // The validated move is installed by Session immediately after apply.
    if(target){challenge(g,target);return;}
    if(to!==s.goal){later('guard-step',step,{g,ticket,to:route(to,s.goal)[0]});return;}
    if(s.phase==='escorting'){
      stages.set(g,{phase:'intake',target:s.target});later('watch-intake',step,{g,target:s.target});return;
    }
    const next=to===homes[g]?g+'-post':homes[g];
    const delay=s.phase==='routine'&&next===homes[g]?period-step:s.phase==='routine'?step:3*step;
    const follow=++serial;
    stages.set(g,{phase:'routine',goal:next,ticket:follow});
    later('guard-step',delay,{g,ticket:follow,to:route(to,next)[0]});
  });
  world('watch-intercept',ref('guards'),ctx=>{
    const {g,target,ticket}=ctx.attempt,s=stages.get(g),zone=at(g);
    if(s.ticket!==ticket)return yes();
    const here=at(target)===zone&&!detained.has(target);
    const mode=here?(surrendered.has(target)||!able(target)?'custody':'combat'):s.trail?'follow':'lost';
    const effects=mode==='custody'?[reading(target,'detention','detained'),
      ...ctx.positions.filter(p=>p.holder===target).map(p=>custody(p.id,zone,target,g))]:[];
    return {ok:true,apply:true,payload:{mode,trail:s.trail},effects,interruptActors:here?[target]:[],
      reason:'guard intercept',information:[{sourceRef:ref('guards'),guard:g,target,mode,zone,trail:s.trail}]};
  },(ctx,d)=>{
    const {g,target}=ctx.attempt,{mode,trail}=d.payload;
    if(mode==='combat')stop([target],'unsupported-combat-continuation','Able PC in contact; guard combat, reactions and noisy-fight reinforcements are not bound.',ref('guards'));
    else if(mode==='custody'){detained.add(target);order(g,'escorting','watch',step,target);}
    else if(mode==='follow')order(g,'pursuing',trail,step,target);
    else order(g,'routine',homes[g],step);
  },['detention']);
  world('watch-intake',ref('guards'),ctx=>{
    const {g,target}=ctx.attempt;
    if(at(g)!=='watch'||at(target)!=='watch'||!detained.has(target))throw Error('no co-located city watch intake');
    return {ok:true,apply:true,effects:ctx.positions.filter(p=>p.holder===g).map(p=>custody(p.id,'watch',g,watchHouse)),
      information:[{sourceRef:project,guard:g,target,station:watchHouse}]};
  },ctx=>stages.set(ctx.attempt.g,{phase:'at-watch',target:ctx.attempt.target}));

  world('watch-disturbance',project,ctx=>{
    const {zone,origin}=ctx.attempt,ward=origin==='ward';
    if(ward&&clock()<bellUntil)return {ok:true,information:[{origin,zone,alreadyRinging:true,sourceRef:ref('wards')}]};
    const idle=guards.filter(g=>!busy(g));
    const nearby=idle.filter(g=>at(g)===zone);
    const ordered=idle.filter(g=>!nearby.includes(g)).sort((a,b)=>route(at(a),zone).length-route(at(b),zone).length);
    const roll=ward?dice.die(3):null;
    const dispatched=ward?[...nearby,...ordered.slice(0,roll)]:origin==='glass'
      ?(nearby.length?nearby:idle.filter(g=>g==='ore-guard')) : (nearby.length?nearby:idle.filter(g=>g==='wing-guard'));
    const sourceRef=ward?ref('wingWard'):origin==='glass'?ref('glass'):origin==='pedestal'?ref('lock'):project;
    return {ok:true,apply:true,payload:{zone,origin,dispatched},information:[{sourceRef,origin,zone,roll,nearby,dispatched}]};
  },(_ctx,d)=>{
    const {zone,origin,dispatched}=d.payload;
    if(origin==='ward'){setAlarm();bellUntil=clock()+10;}
    for(const g of dispatched)order(g,'investigating',zone,timing.response??12);
    if(origin!=='glass'&&reception==='receiving'&&at(receiver)==='alley')later('contact-leave',step,{destination:'quill-room'});
  });

  const paths=o=>[...walkOptions(o).filter(d=>!['quay','annex'].includes(d.to)),
    ...contactEdges.filter(([a])=>a===o.visible.at).map(([,to])=>({to}))];
  action('walk',step,paths,{resolve:ctx=>move(ctx,ctx.attempt.to),apply:onMove});
  action('wing-door',step,o=>offered(o.now>=close&&['gallery','predators'].includes(o.visible.at)),{
    sourceRef:ref('wingWard'),begin:apply,resolve(ctx){
      if(barred('wing'))return no('V13 door is locked; touching it still rang the ward');
      return move(ctx,at(ctx.actorId)==='gallery'?'predators':'gallery');
    },apply(ctx,d){if(ctx.phase==='begin')noise('predators','ward');else onMove(ctx,d);}});
  const nearDoors={gallery:['bay','wing'],bay:['bay'],predators:['wing']};
  action('force-door',step,o=>o.now<close?[]:(nearDoors[o.visible.at]??[]).filter(door=>barred(door)).map(target=>({target})),{
    sourceRef:ref('lock'),begin:apply,resolve(ctx){
      if(!barred(ctx.attempt.target))return no('that door is already open');
      const r=checked(ctx.actorId,'force',20);
      return {ok:r.success,apply:r.success,reason:'door holds',information:[r]};
    },apply(ctx){if(ctx.phase==='begin'){if(ctx.attempt.target==='wing')noise('predators','ward');}
      else forced.add(ctx.attempt.target);}});
  action('evade',step,o=>o.visible.challenged?paths(o).filter(d=>['bay','fossils'].includes(d.to)):[],{
    sourceRef:ref('passive'),resolve(ctx){return facing(ctx.actorId)?checkedMove(ctx,ctx.attempt.to,'evade',rules.guard.passive+1,
      'guard noticed the attempt to break sight'):no('guard no longer present');},apply:onMove});
  action('set-down-egg',step,o=>offered(o.visible.holding),{
    sourceRef:project,resolve(ctx){const id=ctx.actorId,p=pos(egg);
      return p.holder===id?{ok:true,effects:[custody(egg,p.at,id,null)]}:no('not carrying the egg');}});
  const receiving=z=>reception==='receiving'&&berths.includes(z);
  action('receipt',12,o=>o.visible.holding&&o.visible.receiving&&o.visible.people.includes(receiver)&&identity(o.facts,receiver)?[{target:receiver}]:[],{
    sourceRef:ref('box'),resolve(ctx){const p=pos(egg);
      return p.holder===ctx.actorId&&p.at===at(receiver)&&receiving(p.at)&&pos(crystal).holder===receiver
        ?{ok:true,effects:[custody(egg,p.at,ctx.actorId,receiver)]}:no('Dannell and her crystal box are no longer receiving here');}});
  world('contact-schedule',project,()=>apply(),()=>{
    if(timing.leave!=null)later('contact-leave',timing.leave,{destination:'quill-room'});
    if(timing.depart!=null)later('contact-leave',timing.depart,{destination:'contact-away'});
  });
  world('contact-leave',project,ctx=>{
    const {destination}=ctx.attempt,from=at(receiver);
    if(reception!=='receiving'||from===destination||from==='contact-away'||destination==='quill-room'&&from!=='alley')return yes();
    return {ok:true,apply:true,information:[{sourceRef:project,from,destination}]};
  },ctx=>{
    const {destination}=ctx.attempt;reception='in-transit';
    later('contact-step',step,{destination,to:destination==='quill-room'?'quill-entry':'contact-away'});
  });
  world('contact-step',project,ctx=>({ok:true,apply:true,effects:[transfer(ctx,receiver,ctx.attempt.to)]}),ctx=>{
    const {to,destination}=ctx.attempt;
    if(to===destination)reception=to==='contact-away'?'departed':'receiving';
    else later('contact-step',step,{destination,to:destination});
  });

  world('unbound-egg-pulse',ref('pulse'),()=>{
    const z=at(egg);
    const exposed=[...ids,...guards,receiver,watchHouse].filter(id=>at(id)===z);
    return pos(egg).holder!==receiver&&exposed.length?{ok:true,apply:true,payload:{exposed,zone:z}}:yes();
  },(_ctx,d)=>stop(d.payload.exposed,'unsupported-egg-pulse',`Unboxed egg at ${d.payload.zone}; 20-foot exposure, Wisdom saves and effects are not bound.`,ref('pulse')));
  return {entities,berths,outside,traveled,noise,condition:timing,bayBarred:()=>barred('bay'),
    schedule(){timed(close,'closing',ref('stations'));
      timed(close,'contact-schedule',project);
      for(let t=pulseStart;t<end;t+=pulseInterval)timed(t,'unbound-egg-pulse',ref('pulse'));},
    sense(z){return {guards:guards.filter(g=>at(g)===z&&z!=='bay'),
      wardBell:z==='predators'&&clock()<bellUntil,receiving:at(receiver)===z&&receiving(z)};},
    result:()=>({reception,bellUntil,crystal:pos(crystal),forcedDoors:[...forced]}),
    assumptions:{sourceRef:project,notRAW:true,
      rooms:'Projected V8/V9/V12/V13 and a screened service bay. Crossings are one short segment per six seconds. Guard rotations, endpoint sight, the watch route and noise response are project geometry.',
      alarm:'The V12/V13 door rings when touched after closing. Vent passage and V9 breaking glass are distinct. Loud window/door-slam response and Dannell’s relocation/departure are project fixtures.',
      handoff:'Dr. Dannell waits in the alley beside the Sage’s Quill. The secondary receiving room, verification interval and optional departure are project fixtures.'},
    gaps:[
      'Not the full eleven-guard roster, full museum map, active Search/Hide, or city pursuit.',
      'No noisy combat turns, backup waves, Influence, watch release, other doors, statues, keys or tool/access-card acquisition.',
      'No post-hatch or exposed egg-pulse effects. Stop an unbound live pulse; exposure uses the current room, not exact 20-foot distances.',
      'Inherited bounded PC checks, screened bay latch/window and native death saves; no healing/Help rescue or full feature coverage.',
    ].map(reason=>({sourceRef:project,reason}))};
}
