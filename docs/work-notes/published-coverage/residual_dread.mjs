import {feature,alive,gap} from './parity_pool.mjs';
const enrolled=a=>alive(a)&&a.p.publication?.residualDread;
export function spell(a,n){
 return enrolled(a)&&['Hex','Eldritch Blast','Minor Illusion','Disguise Self','Misty Step'].includes(n);
}
export function mark(d,i,e,options){
 const a=d.party[i];if(!enrolled(a)||!a.bonus||!e||e.hp<=0||e.m.type==='object'||e.sight===false||
     (d.combatReach??60)>90||a.con&&a.con!=='Hex')return false;
 const st=feature(a);if(a.con==='Hex'&&st.dreadHex?.hp>0)return false;
 if(a.con!=='Hex'){
   if(e.hp<8||(!options.urgent&&a.policy===2))return false;
   const q=a.can('Hex');if(!q)return false;a.pay('Hex',q);
 }
 a.bonus=false;st.dreadHex=e;
 globalThis.residualEvent?.(d,a,'Hex');return true;
}
export function damage(d,i,e,crit,h){
 const a=d.party[i];if(!enrolled(a)||a.con!=='Hex'||feature(a).dreadHex!==e)return;
 h.damage(e,d.rd[i].sum(crit,6),'necrotic','self',{owner:i});
}
export function blast(d,i,foes,near,h){
 const a=d.party[i];if(!enrolled(a)||!a.prepared.has('Eldritch Blast')||!foes[0]||
     (near?5:d.combatReach??60)>120)return false;
 const q=a.can('Eldritch Blast');if(!q)return false;
 const e=foes[0],p=a.p,n=1+[5,11,17].filter(v=>p.level>=v).length,mod=p.pb+p.stat[2];
 if(!near&&(p.publication.weapon[0]?.range||0)<(d.combatReach??60)){/* A real ranged cantrip is the fallback here. */}
 else{
   const base=h.estimate(p,near,e.m),hex=a.con==='Hex'&&feature(a).dreadHex===e?3.5:0;
   const chance=Math.min(.95,Math.max(.05,(21+mod-e.m.ac)/20));
   if(n*(5.5+hex)*(near?chance*chance:chance)<=base+hex*p.atts*.6)return false;
 }
 a.pay('Eldritch Blast',q);
 for(let j=0;j<n;j++){
    const target=foes.find(q=>q.hp>0&&!q.barrier&&!q.sealed);if(!target)break;
    const hit=h.attack(d.rd[i],mod,target.m.ac,near?-1:0,20,a,target);if(!hit)continue;
    h.damage(target,d.rd[i].sum(hit,10),'force','self',{owner:i});damage(d,i,target,hit,h);
 }
 globalThis.residualEvent?.(d,a,'Eldritch Blast');return true;
}
