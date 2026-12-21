    const rule=kennel.facts(deal.kennel);
    const pack=note.pack={released:0,freeAt:null,provoked:null,checks:0,loose:false,
      initiative:null,alarm:null,arrival:null,brave:null,quell:false,turns:[],signal:[]};
    const placeInRound=()=>frame.boundary.ordinal;
    const instant=()=>({at:frame.now,rd:frame.boundary.round,order:placeInRound()});
    const activeWolves=()=>pack.quell?[]:wolves.filter(t=>t.freed&&t.e.hp>0);
    const teeth=()=>wolves.filter(t=>t.e.hp>0);
    const chained=()=>teeth().filter(t=>!t.freed);
    const visitors=()=>sentries.filter(t=>t.e.hp>0&&board.inside(pos(t))==='kennel');
    const cave=p=>board.inside(p)==='kennel';
    const bright=p=>['post','bank'].includes(board.inside(p))||!!lit(p);
    const wolfLine=(p,q)=>board.line(p,q,bright(q))&&bright(q);
    const seeWolves=who=>activeWolves().filter(t=>see(who,pos(t)));
    const witness=posn=>teeth().some(t=>wolfLine(pos(t),posn));
    const hiss=new Set();let noticed=false;
    function cue(why){
      // A rattle is a reason to clear the lip, not knowledge of DCs or order.
      const witnesses=up().filter(id=>teeth().some(t=>see(id,pos(t))));
      for(const id of witnesses)hiss.add(id);
      log('warn',{why,witnesses});
    }
    function provoke(victim,down){
      if(pack.provoked||pack.quell||!chained().length||!cave(pos(victim)))return;
      const witnessed=witness(pos(victim));
      log('witness',{id:victim.id,witnessed,down});
      if(!kennel.goaded(rule,{victim:victim.id,witnessed,down,shot:true}))return;
      pack.provoked={...instant(),victim:victim.id};
      log('goad',{id:victim.id,order:placeInRound()});if(rule.cue==='strike'){noticed=true;cue('chains');}
    }
    function looseWolf(t,why){
      need(!t.freed&&t.e.hp>0,'second release');
      t.freed=true;t.freeRound=frame.boundary.round;t.freeOrder=placeInRound();
      pack.freeAt??=instant();pack.released++;
      log('free',{id:t.id,why,point:pos(t),order:placeInRound()});
      cue('free');
    }
    function tug(){
      const t=pack.provoked;
      if(!t||pack.quell||!chained().length)return;
      const visible=up().filter(id=>chained().some(u=>wolfLine(pos(u),spot(id))));
      if(!visible.length)return;
      const raw=dice(20,'H3','chains',++pack.checks);
      // Counterfactual dice are disclosed and used only by the finite
      // enumeration. No combatant has access to the branch or to the roll.
      const die=deal.forced===undefined?raw:deal.forced.includes(pack.checks)?20:1;
      const step=kennel.chain({loose:pack.loose,roll:die});
      log('chain',{id:wolves[0].id,step:pack.checks,raw,die,visible,...step});
      pack.loose=step.loose;
      if(!noticed&&(rule.cue==='pull'||step.loose)){noticed=true;cue('chains');}
      if(step.free)for(const target of chained())looseWolf(target,'chains');
    }
    function resist(id,target){
      if(pack.alarm)return;
      pack.alarm={...instant(),id,target};
      log('fight',{id,target,order:placeInRound()});
    }
    function arrive(b){
      if(pack.alarm&&b.kind==='turn'&&b.round===pack.alarm.rd+2&&b.ordinal===pack.alarm.order){
        pack.arrival={...instant(),count:dice(4,'H3','investigators')};
        log('investigate',pack.arrival);endNow('investigators');
      }
    }
    function handle(id,i,view){
      own(i,id,'Influence',ref('H3'),()=>{
        const d=dice(20,'H3','soothe',id,'first'),e=dice(20,'H3','soothe',id,'second');
        need(!hero(id).p.trained.has('Animal Handling'),'recheck proficiency');
        const mod=hero(id).p.stat[4];
        pack.brave={...instant(),id,view,mod,d,e};pack.quell=Math.min(d,e)+mod>=15;
        log('soothe',{id,d,e,mod,pass:pack.quell,view});
        return {id,skill:'Animal Handling',success:pack.quell};
      });
    }
    // Recheck what is physically visible on this turn, including the fallen.
    // Never give the group target coordinates or a future chain check.
    const told=new Set(),helpers=new Set(),shared=new Set();
    function news(id){
      const relay=rule.report?up().filter(k=>k!==id&&dist(spot(k),spot(id))<=30&&
          board.line(spot(k),spot(id),bright(spot(id)))&&bright(spot(id))):[];
      for(const r of sentries){
        if(r.e.hp>0||!cave(pos(r))||!see(id,pos(r))||told.has(id+'/'+r.id))continue;
        told.add(id+'/'+r.id);
        const informed=[id,...relay];
        log('report',{id,subject:r.id,relay,point:spot(id),atBody:pos(r)});
        for(const who of informed)known.delete(who+'/'+r.id);
      }
      if(noticed&&!pack.quell&&chained().some(t=>see(id,pos(t))))hiss.add(id);
      if(hiss.has(id)&&!shared.has(id)&&noticed){
        shared.add(id);
        for(const who of relay)hiss.add(who);
        log('caution',{id,point:spot(id),relay});
      }
    }
    function leaveAfterShot(id,movement){
      const stamp=pack.provoked;
      if(rule.cue!=='strike'||!stamp||stamp.rd!==frame.boundary.round||stamp.order!==placeInRound()||!hiss.has(id))return;
      news(id);
      if(squad().some(k=>!able(hero(k)))||hostiles(id).length||threat(spot(id)))return;
      const prior=note.log.find(e=>e.type==='move'&&e.id===id&&e.round===stamp.rd);
      const phase=prior?prior.path.filter((v,j)=>{
        const a=j?prior.path[j-1].point:prior.start;
        return a[0]!==v.point[0]&&a[1]!==v.point[1];
      }).length:0;
      const rest=movement-(prior?.paid??0);
      if(rest<5)return;
      const plan=board.walk({grid:deal.grid,start:spot(id),budget:rest,phase,
        occupied:[...up().filter(k=>k!==id).map(spot),...living().map(pos)],blocked:living().map(pos),
        allowed:p=>!cave(p),goal:p=>board.inside(p)==='bank'&&p[1]>=12});
      if(plan.paid>0&&plan.path.every(q=>!threat(q.point)))travel(id,plan,rest,'after-shot',{phase});
    }
    function observedOpening(r){
      const viewers=up().filter(id=>see(id,pos(r)));
      for(const id of viewers)helpers.add(id+'/'+r.id);
      log('saw-key',{id:r.id,viewers});
    }
    function intercept(i,rd,movement){
      const id=ids[i],from=spot(id),nearby=seeWolves(id);
      const request={wounded:squad().some(k=>!able(hero(k))),canSee:nearby.length>0,
          free:nearby.length>0,alarm:hiss.has(id),corner:board.stairs(from)||board.mouth(from),
          calm:rule.calm,canCalm:!pack.brave&&!pack.alarm,withdraw:rule.withdraw,holdLine:rule.holdLine};
      // No response to a release that no one saw. Natural turns and attacks
      // continue until a wolf is actually seen, or the group settles down.
      const result=kennel.choose(request);
      if(result==='continue')return false;
      const view=nearby.map(t=>t.id);
      log('response',{id,request,result,view,from});
      if(result==='calm'){handle(id,i,view);return true;}
      if(result==='leave'||result==='step-away'){
        if(result==='leave')recall=true;
        const goal=result==='leave'?board.rally:p=>board.inside(p)==='bank'&&p[1]>=12;
        const p=route(from,movement,goal,true,id,p=>!cave(p));
        own(i,id,'Disengage',ref('Disengage'),()=>{log('disengage',{id});return {};});
        if(p.paid)travel(id,p,movement,'break-line');
        return true;
      }
      if(result==='wait'){dodge(i);return true;}
      offHand(i,rd);
      if(rule.preferHandler&&nearby.every(t=>dist(spot(id),pos(t))>5)){
        const reported=hostiles(id).filter(r=>helpers.has(id+'/'+r.id));
        const who=peer(id,rd,'chain-operator',reported,t=>t.id,t=>dist(spot(id),pos(t)));
        if(who){
          log('retask',{id,target:who.id});
          if(!counter(i,who,rd))dodge(i);
          return true;
        }
      }
      const prey=peer(id,rd,'H3-defense',nearby,t=>t.id,t=>dist(from,pos(t))-5*Number(t.e.hp*2<=t.e.m.hp));
      if(!counter(i,prey,rd))dodge(i);
      return true;
    }
