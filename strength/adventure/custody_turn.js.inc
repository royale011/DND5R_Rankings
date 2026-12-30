    // Begin at the actual turn where the last active party member is down.
    // Snapshot every visible body, including any already dead. The group is
    // observed at this boundary, never selected retrospectively by final fate.
    const reactionRule=kennelResponse.policy(deal.custody);
    const arrest=note.interruptions=[];
    let wave=null, still=false, serial=0;
    const attemptedRecall=new Set();
    const atTurn=()=>({at:frame.now,round:frame.boundary.round,seq:serial,by:tag(frame.boundary.index)});
    const bodyState=id=>{
      const a=hero(id);
      return {id,point:spot(id),hp:a.hp,max:a.p.hp,ac:a.p.ac,dead:!!a.dead,stable:!!a.stable,
              good:a.stable?0:a.successes,bad:a.stable?0:a.failures};
    };
    const stationed=()=>sentries.filter(t=>t.e.hp>0).concat(assigned().filter(r=>r.zone==='threshold'));
    const seeFrom=(p,q)=>board.line(p,q,true,true);
    function recallPack(r,immediate){
      const rule=reactionRule;
      if(!wave||(!rule.cost&&!rule.cue)||!stationed().includes(r))return false;
      if(immediate&&(!rule.cue||rule.wait))return false;
      const start=pos(r);
      const open=wave.threats.filter(w=>!wave.called.includes(w.id)&&!wave.spent.includes(w.id)
        &&!attemptedRecall.has(r.id+'/'+w.id));
      const seen=kennelResponse.observable(start,open,dist,seeFrom);
      wave.guards.push({...atTurn(),start,immediate,seen:seen.map(w=>w.id)});
      if(!seen.length)return false;
      const attempts=rule.cue?seen:[peer(r.id,frame.boundary.round,'recall-wolf',seen,w=>w.id,w=>dist(w.point,start))];
      for(const w of attempts){
        const id=r.id,pair=id+'/'+w.id;
        need(!attemptedRecall.has(pair),'repeated instruction');
        attemptedRecall.add(pair);
        const answer=()=>{
          const faces=Array.from({length:rule.dice??0},(_,j)=>dice(20,'H3','recall',id,w.id,j));
          const ok=rule.cue||kennelResponse.influence(rule,faces);
          const e={...atTurn(),immediate,wolf:w.id,start,faces,ok,cost:rule.cost?1:0};
          wave.orders.push(e);
          if(ok)wave.called.push(w.id);
          return e;
        };
        if(rule.cost)own(frame.boundary.index,id,'Influence',ref('influence'),answer);
        else answer();
      }
      return !!rule.cost;
    }
    function lastThreat(){
      if(!frame.boundary||frame.boundary.kind!=='turn')return;
      if(up().length){
        if(wave)wave.rise=atTurn();
        still=false;wave=null;return;
      }
      if(still)return;
      still=true;
      const threats=activeWolves().map(r=>{
        const point=pos(r);
        const near=crew.filter(id=>dist(point,spot(id))===5&&wolfLine(point,spot(id)))
          .map(id=>({id,point:spot(id)}));
        return {id:r.id,point,near};
      }).filter(w=>w.near.length);
      if(!threats.length)return;
      const e={...atTurn(),body:crew.map(bodyState),threats,called:[],spent:[],orders:[],guards:[],turns:[],
        roster:stationed().map(r=>({id:r.id,point:pos(r)})),prefix:note.log.length};
      arrest.push(e);
      if(!reactionRule.snap)return;
      wave=e;
      // Only a pre-taught cue may follow the guard's own last attack.
      const guard=stationed().find(t=>t.id===e.by);
      if(guard)recallPack(guard,true);
    }
    function holdBite(w){
      if(!wave)return false;
      const who=wave.threats.find(r=>r.id===w.id);
      if(!who||wave.spent.includes(w.id))return false;
      need(w.e.hp&&w.freed&&dist(pos(w),who.point)===0,'wolf changed before turn');
      const turn={...atTurn(),point:pos(w),called:wave.called.includes(w.id)};
      wave.turns.push(turn);wave.spent.push(w.id);
      if(!turn.called){
        const target=peer(w.id,turn.round,'follow-through',who.near,t=>t.id).id;
        const i=ids.indexOf(target),a=hero(target);
        need(a.hp===0&&dist(pos(w),spot(target))===5&&wolfLine(pos(w),spot(target)),'no target');
        const draw=(size,k,j)=>dice(size,'H3','snap',w.id,turn.round,target,k,j);
        own(frame.boundary.index,w.id,'Bite',ref('Wolf'),()=>{
          const faces=[draw(20,'hit',0),draw(20,'hit',1)];
          const dice4=Array.from({length:4},(_,j)=>draw(4,'harm',j));
          const ac=a.p.ac+5*Number(i===0&&shieldOn);
          const {hit,amount}=kennelResponse.bite(faces,ac,dice4);
          const before=bodyState(target);
          if(hit&&!a.dead)harm(i,amount,true);
          // A motionless body can have been dead already. In that case the
          // action is wasted and never credited as another injury.
          Object.assign(turn,{target,before,faces,ac,dice4,hit,amount,after:bodyState(target)});
          return {target,hit,amount};
        });
      }
      if(wave.spent.length===wave.threats.length)wave=null;
      return true;
    }
