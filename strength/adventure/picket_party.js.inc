    const runnerSeen=(id,r)=>known.has(id+'/'+r.id);
    const hostiles=id=>living().filter(r=>see(id,pos(r)));
    const lostSighting=id=>[...known].some(([k])=>k.startsWith(id+'/')&&
      !hostiles(id).some(r=>k===id+'/'+r.id));
    const spotted=id=>hostiles(id).filter(r=>runnerSeen(id,r));
    function dodge(i){
      const id=ids[i];
      own(i,id,'Dodge',ref('well-dodge'),()=>{defending.add(id);log('dodge',{id});return {};});
    }
    function triage(i,rd){
      const id=ids[i],a=hero(id);
      const fallen=()=>squad().filter(k=>hero(k).hp===0);
      const best=list=>peer(id,rd,'post-casualty',list,k=>k,k=>dist(spot(id),spot(k)));
      if(i===1&&a.bonus){
        const target=best(fallen().filter(k=>dist(spot(id),spot(k))<=60&&see(id,spot(k))));
        if(target){
          const rank=cast(i,'Healing Word',1);
          if(rank){
            need(rank===1,'unbound cast');
            const n=dice(4,'word',id,rd,target,0)+dice(4,'word',id,rd,target,1)+a.p.prime;
            const healed=heal(target,n,frame.now);
            log('heal',{id,target,healed,share:'bonus',point:spot(id),patient:spot(target)});
            events({action:'Healing Word',id,target,healed,rank,sourceRef:ref('Healing Word')});
            tempers.add(id);
          }
        }
      }
      const target=best(fallen().filter(k=>!hero(k).stable&&dist(spot(id),spot(k))<=5));
      if(target){
        const kit=held("Healer's Kit")===id&&stock.kit>0;
        const action=kit?"Healer's Kit":'Help',actor=hero(target);
        own(i,id,action,ref(action),()=>{
          const test=kit?null:dice(20,'aid',id,rd,target);
          const passed=kit||test+a.p.mod.Medicine>=10;
          if(kit)stock.kit--;
          if(passed){actor.stable=true;actor.failures=actor.successes=0;}
          log('aid',{id,target,kit,test,passed,point:spot(id),patient:spot(target)});
          return {target,passed};
        });
        return true;
      }
      return false;
    }
    function offHand(i,rd){
      const id=ids[i],a=hero(id);
      if(i===2&&a.bonus&&held('warlock-pouch')===id&&!a.temp&&
           hostiles(id).some(r=>!runnerSeen(id,r)&&dist(spot(id),pos(r))<=30)){
        const cost=a.can('Armor of Agathys',1,{adventureFamily:'slot',material:true});
        if(cost&&a.pay('Armor of Agathys',cost)){
          need(cost[1]===1,'unexpected pact slot');a.bonus=false;a.temp=5;frostUntil=frame.now+3600;
          log('armor',{id});events({action:'Armor of Agathys',id,rank:1,sourceRef:ref('Armor of Agathys')});
        }
      }
    }
    function counter(i,r,rd){
      const id=ids[i],a=hero(id),p=a.p;
      const d=dist(spot(id),pos(r)),melee=d<=5;
      const martial=i===3||p.cls==='Ref',sub=p.cls==='Ref';
      const missile=p.cls==='Wizard'&&d<=120&&cast(i,'Magic Missile',1);
      let weapon;
      if(missile)weapon='Magic Missile';
      else if(martial){
        weapon=sub?(melee?'Dagger':'Shortbow'):(melee?'Rapier':'Shortbow');
        const item=sub?(melee?'ref-dagger':'ref-bow'):weapon;
        if(!melee&&(d>80||(sub?stock.reserve:stock.arrows)<=0||held(sub?'ref-ammo':'Arrows (20)')!==id))return false;
        if(held(item)!==id){
          const drop=dropped.get(item);
          if(!drop||drop.owner!==id||drop.zone!==zone||held(item)!==null||shotDistance(pc[i],drop.point)>5)return false;
          frame.events.push({adapterId:'ambush-source',effects:[{kind:'custody',entityId:item,fromHolder:null,
            toHolder:id,at:zone}],detail:{action:'retrieve-dropped-weapon',id,weapon:item,point:drop.point}});
          dropped.delete(item);log('pickup',{id,item});
        }
        if(sub){if(typeof subWeapon!=='undefined')subWeapon=item;else need(false,'reference binding');}else rogueWeapon=item;
      }else{
        weapon=['Ray of Frost','Sacred Flame','Eldritch Blast'][i];
        if(d>(i===2?120:60)||cast(i,weapon,0)===null)return false;
      }
      const selected=r.id;
      if(!missile&&i!==1&&r===sentries[2]&&r.reaction){
        const options=living().filter(s=>s!==r&&dist(pos(r),pos(s))<=5);
        const other=peer(r.id,rd,'swap-'+id,options,g=>g.id);
        if(other){
          log('redirect',{id:r.id,other:other.id,from:pos(r),to:pos(other)});
          [r.xy,other.xy]=[other.xy,r.xy];r.reaction=false;r=other;
        }
      }
      const localDie=(size,...tags)=>dice(size,'counter',rd,id,weapon,r.id,...tags);
      own(i,id,weapon,ref(weapon),()=>{
        let amount=0,extra=false,faces=[],edge=0,hit=false,critical=false;
        const cover=board.cover(spot(id),pos(r));
        const ac=r.e.m.ac-(r!==sentries[2]&&style!=='shield'?2:0)+cover;
        if(missile){
          hit=true;
          for(let j=0;j<missile+2;j++)amount+=1+localDie(4,'darts',j);
        }else if(i===1){
          faces=[localDie(20,'save')];hit=faces[0]+r.e.m.save[1]<p.dc;
          if(hit)amount=localDie(8,'harm',0);
        }else{
          if(martial&&!melee){if(sub)stock.reserve--;else stock.arrows--;}
          edge=(r.guarded||(!martial||!melee)&&threat(spot(id)))?-1:0;
          faces=[localDie(20,'hit',0),...(edge?[localDie(20,'hit',1)]:[])];
          const face=Math.min(...faces),mod=martial?p.stat[1]:p.prime;
          critical=face===20;hit=critical||face!==1&&face+mod+p.pb>=ac;
          if(hit){
            const size=martial?(melee?sub?4:8:6):i===2?10:8;
            amount=localDie(size,'harm',0)+(critical?localDie(size,'harm',1):0)+(martial?mod:0);
            extra=i===3&&!edge&&up().some(k=>k!==id&&dist(spot(k),pos(r))<=5);
            if(extra)amount+=localDie(6,'sneak',0)+(critical?localDie(6,'sneak',1):0);
            if(weapon==='Ray of Frost')r.speedUntil=i;
          }
        }
        const chase=runnerSeen(id,r);
        const before=r.e.hp;
        log('counter',{id,selected,target:r.id,from:spot(id),to:pos(r),weapon,d,cover,ac,hit,amount,
          before,critical,extra,edge,faces,chase});
        if(hit){markHit(r,amount);tempers.add(id);}
        return {target:r.id,amount,hit,critical};
      });
      return true;
    }
    function second(i,rd){
      const id=ids[i],a=hero(id);
      if(!able(a))return true;
      let movement=a.p.speed;
      if(prone.has(id)){movement/=2;prone.delete(id);log('rise',{id,paid:movement});}
      if(triage(i,rd))return true;
      const marked=spotted(id),remaining=hostiles(id).filter(r=>!runnerSeen(id,r));
      const strong=up().filter(k=>hero(k).hp*2>hero(k).p.hp).length;
      const vital=squad().some(v=>!able(hero(v)));
      const hasTrail=lostSighting(id);
      const request={style,ready:up().length,wounded:up().length-strong,alliesDown:vital,
        hostiles:remaining.length+marked.length,threatened:remaining.length>0,
        runner:marked.length>0,trail:hasTrail,licensed:continuing&&!recall&&up().length===3&&strong>=2,round:rd};
      const action=decision.intention(request);
      if(note.opening===null)note.opening=frame.now;
      if(action==='secure'&&note.marked==null)note.marked=frame.now;
      log('decide',{id,action,request,seen:marked.map(t=>t.id),point:spot(id)});
      const move=(plan,reason)=>{
        if(plan.paid)travel(id,plan,movement,reason);
      };
      if(action==='leave'||recall&&!vital){
        recall=true;
        const plan=route(spot(id),movement,board.rally,true,id,p=>board.inside(p)!=='kennel');
        own(i,id,'Disengage',ref('Disengage'),()=>{log('disengage',{id});return {};});
        move(plan,'withdraw');return true;
      }
      if(action==='occupy'){
        const plan=route(spot(id),movement,board.atPost,true,id,p=>board.inside(p)!=='kennel');
        if(!threat(spot(id))&&plan.path.slice(0,-1).every(v=>!threat(v.point)))move(plan,'occupy');
        if(board.atPost(spot(id))&&note.held==null)note.held=frame.now;
        dodge(i);return true;
      }
      if(action==='hold'||action==='care'){
        if(!vital&&!remaining.length){
          const plan=route(spot(id),movement,board.atPost,true,id,p=>board.inside(p)!=='kennel');
          if(!threat(spot(id))&&plan.path.slice(0,-1).every(v=>!threat(v.point)))move(plan,'hold');
          if(board.atPost(spot(id))&&note.held==null)note.held=frame.now;
        }
        dodge(i);return true;
      }
      if((action==='mouth'||action==='steps')&&hasTrail&&!marked.length&&!remaining.length){
        const goal=action==='mouth'?board.mouth:board.stairs;
        const hasAccess=goal(spot(id))||action==='steps'&&board.mouth(spot(id))&&up().some(k=>board.stairs(spot(k)));
        const maxGap=action==='mouth'?15:30;
        const near=k=>up().some(j=>j!==id&&dist(k,spot(j))<=maxGap);
        const dash=i===3&&day.lv>=2&&a.bonus;
        const chaseTo=goal=>route(spot(id),movement+(dash?a.p.speed:0),goal,true,id,p=>board.inside(p)!=='kennel'&&near(p)&&
            (action==='steps'||!board.stairs(p)));
        let plan=chaseTo(goal);
        if(action==='steps'&&(hasAccess||plan.need===null)&&!board.stairs(spot(id)))plan=chaseTo(board.mouth);
        if(!threat(spot(id))&&plan.path.slice(0,-1).every(v=>!threat(v.point))){
          if(plan.paid>movement){
            need(dash,'missing dash');
            a.bonus=false;movement+=a.p.speed;
            own(i,id,'Dash',ref('Cunning Action'),()=>{log('dash',{id});return {};},'bonus');
          }
          move(plan,action);
        }
        if(!lit(spot(id))&&style!=='clear'&&i===1&&cast(i,'Light',0)!==null){
          lamp=id;own(i,id,'Light',ref('Light'),()=>{log('lit',{id,point:spot(id)});return {};});
          return true;
        }
      }
      const choices=hostiles(id).filter(r=>!runnerSeen(id,r)||!['hold','protect'].includes(action));
      if(!choices.length){dodge(i);return true;}
      offHand(i,rd);
      const targets=decision.chooseMark(choices.map(r=>({id:r.id,running:runnerSeen(id,r),
          officer:r===sentries[2],bloodied:2*r.e.hp<=r.e.m.hp,
          hurtFriend:!!r.shown,range:dist(spot(id),pos(r))})),style.startsWith('chief'));
      const enemy=peer(id,rd,'post-target',choices.filter(q=>targets.includes(q.id)),q=>q.id);
      if(!counter(i,enemy,rd))dodge(i);
      return true;
    }
