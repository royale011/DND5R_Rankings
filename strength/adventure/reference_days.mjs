import assert from 'node:assert/strict';
import fs from 'node:fs';
import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
const dir=process.argv[2];
const here=name=>pathToFileURL(resolve(dir,name+'.mjs'));
const {commoner,prepareProfiles}=await import(here('actors'));
const {Day}=await import(here('actions'));
const {readyCombat,setup}=await import(here('combat'));
const {earlyScenes}=await import(here('scenes'));
const {highScenes,outsideScenes}=await import(here('high'));
const {cards,bards,world:w}=JSON.parse(fs.readFileSync(process.argv[3]));
w.clericSet=new Set(w.clericList);
w.window=w.cards.map(c=>c.briefing==='可过夜准备'?3:c.briefing==='事前简报'?1:0);
const days=earlyScenes.concat(highScenes,outsideScenes);
assert.equal(days.length,24);
const results=[];
for(let lv=1;lv<=20;lv++){
 const [ref,bard]=prepareProfiles([cards[lv],bards[lv]],w);
 assert.equal(ref.cls,'Ref');
 assert.equal(ref.hitDieFaces,8);assert.equal(ref.hitDieCount,lv);
 assert.equal(bard.cls,'Bard');
 readyCombat(bard);
 for(const shell of ['mixed','bard']){
 const party=[ref,commoner(ref,'Guard'),commoner(ref,'Guide'),shell==='mixed'?ref:bard];
 for(const m of party.slice(0,3))readyCombat(m);
 const tier=lv<5?0:lv<11?1:lv<17?2:3;
 for(let j=0;j<5+Number([4,9,12,20][tier]===lv);j++){
  const id=j===5?20+tier:tier*5+j,scene=days[id];
  const entry={shell,day:String(tier+1)+'ABCDEX'[j],lv,scene:scene.name,starts:0,rests:0,eligible:0,paid:0,applied:0,missing:0,spent:0};
  const day=(seed,policy)=>new Day(w,party,lv,id,policy,'center',seed);
  for(const deficit of [0,2,3,ref.hp-1]){
    const d=day(1513,1),a=d.party[0];a.hp-=deficit;
    const before=[a.hp,a.hd];
    assert.ok(d.rest('safe'));
    if(deficit<3)assert.deepEqual([a.hp,a.hd],before);
    else assert.ok(a.hp>before[0]&&a.hd<before[1]);
    entry.applied++;
  }
  for(let i=0;i<32;i++){
   const d=day(3192201+4096*lv+64*j+i,i%4);
   for(const a of d.party)setup(a);
   entry.starts++;
   const hero=d.party[0],rest=hero.rest.bind(hero);
   hero.rest=(long,rng)=>{
    if(long)return rest(true,rng);
    const hp=hero.hp,hd=hero.hd,alive=hero.hp>0&&!hero.dead;
    const eligible=alive&&hd>0&&hp+2<hero.p.hp;
    entry.rests++;entry.eligible+=Number(eligible);
    const dice=[];
    const ret=rest(false,{die(n){const value=rng.die(n);dice.push([n,value]);return value;}});
    assert.equal(hd-hero.hd,dice.length);
    let raised=hp;
    for(const [size,v]of dice){
      assert.equal(size,8);
      raised=Math.min(hero.p.hp,raised+Math.max(1,v+hero.p.stat[2]));
    }
    assert.equal(raised,hero.hp);
    entry.spent+=dice.length;
    if(eligible){
      if(hero.hd===hd)entry.missing++;
      else entry.paid++;
    }else assert.equal(hero.hd,hd);
    return ret;
   };
   const parts=scene(d);
   assert.ok(parts.slice(0,2).every(Number.isFinite));
  }
  results.push(entry);
 }
}
}
process.stdout.write(JSON.stringify(results));
