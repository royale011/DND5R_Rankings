  // A new native encounter only after the returning party has walked back.
  // The same actors, gear and guards continue. The bridge is above the stream.
  const lookout=make('Goblin','bridge-watch','threshold',[14,4,4]);
  const snake=make('Giant Poisonous Snake','slope-snake','threshold',[8,6,0]);
  function crossing(zone,now){
    need(!detached()&&zone==='threshold'&&lightUntil()>now&&day.party.every(able),'west entry');
    const pressure=observed.post.operation.relief;
    const priorWater=!!pressure.reporter?.water;
    const lower=rear.filter(u=>u.zone==='h7'&&u.e.hp&&u.name==='Goblin');
    const giver=lower[0];
    const actors=[snake,lookout,...(giver?[giver]:[])];
    const pcOrder=ids.map((_,i)=>i).sort((a,b)=>day.party[b].p.mod.Perception-day.party[a].p.mod.Perception||
      day.party[b].p.ac-day.party[a].p.ac||a-b);
    const head=pcOrder[0];
    const feet=(a,b)=>distance(a.map(y=>y*5),b.map(y=>y*5));
    const slope=[10,6,0],ledge=[9,6,0],far=[6,5,0];
    const spots=[slope,[11,6,0],[11,7,0],[12,7,0]];
    current='threshold';shieldOn=false;
    for(const [j,i] of pcOrder.entries())pc[i]=spots[j].slice();
    snake.e.hp=pressure.snakeHP;
    const incoming=observed.west={at:now,lead:ids[head],snake:snake.e.hp,guard:lookout.e.hp,
      earlier:priorWater,crew:lower.map(t=>t.id),debris:pressure.debris,log:[],passed:[],receipt:null,done:null};
    const d=(size,...key)=>face(deal.seed,size,'west',...key);
    const emit=(kind,fields={})=>incoming.log.push({kind,round:frame.boundary.round,at:frame.now,...fields});
    const atEdge=i=>pc[i][0]>=10&&pc[i][0]<13&&pc[i][1]<=8;
    const seeing=i=>feet(pc[1],lookout.xy)<=40&&feet(pc[i],lookout.xy)<=40&&
      !incoming.receipt&&!incoming.passed.includes(ids[i])&&10+day.party[i].p.mod.Perception>=12;
    const confirm=()=>incoming.passed.length===4&&!incoming.pending;
    const afoot=()=>ids.filter(id=>able(day.party[ids.indexOf(id)]));
    const saved=id=>incoming.passed.includes(id);
    function hazard(i,n,why){
      const a=day.party[i],hp=a.hp;
      harm(i,n,false);emit('injury',{id:ids[i],why,hp,damage:n,after:a.hp});
    }
    function flood(){
      const group=[];
      for(const [i,id]of ids.entries()){
        const a=day.party[i];
        if(saved(id)||a.dead||!atEdge(i)||pc[i][0]===10)continue;
        const shelter=Math.min(feet(pc[i],slope),feet(pc[i],[12,11,0]))<=10;
        const dex=able(a)&&shelter?d(20,'water',id,'dex')+a.p.save[1]:null;
        const str=able(a)&&!(dex>=10)?d(20,'water',id,'str')+a.p.save[0]:null;
        const v={id,shelter,dex,str,from:pc[i]};
        if(!(dex>=10||str>=15)){
          v.to=spotsForFall(i);
          pc[i]=v.to;prone.add(id);
          hazard(i,d(6,'water',id,0)+d(6,'water',id,1),'torrent');
        }
        group.push(v);
      }
      incoming.pending=false;incoming.surge=frame.now;emit('flood',{group});
    }
    function spotsForFall(i){return [[9,12,0],[8,12,0],[9,13,0],[8,13,0]][i];}
    function opposition(_,e,rd){
      const j=actors.findIndex(u=>u.e===e),r=actors[j],a=day.party[head];
      if(!e.hp)return true;
      if(r===giver){
        if(!incoming.pending)return true;
        if(rd===incoming.receipt.round+1)
          own(16+j,r.id,'weaken-support',ref('H7'),()=>{incoming.weaken=frame.now;emit('loosen',{id:r.id});return {};});
        if(rd===incoming.receipt.round+2&&incoming.weaken)flood();
        return true;
      }
      if(r===lookout){
        if(incoming.receipt||!giver||priorWater)return true;
        // The western shortcut bypasses the sentry unless fighting the snake
        // alerts it, or a sentry on alert spots a lit approach.
        if(!incoming.alert&&!pressure.warned)return true;
        const bridge=[[14,4,4],[15,5,4],[16,6,4],[17,6,4],[18,7,4],[19,7,4]];
        const paid=25+(deal.grid==='alternating'?5:0);
        need(paid<=r.e.m.speed,'runner cannot reach bend');
        const witness=ids.filter((id,i)=>able(day.party[i])&&seeing(i));
        r.xy=bridge.at(-1);
        incoming.receipt={round:rd,at:frame.now,path:bridge,paid,to:giver.id,witness};
        incoming.pending=true;
        emit('relay',incoming.receipt);
        return true;
      }
      if(!able(a)||saved(ids[head])||feet(pc[head],snake.xy)>10)return true;
      own(16,r.id,'Bite',ref('Giant Poisonous Snake'),()=>{
        const id=ids[head],faces=[d(20,'bite',rd,id,0),d(20,'bite',rd,id,1)];
        const nat=Math.max(...faces),ac=a.p.ac;
        const hit=nat===20||nat!==1&&nat+6>=ac;
        let cut=0,toxin=0,save=null;
        if(hit){
          cut=4+d(4,'pierce',rd)+Number(nat===20)*d(4,'extra',rd);
          save=d(20,'con',rd)+a.p.save[2];toxin=[0,1,2].reduce((a,j)=>a+d(6,'poison',rd,j),0);
          hazard(head,cut+(save>=11?Math.floor(toxin/2):toxin),'snake');
        }
        incoming.alert=true;emit('bite',{id,faces,ac,hit,cut,toxin,save});return {};
      });
      return true;
    }
    function strike(i,r,rd){
      const id=ids[i],a=day.party[i],p=a.p;
      const range=feet(pc[i],r.xy);
      const martial=i===3||p.cls==='Ref';
      const missile=p.cls==='Wizard'&&range<=120&&cast(i,'Magic Missile',1);
      const name=missile?'Magic Missile':martial?'Shortbow':i===1?'Sacred Flame':i===2?'Eldritch Blast':'Ray of Frost';
      if(!missile&&!martial&&cast(i,name,0)===null)return false;
      const sub=p.cls==='Ref';
      if(martial&&(range>80||held(sub?'ref-bow':'Shortbow')!==id||
           held(sub?'ref-ammo':'Arrows (20)')!==id||!(sub?stock.reserve:stock.arrows)))return false;
      own(i,id,name,ref(name),()=>{
        let amount=0,die=null;
        const draw=(size,...tags)=>d(size,'offense',r.id,id,rd,...tags);
        if(missile){
          for(let j=0;j<3;j++)amount+=draw(4,j)+1;
        }else if(i===1){
          die=draw(20,'save');
          if(die+r.e.m.save[1]<p.dc)amount=draw(8,'harm');
        }else{
          if(martial){if(sub)stock.reserve--;else stock.arrows--;}
          die=draw(20,'hit');
          if(die===20||die!==1&&die+(martial?p.stat[1]:p.prime)+p.pb>=r.e.m.ac){
            const size=martial?6:i===2?10:8;
            amount=draw(size,'harm')+(martial?p.stat[1]:0)+(die===20?draw(size,'crit'):0);
          }
        }
        const hp=r.e.hp;
        r.e.hp=Math.max(0,hp-amount);
        if(r===snake)incoming.alert=true;
        emit('attack',{id,target:r.id,range,hp,amount,left:r.e.hp,name,die});
        return {id,target:r.id,damage:amount};
      });
      return true;
    }
    function go(_,i,rd){
      const a=day.party[i],id=ids[i],movement=a.p.speed;
      if(!able(a)||saved(id))return true;
      const getUp=prone.has(id);
      if(getUp)prone.delete(id);
      let speed=movement-(getUp?15:0);
      if(pc[i][1]>=12){
        const index=pcOrder.indexOf(i),goal=spots[index],distance=feet(pc[i],[10,12,0])+30+5*(7-goal[1]);
        own(i,id,'Dash',ref('Dash'),()=>{
          need(distance<=speed+movement,'incomplete return to fork');
          emit('return',{id,from:pc[i],to:goal,distance,speed:speed+movement});
          pc[i]=goal;return {};
        });return true;
      }
      const patient=pcOrder.find(j=>!saved(ids[j])&&!day.party[j].dead&&!day.party[j].hp&&feet(pc[i],pc[j])<=60);
      if(i===1&&patient!=null&&a.bonus){
        const price=cast(i,'Healing Word',1);
        if(price){
          const n=d(4,'aid',rd,0)+d(4,'aid',rd,1)+a.p.prime;
          const restored=heal(ids[patient],n,frame.now);
          emit('heal',{id,target:ids[patient],price,restored});
        }
      }
      const guardSeen=lookout.e.hp>0&&seeing(i)&&(pressure.warned||incoming.alert)&&!priorWater;
      // Deal with the immediate animal first. If the lookout has already
      // started running, its old position is not a target.
      if(snake.e.hp>0){
        strike(i,snake,rd);return true;
      }
      if(guardSeen&&giver&&strike(i,lookout,rd))return true;
      if(!day.party.every(able))return true;
      const legs=pc[i]===ledge?20:feet(pc[i],slope)+5+10+5+10+5;
      if(legs>speed){
        own(i,id,'Dash',ref('Dash'),()=>({id,feet:legs}));speed+=movement;
      }
      need(legs<=speed,'west speed');
      let test=null;
      if(!incoming.debris){
        const face=d(20,'balance',id);
        test={face,mod:a.p.stat[1]};
        if(face+test.mod<10){
          incoming.debris=true;const save=d(20,'rubble-save',id)+a.p.save[1],harm=d(6,'rock',id,0)+d(6,'rock',id,1);
          test.save=save;test.harm=harm;
          hazard(i,save>=10?Math.floor(harm/2):harm,'rubble');
          if(save<10)prone.add(id);
          if(!able(a)||prone.has(id)){pc[i]=ledge;emit('held',{id,test,legs});return true;}
        }
      }
      // Cross the threshold into the staging queue. This is an exit marker,
      // never a shared occupied square. Rebuild the actual line on H6 entry.
      pc[i]=[far[0],far[1],0];incoming.passed.push(id);
      emit('cross',{id,test,legs,speed,to:pc[i],position:incoming.passed.length});
      return true;
    }
    const order=()=>incoming.done!==null;
    return {arena:{sourceRef:REF,testRefs:TEST,turnOffset:e=>Math.floor(6*e.ordinal/e.count),
      canSeeAttacker:()=>true,certify:()=>true},foes:actors.map(u=>u.e),
      options:{rounds:12,reach:30},dispatch:{deathRoll,sceneInitiative:true,finished:order,onTurn:go,enemyAction:opposition,
        denInit(kind,i){
          const foe=kind==='enemy';
          const id=foe?actors[i].id:ids[i];
          const roll=d(20,'init',id,0);
          const quiet=!foe&&10+day.party[i].p.mod.Perception<13;
          return quiet?Math.min(roll,d(20,'init',id,1)):roll;
        }},
      before(boundary,t,positions){
        frame={boundary,now:t,positions,events:[],used:new Set()};
        if(boundary.index===0)shieldOn=false;
      },after(){
        if(confirm()&&!order())incoming.done=frame.now;
        for(const event of trackLife(frame.now))events(event);
        const rows=frame.events;frame=null;return rows;
      }};
  }
