/* Scripted source interactions independent of encounter frequency or past scores. */
import assert from 'node:assert/strict';
import {nova,barrier,damageAfterBarrier,replaceTemp,blessHealed,damagingCast,beginTurn,endTurn,placePrayer,resolvePrayer} from '../tier-adventure-days/trial/healing.mjs';

function creature(maximum,missing=0){
  return {p:{hp:maximum,level:12,prime:5,dc:17,short:''},hp:maximum-missing,temp:0,dead:false};
}
function cleric(short,level=12){
  const c=creature(100,24);c.p={...c.p,short,level};c.special={};c.bonus=true;c.channel=2;return c;
}
const dice={sum:(n,s)=>n*Math.ceil(s/2)};
function enemy(m=80,dist=10,immune=false){const target=creature(m);return {target,distance:dist,save:()=>false,take:(n)=>{if(immune)return 0;target.hp-=n;return n;}};}
function targets(n,missing=20){return Array.from({length:n},()=>({distance:20,target:creature(45,missing)}));}
const a=cleric('Discipline'),patients=targets(24);patients.push({distance:35,target:creature(45,20)},{distance:10,target:creature(45)});
beginTurn(a);const fire=nova(a,['slot',4],patients,[enemy()],dice);
assert.equal(fire.healing,24*9);assert.equal(fire.atonement,0);
assert.equal(a.special.atoned.size,24);assert.ok(barrier(a));assert.equal(a.channel,1);assert.equal(a.bonus,false);
const t=patients[0].target;assert.equal(t.temp,17);let suffered=damageAfterBarrier(t,20);assert.equal(suffered,10);t.temp-=suffered;
assert.equal(t.barrierPool,7);suffered=damageAfterBarrier(t,12,true);assert.equal(suffered,12);t.temp=0;
assert.equal(damageAfterBarrier(t,20),20);
endTurn(a);beginTurn(a);a.bonus=true;
patients[0].distance=90;const n2=nova(a,['slot',5],patients,[enemy(),enemy(),enemy()],dice);
assert.ok(n2.atonement>0);assert.equal(patients[0].target.hp,39);
endTurn(a);assert.ok(!a.special.atoned.has(t)); // old target was not healed by the new spell
assert.equal(damagingCast(a,['intervention',4],true),0);
const x=cleric('Discipline');beginTurn(x);
const nominal=targets(6);nova(x,['slot',4],nominal,[enemy(80,10,true)],dice,{immediate:true});
assert.equal(nominal[0].target.hp,34);
const same=cleric('Discipline');const last=targets(6);
assert.equal(nova(same,['slot',4],last,[enemy()],dice,{immediate:true}).atonement,24);
const life=cleric('Life',17),squad=targets(12,35);
const h=nova(life,['slot',4],squad,[],dice);assert.equal(h.healing,12*(18+6));assert.equal(h.self,6);
assert.equal(nova(cleric('Life',17),['intervention',4],targets(12,35),[],dice).healing,12*18);
const neutral=creature(30,20),shell=cleric('');const extra=nova(shell,['slot',4],[{target:neutral,distance:10}],[],dice);assert.equal(extra.healing,9);
const grave=cleric('Grave',10),fallen=creature(40,40),up=creature(40,30);
const guarded=nova(grave,['slot',4],[{target:fallen,distance:5},{target:up,distance:5}],[],dice);
assert.equal(guarded.healing,18+9);assert.equal(fallen.hp,18);assert.equal(up.hp,19);
const b=cleric('Discipline');const one=creature(40,3);blessHealed(b,one,3,1);barrier(b);replaceTemp(one,25);
assert.equal(damageAfterBarrier(one,20),20);
const mend=cleric('Discipline'),front=creature(50,26),rear=creature(50,27),far=creature(50,40);
let payments=0;mend.pay=()=>{payments++;};
const roster=()=>[{target:front,x:0},{target:rear,x:29},{target:far,x:65}];
assert.ok(placePrayer(mend,['slot',3],front,roster));assert.equal(payments,1);
for(let i=0;i<5;i++){
  const target=i%2===0?front:rear;target.hp=20;
  assert.equal(resolvePrayer(target,0,{die:()=>4}),0);assert.equal(resolvePrayer(target,1,{die:()=>4}),9);
  assert.ok(mend.special.atoned.has(target));
}
assert.equal(front.prayer,undefined);assert.equal(rear.prayer,undefined);assert.equal(far.prayer,undefined);
const other=cleric('Life',12);other.pay=()=>{};
beginTurn(other);placePrayer(other,['slot',4],front,roster);endTurn(other);
assert.equal(resolvePrayer(front,1,{die:()=>4}),9);
assert.ok(rear.prayer);other.special.ownerTurns+=10;
assert.equal(resolvePrayer(rear,1,{die:()=>4}),0);
console.log('神圣新星、两种赎罪时序、未选生物、治疗溢出、跨圈祝福、屏障来源及生命领域核对通过。');
