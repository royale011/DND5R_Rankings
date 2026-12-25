  // These squares refine the same courtyard zone. No crossing a doorway, pickup,
  // handoff or off-site travel while the formation is dispersed.
  let formation=null, mist=null, cloudStarted=false, exposure=null;
  const cloudRef='XPHB:5etools-src/data/spells/spells-xphb.json#/spell/54';
  const depth=g=>formation?.places.get(g);
  const occupiedSquare=g=>formation&&area(g)==='32'?depth(g):undefined;
  function inside(xyz,centre=mist?.centre){
    return !!centre&&inFire({kind:'fire',centre},{xy:xyz.slice(0,2),width:5});
  }
  function fogBlocks(a,b){
    if(!mist||area(a)!=='32'||area(b)!=='32')return false;
    // Opaque along the entire segment, even when both ends are outside.
    const [x,y]=coords(a), [u,v]=coords(b), [cx,cy]=mist.centre;
    const dx=u-x,dy=v-y;
    const t=Math.max(0,Math.min(1,((cx-x)*dx+(cy-y)*dy)/(dx*dx+dy*dy||1)));
    return (x+dx*t-cx)**2+(y+dy*t-cy)**2+6.25<=400;
  }
  function fieldView(id){
    if(!formation||!pcIds.includes(id)||area(id)!=='32')return null;
    return {engulfed:able(id)&&inside(coords(id)),away:formation.walked.get(id)>0,
      response:opt.answer,active:!!mist};
  }
  function wouldCloud(id,plan){
    return !cloudStarted&&area(id)==='32'&&incoming.includes(id)&&reserve[4]>0&&
      plan.options.some(o=>o.where==='area32'&&o.cluster.length>=2);
  }
  // Only a point seen immediately before the fog, in the same opening volley.
  // Later turns never consult a hidden current position to refresh this memory.
  function canRepeat(id){
    return !!mist&&mist.at===clock()&&mist.locked&&mist.saw.includes(id)&&
      opt.answer!=='wait'&&reserve[2]>0&&incoming.includes(id);
  }
  function traceSight(host,token,name,point){
    if(!incoming.includes(host))return;
    const eyes=[...activeLinks].filter(k=>able(k)&&!heldOff(k)&&incoming.includes(k));
    const visibleTo=Object.fromEntries(eyes.map(g=>[g,pcIds.filter(h=>visible(g,h))]));
    const observers=pcIds.filter(g=>able(g)&&visible(g,host)&&dist(g,host)<=60);
    const available=['warlock','wizard'].filter(g=>canAct(g)&&body(g).react&&session().canReactNow(g)&&
      body(g).prepared.has('Counterspell')&&held.get(g).size<2&&dist(g,host)<=60&&
      body(g).slots.some((n,i)=>n>0&&i>=2));
    note('fog-sight',{host,token,name,point,eyes,visibleTo,observers,available,
      memory:!!canRepeat(host),centre:mist?.centre??null,positions:squares()});
  }
  const squares=()=>Object.fromEntries([...pcIds,...incoming].map(g=>[g,
    formation?coords(g):firePosition(g,'area32')]));
  function createCloud(host,token,ordinal,point){
    if(cloudStarted||mist||!incoming.includes(host))throw Error('second cloud');
    const saved=aimFor(host).options.find(o=>o.where===edgePoint&&o.cluster.length>=2&&!o.allies.length);
    const saw=[...activeLinks].filter(g=>able(g)&&!heldOff(g)&&incoming.includes(g)&&
      saved&&saved.cluster.every(k=>visible(g,k)));
    const seats=squares();
    formation={places:new Map(pcIds.map(i=>[i,seats[i]])),walked:new Map(),stride:new Map(),token};
    cloudStarted=true;
    mist={host,token,ordinal,at:clock(),centre:vertices[point],locked:saved?.where??null,saw,shift:0,hits:new Set()};
    note('fog-open',{host,token,point,centre:mist.centre,positions:seats,locked:mist.locked,saw,
      prepared:pcIds.map(g=>[g,body(g).prepared.has('Dispel Magic'),body(g).slots.slice(),body(g).p.save[2],body(g).p.speed])});
    return poison('cast',host,pcIds);
  }
  function poison(why,actor,candidates){
    const {host,token,centre}=mist;
    const mark=clock()+'|'+actor,targets=candidates.filter(g=>!body(g).dead&&inside(coords(g))&&!mist.hits.has(mark+'|'+g));
    const total=targets.length?lane('west-fog-damage',why,clock(),actor).sum(5,8):null;
    const checks=[],hits=[];
    for(const g of targets){
      mist.hits.add(mark+'|'+g);
      const b=body(g),modifier=b.p.save[2]-2*b.exhaust;
      const face=lane('west-fog-save',why,clock(),actor,g).die(20);
      const first=face+modifier;
      const gamble=opt.feature==='fiend'&&!spentGift&&g==='warlock'&&able(g)&&first<=15;
      const extra=gamble?lane('west-fog-luck',why,clock(),actor).die(10):0;
      if(gamble){
        spentGift=true;note('option-luck',{actor:g,token,host,first,extra,remaining:0,cause:why});
      }
      const passed=first+extra>=17,amount=passed?Math.floor(total/2):total;
      checks.push({sourceRef:ref('Saving Throw'),g,face,modifier,extra,passed,amount,hp:b.hp,position:coords(g)});
      hits.push({id:g,amount,type:'poison',by:host,sourceRef:cloudRef,spellOrigin:'proxy',token,why,actor});
    }
    note('fog-save',{host,token,why,actor,centre,positions:squares(),total,checks,
      immune:incoming.filter(g=>!body(g).dead&&inside(coords(g)))});
    return {total,hits,checks};
  }
  function bill(why,actor,candidates){
    if(exposure)throw Error('nested exposure');
    exposure=poison(why,actor,candidates);
    const s=session();
    s.schedule({at:clock(),adapterId:'cloud-tick',sourceRef:cloudRef,id:actor});s.advanceTo(clock());
    exposure=null;
  }
  function drift(){
    if(clock()!==mist.at+6*(mist.shift+1))throw Error('wrong drift phase');
    // Anchor to the original conduit slot, not every other warrior's turn.
    const before=mist.centre;
    const entrants=pcIds.filter(g=>!inside(coords(g)));
    mist.centre=[before[0]+10,before[1]];mist.shift++;
    note('fog-shift',{before,centre:mist.centre,host:mist.host,standing:able(mist.host),positions:squares()});
    if(entrants.some(g=>inside(coords(g))))bill('sweep',mist.host,entrants);
    if(mist.centre[0]>25){
      note('fog-clear',{reason:'east of fight',host:mist.host,centre:mist.centre});
      mist=null;
    }
  }
  function endExposure(id){
    if(mist&&!body(id).dead&&inside(coords(id)))bill('end',id,[id]);
    if(formation)note('fog-end',{id,position:coords(id),hp:body(id).hp,dead:!!body(id).dead,active:!!mist});
  }
  // A route chosen in advance, not an oracle for the nearest edge.
  const tracks={
    wizard:[[0,-10],[0,-15],[0,-20],[0,-25]],
    warlock:[[-5,-5],[-10,0],[-15,0],[-20,0],[-25,0]],
    rogue:[[-5,5],[-10,5],[-15,5],[-20,5],[-25,5]],
    cleric:[[5,5],[5,10],[5,15],[5,20],[5,25]]
  };
  const pointAt=(id,n)=>n?[...tracks[id][n-1],0]:lineSeats[id];
  const eqCell=(a,b)=>a[0]===b[0]&&a[1]===b[1];
  function stepList(id){
    if(!formation||!pcIds.includes(id)||!current(id)||!able(id)||!w.pace(id)||prone.has(id))return [];
    const index=formation.walked.get(id)??0;
    if(formation.medic)return [];
    const dir=mist&&inside(coords(id))?1:!mist&&!incoming.some(able)&&index>0?-1:0;
    if(!dir||index+dir>tracks[id].length)return [];
    const to=pointAt(id,index+dir),from=coords(id);
    if([...incoming,...pcIds].some(g=>g!==id&&able(g)&&eqCell(to,coords(g))))return [];
    const prev=formation.stride.get(id),carry=prev?.turn===current(id).id?prev.next:0;
    const {feet,carry:next}=rule.cost(from,to,carry);
    // Only exit through squares still obscured at the point of departure.
    if(incoming.some(h=>able(h)&&visible(h,id)&&dist(h,id)<=5&&rule.distance(coords(h),to)>5))return [];
    return feet<=w.pace(id)?[{channel:'movement',index:index+dir,dir,feet,carry,next}]:[];
  }
  function pursuit(id){
    if(!formation||id!=='west-0'||!able(id)||!empty(id)||!closeLanes.includes(at(id))||guardAttack(id).length)return [];
    const visiblePC=pcIds.filter(g=>able(g)&&visible(id,g));
    const target=visiblePC.sort((g,h)=>dist(id,g)-dist(id,h))[0];
    return target?[{target}]:[];
  }
  function pursue(id,target){
    const path=[coords(id)],end=coords(target);
    let left=body(id).speed,carry=0;
    while(rule.distance(path.at(-1),end)>5){
      const here=path.at(-1);
      const to=here.map((x,j)=>x+5*Math.sign(end[j]-x));
      if(inside(to)||pcIds.some(g=>eqCell(coords(g),to)))break;
      const pay=rule.cost(here,to,carry);
      if(pay.feet>left)break;
      left-=pay.feet;carry=pay.carry;path.push(to);
    }
    return {id,target,path,feet:body(id).speed-left,speed:body(id).speed};
  }
  // The active battle has ended. A visible fallen ally is not necessarily in reach.
  function approachPatient(id){
    if(!formation||mist||incoming.some(able)||!pcIds.includes(id)||!current(id)||!ready(id)||
        !w.pace(id)||prone.has(id)||!formation.medic)return [];
    const start=coords(id), offers=[];
    const occupied=[...pcIds].filter(g=>g!==id).map(coords);
    for(const target of pcIds){
      if(id===target||!visible(id,target)||!prone.has(target)||able(target)||dist(id,target)<=5)continue;
      const work=[{path:[start],feet:0,carry:0}];
      const tried=new Set();
      while(work.length){
        work.sort((a,b)=>a.feet-b.feet);
        const front=work.shift(),pos=front.path.at(-1);
        const stamp=[...pos,front.carry].join(',');
        if(tried.has(stamp))continue;
        tried.add(stamp);
        if(rule.distance(pos,coords(target))<=5){
          offers.push({target,channel:'movement',path:front.path,feet:front.feet});break;
        }
        for(const dx of [-5,0,5])for(const dy of [-5,0,5]){
          const next=[pos[0]+dx,pos[1]+dy,0];
          if(!dx&&!dy||next[0]<-20||next[0]>5||Math.abs(next[1])>25||occupied.some(x=>eqCell(x,next)))continue;
          const cost=rule.cost(pos,next,front.carry);
          if(front.feet+cost.feet<=w.pace(id))work.push({path:[...front.path,next],feet:front.feet+cost.feet,carry:cost.carry});
        }
      }
    }
    return offers;
  }
  function installCloud(ordinary,adapters,mutation,yes,npcAction){
    adapters.push(mutation('cloud-tick',cloudRef,{
      world(){
        if(!exposure||!mist)throw Error('invalid cloud');
        return yes(stageHits(exposure.hits),{hits:exposure.hits},exposure.checks);
      },apply(ctx,{payload}){applyHits(payload.hits);}
    }));
    ordinary('court-step',cloudRef,o=>stepList(o.actorId),ctx=>{
      const id=ctx.actorId,a=ctx.attempt,from=coords(id),to=pointAt(id,a.index);
      return yes([],{id,from,to,index:a.index,dir:a.dir,turn:current(id).id,feet:a.feet,
        left:w.pace(id)-a.feet,carry:a.carry,next:a.next,centre:mist?.centre??null});
    },(ctx,{payload:d})=>{
      w.payStep(d.id,d.feet);
      formation.places.set(d.id,d.to);formation.walked.set(d.id,d.index);formation.stride.set(d.id,d);
      note('fog-step',{...d,clear:!inside(d.to)});
    },{kind:'movement'});
    ordinary('court-aid',cloudRef,o=>approachPatient(o.actorId),ctx=>{
      const {feet,path,target}=ctx.attempt;
      return yes([],{id:ctx.actorId,path,target,feet,patient:coords(target),standing:pcIds.filter(able)});
    },(ctx,{payload:d})=>{
      w.payStep(d.id,d.feet);
      formation.places.set(d.id,d.path.at(-1));note('fog-aid',d);
    },{kind:'movement'});
    npcAction('court-follow',REF,pursuit,ctx=>yes([],pursue(ctx.actorId,ctx.attempt.target)),
      (ctx,{payload:d})=>{
        formation.places.set(d.id,d.path.at(-1));note('fog-pursue',d);
      },'movement');
    adapters.push(mutation('cast-clear-cloud',ref('Dispel Magic'),{
      propose(o){
        const id=o.actorId,spell='Dispel Magic',route='slot';
        if(!mist||!pcIds.includes(id)||!ready(id)||area(id)!=='32'||!inside(coords(id))||
            held.get(id).size>=2||!body(id).prepared.has(spell))return [];
        const m=member(id);
        return m.sourceInventory.filter(g=>g.resource===spell&&g.grantId).flatMap(({grantId})=>
          m.io.enumerate({actorId:id,claim:{spell,grantId,route}},m.io.snapshot())
           .filter(t=>t.cost.duration===6&&t.cost.channel==='main'&&t.cost.route===route&&t.cost.rank===5)
           .map(t=>({spell,grantId,route,rank:5,target:'poison-fog'})));
      },
      precheck(o,d){
        if(!this.propose(o).some(x=>Object.entries(x).every(([k,v])=>v===d[k])))throw Error('no dispel');
        const {spell,grantId,route,rank}=d;
        return {channel:'main',duration:0,occupancy:0,payment:{timing:'start',claim:{spell,grantId,route,rank}}};
      },
      resolve(ctx){
        if(!ctx.paid||ctx.attempt.rank!==5||!mist)throw Error('no dispel payment');
        return yes([],{by:ctx.actorId,reason:'dispel',host:mist.host,centre:mist.centre});
      },
      apply(ctx,{payload}){note('fog-clear',payload);mist=null;}
    }));
  }
  function consolidate(){
    if(!formation||mist||incoming.some(able))return false;
    const extended=pcIds.filter(g=>formation.walked.get(g)>0);
    note('fog-regroup',{positions:squares(),extended});
    if(extended.length){formation.medic=true;return false;}
    formation=null;return true;
  }
