          incoming.debris=true;
          const rolled=[d(6,'rock',id,0),d(6,'rock',id,1)],harm=rolled[0]+rolled[1];
          pc[i]=ledge;
          const danger=ids.filter((who,k)=>!saved(who)&&link.inFall(pc[k],deal.edgeRule));
          const fall={id,people:[],shape:deal.edgeRule,rolled,harm,
            before:pc.map(p=>[...p]),passed:incoming.passed.slice(),snake:snake.e.hp};
          need(danger.includes(id)&&!fall.snake,'unexpected snake on ledge');
          for(const name of danger){
            const k=ids.indexOf(name),ally=day.party[k];
            const die=d(20,'rubble-save',name),mod=ally.p.save[1],save=die+mod;
            const damage=save>=10?Math.floor(harm/2):harm;
            fall.people.push({id:name,roll:die,mod,save,damage});
            if(k===i){test.save=save;test.harm=harm;}
            hazard(k,damage,'rubble');
            if(save<10)prone.add(name);
          }
          emit('collapse',fall);
          if(!able(a)||prone.has(id)||!day.party.every(able)){
            emit('held',{id,test,legs});return true;
          }
