// Opt-in continuation of the addressed workshop. Owns initiative and local
// routes, not the Party, its IO, the pillars or either body of Trobriand.
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {isDeepStrictEqual as equal} from 'node:util';
import {openWorkshop,roster} from './workshop.mjs';
import {chooseEnemy,enemyEffects,MAGE,SHELL,spells} from './workshop_exit_policy.mjs';

const bytes=(name,base=import.meta.url)=>readFileSync(new URL(name,base));
const hash=x=>createHash('sha256').update(x).digest('hex');
const need=(x,reason)=>{if(!x)throw Error(reason);return x;};
const extra=JSON.parse(bytes('exit.json')),parent=new URL(`../${extra.parent}/`,import.meta.url);
const manifest=bytes('manifest.json',parent);
need(hash(manifest)===extra.parent,'invalid workshop parent address');
for(const [file,digest] of Object.entries(JSON.parse(manifest)))need(hash(bytes(file,parent))===digest,'changed workshop parent '+file);

const SAFE='retreat-safe', rooms=['13','11c'];
const turnIds=[MAGE,SHELL,...roster];
const project='project:4D-two-room-exit-lanes';
const defaultOrder=['wizard',MAGE,SHELL,'cleric','warlock','rogue'];
export function openWorkshopExit({initiative=defaultOrder,first,lockedPassages=[],shellStartFeet=30,...options}={}){
  need(Array.isArray(initiative)&&initiative.length===turnIds.length&&turnIds.every(id=>initiative.includes(id)),
    'initiative must contain the four source PCs and two distinct enemy windows');
  need(Array.isArray(lockedPassages)&&lockedPassages.every(id=>rooms.includes(id)),'invalid locked passage');
  need(Number.isInteger(shellStartFeet)&&shellStartFeet>=5&&shellStartFeet<=120,'invalid starting sight lane');
  const order=initiative.slice(),start=order.indexOf(first??order[0]);
  const windows=order.slice(start).filter(id=>roster.includes(id));
  need(start>=0&&windows.length&&!Object.hasOwn(options,'windows')&&!options.timerFixture,'use initiative/first for the live withdrawal');
  need(!options.enemy?.mageTurnCompleted||!order.slice(start).includes(MAGE),'completed mage window cannot be scheduled again');
  return openWorkshop({...options,windows},c=>continuation(c,order,start,new Set(lockedPassages),shellStartFeet));
}

