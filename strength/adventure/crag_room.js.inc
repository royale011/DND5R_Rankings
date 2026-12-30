  // End the old exchange without killing, removing or looting anyone in H6.
  // The new rooms share the same native party, ammunition and Session.
  const rear=[
    make('Goblin','courier','h7',[23,6]),
    make('Goblin','pool-a','h7',[24,7]),make('Goblin','pool-b','h7',[22,4]),
    make('Wolf','pool-wolf-a','h7',[22,7]),make('Wolf','pool-wolf-b','h7',[21,5]),
    make('Bugbear','Klarg','h8',[24,14]),make('Wolf','Ripper','h8',[23,14]),
    make('Goblin','guard-a','h8',[24,15]),make('Goblin','guard-b','h8',[25,13])
  ];
  const summit=[19,11],south=[22,9],pit=[23,13];
  const roomState={warned:false,runner:false,escaped:false,bound:false,entry:null,alertAt:null};
  const fighters=zone=>rear.filter(t=>t.zone===zone&&t.e.hp>0&&!t.escaped);
  const arrived=new Set();
  let queueOrder=null;
  let shieldOn=false,frostUntil=0;
  const standing=()=>ids.map((id,i)=>({id,i,xy:pc[i]})).filter(t=>arrived.has(t.id)&&able(day.party[t.i]));
  const figure=(id)=>rear.find(r=>r.id===id);
  const soFar=()=>({
    chief:den.find(r=>r.id==='Yeemik').e.hp>0,
    seenLosses:den.filter(r=>r.e.hp===0).length,
    standing:day.party.filter(able).length,refused:refusal,
    recovered:day.party.filter(a=>able(a)&&a.hp*2>a.p.hp).length,
    hostage:!guide.dead
  });
  function marchOrder(){
    const walkers=ids.filter((k,i)=>!day.party[i].dead);
    const score=id=>{
      const a=day.party[ids.indexOf(id)];
      if(deal.front==='scout')return a.p.mod.Stealth;
      return 2*a.p.ac+a.hp;
    };
    return walkers.sort((a,b)=>score(b)-score(a));
  }
  function chamber(which,zone,now,positions){
    need(zone===which&&!encounters[which]&&lightUntil()>now,'invalid inner entry');
    need(roster.every(m=>m.actor.dead||positions.some(p=>p.id===m.id&&p.at===zone)),'missing active companion');
    encounters[which]={started:true,finished:false};current=which;
    const boss=which==='h8',area=data.floor[which],room=rear.filter(r=>r.zone===zone);
    const flag=boss&&(roomState.warned||!!deal.alert),flank=boss&&deal.path==='shaft';
    const arrival=flank?[[19,11],[19,12],[20,11],[20,12]]:boss?
       [[22,11],[22,12],[21,11],[23,11]]:[[19,6],[19,5],[19,7],[20,7]];
    const witness=(kind,detail={})=>events({action:kind,room:which,round:frame.boundary.round,...detail});
    if(boss)roomState.entry=flank?'shaft':'stairs';
    for(const r of room){
      r.e.sceneDeparted=false;r.speedUntil=null;r.spears=2;
      if(r.id==='courier'&&boss)r.xy=[26,13];
      delete r.e.order;
    }
    const queued=flank&&deal.queue;
    const line=queued?queueOrder:marchOrder();
    need(line.length&&line.every(id=>!day.party[ids.indexOf(id)].dead),'lost formation');
    // The lead steps out first. The entrance is a friendly space to cross,
    // never a free final position for a second character.
    if(queued){
      need(deal.stagger&&new Set(line).size===line.length,'queue policy');
      const i=ids.indexOf(line[0]);[arrival[0],arrival[i]]=[arrival[i],arrival[0]];
    }
    arrived.clear();
    for(const id of line)if(!flank||!deal.stagger||id===line[0])arrived.add(id);
    shieldOn=false;
    pc.splice(0,pc.length,...arrival.map(p=>p.slice()));
    for(const u of [...room,...standing()])need(area.some(p=>distCell(p,u.xy)===0),'outside map');
    const range=(a,b)=>measure(deal.grid,a,b);
    const draws=(tag,n=20,...args)=>face(deal.seed,n,'den',which,frame.boundary.round,tag,...args);
    const edgeRoll=(tag,benefit,penalty,...ids)=>{
      const v=[draws(tag,20,...ids,0)];
      if(benefit!==penalty)v.push(draws(tag,20,...ids,1));
      return {v,value:benefit===penalty?v[0]:benefit?Math.max(...v):Math.min(...v)};
    };
    const isPit=p=>boss&&distCell(p,pit)===0;
    const closeEnough=(x,y)=>range(x,y)<=5;
    const underCover=t=>flag&&t.xy[1]>=13&&t.xy[0]>=24;
    const activeEnemies=()=>fighters(zone);
    const blocked=()=>[...room.filter(u=>!u.escaped&&u.zone===zone&&u.e.hp>0),...ids.map((id,i)=>({id,i,xy:pc[i]})).filter(t=>arrived.has(t.id)&&!day.party[t.i].dead)].map(t=>t.xy);
    function advance(r,to,budget,reach=5){
      const before=[...r.xy];
      const step=findPath(area,deal.grid,before,to,blocked(),budget,reach);
      if(step.used){
        r.xy=step.p;
        let burn=0;
        if(step.path.slice(1).some(isPit)){burn=1;r.e.hp=Math.max(0,r.e.hp-burn);}
        witness('inner-move',{id:r.id,path:step.path,feet:step.used,budget,burn});
      }
      return step;
    }
    const shot=(actor,target,range,bonus,ac,edge,penalty,role)=>{
      const {v,value}=edgeRoll(role,edge,penalty,actor,target),hit=value===20||(value!==1&&value+bonus>=ac);
      return {actor,target,range,bonus,ac,faces:v,hit,critical:hit&&value===20};
    };
    const sum=(k,n,s,id)=>Array.from({length:n},(_,j)=>draws(k,s,id,j)).reduce((a,b)=>a+b,0);
    function heard(r){
      if(!boss||r.id!=='Klarg'||activeEnemies().length!==1)return false;
      const check=()=>{
        const die=draws('escape',20,r.id),passed=die+r.e.m.dex>=10;
        roomState.bound=!passed;
        if(passed){roomState.escaped=true;r.escaped=true;r.e.sceneDeparted=true;}
        return {die,bonus:r.e.m.dex,dc:10,passed};
      };
      if(!roomState.bound)advance(r,summit,r.e.m.speed-(r.speedUntil===null?0:10));
      if(r.e.hp>0&&closeEnough(r.xy,summit))own(16+room.indexOf(r),r.id,'reach-shaft',ref('h8'),check);
      return true;
    }
    function enemy(_,e,rd){
      const r=room.find(r=>r.e===e),index=16+room.indexOf(r);
      if(r.zone!==zone||r.escaped||r.e.hp<=0)return true;
      const pace=r.e.m.speed-(r.speedUntil===null?0:10);
      if(!boss&&r.id==='courier'){
        // The stair head is an exit, not a remote alarm button.
        const move=advance(r,south,pace,0);
        if(!distCell(r.xy,south)){
          own(index,r.id,'carry-warning',ref('H7'),()=>{
            roomState.runner=true;roomState.alertAt=frame.now+6;
            r.escaped=true;r.e.sceneDeparted=true;
            return {feet:move.used,atStair:frame.now,arrive:roomState.alertAt};
          });
        }
        return true;
      }
      if(heard(r))return true;
      const options=standing(), t=peer(r.id,rd,which+'-attack',options,v=>v.id,v=>range(r.xy,v.xy));
      if(!t)return true;
      if(!options.some(o=>closeEnough(o.xy,r.xy)))advance(r,t.xy,pace);
      const feet=range(r.xy,t.xy),melee=feet<=5,wolf=r.name==='Wolf',klarg=r.id==='Klarg';
      if(r.e.hp<=0||!melee&&(!klarg||!r.spears||feet>120))return true;
      const adv=melee&&prone.has(t.id)||wolf&&activeEnemies().some(u=>u!==r&&closeEnough(u.xy,t.xy)&&!(u.id==='Klarg'&&roomState.bound));
      const penalty=!melee&&(feet>30||prone.has(t.id))||r.id==='Klarg'&&roomState.bound;
      const struck=day.party[t.i];
      const roll=shot(r.id,t.id,feet,4,struck.p.ac+(!t.i&&shieldOn?5:0),adv,penalty,'foe');
      if(!t.i&&deal.resources&&roll.hit&&!roll.critical&&!shieldOn&&struck.react){
        const cost=struck.can('Shield',1,{offTurn:true,adventureFamily:'slot'});
        if(cost&&struck.pay('Shield',cost)){
          struck.react=false;shieldOn=true;
          roll.ac+=5;roll.hit=Math.max(...roll.faces)+4>=roll.ac;
          if(adv!==penalty)roll.hit=(adv?Math.max(...roll.faces):Math.min(...roll.faces))+4>=roll.ac;
          witness('Shield',{id:t.id,rank:cost[1],ac:roll.ac,target:r.id});
        }
      }
      const label=wolf?'Bite':klarg?(melee?'Morningstar':'Javelin'):'Scimitar';
      own(index,r.id,label,ref(r.name),()=>{
        if(!melee)r.spears--;
        const extra=klarg&&flag&&rd===1&&10+day.party[t.i].p.mod.Perception<14;
        const factor=roll.critical?2:1;
        const amount=roll.hit?2+sum('weapon',factor*(wolf||klarg&&melee?2:1),wolf?4:klarg&&melee?8:6,r.id)
           +(extra?sum('ambush',2*factor,6,r.id):0):0;
        const retaliation=roll.hit&&melee&&t.i===2&&frostUntil>frame.now&&struck.temp>0;
        const result=harm(t.i,amount,roll.critical);
        if(retaliation){
          const hpBefore=r.e.hp;r.e.hp=Math.max(0,r.e.hp-5);
          witness('cold-retaliation',{id:t.id,target:r.id,hpBefore,hpAfter:r.e.hp});
        }
        if(t.i===2&&struck.temp<=0)frostUntil=0;
        const save=wolf&&roll.hit&&able(day.party[t.i])?draws('bite',20,r.id,t.id):null;
        if(save!==null&&save+day.party[t.i].p.save[0]<11)prone.add(t.id);
        return {...roll,...result,extra,save,prone:prone.has(t.id)};
      });
      return true;
    }
    function hero(_,i,rd){
      const a=day.party[i],id=ids[i],p=a.p;
      if(!able(a))return true;
      let dashed=false;
      if(!arrived.has(id)&&queued){
        const stage=line.indexOf(id),prior=line[stage-1];
        need(stage>0,'missing member');
        if(!arrived.has(prior)){
          witness('wait-in-shaft',{id,prior,stage});return true;
        }
        const taken=blocked();
        const step=deployment(area,deal.grid,summit,pc[i],taken,activeEnemies().map(t=>t.xy),!deal.tight);
        if(!step){
          witness('blocked-shaft',{id,stage,atMouth:activeEnemies().filter(t=>!distCell(t.xy,summit)).map(t=>t.id)});
          return true;
        }
        pc[i]=step.path.at(-1);
        const feet=10*stage+step.used;
        need(feet<=2*p.speed&&!prone.has(id),'invalid arrival');
        if(feet>p.speed){
          const bonus=i===3&&day.lv>=2&&a.bonus;
          own(i,id,'Dash',ref(bonus?'Cunning Action':'Dash'),()=>({id,feet,bonus:!!bonus}),bonus?'bonus':'main');
          if(bonus)a.bonus=false;else dashed=true;
        }
        arrived.add(id);witness('emerge',{id,stage,position:pc[i],path:step.path,feet,speed:p.speed,prior,dashed});
      }
      if(!arrived.has(id)){
        if(rd<1+line.indexOf(id))return true;
        const reserved=blocked(),free=p=>!reserved.some(t=>distCell(p,t)===0);
        const gap=area.filter(p=>free(p)&&measure(deal.grid,p,summit)<=10)
          .sort((a,b)=>measure(deal.grid,a,pc[i])-measure(deal.grid,b,pc[i]));
        if(!gap.length)return true;
        pc[i]=gap[0];arrived.add(id);witness('emerge',{id,stage:line.indexOf(id),position:pc[i]});
      }
      if(i===0)shieldOn=false;
      if(prone.delete(id))witness('stand',{id,feet:Math.floor(p.speed/2)});
      if(i===1&&a.bonus){
        const victim=ids.findIndex((k,j)=>arrived.has(k)&&day.party[j].hp===0&&!day.party[j].dead&&range(pc[j],pc[i])<=60);
        if(victim>=0){
          const rank=cast(i,'Healing Word',1);
          if(rank){
            const amount=sum('word',2*rank,4,id)+p.prime;
            const restored=heal(ids[victim],amount,frame.now);
            witness('Healing Word',{id,target:ids[victim],amount,restored,rank});
          }
        }
      }
      if(i===2&&deal.equip&&deal.resources&&a.bonus&&held('warlock-pouch')==='warlock'&&
          !a.temp&&activeEnemies().length){
        const cost=a.can('Armor of Agathys',1,{adventureFamily:'slot',material:true});
        if(cost&&a.pay('Armor of Agathys',cost)){
          need(cost[1]===1,'unexpected pact level');a.bonus=false;a.temp=5;frostUntil=frame.now+3600;
          witness('Armor of Agathys',{id,rank:1,until:frostUntil});
        }
      }
      if(dashed)return true;
      const canSee=lightUntil()>frame.now;
      const options=activeEnemies();
      if(!options.length&&i===3&&stock.kit>0&&held("Healer's Kit")===id){
        const j=day.party.findIndex((t,k)=>arrived.has(ids[k])&&!t.hp&&!t.stable&&!t.dead&&closeEnough(pc[i],pc[k]));
        if(j>=0)own(i,id,"Healer's Kit",ref("Healer's Kit"),()=>{
          const patient=day.party[j];patient.stable=true;patient.successes=patient.failures=0;stock.kit--;
          return {target:ids[j],remaining:stock.kit};
        });
      }
      if(!options.length||!canSee)return true;
      const target=peer(id,rd,which+'-party',options,t=>t.id,t=>{
        // The escorts point out the chief and the route. Do not learn
        // the runner's orders until he actually starts to leave.
        const focused=boss&&t.id==='Klarg'&&deal.focus;
        return (focused?0:100)+range(pc[i],t.xy);
      });
      const feet=range(pc[i],target.xy);
      const danger=options.some(t=>closeEnough(t.xy,pc[i]));
      const cover=underCover(target)&&feet>5?2:0;
      const strike=(label,bonus,sides,add)=>{
        const roll=shot(id,target.id,feet,bonus,target.e.m.ac+cover,target.id==='Klarg'&&roomState.bound,
           danger&&label!=='Rapier',label);
        const flank=i===3&&standing().some(o=>o.i!==i&&closeEnough(o.xy,target.xy));
        const sneak=i===3&&(!danger||label==='Rapier')&&flank;
        const n=roll.critical?2:1;
        const amount=roll.hit?sum('hit',n,sides,id)+add+(sneak?sum('sneak',n,6,id):0):0;
        if(roll.hit&&i===0)target.speedUntil=i;
        return {...roll,cover,sneak,...damage(target,amount)};
      };
      if(i===3){
        const kind=feet<=5?'Rapier':'Shortbow';
        if(held(kind)!==id){
          const lost=dropped.get(kind);
          if(!lost||lost.owner!==id||lost.zone!==zone||held(kind)!==null||range(pc[i],lost.point)>5)return true;
          events({action:'retrieve-dropped-weapon',id,weapon:kind,objectInteraction:1},
            [{kind:'custody',entityId:kind,fromHolder:null,toHolder:id,at:zone}]);
          dropped.delete(kind);
        }
        if(kind==='Shortbow'&&stock.arrows<=0)return true;
        rogueWeapon=kind;
        own(i,id,kind,ref(kind),()=>{
          if(kind==='Shortbow')stock.arrows--;
          return {...strike(kind,p.stat[1]+p.pb,kind==='Rapier'?8:6,p.stat[1]),arrows:stock.arrows};
        });return true;
      }
      if(!i){
        const rank=cast(i,'Magic Missile',1);
        if(rank){
          own(i,id,'Magic Missile',ref('Magic Missile'),()=>{
            const darts=Array.from({length:rank+2},(_,j)=>draws('dart',4,id,j)+1);
            return {range:feet,rank,darts,...damage(target,darts.reduce((x,y)=>x+y,0))};
          });return true;
        }
      }
      const name=['Ray of Frost','Sacred Flame','Eldritch Blast'][i];
      if(cast(i,name,0)===null)return true;
      own(i,id,name,ref(name),()=>{
        if(i!==1)return strike(name,p.prime+p.pb,i===2?10:8,0);
        const d=edgeRoll('sacred',false,target.id==='Klarg'&&roomState.bound,target.id),hit=d.value+target.e.m.save[1]<p.dc;
        return {range:feet,save:d,dc:p.dc,hit,...damage(target,hit?sum('radiant',1,8,id):0)};
      });
      return true;
    }
    function rdBlocked(){
      if(arrived.size===line.length||!activeEnemies().length||standing().length)return false;
      const enemies=activeEnemies().map(t=>t.xy);
      if(deployment(area,deal.grid,summit,summit,blocked(),enemies,!deal.tight))return false;
      witness('deployment-open',{remaining:line.filter(id=>!arrived.has(id))});
      return true;
    }
    const startInfo={room:which,arrivals:arrival.map(p=>[...p]),line,warned:flag,flank,active:room.map(r=>r.id)};
    return {arena:{sourceRef:ref(boss?'h8':'H7'),testRefs:TEST,turnOffset:b=>Math.floor(6*b.ordinal/b.count),
        sightRef:ref('cave'),canSeeAttacker:()=>true,certify:({now:t})=>lightUntil()>t},
      foes:room.map(r=>r.e),options:{rounds:32,reach:30},dispatch:{sceneInitiative:true,onTurn:hero,enemyAction:enemy,
        sceneSafe:()=>!activeEnemies().length,
        denInit:(tag,i)=>{
          const member=tag==='pc',who=member?ids[i]:room[i].id;
          const disadvantage=member?flag&&10+day.party[i].p.mod.Perception<14:flank&&!flag;
          const r=edgeRoll('initiative',false,disadvantage,who);
          witness('inner-initiative',{id:who,faces:r.v,disadvantage});
          return r.value;
        },
        finished(){
          if(day.party.some(a=>a.hp===0&&!a.dead&&!a.stable))return false;
          if(queued&&rdBlocked()){
            encounters[which].finished=false;roomState.blocked=true;return true;
          }
          if(queued&&!activeEnemies().length&&arrived.size<line.length)return false;
          if(!day.party.some(able)||!activeEnemies().length){
            encounters[which].finished=true;
            encounters[which].lost=!day.party.some(able);
            return true;
          }
          return false;
        }},
      before(boundary,time,positions){
        frame={boundary,now:time,positions,events:[],used:new Set(),before:day.party.map(health)};
        if(boundary.kind==='encounter')events({action:'inner-entry',...startInfo});
        if(boundary.kind==='turn'&&boundary.index===0)shieldOn=false;
        if(boundary.kind==='turn'&&boundary.index<4)for(const t of room)if(t.speedUntil===boundary.index)t.speedUntil=null;
      },
      after(){
        for(const n of trackLife(frame.now))events(n);
        const es=frame.events;frame=null;return es;
      }};
  }
