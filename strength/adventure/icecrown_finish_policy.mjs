// Private, opt-in policy for the Icecrown child edition. No outside HP writes.
import {D,L,ids,real,dream} from './icecrown_geometry.mjs';
import {ownFace,barbsFace,barbsTest,dexHalf,usedLegendary,damageAfterBarrier} from './f2-original.mjs';
import {automaticFailure,rendConditions} from './icecrown_policy.mjs';

export const F1='F1',retreatEdge='F1-south-to-F2';
const S='Svalna', aboms=['abomination-west','abomination-east'];
const point=(x,y,w=1,zone=F1)=>({x,y,w,zone});
export function gauntlet(){
  // Map 4: west arm, central junction, south connector. Approximate centerline,
  // aligned to the parent's (552,380) origin and ≈17.5 px per 5 ft square.
  const foes={[S]:point(-1,-11),[aboms[0]]:point(-8,-12,3),[aboms[1]]:point(-3,-10,3)};
  const party=[point(-21,-11),point(-21,-9),point(-20,-9),point(-20,-11)];
  return {entry:F1,foes,seats:{...Object.fromEntries(ids.map((id,i)=>[id,party[i]])),...foes},supports(p,z){
    if(z!==F1)return undefined;
    for(let x=p.x;x<p.x+p.w;x++)for(let y=p.y;y<p.y+p.w;y++){
      const arm=x>=-23&&x<=2&&y>=-12&&y<=-8, corridor=Math.abs(x)<=1&&y>=-7&&y<=0;
      if(!arm&&!corridor)return false;
    }
    return true;
  }};
}

