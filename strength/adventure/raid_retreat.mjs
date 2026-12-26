// Local turns on the existing Sanctuary Session: one roster, clock and objective contract.
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {basename} from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';

const need=(ok,reason)=>{if(!ok)throw Error(reason);};
const read=p=>readFileSync(new URL(p,import.meta.url));
const sha=b=>createHash('sha256').update(b).digest('hex');
function manifest(path,address){
  const bytes=read(path+'manifest.json');need(sha(bytes)===address,'changed addressed dependency');
  return JSON.parse(bytes);
}
const address=basename(fileURLToPath(new URL('./',import.meta.url)));
for(const [file,pin] of Object.entries(manifest('./',address)))need(sha(read(file))===pin,'changed '+file);
const binding=JSON.parse(read('retreat.json'));
for(const id of [binding.parent,binding.native])need(/^[a-f0-9]{64}$/.test(id),'invalid dependency address');
const base=`../${binding.parent}/`,native=`../${binding.native}/`;
const pm=manifest(base,binding.parent),nm=manifest(native,binding.native);
const raidBinding=read(base+'binding.json');
need(sha(raidBinding)===pm['binding.json']&&JSON.parse(raidBinding).native===binding.native,'different source party');
const heal=binding.healing;
need(nm[heal.path]===heal.sha256&&sha(read(native+heal.path))===heal.sha256,'changed source turn lifetime');
const {openRaid}=await import(new URL(base+'raid.mjs',import.meta.url));
const {endTurn}=await import(new URL(native+heal.path,import.meta.url));
const {chooseRetreat}=await import('./raid_retreat_policy.mjs');
const {monsters,rules,sanctuary}=binding.evidence;
const REF='project:1D-guarded-retreat-v1', RESCUE=sanctuary.ref+'/entries/3', ROUND=6, PRIEST='eadyan';
const kinds={A:[['Dragonclaw',1],['Cultist',2],['Kobold',6]],B:[['Cultist',3],['Kobold',10],['Ambush Drake',2]],
  C:[['Cultist',4],['Kobold',4]],D:[['Cultist',2]]};
const pairs=[['front','threshold',5],['threshold','temple',5],['temple','priest-alcove',5],['rear','lure',30],
  ['rear','blockade-entry',30],['west-tail','west-lane',30],['west-lane','rear',30],['rear','east-lane',30],['east-lane','east-exit',30]];
const playerZones=new Set(['approach','rear','temple','threshold','road30','road60','gate','shelter']);
const offLane=new Set(['lure','blockade-entry','west-tail','west-lane','east-lane','east-exit']);
const movement=new Set(['walk','stand']);
const pcActions=new Set(['rear-diversion','request-unbar','request-relay','front-diversion','report','walk','dash','dodge','disengage','stand','brace-rear','unbrace-rear','unarmed']);
const life=a=>({hp:a.hp,temp:a.temp,stable:a.stable,dead:a.dead,failures:a.failures,successes:a.successes,prone:!!a.prone});
const awake=a=>!a.dead&&a.hp>0&&!a.away;
const ready=a=>awake(a)&&!a.incapacitated&&!a.special.incapacitated;
const seen=(subject,field,value)=>({kind:'observed',subject,field,value});
const done=(effects=[],payload={})=>({ok:true,apply:true,effects,payload});

