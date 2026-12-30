    // Printed, held weapon only. The second seat uses an Attack action,
    // with no inference of a subclass, Weapon Mastery or a fighting style.
    const seat='cleric',kit=rules['Pillar Gear'].row;
    const wielder=actor(seat);
    const column=()=>world().pillars.find(p=>p.id==='pillar-west');
    let surgeRound=-1,previousAttack=-1;
    const equipped=()=>inventory.forActor(seat).read().held.some(v=>v.id===kit.item&&
       inventory.inspect(v.id).uid===kit.weapon+'|XPHB');
    const mayStrike=(o,burst)=>o.actorId===seat && c.active===seat && able(seat) &&
      !prone.has(seat) && !aid.subject(seat) && at(seat)==='13' && !along(seat) &&
      equipped() && travel(c.stock,inventory,seat).hands>=kit.hands-1 &&
      (burst?kit.cls==='Fighter'&&previousAttack===round&&surgeRound!==round&&wielder.surge>0:openMain(seat)) &&
      o.visible.pillars.some(p=>p.id==='pillar-west'&&p.humming&&p.clear&&p.feet===5)
       ? [{target:'pillar-west',itemId:kit.item}]:[];
    function strike(ctx,burst){
      need(column().hp>0&&column().state==='active'&&equipped(),'not a visible active target');
      const a=wielder;
      const rage=kit.cls==='Barbarian'&&a.rageOn;
      const reckless=kit.cls==='Barbarian'&&c.plan.reckless;
      const pay=burst?a.surge:null;
      if(burst){surgeRound=round;a.surge--;}else previousAttack=round;
      if(reckless)exposed.add(seat);
      const mod=a.p.stat[kit.ability],prof=kit.proficient?a.p.pb:0;
      need(a.p.cls===kit.cls&&a.p.level===17&&Number.isSafeInteger(mod),'other sheet');
      const hits=[];
      for(let n=0;n<kit.count&&column().hp>0;n++){
        const index=(burst?kit.count:0)+n;
        const roll=(label,die,k)=>support.extra('smash/'+index+'/'+label+'/'+k,die);
        const brutal=reckless&&n===0;
        const faces=[roll('aim',20,0)];
        if(reckless&&!brutal)faces.push(roll('aim',20,1));
        const natural=Math.max(...faces),total=natural+mod+prof;
        const crit=natural===20,hit=crit||natural!==1&&total>=17;
        const copies=hit?(crit?2:1):0;
        const draw=(tag,die,n=1)=>Array.from({length:copies*n},(_,i)=>roll(tag,die,i));
        const base=draw('weapon',kit.die);
        const light=kit.cls==='Paladin'?draw('radiant',8):[];
        const extra=brutal?draw('brutal',10,2):[];
        const damage=hit?Math.max(0,[...base,...light,...extra].reduce((v,h)=>v+h,mod+(rage?4:0))):0;
        const prior=column().hp;
        npc.strike(ctx.attempt.target,{natural,total,damage,type:kit.type,radiant:light},ctx.actionId);
        hits.push({index,faces,natural,total,crit,hit,base,light,extra,damage,prior,after:column().hp});
      }
      logAt('smash',{id:seat,action:ctx.actionId,weapon:kit.weapon,hand:kit.item,mod,prof,
        rage,reckless,burst,pay,remaining:burst?a.surge:null,hits});
    }
    const smash=simple('break-pillar','Attack','main',o=>mayStrike(o,false),ctx=>strike(ctx,false));
    const repeat=simple('repeat-pillar','Action Surge','free',o=>mayStrike(o,true),ctx=>strike(ctx,true));
