/* Two rounds of the published field duty. Moving a target does not silence
   the operator. All expensive alternatives consume the actual solo actor pool. */
import {plan,body,left,spend,feature,size,sourceData} from './parity_pool.mjs';
import * as bh from './parity_blood.mjs';
import * as psi from './parity_psion.mjs';
import * as ill from './parity_illrigger.mjs';
const prob=(dc,mod)=>Math.max(0,Math.min(1,(dc-mod-1)/20));
const scales=(t,arr)=>arr[t-1];
const validSize=(s,large=false)=>['T','S','M','L',...(large?['H']:[])].includes(s);
export function fieldControlTarget(day,q){
 const s=sourceData({m:q}),t=day.t;
 return {m:{...q,type:q.type||s.type||'monstrosity',size:q.size||s.size||['M'],condition:q.condition||s.condition||[],
   save:[q.str??scales(t,[1,3,5,7]),q.dex??scales(t,[1,3,5,7]),q.con??scales(t,[2,4,6,9]),q.int??scales(t,[0,1,2,4]),
         q.wis??scales(t,[1,2,4,7]),q.cha??scales(t,[0,1,3,7])]},hp:q.hp??100,sight:true};
}
function grapple(day,e,ctx){
 const a=day.party[0],p=a.p,squared=p.publication.form==='Squared Circle',base=8+p.pb+p.stat[0];
 if(!validSize(size(e),squared&&p.level>=11)||e.m.condition.includes('grappled'))return false;
 const edge=squared&&p.level>=3&&spend(a,'moxie',body(a).moxie)?-1:0;
 return !ctx.save(day,Math.max(e.m.save[0],e.m.save[1]),base,{urgent:true,edge});
}
export function fieldControl(day,q,initial,ctx){
 const a=day.party[0],p=a.p,rule=plan(a),st=feature(a);
 const result={stopped:false,usedMain:false,moved:false,gap:initial,hasFeature:false};
 if(!['bloodHunter','pugilist','psion','illrigger'].includes(rule?.family))return result;
 const e=day.parityControlFoe??=fieldControlTarget(day,q),imm=e.m.condition;
 const distance=Math.max(5,initial-(ctx.allowMove===false?0:p.speed));
 const at=feet=>distance<=feet;
 const move=()=>{result.hasFeature=true;result.moved=distance<initial;result.gap=distance;};
 const stop=()=>{if(ctx.resist?.())return false;result.stopped=true;return true;};
 const save=(index,dc,extra={})=>ctx.save(day,e.m.save[index],dc,{urgent:true,...extra});
 const dc=8+p.pb+p.prime;
 if(ctx.stationary&&p.publication.form==='Squared Circle'&&p.level>=17&&ctx.turn>0&&st.fieldGrapple&&a.react&&!imm.includes('incapacitated')){
   move();a.react=false;
   if(!save(2,8+p.pb+p.stat[0])&&stop())return result;
 }
 if(rule.family==='pugilist'&&at(5)&&a.bonus&&validSize(size(e),p.publication.form==='Squared Circle'&&p.level>=11)){
   if(!ctx.stationary||p.publication.form==='Squared Circle'&&p.level>=17&&ctx.turn===0){
     move();a.bonus=false;
     // Each real unarmed strike may choose Grapple or Shove instead of damage.
     // One-Two Punch adds two such attempts, paid once for the Bonus Action.
     const n=spend(a,'moxie',body(a).moxie)?2:1;
     for(let j=0;j<n;j++)if(grapple(day,e,ctx)){
       if(ctx.stationary){st.fieldGrapple=true;break;}
       if(stop())return result;
     }
   }else if(ctx.stationary&&p.publication.form==='Sweet Science'&&p.level>=17&&!imm.includes('unconscious')){
     move();a.bonus=false;
     const n=spend(a,'moxie',body(a).moxie)?2:1;
     for(let j=0;j<n;j++){
       const face=ctx.roll(a,day.r,0);if(face===1||face!==20&&face+p.pb+p.stat[0]<e.m.ac)continue;
       let critical=face===20;
       if(!critical&&a.react&&!a.used.has('parity/uppercut')&&spend(a,'moxie',body(a).moxie)){
         a.react=false;a.used.add('parity/uppercut');critical=true;
       }
       if(critical&&!save(2,8+p.pb+p.stat[0])&&stop())return result;
     }
   }
 }
 if(!ctx.stationary){
   if(rule.family==='bloodHunter'&&bh.knows(a,'Binding')&&a.bonus&&at(30)&&
       (validSize(size(e))||a.hp>body(a).hemo)&&left(a,'maledict',body(a).maledict)){
     move();if(bh.curse(a,'Binding',e,day,{action:'bonus',amplify:!validSize(size(e))})&&!save(0,dc))stop();
   }else if(rule.family==='psion'&&a.bonus&&at(30)&&validSize(size(e))){
     move();a.bonus=false;if(!save(0,p.dc))stop(); // actual 5-foot, zero-die option
   }else if(rule.family==='illrigger'&&a.bonus&&at(30)&&left(a,'seals',body(a).seals)&&ill.boon(a,'By the Throat')&&validSize(size(e))&&!imm.includes('restrained')){
     move();a.bonus=false;if(spend(a,'seals',body(a).seals)&&!save(4,8+p.pb+p.stat[5]))stop();
   }else if(rule.family==='illrigger'&&p.publication.form==='Shadowmaster'&&a.bonus&&at(30)&&spend(a,'sr/invokeHell',1)){
     move();a.bonus=false;if(!save(5,8+p.pb+p.stat[5]))stop();
   }
   return result;
 }
 // Use the ordinary higher-priority main spell if the caller has already
 // committed one; a Bonus Action attempt cannot manufacture another action.
 if(ctx.mainAvailable===false||result.stopped)return result;
 if(rule.family==='bloodHunter'&&bh.knows(a,'the Howl')&&at(60)&&!imm.includes('stunned')&&!imm.includes('frightened')&&
    !st.howlIgnored&&!q.deafened&&left(a,'maledict',body(a).maledict)){
   move();if(!bh.curse(a,'the Howl',e,day,{amplify:distance>30}))return result;
   result.usedMain=true;let total=null;
   const passed=save(4,dc,{onResolved:(face,b)=>{total=face+b;}});
   if(passed){st.howlIgnored=true;return result;}
   if(total===null)throw Error('Howl requires the resolved Wisdom saving throw');
   if(total<=dc-5)stop();
 }else if(rule.family==='illrigger'&&p.publication.form==='Hellspeaker'&&p.level>=15&&at(30)&&!st.quidImmune&&!a.used.has('parity/quid')){
   move();result.usedMain=true;
   if(save(5,8+p.pb+p.stat[5])||ctx.resist?.())st.quidImmune=true;
   else {a.used.add('parity/quid');result.stopped=true;}
 }else if(rule.family==='psion'&&p.publication.form==='Telepath'&&p.level>=14&&psi.energy(a)>=4&&at(90)&&
     !a.con&&!imm.includes('confusion')){
   move();result.usedMain=true;spend(a,'psionicEnergy',body(a).energy[0],4);a.con='Confusion';
   if(!save(4,p.dc))stop(); // Scramble Minds chooses the actionless behaviour
 }
 return result;
}
