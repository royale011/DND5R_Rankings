// A real hit by the iron shell, during its own sword action, is the
// trigger. No view of damage dice, later attacks, casualties or scoring.
import assert from 'node:assert/strict';

export function respond(visible) {
  assert.ok(visible.hit && typeof visible.announced==='boolean');
  return !visible.announced || (!visible.critical && visible.total<visible.ac+5);
}

export function barrier({c,support,policy,log,enemy,owner,clock,world,visible,distance,available,
                         castEnemy,interruptEnemy,atTrigger,freeHand}) {
  const wards=new Set();
  const actor=id=>c.member(id).actor;
  const resolve=(id,spell,fn)=>{
    const m=c.member(id),a=m.actor;
    if(!c.able(id)||!freeHand(id)||!a.react||!a.prepared.has(spell)||!m.io.snapshot().state.inventory.freeHand)return false;
    return atTrigger(a,{spell},()=>{
      const snap=m.io.snapshot();
      const offers=m.sourceInventory.filter(g=>g.resource===spell && g.families?.includes('slot')).flatMap(g=>{
        const req={actorId:id,claim:{spell,route:'slot',grantId:g.grantId}};
        return m.io.enumerate(req,snap).filter(x=>x.cost.channel==='reaction' && x.cost.duration===0)
          .map(q=>({req,ticket:{...q,expectedVersion:snap.version}}));
      }).sort((x,y)=>x.ticket.cost.rank-y.ticket.cost.rank);
      if(!offers.length)return false;
      const {req,ticket}=offers[0];
      const commit=()=>{
        assert.ok(m.io.commit(req,ticket));
        assert.equal(a.react,false);
        return ticket.cost.rank;
      };
      return fn(ticket.cost.rank,commit);
    });
  };
  function hit(id,face,bonus,ac) {
    if(wards.has(id)||c.at(id)!=='13'||!['Trobriand','ordinary-shell'].includes(owner()))return false;
    const announced=policy==='announced';
    const disclosure=announced?{hit:true,announced,critical:face===20,total:face+bonus,ac}:{hit:true,announced};
    if(!respond(disclosure))return false;
    return resolve(id,'Shield',(rank,commit)=>{
      const witnessed=visible(enemy).includes(id) && distance(enemy,id)<=60;
      const rank0=witnessed?available()[0]:null;
      const row={id,owner:owner(),time:clock(),policy,face,bonus,ac,rank,disclosure,witnessed,
        counter:rank0??null,ally:null,save:null,paid:0};
      const slots=()=>world().mage.slots.slice();
      row.enemyBefore=slots();
      let cancel=false;
      if(rank0) {
        // Only the possessing mage can see this room, and only if it
        // has its reaction and has not already paid on this global turn.
        assert.equal(world().spirit,'shell');
        const teammate='warlock';
        const answer=policy==='support' && visible(enemy).includes(teammate) && distance(enemy,teammate)<=60 &&
          resolve(teammate,'Counterspell',(_rank,pay)=>{
            const fee=pay(), dc=actor(teammate).p.dc;
            const rolls=[support.extra('golem-resistance',20),support.extra('golem-resistance',20)];
            const success=Math.max(...rolls)+5>=dc;
            row.ally={id:teammate,fee,dc,rolls,success};
            return !success;
          });
        if(answer)interruptEnemy();
        else {
          castEnemy(rank0);
          const plus=support.aura(id);
          const die=support.extra('ward-save/'+id,20);
          const mod=actor(id).p.save[2]+plus;
          const dc=world().mage.dc;
          cancel=die+mod<dc;
          row.save={die,mod,plus,dc,cancel};
        }
      }
      if(cancel) actor(id).react=false;
      else {
        row.paid=commit();
        wards.add(id);
      }
      row.enemyAfter=slots();
      log('shield-response',row);
      return !cancel;
    });
  }
  return {hit,begin:id=>wards.delete(id),ac:id=>support.defense(id)+(wards.has(id)?5:0)};
}
