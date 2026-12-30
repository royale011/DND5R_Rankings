      const initial=log.find(t=>t.type==='leg'&&t.from==='h6').ids;
      const reduced=initial.some(name=>!mobile().includes(name));
      const ours=i=>h.party.actors.find(m=>m.id===i).io.snapshot().state.inventory;
      const committed=()=>conscious().some(i=>ours(i).held.some(t=>['red-a','red-b','chief-draught'].includes(t)));
      const lifesaver=()=>conscious().some(id=>{
        const a=actor(id);return a.slots.some(Boolean)&&
          ['Cure Wounds','Healing Word'].some(z=>a.prepared.has(z))&&held(id+'-pouch')===id;
      });
      const caller=speaker();
      const request={audience:frontDesk(),sharedLanguage:true,activeDeal:permissions.accepted,
        able:!!caller&&able(actor(caller))&&ours(caller).canSpeak,knownAid:null,available:lifesaver()||committed(),asked:assistance.asked};
      const query=askForCare(request);
      record('care-intent',{request,query,caller,word,people:mobile(),missing:reduced,group:body(),stock});
      if(query){
        assistance.query=query;assistance.speaker=caller;assistance.terms=word;
        if(!step(caller,'request-care'))return end('no-care-contact');
        if(assistance.notice==='take'){
          const line=npc.marchOrder();
          const fire=log.findLast(v=>v.type==='ignite'&&v.light===light);
          if(fire&&line.includes(fire.id)){line.splice(line.indexOf(fire.id),1);line.unshift(fire.id);}
          const who=chooseBearer(line,deal.care.seat);
          assistance.assignee=who;
          record('care-plan',{line,who,space:roomFor(who)});
          if(!step(who,'collect-care'))record('care-not-received',{who});
          else{
            need(ours(who).held.includes(chiefBottle)&&held(chiefBottle)===who,'unpaid delivery');
            assistance.transfer=who;deal.aidOwner=who;
            record('care-handed',{who,start:assistance.collectedAt,held:held(chiefBottle)});
          }
        }
        if(assistance.notice==='treat-here'){
          const hurt=conscious().filter(id=>actor(id).hp<equipped(id).hp)
            .sort((a,b)=>actor(a).hp/equipped(a).hp-actor(b).hp/equipped(b).hp);
          if(hurt.length)step(hurt[0],'care-local');
        }
      }
      const facts={word,missing:reduced,spell:lifesaver(),held:committed()};
      const consent=resumeWithAid(facts);
      const route=consent?tryAgain({...view,fit:mobile().filter(id=>actor(id).hp*2>equipped(id).hp).length,
        seconds:END-s.now}):'home';
      record('care-decision',{facts,order:route,support:assistance.notice});
