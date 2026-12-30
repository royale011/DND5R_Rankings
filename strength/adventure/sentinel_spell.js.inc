  // One remote caster, one pool for both rooms. The first glow costs no
  // reaction. A visible V/S/M declaration creates a separate opportunity.
  const proxyRef='XPHB:5etools-src/data/spells/spells-xphb.json#/spell/79';
  const activeLinks=new Set(),lastProxy=new Map();
  const reserve=[4,3,3,3,3,1];
  let proxyAction=null,responding=null,resistance=3,seq=0,lastCast=null;
  function linkHost(id){
    if(!able(id)||kind(id)!=='Dread Warrior'||activeLinks.has(id))throw Error('no living conduit');
    activeLinks.add(id);
    note('proxy-glow',{id,level:w.book(),first:incoming.includes(id)?firstSeen:contactAt});
  }
  const canBorrow=id=>activeLinks.has(id)&&able(id)&&!heldOff(id)&&
      (opt.proxy!=='one'||lastCast!==clock())&&
      intruders.some(g=>able(g)&&visible(id,g)&&dist(g,id)<=120);
  function spellProposal(id){
    if(!canBorrow(id))return [];
    const visibleFoes=intruders.filter(g=>able(g)&&visible(id,g)&&dist(id,g)<=120);
    const rank=[3,4,5].find(x=>reserve[x-1]);
    // Use one safe area spell against a group; otherwise make a ranged
    // attack against a visible opponent. Do not infer exact saves or HP.
    const focus=visibleFoes.find(g=>{
      const targets=visibleFoes.filter(j=>meter(j,at(g))<=20);
      const allies=[...hostile.keys()].filter(h=>able(h)&&area(h)===area(g)&&
          (h===id||visible(id,h))&&meter(h,at(g))<=20);
      return targets.length>=2&&(!allies.length||(opt.proxy==='expend'&&targets.length>=3&&
        allies.length===1&&kind(allies[0])==='Wight'));
    });
    if(rank&&focus)return [{name:'Fireball',rank,point:at(focus),target:focus}];
    const ray=reserve[1]&&opt.proxy!=='frugal'&&!visibleFoes.some(g=>dist(id,g)<=5);
    return [{name:ray?'Scorching Ray':'Fire Bolt',rank:ray?2:0,target:choose(id,visibleFoes,0)}];
  }
  function offerCounter(o){
    const id=o.actorId;
    if(!responding||responding.hero!==id||!canAct(id)||!body(id).react||
       held.get(id).size>=2||!visible(id,responding.host)||dist(id,responding.host)>60||
       !body(id).prepared.has('Counterspell'))return [];
    const m=member(id),spell='Counterspell',route='slot';
    return m.sourceInventory.filter(g=>g.resource===spell&&g.grantId).flatMap(({grantId})=>
      m.io.enumerate({actorId:id,claim:{spell,grantId,route}},m.io.snapshot())
        .filter(x=>x.cost.channel==='reaction'&&x.cost.duration===0&&x.cost.rank>=3&&x.cost.route==='slot')
        .map(x=>({spell,grantId,route,rank:x.cost.rank,opportunityId:responding.token,target:responding.host})));
  }
  function installProxy(npcAction,adapters,mutation,yes){
    npcAction('borrow-action',REF,spellProposal,ctx=>{
      if(proxyAction||!canBorrow(ctx.actorId))throw Error('duplicate spell');
      return yes([],{host:ctx.actorId,name:ctx.attempt.name,rank:ctx.attempt.rank,target:ctx.attempt.target,point:ctx.attempt.point??null});
    },(ctx,{payload})=>{proxyAction={...payload};});
    adapters.push(mutation('cast-counterspell',proxyRef,{
      propose:offerCounter,
      precheck(o,d){
        if(!offerCounter(o).some(x=>Object.entries(x).every(([k,z])=>d[k]===z)))throw Error('missed reaction');
        const {spell,grantId,route,rank}=d;
        return {channel:'reaction',varWindow:true,duration:0,occupancy:0,payment:{timing:'start',claim:{spell,grantId,route,rank}}};
      },
      resolve(ctx){
        if(!ctx.paid||!responding||ctx.opportunity.id!==responding.token||body(ctx.actorId).react)
          throw Error('no reaction payment');
        const {host,hero,token}=responding;
        const dc=body(hero).p.dc;
        const face=lane('west-counter',host,responding.ordinal).die(20);
        const remote=['remote','resist'].includes(opt.proxy);
        const modifier=remote?8:3;
        const failed=face+modifier<dc;
        const spent=opt.proxy==='resist'&&failed&&resistance>0;
        const interrupted=failed&&!spent;
        return yes([],{hero,host,token,rank:ctx.attempt.rank,grantId:ctx.attempt.grantId,
          from:coords(hero),to:coords(host),feet:dist(hero,host),dc,face,modifier,remote,failed,spent,interrupted,
          until:interrupted&&opt.proxy!=='once'?clock()+60:null});
      },
      apply(_ctx,{payload}){
        if(payload.spent)resistance--;
        if(payload.until!==null)wardEnds.set(payload.host,payload.until);
        responding.result=payload;
      }
    }));
    adapters.push(mutation('settle-proxy',REF,{
      world(){
        if(!proxyAction?.outcome)throw Error('no pending effects');
        const {hits,checks}=proxyAction.outcome;
        return yes(stageHits(hits),{hits},checks);
      },
      apply(ctx,{payload}){applyHits(payload.hits);}
    }));
  }
  function contest(host,token,ordinal){
    if(opt.proxy==='observe')return null;
    const order=opt.proxy==='book'?['wizard','warlock']:['warlock','wizard'];
    for(const hero of order){
      const actor=body(hero),s=session();
      if(!(canAct(hero)&&actor.react&&s.canReactNow(hero)&&visible(hero,host)&&dist(hero,host)<=60))continue;
      if(!w.known(hero).some(e=>e.subject==='dread-warrior'&&e.predicate==='relay-danger'&&e.value))continue;
      const before=actor.slots.slice(),own=!!actor.slotTurn;
      responding={hero,token,host,ordinal};
      try{
        atTrigger(actor,{spell:'Counterspell'},()=>{
          const d=s.view(hero).attempts.filter(z=>z.adapterId==='cast-counterspell').sort((a,b)=>a.rank-b.rank)[0];
          if(!d)return;
          const [offer]=s.quotes(hero,d);
          if(!offer)return;
          s.declareOpportunity({id:token,at:clock(),until:clock()+1,actorId:hero,sourceRef:proxyRef});
          s.start(offer);s.advanceTo(clock());
          if(!responding.result||actor.react||!!actor.slotTurn!==own)throw Error('wrong handoff');
        });
        if(responding.result){
          const record={...responding.result,before,after:actor.slots.slice(),resistance,
            marker:s.lastOwnTurn(hero)?.id??'prior',observed:{casting:true,conduit:host,visible:true}};
          note('proxy-answer',record);
          return record;
        }
      }finally{responding=null;}
    }
    return null;
  }
  const serials=new Map();
  function castThrough(host){
    if(!proxyAction||host!==proxyAction.host||lastProxy.get(host)===clock())throw Error('missing commitment');
    const {name,rank,target,point}=proxyAction;
    const token='proxy-'+(++seq),ordinal=(serials.get(host)??0)+1;
    serials.set(host,ordinal);lastProxy.set(host,clock());lastCast=clock();
    const old=reserve.slice(),level=w.book();
    const cluster=intruders.filter(g=>able(g)&&visible(host,g)&&meter(g,at(target))<=20);
    const near=[...hostile.keys()].filter(g=>able(g)&&area(g)===area(host)&&(host===g||visible(host,g))&&meter(g,at(target))<=20);
    note('proxy-declare',{host,token,ordinal,name,rank,target,point,level,old,cluster,near,from:coords(host),to:coords(target),feet:dist(host,target)});
    const reply=contest(host,token,ordinal);
    const hits=[],checks=[];
    let total=null;
    if(!reply?.interrupted){
      if(rank&&--reserve[rank-1]<0)throw Error('spent Var slot');
      const dice=lane('west-damage',host,ordinal,name);
      if(name==='Fireball'){
        total=dice.sum(5+rank,6);
        const targets=[...intruders,...hostile.keys()].filter(g=>!body(g).dead&&area(g)===area(host)&&meter(g,point)<=20);
        for(const g of targets){
          const actor=body(g),evade=g==='rogue'&&able(g)&&!paralyzed.has(g);
          const auto=!actor.hp||paralyzed.has(g);
          const die=lane('west-save',host,ordinal,g);
          const adv=dodging(g),dis=area(g)==='32';
          const faces=auto?[]:[die.die(20),...(adv!==dis?[die.die(20)]:[])];
          const modifier=member(g)?actor.p.save[1]-2*actor.exhaust:ability(hostile.get(g).raw.dex);
          const passed=!auto&&(adv&&!dis?Math.max(...faces):Math.min(...faces))+modifier>=17;
          const amount=evade&&passed?0:passed||evade?Math.floor(total/2):total;
          checks.push({sourceRef:ref('Saving Throw'),g,faces,modifier,auto,adv,dis,evade,passed,amount,position:coords(g)});
          if(amount)hits.push(hit(g,amount,'fire',name,{by:host,spellOrigin:'proxy',token}));
        }
      }else{
        const rays=name==='Scorching Ray'?3:1;
        const remaining=new Map();
        let aim=target;
        for(let i=1;i<=rays;i++){
          const live=intruders.filter(g=>able(g)&&visible(host,g)&&dist(g,host)<=120&&(remaining.get(g)??1)>0);
          if(!live.length)break;
          if(!live.includes(aim))aim=choose(host,live,i);
          const d=dist(host,aim),close=live.some(g=>dist(g,host)<=5);
          const r=lane('west-spell-hit',host,ordinal,i);
          const faces=[r.die(20),...(close?[r.die(20)]:[])],face=Math.min(...faces);
          const critical=face===20;
          const ac=body(aim).p.ac;
          const q={actor:host,target:aim,distance:d,faces,mod:9,ac,critical,edge:close?-1:0,
            hit:critical||face!==1&&face+9>=ac};
          shieldOnHit(q,i);
          const amount=q.hit?dice.sum((rays===1?3:2)*(critical?2:1),rays===1?10:6):0;
          const before=remaining.get(aim)??(body(aim).hp+(body(aim).temp??0));
          remaining.set(aim,Math.max(0,before-amount));
          checks.push({sourceRef:ref('Attack'),...q,beam:i,before,amount,from:coords(host),to:coords(aim)});
          if(q.hit)hits.push({id:aim,amount,type:'fire',by:host,critical,spellOrigin:'proxy',token,beam:i,
             sourceRef:rays===1?ref(name):'5etools-src/data/spells/spells-xphb.json#/spell/295'});
        }
      }
    }
    proxyAction.outcome={hits,checks};
    const s=session();
    s.schedule({at:clock(),adapterId:'settle-proxy',sourceRef:REF,id:host});s.advanceTo(clock());
    note('proxy-result',{host,token,total,checks,slots:reserve.slice(),interrupted:!!reply?.interrupted,level:w.book()});
    proxyAction=null;
  }
