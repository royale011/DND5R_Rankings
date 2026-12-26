    // Controlled first round following contact. Same positions and incoming
    // threats. Stand if able, aid an actual casualty and defend in place.
    const defending=new Set();
    const aid=deal.response==='aid';
    const recordResponse=e=>observedPost.replies.push({at:frame.now,...e});
    function respond(_,i){
      const a=day.party[i],id=ids[i];
      if(!able(a))return true;
      need(localPC(i)&&a.p.speed>=15,'absent or unable to stand');
      if(prone.has(id)){
        prone.delete(id);
        recordResponse({action:'stand',id,cost:a.p.speed/2});
      }
      const fallen=()=>party.filter(m=>{
        const b=day.party[ids.indexOf(m.id)];
        return !b.hp&&!b.dead;
      });
      const pick=options=>peer(id,1,'H2-aid',options,m=>m.id,m=>shotDistance(pc[i],pc[ids.indexOf(m.id)]));
      if(aid&&i===1&&a.bonus){
        const patient=pick(fallen().filter(m=>shotDistance(pc[i],pc[ids.indexOf(m.id)])<=60));
        if(patient){
          const rank=cast(i,'Healing Word',1);
          if(rank){
            const amount=dice(4,'restore',id,patient.id,0)+dice(4,'restore',id,patient.id,1)+a.p.prime;
            need(rank===1,'unbound higher casting');
            const restored=heal(patient.id,amount,frame.now);
            recordResponse({action:'Healing Word',id,target:patient.id,rank,amount,restored});
            events({action:'Healing Word',id,channel:'bonus',target:patient.id,rank,amount,restored,sourceRef:ref('Healing Word')});
          }
        }
      }
      const patient=aid&&pick(fallen().filter(m=>{
        const j=ids.indexOf(m.id);
        return !day.party[j].stable&&shotDistance(pc[i],pc[j])<=5;
      }));
      if(patient){
        const target=day.party[ids.indexOf(patient.id)];
        const kit=stock.kit>0&&held("Healer's Kit")===id;
        const name=kit?"Healer's Kit":'Help';
        own(i,id,name,ref(name),()=>{
          const face=kit?null:dice(20,'stabilize',id,patient.id);
          const bonus=a.p.mod.Medicine;
          need(kit||Number.isInteger(bonus),'unverified medicine modifier');
          const passed=kit||face+bonus>=10;
          if(kit)stock.kit--;
          if(passed){target.stable=true;target.successes=0;target.failures=0;}
          recordResponse({action:name,id,target:patient.id,face,bonus,passed});
          return {target:patient.id,face,bonus,passed};
        });
      }else own(i,id,'Dodge',ref('well-dodge'),()=>{
        defending.add(id);recordResponse({action:'Dodge',id});return {};
      });
      return true;
    }
