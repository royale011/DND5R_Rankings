      // No waiting for a future healing roll. First aid needs a real hand
      // within five feet of an unstable casualty, on this side of the ledge.
      const target=pcOrder.find(j=>!saved(ids[j])&&!day.party[j].dead&&!day.party[j].hp&&
            !day.party[j].stable&&feet(pc[i],pc[j])<=5);
      if(target!=null){
        const kit=held("Healer's Kit")===id&&stock.kit>0;
        const action=kit?"Healer's Kit":'Help';
        own(i,id,action,ref(action),()=>{
          const roll=kit?null:d(20,'medicine',rd,id,ids[target]),mod=a.p.mod.Medicine;
          need(Number.isInteger(mod),'absent medicine skill');
          const passed=kit||roll+mod>=10;
          if(kit)stock.kit--;
          if(passed){const b=day.party[target];b.stable=true;b.successes=0;b.failures=0;}
          emit('aid',{id,kit,roll,mod,target:ids[target],passed,range:feet(pc[i],pc[target]),left:stock.kit});
          return {id,kit,passed};
        });
        return true;
      }