export function finishPolicy(api,config){
  const {day,space,dragon,members,monsters,unit,able,visible,log,ticket,pay,stopped,npcMayCast,
    hurtDragon,castHeal,castPcHeal,frame,opts}=api;
  const {pursuit,offense,delivery,plan,crystals,nextExecutor,session,stock,arrow,source}=config;
  const {refs,objects}=source;
  const foes=pursuit?[...aboms,S]:[],ref=k=>refs[k].ref;
  const z=id=>space.zone(id),dist=(a,b)=>space.distance(a,b);
  const dodge=new Set(),prone=new Set(),disrupted=new Set(),observedReaction=new Set();
  let inF2=!pursuit,dragonTurnSeen=false,retreat=false,failed=null;
  const mFor=(print)=>({...print,ac:print.ac[0],save:['str','dex','con','int','wis','cha']
    .map(k=>Number(print.save?.[k]??Math.floor((print[k]-10)/2)))});
  for(const id of foes){const m=mFor(objects[id===S?'svalna':'abomination']);
    monsters.push({id,m,hp:m.hp.average,lr:0,legend:0,chain:0,react:true,shield:false,special:{}});}
  const foeIds=()=>monsters.filter(e=>e.hp>0).map(e=>e.id);
  const pcTargets=(id,range)=>ids.filter(p=>able(p)&&visible(id,p,range));
  const roll=id=>members.has(id)?day.rd[unit(id).sccIndex]:day.r;
  const shieldAC=e=>e.m.ac+(e.shield?5:0);
  function hurtEnemy(e,raw,type,by,action){
    if(e.hp<=0||!raw)return;
    const amount=e.m.immune?.includes(type)?0:e.m.resist?.includes(type)?Math.floor(raw/2):raw;
    const from=e.hp;e.hp=Math.max(0,from-amount);
    log('enemy-damage',{id:e.id,by,action,raw,type,amount,from,hp:e.hp});
    if(e.hp)return;
    space.retire(e.id);log('enemy-defeated',{id:e.id,by,action,hp:0,corpse:action==='Disintegrate'?'dust':'remains',sourceRef:ref(e.id===S?'svalna':L.includes(e.id)?'lich':'abomination')});
    if(pursuit&&!retreat&&able(S)&&aboms.every(id=>unit(id).hp===0)){
      retreat=true;log('retreat-ordered',{id:S,sourceRef:ref('f1')});
    }
  }
  function hurt(id,raw,type,by,action,critical=false){
    if(!raw||unit(id).dead)return;
    if(id===D){hurtDragon(raw,type);return;}
    if(!members.has(id)){hurtEnemy(unit(id),raw,type,by,action);return;}
    const a=unit(id),from=a.hp;
    a.hit(raw,day.r,false,critical);
    log('pc-hit',{id,by,action,type,raw,critical,from,hp:a.hp,dead:a.dead});
  }
  const dodging=id=>dodge.has(id)&&able(id)&&unit(id).p.speed>0;
  function save(id,dc,ability,by,action,{magic=false,lr=true}={}){
    const a=unit(id),mod=(id===D?mFor(objects.dragon).save:members.has(id)?a.p.save:a.m.save)[ability];
    const auto=automaticFailure(a,['str','dex','con'][ability]);
    const adv=(ability===1&&dodging(id))||(id===S&&magic);
    const face=auto?null:ownFace(a,roll(id),adv?1:0);
    let passed=face!==null&&face+mod>=dc,spent=false;
    if(!passed&&lr&&a.lr>0&&able(id)&&(id===D?opts.resist:opts.lichLR)){
      a.lr--;passed=spent=true;usedLegendary(day,a);
    }
    log('save',{id,by,action,dc,ability,face,mod,passed,legendaryResistance:spent});return passed;
  }
  function halfDex(id,raw,dc,by,action){
    const ok=save(id,dc,1,by,action,{magic:action==='Fireball'});
    if(id==='Rogue'&&able(id))return ok?0:Math.floor(raw/2);
    return ok?Math.floor(raw/2):raw;
  }
  const opposing=id=>members.has(id)||id===D?foeIds():[...ids,D];
  function attack(id,target,action,mod,parts,{ranged=false,long=false,aim=false,shield=false}={}){
    const a=unit(id),t=unit(target),reach=dist(id,target),pc=members.has(id),targetPC=members.has(target);
    const close=ranged&&opposing(id).some(f=>able(f)&&dist(id,f)<=5&&visible(f,id,5));
    const state=rendConditions(a,t,reach,visible(target,id,reach));
    const adv=aim||state.advantage||prone.has(target)&&reach<=5;
    const dis=state.disadvantage||long||close||prone.has(id)||prone.has(target)&&reach>5||
      (targetPC&&dodging(target)&&visible(target,id,reach))||!visible(id,target,reach);
    const face=adv&&dis?barbsFace(a,roll(id),0,true):ownFace(a,roll(id),Number(adv)-Number(dis));
    const ac=()=>target===D?objects.dragon.ac[0]:targetPC?t.p.ac:shieldAC(t);
    const hits=()=>face===20||face!==1&&face+mod>=ac();
    if(shield&&hits()&&face!==20&&face+mod<ac()+5)tryShield(t);
    const hit=hits(),critical=hit&&(face===20||state.criticalOnHit),sneak=id==='Rogue'&&hit&&!dis&&
      (adv||[...ids,D].some(f=>f!==id&&(f!==D||dragon.bonds==='unbound')&&able(f)&&dist(f,target)<=5));
    const amounts=hit?parts.map(([n,s,flat,type])=>[roll(id).sum(n*(critical?2:1),s)+flat,type]):[];
    if(sneak){const n=objects.rogue.classTableGroups.find(g=>g.colLabels.includes('Sneak Attack')).rows[a.p.level-1][0].toRoll[0].number;
      amounts[0][0]+=roll(id).sum(n*(critical?2:1),6);}
    let combined=amounts.reduce((n,[x])=>n+x,0);
    if(target==='Rogue'&&hit&&able(target)&&t.react&&visible(target,id,reach)){
      t.react=false;combined=Math.floor(combined/2);log('Uncanny Dodge',{id:target,sourceRef:ref('uncanny')});
    }
    log('attack',{id,target,action,reach,face,advantage:adv,disadvantage:dis,ac:ac(),hit,critical,sneak,amount:combined});
    if(hit)hurt(target,combined,amounts.length===1?amounts[0][1]:'mixed',id,action,critical);
    return hit;
  }
  function tryShield(e){
    if(!L.includes(e.id)||e.shield||!e.react||!npcMayCast(e,'Shield'))return;
    e.react=false;seeReaction(e.id);e.shield=!stopped(e.id);log('Shield',{id:e.id,active:e.shield,sourceRef:ref('shield')});
  }
  function seeReaction(id){
    if(L.includes(id)&&able('Wizard')&&visible('Wizard',id,120))observedReaction.add(id);
  }
  function wizard(id,{spendMain}){
    const a=unit(id),target=foeIds().find(f=>visible(id,f,120));if(!target)return false;
    const e=unit(target),inHall=z(id)===F1;
    const ranks=[9,8,7,6,5,4,3,2,1];
    function cast(spell,key,range,rs,apply){
      if(!visible(id,target,range))return false;
      const q=rs.map(r=>ticket(id,spell,r)).find(Boolean);if(!q)return false;
      spendMain(spell);
      if(stopped(id)){log('cast-interrupted',{id,spell});return true;}
      pay(id,q);log('offensive-cast',{id,target,spell,rank:q.t.cost.rank,sourceRef:ref(key)});
      apply(q.t.cost.rank);return true;
    }
    // Fireball only in the bounded F1 strip if the marked center spares the party.
    const center=space.copy(target);
    const closeToCenter=f=>zoneSphere(center,f,20);
    const safeFire=inHall&&!ids.some(closeToCenter);
    if(safeFire&&cast('Fireball','fireball',120,[...ranks.slice(0,7)],r=>{
      const raw=roll(id).sum(5+r,6);
      for(const f of foeIds().filter(closeToCenter))hurt(f,halfDex(f,raw,a.p.dc,id,'Fireball'),'fire',id,'Fireball');
    }))return true;
    if((!L.includes(target)||observedReaction.has(target))&&
       cast('Disintegrate','disintegrate',60,ranks.slice(0,4),r=>{
         if(!save(target,a.p.dc,1,id,'Disintegrate',{magic:true}))hurt(target,roll(id).sum(10+3*(r-6),6)+40,'force',id,'Disintegrate');
       }))return true;
    return cast('Magic Missile','missile',120,ranks,r=>{
      tryShield(e);const darts=Array.from({length:r+2},()=>roll(id).die(4)+1);
      log('missiles',{id,target,darts,shielded:e.shield});
      if(!e.shield)hurt(target,darts.reduce((n,x)=>n+x,0),'force',id,'Magic Missile');
    });
  }
  function rogue(id,ctx){
    const target=foeIds().find(f=>visible(id,f,320));if(!target)return false;
    const own=stock().inspect('shortbow'),inv=members.get(id).io.snapshot().state.inventory;
    if(own?.holder!==id||!own.held||!inv.freeHand)return false;
    const q=arrow().quote({itemId:'arrows',quantity:1});if(q.status!=='quoted')return false;
    ctx.spendMain('Shortbow');const p=arrow().commit(q.ticket);
    if(p.status!=='paid')throw Error('stale 4A arrow');
    const a=unit(id),aim=a.bonus&&!ctx.moved();if(aim){a.bonus=false;log('Steady Aim',{id,sourceRef:ref('aim')});}
    log('ammunition',{id,receipt:p.receipt});
    attack(id,target,'Shortbow',a.p.pb+a.p.stat[1],[[1,6,a.p.stat[1],'piercing']],
      {aim,ranged:true,long:dist(id,target)>80,shield:true});return true;
  }
  function zoneSphere(center,id,radius){
    const p=space.pos(id,center.zone);if(!p)return false;
    // Grid fixture: test occupied square centers against the horizontal sphere slice.
    const dx=Math.max(0,p.x-center.x,center.x-p.x-p.w+1),dy=Math.max(0,p.y-center.y,center.y-p.y-p.w+1);
    return (dx*dx+dy*dy)*25<=radius*radius;
  }
  function reek(id){
    if(!pursuit||z(id)!==F1)return;
    for(const f of aboms)if(able(f)&&dist(f,id)<=20&&!save(id,16,2,f,'Reeking Corpse')){
      hurt(id,day.r.sum(4,6),'poison',f,'Reeking Corpse');if(unit(id).dead)break;
    }
  }
  function across(id){
    if(!space.walkAcross(id,real))return false;
    inF2=true;
    frame({adapterId:'4a-f2',effects:[{kind:'transfer',mode:'movement',edgeId:retreatEdge,ids:[id],from:F1,to:real,
      capacity:1,loads:[{id,units:1}]}],detail:{sourceRef:ref('f1'),feet:5}});
    log('pursuit-crossing',{id,from:F1,to:real,feet:5,sourceRef:ref('f1')});return true;
  }
  const stepToExit=id=>space.next(id,p=>p.y===0);
  function beforePC(id,ctx){
    dodge.delete(id);
    const a=unit(id);let {choice,left}=ctx;
    if(able(id))reek(id);
    if(!able(id))return {choice:null,left:0};
    if(prone.delete(id)){left-=Math.floor(a.p.speed/2);log('stand',{id,left,sourceRef:ref('move')});}
    if(pursuit&&z(id)===F1&&retreat){
      // Use the same movement allowance across the connection; no re-entry tick reset.
      ctx.spendMain('Dash: pursue');left+=a.p.speed;
      while(left>=5&&z(id)===F1){
        if(space.copy(id).y===0){if(across(id))left-=5;break;}
        const p=stepToExit(id);if(!p||!space.move(id,p.x,p.y,left))break;
        left-=5;log('move',{id,to:space.copy(id),left});
      }
    }
    if(plan==='none'||dragon.dead||dragon.hp===dragon.p.hp)choice=null;
    return {choice,left};
  }
  const roomCleared=()=>monsters.every(e=>e.hp===0);
  const rescued=()=>dragon.hp>0&&!dragon.dead&&dragon.bonds==='unbound';
  const holder=()=>session().position(crystals[0]).holder;
  const transfer=(fromHolder,toHolder,kind)=>{
    if(!crystals.every(id=>session().position(id).holder===fromHolder))return false;
    frame({adapterId:'4a-f2',effects:crystals.map(entityId=>({kind:'custody',entityId,fromHolder,toHolder,at:real})),
      detail:{kind,items:crystals,sourceRef:ref('f2-development')}});
    log(kind,{from:fromHolder,to:toHolder,items:crystals,sourceRef:ref('f2-development')});return true;
  };
  const hand=id=>members.get(id).io.snapshot().state.inventory.freeHand;
  const giftCandidate=id=>id!==nextExecutor&&able(id)&&z(id)===real&&hand(id);
  function pc(id,ctx){
    const a=unit(id);if(!able(id))return;
    if(roomCleared()&&rescued()&&z(id)===real){
      if(holder()===D&&giftCandidate(id))ctx.walk(space.stepToTouch);
      if(delivery==='handoff'&&holder()===id&&id!==nextExecutor&&able(nextExecutor)&&z(nextExecutor)===real&&hand(nextExecutor)){
        ctx.walk(self=>space.next(self,p=>space.dist(p,space.copy(nextExecutor))<=5));
        if(dist(id,nextExecutor)<=5&&hand(id))transfer(id,nextExecutor,'crystal-handoff');
      }
      return;
    }
    if(ctx.choice&&ctx.choice!=='approach-door'&&(ctx.choice==='Healing Word'||ctx.main())){
      if(castHeal(id,ctx.choice,ctx.choice==='Cure Wounds'?6:undefined,ctx.spendMain))return;
      if(ctx.choice==='Mass Heal'&&castHeal(id,'Heal',undefined,ctx.spendMain))return;
    }
    if(id==='Cleric'&&a.bonus){
      const down=ids.find(p=>unit(p).hp===0&&!unit(p).dead&&visible(id,p,60));
      if(down)castPcHeal(id,down);
    }
    if(!ctx.main())return;
    if(offense&&(id==='Wizard'&&wizard(id,ctx)||id==='Rogue'&&rogue(id,ctx)))return;
    ctx.spendMain('Dodge');dodge.add(id);
  }
  function massHeal(id,pool,heal){
    for(const p of ids){const a=unit(p);if(a.dead||!visible(id,p,60))continue;
      const n=Math.min(pool,a.p.hp-a.hp);if(n<=0)continue;
      const healed=heal(unit(id),a,['slot',9],n);pool-=n;
      for(const k of ['blinded','deafened','poisoned'])if(a[k])a[k]=false;
      log('mass-heal-portion',{id,target:p,healed,allocated:n});
    }
  }
  function chain(e){
    const initial=[D,...ids].filter(id=>!unit(id).dead&&visible(e.id,id,150));
    if(!e.chain||!initial.length||!npcMayCast(e,'Chain Lightning'))return false;
    const rows=initial.map(id=>[id,...[D,...ids].filter(f=>f!==id&&!unit(f).dead&&dist(id,f)<=30).slice(0,3)]);
    rows.sort((a,b)=>Number(b.includes(D))-Number(a.includes(D))||b.length-a.length);
    const [targets]=rows;e.chain--;log('chain',{id:e.id,targets,sourceRef:ref('chain-lightning')});
    if(stopped(e.id)){log('cast-interrupted',{id:e.id,spell:'Chain Lightning'});return true;}
    const raw=day.r.sum(10,8);
    for(const id of targets)hurt(id,halfDex(id,raw,20,e.id,'Chain Lightning'),'lightning',e.id,'Chain Lightning');
    return true;
  }
  function lich(e){
    if(!inF2)return;
    e.legend=3;e.react=true;disrupted.delete(e.id);observedReaction.delete(e.id);
    if(chain(e))return;
    // Keep intruders from advancing; printed AOE choice above attempts to include Valithria.
    for(let n=0;n<3;n++){
      const p=pcTargets(e.id,120).sort((a,b)=>dist(e.id,a)-dist(e.id,b))[0];
      const target=p??(!dragon.dead&&visible(e.id,D,120)?D:null);if(!target)break;
      attack(e.id,target,'Eldritch Burst',12,[[4,12,5,'force']],{ranged:dist(e.id,target)>5});
    }
  }
  function moveNpc(id,goal,left){
    while(left>=5&&able(id)){
      const p=space.next(id,goal);if(!p||!space.move(id,p.x,p.y,left))break;
      left-=5;log('move',{id,to:space.copy(id),left,sourceRef:ref('move')});
    }
    return left;
  }
  function abomination(e){
    e.react=true;const id=e.id;
    const target=pcTargets(id,120).sort((a,b)=>dist(id,a)-dist(id,b))[0];if(!target)return;
    moveNpc(id,p=>space.dist(p,space.copy(target))<=10,Number(e.m.speed.walk));
    for(let n=0;n<3;n++){
      const p=pcTargets(id,120).sort((a,b)=>dist(id,a)-dist(id,b))[0];if(!p)break;
      if(n<2&&dist(id,p)<=10)attack(id,p,'Cleaver',9,[[3,10,5,'slashing'],[2,6,0,'necrotic']]);
      else if(attack(id,p,'Throw Flesh',9,[[2,8,5,'bludgeoning'],[2,6,0,'necrotic']],{ranged:true}))prone.add(p);
    }
  }
  function sister(e){
    const id=e.id;e.react=true;reek(id);if(!able(id))return;
    if(z(id)===F1&&ids.some(p=>unit(p).dead&&z(p)===F1)){
      failed='F1 Create Undead: corpse, full casting and ghoul turns not bound';
      log('unbound-effect',{id,reason:failed,sourceRef:ref('create-undead')});return;
    }
    if(z(id)===F1&&retreat){
      const left=moveNpc(id,p=>p.y===0,e.m.speed.fly.number);
      if(left>=5)across(id);
      return;
    }
    const surge=(center,targets)=>{
      log('Divine Surge',{id,center,targets,sourceRef:ref('svalna')});const raw=day.r.sum(7,6);
      for(const f of targets)hurt(f,halfDex(f,raw,20,id,'Divine Surge'),'necrotic',id,'Divine Surge');
    };
    for(let n=0;n<2;n++){
      const near=pcTargets(id,120),centers=z(id)===F1?near:[...near,...(!dragon.dead&&visible(id,D,120)?[D]:[])];
      const rows=centers.map(f=>{const c=space.copy(f);return {c,targets:centers.filter(t=>zoneSphere(c,t,20))};});
      rows.sort((a,b)=>Number(b.targets.includes(D))-Number(a.targets.includes(D))||b.targets.length-a.targets.length);
      const row=rows[0],vote=row&&(z(id)===F1?row.targets.length>=3:row.targets.includes(D)&&row.targets.length>=2);
      if(vote){surge(row.c,row.targets);continue;}
      if(n===0)for(let j=0;j<3;j++){
        const p=pcTargets(id,120)[0]??(!dragon.dead&&visible(id,D,120)?D:null);if(!p)break;
        const d=dist(id,p);attack(id,p,'Bone Spear',12,[[2,6,7,'piercing'],[4,8,0,'cold']],{ranged:d>10,long:d>60});
      }
      break;
    }
  }
  function legendary(owner){
    if(!inF2||failed)return;
    for(const id of L){const e=unit(id);if(id===owner||!able(id)||!e.legend||disrupted.has(id))continue;
      const targets=[D,...ids].filter(f=>!unit(f).dead&&dist(id,f)<=20);
      if(targets.length<2)continue;
      e.legend--;disrupted.add(id);log('Disrupt Life',{id,targets,sourceRef:ref('lich')});
      const raw=day.r.sum(9,6);
      for(const f of targets)hurt(f,save(f,20,2,id,'Disrupt Life')?Math.floor(raw/2):raw,'necrotic',id,'Disrupt Life');
    }
  }
  function gift(){
    if(!roomCleared()||!rescued()||!able(D)||holder()!==D)return;
    const recipient=ids.find(id=>giftCandidate(id)&&visible(D,id,5));
    if(recipient)transfer(D,recipient,'crystal-gift');
  }
  const delivered=()=>crystals.every(id=>session().position(id).holder===nextExecutor);
  const resolution=()=>({status:status(),dragon:{hp:dragon.hp,bonds:dragon.bonds,alive:!dragon.dead},
    chamber:{allDefeated:roomCleared(),foes:monsters.map(e=>({id:e.id,hp:e.hp,zone:z(e.id)})),
      scope:'Immediate F2 threat; Spirit Jars outside this room are not adjudicated.'},
    custody:crystals.map(id=>({id,...session().position(id)})),delivered:delivered(),gap:failed,rankEligible:false,score:null});
  function status(){
    if(failed)return 'unbound';
    if(delivered())return 'handed-off';
    if(roomCleared()&&rescued()&&holder()!==D)return 'in-party-custody';
    if(roomCleared()&&dragon.dead)return 'chamber-cleared-dragon-dead';
    if(ids.every(id=>unit(id).dead))return 'party-dead';
    if(roomCleared()&&!rescued())return 'chamber-cleared-not-rescued';
    return 'unfinished';
  }
  return {foeIds:foes,initiative(){
    if(!pursuit)return [];
    const common=day.r.die(20)+1+4;
    return [...aboms.map(id=>({id,total:common})),{id:S,total:day.r.die(20)+5+5}];
  },activeF2:()=>inF2,firstDragonTurn(){const first=!dragonTurnSeen;dragonTurnSeen=true;return first;},
  beforePC,pc,massHeal,hurtEnemy,gift,legendary,resolution,status,seeReaction,
  hostile(e){if(!failed)(L.includes(e.id)?lich:e.id===S?sister:abomination)(e);},
  terminal:()=>!!failed||ids.every(id=>unit(id).dead)||roomCleared()&&(dragon.dead||delivered()||delivery==='hold'&&holder()!==D||plan==='none')};
}
