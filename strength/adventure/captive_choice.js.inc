    if(current==='road'&&!prisoner){
      const role=i===3?'rogue':p.cls==='Ref'?'ref':'other';
      const blade=i===3?'Rapier':role==='ref'?'ref-dagger':null;
      const known={witness:encounters.road.started,secured:!!prisoner,role,blade:!!blade&&held(blade)===ids[i],
        near:near(pc[i],t.xy),bloodied:2*t.e.hp<=t.e.m.hp,
        safe:day.party.every(able)&&active().length<=2,strength:p.stat[0]};
      if(tactic({...cp,rule:'melee',choice:'approach'},known))observed.canApproach=true;
      if(tactic({...cp,rule:'blunt',choice:'adapt'},known))observed.canAdapt=true;
      const which=tactic(cp,known);
      if(which){
        if(!known.near){
          const move=frontMove(ids[i],pc[i],t.xy,movement);
          pc[i]=move.point;movement-=move.feet;
          events({action:'approach-capture',by:ids[i],point:[...pc[i]],cost:move.feet,left:movement});
        }
        const ready=near(pc[i],t.xy);
        observed.turns.push({at:frame.now,who:ids[i],known,which,ready});
        if(ready&&which!=='approach'){
          const bare=which==='Unarmed Strike',mod=p.stat[0]+(bare?p.pb:0);
          if(!bare)rogueWeapon='Rapier';
          own(i,ids[i],which,ref(bare?'captive-unarmed':'captive-improvised'),()=>{
            const h=attackRoll(castRoll(which,t.id),mod,t.e.m.ac,0,20,a,t.e);
            const amount=h?Math.max(0,(bare?1:castRoll(which+'-harm',t.id).sum(h,4))+p.stat[0]):0;
            return {target:t.id,range:distance(pc[i],t.xy),hit:!!h,critical:h===2,mod,
              damage:h?finishHit(t,amount,i,which):null};
          });
          return true;
        }
      }
    }
