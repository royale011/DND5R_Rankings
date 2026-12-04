/* Single, reproducible action receipts and all-source encounter inventory. */
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';
import {fileURLToPath} from 'node:url';
import {prepareProfiles,commoner,Actor,mix} from './actors.mjs';
import {Day,all} from './actions.mjs';
import {setup,readyCombat} from './combat.mjs';
import {earlyScenes} from './scenes.mjs';
import {highScenes,outsideScenes} from './high.mjs';
const here=path.dirname(fileURLToPath(import.meta.url)),cache=path.resolve(here,'../../../../tmp/tier-adventure-days');
const read=(dir,n)=>JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(dir,n))));
const world=read(cache,'world.json.gz');world.clericSet=new Set(world.clericList);
world.window=[...world.cards.map(c=>c.briefing==='可过夜准备'?3:c.briefing==='事前简报'?1:0),1,1,1,1];
const scenes=[...earlyScenes,...highScenes,...outsideScenes];
const named=['Fighter','Rogue','Monk','Cleric','Wizard','Druid','Artificer','Paladin','Barbarian','Warlock','Ranger','Sorcerer','Bard',
  'Fighter/Banneret/FRHoF','Fighter/Eldritch Knight/XPHB','Cleric/Twilight Domain/TCE'];
const headers=['等级','题卡','本席','队伍','分工','固定种子','本队交付%','各段实付','休息','终场HP','剩余常规位','半位面','用钟成功'];
const detail=[headers],encounters=new Map();
let current=null,paid=[];
const original=Actor.prototype.pay;
Actor.prototype.pay=function(n,q){
  if(current&&q){
    const owner=current.party.indexOf(this);
    if(q[0]==='slot'&&this.slots[q[1]-1]<=0)throw Error('no remaining paid slot');
    paid.push('第'+current.at+'窗 '+['本席','护卫','向导','后援'][owner]+' '+n+' '+q[0]+q[1]);
  }
  return original.call(this,n,q);
};
let monsters=world.monsters;
world.monsters=new Proxy(monsters,{get:(db,k)=>{
 const obj=db[k];if(current&&obj)encounters.set([current.lv,current.id,k].join('|'),[current.lv,current.id,k,obj.source,obj.hp,obj.ac,obj.attack,obj.hit,obj.swings,obj.init,obj.save[1],obj.initEdge]);
 return obj;
}});
const esc=x=>'"'+String(x).replaceAll('"','""')+'"';
function write(file,data){const b=Buffer.from('\ufeff'+data.map(row=>row.map(esc).join(',')).join('\n')+'\n');fs.writeFileSync(path.join(here,file),file.endsWith('.gz')?zlib.gzipSync(b):b);}
let inspected=0;
for(let lv=1;lv<=20;lv++){
 const raw=read(cache,'level-'+lv+'.json.gz'),profiles=prepareProfiles(raw.profiles,world);profiles.forEach(readyCombat);
 const t=lv<5?0:lv<11?1:lv<17?2:3,ds=[0,1,2,3,4].map(x=>5*t+x);
 if(lv===[4,9,12,20][t])ds.push(20+t);
 const data=read(path.join(cache,process.argv[2]||'final/measured'),'level-'+lv+'.json.gz').rows;
 const index=new Map(data.map(r=>[[r.key,r.day,r.shell].join('|'),r.policy]));
 for(const day of ds)for(const key of named.filter(n=>Object.hasOwn(raw.families,n)))for(let shell=0;shell<2;shell++){
   const win=world.window[day],policy=index.get([key,day,shell].join('|'));
   for(let run=0;run<4;run++){
     const gear=run%4,seed=mix(53279+lv*1999+day*211+run);
     // Deliberately choose the modal fixed career in each package for readability.
     const get=k=>{const rows=raw.families[k][win][gear];const row=rows.reduce((a,b)=>a[1]>=b[1]?a:b);return profiles[row[0][0]];};
     const ref=get('Ref'),guards=['Guard','Guide'].map(x=>commoner(ref,x));guards.forEach(readyCombat);
     const party=[get(key),...guards,shell?get('Bard'):ref];paid=[];
     const d=new Day(world,party,lv,day,policy,'center',seed);current=d;
     for(const a of d.party){a.magicPrimary=gear>0&&(t===3||t===2&&gear!==2)&&run%2===1;setup(a);}
     const [h,c]=scenes[day](d);const weight=day<20?world.cards[day].combat_points/100:.60;
     for(const a of d.party){
       if(a.hp<0||a.hp>a.p.hp||a.slots.some(x=>x<0)||a.surge<0||a.wind<0||a.genius<0||a.storage<0)
         throw Error('invalid actor state '+JSON.stringify({lv,day,key,shell,run,owner:a.p.cls,hp:a.hp,max:a.p.hp,slots:a.slots,surge:a.surge,wind:a.wind,genius:a.genius,storage:a.storage}));
     }
     if(lv===20&&day===19&&(h!==c||h!==Number(d.ring||0)||h&&(d.gates!==3||!d.damaged)))throw Error('invalid terminal');
     if(run===0&&[4,10,16,17,18,19,20].includes(lv)&&(key==='Fighter'||key==='Wizard'||key==='Cleric'||key==='Rogue')){
       const id=day<20?world.cards[day].name:'外部对照'+(day-19);
       detail.push([lv,id,key,shell?'同阶诗人队':'混合队',policy,seed,(100*(weight*h+(1-weight)*c)).toFixed(3),
         paid.join(' / '),d.rests+'次短休'+(d.long?'、过夜':''),d.party.map(a=>a.hp).join('/'),
         d.party.map(a=>a.slots.join(':')||'无').join(' / '),d.gates??'',d.ring??'']);
     }
     inspected++;current=null;
   }
 }
}
write('action-receipts.csv.gz',detail);write('encounters.csv',[['实测等级','场景序号（0起）','怪物或转移前本体','出版物','数据块基础HP','数据块基础AC','选用普通攻击','命中','普通攻击数','先攻加值','敏捷豁免','先攻优势或劣势'],...encounters.values()]);
console.log(inspected+' independent action and budget smoke cases; '+(detail.length-1)+' trace receipts; '+encounters.size+' level/room/monster links');
