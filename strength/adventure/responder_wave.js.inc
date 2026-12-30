    const relief=note.relief={clock:[],plan:[],movement:[],arrivals:[],seen:[],casualties:[],scouts:[],warned:false,
      approach:deal.relay,patrol:deal.replacement,join:null,asked:null,heard:{},debris:false,serpent:0,snakeHP:11};
    let sequence=0;

    const waiting=new Map(),inTime=new Set(),atPost=new Set();
    const assigned=()=>reinforcements.filter(r=>atPost.has(r.id)&&r.e.hp>0);
    const describe=()=>reinforcements.map(r=>[r.id,r.zone,r.e.hp,r.xy.slice(0,2)]);
    const unit=id=>reinforcements.find(t=>t.id===id);
    const towards=(r,to,point,why)=>{
      const from=r.zone;
      need(from!==to&&frame.positions.find(t=>t.id===r.id).at===from,'lost transfer '+r.id);
      events({action:'dispatch',id:r.id,from,to,why},[transfer(from,to,[r.id],frame.positions)]);
      r.zone=to;r.xy=[...point,0];
    };
    function muster(){
      const pool=reinforcements.filter(t=>t.zone!=='patrol'&&t.e.hp>0&&!t.escaped);
      relief.asked=dice(4,'H3','investigators');
      for(const r of pool){
        const roll=dice(20,'relay','hear',r.id);
        relief.heard[r.id]={roll,pass:roll-1>=15};
      }
      const heard=pool.filter(r=>deal.relay!=='listen'||pool.some(t=>t.zone===r.zone&&relief.heard[t.id].pass));
      const assigned=roads.dispatch({policy:deal.relay,grid:deal.grid,wanted:relief.asked,
         available:pool.map(x=>x.id),heard:heard.map(x=>x.id)});
      for(const t of assigned)enlist(t);
    }
    function enlist({id,slot,path}){
      const source=roads.home(id),r=unit(id);
      need(r.zone===source&&r.e.hp>0&&!waiting.has(id),'double recall');
      relief.plan.push({id,source,slot,path});
      waiting.set(id,{id,path,source,slot,next:1,count:0,spent:0,finished:null});
    }
    function marchResponder(r,rd){
      const id=r.id,idx=frame.boundary.index;
      const team=deal.replacement==='fill';
      if(!pack.arrival&&r.zone==='patrol'&&!waiting.has(id)&&team&&id.startsWith('patrol-')&&relief.epoch===2&&inTime.size<relief.asked){
        const slot=roads.landing.findIndex(p=>![...inTime].some(k=>dist(pos(unit(k)),p)===0));
        need(slot>=0,'no patrol post');
        enlist({id,slot,path:roads.pathTo(id,slot)});
      }
      const t=waiting.get(id);
      if(!t||t.finished)return true;
      t.count++;
      if(deal.relay==='delay'&&t.count===1&&t.source!=='patrol'){
        relief.movement.push({id,rd,at:frame.now,reason:'listen',path:[]});return true;
      }
      const first=t.next===1;
      const m={id,rd,at:frame.now,start:t.path[t.next-1],path:[],spent:0,phase:0,condition:'moving',hp:r.e.hp};
      const skill=(size,name,j=0)=>dice(size,'relay',name,id,j);
      const damage=(n,what)=>{
        m[what]=n;
        r.e.hp=Math.max(0,r.e.hp-n);
        if(!r.e.hp){t.finished='dead';relief.casualties.push({id,rd,at:frame.now,what});}
      };
      for(;t.next<t.path.length;){
        const to=t.path[t.next],x=roads.cost(deal.grid,t.path[t.next-1],to,m.phase);
        if(m.spent+x.feet>60)break;
        const busy=[...waiting.values()].filter(p=>p.id!==id&&p.count>0&&unit(p.id).e.hp>0&&
            (!p.finished||p.finished==='arrived'&&unit(p.id).zone==='threshold')).map(p=>pos(unit(p.id)));
        if(pack.arrival){
          if(up().some(k=>dist(spot(k),to)===0))break;
          busy.push(...squad().map(spot),...sentries.filter(t=>t.e.hp>0).map(pos),...teeth().map(pos));
        }
        if(busy.some(point=>dist(point,to)===0)){
          let bill=m.spent+x.feet,phase=x.phase,j=t.next;
          while(j<t.path.length&&busy.some(point=>dist(point,t.path[j])===0)){
            if(++j===t.path.length)break;
            const more=roads.cost(deal.grid,t.path[j-1],t.path[j],phase);bill+=more.feet;phase=more.phase;
          }
          if(j===t.path.length||bill>60)break;
        }
        t.next++;m.phase=x.phase;m.spent+=x.feet;
        m.path.push({...x,to});
        if(x.kind==='shaft'){
          const roll=skill(20,'shaft');m.shaft={roll,total:roll-1};
          if(roll-1<10&&roll-1>=6){
            t.finished='climbing';m.shaft.until=frame.now+600;
            break;
          }
          if(roll-1<6){damage(skill(6,'fall'),'fall');r.onGround=true;m.prone=true;}
        }
        if(to[0]===9&&to[1]===6&&!relief.debris){
          // A single bite on the first disturbance in each round.
          if(relief.serpent!==rd&&relief.snakeHP>0){
            relief.serpent=rd;relief.warned=true;
            const faces=[skill(20,'snake',0),skill(20,'snake',1)],p=Math.max(...faces);
            m.serpent={faces,hit:p===20||p!==1&&p+6>=15};
            if(m.serpent.hit){
              const cut=skill(4,'fang')+4+(p===20?skill(4,'fang',1):0);
              const poison=skill(6,'venom',0)+skill(6,'venom',1)+skill(6,'venom',2);
              const save=skill(20,'venom-save');
              m.serpent={...m.serpent,save,cut,poison};
              damage(cut+(save>=11?Math.floor(poison/2):poison),'bite');
            }
          }
          if(!r.e.hp)break;
          m.balance=skill(20,'ledge');
          if(m.balance+2<10){
            relief.debris=true;
            m.save=skill(20,'debris-save');
            m.rocks=skill(6,'stone',0)+skill(6,'stone',1);
            m.snakeSave=skill(20,'snake-save');
            relief.snakeHP=Math.max(0,relief.snakeHP-(m.snakeSave+4<10?m.rocks:Math.floor(m.rocks/2)));
            damage(m.save+2<10?m.rocks:Math.floor(m.rocks/2),'rubble');
            if(!r.e.hp)break;
            if(m.save+2<10){m.spent+=15;m.stand=15;}
          }
        }
        if(!r.e.hp)break;
      }
      const end=t.finished==='climbing'?t.path[t.next-2]:t.path[t.next-1];
      m.end=end;t.spent+=m.spent;
      const finished=!t.finished&&t.next===t.path.length;
      if(finished){
        t.finished='arrived';inTime.add(id);
        need(![...inTime].some(k=>k!==id&&unit(k).zone==='threshold'&&unit(k).e.hp>0&&dist(pos(unit(k)),end)===0),'post collision');
      }
      if(m.spent>30)own(idx,id,'Dash',ref('Dash'),()=>({destination:end,travel:m.spent}));
      if(first||finished)towards(r,finished?'threshold':'responding',end,finished?'on-site':'depart');
      else r.xy=[...end,0];
      m.after=r.e.hp;m.condition=t.finished??'moving';m.dash=m.spent>30;
      relief.movement.push(m);
      return true;
    }
    function newArrival(b){
      if(!pack.alarm||b.kind!=='turn'||b.round!==pack.alarm.rd+2||b.ordinal!==pack.alarm.order)return;
      pack.arrival={...instant(),count:relief.asked};
      log('investigate',pack.arrival);
      relief.join={...instant(),roster:describe(),players:orders(),logSize:note.log.length,
        wolves:wolves.map(t=>({id:t.id,hp:t.e.hp,point:pos(t),free:!!t.freed}))};
      need(relief.epoch===2,'the response must have two paid turns');
      for(const id of inTime){
        atPost.add(id);const r=unit(id);
        relief.arrivals.push({id,point:pos(r),hp:r.e.hp,source:roads.home(id),prone:!!r.onGround});
      }
      need(inTime.size<=relief.asked&&(deal.replacement==='local'||inTime.size===relief.asked),'bad complement');
    }
    function observeGuard(r,rd){
      if(!pack.alarm)return true;
      if(!pack.arrival){
        if(r===reinforcements[0])relief.epoch=(relief.epoch??0)+1;
        if(!r.e.hp)return true;
        return marchResponder(r,rd);
      }
      if(r.zone==='report-route')return message(r,rd);
      if(!r.e.hp)return true;
      const routeState=waiting.get(r.id);
      if(!atPost.has(r.id)&&routeState&&!routeState.finished){
        if(routeState.count>=5){routeState.finished='blocked';return true;}
        const done=marchResponder(r,rd);
        if(routeState.finished==='arrived'){
          relief.arrivals.push({id:r.id,point:pos(r),hp:r.e.hp,source:roads.home(r.id),late:true,rd});
          atPost.add(r.id);
        }
        return done;
      }
      if(!atPost.has(r.id))return true;
      const here=()=>pos(r);
      const view=()=>up().filter(k=>dist(here(),spot(k))<=60&&board.line(here(),spot(k),true,true));
      let budget=r.speedUntil==null?30:20;
      if(r.onGround){budget/=2;r.onGround=false;log('get-up',{id:r.id,paid:budget});}
      const at=here();
      if(!view().length){
        const move=route(at,budget,p=>board.mouth(p)&&p[0]===10||board.rally(p),false,r.id);
        if(move.paid){
          own(frame.boundary.index,r.id,'Disengage',ref('Goblin'),()=>({id:r.id,investigate:true}),'bonus');
          travel(r.id,move,budget,'search',{disengage:true});
        }
      }
      const saw=view();
      if(saw.length&&!r.sighted){
        r.sighted=true;
        relief.seen.push({id:r.id,rd,at:frame.now,point:here(),saw});
      }
      if(!saw.length)return true;
      if(deal.behavior==='report'&&!relief.runner&&dist(at,here())===0&&!cave(here())&&!up().some(k=>dist(spot(k),here())<=5)){
        relief.runner=r.id;
        r.reporting=true;
      }
      if(r.reporting&&dist(at,here())===0){
        return bringNews(r,rd,budget);
      }
      return enemyStep(r,rd);
    }