function continuation(c,order,index,locked,shellStartFeet){
  const {at,clock,member,able,inventory,dice,npc}=c,rules={...c.rules,...extra.rules};
  const rule=spell=>rules[spell].row, refOf=key=>rules[key].ref;
  const audit=()=>c.session.audit(), world=()=>npc.state();
  const actor=id=>member(id).actor;
  const passages=rooms.map(r=>`passage-${r}`);
  const edges=rooms.flatMap((r,i)=>[[r,passages[i]],[passages[i],SAFE]].map(([from,to])=>
    ({id:`${from}:${to}`,from,to,feet:20,sourceRef:project})));
  let round=0, close=null, disabledAt=null, left=0, disengaged=false, leg=null;
  let shellFeet=null, ordinaryReaction=false, breathReady=true, executing=null, response=null, bodyProne=true;
  const speedZero=new Set(), prone=new Set(), log=[];
  const completedEnemies=new Set(order.slice(0,index).filter(id=>id===MAGE||id===SHELL));
  const logAt=(type,details)=>log.push({type,at:clock(),round,...details});
  const owner=()=>order[index], live=()=>c.phase==='segment'&&!close;
  const key=()=>({round,owner:owner(),ownRound:world().mage.ownRound});
  const deadline=()=>c.entryAt===null?null:c.entryAt+30;
  const mageRoom=w=>w.spirit==='body'?w.body.zone:w.spirit==='shell'?w.shell.zone:null;
  const mageAble=w=>w.status==='possessing'||w.status==='awake-action-capable';
  const roomOf=id=>id===SHELL?world().shell.zone:mageRoom(world());
  const shellDistance=()=>shellFeet??shellStartFeet+world().shell.advanceFeet;
  const distance=(from,id)=>at(id)!==roomOf(from)?Infinity:from===SHELL||world().spirit==='shell'?shellDistance():5;
  const present=id=>!actor(id).dead&&at(id)!==SAFE;
  const visible=from=>c.roster.filter(id=>present(id)&&Number.isFinite(distance(from,id))&&!c.blockedSight[at(id)]?.includes(id));
  const transfer=(id,from,to,edge)=>({kind:'transfer',mode:edge?'movement':'teleport',...(edge&&{edgeId:edge.id}),
    ids:[id],from,to,capacity:1,loads:[{id,units:1}]});
  const stats=enemyEffects({dice,member,inventory,npc,rules,visible,distance,able,prone:id=>prone.has(id),
    stopSpeed:id=>speedZero.add(id)});
  const info=(sourceRef,fields)=>({ok:true,information:[{sourceRef,...fields}]});
  function finish(reason){
    const w=world();
    const why=({possessing:'still-in-shell','awake-action-capable':'awake','awake-incapacitated':'incapacitated',
      'dead-no-vessel':'no-vessel','dead-after-return':'body-dead'})[w.status];
    close={reason,at:clock(),mage:{at:clock(),form:w.spirit,room:mageRoom(w),hp:w.spirit==='shell'?w.shell.hp:w.body.hp,
      freedom:mageAble(w)?'free':'prevented',reason:why,control:w.body.control}};
    logAt('end',close);
  }
  function turnDone(){
    if(c.roster.every(id=>at(id)===SAFE&&actor(id).hp>0&&!actor(id).dead)){finish('withdrawn');return;}
    if(++index===order.length){
      index=0;
      c.session.advanceTo(c.entryAt+6*(round+1));
      if(++round===5){finish('deadline');return;}
      completedEnemies.clear();
    }
    prepareTurn();
  }
  function placements(){
    const from=c.session.position(MAGE).at,to=mageRoom(world());
    return to==='11c'&&from==='13'?[transfer(MAGE,from,to)]:[];
  }
  function sync(){
    if(placements().length){
      const id=c.session.schedule({at:clock(),adapterId:'embodiment',sourceRef:c.rules.transfer.ref});
      c.session.advanceTo(clock());
      need(audit().some(e=>e.actionId===id&&e.type==='world'),'embodiment did not reach the Session');
    }
    if(live()&&disabledAt===null&&world().shell.spellOwner===null)disabledAt=clock();
  }
  const mageSnapshot=()=>{
    const w=world(),s={form:w.spirit,hp:w.spirit==='shell'?w.shell.hp:w.spirit==='body'?w.body.hp:0,
      incapacitated:w.status==='awake-incapacitated',reaction:!w.mage.reactionUsed,main:!w.mage.mainUsed,
      slots:w.mage.slots,ownRound:w.mage.ownRound,turn:key()};
    return {state:s,version:JSON.stringify(s)};
  };
  // This IO routes only checked WDMM NPC payments into the original slot array.
  // It never receives a PC request, transfers slots, or invents a player grant.
  function ranks(spell,channel){
    const r=rule(spell),w=world();
    if(r.time[0].unit!==(channel==='reaction'?'reaction':'action'))return [];
    // Inherited MM shell cannot speak; its free hand can still supply S.
    // The body is conditioned to have an accessible ordinary component pouch.
    if(w.spirit==='shell'&&(r.components.v||r.components.m))return [];
    return npc.spellRanks(r,channel,key());
  }
  function paths(req,snapshot){
    const {spell,channel,rank}=req.claim,which=channel==='reaction'?'hostile-counterspell':`mage:${spell}`;
    if(req.actorId!==MAGE||req.adapterId!==which||snapshot.version!==mageSnapshot().version||!ranks(spell,channel).includes(rank)||!rank)return [];
    return [{path:`${spell}:${rank}`,cost:{spell,rank,slotRank:rank,printRef:refOf(spell),
      grantRef:c.rules.Trobriand.ref,channel,form:world().spirit,turn:key()}}];
  }
  const io={snapshot:mageSnapshot,enumerate:paths,commit(req,ticket){
    const q=paths(req,{version:ticket.expectedVersion})[0];
    if(!q||q.path!==ticket.path||!equal(q.cost,ticket.cost))return false;
    const {spell,channel,rank,printRef,turn}=q.cost;
    npc.spendSpell(rule(spell),printRef,channel,turn,rank,ticket.actionId);return true;
  }};
  function opportunity(q){
    if(!live()||!q.cost||!q.attempt.spell)return null;
    const id=q.actorId,feet=distance(MAGE,id),r=rule('Counterspell'),components=q.cost.cast.components;
    if(!visible(MAGE).includes(id)||feet>r.range.distance.amount||
      !(components.verbal||components.somatic||components.materials.length))return null;
    const payable=ranks('Counterspell','reaction');if(!payable.length)return null;
    return {id:MAGE,kind:'Counterspell',form:world().spirit,room:at(id),feet,ref:refOf('Counterspell'),ranks:payable};
  }
  function notify({id,decision}){
    c.session.declareOpportunity({id:`counter:${id}`,actorId:MAGE,sourceRef:decision.ref,at:clock(),until:clock()+1});
  }
  function counter(pending,rank){
    const live=opportunity(pending.q);
    need(live&&live.ranks.includes(rank),'no eligible Counterspell payment at that rank');
    const d={adapterId:'hostile-counterspell',opportunityId:`counter:${pending.id}`,rank,target:pending.q.actorId};
    const [q]=c.session.quotes(MAGE,d);
    response=null;const actionId=c.session.start(q);
    need(response&&audit().some(e=>e.actionId===actionId&&e.type==='begin'),'Counterspell did not resolve its save');
    return {counterAction:actionId,rank,save:response,status:response.success?'save-succeeded':'countered'};
  }

  function livingShell(id,w){return id===SHELL?w.spirit!=='shell'&&w.shell.hp>0:w.spirit==='shell'&&w.shell.hp>0;}
  function prepareTurn(){
    const id=owner(),w=world();
    let start=false;
    if(id===MAGE&&(start=npc.beginMage(round))){
      speedZero.clear();
      if(w.spirit==='body'&&bodyProne&&!w.body.control){
        bodyProne=false;logAt('mage-stands',{room:w.body.zone,feet:Math.floor(w.body.speed.walk/2)});
      }
    }
    if(id===SHELL&&livingShell(id,w)){ordinaryReaction=true;start=true;}
    if(start&&livingShell(id,w)&&!breathReady){
      const face=dice.die(6);breathReady=face>=5;logAt('breath-recharge',{id,face,ready:breathReady});
    }
  }
  function enemyChoices(id){
    const w=world();
    if(id===MAGE?!mageAble(w):!livingShell(id,w))return [];
    const targets=visible(id),out=[];
    if(livingShell(id,w)){
      if(targets.length){
        const end=Math.max(5,shellDistance()-rules['Iron Golem'].row.speed.walk);
        if(id!==MAGE||!w.mage.mainUsed){
          if(end<=10)for(const target of targets)out.push({move:'Sword',target});
          if(end<=15&&breathReady)out.push({move:'Poison Breath',targets:c.roster.filter(t=>present(t)&&at(t)===roomOf(id))});
        }
        if(shellDistance()>5)out.push({move:'approach'});
      }
    }else if(!w.mage.mainUsed){
      const local=c.roster.filter(t=>present(t)&&at(t)===roomOf(id));
      for(const spell of spells){
        const r=rule(spell);
        for(const target of targets.filter(id=>distance(MAGE,id)<=r.range.distance.amount)){
          if(spell==='Power Word Stun'&&actor(target).hp<=150)continue;
          for(const rank of ranks(spell,'main')){
            if(spell==='Fireball')out.push({spell,rank,target,targets:local});
            else if(spell==='Chain Lightning'){
              // Optional distinct arcs. PCs in this room are at the same station.
              const others=local.filter(id=>id!==target);
              for(let bits=0;bits<(1<<others.length);bits++)out.push({spell,rank,target,targets:[target,...others.filter((_,i)=>bits&(1<<i))]});
            }else out.push({spell,rank,target});
          }
        }
      }
    }
    return [...out,{move:'wait'}];
  }
  function next(){
    if(c.pending)return {kind:'reaction',decision:structuredClone(c.pending.decision)};
    if(close)return {kind:'ended',reason:close.reason};
    if(!live())return {kind:'conditional-entry'};
    const id=owner();
    if(!c.roster.includes(id))return {kind:'enemy-turn',id,round,at:clock(),choices:enemyChoices(id)};
    return {kind:able(id)&&at(id)!==SAFE?'pc-window':'pc-skipped',id,round,at:clock()};
  }
  function enemyWorld(id,choice){
    if(!choice||choice.move==='wait')return {actor:id,choice,room:roomOf(id)};
    const from=shellDistance();shellFeet=Math.max(5,from-rules['Iron Golem'].row.speed.walk);
    const attacks=[];
    if(id===MAGE&&choice.move!=='approach')npc.useMageMain();
    if(choice.move==='Sword')for(let i=0;i<2&&!actor(choice.target).dead;i++)attacks.push(stats.sword(choice.target,shellFeet));
    if(choice.move==='Poison Breath'){breathReady=false;attacks.push(stats.breath(choice.targets));}
    return {actor:id,choice,room:roomOf(id),from,feet:shellFeet,attacks};
  }
  function advance(choice){
    need(live()&&!c.active&&!c.pending,'initiative is not waiting for the referee');
    const step=next(),id=step.id;
    need(step.kind!=='pc-window','a PC must take or end this own window');
    if(step.kind==='pc-skipped'){
      need(choice===undefined,'not an enemy turn');
      const a=actor(id),before=stats.health(a);
      if(!a.hp&&!a.dead)a.deathSave(dice);
      logAt('skipped-PC',{id,room:at(id),before,after:stats.health(a)});
      if(before.hp===0&&able(id)&&at(id)!==SAFE){prone.add(id);return next();}
      turnDone();return next();
    }
    if(choice!==undefined)need(step.choices.some(o=>equal(o,choice)),'enemy choice unavailable');
    choice??=chooseEnemy(step.choices);
    executing={id,choice};
    if(choice?.spell){
      const [q]=c.session.quotes(id,{adapterId:`mage:${choice.spell}`,...choice});
      const actionId=c.session.start(q);c.session.advanceTo(clock());
      need(audit().some(e=>e.actionId===actionId&&e.type==='completion'),'mage spell failed to complete');
    }else{
      const actionId=c.session.schedule({at:clock(),adapterId:'enemy-turn',sourceRef:project});
      c.session.advanceTo(clock());need(audit().some(e=>e.actionId===actionId&&e.type==='world'),'enemy window failed to execute');
    }
    executing=null;completedEnemies.add(id);sync();c.observe();turnDone();return next();
  }

  const movement=id=>speedZero.has(id)?0:Math.max(0,actor(id).p.speed);
  const exitEdge=id=>edges.find(e=>e.from===at(id));
  function canWalk(id){const e=exitEdge(id);return c.active===id&&live()&&able(id)&&e&&e.feet<=left&&movement(id)>0&&
    !(e.to===SAFE&&locked.has(e.from.replace('passage-','')));}
  function guard(id){
    if(disengaged)return null;
    const w=world();
    if(livingShell(SHELL,w)&&ordinaryReaction&&distance(SHELL,id)<=10&&visible(SHELL).includes(id))return SHELL;
    if(mageAble(w)&&!w.mage.reactionUsed&&visible(MAGE).includes(id)&&distance(MAGE,id)<=(w.spirit==='shell'?10:5))return MAGE;
    return null;
  }
  const attemptOf=({adapterId,...d})=>d;
  function install({baseAdapter,openMain}){
    const base=(id,key)=>({...baseAdapter(id,key),sourceRef:rules[key]?.ref??project,testRefs:['tests/adventure_workshop_exit.mjs']});
    const simple=(id,key,channel,propose,apply)=>({...base(id,key),propose,
      precheck(o,d){need(propose(o).some(x=>equal(x,attemptOf(d))),'action no longer legal');return {channel,duration:0,payment:null};},
      resolve:()=>({ok:true,apply:true}),apply});
    const retreat=simple('withdraw-walk','movement','movement',o=>canWalk(o.actorId)?[{to:exitEdge(o.actorId).to}]:[],ctx=>{
      const id=ctx.actorId,edge=exitEdge(id);left-=edge.feet;
      const enemy=guard(id);if(enemy){
        if(enemy===SHELL)ordinaryReaction=false;else npc.useMageReaction();
        const w=world(),roll=enemy===MAGE&&w.spirit==='body'?stats.dagger(id,bodyProne||w.body.control?.kind==='restrained'):
          stats.sword(id,shellDistance());
        logAt('opportunity-attack',{enemy,id,atRoom:at(id),roll,sourceRef:refOf('opportunity')});
      }
      if(able(id))leg={id,edge};
    });
    const dash=simple('withdraw-dash','dash','main',o=>live()&&openMain(o.actorId)&&exitEdge(o.actorId)&&movement(o.actorId)>0?[{}]:[],
      ctx=>{left+=movement(ctx.actorId);});
    const disengage=simple('withdraw-disengage','disengage','main',o=>live()&&openMain(o.actorId)&&exitEdge(o.actorId)?[{}]:[],()=>{disengaged=true;});
    const daggerProposals=o=>live()&&openMain(o.actorId)&&o.visible.room==='11c'&&world().body.hp>0?
      inventory.forActor(o.actorId).read().held.filter(({id})=>{
        const x=inventory.inspect(id);return x.uid==='Dagger|XPHB'&&x.sourceRef===refOf('Dagger')&&x.kind==='plain'&&x.hands===1&&x.quantity===1;
      }).map(({id})=>({item:id,target:'slab-body'})):[];
    const dagger={...simple('dagger-body','Dagger','main',daggerProposals,(ctx,d)=>npc.hurtBody(d.information[0].damage,ctx.actionId)),
      resolve(ctx){
        const a=actor(ctx.actorId),w=world(),adv=bodyProne||w.body.unconscious||w.body.control?.kind==='restrained';
        const mod=Math.max(a.p.stat[0],a.p.stat[1]),faces=Array.from({length:adv?2:1},()=>dice.die(20)),face=Math.max(...faces);
        const total=face+mod+a.p.pb,hit=face===20||face!==1&&total>=w.body.ac;
        const critical=hit&&(face===20||w.body.unconscious);
        const damage=hit?dice.sum(critical?2:1,4)+mod:0;
        return {...info(refOf('Dagger'),{faces,face,ac:w.body.ac,total,hit,critical,damage}),apply:hit};
      }};
    const cast=(id,spell,channel)=>({...base(id,spell),propose:()=>[],
      precheck(o,d){
        need(o.actorId===MAGE,'only Trobriand owns this spell list');
        if(channel==='reaction')need(c.pending&&c.pending.q.actorId===d.target&&d.opportunityId===`counter:${c.pending.id}`&&
          opportunity(c.pending.q)?.ranks.includes(d.rank),'not the notified caster or rank');
        else need(executing?.id===MAGE&&d.spell===spell&&equal(executing.choice,attemptOf(d))&&enemyChoices(MAGE).some(x=>equal(x,executing.choice)),
          'not a live mage main action');
        return {channel,duration:0,payment:d.rank?{timing:'start',claim:{spell,rank:d.rank,channel}}:null};
      },
      begin(ctx){
        if(channel==='reaction'){
          need(ctx.paid,'Counterspell not paid');
          // Resolve the save before the parent drains the interrupted action.
          response=stats.save(ctx.attempt.target,2,world().mage.dc);
          return info(refOf('Counterspell'),{target:ctx.attempt.target,...response});
        }
        return {ok:true};
      },
      resolve(){return channel==='reaction'?{ok:true}:{ok:true,apply:true};},
      apply(ctx){
        const {attempt:a}=ctx;
        if(!a.rank)npc.spendSpell(rule(spell),refOf(spell),'main',key(),0,ctx.actionId);
        else need(ctx.paid,'mage spell not paid');
        logAt('mage-spell',{id:ctx.actionId,room:roomOf(MAGE),...attemptOf(a),sourceRef:refOf(spell),effect:stats.spell(a,ctx.actionId)});
      }});
    return {actors:[{id:MAGE,identity:{name:MAGE,sourceRef:c.rules.Trobriand.ref},io,zone:'13',role:'npc'}],
      zones:[...passages,SAFE],edges,adapters:[retreat,dash,disengage,dagger,cast('hostile-counterspell','Counterspell','reaction'),
        ...spells.map(s=>cast(`mage:${s}`,s,'main')),
        {...base('embodiment','transfer'),propose:()=>[],world:()=>({ok:true,effects:placements()})},
        {...base('withdraw-leg','movement'),propose:()=>[],world(){const {id,edge}=leg;return {ok:true,effects:[transfer(id,edge.from,edge.to,edge)]};}},
        {...base('enemy-turn','Iron Golem'),propose:()=>[],world:()=>({ok:true,apply:true}),apply(){const {id,choice}=executing;
          logAt('enemy-turn',enemyWorld(id,choice));}}]};
  }
  function enter(){
    need(c.roster.every(id=>c.session.ownsActorIO(id,member(id).io))&&c.session.ownsActorIO(MAGE,io),'changed Session actor custody');
    sync();prepareTurn();
  }
  function afterAction(){
    if(leg){
      const id=c.session.schedule({at:clock(),adapterId:'withdraw-leg',sourceRef:project});c.session.advanceTo(clock());leg=null;
      need(audit().some(e=>e.actionId===id&&e.type==='world'),'withdrawal leg failed to execute');
    }
    sync();
  }
  function result(){
    const w=world();
    w.mage.turnCompleted=completedEnemies.has(MAGE);
    for(const e of w.enemies){
      e.turnCompleted=completedEnemies.has(e.id);
      if(e.id===MAGE)e.canUseCastAction=!close&&!e.mainUsed&&!e.incapacitated&&!e.turnCompleted;
    }
    const arrivals=audit().flatMap(e=>(e.effects??[]).flatMap(x=>x.to===SAFE&&e.at<deadline()?x.ids.map(id=>({id,at:e.at,from:x.from,actionId:e.actionId})):[]));
    return {world:w,phase:c.pending?'reaction':close?'ended':c.phase,next:next(),round,turnLog:structuredClone(log),
      withdrawal:{deadline:deadline(),arrivals,all:close?.reason==='withdrawn',end:close?.at??null,workshopDisabledAt:disabledAt},
      mageThreat:structuredClone(close?.mage??null),speedZero:[...speedZero],
      uncoveredSpells:Object.values(w.mage.book).flat().map(s=>s.slice(8,-1)).filter(s=>![...spells,'Counterspell'].some(n=>n.toLowerCase()===s.toLowerCase()))};
  }
  return {install,enter,afterAction,sync,opportunity,notify,counter,result,finished:()=>!!close,
    nextPC:()=>next().kind==='pc-window'?owner():null,
    begin(id){
      left=movement(id);disengaged=false;
      if(prone.has(id)&&left>0){left-=Math.floor(left/2);prone.delete(id);}
      logAt('pc-turn',{id,room:at(id),feet:left});
    },
    end(){turnDone();},api:{audit},gm:{advance},
    gaps:['Conditioned approach and marked exit lanes; no exterior, off-lane pursuit, alternate routes, carrying or dropped-object recovery',
      'Unlisted WDMM spells, the <=150 HP branch of Power Word Stun, and PC reactions (counter-counterspell, Shield and Uncanny Dodge) are not executed',
      'Fireball uses the local station and nonflammable scenery; no general area/cover solver',
      'No Abjurer Spell Breaker/refund, arbitrary pillar spell interactions or whole-day score']};
}
