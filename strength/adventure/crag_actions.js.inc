  const log=[], permissions={accepted:false,freed:false}, written=new Set();
  const mobile=()=>ids.filter(k=>!actor(k).dead);
  const conscious=()=>ids.filter(k=>able(actor(k)));
  const record=(type,v={})=>log.push({time:s.now,type,...structuredClone(v)});
  const body=()=>ids.map(i=>{
    const a=actor(i);
    return [a.hp,a.dead,a.hd,a.slots.slice(),a.stable,a.failures,a.successes];
  });
  const stockpile={coins:0,frog:false,potions:0,chiefPotion:1,proof:false};
  const foot=()=>mobile().every(i=>able(actor(i)));
  const itemNames=['evidence','coin1','coin2','coin3','jade','red-a','red-b'];
  for(const id of itemNames)entities.push({id,kind:'item',zone:'h8'});
  entities.push({id:'chief-draught',kind:'item',holder:'Yeemik'});
  const custody=(entityId,fromHolder,toHolder,zone)=>({kind:'custody',entityId,fromHolder,toHolder,at:zone});
  const meeting=()=>npc.signs().chief&&npc.signs().hostage;
  const equipped=i=>actor(i).p;
  const advantage=(tag,n,...address)=>face(seed,n,'crag-deal',tag,...address);
  const groupAt=room=>mobile().every(i=>at(i)===room);
  const worn=i=>loans.filter(v=>held(v.entityId)===i).reduce((n,v)=>n+v.lb,0);
  const free=i=>equipped(i).stat[0]*2+10;
  // cp & sp are counted separately at the search. The heavy coin bag is
  // checked before accepting it, with a conservative extra carrying margin.
  const roomFor=i=>15*free(i)-worn(i)-10;
  const ready=i=>npc.cleared(at(i))&&able(actor(i));
  const localTask=(label,refKey,eligible,resolve,onApply,seconds=6,channel='main')=>
    action(label,refKey,o=>yes(able(actor(o.actorId))&&eligible(o.actorId)),
     ctx=>{need(eligible(ctx.actorId),'lost '+label);return resolve(ctx);},
     {duration:()=>seconds,channel,onApply});
  localTask('deal-hear','h6',i=>at(i)==='h6'&&meeting()&&!permissions.accepted,
      ()=>apply(),ctx=>{permissions.accepted=true;record('terms',{speaker:ctx.actorId,post:deal.post});});
  localTask('leave-prisoners','h6',i=>at(i)==='h6'&&permissions.accepted&&!written.has('gear'),()=>apply(),
    ()=>{written.add('gear');record('allowed-kit',{stock,carried:entities.filter(x=>ids.includes(held(x.id))).map(x=>x.id)});});
  action('stabilize-pc','life',o=>ids.filter(k=>k!==o.actorId&&able(actor(o.actorId))&&at(k)===at(o.actorId)&&
    !actor(k).dead&&!actor(k).hp&&!actor(k).stable&&npc.canAid(o.actorId,k)).map(target=>({target})),
    ctx=>{
      const i=ctx.actorId,target=ctx.attempt.target,a=actor(target);
      if(a.dead||a.hp||a.stable||!npc.canAid(i,target))return no('patient changed');
      const kit=held("Healer's Kit")===i&&stock.kit>0;
      const die=kit?null:advantage('medicine',20,i,target,ctx.startedAt);
      return apply([],{kit,die,target,ok:kit||die+equipped(i).mod.Medicine>=10});
    },{onApply:(ctx,{payload:p})=>{
      if(p.kit)stock.kit--;
      if(p.ok){
        const a=actor(p.target);a.stable=true;a.failures=0;a.successes=0;
        npc.trackLife(ctx.now);
      }
      record('aid',{...p,id:ctx.actorId,kitLeft:stock.kit});
    }});
  localTask('ignite','Torch',i=>permissions.accepted&&deal.equip&&!written.has(i+'-torch')&&
       held(i+'-torch')===i&&held(i+'-tinderbox')===i,
    ()=>apply(),
    ctx=>{light=ctx.now+H;written.add(ctx.actorId+'-torch');record('ignite',{id:ctx.actorId,light});});
  localTask('loan-draught','potion',i=>deal.potion&&permissions.accepted&&meeting()&&at(i)==='h6'&&
       stockpile.chiefPotion===1&&held('chief-draught')==='Yeemik'&&actor(i).hp<actor(i).p.hp,
    ctx=>apply([custody('chief-draught','Yeemik',null,'h6')],
      {amount:advantage('chief-draught',4,1)+advantage('chief-draught',4,2)+2}),
    (ctx,d)=>{
      const id=ctx.actorId,amount=d.payload.amount;
      stockpile.chiefPotion=0;record('loan-draught',{id,amount,healed:npc.heal(id,amount,ctx.now)});
    },12,'exclusive');
  const legTimes={'h6>h7':24,'h7>h8':12,'h8>h7':12,'h7>h6':24,'h6>h8':24,'h8>h6':24};
  for(const [k,secs] of Object.entries(legTimes)){
    const [from,to]=k.split('>');
    const label='march-'+from+'-'+to;
    localTask(label,from==='h7'||to==='h7'?'H7':'H3',
      i=>permissions.accepted&&at(i)===from&&groupAt(from)&&foot()&&
        (from==='h6'||npc.cleared(from))&&
        (!(k==='h6>h8'||k==='h8>h6')||written.has(k)),
      ctx=>apply([transfer(from,to,mobile(),ctx.positions)],{from,to,ids:mobile()}),
      (ctx,{payload:p})=>{
        npc.relocated(to,p.ids);
        record('leg',{...p,cost:secs});
      },secs,'exclusive');
  }
  const climbs=new Map();
  action('shaft-test','H3',o=>yes(permissions.accepted&&able(actor(o.actorId))&&
      ['h6','h8'].includes(at(o.actorId))),
    ctx=>{
      const who=ctx.actorId,direction=at(who)==='h6'?'up':'down';
      const key=direction+'/'+who,attempt=(climbs.get(key)??0)+1;
      const die=advantage('shaft',20,direction,who,attempt),bonus=equipped(who).mod.Athletics;
      const result=climb(die+bonus);
      return apply([],{who,direction,die,bonus,result,attempt,key,damage:result==='fall'?advantage('fall',6,direction,who,attempt):0});
    },{onApply:(_,d)=>{
      const p=d.payload;
      climbs.set(p.key,p.attempt);
      if(p.damage){actor(p.who).hit(p.damage,h.day.rd[ids.indexOf(p.who)]);npc.prone.add(p.who);}
      record('shaft',p);
    }});
  world('warn-chief','H7',ctx=>apply([transfer('h7','h8',['courier'],ctx.positions)]),
    ctx=>{npc.warned(ctx.now);record('warning',{at:ctx.now});});
  localTask('search-stores','h8',i=>at(i)==='h8'&&ready(i)&&!written.has('box')&&roomFor(i)>=52,
    ctx=>apply(itemNames.slice(1).map(n=>custody(n,null,ctx.actorId,'h8'))),
    ctx=>{written.add('box');stockpile.coins=3200;stockpile.frog=true;stockpile.potions=2;
      record('chest',{holder:ctx.actorId,coins:[1700,150],potions:2,statue:40,lb:40});},60,'exclusive');
  localTask('take-proof','h8',i=>at(i)==='h8'&&ready(i)&&npc.killed()&&!stockpile.proof&&roomFor(i)>=52,
    ctx=>apply([custody('evidence',null,ctx.actorId,'h8')]),
    ctx=>{stockpile.proof=true;record('evidence',{holder:ctx.actorId,blade:'defeated honor guard'});},60,'exclusive');
  // One physical item per administration. The action includes reaching
  // the recipient in a safe, cleared room before giving the potion.
  action('drink-draught','potion',o=>{
    const i=o.actorId;
    if(!ready(i)||!stockpile.potions)return [];
    const bottle=['red-a','red-b'].find(n=>held(n)===i);
    return !bottle?[]:ids.filter(k=>!actor(k).dead&&at(k)===at(i)&&actor(k).hp<actor(k).p.hp)
      .map(target=>({bottle,target}));
  },ctx=>{
    const {bottle,target}=ctx.attempt;
    if(held(bottle)!==ctx.actorId||actor(target).dead||at(target)!==at(ctx.actorId))return no('cannot treat');
    const amount=advantage(bottle,4,1)+advantage(bottle,4,2)+2;
    return apply([custody(bottle,ctx.actorId,null,at(ctx.actorId))],{bottle,target,amount});
  },{channel:'exclusive',duration:()=>12,onApply:(ctx,d)=>{
     stockpile.potions--;const e=d.payload,restored=npc.heal(e.target,e.amount,ctx.now);
     record('drink',{...e,restored,left:stockpile.potions});}});
  localTask('show-proof','h6',i=>permissions.accepted&&meeting()&&at(i)==='h6'&&held('evidence')===i&&!written.has('proof'),
    ctx=>apply([custody('evidence',ctx.actorId,'Yeemik','h6')]),
    ctx=>{written.add('proof');stockpile.proof=false;record('presented',{who:ctx.actorId});});
  localTask('agree-payment','influence',i=>meeting()&&at(i)==='h6'&&written.has('proof')&&!written.has('asked'),
    ctx=>{
      const who=ctx.actorId;
      const purse=['coin1','coin2','coin3','jade'].map(n=>held(n));
      need(purse.every(id=>ids.includes(id)&&at(id)==='h6'&&able(actor(id))),'unavailable belongings');
      const price=bargain({...stockpile,demand:deal.demand,stance:deal.stance,check:hostile=>{
        const faces=[advantage('offer',20,who,0)];if(hostile)faces.push(advantage('offer',20,who,1));
        const bonus=equipped(who).mod.Persuasion;
        return {faces,bonus,total:Math.min(...faces)+bonus};
      }});
      const effects=[];
      if(price.statue)effects.push(custody('jade',purse[1],'Yeemik','h6'));
      need([0,1000,2000,3200].includes(price.coins),'unbound coin split');
      for(const [n,v] of [['coin1',1000],['coin2',2000],['coin3',3200]]){
        if(price.coins>=v)effects.push(custody(n,purse[0],'Yeemik','h6'));
      }
      return apply(effects,{...price,who,requested:deal.demand});
    },(_,d)=>{
      written.add('asked');const v=d.payload;
      if(v.accepted){stockpile.coins-=v.coins;if(v.statue)stockpile.frog=false;permissions.freed=true;}
      record('ransom',{...v,left:stockpile.coins});
    });
  localTask('collect-pledge','h6',i=>at(i)==='h6'&&meeting()&&permissions.accepted&&written.has('proof')&&deal.demand===0,
    ()=>apply(),()=>{permissions.freed=true;record('promise');});
