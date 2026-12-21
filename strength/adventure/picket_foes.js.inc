    // Every variant starts on this same initiative, with the actual road
    // ledger. The old first-round record remains an exact control.
    const style=deal.picket;
    const note={style,log:[],runner:[],stop:null,chiefAt:null,marked:null,held:null,opening:null};
    observedPost.operation=note;
    const log=(type,fields={})=>note.log.push({type,round:frame.boundary.round,at:frame.now,...fields});
    const dist=(a,b)=>board.range(deal.grid,a,b);
    const spot=id=>pc[ids.indexOf(id)].slice(0,2);
    const pos=r=>r.xy.slice(0,2);
    const hero=id=>day.party[ids.indexOf(id)];
    const squad=()=>crew.filter(id=>!hero(id).dead);
    const up=()=>crew.filter(id=>able(hero(id)));
    const living=()=>sentries.filter(q=>q.e.hp>0);
    const tempers=new Set(),startedRun=new Set(),known=new Map();
    const limit=style==='long'?20:style==='brief'?8:12;
    let lamp=null,continuing=false,recall=false;
    function endNow(reason){
      if(note.stop)return;
      note.stop=reason;note.stopAt=frame.now;note.lastRound=frame.boundary.round;
      log('stop',{reason});
    }
    function threat(p){
      return living().some(r=>dist(p,pos(r))<=5);
    }
    function lit(p){
      return lamp&&dist(spot(lamp),p)<=40;
    }
    function see(id,p){
      return able(hero(id))&&board.line(spot(id),p,lit(p),style==='clear');
    }
    function route(start,budget,goal,player,exclude,allowed=()=>true){
      const allies=squad().filter(id=>id!==exclude).map(spot);
      const guards=living().filter(r=>r.id!==exclude).map(pos);
      const walls=player?guards:up().map(spot);
      return board.walk({grid:deal.grid,start,budget,occupied:allies.concat(guards),blocked:walls,
        allowed,goal,costly:style!=='brush'});
    }
    function travel(id,plan,max,why,extra={}){
      need(plan.paid<=max,'movement overspend');
      const r=sentries.find(g=>g.id===id);
      if(!r&&why!=='withdraw'){
        const steps=[plan.start,...plan.path.map(t=>t.point)];
        need(steps.slice(0,-1).every((p,k)=>!living().some(f=>dist(pos(f),p)<=5&&dist(pos(f),steps[k+1])>5)),'leaving unopposed reach');
      }
      if(r)r.xy=[...plan.end,0];
      else pc[ids.indexOf(id)]=[...plan.end,0];
      log('move',{id,why,budget:max,...plan,...extra});
    }
    const markHit=(t,amount)=>{
      const v=damage(t,amount);
      if(!t.e.hp){
        for(const id of crew)if(see(id,pos(t)))known.delete(id+'/'+t.id);
        log('fallen',{id:t.id});
        if(t===sentries[2])note.chiefAt=frame.now;
      }
      return v;
    };
    function enemyStep(r,rd){
      if(!r.e.hp)return true;
      r.guarded=false;r.reaction=true;
      const speed=r.e.m.speed-(r.speedUntil==null?0:10);
      const boss=r===sentries[2],idx=frame.boundary.index;
      const here=()=>pos(r);
      if(!boss&&note.chiefAt!==null){
        // Only the referee selects a shackle. A PC has not been told this
        // intention. Treat reaching it and actually using an action separately.
        const post=deal.hook==='deep'?[16,10]:[15,10];
        const plan=route(here(),2*speed,p=>board.inside(p)==='kennel'&&dist(p,post)<=5&&dist(p,post)>0,
              false,r.id,p=>!board.rally(p)&&dist(p,post)>0);
        if(plan.need!==null&&(!plan.need||plan.paid>0)){
          const dash=plan.need>speed;
          const viewers=up().filter(id=>see(id,here())||plan.path.some(s=>see(id,s.point)));
          if(plan.paid){
            own(idx,r.id,'Disengage',ref('Goblin'),()=>({id:r.id,runner:true}),'bonus');
            if(dash)own(idx,r.id,'Dash',ref('Dash'),()=>({id:r.id}));
            if(!startedRun.has(r.id)){
              note.runner.push({id:r.id,at:frame.now,viewers});
              startedRun.add(r.id);
            }
            for(const id of viewers){
              const last=[plan.start,...plan.path.map(t=>t.point)].filter(t=>see(id,t)).at(-1);
              known.set(id+'/'+r.id,{step:last,at:frame.now,rd});
            }
            travel(r.id,plan,speed*(dash?2:1),'run',{speed,dash,viewers,disengage:true});
          }
          if(!dash&&dist(here(),post)<=5&&board.inside(here())==='kennel'){
            own(idx,r.id,'release-one',ref('H3'),()=>({id:r.id,at:frame.now}));
            log('release',{id:r.id,point:here(),anchor:post});
            endNow('first-wolf');
          }
          return true;
        }
        log('blocked',{id:r.id,point:here()});
      }
      const targets=up().filter(id=>board.line(here(),spot(id),true,true));
      if(!targets.length)return true;
      const person=peer(r.id,rd,'picket-target',targets,id=>id,id=>
          100*Number(dist(here(),spot(id))>5)+dist(here(),spot(id))-
          5*Number(tempers.has(id)));
      const i=ids.indexOf(person),a=hero(person);
      if(boss&&!r.javelins&&dist(here(),spot(person))>5){
        const plan=route(here(),speed,p=>dist(p,spot(person))<=5,false,r.id,
            p=>board.inside(p)!=='kennel'&&!board.stairs(p));
        if(plan.paid){
          own(idx,r.id,'Disengage',ref('Goblin Boss'),()=>({id:r.id}),'bonus');
          travel(r.id,plan,speed,'close',{disengage:true});
        }
      }
      const reach=dist(here(),spot(person));
      const melee=reach<=5;
      if(!melee&&boss&&!r.javelins){
        own(idx,r.id,'Dodge',ref('well-dodge'),()=>({}));r.guarded=true;return true;
      }
      const bow=!melee&&!boss,weapon=melee?'Scimitar':bow?'Shortbow':'Javelin';
      const count=melee&&boss?2:1;
      if(!melee&&boss)r.javelins--;
      own(idx,r.id,count===2?'Multiattack':weapon,ref(r.name),()=>{
        for(let j=0;j<count&&able(a)&&r.e.hp>0;j++){
          const disadvantage=!!j||defending.has(person)||!melee&&(prone.has(person)||reach>(bow?80:30));
          const advantage=melee&&prone.has(person);
          const edge=Number(advantage)-Number(disadvantage);
          const draw=(size,...bits)=>dice(size,'second',rd,r.id,weapon,person,j,...bits);
          const pair=[draw(20,0),...(edge?[draw(20,1)]:[])];
          const face=edge>0?Math.max(...pair):Math.min(...pair);
          const crit=face===20,bonus=weapon==='Javelin'?2:4;
          let ac=a.p.ac+5*Number(i===0&&shieldOn),hit=crit||face!==1&&face+bonus>=ac,shield=false;
          if(i===0&&a.p.cls==='Wizard'&&hit&&!crit&&!shieldOn&&protect(a,person,'Shield')){
            shield=true;shieldOn=true;ac+=5;hit=face+bonus>=ac;
          }
          const amount=hit?draw(6,'hurt',0)+(crit?draw(6,'hurt',1):0)+(weapon==='Javelin'?0:2):0;
          const before=a.hp,retaliates=melee&&hit&&i===2&&a.temp>0&&frostUntil>frame.now;
          if(amount)harm(i,amount,crit);
          if(!able(a))defending.delete(person);
          if(retaliates){log('frost',{id:person,target:r.id});markHit(r,5);}
          if(amount)r.shown=true;
          log('attack',{id:r.id,target:person,weapon,reach,edge,pair,ac,shield,amount,before,after:a.hp,j});
        }
        return {id:r.id,weapon};
      });
      return true;
    }
