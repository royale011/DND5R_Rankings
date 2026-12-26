  const concern=()=>(active().length>0||openedAt===null)&&!released();
  const living=()=>day.party.filter(a=>!a.dead);
  const helpless=()=>living().length>0&&!day.party.some(able);
  const predator=()=>aftermath==='fuel'&&active().some(r=>r.name==='Fire Snake');
  const quiet=()=>aftermath!=='archive'&&concern()&&helpless()&&!predator()&&living().every(a=>a.stable);
  const recovery=recoveryClock(day.party,(i,episode)=>new Dice(
      seed^0x35b2ce7f^Math.imul(i+1,0x6e624eb7)^Math.imul(episode-1,0x1b873593)).die(4));
  const occurrences=[],falls=[],pauses=[];
  let firstFall=null,lastHelpless=false,delayedUntil=null,needsOrder=false;
  function stamp(rows){
    for(const t of rows){
      const item={...t,actorId:ids[t.i],slot:day.party[t.i].slots.slice(),order:frame.boundary.kind,round:frame.boundary.round};
      occurrences.push(item);
      note({action:'stable-'+t.type,...item,sourceRef:ref('stable return')});
    }
  }
  function aftercare(){
    stamp(recovery.observe(frame.now));
    const down=helpless()&&concern();
    if(down&&!lastHelpless){
      const f={when:frame.now,round:frame.boundary.round,who:frame.boundary.index??null,
        active:active().map(r=>r.id),points:pc.map(p=>[...p]),members:day.party.map(health)};
      falls.push(f);
      if(!firstFall) firstFall=f;
      note({action:'last-standing-fell',...f});
    }
    lastHelpless=down;
  }
  function schedulePause(now,proposed){
    if(!quiet())return proposed;
    const at=recovery.next();
    need(Number.isSafeInteger(at)&&at>now,'no lawful stable wake');
    if(at<=proposed)return proposed;
    const from=now;
    pauses.push({from,at});
    delayedUntil=at;
    return at;
  }
  function onWake(){
    if(delayedUntil!==null){
      need(quiet()&&frame.now===delayedUntil,'unexpected wake boundary');
      const {from,at}=pauses.at(-1);
      const rounds=Math.floor((at-from)/6);
      for(const [k,r] of rows.entries()){
        if(rounds)r.speedUntil=null;
        if(r.e.hp>0&&!r.e.dormant&&r.name==='Fume Drake'&&!r.charged&&rounds){
          const die=new Dice(seed^0xc299b2f3^Math.imul(k+1,0x165667b1)^Math.imul(pauses.length,0x85ebca6b));
          let count=0;
          while(count<rounds&&!r.charged){count++;r.charged=die.die(6)>=r.e.m.recharge;}
          note({action:'idle-recharge',actorId:r.id,rounds,count,charged:r.charged});
        }
      }
      needsOrder=reroll&&rounds>0;
      delayedUntil=null;
    }
    if(aftermath!=='archive'&&recovery.next()<=frame.now)stamp(recovery.wake(frame.now,a=>{
      need(healAmount(a,1)===1,'invalid natural HP gain');
    }));
  }
  function resumeOrder(initiatives){
    if(!needsOrder)return;
    needsOrder=false;
    const seedBase=seed^0xc2b2ae35^Math.imul(pauses.length,0x27d4eb2d);
    const die=i=>new Dice(seedBase^Math.imul(i+1,0x9e3779b1)).die(20);
    for(const [i,a]of day.party.entries())if(!a.dead)initiatives.set(i,die(i)+a.p.stat[1]);
    for(const [i,r]of rows.entries())if(!r.e.dormant&&r.e.hp>0)r.e.order=die(16+i)+r.e.m.init;
    note({action:'resume-order',pcs:[...initiatives.values()],foes:active().map(r=>[r.id,r.e.order]),at:frame.now});
  }
