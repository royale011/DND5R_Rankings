 // The policy only supplies the stage and the skill. Referee-side
 // counters are local to this expedition. No failed attempt is refunded.
 const supportArm=process.env.SUPPORT_WINDOW;
 const occurrences=new Map();
 function drawAt(label,size,n){
   for(let j=0;j<32;j++){
     const bytes=makeHash('sha256').update(JSON.stringify(['3A/aid-v1',Number(process.env.SUPPORT_SEED),label,n,j])).digest();
     const raw=bytes.readUInt32BE();
     if(raw<Math.floor(2**32/size)*size)return 1+raw%size;
   }
   throw Error('rejection limit');
 }
 function offerSupport(r,where){
   if(!r.directions||r.id!=='warlock'||r.spentWindow?.[where])return false;
   const early=where==='camp';
   if(early?!['remote','stealth','both'].includes(supportArm):
     !['local','trade','both'].includes(supportArm))return false;
   const skill=early&&supportArm!=='remote'?'Stealth':'Investigation';
   const before=r.actor.con||'';
   if(before && (before!=='Hex'||supportArm==='local'))return false;
   if(!spellReady(r.pc,'Guidance'))return false;
   const old=effects.current('Hex').filter(e=>e.caster===r).map(e=>e.id);
   const rank=cast(r,'Guidance');
   if(rank===null)return false;
   own(r,'Guidance',data.spells.Guidance.sourceRef,()=>{
     r.spentWindow??={};r.spentWindow[where]=true;
     effects.add('Guidance',r,clock()+60,{concentration:true,target:r.id,skill});
     need(r.actor.con==='Guidance'&&r.hidden===null&&!effects.current('Hex').some(e=>e.caster===r),'verbal/concentration');
     return {target:r.id,rank,skill,where,until:clock()+60,before,after:r.actor.con,old};
   });
   return true;
 }
 function backed(r,skill,dc){
   const v=check(r,skill,dc);
   if(!r.directions||r.id!=='warlock')return v;
   const key=r.id+'/'+skill, nth=(occurrences.get(key)??0)+1;
   occurrences.set(key,nth);
   const faces=v.faces.map((_,i)=>drawAt(key+'/d20/'+i,20,nth));
   const face=Math.max(...faces);
   const plain=Math.max(v.floor,face)+v.modifier-2*v.exhaustion;
   const effect=effects.current('Guidance').find(e=>e.caster===r&&e.target===r.id&&e.skill===skill);
   const aid=effect?drawAt(key+'/d4',4,nth):0;
   need(!aid||r.actor.con==='Guidance','unpaid Guidance');
   return {...v,faces,face,occurrence:nth,unassisted:plain,guidance:aid,total:plain+aid,passed:plain+aid>=dc};
 }
