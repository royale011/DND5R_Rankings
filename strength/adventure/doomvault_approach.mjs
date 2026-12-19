// Rooms 33–31 on the same Doomvault Session, positions and payment ledger.
const REF='project:2E-rooms33-31-approach-v1';
const A='Dread Legion Outpost', B='Hall of Necromancy';
const ability=score=>Math.floor((score-10)/2);
const spellId=name=>'cast-'+name.toLowerCase().replaceAll(' ','-');
const spells=['Fireball','Magic Missile','Sacred Flame','Eldritch Blast'];
const dicePart=(n,faces,mod=0,type='piercing')=>({n,faces,mod,type});
// Attack bonus, damage, normal/long range, optional attack count. The Troll's
// first attack is its bite (below). Casters here select their printed Fire Bolt.
const attacks={
  'Thayan Warrior':{melee:[5,dicePart(1,8,3,'slashing'),5,5,2],ranged:[5,dicePart(1,6,3),30,120]},
  Gnoll:{melee:[4,dicePart(1,6,2),5,5],ranged:[3,dicePart(1,8,1),150,600]},
  Orc:{melee:[5,dicePart(1,12,3,'slashing'),5,5],ranged:[5,dicePart(1,6,3),30,120]},
  Troll:{melee:[7,dicePart(2,6,4,'slashing'),5,5,3]},
  'Thayan Apprentice':{ranged:[4,dicePart(1,10,0,'fire'),120,120]},
  Evoker:{ranged:[7,dicePart(1,10,0,'fire'),120,120]},
};

