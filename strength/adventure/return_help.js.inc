    function supportAtLedge(i,rd,speed){
      if(!deal.extend||!incoming.debris||snake.e.hp||!saved(ids[i]))return false;
      const who=ids[i];
      if(incoming.edgeHolder){
        if(incoming.edgeHolder!==who)return false;
        const rank=incoming.passed.indexOf(who),back=link.trail(pc[i],far),paid=link.distance(deal.grid,back,rank);
        need(paid<=speed,'no free second turn');
        pc[i]=far.slice();incoming.edgeHolder=null;
        emit('assist-return',{id:who,paid,back,rank});
        return true;
      }
      const patient=pcOrder.find(j=>!saved(ids[j])&&!day.party[j].dead&&!day.party[j].hp&&pc[j][0]===9&&pc[j][1]===6);
      if(patient==null)return false;
      const a=day.party[i],hurt=day.party[patient];
      const kit=held("Healer's Kit")===who&&stock.kit>0;
      const word=i===1&&a.bonus&&a.prepared.has("Healing Word")&&a.slots[0]>0;
      if(hurt.stable&&!word)return false;
      const rank=incoming.passed.indexOf(who);
      const path=link.connect(far,ledge,deal.grid,rank);
      if(path.paid>speed)return false;
      const start=incoming.passed.slice();
      emit('assist-approach',{id:who,target:ids[patient],start,...path,speed});
      if(word){
        const price=cast(i,'Healing Word',1);
        if(price){
          const n=d(4,'aid',rd,0)+d(4,'aid',rd,1)+a.p.prime;
          const restored=heal(ids[patient],n,frame.now);
          emit('heal',{id:who,target:ids[patient],price,restored,edge:true});
        }
      }
      let free=true;
      if(!hurt.hp&&!hurt.stable){
        free=false;
        own(i,who,kit?"Healer's Kit":'Help',ref(kit?"Healer's Kit":'Help'),()=>{
          const roll=kit?null:d(20,'medicine',rd,who,ids[patient]);
          const mod=a.p.mod.Medicine,passed=kit||roll+mod>=10;
          need(Number.isInteger(mod),'unregistered medic');
          if(kit)stock.kit--;
          if(passed){hurt.stable=true;hurt.successes=0;hurt.failures=0;}
          emit('aid',{id:who,target:ids[patient],kit,passed,roll,mod,range:5,left:stock.kit,edge:true});
          return {target:ids[patient],kit,passed};
        });
      }
      // Stay by the casualty for the next turn if there is insufficient
      // movement to step back. This is still the west side of the ledge.
      if(free)own(i,who,'Dash',ref('Dash'),()=>({id:who,why:'return to line'}));
      const back=link.trail(path.end,far),charge=link.distance(deal.grid,back,rank);
      if(path.paid+charge<=speed+(free?day.party[i].p.speed:0))
        emit('assist-return',{id:who,target:ids[patient],paid:charge,back,rank});
      else{
        pc[i]=[...path.end,0];
        incoming.edgeHolder=who;
        emit('assist-hold',{id:who,target:ids[patient],point:path.end});
      }
      return true;
    }
    // Only after an observed injury at the ledge, and never reach through
    // a corner or take a second movement allowance while the snake acts.
    function moveForAid(i,rd,speed){
      const id=ids[i],a=day.party[i];
      if(!deal.extend||snake.e.hp||pc[i][1]>=12)return false;
      const unstable=pcOrder.find(j=>!saved(ids[j])&&!day.party[j].dead&&!day.party[j].hp&&!day.party[j].stable&&
        pc[j][0]===9&&pc[j][1]===6);
      if(unstable==null||feet(pc[i],pc[unstable])<=5||!incoming.debris)return false;
      if(i===1&&a.bonus&&a.slots[0]>0&&a.prepared.has('Healing Word'))return false;
      if(pc.some((p,k)=>k!==i&&!saved(ids[k])&&p[0]===10&&p[1]===6))return false;
      const m=link.connect(pc[i],pc[unstable],deal.grid);
      if(m.paid>speed||m.end[0]!==10||m.end[1]!==6)return false;
      const from=pc[i];pc[i]=slope.slice();
      emit('east-approach',{id,rd,from,to:pc[i],paid:m.paid,speed,path:m.path,target:ids[unstable]});
      return true;
    }
