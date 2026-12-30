// Auxiliary 4D condition. No movement to the pillar is inferred from a
// 30-foot lane. An already adjacent, armed member can take the Attack action.
import assert from 'node:assert/strict';

export function blade(c, simple, log, swing) {
  const {inventory, member, rules, npc}=c;
  const id='cleric';
  function propose(o) {
    if(o.actorId!==id || c.active!==id || !c.able(id) || !c.free(id,'main') ||
        o.visible.room!=='13' || !inventory.forActor(id).read().held.some(x=>x.id==='blade'))return [];
    const item=inventory.inspect('blade');
    assert.ok(item.holder===id&&item.held&&item.uid==='Rapier|XPHB'&&
      item.sourceRef===rules.Rapier.ref&&item.hands===1&&item.quantity===1);
    return o.visible.pillars.filter(p=>p.clear&&p.feet<=5&&p.humming&&!p.ruined).map(p=>({target:p.id}));
  }
  return simple('strike-column','Attack','main',propose,ctx=>{
    const a=member(id).actor, who=a.p.cls;
    const target=ctx.attempt.target;
    const current=()=>npc.state().pillars.find(x=>x.id===target);
    assert.ok(['Ref','Fighter','Barbarian'].includes(who)&&current().state==='active');
    const trained=rules[who+'-weapons'].row.includes('martial');
    const mod=Math.max(a.p.stat[0],a.p.stat[1]);
    const swings=who==='Fighter'?3:who==='Barbarian'?2:1;
    const rage=who==='Barbarian' && a.rageOn ? 4:0;
    assert.ok(trained===(who!=='Ref')&&(!rage||mod===a.p.stat[0]));
    for(let pass=0;pass<2;pass++) {
      // A second Attack only while the pillar still hums. Spend at most
      // one actual use per turn. No extra Magic action.
      if(pass){
        if(who!=='Fighter'||!a.surge||current().state!=='active')break;
        a.surge--;
      }
      for(let i=0;i<swings&&current().state==='active';i++){
        const draw=swing(id,'blade'), [natural]=draw('attack',1,20);
        const total=natural+mod+(trained?a.p.pb:0);
        const hit=natural===20||natural!==1&&total>=current().ac;
        const dice=hit?draw('damage',natural===20?2:1,8):[];
        const damage=hit?dice.reduce((x,y)=>x+y,mod+rage):0;
        const hp=current().hp;
        npc.strike(target,{natural,total,type:'piercing',damage},ctx.actionId);
        log('blade',{id,target,action:ctx.actionId,pass,i,natural,total,dice,damage,hp,left:current().hp,surge:a.surge});
      }
    }
  });
}