export function bindApproach(w){
  const {rules,loc,edges,keyIds,held,initialItems,pcIds,scouts,clock,horizon,dice,prone,place,at,area,body,member,able,note,
    move,stageHits,applyHits,projectAlert,expose,gateState,session,current,channel,canAct,schedule,turnRef,stop}=w;
  const ref=k=>rules[k].ref;
  const hostile=new Map(),dodge=new Map(),paralyzed=new Map(),shardSince=new Map(),fireHit=new Set(),fireEntry=new Set();
  const armedCells=new Map(),crossings=[],urns=[],pulses=new Set(),passages=new Map();
  const intruders=[...pcIds,...scouts];
  let stormAt=null,combatAt=null,merged=false,labAt=null,offer=null,pact=null,flight=false,receipt=null;
  // Authored firing lanes and cast points, not the book's grid or a rule about
  // stacking creatures in one square. Coordinates are local to each room.
  for(const [room,zone,points] of [
    ['33',A,[['post33',45,0],['near33',10,0]]],
    ['34',A,[['shard-middle',15,0]]],
    ['35',A,[['post35',45,0],['near35',15,0],['fire-line35',35,0],['bonfire35',5,15]]],
    ['32',B,[['post32',40,0],['near32',5,0],['cell32b',55,10],['cell32c',55,-10]]],
    ['31',B,[['lab-tables',10,0],['lab-urns',15,5],['lab-egress',30,0]]],
  ])for(const [id,x,y] of points)loc(id,room,zone,[x,y,0]);
  for(const [id,xyz] of Object.entries({'g33-rim':[-10,0,0],'g33-back':[-15,0,0],'white35-rim':[-10,0,0],
    'stone35':[0,10,0],'white32-rim':[-10,0,0],'g31-rim':[10,-10,0],'g31-back':[10,-15,0]}))place(id).xyz=xyz;
  function link(a,b,feet){for(const [from,to] of [[a,b],[b,a]])edges.push({id:from+'>'+to,from,to,feet,sourceRef:REF});}
  for(let i=edges.length-1;i>=0;i--){const {from,to}=edges[i];if([from,to].includes('area34')&&[from,to].includes('area35'))edges.splice(i,1);}
  link('area34','shard-middle',15);link('shard-middle','area35',20);
  link('area33','near33',10);link('near33','post33',35);
  link('area35','near35',15);link('near35','post35',30);link('area35','bonfire35',20);
  link('area32','near32',5);link('near32','post32',35);
  link('post32','cell32b',20);link('post32','cell32c',20);
  link('area31','lab-tables',10);link('area31','lab-urns',20);link('area31','lab-egress',30);link('lab-egress','area32',15);
  const keys=[];
  function roster(add){
    const rows=[];
    function spawn(id,profile,start){
      const raw=rules[profile].row, hp=profile==='Wight'?Math.floor(raw.hp.average/2):raw.hp.average;
      rows.push(add(id,profile,start,{hp,maxHp:hp,speed:raw.speed.walk}));
      hostile.set(id,{profile,raw,home:start,ready:!start.startsWith('cell32'),order:hostile.size});
    }
    for(const room of [33,35]){
      const id='thayan'+room;
      spawn(id,'Thayan Warrior','post'+room);
      for(const profile of ['Gnoll','Orc'])for(let i=1;i<=5;i++)spawn(profile.toLowerCase()+room+'-'+i,profile,'post'+room);
      addKey('key-'+room,id,room===33?[A]:[A,B,'Hall of Obedience','Temples of Despair'],'area'+room);
    }
    spawn('troll35','Troll','post35');addKey('key-troll','troll35',[A],'area35');
    for(let i=1;i<=3;i++)spawn('apprentice'+i,'Thayan Apprentice','post32');
    spawn('evoker','Evoker','cell32b');addKey('key-court','evoker',[B],'area32');
    spawn('apprentice-cell','Thayan Apprentice','cell32c');
    spawn('urn-wight','Wight','lab-tables');spawn('wight','Wight','lab-tables');spawn('deathlock','Deathlock Wight','lab-tables');
    for(const k of keys)held.get(initialItems.find(i=>i.id===k.id).holder).add(k.id);
    return rows;
  }
  function addKey(id,holder,zones,source){keys.push({id,zones,sourceRef:ref(source)});keyIds.push(id);initialItems.push({id,kind:'item',holder});}
  const same=(a,b)=>area(a)===area(b);
  const pointDist=(a,b)=>Math.hypot(...a.map((x,i)=>x-b[i]));
  const coords=id=>place(at(id)).xyz;
  const dist=(a,b)=>same(a,b)?Math.max(a===b?0:5,pointDist(coords(a),coords(b))):Infinity;
  function visible(a,b){
    if(!same(a,b)||!place(at(b)))return false;
    if(at(b).startsWith('cell32')&&at(a)!==at(b))return false;
    return area(a)!=='34'||!!hostile.get(a)?.raw.senses?.some(s=>s.startsWith('darkvision'))||dist(a,b)<=5;
  }
  const targetable=(a,b)=>visible(a,b)&&!body(b).dead;
  const guardsIn=room=>[...hostile].filter(([id,r])=>r.ready&&!body(id).dead&&area(id)===room&&room!=='31').map(([id])=>id);
  const watching=id=>guardsIn(area(id)).find(g=>able(g)&&visible(g,id));
  const combatRoom=id=>watching(id)||area(id)==='31'&&able('urn-wight')&&!pact&&!flight;
  const ready=(id,ch='main')=>canAct(id)&&channel(id,ch);
  function enqueue(time){if(time>=horizon||pulses.has(time))return;pulses.add(time);schedule(time,{event:'approach-pulse'});}
  function alarm(source,id,by){
    if(thisApproach.exposed)return;
    expose();note('first-exposure',{actor:id,by,sourceRef:ref(source),level:projectAlert()});
  }
  function arrived(id){
    if(!intruders.includes(id))return;
    if(area(id)==='34'&&!shardSince.has(id))shardSince.set(id,clock());
    if(area(id)!=='34')shardSince.delete(id);
    if(!shardSince.size)stormAt=null;
    const guard=watching(id);
    if(guard)alarm('area'+area(id),id,guard);
    if(area(id)==='32'&&guard&&!armedCells.size){
      for(const cell of ['evoker','apprentice-cell'])armedCells.set(cell,clock()+6*(dice.die(4)+1));
    }
    if(area(id)==='31'&&at('phaia')==='area31'&&labAt===null){
      labAt=clock();note('phaia-assesses',{actor:id,sourceRef:ref('area31')});
    }
    if(at(id)==='bonfire35')fireEntry.add(id);
  }
  function walkCost(edge){return stormAt!==null&&[edge.from,edge.to].some(id=>place(id).area==='34')?2*edge.feet:edge.feet;}
  function save(id,stat,dc){
    const i=['str','dex','con','int','wis','cha'].indexOf(stat),a=body(id),r=hostile.get(id);
    const raw=r?.raw??(id==='phaia'?rules.Necromancer:rules.Commoner).row;
    const mod=member(id)?a.p.save[i]-2*a.exhaust:Number(raw.save?.[stat]??ability(raw[stat]))-(r?.profile==='Wight'?2:0);
    const auto=(a.hp===0||paralyzed.has(id))&&i<2;
    const adv=stat==='dex'&&dodging(id),dis=i<2&&area(id)==='32';
    const faces=auto?[]:[dice.die(20),...(adv!==dis?[dice.die(20)]:[])];
    const face=auto?null:adv&&!dis?Math.max(...faces):Math.min(...faces);
    return {sourceRef:ref('Saving Throw'),id,stat,dc,faces,modifier:mod,passed:!auto&&face+mod>=dc};
  }
  function dodging(id){return able(id)&&!!dodge.get(id)&&dodge.get(id)===session().lastOwnTurn(id)?.id;}
  function rollAttack(actor,target,mod,distance,disadvantage=false,advantage=false){
    const near=distance<=5;
    const adv=advantage||paralyzed.has(target)||prone.has(target)&&near;
    const dis=disadvantage||prone.has(actor)||prone.has(target)&&!near||dodging(target)&&visible(target,actor);
    const faces=[dice.die(20),...(adv!==dis?[dice.die(20)]:[])],face=adv&&!dis?Math.max(...faces):Math.min(...faces);
    const printed=hostile.get(target)?.raw.ac[0]??(target==='phaia'?rules.Necromancer.row.ac[0]:10);
    const ac=member(target)?body(target).p.ac:printed.ac??printed;
    const hit=face===20||face!==1&&face+mod>=ac;
    return {sourceRef:ref('Attack'),actor,target,distance,faces,mod,ac,hit,critical:hit&&(face===20||paralyzed.has(target)&&near)};
  }
  const damageRoll=(spec,crit)=>dice.sum(spec.n*(crit?2:1),spec.faces)+spec.mod;
  const hit=(id,amount,type,source,extra={})=>({id,amount,type,sourceRef:ref(source),...extra});
  function afterHit(h){
    if(h.id==='troll35'&&h.amount&&(h.type==='fire'||h.type==='acid'))fireHit.add(h.id);
    if(h.id==='phaia'&&h.amount&&pact&&intruders.includes(h.by)){
      note('phaia-bargain-broken',{by:h.by,sourceRef:ref('area31')});pact=null;
    }
    if(h.urnDust&&body(h.id).hp===0){body(h.id).dead=true;note('urn-dust',{target:h.id,sourceRef:ref('area31')});}
  }
  const canRest=id=>at(id)==='gatehouse'||!guardsIn('33').length&&!([...hostile].some(([g,r])=>r.home==='post35'&&g!=='troll35'&&able(g))&&projectAlert()>=1);
  const cooperating=()=>!!pact&&able('phaia');
  const leverage=actor=>able(actor)&&able('phaia')&&same(actor,'phaia')&&!flight&&body('phaia').hp*2<=body('phaia').maxHp&&labAt!==null;
  const interviewOffer=(actor,target)=>same(actor,target)&&able(target)&&(target!=='phaia'||!flight);
  function startTalk(actor,target){if(target==='phaia'&&leverage(actor))offer={actor,at:clock()};}
  function replyAllowed(actor,target){
    if(target==='phaia')return cooperating()&&same(actor,target)||leverage(actor)&&offer?.actor===actor&&clock()-offer.at===6;
    return target==='kelson'&&able('kelson')&&(cooperating()||flight||body('phaia').dead)&&session().audit().some(e=>
      e.type==='completion'&&e.adapterId==='cast-healing-word'&&e.information?.some(i=>i.target==='kelson'));
  }
  function agree(actor){if(!pact){pact={actor,at:clock()};note('phaia-bargain',{...pact,terms:'stop the ritual; leave alive in exchange for lore and key access',sourceRef:ref('area31')});}offer=null;}
  function view(id){return {
    hazard:area(id)==='34'?(stormAt===null?'dark shard path':'shards in flight'):null,
    wounds:intruders.filter(g=>visible(id,g)&&able(g)&&body(g).hp*2<body(g).p.hp),
    enemies:visibleTargets(id).filter(g=>area(g)!=='31'||g==='phaia'||g==='urn-wight'&&!pact).map(g=>({id:g,at:at(g),distance:dist(id,g),
      bloodied:body(g).hp*2<=body(g).p.hp,down:body(g).hp===0})),
    paralyzed:paralyzed.has(id),phaiaOffer:area(id)==='31'&&leverage(id)};}

  function install({adapters,ordinary,mutation,yes}){
    function npcAction(id,source,offers,resolve,apply,ch='main'){
      adapters.push(mutation(id,source,{propose:o=>current(o.actorId)?offers(o.actorId):[],precheck(o,d){
          if(!this.propose(o).some(x=>Object.entries(x).every(([k,v])=>d[k]===v)))throw Error('stale room action '+id);
          return {channel:ch,duration:0,occupancy:0,payment:null};
        },resolve,apply}));
    }
    ordinary('2e-dodge',ref('Dodge'),o=>intruders.includes(o.actorId)&&ready(o.actorId)?[{}]:[],()=>yes(),ctx=>dodge.set(ctx.actorId,current(ctx.actorId).id));
    ordinary('2e-unarmed',ref('Unarmed Strike'),o=>pcIds.includes(o.actorId)&&ready(o.actorId)?visibleTargets(o.actorId).filter(g=>dist(o.actorId,g)<=5).map(target=>({target})):[],ctx=>{
      const id=ctx.actorId,target=ctx.attempt.target,a=body(id),q=rollAttack(id,target,a.p.stat[0]+a.p.pb-2*a.exhaust,5);
      const hits=q.hit?[hit(target,Math.max(0,1+a.p.stat[0]),'bludgeoning','Unarmed Strike',{by:id,critical:q.critical})]:[];
      return yes(stageHits(hits),{hits},[q]);
    },(_ctx,{payload})=>applyHits(payload.hits));
    ordinary('2e-touch-urn',ref('area31'),o=>intruders.includes(o.actorId)&&at(o.actorId)==='lab-urns'&&ready(o.actorId)?['con','wis'].map(stat=>({stat})):[],ctx=>{
      const u=urnSave(ctx.actorId,ctx.attempt.stat);return yes(stageHits(u.hits),u,[u.check]);
    },(ctx,{payload})=>settleUrn(ctx.actorId,payload));
    for(const name of spells)installSpell(name,adapters,mutation,yes);
    npcAction('2e-guard-attack',REF,id=>guardAttack(id),ctx=>{
      const id=ctx.actorId,{target}=ctx.attempt,r=hostile.get(id),distance=dist(id,target);
      const [mod,part,short,,count=1]=weapon(id,target);
      const pack=r.profile==='Thayan Warrior'&&[...hostile.keys()].some(g=>g!==id&&able(g)&&dist(g,target)<=5);
      const checks=[];let amount=0,critical=false;
      for(let i=0;i<count;i++){
        const q=rollAttack(id,target,mod,distance,distance>short,pack);checks.push(q);
        if(q.hit){critical||=q.critical;amount+=damageRoll(id==='troll35'&&i===0?dicePart(1,6,4):part,q.critical);}
      }
      // The physical hit precedes the urn's secondary damage. Only the latter
      // can turn the victim into dust. Shown as one staged custody change.
      const u=id==='urn-wight'&&amount?urnSave(target):null;
      const dust=u?.hits.length&&body(target).hp>Math.max(0,amount-(body(target).temp??0));
      const hits=u?.hits.length?[hit(target,amount+u.hits[0].amount,'bludgeoning + necrotic','area31',{by:id,critical,urnDust:!!dust})]:
        amount?[hit(target,amount,part.type,id==='urn-wight'?'area31':r.profile,{by:id,critical})]:[];
      return yes(stageHits(hits),{hits,u,target},[...checks,...(u?[u.check]:[])]);
    },(ctx,{payload:{hits,u,target}})=>{
      applyHits(hits);if(u)settleUrn(target,u,false);
      note('guard-action',{actor:ctx.actorId,target,hits,sourceRef:ref(ctx.actorId==='urn-wight'?'area31':hostile.get(ctx.actorId).profile)});
    });
    npcAction('2e-guard-move',REF,id=>{const to=npcDestination(id);return to?[{to}]:[];},ctx=>
      yes([move([ctx.actorId],at(ctx.actorId),ctx.attempt.to)],{from:at(ctx.actorId),to:ctx.attempt.to}), (ctx,{payload})=>{
      note('guard-move',{actor:ctx.actorId,...payload,sourceRef:REF});
      if(armedCells.has(ctx.actorId))hostile.get(ctx.actorId).ready=true;
    },'movement');
    // 45 feet on the Dash: 30 to the passage, then 15 into the Court.
    npcAction('2e-phaia-flee',ref('area31'),id=>id==='phaia'&&canFlee()?[{to:'area32'}]:[],ctx=>
      yes([move(['phaia'],'area31','lab-egress'),moveVia('phaia','lab-egress','area32')]),()=>{
      flight=true;note('phaia-flees',{to:'area32',sourceRef:ref('area31')});
    });
    adapters.push(mutation('2e-room-effect',REF,{
      world(ctx){
        const {effect,id}=ctx.attempt;
        if(effect==='shards'){
          const ids=[...shardSince.keys()].filter(g=>area(g)==='34'&&!body(g).dead),raw=dice.sum(4,6);
          const saves=ids.map(g=>save(g,'dex',15));
          const hits=saves.map(q=>hit(q.id,q.passed?Math.floor(raw/2):raw,'piercing','area34'));
          return yes(stageHits(hits),{effect,hits,saves,raw},saves);
        }
        if(effect==='bonfire'){
          const hits=!body(id).dead?[hit(id,dice.die(6),'fire','area35')]:[];
          return yes(stageHits(hits),{effect,hits,id});
        }
        return yes([],{effect,id});
      },
      apply(_ctx,{payload:p}){
        if(p.hits)applyHits(p.hits);
        if(p.effect==='shards'){
          note('shard-storm',{saves:p.saves,damage:p.raw,sourceRef:ref('area34')});
          const heardBy=[...guardsIn('33'),...guardsIn('35')].filter(able);
          if(heardBy.length){alarm('area34',p.hits[0].id,heardBy[0]);note('shards-heard',{heardBy,sourceRef:ref('area34')});}
        }
        if(p.effect==='troll'){
          const a=body(p.id),before=a.hp;
          if(fireHit.delete(p.id)){if(a.hp===0)a.dead=true;}
          else{a.hp=Math.min(a.maxHp,a.hp+10);prone.delete(p.id);}
          a.rev++;note('troll-regeneration',{before,after:a.hp,dead:a.dead,sourceRef:ref('Troll')});
        }
        if(p.effect==='repeat-urn'){
          const row=paralyzed.get(p.id);if(!row)return;
          const expired=clock()>=row.until,check=expired||body(p.id).dead?null:save(p.id,row.stat,17);
          note('urn-repeat',{target:p.id,expired,check,sourceRef:ref('area31')});
          if(expired||body(p.id).dead||check.passed){setParalysis(p.id,false);note('urn-paralysis-ended',{target:p.id,sourceRef:ref('area31')});}
        }
      }
    }));
  }
  function setParalysis(id,on){const a=body(id);if(member(id))a.special.incapacitated=on;else{a.incapacitated=on;a.rev++;}if(!on)paralyzed.delete(id);}
  function urnSave(id,stat){
    stat??=(body(id).p.save?.[2]??0)>(body(id).p.save?.[4]??0)?'con':'wis';
    const check=save(id,stat,17);
    return {check,hits:check.passed?[]:[hit(id,dice.sum(3,6),'necrotic','area31',{urnDust:true})]};
  }
  function settleUrn(id,p,apply=true){
    if(apply)applyHits(p.hits);
    if(p.hits.length&&!body(id).dead&&body(id).hp>0){paralyzed.set(id,{stat:p.check.stat,until:clock()+60,next:clock()+6});setParalysis(id,true);enqueue(clock()+6);}
    urns.push({at:clock(),id,check:p.check,necrotic:p.hits[0]?.amount??0,dead:body(id).dead,sourceRef:ref('area31')});
  }
  function visibleTargets(id){return [...hostile.keys(),'phaia'].filter(g=>g!==id&&targetable(id,g)&&(g!=='phaia'||!pact));}
  function installSpell(name,adapters,mutation,yes){
    const raw=rules[name].row,range=raw.range.distance.amount;
    function targets(id){
      const ids=visibleTargets(id).filter(g=>dist(id,g)<=range);
      return name==='Fireball'?[...new Set([...ids.map(at),...(area(id)==='35'&&ids.some(g=>pointDist(coords(g),place('fire-line35').xyz)<=20)?['fire-line35']:[])])]:ids;
    }
    adapters.push(mutation(spellId(name),ref(name),{
      propose(o){
        const m=member(o.actorId);if(!m||!ready(m.id))return [];
        return m.sourceInventory.filter(g=>g.resource===name&&g.grantId).flatMap(g=>m.io.enumerate({actorId:m.id,
          claim:{spell:name,grantId:g.grantId}},m.io.snapshot()).filter(q=>q.cost.channel==='main'&&q.cost.duration===6&&
            ['slot','cantrip','intervention'].includes(q.cost.route)).flatMap(q=>targets(m.id).map(target=>({spell:name,grantId:g.grantId,
              rank:q.cost.rank,route:q.cost.route,target}))));
      },precheck(o,d){
        if(!this.propose(o).some(x=>Object.entries(x).every(([k,v])=>v===d[k])))throw Error('no current room spell');
        const {spell,grantId,rank,route}=d;
        return {channel:'main',duration:0,occupancy:0,payment:{timing:'start',claim:{spell,grantId,rank,route}}};
      },resolve(ctx){
        if(!ctx.paid)throw Error('unpaid room spell');
        const id=ctx.actorId,a=body(id),{target,rank}=ctx.attempt,hits=[],checks=[];
        if(name==='Fireball'){
          const point=place(target),amount=dice.sum(rank+5,6);
          for(const g of [...intruders,'phaia','kelson',...hostile.keys()].filter(g=>!body(g).dead&&area(g)===point.area&&
            visible(id,g)&&pointDist(coords(g),point.xyz)<=20)){
            const q=save(g,'dex',a.p.dc);checks.push(q);hits.push(hit(g,q.passed?Math.floor(amount/2):amount,'fire',name,{by:id}));
          }
        }else if(name==='Magic Missile'){
          const rolls=Array.from({length:rank+2},()=>1+dice.die(4));checks.push({sourceRef:ref(name),target,darts:rolls});
          hits.push(hit(target,rolls.reduce((a,b)=>a+b,0),'force',name,{by:id}));
        }else if(name==='Sacred Flame'){
          const q=save(target,'dex',a.p.dc);checks.push(q);if(!q.passed)hits.push(hit(target,dice.sum(2,8),'radiant',name,{by:id}));
        }else{
          let amount=0;const close=visibleTargets(id).some(g=>able(g)&&dist(id,g)<=5);
          for(let i=0;i<2;i++){
            const q=rollAttack(id,target,a.p.prime+a.p.pb-2*a.exhaust,dist(id,target),close);checks.push(q);
            if(q.hit)amount+=dice.sum(q.critical?2:1,10);
          }
          if(amount)hits.push(hit(target,amount,'force',name,{by:id}));
        }
        return yes(stageHits(hits),{hits},checks);
      },apply(_ctx,{payload}){applyHits(payload.hits);}
    }));
  }

  function weapon(id,target){
    if(id==='urn-wight')return [4,dicePart(1,6,0,'bludgeoning'),10,20];
    const a=attacks[hostile.get(id).profile];if(!a)return null;
    return dist(id,target)<=5&&a.melee?a.melee:a.ranged;
  }
  function guardAttack(id){
    const r=hostile.get(id);
    if(!r?.ready||!able(id)||id==='urn-wight'&&(pact||flight))return [];
    const targets=intruders.filter(g=>able(g)&&visible(id,g)&&dist(id,g)<=(weapon(id,g)?.[3]??0)).sort((a,b)=>dist(id,a)-dist(id,b));
    const closest=targets.filter(g=>dist(id,g)===dist(id,targets[0]));
    return closest.length?[{target:closest[(r.order+Math.floor(clock()/6))%closest.length]}]:[];
  }
  function npcDestination(id){
    const r=hostile.get(id);if(!r||!able(id))return null;
    if(armedCells.has(id)&&!r.ready&&clock()>=armedCells.get(id))return 'post32';
    if(!r.ready||id==='urn-wight'||area(id)==='31')return null;
    const from=at(id),toward33=r.home==='post35'&&id!=='troll35'&&projectAlert()>=2&&area(id)!=='33';
    // These humanoids wear local uniforms in this project branch. A uniform
    // protects against the shards, not the terrain if the storm is active.
    const patrol={post35:'near35',near35:'area35',area35:'shard-middle','shard-middle':'area34',area34:'area33'};
    if(toward33&&patrol[from])return patrol[from];
    const targets=intruders.filter(g=>able(g)&&visible(id,g));
    if(!targets.length||guardAttack(id).length||id!=='troll35')return null;
    return edges.filter(e=>e.from===from&&place(e.to).area===area(id)&&e.feet<=body(id).speed&&!e.to.includes('field'))
      .sort((a,b)=>pointDist(place(a.to).xyz,coords(targets[0]))-pointDist(place(b.to).xyz,coords(targets[0])))[0]?.to??null;
  }
  function canFlee(){return !flight&&!pact&&labAt!==null&&at('phaia')==='area31'&&able('phaia')&&clock()-labAt>=12&&
    !(offer&&clock()-offer.at<=6&&leverage(offer.actor));}
  function moveVia(id,from,to){
    const loads=[id,...initialItems.filter(i=>session().position(i.id).holder===id).map(i=>i.id)].map(id=>({id,units:1}));
    return {kind:'transfer',mode:'movement',edgeId:from+'>'+to,from,to,ids:[id],capacity:loads.length,loads};
  }
  function world(effect,id,source){const s=session();s.schedule({at:clock(),adapterId:'2e-room-effect',sourceRef:ref(source),effect,id});s.advanceTo(clock());}
  function act(id,ops){
    const s=session();if(!current(id)){
      if(s.nextOwnTurnAt(id)>clock())return;
      s.scheduleOwnTurn({at:clock(),actorId:id,sourceRef:turnRef()});s.advanceTo(clock());
    }
    for(const op of ops){const d=s.view(id).attempts.find(x=>x.adapterId===op);if(d){const [q]=s.quotes(id,d);if(q){s.start(q);s.advanceTo(clock());}}}
  }
  let due=false;
  function pulse(t){pulses.delete(t);due=true;}
  function reconcile(){
    if(stop()||clock()>=horizon)return;
    for(const id of fireEntry){world('bonfire',id,'area35');fireEntry.delete(id);}
    if(due){
      due=false;
      if([...shardSince.values()].some(t=>clock()>t+6)&&(stormAt===null||clock()>=stormAt+6)){
        stormAt=clock();world('shards',null,'area34');
      }
      for(const [id,row] of paralyzed)if(clock()>=row.next){world('repeat-urn',id,'area31');row.next=clock()+6;}
      if(combatAt!==null&&clock()>=combatAt){
        combatAt=null;
        if(!body('troll35').dead&&(intruders.some(id=>area(id)==='35')||fireHit.has('troll35')))world('troll','troll35','Troll');
        if(canFlee())act('phaia',['2e-phaia-flee']);
        for(const [id,r] of hostile){
          const prior=area(id);
          if(able(id)&&(guardAttack(id).length||npcDestination(id)))act(id,['2e-guard-move','2e-guard-attack']);
          if(prior!=='33'&&area(id)==='33'&&r.home==='post35'){
            merged=true;note('guard-merger',{actor:id,from:'35',to:'33',sourceRef:REF,alert:projectAlert()});
          }
        }
        for(const id of intruders)if(at(id)==='bonfire35')world('bonfire',id,'area35');
      }
    }
    if(combatAt===null&&(intruders.some(id=>able(id)&&combatRoom(id))||labAt!==null&&!pact&&!flight&&able('phaia')||
      [...hostile].some(([id,r])=>able(id)&&(r.home==='post35'&&id!=='troll35'&&projectAlert()>=2&&area(id)!=='33'||armedCells.has(id)&&!r.ready))||
      fireHit.has('troll35')||intruders.some(id=>at(id)==='bonfire35'&&!body(id).dead))){combatAt=clock()+6;enqueue(combatAt);}
    if(shardSince.size)enqueue(stormAt===null?Math.min(...shardSince.values())+7:stormAt+6);
    for(const row of paralyzed.values())enqueue(row.next);
    for(const [portal,leg] of passages)if(!gateState().portals().some(p=>p.id===portal&&p.active)||!routePackage(leg.custodian,leg.key))passages.delete(portal);
  }

  function routePackage(id,key){
    const gs=gateState();return able(id)&&scouts.includes(id)&&gs.owned(id).find(k=>(!key||key===k)&&w.keyReceived(id,k)&&
      [A,B].every(zone=>gs.attunements(k).includes(zone))&&w.known(id).some(f=>f.predicate==='glyph-zones'&&f.subject===k&&[A,B].every(zone=>f.value.includes(zone)))&&
      w.known(id).some(f=>f.predicate==='entry-permission'));
  }
  function crossed(id,route){
    if(!scouts.includes(id)||route.from!=='g33'||route.to!=='g31')return;
    const portal=gateState().portals().find(p=>p.id===route.portal&&p.active);
    const key=portal&&routePackage(portal.creator);
    const safe=!guardsIn('33').length&&(cooperating()||!able('urn-wight')||flight);
    const row={at:clock(),id,portal:route.portal,custodian:portal?.creator??null,key:key||null,safe};
    crossings.push(row);
    if(!key||!safe)return;
    if(!passages.has(portal.id))passages.set(portal.id,{custodian:portal.creator,key,ids:new Set()});
    const leg=passages.get(portal.id);
    if(leg.key!==key)return;
    leg.ids.add(id);
    if(scouts.every(g=>leg.ids.has(g))&&receipt?.portal!==portal.id){receipt={at:clock(),portal:portal.id,key,custodian:portal.creator};note('actual-follow-up-transit',receipt);}
  }
  const received=()=>!!receipt&&routePackage(receipt.custodian,receipt.key)===receipt.key;
  const decisions={
    approach:'Actual rooms 33–35 and 32–31. Project firing lanes and six-second guard response; printed rosters, arms, saves and distinct custody. Not a general initiative/grid simulator.',
    cooperation:'Project reading of credible threat: a conscious, bloodied Phaia with a live local offer has a reason to trade her survival; an accepted conversation stops the ritual. Without it, she assesses for two rounds and flees to 32. Uses the parent’s selected lore allocation.',
    alert:'First actual sighting or audible shard warning places project alert at least at 1. At project 2 the living barracks squad walks to the first post; level 3 closes the physical backup exit only. Book hours are separate.',
    gatehouse:'Both scouts must traverse the same new forward connection with its qualified scout custodian and an accepted usable key in place at the time.'
  };
  const thisApproach={keys,roster,visible,view,arrived,walkCost,afterHit,canRest,interviewOffer,startTalk,replyAllowed,agree,cooperating,install,pulse,reconcile,crossed,received,
    exposed:false,spells,decisions,evidence:()=>structuredClone({merged,stormAt,pact,flight,crossings,receipt,urns}),
    gaps:()=>[{part:'*',sourceRef:REF,reason:'Playable project route, not strategy-complete: alternative combat, exploration and resource effects are not exhaustive'}],
    candidates:['Alternate NPC spells and Phaia’s hostile tactics, reaction and pursuit tactics, orc rush, gnoll rampage, and other wight attacks',
      'Area 35 replacement squad after loss, ambient book-alert encounters, flammable scenery, off-path climbing, and full initiative/creature-space geometry',
      'Additional Court exploration, scrolls, written lore, soul-binding ritual, escort of Kelson/Phaia out of the Doomvault, six-gate Vault endgame',
      'A single target per Magic Missile/Eldritch Blast declaration; action alternatives, source class riders and bonus actions not exhaustive']};
  return thisApproach;
}
