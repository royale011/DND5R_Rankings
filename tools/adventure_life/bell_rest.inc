  function recoverShort(id){
     const member=pc(id),was=[member.hp,member.hd,member.slots.slice(),member.di??false];
     const {recovery}=party.rests.finish(id);
     const prior=dice.die,choices=[];
     dice.die=(n)=>{
        need(n===member.p.hitDieFaces,'non HD draw during short rest');
        const roll=balconyFace(seed,n,'ritual-rest',id,choices.length);
        choices.push(roll);return roll;
     };
     try{
        need(party.rests.apply(recovery).status==='applied','native rest not applied');
        if(member.p.cls==='Ref'){
            need(was[0]===member.hp&&was[1]===member.hd&&member.p.hitDieFaces===8,'duplicate control recovery');
            while(member.hp>0&&member.hp<member.p.hp-2&&member.hd>0){
              member.hd--;member.hp=Math.min(member.p.hp,member.hp+Math.max(1,dice.die(8)+member.p.stat[2]));
            }
        }
     }finally{dice.die=prior;}
     const after=[member.hp,member.hd,member.slots.slice(),member.di??false];
     need(was[1]-after[1]===choices.length&&after[3]===was[3],'short rest reset DI or lost HD');
     note('personal-short-rest',{id,was,choices,after,faces:member.p.hitDieFaces,mod:member.p.stat[2]});
  }
