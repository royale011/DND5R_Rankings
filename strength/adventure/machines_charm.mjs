// 只处理工坊守卫的局部回合。站位、守卫方针和地纹自行维持均是项目裁定。
export const sentry='workshop-guard', post='guard-post';
const side='guard-landing', retreat='guard-stair', design='floor-design';

export function workshopGuard({rules,world,enqueue,at,obs,move,actors,dice,report,gapAt,pad,rune,end}) {
  const stat=rules.guard, source=k=>rules.sources[k].ref;
  // 前室与小平台都是地纹旁不同的格子。栅门隔开楼梯；不向楼下接敌区追击。
  const edges=[[post,rune,5],[rune,side,5],[side,retreat,15]];
  if(stat.speed<Math.max(edges[0][2]+edges[1][2],edges[2][2]))throw Error('guard cannot cover the authored turn movement');
  const distance=z=>z===pad||z===rune?5:Infinity;
  let status='posted', expires=null, disabled=false;
  const active=now=>expires!==null&&now<expires;
  const sample=(field,value)=>obs(sentry,field,value),charm=value=>sample('charm',value);
  function later(at,id,rule){if(at<end)enqueue(at,id,source(rule));}
  function save(at,phase){
    const face=dice().die(20),total=face+stat.wis;
    return {at,id:sentry,phase,sourceRef:source(phase==='enter'?'design':'crown'),charmer:design,charmerAt:rune,
      targetAt:phase==='enter'?rune:side,field:'Wisdom save',dc:rules.dc,faces:[face],mod:stat.wis,total,success:total>=rules.dc};
  }
  function attack(now,target){
    const rng=dice(),ac=target.actor.p.ac,face=rng.die(20),critical=face===20,hit=critical||face!==1&&face+stat.hit>=ac;
    const faces=hit?Array.from({length:stat.dice*(critical?2:1)},()=>rng.die(stat.sides)):[];
    const targetAt=at(target.id);
    return {at:now,id:sentry,from:side,target:target.id,targetAt,distance:distance(targetAt),sourceRef:source('guard'),
      action:'Spear',reach:stat.reach,ac,face,mod:stat.hit,hit,critical,damageFaces:faces,
      damage:hit?faces.reduce((n,f)=>n+f,stat.flat):0,type:'piercing'};
  }
  world('workshop-enter',({now,positions})=>{
    const r=disabled?null:save(now,'enter'),caught=r&&!r.success;
    // 先走上地纹，再移到相邻小平台。已移动，本回合不补作强迫攻击。
    const effects=[move(positions,sentry,rune),move(positions.map(p=>p.id===sentry?{...p,at:rune}:p),sentry,side),sample('alarm','reported')];
    if(caught)effects.push(charm('charmed'));
    return {ok:true,apply:true,effects,information:r?[r]:[],payload:{until:caught?now+rules.seconds:null}};
  },({now},d)=>{
    status='at-landing';expires=d.payload.until;
    report(now);later(now+6,'workshop-turn','turn');
    if(expires!==null){later(now+1,'workshop-end-turn','crown');later(expires,'workshop-crown-expiry','design');}
  },source('design'));
  world('workshop-turn',({now,positions})=>{
    if(status!=='at-landing')return {ok:true};
    if(!active(now))return {ok:true,apply:true,payload:{withdraw:true},effects:[
      sample('guard-action','disengage'),move(positions,sentry,retreat),sample('status','withdrawn')],
      information:[{at:now,id:sentry,action:'Disengage',sourceRef:source('disengage')}]};
    // 地纹选可触及且站着的敌人。不是玩家选目标；也不会以施加魅惑的地纹为目标。
    const target=actors().find(m=>m.actor.hp>0&&distance(at(m.id))<=stat.reach);
    const strike=target?attack(now,target):null;
    return {ok:true,apply:true,effects:[sample('guard-action',strike?'compelled-spear':'no-target')],
      information:strike?[strike]:[],payload:{strike}};
  },({now},d)=>{
    if(d.payload.withdraw){status='withdrawn';return;}
    const strike=d.payload.strike;
    if(strike?.hit){
      const target=actors().find(m=>m.id===strike.target).actor;
      target.hit(strike.damage,dice(),false,{critical:strike.critical});
      if(target.hp===0)gapAt('downed party in workshop; continuing death saves not bound');
    }
    later(now+1,'workshop-end-turn','crown');later(now+6,'workshop-turn','turn');
  },source('crown'));
  world('workshop-end-turn',({now})=>{
    if(!active(now))return {ok:true};
    const r=save(now,'end-turn');
    return {ok:true,apply:r.success,information:[r],effects:r.success?[charm('saved')]:[]};
  },()=>{expires=null;},source('crown'));
  world('workshop-crown-expiry',({now})=>expires===now?{ok:true,apply:true,effects:[charm('expired')]}:{ok:true},
    ()=>{expires=null;},source('design'));
  return {edges,
    notice(now){if(status==='posted'&&actors().some(m=>at(m.id)===pad&&m.actor.hp>0)){
      status='coming';later(now+6,'workshop-enter','design');
    }},
    visible(z,now){return (z===pad||z===rune)&&status!=='withdrawn'?{id:sentry,at:at(sentry),charmed:active(now)}:null;},
    inReachOfBox:()=>status!=='withdrawn',
    deactivate:now=>active(now)?[charm('deactivated')]:[],
    disable(){disabled=true;expires=null;},
    result(now){return {id:sentry,at:at(sentry),hp:stat.hp,status,charmed:active(now),expires,sourceRef:source('guard')};}
  };
}
