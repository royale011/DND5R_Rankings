  function support(immediate){
    if(reserve||priest.dead||!priest.hp)return false;
    const allies=members.map(a=>({id:a.i,hp:a.hp,max:a.max,dead:a.dead,temp:a.temp,
      near:dist[HERO][a.i]<=30,stable:a.stable,position:orderAfter(a.i)}));
    const offered=hero.grants.map(([n,v])=>[n,v]).concat([['Preserve Life','channel'],['Divine Spark','channel']]).filter(([s,v])=>allowed(s,v));
    const option=choose({allies,offered,main:true,immediate,groupHarm:harmed,incoming:storm,
      retreat:false,held:false,blessed:blessing,owner:HERO,hostileReactionWitnessed:sawWard&&observedNewTurn});
    const {name,via,target}=option;
    decisions.push([turn,option,immediate,harmed,storm,cooldown]);
    if(via==='hold')return false;
    const missing=members.filter(a=>!a.dead&&a.hp<a.max).sort((a,b)=>Number(a.hp!==0)-Number(b.hp!==0)||Number(a.stable)-Number(b.stable)||a.hp/a.max-b.hp/b.max||orderAfter(a.i)-orderAfter(b.i)||a.i-b.i);
    const blocked=via!=='channel'&&defile&&(reaction==='repeat'||curse===null)&&dist[HERO][BOSS]<=60;
    if(blocked){
      defile=false;sawWard=true;observedNewTurn=false;
      if(!check(priest,2,23,37)){
        curse=turn;
        pay(name,via,target,true);
        records.push([9,turn,name]);
        return name!=='Healing Word';
      }
    }
    const lv=pay(name,via,target);
    const bonus=life&&via==='slot'?2+lv:0;
    const oldSelf=priest.hp;
    let other=false;
    function heal(a,n,perTarget=0){
      assert(!a.dead&&a.hp<a.max);
      const prior=a.hp;
      const gain=Math.min(n+perTarget,a.max-prior);
      const extra=gain-Math.min(n,a.max-prior);
      restore(a,n+perTarget);
      assert.equal(prior+gain,a.hp);
      effects.push([turn,name,a.i,prior,a.max,n,perTarget,gain,extra]);
      priest.impact+=gain;
      if(a.i!==HERO&&gain)other=true;
    }
    const amount=(tag,n,sides)=>sup?n*sides:total(HERO,tag,n,sides);
    if(name==='Preserve Life'){
      let left=100;
      const patients=missing.filter(a=>a.hp<Math.floor(a.max/2)&&dist[HERO][a.i]<=30);
      const allocation=new Map();
      for(const a of patients.filter(a=>!a.hp)){allocation.set(a,1);left--}
      for(const a of patients){
        const used=allocation.get(a)??0;
        const add=Math.min(left,Math.floor(a.max/2)-a.hp-used);
        allocation.set(a,used+add);left-=add;
      }
      for(const [a,n]of allocation)if(n)heal(a,n);
      assert(left>=0&&left<100);
    }else if(name==='Divine Spark'){
      assert.notEqual(target,HERO);heal(members[target],amount(71,4,8)+hero.prime);
    }else if(name==='Mass Heal'){
      let left=700;
      for(const a of missing){
        if(!left)break;
        const n=Math.min(left,a.max-a.hp);
        heal(a,n,bonus);left-=n;
      }
    }else if(name==='Mass Cure Wounds'){
      const n=amount(72,5,8)+hero.prime;
      for(const a of missing)heal(a,n,bonus);
    }else if(name==='Heal'||name==='Healing Word'){
      heal(members[target],name==='Heal'?70:amount(35,2,4)+hero.prime,bonus);
    }else if(name==='Power Word Fortify'){
      const group=awake().filter(a=>!a.temp).sort((a,b)=>a.hp-b.hp||a.i-b.i);
      let left=120;
      for(const [i,a] of group.entries()){
        const n=Math.ceil(left/(group.length-i));a.temp=n;left-=n;
        effects.push([turn,name,a.i,n]);
      }
      assert.equal(left,0);
    }else {assert.equal(name,'Bless');blessing=true;}
    if(other&&blessed&&via==='slot'){
      const pre=priest.hp;priest.hp=Math.min(priest.max,priest.hp+2+lv);
      effects.push([turn,"Blessed Healer",HERO,pre,priest.max,2+lv,0,priest.hp-pre,0]);
    }
    assert.ok(priest.hp>=oldSelf);
    return name!=='Healing Word';
  }
  function orderAfter(i){
    const letter=initiative.findIndex(v=>v[0]===i),slot=initiative.findIndex(v=>v[0]===HERO);
    return (letter-slot+initiative.length)%initiative.length;
  }
