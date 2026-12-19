// Local, conditioned lanes only. No inter-room walk/sight/hearing edge. The
// labeled map has 10 ft squares; these witnesses/feet are not pixel measurements.
export const pillarIds=Object.freeze(['pillar-west','pillar-east','pillar-south']);
export function localLanes(roster,adjacent={}) {
  if(Object.keys(adjacent).some(id=>!roster.includes(id)||!pillarIds.includes(adjacent[id])))throw Error('unknown adjacent station');
  adjacent=structuredClone(adjacent);
  return (id,room,pillars)=>room!=='13'?[]:pillars.map(p=>({id:p.id,feet:adjacent[id]===p.id?5:30,
    clear:true,humming:p.state==='active',ruined:p.hp===0}));
}

// Only a readied simple melee Dagger on an actual small local lane. No
// ranged/other weapons, object-target spell inference or creature Sneak Attack.
export function daggerAdapter({base,openMain,member,inventory,dice,rules,npc,need,equal}) {
  return {...base,propose(o){if(!openMain(o.actorId)||o.visible.room!=='13')return [];
    const m=member(o.actorId),proficiencies=rules[m.actor.p.cls+'-weapons'].row;
    if(!proficiencies.includes(rules.Dagger.row.weaponCategory))return [];
    const daggers=inventory.forActor(o.actorId).read().held.filter(({id})=>{
      const x=inventory.inspect(id);return x.uid==='Dagger|XPHB'&&x.sourceRef===rules.Dagger.ref&&x.kind==='plain'&&x.hands===1&&x.quantity===1;});
    return o.visible.pillars.filter(p=>!p.ruined&&p.clear&&p.feet<=5).flatMap(p=>daggers.map(({id})=>({target:p.id,item:id})));},
    precheck(o,{adapterId,...d}){need(this.propose(o).some(x=>equal(x,d)),'no adjacent intact pillar or actual held dagger');return {channel:'main',duration:0,payment:null};},
    resolve(ctx){const {actorId,attempt}=ctx,p=member(actorId).actor.p;
      const modifier=Math.max(p.stat[0],p.stat[1]),natural=dice.die(20),total=natural+modifier+p.pb;
      const pillar=npc.state().pillars.find(x=>x.id===attempt.target);
      const hit=natural===20||natural!==1&&total>=pillar.ac;
      const diceFaces=hit?Array.from({length:natural===20?2:1},()=>dice.die(4)):[];
      const damage=hit?Math.max(0,diceFaces.reduce((a,b)=>a+b,modifier)):0;
      return {ok:true,apply:true,payload:{total,natural,type:'piercing',damage},information:[{sourceRef:rules.Dagger.ref,item:attempt.item,target:pillar.id,natural,total,diceFaces,modifier,damage}]};},
    apply(ctx,{payload}){npc.strike(ctx.attempt.target,payload,ctx.actionId);}};
}
