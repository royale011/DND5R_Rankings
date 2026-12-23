    // Resolve this against the actual turn and custody in H8. An ally
    // still climbing is not a target on the upper map.
    function administer(i,site,ledger){
      if(!boss||!deal.again||!deal.care||!deal.aidOwner||roomState.care)return false;
      const id=ids[i],a=day.party[i],move=ledger?.left??0;
      const giver=held('chief-draught');
      if(!giver||!able(a))return false;
      const ground=site==='foot';
      const sameSide=t=>ground?atFoot.has(t)&&rung(t).lands<=frame.now:arrived.has(t);
      if(!sameSide(id))return false;
      const gap=t=>ground?5:range(pc[i],pc[indexOf(t)]);
      const close=t=>ground||!gap(t)||adjacent(pc[i],pc[indexOf(t)]);
      const reached=[];const down=[];
      for(const t of line){
        if(t===id||!sameSide(t))continue;
        const b=sheet(t),seen=ground||lit(pc[indexOf(t)]);
        if(!seen||b.hp||b.dead)continue;
        const info={who:t,known:seen,distance:gap(t),down:true,dead:false};
        down.push(info);
        if(close(t))reached.push(info);
      }
      const bonus=!!a.bonus&&!frame.used.has('bonus');
      const hands=roster[i].io.snapshot().state.inventory.freeHand;
      const ownItem=giver===id;
      const object=frame.events.some(e=>e.detail?.objectInteraction&&e.detail.id===id);
      const access=ownItem||deal.care.share&&sameSide(giver)&&close(giver)&&!sheet(giver).hp;
      if(!ownItem&&!access)return false;
      noteCall('aid-opportunity',{id,site,giver,bonus,hands,object,move,down,reached});
      if(!bonus||!hands||object||deal.care.use==='keep')return false;
      if(!reached.length&&ownItem&&down.length&&move>=5&&!ground&&deal.care.move){
        // One bounded rescue move, with actual remaining diagonal phase.
        // Decline a known opportunity attack; do not step onto a body or fire.
        const plans=down.map(t=>{
          const path=findPath(area,deal.grid,pc[i],pc[indexOf(t.who)],[...units(i),pit],move,5);
          let paid=0,phase=ledger.phase;
          for(let j=1;j<path.path.length;j++){
            const x=path.path[j-1],y=path.path[j];
            paid+=measure(deal.grid,x,y,phase);phase+=diagonal(x,y);
          }
          return {to:t.who,path:path.path,paid,phase,end:path.p};
        }).filter(p=>p.paid>0&&p.paid<=move&&adjacent(p.end,pc[indexOf(p.to)])&&
            !exposures(p.path,activeEnemies()).length).sort((p,q)=>p.paid-q.paid);
        if(plans.length){
          const p=plans[0];
          noteCall('aid-move',{id,target:p.to,path:p.path,paid:p.paid,available:move,phase:ledger.phase});
          pc[i]=p.end;ledger.paid+=p.paid;ledger.left-=p.paid;ledger.phase=p.phase;
          reached.push({who:p.to,known:true,distance:gap(p.to),down:true,dead:false});
        }
      }
      const target=choosePatient({carrier:id,bonus,hands,used:false,reach:reached,
        ownHP:a.hp,maxHP:a.p.hp,policy:deal.care.use});
      if(!target||!ownItem&&target!==giver)return false;
      const victim=sheet(target);
      const dist=target===id?0:gap(target);
      need(dist<=5&&able(a)&&!victim.dead&&sameSide(target)&&!roomState.care,'illegal rescue');
      const dice=dose(deal.seed),amount=2+dice[0]+dice[1],hp=victim.hp;
      const origin=ground?null:pc[i].slice(),goal=ground?null:pc[indexOf(target)].slice();
      own(i,id,'Potion of Healing',ref('potion'),()=>{
        a.bonus=false;
        const healed=heal(target,amount,frame.now);
        return roomState.care={id,giver,target,site,hp,amount,dice,healed,dist,origin,goal,
          after:victim.hp,at:frame.now,rd:frame.boundary.round,ord:frame.boundary.ordinal};
      },'bonus');
      events({action:'consume-first-aid',id,target,objectInteraction:1,sourceRef:ref('potion')},
        [{kind:'custody',entityId:'chief-draught',fromHolder:giver,toHolder:null,at:'h8'}]);
      noteCall('aid-used',{...roomState.care});
      return true;
    }
