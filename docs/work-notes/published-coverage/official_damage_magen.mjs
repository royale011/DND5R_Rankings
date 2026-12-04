import fs from 'node:fs';
import {fileURLToPath} from 'node:url';
import path from 'node:path';

const here=path.dirname(fileURLToPath(import.meta.url));
const root=path.resolve(here,'../../..');
function monster(book,name){
  const src=JSON.parse(fs.readFileSync(path.join(root,'5etools-src/data/bestiary',`bestiary-${book}.json`),'utf8'));
  return src.monster.find(m=>m.name===name);
}
const foe=monster('xmm','Archmage'),unit=monster('idrotf','Galvan Magen');
const hp=foe.hp.average, dex=Number(foe.save?.dex??Math.floor((foe.dex-10)/2));
const initiative=m=>Math.floor((m.dex-10)/2)+(m.initiative?.proficiency||0)*(2+Math.floor((Number(m.cr)-1)/4));
const attack=unit.action.find(a=>a.name.startsWith('Static Discharge'));
if(!attack || !JSON.stringify(attack.entries).includes('4d10') || !JSON.stringify(attack.entries).includes('@dc 14'))throw Error('魔卫动作来源改变');
function first(surprise){
  let ok=0,n=0;
  for(let i=1;i<=20;i++)for(let j=1;j<=20;j++)for(let k=1;k<=20;k++){
    const defender=(surprise?Math.min(j,k):j)+initiative(foe);
    // The DM breaks tied hostile NPC initiatives. Count half, rather than
    // awarding a whole block of twenty independent retainers a free tie.
    const attacker=i+initiative(unit);
    ok+=attacker>defender?1:attacker===defender?.5:0;n++;
  }
  return ok/n;
}
const trials=131072,rows=[];
for(const cover of [0,2])for(const resistant of [false,true]){
  let state=0x5f09c3^cover^(resistant?0x715b:0);
  function uniform(){state^=state<<13;state^=state>>>17;state^=state<<5;return (state>>>0)/4294967296;}
  const d=(n)=>1+Math.floor(uniform()*n);
  const cleared=Array(21).fill(0),removed=Array(21).fill(0);
  for(let sample=0;sample<trials;sample++){
    const lost=[0,0,0];
    for(let number=1;number<=20;number++){
      const roll=d(10)+d(10)+d(10)+d(10);
      for(let i=0;i<3;i++){
        const die=resistant?Math.max(d(20),d(20)):d(20);
        const save=die+dex+cover>=14;
        lost[i]=Math.min(hp,lost[i]+(save?Math.floor(roll/2):roll));
      }
      cleared[number]+=Number(lost.every(v=>v===hp));removed[number]+=lost[0]+lost[1]+lost[2];
    }
  }
  for(let number=1;number<=20;number++){
    const chance=cleared[number]/trials;
    rows.push([number,hp,dex,cover,Number(resistant),500*number,1500,number,3*number,removed[number]/trials,chance,
      first(false),first(true),chance*first(false),chance*first(true),trials]);
  }
}
// The three adjacent archmages stand at x=0,5,10. At x=-10,-15,-20,-25,-30
// the four staging spaces y=-10,-5,5,10 hold twenty guardians. Each takes its
// actual turn, steps into y=0, fires, and steps back. The longest return trip,
// including a friendly creature's difficult square each way, is thirty feet.
// The clear center lane avoids hitting other guardians. Archmages can grant cover.
const header='电魔卫数,每名大法师HP,敏捷豁免,掩护加值,放电视为魔法效应,水银GP,复用法器GP,原生施法小时,通常HP上限代价,整组有效HP,全体留在阵形的清场率,正常集体先攻率,大法师受惊时集体先攻率,失先则散开正常清场率,失先则散开受惊清场率,样本数';
fs.writeFileSync(path.join(here,'dpr-magen-host.csv'),'\ufeff'+header+'\n'+rows.map(r=>r.join(',')).join('\n')+'\n','utf8');