export function openGuardedRetreat({patrolRearAt=48,secondDelay=6,...options}={}){
  need(Number.isSafeInteger(patrolRearAt)&&patrolRearAt>=0&&patrolRearAt<=180&&patrolRearAt%ROUND===0,'patrol phase must be a round boundary');
  const enemies=[],records=[],civilians=new Map(),dodging=new Set(),heardOrders=new Set();
  let turn=null,cursor=0,round=1,braced=false,unbarred=false,called=false,instructed=false,relayed=false,api;
  function log(kind,detail){const at=api.clock();records.push({at,round:Math.floor(at/ROUND)+1,kind,...detail});}
  function extend(context){
    api=context;
    const {ids,batches,at,clock,member,move,action,world,later,edges,day,doors,rearUntil}=context;
    for(const id of batches)civilians.set(id,Array.from({length:10},(_,i)=>({id:`${id}-${i+1}`,hp:monsters.Commoner.hp})));
    for(const [group,types] of Object.entries(kinds))for(const [name,count] of types)for(let i=0;i<count;i++){
      const number=enemies.filter(e=>e.group===group).length;
      enemies.push({id:`${group}-${number+1}`,group,name,model:monsters[name],hp:monsters[name].hp,
        start:{A:'front',B:number<7?'west-lane':'west-tail',C:'rear',D:'blockade-entry'}[group],react:true,press:false});
    }
    const actor=id=>member(id).actor, foe=id=>enemies.find(e=>e.id===id);
    const here=(zone,group)=>enemies.filter(e=>e.hp>0&&at(e.id)===zone&&(!group||e.group===group));
    const alive=id=>civilians.get(id).filter(c=>c.hp>0);
    const adjacent=(from,to)=>edges.find(e=>e.from===from&&e.to===to);
    const rearOpen=()=>unbarred&&!braced;
    function gateOpen(from,to){
      const is=(a,b)=>(from===a&&to===b)||(from===b&&to===a);
      if(is('rear','temple'))return rearOpen();
      if(is('front','threshold'))return doors().breached;
      if(is('temple','priest-alcove'))return false;
      return true;
    }
    // Cells are bands of local melee reach. Seeing across the 15 ft rear
    // approach does not give melee reach; longer smoke lines are occluded.
    const reach=(from,to)=>from===to||!!(adjacent(from,to)?.feet===5&&gateOpen(from,to)&&!['shelter','gate'].includes(from)&&!['shelter','gate'].includes(to));
    const screen=()=>ids.find(id=>at(id)==='threshold'&&ready(actor(id))&&!actor(id).prone);
    const guardedPass=()=>!here('rear','D').length;
    const pace=a=>Math.max(0,a.p.speed-5*a.exhaust);
    const rearQuiet=()=>!here('rear').length;
    const targeted=(e,z)=>e.hp>0&&reach(at(e.id),z)&&!offLane.has(at(e.id));
    const inside=()=>batches.some(id=>at(id)==='temple'&&alive(id).length);
    const priestHere=()=>at(PRIEST)==='temple';
    function attackRoll(d,bonus,ac,adv=false,dis=false){
      const first=d.die(20),faces=adv!==dis?[first,d.die(20)]:[first];
      const face=adv&&!dis?Math.max(...faces):dis&&!adv?Math.min(...faces):first;
      return {face,faces,bonus,ac,adv,dis,hit:face===20||face!==1&&face+bonus>=ac};
    }
    function strike(e,target,victim,reaction=false,fanatic=false){
      const m=e.model,a=victim?null:actor(target),z=at(target),pack=m.pack&&enemies.some(other=>other!==e&&targeted(other,z));
      const q=attackRoll(day().r,m.hit,victim?monsters.Commoner.ac:a.p.ac,!!(pack||a?.prone||a?.hp===0),
        !!(a&&dodging.has(target)&&ready(a)&&pace(a)>0));
      const critical=q.hit&&(q.face===20||a?.hp===0),mult=critical?2:1;
      const extra=q.hit&&e.name==='Dragonclaw'&&q.adv&&!q.dis&&!fanatic;
      const raw=q.hit?day().r.sum(m.dice[0]*mult,m.dice[1])+m.dice[2]+(extra?day().r.sum(2*mult,6):0):0;
      return {attacker:e.id,action:m.attack,sourceRef:m.ref,target,victim:victim?.id??null,reaction,critical,raw,extra,...q};
    }
    function civilianDamage(batch,c,amount){
      c.hp=Math.max(0,c.hp-amount);
      if(c.hp===0)c.fell={at:clock(),zone:at(batch)};
    }
    function harm(plan){
      if(plan.reaction)foe(plan.attacker).react=false;
      const a=plan.victim?null:actor(plan.target),c=plan.victim?alive(plan.target).find(v=>v.id===plan.victim):null;
      const before=a?life(a):c.hp;
      if(a&&plan.raw){a.hit(plan.raw,day().r,false,{critical:plan.critical});if(a.hp===0){a.prone=true;dodging.delete(plan.target);}}
      if(c&&plan.raw)civilianDamage(plan.target,c,plan.raw);
      log('strike',{...plan,before,after:a?life(a):c.hp});
    }
    const routeChoke=(from,to)=>from==='rear'&&to==='road30'||from==='road30'&&to==='rear';
    const walkCost=(id,to)=>adjacent(at(id),to).feet*(actor(id).prone?2:1);
    function exits(o){
      const from=o.visible.at,id=o.actorId;
      return edges.filter(e=>e.from===from&&playerZones.has(e.to)&&gateOpen(from,e.to)&&
        !(from==='rear'&&routeChoke(from,e.to)&&!guardedPass())&&
        !(e.to==='threshold'&&(here('threshold').length||screen()))&&walkCost(id,e.to)<=turn?.feet).map(e=>({to:e.to}));
    }
    function simple(id,gate,apply,ref=rules.turn.ref,channel='main',effects=()=>[seen(turn.id,'action',id)]){
      action(id,o=>gate(o)?[{}]:[],()=>({channel,duration:0}),()=>done(effects()),apply,ref);
    }
    simple('dash',()=>true,()=>{turn.feet+=pace(actor(turn.id));},rules.dash.ref);
    simple('dodge',()=>true,()=>{dodging.add(turn.id);},rules.dodge.ref);
    simple('disengage',()=>true,()=>{turn.safeStep=true;},rules.disengage.ref);
    simple('stand',o=>actor(o.actorId).prone&&pace(actor(o.actorId))>0&&turn?.feet>=Math.floor(pace(actor(o.actorId))/2),()=>{
      const a=actor(turn.id);turn.feet-=Math.floor(pace(a)/2);a.prone=false;
    },rules.prone.ref,'movement');
    simple('brace-rear',o=>o.visible.at==='rear'&&rearOpen(),()=>{braced=true;},RESCUE,'main',()=>[seen('rear','door','braced')]);
    simple('unbrace-rear',o=>o.visible.at==='rear'&&braced,()=>{braced=false;},rules.utilize.ref,'main',()=>[seen('rear','door','open')]);
    simple('request-unbar',o=>o.visible.at==='rear'&&!called&&rearQuiet(),()=>{called=true;},RESCUE);
    simple('request-relay',o=>o.visible.at==='temple'&&priestHere()&&!instructed,()=>{instructed=true;},RESCUE);
    action('walk',exits,()=>({channel:'movement',duration:0}),ctx=>done([],ctx.attempt),({actorId:id},d)=>{
      const to=d.payload.to;turn.feet-=walkCost(id,to);later(clock(),'retreat-leave',{id,to});
    },rules.turn.ref);
    // A reaction happens at the departure cell, before any actual transfer.
    world('retreat-leave',ctx=>done([],ctx.attempt),(ctx,d)=>{
      const {id,to}=d.payload,from=at(id);
      if(routeChoke(from,to)&&!guardedPass()){log('blocked-step',{id,from,to});return;}
      if(!turn.safeStep)for(const e of enemies){
        if(!ready(actor(id)))break;
        if(e.react&&targeted(e,from)&&!reach(at(e.id),to))harm(strike(e,id,null,true));
      }
      if(ready(actor(id)))later(ctx.now,'retreat-enter',{id,to});
    });
    world('retreat-enter',ctx=>({ok:true,effects:[move(ctx.positions,ctx.attempt.id,ctx.attempt.to)]}));
    action('unarmed',o=>o.visible.foes.filter(e=>targeted(foe(e.id),o.visible.at)).map(e=>({target:e.id})),()=>({channel:'main'}),ctx=>{
      const a=actor(ctx.actorId),e=foe(ctx.attempt.target),d=day().rd[a.sccIndex];
      const q=attackRoll(d,a.p.stat[0]+a.p.pb-2*a.exhaust,e.model.ac,false,!!a.prone);
      const raw=q.hit?Math.max(0,1+a.p.stat[0]):0;
      return {...done([],{id:e.id,raw,q}),information:[{sourceRef:rules.unarmed.ref,...q,raw}]};
    },(ctx,d)=>{
      const e=foe(d.payload.id),before=e.hp;e.hp=Math.max(0,e.hp-d.payload.raw);e.press=true;
      log('unarmed',{id:ctx.actorId,target:e.id,before,after:e.hp,raw:d.payload.raw,...d.payload.q});
    },rules.unarmed.ref);
    function destination(e){
      const z=at(e.id);
      if(e.group==='B'&&clock()>=patrolRearAt)return {'west-tail':'west-lane','west-lane':'rear',rear:'east-lane','east-lane':'east-exit'}[z];
      if(e.group==='C')return clock()<rearUntil()&&z==='rear'?'lure':clock()>=rearUntil()&&z==='lure'?'rear':null;
      if(e.group!=='A'||!doors().breached)return null;
      if(z==='front'&&!screen())return 'threshold';
      if(z==='threshold'&&!screen())return 'temple';
      if(z==='temple'&&rearOpen()&&!inside()&&!ids.some(id=>at(id)==='temple'&&ready(actor(id))))return 'rear';
      return null;
    }
    world('retreat-blockade',ctx=>{
      const arriving=enemies.filter(e=>e.group==='D');
      return done(arriving.map(e=>move(ctx.positions,e.id,'rear')),{ids:arriving.map(e=>e.id)});
    },(_ctx,d)=>{for(const id of d.payload.ids)log('blockade-entry',{id,from:'blockade-entry',to:'rear'});});
    world('retreat-foe-move',ctx=>{
      const e=foe(ctx.attempt.id),z=at(e.id),to=destination(e);
      if(!to)return done();
      const edge=adjacent(z,to);need(edge&&edge.feet<=e.model.speed&&gateOpen(z,to),'unbound hostile step');
      return done([move(ctx.positions,e.id,to)],{to,from:z,feet:edge.feet});
    },(ctx,d)=>{const e=foe(ctx.attempt.id);e.react=true;if(d.payload.to)log('hostile-step',{id:e.id,...d.payload});});
    world('retreat-foe-act',ctx=>{
      const e=foe(ctx.attempt.id),z=at(e.id);
      if((e.group==='A'&&!doors().breached)||!targeted(e,z))return done();
      const guard=e.group==='A'&&screen(),villagers=batches.find(id=>at(id)===z&&alive(id).length);
      const hunts=e.group==='A'&&e.name==='Kobold'&&z==='temple'&&villagers;
      if(hunts&&!guard&&!e.press)return done([],{kill:{batch:villagers,id:alive(villagers)[0].id}});
      const targets=ids.filter(id=>awake(actor(id))&&reach(z,at(id)));
      const victim=guard&&targets.includes(guard)?guard:(targets.find(id=>ready(actor(id)))??targets[0]);
      if(victim)return done([],{target:victim});
      if(e.name==='Dragonclaw'&&z==='temple'&&braced){const face=day().r.die(20),total=face+e.model.strength;
        return done(total>=13?[seen('rear','door','open')]:[],{force:{face,total,dc:13}});}
      return done([],villagers&&!hunts?{civilian:villagers}:{});
    },(ctx,d)=>{
      const e=foe(ctx.attempt.id),{kill,target,civilian,force}=d.payload;e.press=false;
      if(kill){const c=alive(kill.batch).find(v=>v.id===kill.id);civilianDamage(kill.batch,c,c.hp);log('civilian-killed',{...kill,attacker:e.id,sourceRef:RESCUE});}
      if(force){if(force.total>=force.dc)braced=false;log('force-door',{id:e.id,...force,opened:!braced});}
      let fanatic=false;
      for(let i=0;(target||civilian)&&i<(e.name==='Dragonclaw'?2:1);i++){
        const id=target&&(i===0||awake(actor(target))?target:ids.find(other=>awake(actor(other))&&reach(at(e.id),at(other)))??target);
        const v=civilian&&alive(civilian)[0];if((!id&&!v)||(id&&actor(id).dead))break;
        const plan=strike(e,id||civilian,v,false,fanatic);harm(plan);fanatic||=plan.extra;
      }
    });
    // Requests are PCs' actions. Only the priest can act on them. His relay
    // starts each batch's inherited Dash/step schedule, not a transfer or receipt.
    world('retreat-priest',ctx=>{
      if(!priestHere())return done();
      if(enemies.some(e=>targeted(e,'temple')))return done([move(ctx.positions,PRIEST,'priest-alcove')],{act:'withdraw'});
      if(called&&!unbarred&&rearQuiet())return done([seen('rear','door','open')],{act:'unbar'});
      if(instructed&&!relayed)return done([move(ctx.positions,PRIEST,'priest-alcove'),seen('priest','orders','relayed')],{act:'relay'});
      return done();
    },(ctx,d)=>{
      const {act}=d.payload;if(!act)return;
      if(act==='unbar')unbarred=true;
      if(act==='relay'){
        relayed=true;
        for(const id of ids)if(awake(actor(id))&&reach('temple',at(id)))heardOrders.add(id);
        batches.forEach((batch,i)=>later(ctx.now+i*secondDelay,'retreat-release-batch',{batch}));
      }
      log('ally-action',{id:PRIEST,action:act,sourceRef:RESCUE});
    });
    world('retreat-release-batch',ctx=>done([],ctx.attempt),(ctx,d)=>{
      const {batch}=d.payload;
      if(!alive(batch).length)return;
      later(ctx.now,'batch-dash',{batch});
      later(ctx.now+1,'batch-step',{batch,to:'rear'});
    });
    world('retreat-owner-start',ctx=>done([],ctx.attempt),(ctx,d)=>{
      const {id}=d.payload,a=actor(id);dodging.delete(id);
      if(a.hp===0&&!a.dead){
        a.prone=true;
        if(!a.stable){const before=life(a);a.deathSave(day().rd[a.sccIndex]);log('death-save',{id,before,after:life(a),sourceRef:rules.life.ref});}
      }
      if(!a.dead)a.round();
      turn={id,feet:ready(a)?pace(a):0,main:false,safeStep:false};
    });
    world('retreat-owner-end',()=>done(),()=>{const a=actor(turn.id);if(a.special.onTurn)endTurn(a);turn=null;});
    return {pairs,entities:[{id:PRIEST,kind:'passenger',zone:'temple'},...enemies.map(e=>({id:e.id,kind:'passenger',zone:e.start}))],timing:{duration:0},
      permits(id,o){return pcActions.has(id)&&turn?.id===o.actorId&&ready(actor(o.actorId))&&
        (movement.has(id)||!turn.main)&&!(id==='front-diversion'&&doors().breached);},
      spend(id){if(!movement.has(id))turn.main=true;},
      rearQuiet,blocked:()=>!guardedPass(),empty:id=>!alive(id).length,
      batchCanStep(_id,from,to){return from==='temple'?gateOpen(from,to)&&rearQuiet():from!=='rear'||rearQuiet();},
      receipt:id=>({survivors:alive(id).map(c=>c.id)}),
      sense(id,z){
        const seesInterior=z==='temple'||z==='threshold'||(z==='rear'&&rearOpen());
        const visible=e=>targeted(e,z)||(z==='approach'&&e.hp>0&&at(e.id)==='rear');
        return {foes:enemies.filter(visible).map(e=>({id:e.id,name:e.name,group:e.group,at:at(e.id)})),
          ...(['approach','rear','temple'].includes(z)&&{rearDoorOpen:rearOpen()}),
          ...(['rear','temple'].includes(z)&&{rearBraced:braced}),
          ...(seesInterior&&{villagersInside:inside()}),
          ...(['rear','temple'].includes(z)&&{orders:(instructed&&seesInterior)||heardOrders.has(id)}),
          ...(z==='rear'&&{interiorOccupied:seesInterior&&ids.some(i=>at(i)==='temple'),
            villagersOut:seesInterior?!inside():null,
            villagersPast:seesInterior?batches.every(b=>!alive(b).length||!['temple','rear'].includes(at(b))):null}),
          ...(turn?.id===id&&{feet:turn.feet,mainAvailable:!turn.main,disengaged:turn.safeStep})};
      },
      rules:{battle:'Fixed initiative for the four PCs, priest and local enemies. Each batch has its own timed Dash cadence.',
        clock:'World events at a boundary come before that round’s turns. Steps cost feet; one Dash uses the main action.',
        diversion:'Project DC 13. Group C moves to and from the lure on its own turns; only an intact ram position can be delayed.',
        priest:'Eadyan takes his own action to unbar and then to relay orders; under immediate threat he withdraws into the side alcove.',
        report:'Only a capable speaker at the admitted side can report; a departure there at the same instant comes first.'},
      limits:['Selected mundane route: no recovery rest window, spells, class extra actions, gear effects, grapple/carry, direct Persuasion, PC opportunity attacks, ranged/surprise tactics, alternate exits or whole-book simulation. See raid_retreat.md.']};
  }
  extend.sourceRef=REF;
  const trial=openRaid({...options,secondDelay},extend),s=trial.session,basePlayer=trial.player;
  const {ids,day,clock,member,at,missing,drain,end,rearBlockAt,doors,rearUntil}=api;
  const rollGroup=new Map();
  const order=[...ids.map(id=>{const a=member(id).actor,d=day().rd[a.sccIndex],faces=[d.die(20)];if(a.incapacitated||a.special.incapacitated||a.hp===0)faces.push(d.die(20));
    return {id,pc:true,initiative:Math.min(...faces)+a.p.stat[1]-2*a.exhaust,faces};}),...enemies.map(e=>{
    const key=e.group+'/'+e.name;
    if(!rollGroup.has(key))rollGroup.set(key,day().r.die(20));const face=rollGroup.get(key);
    return {id:e.id,pc:false,initiative:face+e.model.dex,faces:[face],group:e.group};
  })];
  // No invented combat block for the priest: this project rolls his unmodified initiative separately.
  const priestFace=day().r.die(20);
  order.push({id:PRIEST,ally:true,initiative:priestFace,faces:[priestFace]});
  order.sort((a,b)=>b.initiative-a.initiative||Number(!!a.pc)-Number(!!b.pc));
  const emit=(adapterId,id)=>{s.schedule({at:clock(),adapterId,id,sourceRef:REF});drain();};
  s.schedule({at:rearBlockAt,adapterId:'retreat-blockade',sourceRef:REF});
  function checkEffects(){
    for(const {actor:a,id} of trial.party.actors){const q=a.special;
      if(a.con||a.prayer||a.storyHaste||q.atoned?.size||q.mantle||q.parity||a.bodies.length||a.summon||a.cannon||q.beastCompanion||q.onTurn&&turn?.id!==id)
        missing(`未接续的持续效果或额外单位：${id}；保持原状态，不替它结算。`);
    }
  }
  function locallyActive(e){
    const z=at(e.id);
    switch(e.group){
      case 'A':return doors().breached;
      case 'B':return clock()>=patrolRearAt&&z!=='east-exit';
      case 'C':return z!=='lure'||clock()>=rearUntil();
      case 'D':return z==='rear';
    }
  }
  function next(){
    need(!turn||basePlayer.stopped(),'finish the current owner turn first');
    while(!basePlayer.stopped()){
      checkEffects();if(basePlayer.stopped())break;
      if(cursor===order.length){basePlayer.wait(Math.min(round*ROUND,end));round++;cursor=0;continue;}
      const row=order[cursor++];
      const turnLog=()=>log('turn',{id:row.id,initiative:row.initiative});
      if(row.pc){
        const a=member(row.id).actor;
        if(a.dead||a.away)continue;
        turnLog();emit('retreat-owner-start',row.id);
        if(ready(a)&&!basePlayer.stopped())return row.id;
        if(!basePlayer.stopped())emit('retreat-owner-end',row.id);
      }else if(row.ally){
        if(at(PRIEST)==='temple'){turnLog();emit('retreat-priest',row.id);}
      }else{
        const e=enemies.find(e=>e.id===row.id);
        if(e.hp>0&&locallyActive(e)){
          turnLog();emit('retreat-foe-move',row.id);
          if(!offLane.has(at(row.id))&&!basePlayer.stopped())emit('retreat-foe-act',row.id);
        }
      }
    }
    return null;
  }
  function view(id){
    const v=basePlayer.view(id),a=member(id).actor;
    if(!awake(a))return {...v,observation:{...v.observation,visible:{}},attempts:[]};
    return {...v,attempts:turn?.id===id&&ready(a)?v.attempts.filter(d=>pcActions.has(d.adapterId)):[]};
  }
  const player=Object.freeze({ids:basePlayer.ids,now:clock,stopped:basePlayer.stopped,active:()=>turn?.id??null,next,view,
    start(id,d){checkEffects();need(pcActions.has(d.adapterId)&&turn?.id===id&&!basePlayer.stopped(),'not on this actor turn');basePlayer.start(id,d);drain();},
    end(id){need(turn?.id===id,'not on this actor turn');checkEffects();if(clock()<end)emit('retreat-owner-end',id);}});
  // The bounded fight has no rest window. Do not expose the parent's generic
  // start/resume authority, which does not know about these local turns.
  const rests=trial.party.rests;
  const noRest=()=>{throw Error('no rest window in guarded retreat');};
  const party=Object.freeze({...trial.party,rests:Object.freeze({state:id=>rests.state(id),history:()=>rests.history(),
    begin:noRest,resume:noRest,finish:noRest,apply:noRest})});
  function result(){
    const r=trial.result();
    const people=Object.fromEntries([...civilians].map(([id,group])=>[id,group.map(c=>({...c,zone:c.fell?.zone??at(id)}))]));
    return structuredClone({...r,state:{...r.state,door:unbarred,orders:relayed},formalScore:null,initiative:order,events:records,
      positions:Object.fromEntries([...ids,PRIEST,...civilians.keys(),...enemies.map(e=>e.id)].map(id=>[id,at(id)])),
      civilians:people,enemies:enemies.map(({id,group,name,hp,model})=>({id,group,name,hp,sourceRef:model.ref})),
      partyLife:Object.fromEntries(ids.map(id=>[id,life(member(id).actor)])),rearBraced:braced,sourceEvidence:binding.evidence});
  }
  return {...trial,party,player,result};
}

export function playGuardedRetreat(trial){
  const p=trial.player;
  for(let id=p.active()??p.next();id!==null;id=p.next()){
    while(!p.stopped()){const a=chooseRetreat(p.view(id));if(!a)break;p.start(id,a);}
    p.end(id);
    if(p.stopped())break;
  }
  return trial.result();
}
if(process.argv[1]&&pathToFileURL(process.argv[1]).href===import.meta.url){
  const r=playGuardedRetreat(openGuardedRetreat(JSON.parse(process.argv[2]??'{}')));
  const {initiative,events,enemies,civilians,positions,sourceEvidence,...summary}=r;
  console.log(JSON.stringify({...summary,positions,casualties:Object.fromEntries(Object.entries(civilians).map(([id,people])=>[id,people.filter(p=>p.hp===0).length]))},null,2));
}
