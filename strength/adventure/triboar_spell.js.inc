 const streetMode=process.env.STREET_AREA;
 const hypnotic='Hypnotic Pattern';
 const script={tries:[],events:[]};
 const affected=new Map();
 const wizard=pcs[0].actor;
 let usedArea=false,deadline=null;
 const report=(action,extra={})=>script.events.push({at:frame.now,rd:frame.boundary.round,seat:frame.boundary.index,action,...structuredClone(extra)});
 function awaken(target,why,cause=null){
   if(!affected.has(target.id))return;
   affected.delete(target.id);target.actor.incapacitated=false;
   report('wake',{id:target.id,why,cause});
   if(!affected.size&&wizard.con===hypnotic)wizard.con='';
 }
 function keepFocus(){
   if(!affected.size)return;
   const cause=wizard.con!==hypnotic?'concentration':!able(wizard)?'caster down':frame.now>=deadline?'time':null;
   if(cause)for(const q of [...affected.values()])awaken(q,cause);
 }
 function shake(r){
   if(!['pattern','team'].includes(streetMode)||!affected.size||r.team!=='raiders'||r.burning||r.mount||r.retreatReceived||
      !['Fire Giant','Orog','Orc'].includes(r.kind)||fragment.holder===r.id)return false;
   // Adjacent creatures may give up their main action after actually
   // seeing an ally lose its turn. A remote spell does not identify itself.
   const friend=[...affected.values()].find(t=>t.kind==='Fire Giant'&&t.missedBy.has(r.id)&&near(r,t)&&visible(r,t));
   if(!friend)return false;
   own(16+rows.indexOf(r),r.id,'shake-awake',spellRef[hypnotic][0],()=>{report('shake',{id:r.id,target:friend.id,from:r.xy,to:friend.xy,range:range(r,friend)});
      awaken(friend,'ally');return {target:friend.id};});
   return true;
 }
 const project=r=>({id:r.id,kind:r.kind??'PC',xy:r.xy.slice(),z:r.z??0,width:r.width,
   mounted:!!(r.mount||r.rider)});
 function areaAttack(i,v,mark){
   if(i!==0||usedArea||streetMode==='same')return false;
   const pc=pcs[i],a=pc.actor;
   const fire=streetMode==='fire',kind=fire?'fire':'pattern',name=fire?'Fireball':hypnotic;
   if(!fire&&a.con)return false;
   if(!gear.free(pc.id)||!a.prepared.has(name))return false;
   const payment=a.can(name,3,{adventureFamily:'slot',material:true});
   if(!payment||payment[0]!=='slot'||payment[1]!==3)return false;
   const grant=roster[i].sourceInventory.find(g=>g.resource===name&&g.families.includes('slot'));
   need(grant&&grant.printRef.sourceId==='XPHB:'+spellRef[name][0]&&grant.printRef.sha256===spellRef[name][1],'unverified source '+JSON.stringify(grant?.printRef));
   const foes=v.foes.map(h=>({id:h.id,kind:h.kind,xy:h.point,z:h.z,width:h.width,
     mounted:!!(h.mountedOn||h.rider),threat:h.threatensCivilian,working:h.holdingFragment||h.observedAction==='dig'}));
   const allies=v.allies.filter(t=>t.visible&&!t.dead).map(t=>project(byId.get(t.id)));
   const tents=buildings.filter(b=>b.hp>0).map(b=>({xy:b.xy,width:b.width}));
   const line=pt=>!buildings.some(b=>b.hp>0&&rayThroughBox([...pc.xy,3],[...pt,5],b));
   const aim=chooseArea({origin:pc.xy,kind,mode,foes,allies,tents,line});
   script.tries.push({at:frame.now,rd:round,base:mark.id,tried:aim.tried,legal:aim.considered});
   if(!aim.best)return false;
   const area=aim.best;
   const observed={foes,allies,origin:pc.xy.slice(),tents};
   const targets=bodies().filter(t=>!t.departed&&!t.actor.dead&&inArea(area,t));
   const source={id:'sphere-source',xy:area.point,z:5,actor:{prone:false},height:0,width:0};
   const snapshot=targets.map(t=>({...project(t),team:t.team,hp:t.actor.hp}));
   need(targets.every(t=>t.team==='raiders')&&
        targets.every(t=>fire||!t.mount&&!t.rider),'unseen ally or mounted overlap');
   need(targets.every(t=>!buildings.some(b=>b.hp>0&&rayThroughBox([...area.point,5],[...t.xy,t.z+3],b))),'intervening cover');
   const prior=a.slots.slice();
   need(a.pay(name,payment),'unpaid area');
   need(prior[2]===a.slots[2]+1&&!frame.paid,'unpaid slot or duplicate main');
   usedArea=true;
   own(i,pc.id,name,spellRef[name][0],()=>{
     const damageRoll=fire?scoped(day,day.rd[i],'area',name):null;
     const dice=fire?Array.from({length:8},()=>damageRoll.die(6)):[];
     const n=dice.reduce((a,b)=>a+b,0);
     // Save first, then resolve simultaneous damage against those same
     // identities even when losing a mount changes a rider's square.
     const rolls=targets.map(t=>{
       const bonus=fire?bodyCover(source,t).bonus:0;
       const q=save(t,fire?1:4,a.p.dc,bonus);
       return {id:t.id,cover:bonus,...q};
     });
     report('cast',{name,dc:a.p.dc,prior,after:a.slots.slice(),observed,area,snapshot,dice,rolls,con:a.con});
     if(fire){
       for(const [j,t] of targets.entries()){
         const raw=rolls[j].passed?Math.floor(n/2):n;
         const amount=damage(t,[part('fire',raw,true)],{cause:name});
         report('fire',{id:t.id,raw,amount,hp:t.actor.hp});
       }
     }else{
       need(a.con===hypnotic,'no concentration '+a.con);
       deadline=frame.now+60;
       for(const [j,t] of targets.entries())if(!rolls[j].passed){
         t.actor.incapacitated=true;t.react=false;t.missedBy=new Set();affected.set(t.id,t);
         if(t.locateUntil){t.locateUntil=null;report('lost-rod',{id:t.id});}
         report('hold',{id:t.id,deadline});
       }
       if(!affected.size)a.con='';
     }
     return {rank:3,targets:rolls,area,damage:dice};
   });
   return true;
 }

 function fieldChoice(v){
   if(streetMode!=='team'||!affected.size)return chooseGiantsAction(v);
   const avoid=v.foes.filter(t=>affected.get(t.id)?.missedBy.has(v.id)).map(t=>t.id);
   if(!avoid.length)return chooseGiantsAction(v);
   const alt=chooseGiantsAction({...v,foes:v.foes.filter(t=>!avoid.includes(t.id))});
   report('avoid',{id:v.id,avoid,next:alt.main,target:alt.target??null});
   return alt;
 }
