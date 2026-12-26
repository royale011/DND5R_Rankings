    if(name==='Magic Missile'){
      const v=turnView(i),foe=v.foes.find(p=>p.id===d.target);
      const mark=active().find(x=>x.id===foe.id);
      // Visible bloodied condition, not a kill prediction. No dormant enemies.
      const cantrip=v.spells.some(t=>t.name==='Ray of Frost'&&t.ready&&gap(v.point,foe.point)<=t.range);
      const nearParty=v.allies.flatMap((m,j)=>{
        if(m.dead||!near(m.point,foe.point))return [];
        const friend=day.party[j];
        return [{down:m.down,bloodied:2*friend.hp<=friend.p.hp}];
      });
      name=allocation.attempt(a,{actor:id,target:foe.id,kind:foe.name,at:frame.now,
          round:frame.boundary.round,range:gap(v.point,foe.point),stage:openedAt===null?'before':'after'},
          cantrip,{bloodied:2*mark.e.hp<=mark.e.m.hp},nearParty);
    }
