/* Paired estimates of the three designated crew tests; each sample shares its
   first d20 faces across both versions. The extra die is separately seeded. */
import fs from 'node:fs';
import {Dice} from '../tier-adventure-days/trial/actors.mjs';
import * as F from './warlord_fields.mjs';
const records=JSON.parse(fs.readFileSync(new URL('./warlord_rules.json',import.meta.url),'utf8')).levels;
const BASE='base:Warlord/KT-CLL',N=16384,rows=[];
function actor(short,l){
 const key="Warlord/"+short+"'s Presence/KT-CLL",ps=records[BASE].concat(records[key]).filter(e=>e.level<=l);
 return {p:{cls:'Warlord',level:l,hp:90,speed:30,pb:2+Math.floor((l-1)/4),stat:[1,3,2,4,3,4],save:[1,3,2,4,3,4],publication:{form:short+"'s Presence",rules:ps}},hp:90,special:{ownerTurns:0},react:true,bonus:true,spent:0,used:new Set()};
}
function judge(values,enemy,coins,need){return values.filter((v,i)=>v>enemy||v===enemy&&coins[i]).length>=need;}
function saveFrame(l,c,allow){
 let first=0,later=0;
 for(let i=1;i<=N;i++){
  const d=new Dice(1717+i*5),bonusDice=new Dice(9981+i*29),leader=new Dice(923+i*43);
  const a=actor('Commander',l),dc=c?19:15,dist=c?[5,55,90]:[5,8,10],q={dc,attr:c?'con':'dex'};
  const same=dist.map(r=>allow&&r<=30),es=F.fieldSavingEdges(a,dist,q,leader,{id:4,ownerAlsoAffected:allow,sameEffect:same});
  const initial=[d.die(20),d.die(20),d.die(20)],boost=initial.map((v,j)=>es[j]?Math.max(v,bonusDice.die(20)):v);
  first+=Number(initial.filter(v=>v+2>=dc).length>=(c?3:2));
  later+=Number(boost.filter(v=>v+2>=dc).length>=(c?3:2));
 }
 rows.push([4,l,c?'分散、判定中只有5尺者与军阀同处同一毒气区':'同一仪式颅骨脉冲、军阀和三名队员都受影响',first/N,later/N,N]);
}
function initiative(l,c){
 let first=0,later=0;const d0=c?[5,55,90]:[5,8,10];
 for(let i=1;i<=N;i++){
  const d=new Dice(920+i*19),extra=new Dice(32+i*13),a=actor('Tactician',l);
  const enemy=d.die(20)+(c?18:16),team=[d.die(20)+2,d.die(20)+2,d.die(20)+2],tie=team.map(()=>d.die(2)===1);
  const newer=F.fieldInitiative(a,team,d0,enemy,extra,{ownerTotal:extra.die(20)+7}),need=c?3:2;
  first+=Number(judge(team,enemy,tie,need));later+=Number(judge(newer,enemy,tie,need));
 }
 rows.push([3,l,c?'T4分散，三人全过；第三人距90尺':'T4邻近，三人中两人领先',first/N,later/N,N]);
}
function support(l){
 let first=0,later=0;const ac=20;
 for(let i=1;i<=N;i++){const a=actor('Noble',l),d=new Dice(721+i*31),extra=new Dice(33+i*27);
  const face=d.die(20),mod=2+a.p.pb,quick=F.fieldHelpAttack(a,extra,{enemyDist:30,allyDist:30});
  const n=quick.advantage?Math.max(face,extra.die(20)):face;
  const after=n+mod+quick.flat+quick.afterVisibleRoll(ac-n-mod-quick.flat,n);
  first+=Number(face===20||face!==1&&face+mod>=ac);later+=Number(n===20||n!==1&&after>=ac);
 }
 rows.push([9,l,'敌AC20，友军+2+PB，无先攻鼓舞，军阀声明Helpful Word，余量允许一次反应',first/N,later/N,N]);
}
initiative(17,false);initiative(17,true);saveFrame(17,false,true);saveFrame(17,true,true);support(9);support(17);
if(process.argv.includes('--write')){
 const q=s=>'"'+String(s).replaceAll('"','""')+'"';
 fs.writeFileSync(new URL('./warlord-field-sample.csv',import.meta.url),'\ufeff'+[['岗位','等级','现场条件','无该功能成功率','应用后成功率','配对样本数'],...rows].map(row=>row.map(q).join(',')).join('\n')+'\n');
}
console.log(rows.map(r=>[r[0],r[1],(100*r[3]).toFixed(2),(100*r[4]).toFixed(2)]));

