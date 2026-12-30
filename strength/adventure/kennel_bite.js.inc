    // Chained wolves can turn on entrants under the literal reading, but
    // never reach the steps. A loose wolf checks the last direction of the
    // intrusion before acquiring new targets at the corner.
    function lunge(r,rd){
      if(!r.e.hp||pack.quell)return;
      if(!r.freed&&!(rule.attackVisitors&&visitors().length))return;
      if(rule.nextRound&&r.freeRound===rd)return;
      const id=r.id,idx=frame.boundary.index;
      const speed=r.e.m.speed-(r.speedUntil==null?0:10);
      const start=pos(r);
      const all=[...living().filter(t=>t.name!=='Wolf'),...teeth()];
      const blocked=up().map(spot);
      if(rule.attackVisitors)blocked.push(...visitors().map(pos));
      const busy=all.filter(t=>t!==r).map(pos).concat(squad().map(spot));
      const locked=!r.freed;
      const ok=p=>!(p[0]===15&&p[1]===10)&&(!locked||cave(p));
      const isGob=k=>k.startsWith('watch-');
      const atPoint=k=>isGob(k)?pos(sentries.find(t=>t.id===k)):spot(k);
      const perceive=p=>{
        const options=rule.attackVisitors?visitors().map(t=>t.id):[];
        // Movement in the same small kennel is audible. Once out of the
        // room acquire PCs by sight or by adjacent movement, not across walls.
        if(!locked)for(const k of up()){
          if(wolfLine(p,spot(k))||(dist(p,spot(k))<=5&&board.line(p,spot(k),true)))options.push(k);
        }
        return options;
      };
      const contact=(p,target)=>board.line(p,atPoint(target),true)&&dist(p,atPoint(target))===5;
      const choose=(p,options,step)=>peer(id,rd,'H3-track-'+step,options,k=>k,
        k=>dist(p,atPoint(k))-5*Number(tempers.has(k)));
      const leg=(from,goal,budget,phase)=>board.walk({grid:deal.grid,start:from,budget,
        occupied:busy,blocked,allowed:ok,goal,phase});
      const pick=(p,n)=>{
        const all=perceive(p);
        const near=all.filter(k=>contact(p,k));
        return choose(p,near.length?near:all,n);
      };
      let aim=pick(start,0),here=start,left=speed;
      let path=[],paid=0;
      const step=goal=>{
        const phase=path.filter((t,i)=>{const a=i?path[i-1].point:start;
          return t.point[0]!==a[0]&&t.point[1]!==a[1];}).length;
        const v=leg(here,goal,left,phase);
        path=path.concat(v.path);left-=v.paid;paid+=v.paid;here=v.end;
      };
      if(!aim&&r.freed&&cave(start)){
        step(p=>board.stairs(p)||board.mouth(p));
        aim=pick(here,1);
      }
      const stepTarget=aim;
      if(aim&&!contact(here,aim)&&left>=5)step(p=>contact(p,aim));
      if(paid){
        const prev=[start,...path.map(t=>t.point)];
        const threatened=prev.slice(0,-1).some((p,j)=>up().some(k=>
            contact(p,k)&&!contact(prev[j+1],k)&&see(k,p)));
        // Don't grant an unpriced exit from a PC's reach.
        if(threatened){
          own(idx,id,'Disengage',ref('Disengage'),()=>{log('wolf-retreat',{id});return {};});
        }
        r.xy=[...here,0];
        log('wolf-move',{id,start,path,paid,end:here,budget:speed,locked,stepTarget,threatened});
        if(threatened)return;
      }
      const target=pick(here,2);
      if(!target||!contact(here,target))return;
      const goblin=isGob(target),victim=goblin?sentries.find(t=>t.id===target):null;
      const i=ids.indexOf(target),a=goblin?null:hero(target);
      const q=atPoint(target);
      const enemies=teeth().concat(rule.attackVisitors?[]:sentries.filter(t=>t.e.hp>0));
      const allies=enemies.filter(t=>t!==r&&dist(pos(t),q)<=5&&board.line(pos(t),q,true));
      const seen=goblin||see(target,here),visible=wolfLine(here,q);
      const fallen=goblin?!!victim.onGround:prone.has(target);
      const adv=allies.length>0||!seen||fallen;
      const dis=!visible||(!goblin&&seen&&defending.has(target));
      const edge=Number(adv)-Number(dis);
      const draw=(size,what,j)=>dice(size,'H3','bite',id,rd,target,what,j);
      if(!goblin)resist(id,target);
      own(idx,id,'Bite',ref('Wolf'),()=>{
        const pair=[draw(20,'hit',0),...(edge?[draw(20,'hit',1)]:[])];
        const face=edge>0?Math.max(...pair):Math.min(...pair),crit=face===20;
        let ac=goblin?13:a.p.ac+5*Number(i===0&&shieldOn);
        let hit=crit||face!==1&&face+4>=ac,shield=false;
        if(i===0&&a.p.cls==='Wizard'&&hit&&!crit&&!shieldOn&&protect(a,target,'Shield')){
          shield=true;shieldOn=true;ac+=5;hit=face+4>=ac;
        }
        const amount=hit?2+Array.from({length:crit?4:2},(_,j)=>draw(4,'harm',j)).reduce((u,v)=>u+v,0):0;
        const before=goblin?victim.e.hp:a.hp;
        const cold=hit&&i===2&&a.temp>0&&frostUntil>frame.now;
        if(hit){
          if(goblin)markHit(victim,amount);
          else{
            harm(i,amount,crit);
            if(!able(a))defending.delete(target);
            if(cold){log('frost',{id:target,target:id});markHit(r,5);}
          }
        }
        const after=goblin?victim.e.hp:a.hp;
        const save=hit&&after>0?draw(20,'save',0):null;
        const mod=goblin?victim.e.m.save[0]:a.p.save[0];
        need(Number.isInteger(mod),'missing strength save');
        if(save!==null&&save+mod<11){
          if(goblin)victim.onGround=true;else prone.add(target);
        }
        log('bite',{id,target,goblin,from:here,to:q,allies:allies.map(t=>t.id),locked,
                    seen,visible,fallen,adv,dis,edge,pair,ac,hit,crit,shield,cold,amount,before,after,save,mod});
        return {id,target,amount};
      });
    }
