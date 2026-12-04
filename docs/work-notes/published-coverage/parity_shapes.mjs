/* A witnessed printed body with a paid jade circlet and one real concentration. */
import fs from 'node:fs';
import {alive,feature,perish,resist,note} from './parity_pool.mjs';
const forms=JSON.parse(fs.readFileSync(new URL('./parity-forms.json',import.meta.url),'utf8'));
const stat={str:0,dex:1,con:2,int:3,wis:4,cha:5};
export function seen(a,n){
 if(!forms[n])return false;
 (feature(a).seenForms??=new Set()).add(n);return true;
}
export function observe(day,i,foes){
 const a=day.party[i];
 if(!alive(a)||a.p.level<17||!a.prepared.has('Shapechange'))return;
 for(const n of day.publicSite?.seenForms||[])seen(a,n);
 for(const e of foes)if(e.sight!==false&&!e.barrier&&e.hp>0)seen(a,e.m.printed??e.m.name);
}
function score(move,foes){
 return move.action.reduce((all,ev)=>{
   const targets=foes.slice(0,ev.targets??1),count=ev.count??1;
   for(const t of targets){
     const raw=ev.dice.reduce((v,[n,d,m],i)=>v+n*(d+1)/2*m*resist(t.m,ev.types[i]),(ev.flat||0)*resist(t.m,ev.types[0]));
     const p=ev.kind==='attack'?Math.min(.95,Math.max(.05,(21+ev.bonus-t.m.ac)/20)):Math.min(1,Math.max(0,(ev.dc-1-t.m.save[stat[ev.stat]])/20));
     all+=count*Math.min(t.hp,raw*(p+(ev.half?.5:0)*(1-p)));
   }
   return all;
 },0);
}
function applicable(form,foes,gap,blocked){
 const choices=form.moves.filter(x=>x.reach>=gap&&(!x.recharge||!blocked.has(x.title)));
 for(const move of choices)if(!move.action.every(x=>x.kind==='attack'||x.kind==='save'))throw Error('Unsigned form action');
 return choices.sort((a,b)=>score(b,foes)-score(a,foes))[0];
}
export function restore(a){
 const st=feature(a);if(!st.form||a.con==='Shapechange')return;
 if(st.temporary>0&&a.temp===st.temporary)a.temp=0;
 a.p=st.original;delete st.form;delete st.original;delete st.temporary;delete st.recharge;
}
export function damageReceived(a,oldTemp){const st=a.special.parity;if(!st?.form)return;
 if(oldTemp===st.temporary)st.temporary=Math.min(st.temporary,a.temp);else st.temporary=0;restore(a);}
export function transform(day,i,name,{circlet=false,minutes=0}={}){
 const a=day.party[i],st=feature(a),f=forms[name];
 if(!alive(a)||!f||f.cr>a.p.level||!st.seenForms?.has(name)||!a.prepared.has('Shapechange')||
    !(circlet||a.p.publication?.parity?.shapeCircletGP>=1500||a.p.gear.has('jadeCirclet1500')))return false;
 if(!st.form){
    const charge=a.can('Shapechange',9,{material:true});if(!charge||!a.pay('Shapechange',charge))return false;
    st.original=a.p;
    if(f.maxHP>=a.temp){a.temp=f.maxHP;st.temporary=f.maxHP;}else st.temporary=0;
 }else if(a.con!=='Shapechange')return false;
 const p=st.original,physical=f.physical.map(v=>Math.floor((v-10)/2));
 a.p={...p,ac:f.ac,speed:f.speed.walk||0,stat:[...physical,...p.stat.slice(3)],
      save:p.save.map((v,j)=>j<3?v+physical[j]-p.stat[j]:v)};
 st.form=f;st.recharge=new Set();st.rechargeTurn=null;
 note(a,'Shapechange paid '+name);return true;
}
export function action(day,i,foes,near,h,opt={}){
 const a=day.party[i],st=feature(a);restore(a);
 if(!alive(a)||!a.prepared.has('Shapechange'))return false;
 observe(day,i,foes);
 const real=foes.filter(e=>!perish(e)&&e.sight!==false);if(!real.length)return false;
 const distance=near?5:day.combatReach??60;
 if(!st.form){
   if(!st.seenForms?.size||a.con!==''||!(a.p.publication?.parity?.shapeCircletGP>=1500||day.publicSite?.shapeCirclet))return false;
   if((day.parityRounds??1)<2&&a.hp>a.p.hp*.5)return false;
   const candidates=[...st.seenForms].map(n=>forms[n]).filter(q=>q.cr<=a.p.level);
   const utility=f=>{const m=applicable(f,real,distance,new Set());return (m?score(m,real):0)+Math.min(a.p.hp*.6,f.maxHP)*.25;};
   const best=candidates.sort((u,v)=>utility(v)-utility(u))[0];
   if(!best||utility(best)<12||!transform(day,i,best.name,{circlet:day.publicSite?.shapeCirclet}))return false;
   return true; // cold transformation spends the Magic action
 }
 if(st.rechargeTurn!==day.at){st.rechargeTurn=day.at;
   for(const title of st.recharge){const m=st.form.moves.find(x=>x.title===title);if(day.rd[i].die(6)<=Math.round(6*m.recharge))st.recharge.delete(title);}
 }
 const m=applicable(st.form,real,distance,st.recharge);if(!m)return false;
 // The retained spellcasting option can still be used if the body has no
 // sensible attack on these targets (including resistance and range).
 if(score(m,real)<5)return false;
 if(m.recharge)st.recharge.add(m.title);
 for(const ev of m.action){
   const count=ev.count??1,d=day.rd[i];
   for(let j=0;j<count;j++){
     const eligible=real.filter(e=>e.hp>0).slice(0,ev.targets??1);
     const base=ev.kind==='save'?ev.dice.map(([n,s,m])=>d.sum(n,s)*m):null;
     for(const e of eligible){
       const hit=ev.kind==='attack'?h.attack(d,ev.bonus,e.m.ac,0,20):1;if(!hit)continue;
       const saved=ev.kind==='save'&&h.save(e,ev.dc,stat[ev.stat],false,i);
       let parts=base||ev.dice.map(([n,s,m])=>d.sum(hit*n,s)*m);
       for(let k=0;k<parts.length;k++){const points=parts[k]+(k===0?ev.flat||0:0);
          h.damage(e,saved?(ev.half?Math.floor(points/2):0):points,ev.types[k],'self',{owner:i});}
     }
   }
 }
 if(day.recordArea&&m.action.some(ev=>(ev.targets||1)>=2)&&real.length>=2)day.areaAttempted=true;
 return true;
}
export function resistance(a,ty,hp){
 const f=a.special.parity?.form;if(!f||a.con!=='Shapechange')return hp;
 return f.immune.includes(ty)?0:f.resist.includes(ty)?Math.floor(hp/2):hp;
}
