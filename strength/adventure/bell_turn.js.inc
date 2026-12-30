  function npcTurn(){
    if(!confronted||!alive()||asleep)return;
    const knowsBell=attention==='both'||attention==='chime';
    const knowsRod=attention==='both'||attention==='rod';
    let travel=row.speed.walk, last=null,spent=false,used=false;
    const figures=()=>ids.filter(id=>see(id)&&pc(id).hp>0).map(id=>({
      id,at:at(id),feet:range(id),rod:held(id,'rod'),chime:held(id,'chime')
    }));
    const floor=()=>knowsBell&&!promised&&hand!=='chime'?loose():null;
    const where=depth=>approach(Math.abs(depth-x),travel,figures().some(v=>v.feet<=5));
    const close=(spot,reason)=>{
      const {feet,reachable}=where(spot);
      if(!reachable)return false;
      if(feet){
        const from=x;x+=Math.sign(spot-x)*feet;travel-=feet;
        note('vecna-move',{from,to:x,travel,reason});
      }
      return true;
    };
    const manipulate=before=>{
      const ground=floor();
      if(ground===null||!knowsBell)return;
      const {reachable}=where(ground);
      const plan=handling({strategy,hand,spent,before,reachable});
      note('access-window',{round,ground,x,travel,hand,spent,before,plan,reachable,
        pinned:figures().some(v=>v.feet<=5),gap:Math.abs(x-ground)});
      if(plan==='leave')return;
      if(!close(ground,'chime'))throw Error('unreachable chime');
      if(plan==='cover')return;
      const prior=hand;
      spent=true;
      if(plan==='utilize')used=true;
      if(plan==='stow')hand='empty';
      else {hand='chime';promised=true;}
      note('object-budget',{round,ground,x,travel,prior,hand,used,plan,before});
    };
    const decide=part=>{
      const positions=figures();
      const read=consider({strategy,knowsBell,knowsRod,observed,choices:positions,
        blade:hand,travel,spent,melee:part!=='fate'});
      note('appraise',{round,part,x,hand,spent,travel,positions,...read});
      const options=positions.map(({at,...p})=>p);
      return observer.decide(round,part,options,travel,last,read.shift);
    };
    note('defender-start',{round,x,hand});
    manipulate(true);
    if(used)return;
    if(npcPolicy==='rotten-fate'){
      const target=decide('fate');
      if(!target)return;
      const result=check20(dice.begin('rotten',target),target)+saves(target,2), raw=dice.sum(8,8)+60;
      const applied=harm(target,result>=22?Math.floor(raw/2):raw);
      note('rotten-fate',{target,raw,applied,result,dc:22});
      last=target;
      // A loose item can be reached only after a real fall. Picking it
      // up occupies the sole hand for the remainder of this turn.
      if(hand==='empty'||strategies[strategy].action==='release')manipulate(false);
    }
    for(let i=0;i<(npcPolicy==='rotten-fate'?2:1);i++){
      if(hand==='chime')break;
      if(hand==='empty'){
        if(spent||floor()!==null)break;
        hand='dagger';spent=true;note('draw-dagger',{round,part:i});
      }
      const target=decide('blade'+i);
      if(!target||!close(at(target),'blade'))break;
      if(!see(target)||pc(target).hp<=0||range(target)>5)throw Error('blade not in reach');
      const test=attack(dice.begin('blade',target,i),13,armor(target),foreseen(target)), n=test.critical?2:1;
      const raw=test.hit?dice.sum(n,4)+5+dice.sum(2*n,8):0;
      harm(target,raw,test.critical);if(test.hit)entropic.add(target);
      note('afterthought',{target,...test,raw});
      last=target;
      if(strategies[strategy].action==='release')manipulate(false);
    }
    if(floor()!==null&&!spent)manipulate(false);
  }
