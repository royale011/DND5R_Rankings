  const v=view(i,true);
  let choice=delta.light(v,chooseSteading(v));
  if(r.id==='warlock'&&choice.bonus?.name!=='Healing Light'){
    const plan=delta.alternative(v,choice,'before',budget);
    if(plan?.approach){
      const patient=byId.get(plan.target);
      // A proposal is not a free reposition. Only a simple visible ray in
      // the exterior is supported. Use the real obstruction / reaction loop.
      if(r.area==='outside'&&patient.area==='outside'&&Math.abs(r.xy[2]-patient.xy[2])<=EPS){
        const to=approachPoint(r,patient,59.5);
        if(to){
          const old=r.xy.slice(),charged=moveBody(r,to,budget,{area:'outside'});
          need(charged>=0&&charged<=budget+EPS,'unpaid approach');
          const arrived=!interrupted(r)&&visible(r,patient)&&near(r,patient,60);
          note({action:'approach patient',id:r.id,target:plan.target,old,to:r.xy.slice(),budget,charged,arrived});
          if(arrived&&r.actor.bonus&&!frame.bonus&&!patient.actor.dead)bonusAction(r,plan);
          if(!interrupted(r)&&!frame.main)own(r,'Dodge',ref('Dodge'),()=>{r.dodge=true;return {};});
          return true;
        }
      }
    } else if(plan)choice={...choice,bonus:plan};
  }
