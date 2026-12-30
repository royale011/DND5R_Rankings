  // Installed inside the B6 registry, after the ordinary attack and healing
  // bindings. Only the registry can pay actions or commit movement.
  const assignment=new Map();
  const extract=()=>response!=='clear' && openedAt!==null;
  const released=()=>extract()&&day.party.some(a=>!a.dead)&&day.party.every((a,i)=>a.dead||across(pc[i]))
    && (snakeStops||!active().some(r=>r.name==='Fire Snake'));
  const corridor=id=>threshold(pc[ids.indexOf(id)]);
  const evacuations=[];
  const freeAfter=(i)=>equipment.freeHands(ids[i])-Number(assignment.has(ids[i]));
  function burden(i,j){
    const id=ids[i];
    const weight=k=>{
      const items=projected.filter(o=>o.holder===ids[k]);
      return items.reduce((n,o)=>{
        const count=o.id==='Arrows (20)'?stock.arrows:o.id==='ref-arrows'?stock.reserve:null;
        const value=binding.extraction.weights[o.id];
        need(Number.isInteger(value),'unknown load '+o.id);
        return n+(count===null?value:count*5);
      },binding.extraction.pockets[k]);
    };
    return transport({strength:binding.extraction.strength[i],speed:day.party[i].p.speed,personal:weight(i),
      equipment:weight(j),body:binding.extraction.body[j],hands:equipment.freeHands(id),strict});
  }
  function releaseStale(){
    for(const [m,p] of assignment){
      const i=ids.indexOf(m),j=ids.indexOf(p);
      if(!able(day.party[i])||day.party[j].dead||day.party[j].hp>0||!near(pc[i],pc[j])
         ||across(pc[j])&&across(pc[i])){
        assignment.delete(m);
        note({action:'release-patient',actorId:m,patient:p,at:frame.now,sourceRef:ref('Grappling')});
      }
    }
  }
  function refAttack(i,view,focus){
    if(!frame||frame.paid||day.party[i].p.cls!=='Ref'||assignment.has(ids[i]))return false;
    const id=ids[i], actor=day.party[i], die=day.rd[i];
    const available=active().filter(q=>near(q.xy,pc[i],80));
    const t=available.find(r=>r.id===focus)??available.sort((a,b)=>gap(a.xy,pc[i])-gap(b.xy,pc[i]))[0];
    if(!t)return false;
    const melee=near(t.xy,pc[i]),name=melee?'Dagger':'Shortbow',weapon=melee?'ref-dagger':'ref-bow';
    if(!melee&&(!stock.reserve||position('ref-arrows').holder!==id))return false;
    if(position(weapon).holder!==id)return false;
    const extra=melee?0:1, inHand=equipment.hands(id).includes(weapon);
    if(freeAfter(i)<extra+Number(!inHand)){
      if(frame.objectUsed)return false;
      const spare=equipment.hands(id).find(s=>s!==weapon);
      if(!spare)return false;
      manipulate(i,{kind:'stow',item:spare,channel:'object'});
    }
    if(freeAfter(i)<extra+Number(!inHand))return false;
    own(i,id,'Ref '+name,ref(name),()=>{
      if(!inHand)manipulate(i,{kind:'draw',item:weapon},true);
      need(equipment.hands(id).includes(weapon)&&freeAfter(i)>=extra,'unpaid reference weapon');
      if(!melee)stock.reserve--;
      const edge=actor.prone||poison.has(id)||!melee&&closeHostiles(pc[i])?-1:0;
      const hit=attackRoll(die,actor.p.stat[1]+(proficient?actor.p.pb:0),t.e.m.ac,edge,20,actor,t.e);
      const damage=hit?enemyDamage(t,[part('piercing',die.sum(hit,melee?4:6)+actor.p.stat[1])]):null;
      if(hit&&melee&&t.name==='Fire Snake')note({action:'Heated Body',actorId:id,sourceRef:ref(t.name),
        ...injury(fromPC(i),[part('fire',day.r.die(6))])},t.name);
      return {target:t.id,range:gap(t.xy,pc[i]),edge,hit:!!hit,damage,proficient,arrows:stock.reserve};
    });
    return true;
  }
  function exitMove(i,v,route,patient,rate){
    const id=ids[i];
    const fresh=checkMove(v,patient,route.paths[0].to,frame.movement*rate,frame.detached===true);
    need(fresh&&!fresh.provoke&&fresh.feet/rate<=frame.movement+1e-6,'invalid withdrawal');
    const spent=fresh.feet/rate;
    const available=frame.movement;
    frame.movement=Math.max(0,frame.movement-spent);
    if(frame.movement<1e-5)frame.movement=0;
    for(const seg of fresh.paths){
      const j=ids.indexOf(seg.id);
      need(gap(seg.from,pc[j])<1e-6&&(j===i||assignment.get(id)===seg.id),'unpaid passenger');
      const x=seg.to;
      pc[j]=[...x];
      if(atVent.has(seg.id)&&!near(x,vent)){
        emit([transfer(VENT,B6,seg.id,projected)],{action:'leave-vent',actorId:seg.id});
        atVent.delete(seg.id);
      }
      if(threshold(x)&&position(seg.id).at===B6){
        emit([transfer(B6,'threshold',seg.id,projected)],{action:'reach-door',actorId:seg.id});
      } else if(!threshold(x)&&position(seg.id).at==='threshold'){
        emit([transfer('threshold',B6,seg.id,projected)],{action:'return-for-ally',actorId:seg.id});
      }
    }
    const detail={action:'withdrawal',actorId:id,paths:fresh.paths,spent,available,
      rate,remaining:frame.movement,detached:!!frame.detached,sourceRef:ref('creature-space')};
    note(detail);
    evacuations.push({at:frame.now,id,tow:patient?.id??null,spent});
    releaseStale();
  }
  function mobility(i,action){
    const a=day.party[i],id=ids[i],bonus=a.p.cls==='Rogue'&&a.bonus;
    need(bonus||!frame.paid,'no action for '+action);
    const detail={actorId:id,action,sourceRef:ref(action)};
    if(bonus) {
      need(a.p.level>=2,'no Cunning Action');
      a.bonus=false;
      note({...detail,channel:'bonus',feature:ref('Cunning Action')});
    } else own(i,id,action,ref(action),()=>({actorId:id,channel:'main'}));
    if(action==='Dash')frame.movement+=a.p.speed;
    else frame.detached=true;
  }
  function decideExit(i,v){
    const id=ids[i], a=day.party[i];
    const blocked=[];
    if(strict)for(const [m,b] of v.allies.entries())if(b.canAct)
      for(const [j,k] of v.allies.entries())if(k.down&&!k.dead&&burden(m,j).method==='blocked'&&equipment.freeHands(b.id))
        blocked.push(b.id+'/'+k.id);
    const intent=intention(v,{mode:response,tow:[...assignment],blocked});
    if(frame.intent!==intent.kind){
      note({action:'withdrawal-choice',actorId:id,choice:intent,seen:{point:v.point,foes:v.foes,allies:v.allies,main:v.main,bonus:v.bonus}});
      frame.intent=intent.kind;
    }
    const patient=intent.kind==='carry'?v.allies.find(x=>x.id===intent.target):null;
    const seek=intent.kind==='reach'?v.allies.find(x=>x.id===intent.target):null;
    const charge=v.main||a.p.cls==='Rogue'&&v.bonus;
    const fire=v.foes.find(t=>t.name==='Fire Snake');
    function cover(focus){
      if(!v.main||assignment.has(id))return false;
      if(refAttack(i,v,focus?.id))return true;
      const options=focus?[{...v,foes:[focus]},v]:[v];
      for(const q of options){
        const d=chooseFungiAction(q);
        if(d.kind==='attack'){attack(i,d);return true;}
        if(d.kind==='cast'){executeCast(i,d);return true;}
        if(d.kind==='stow'&&d.channel==='object'){manipulate(i,d);return true;}
      }
      // A rear guard can use the same ordinary blade option as an
      // adventurer inside the cave. Recheck the entire observed route,
      // including reach and any other opponents, before changing position.
      if(v.movement>1e-5 && frame.legs<4 && fire && !seek) {
        const u=a.p.cls==='Ref'?{...v,weapons:[
          {id:'ref-dagger',name:'Dagger',ready:true},
          {id:'ref-bow',name:'Shortbow',ammunition:{count:stock.reserve,onPerson:position('ref-arrows').holder===id}}]}:v;
        const q=bladeStep(u,moveOffer);
        if(q&&q.target===fire.id){
          const step=checkMove(v,null,q.to,v.movement,!!frame.detached);
          if(step&&!step.provoke){
            note({action:'blade-after-exit',actorId:id,target:fire.id});
            frame.legs++;exitMove(i,v,step,null,1);return true;
          }
        }
      }
      return false;
    }
    if(seek&&near(v.point,seek.point)){
      if(!v.main)return false;
      const j=ids.indexOf(seek.id);
      if(!equipment.freeHands(id)&&!frame.objectUsed&&v.hands.length){
        manipulate(i,{kind:'stow',item:v.hands[0],channel:'object'});return true;
      }
      const load=burden(i,j);
      if(!equipment.freeHands(id)||load.method==='blocked')return cover(fire);
      need(day.party[j].hp===0&&!day.party[j].dead&&!Array.from(assignment.values()).includes(seek.id),
        'invalid downed target');
      own(i,id,'grapple-rescue',ref('Unarmed Strike'),()=>{
        assignment.set(id,seek.id);
        return {actorId:id,target:seek.id,feet:gap(pc[i],pc[j]),load,sourceRef:ref('Grappling'),
          save:'automatically fails STR/DEX while unconscious',condition:ref('Unconscious')};
      });
      return true;
    }
    if(intent.kind==='rear')return cover(fire);
    if(intent.kind==='cover'&&cover(fire))return true;
    if(intent.kind==='screen'&&cover(fire))return true;
    const rate=patient?Math.min(.5,burden(i,ids.indexOf(patient.id)).pace/v.speed):1;
    if(rate<=0)return false;
    const dist=seek?range(v.point,seek.point)-5:Math.max(v.point[0],patient?.point[0]??-Infinity)+20;
    if(dist<=1e-6)return false;
    if(frame.movement<=1e-5){
      if(charge){mobility(i,'Dash');return true;}
      return cover(fire);
    }
    const q=path(v,{patient,seek,feet:frame.movement*rate,disengaged:!!frame.detached,allowDisengage:charge});
    if(q?.provoke){mobility(i,'Disengage');return true;}
    if(q&&frame.legs<4){
      frame.legs++;exitMove(i,v,q,patient,rate);return true;
    }
    if(!patient&&cover(fire))return true;
    return false;
  }
