  function survey(){
    const crew=atWork().map(id=>{
      const a=actor(id),i=ids.indexOf(id),p=a.p;
      const ranged=i===3?held('Shortbow')===id&&held('Arrows (20)')===id&&stock.arrows>0:
        p.cls==='Ref'?held('ref-bow')===id&&held('ref-ammo')===id&&stock.reserve>0:
        h.party.actors[i].sourceInventory.some(t=>t.resource===['Ray of Frost','Sacred Flame','Eldritch Blast'][i]&&t.families.includes('cantrip'));
      return {id,hp:a.hp,max:p.hp,ac:p.ac,speed:p.speed,stealth:p.mod.Stealth,ranged,
        mail:selected(picks[level][i]).armor==='Scale Mail'};
    });
    const lead=surveyRules.leader(crew);
    const names=crew.map(m=>m.id);
    const litPlan=names.some(id=>held(id+'-torch')===id&&held(id+'-tinderbox')===id)||
      names.includes('cleric')&&(lightUntilHere()||!!spell(view('cleric').observation,'Light'));
    const help=names.some(id=>held("Healer's Kit")===id&&stock.kit>0)||
       (names.includes('cleric')&&actor('cleric').prepared.has('Healing Word')&&actor('cleric').slots[0]>0);
    const status=trip.survey={members:crew,lead:lead.id,light:litPlan,help,start:s.now,walks:[],outcome:null};
    const roll=(size,...keys)=>face(deal.seed,size,'post-entry',...keys);
    const path=(phase,from,to)=>{
      const result=board.walk({grid:deal.grid,start:from,budget:lead.speed,occupied:surveyRules.behind.slice(0,crew.length-1),
         blocked:[],goal:p=>p[0]===to[0]&&p[1]===to[1],allowed:p=>board.inside(p)!=='kennel'});
      need(result.need===result.paid&&result.paid<=lead.speed&&result.path.length===1,'scouting path');
      const order={phase,from,to,feet:result.paid,speed:lead.speed};
      status.pending=order;
      const option=view(lead.id).attempts.find(v=>v.adapterId==='bank-move');
      need(option,'no approach');
      const elapsed=start(lead.id,option);wait(s.now+elapsed);
      need(lastAction(lead.id)?.status==='completion'&&!status.pending,'unfinished movement');
    };
    const {corner,crossing}=surveyRules;
    path('out',crossing,corner);
    const guards=npc.postAt(corner);
    const observation=guards.map(t=>({at:t.point,weapon:t.weapon}));
    const incident=surveyRules.chance(guards,lead,'out',roll);
    status.outbound=incident;
    status.report=observation;
    status.plan=surveyRules.decide({members:crew,report:observation,light:litPlan,help,escape:true,immediate:false});
    // A witnessed movement starts initiative, even for a party planning to leave.
    const contact=(reason,check,point)=>{
      status.outcome=reason;status.point=point;status.combatAt=s.now;
      const disengage=status.plan==='signal-back'&&(!litPlan||!help||deal.recon==='escape');
      status.disengage=disengage;
      npc.scoutArrival({id:lead.id,point,check,disengage,reason});
      return true;
    };
    if(incident.seen)return contact('outbound',incident,corner);
    if(status.plan==='commit')return contact('chosen',incident,corner);
    if(deal.recon==='strict')return contact('immediate',incident,corner);
    path('back',corner,crossing);
    const onReturn=surveyRules.chance(guards,lead,'back',roll);
    status.inbound=onReturn;
    if(onReturn.seen&&deal.recon!=='quiet')return contact('inbound',onReturn,crossing);
    status.outcome='unseen';status.together=s.now;
    return false;
  }
  function lightUntilHere(){return light>s.now+12;}
  action('bank-move','movement',o=>yes(trip.survey?.lead===o.actorId&&trip.survey.pending&&
      here(o.actorId,'threshold')&&!s.nativeActive),ctx=>{
    const step=trip.survey.pending;
    need(ctx.now===ctx.startedAt+6&&together('threshold')&&step.feet<=step.speed,'lost time');
    return apply([],{...step,fromTime:ctx.startedAt,at:ctx.now,id:ctx.actorId});
  },{channel:'exclusive',duration:()=>6,onApply:(_,{payload})=>{
    trip.survey.walks.push(payload);trip.survey.pending=null;
  }});
  function reapproach(){
    const u=trip.survey;
    need(!driver&&trip.meeting&&u?.outcome==='unseen'&&!trip.exit&&mobile().length===4&&
      mobile().every(k=>here(k,'junction')),'missing handoff');
    u.shared=s.now;u.meeting=structuredClone(trip.meeting);
    u.before=structuredClone(trip.look);
    trip.look=null;preparations.length=0;
    trip.revisit=s.now;npc.newApproach();
    mark('briefing');
  }
