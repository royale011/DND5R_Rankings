  // Only participants who have entered the central room share this view.
  // Player actions never see the enemy HP, initiative dice, future targets or resistance budget.
  const radius=(a,b)=>Math.max(a===b?0:5,Math.abs(vecna.depth(a)-vecna.depth(b)));
  // A failed restoration is observable. Hidden wounds, DCs and save totals
  // are never offered to the controller. A conscious patient can signal
  // a recovered turn, a successful later heal is also evidence.
  const noReturn=new Set();
  function observedCare(id,was,gain,now,kind){
    if(was<pc(id).p.hp&&gain>0&&now===was){
      if(!noReturn.has(id))note('observed-no-recovery',{id,kindOfAid:kind});
      noReturn.add(id);
    }else if(now>was&&noReturn.delete(id))note('wound-cleared',{id,why:'healing'});
  }
  function reportRelief(id,offset){
    if(!noReturn.has(id)||!see(id)||!able(id)||!central.has(id))return;
    const pulse=notes.slice(offset).find(n=>n.kind==='afterthought-ongoing'&&n.id===id);
    if(pulse&&pulse.result>=pulse.dc){
      noReturn.delete(id);
      note('wound-cleared',{id,why:'patient-report',hp:pc(id).hp});
    }else if(!pulse&&notes.slice(offset).some(n=>n.kind==='death-save'&&n.id===id&&n.hp>0)){
      noReturn.delete(id);
      note('wound-cleared',{id,why:'self-recovery',hp:pc(id).hp});
    }
  }
  function recoveryChoice(id){
    if(!visitor||id!=='Bard'||!inTurn(id)||!able(id)||!see(id)||!central.has(id)||hands(id)>=2)return null;
    const self=pc(id),life=self.p.short==='Life';
    const picks=ids.filter(k=>!noReturn.has(k)&&central.has(k)&&zone(k)===cave&&!pc(k).dead&&pc(k).hp<pc(k).p.hp&&radius(k,id)<=60)
         .sort((a,b)=>pc(a).hp/pc(a).p.hp-pc(b).hp/pc(b).p.hp||ids.indexOf(a)-ids.indexOf(b));
    if(!picks.length)return null;
    const offered=(name,route,rank,targets)=>{
      const m=party.actors.find(q=>q.id===id);
      const g=m.sourceInventory.find(g=>g.resource===name&&g.families?.includes(route));
      if(!g)return null;
      const claim={actorId:id,claim:{grantId:g.grantId,spell:name,route,rank}};
      if(!m.io.enumerate(claim,m.io.snapshot()).length)return null;
      return {name,route,rank,grant:g.grantId,targets};
    };
    const nearby=picks.filter(k=>radius(id,k)<=30);
    const pool=nearby.filter(k=>pc(k).hp<Math.floor(pc(k).p.hp/2));
    const down=picks.filter(k=>!pc(k).hp);
    const need=picks.reduce((sum,k)=>sum+pc(k).p.hp-pc(k).hp,0);
    const close=pool.reduce((sum,k)=>sum+Math.floor(pc(k).p.hp/2)-pc(k).hp,0);
    if(life&&self.channel>0&&pool.length&&(pool.some(k=>!pc(k).hp)||close>=45)){
       return {name:'Preserve Life',route:'channel',targets:pool};
    }
    if((down.length>=2||need>=210)&&self.slots[8]){
      const all=offered('Mass Heal','slot',9,picks);if(all)return all;
    }
    if(down.length){
      const v=down[0];
      if(self.channel>0&&v!==id&&nearby.includes(v))return {name:'Divine Spark',route:'channel',targets:[v]};
      return offered('Heal','slot',6,[v])??offered('Heal','grand',6,[v])??offered('Mass Cure Wounds','intervention',5,nearby);
    }
    if(nearby.length>=2&&need>=90){
      const aoe=offered('Mass Cure Wounds','slot',5,nearby)??offered('Mass Cure Wounds','intervention',5,nearby);
      if(aoe)return aoe;
    }
    if(pool.length){
      const priority=pool[0];
      return offered('Heal','slot',6,[priority])??(self.channel>0&&priority!==id?
        {name:'Divine Spark',route:'channel',targets:[priority]}:null);
    }
    return null;
  }
  add('bandage','healing',{fields:['care'],check:(id,q)=>{
    const care=recoveryChoice(id);
    need(care&&digest(q.care)===digest(care),'stale patient or choice');
    return plan(1,'main',care.route==='channel'?null:
         {spell:care.name,grantId:care.grant,route:care.route,rank:care.rank},'start');
  },apply:ctx=>{
    const {care}=ctx.attempt,{actorId:id}=ctx;
    const a=pc(id),life=a.p.short==='Life';
    const {name,rank,route,targets}=care;
    const previous=a.channel;
    if(route==='channel'){
      need(a.channel>0&&!ctx.paid&&['Divine Spark','Preserve Life'].includes(name),'invalid channel');
      a.channel--;
    }else{
      need(ctx.paid,'unpaid aid');
      if(vecna.opposes(id,route==='grand'?9:rank)){
        note('denied-care',{id,care});return;
      }
    }
    const credits=[];
    const heal=(k,n,reason=name)=>{
       const target=pc(k);const before=target.hp;
       need(!target.dead&&Number.isSafeInteger(n)&&n>0,'invalid healing');
       if(!vecna.barred(k)){
         target.hp=Math.min(target.p.hp,before+n);
         if(target.hp>before&&!before)target.failures=target.successes=0;
         if(target.hp>before)target.stable=false;
       }
       observedCare(k,before,n,target.hp,reason);
       credits.push([k,before,n,target.hp,reason,vecna.barred(k)]);
       return before!==target.hp;
    };
    const anyOther=()=>credits.some(([k,b,n,h])=>b<h&&k!==id);
    const disciple=life&&route==='slot'?2+rank:0;
    const hpDice=n=>life?8*n:vecna.healRoll(id,n);
    if(name==='Preserve Life'){
       need(life,'wrong subclass');
       let balance=5*a.p.level;
       const share=new Map();
       for(const k of targets)if(pc(k).hp===0){share.set(k,1);balance--;}
       for(const k of targets){
          const used=share.get(k)??0;
          const n=Math.min(balance,Math.floor(pc(k).p.hp/2)-pc(k).hp-used);
          need(n>=0,'half HP ceiling');balance-=n;share.set(k,n+used);
       }
       for(const [k,n]of share)if(n)heal(k,n);
    }else if(name==='Divine Spark'){need(id!==targets[0],'self spark');heal(targets[0],hpDice(4)+a.p.stat[4]);}
    else if(name==='Mass Heal'){
       let n=700;
       for(const k of targets){
          const gain=Math.min(n,pc(k).p.hp-pc(k).hp);if(gain)heal(k,gain+disciple);n-=gain;
       }
    }else if(name==='Mass Cure Wounds'){
       const total=hpDice(5)+a.p.prime+disciple;
       for(const k of targets)heal(k,total);
    }else{need(name==='Heal','wrong grant');heal(targets[0],70+disciple);}
    if(anyOther()&&life&&route==='slot')heal(id,2+rank,'Blessed Healer');
    note('field-care',{id,care,credits,previous,left:a.channel});
  }});
