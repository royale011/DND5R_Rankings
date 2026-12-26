  // H2 remains occupied only in this isolated opener. Freeze at the first
  // scheduled PC turn, even if that PC now needs a death save.
  const sentries=[make('Goblin','watch-a','threshold',[12,14,0]),
    make('Goblin','watch-b','threshold',[13,15,0]),
    make('Goblin Boss','watch-chief','threshold',[16,16,0])];
  function watch(which,zone,now,positions){
    const mode=deal.posture;
    const camp=mode.startsWith('camp'),quiet=mode==='scout';
    const crew=ids.filter((_,i)=>localPC(i));
    need(zone==='threshold'&&crew.length===3&&crew.every(id=>position(id).at===zone&&able(day.party[ids.indexOf(id)])),
        'absent scout');
    current=zone;shieldOn=false;
    // This source uses tile indices. The shared reach() takes feet.
    const shotDistance=(a,b)=>distance(a.map(v=>5*v),b.map(v=>5*v));
    const dice=(sides,...tags)=>face(deal.seed,sides,'post-entry',...tags);
    // Fixed deployment for each approach. No access to exact enemy squares
    // when the party picks a route. The best scout moves first.
    const party=crew.map(id=>{
      const i=ids.indexOf(id),a=day.party[i],p=a.p;
      const mail=selected(picks[day.lv][i]).armor==='Scale Mail';
      const cases=quiet?[dice(20,'move',id,0),...(mail?[dice(20,'move',id,1)]:[])]:[];
      return {id,mail,mod:p.mod.Stealth,dex:p.stat[1],hp:a.hp,ac:p.ac,react:!!a.react,
        slots:[...a.slots],knows:a.prepared.has('Shield'),cases,check:quiet?Math.min(...cases)+p.mod.Stealth:null};
    }).sort((a,b)=>b.mod-a.mod||ids.indexOf(a.id)-ids.indexOf(b.id));
    const places=camp?[[7,16],[6,16],[6,17]]:[[10,12],[9,12],[9,13]];
    for(const [k,m] of party.entries()){
      m.point=places[k];pc[ids.indexOf(m.id)]=[...m.point,0];
    }
    const dc=quiet?Math.min(...party.map(m=>m.check)):null;
    const foes=sentries.map(s=>s.e);
    const guards=sentries.map(s=>{
      const perception=quiet?dice(20,'notice',s.id)-1:null;
      return {id:s.id,type:s.name,point:s.xy.slice(0,2),perception,penalty:quiet&&perception<dc};
    });
    const observedPost={party,guards,dc,at:now,actors:[],shots:[],first:null};
    observed.post=observedPost;
    const tag=i=>i<4?ids[i]:sentries[i-16].id;
    function shoot(_,e,rd){
      const order=foes.indexOf(e),r=sentries[order];
      const bow=order<2||mode==='camp-bow';
      const targets=ids.flatMap((_,i)=>canAct(day.party[i],i)?[i]:[]);
      if(!targets.length)return true;
      const i=peer(r.id,rd,'H2-first-target',targets,k=>ids[k],k=>shotDistance(r.xy,pc[k]));
      const id=ids[i],a=day.party[i],range=shotDistance(r.xy,pc[i]);
      need(range%5===0&&range>5&&range<=(bow?320:120),'shot out of range');
      const hidden=mode==='camp-hidden';
      const far=range>(bow?80:30),edge=Number(hidden)-Number(far);
      const first=dice(20,'hit',r.id,id,0);
      const pair=edge?[first,dice(20,'hit',r.id,id,1)]:[first];
      const natural=edge>0?Math.max(...pair):Math.min(...pair);
      const attack=natural+(bow?4:2),crit=natural===20;
      const cover=mode==='camp-cover'?5:0;
      const defense=a.p.ac+cover+(i===0&&shieldOn?5:0);
      let hit=crit||natural!==1&&attack>=defense;
      let shield=false;
      if(i===0&&a.p.cls==='Wizard'&&a.prepared.has('Shield')&&hit&&!crit&&!shieldOn&&protect(a,id,'Shield')){
        shield=true;shieldOn=true;hit=attack>=defense+5;
      }
      if(!bow){need(r.javelins>0,'unavailable javelin');r.javelins--;}
      const method=bow?'Shortbow':'Javelin';
      own(frame.boundary.index,r.id,method,ref(r.name),()=>{
        const amount=hit?dice(6,'harm',r.id,id,0)+(crit?dice(6,'harm',r.id,id,1):0)+(bow?2:0):0;
        const hp=a.hp;
        if(amount)harm(i,amount,crit);
        const shot={id:r.id,target:id,method,range,edge,cover,pair,natural,attack,defense,shield,amount,
          hp,after:a.hp,dead:!!a.dead,at:frame.now};
        observedPost.shots.push(shot);
        return shot;
      });
      return true;
    }
    return {arena:{sourceRef:REF,testRefs:TEST,turnOffset:b=>Math.floor(6*b.ordinal/b.count),
          canSeeAttacker:()=>true,certify:()=>true},
      foes,options:{rounds:1,reach:30},dispatch:{deathRoll,sceneInitiative:true,
      denInit(kind,i){
        const member=kind==='pc',who=member?ids[i]:guards[i].id;
        const penalty=member?camp:guards[i].penalty;
        const draw=()=>{
          const v=[dice(20,'initiative',who,0),...(penalty?[dice(20,'initiative',who,1)]:[])];
          return {v,value:Math.min(...v)};
        };
        const roll=member?draw():grouped('H2',sentries[i],who,penalty,draw);
        const item=member?party.find(m=>m.id===who):guards[i];
        item.faces=roll.v;item.init=roll.value+(member?item.dex:sentries[i].e.m.init);
        return roll.value;
      },onTurn:()=>{throw Error('passed first response')},enemyAction:shoot,sceneSafe:()=>false,
      finished:()=>observedPost.first!==null},
      before(boundary,t,ps){
        frame={boundary,now:t,positions:ps,events:[],used:new Set()};
        if(boundary.kind==='turn'){
          const who=tag(boundary.index);
          observedPost.actors.push(who);
          if(boundary.index<4)observedPost.first=who;
        }
      },after(){const log=frame.events;frame=null;return log;}
    };
  }
