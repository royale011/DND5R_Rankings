  // This works with or without a Cleric. The team's information at R3 is
  // limited to visible allies and the named artifact custodians.
  function touchAlly(id){
    if(id!=='Paladin'||pc(id).p.cls!=='Paladin'||!pc(id).bonus||!pc(id).lay||hands(id)>=2||!inTurn(id)||!able(id)||!see(id))return null;
    const allies=ids.filter(k=>!noReturn.has(k)&&central.has(k)&&zone(k)===cave&&!pc(k).dead&&pc(k).hp*2<=pc(k).p.hp&&
      Math.abs(ids.indexOf(id)-ids.indexOf(k))<=1&&radius(k,id)<=5);
    return allies.sort((a,b)=>Number(pc(a).hp>0)-Number(pc(b).hp>0)||Number(!held(a,'chime'))-Number(!held(b,'chime'))||pc(a).hp/pc(a).p.hp-pc(b).hp/pc(b).p.hp)[0]??null;
  }
  add('touch-ally','healing',{fields:['recipient'],check:(id,v)=>{
    need(v.recipient&&touchAlly(id)===v.recipient,'not within reach');
    return plan(0,'bonus');
  },apply:ctx=>{
    const k=ctx.attempt.recipient,id=ctx.actorId;
    const source=pc(id),v=pc(k);
    const was=source.lay,hp=v.hp,amount=Math.min(v.p.hp-hp,50,was);
    need(source.bonus&&amount>0&&touchAlly(id)===k,'changed healing pool');
    source.lay-=amount;source.bonus=false;
    if(!vecna.barred(k)){
       v.hp+=amount;
       if(!hp){v.successes=0;v.failures=0;v.stable=false;}
    }
    observedCare(k,hp,amount,v.hp,'Lay on Hands');
    note('companion-touch',{id,k,hp,amount,left:v.hp,old:was,pool:source.lay,barred:vecna.barred(k)});
  }});
