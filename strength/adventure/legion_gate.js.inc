 // A failed attempt disclosed a cost. One supported reconsideration,
 // under the same gate and actual clock. No forecast of the next roll.
 if(phase.stop==='reassess'&&id===W&&current().own.state.hp&&
    carries(current(),key)&&current().visible.at===name+'-rim'&&
    !current().visible.enemies.some(e=>!e.down)){
   const request=role(current(),name);
   const intervention={at:request.at,loss:worst,start:current().own.state.hp,choice:rescue};
   phase.audit=intervention;
   const offer=(actor,op,fields)=>{
     let chosen=null;
     p.turn(actor,v=>{
       if(chosen)return null;
       chosen=v.attempts.filter(d=>d.adapterId===op&&d.route==='slot'&&d.target===fields)
         .sort((a,b)=>a.rank-b.rank)[0]??null;
       return chosen;
     });
     return !!chosen;
   };
   const standBy=actor=>{
     if(p.view(actor).own.state.hp)return true;
     if(!p.view(C).visible.people.some(x=>x.id===actor&&!x.conscious))return false;
     if(!offer(C,'cast-healing-word',actor))return false;
     if(!carries(p.view(actor),key))select(p,actor,'take',{item:key});
     if(p.view(actor).visible.prone)select(p,actor,'stand');
     if(!carries(p.view(actor),key))select(p,actor,'take',{item:key});
     return !!p.view(actor).own.state.hp;
   };
   if(rescue==='relay'&&name==='g31'){
      const next=p.view(A);
      // Only volunteer if told what happened, present and in a condition
      // to handle more than the observed loss. No free key or instruction.
      if(next.own.state.hp>worst&&next.visible.at===request.location&&next.visible.people.some(e=>e.id===W&&e.conscious)){
         if(!knows(next,'need-disruption')||!knows(next,'black-gate-nature'))explain(p);
         if(knows(p.view(A),'need-disruption')&&knows(p.view(A),'black-gate-nature')){
            give(W,A);
            const ready=role(p.view(A),name);
            intervention.ready=ready;
            if(ready.holds&&ready.alive&&ready.rim&&ready.how&&ready.why){
               intervention.taken=!!select(p,A,'disrupt',{gate:name});
               const ok=p.view(A).facts.some(f=>f.subject===name&&f.predicate==='disrupted');
               intervention.confirmed=ok;
               if(standBy(A)&&carries(p.view(A),key))give(A,W);
            }
         }
      }
   }else{
      if(current().own.state.hp<=worst&&p.view(C).visible.people.some(t=>t.id===W&&t.conscious)){
         intervention.treated=offer(C,'cast-healing-word',W);
      }
      intervention.ready=role(current(),name);
      intervention.before=current().own.state.hp;
      if(intervention.before>worst&&intervention.ready.holds&&intervention.ready.rim){
         intervention.taken=!!select(p,W,'disrupt',{gate:name});
         intervention.confirmed=current().facts.some(f=>f.subject===name&&f.predicate==='disrupted');
         standBy(W);
      }
   }
   intervention.exit=role(current(),name);
 }
