import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {gunzipSync} from 'node:zlib';

const here=path.dirname(fileURLToPath(import.meta.url));
const work=path.resolve(here,'../../../tmp/published-coverage/ambuscade-turn');
const read=name=>JSON.parse(gunzipSync(fs.readFileSync(path.join(work,name))));
const moduleAt=name=>import(pathToFileURL(path.join(work,'engine',name)).href);
const {opening,hiddenEdge,fieldAttack}=await moduleAt('published-coverage/ambuscade_actions.mjs');
const {prepareProfiles}=await moduleAt('tier-adventure-days/trial/actors.mjs');
const {Day}=await moduleAt('tier-adventure-days/trial/actions.mjs');
const {battle,enemy,readyCombat}=await moduleAt('tier-adventure-days/trial/combat.mjs');
const world=read('world.json.gz'),key='base:Ranger (Ambuscade)/UARanger',rows=[];
world.clericSet=new Set(world.clericList);
world.window=[...world.cards.map(c=>c.briefing==='可过夜准备'?3:c.briefing==='事前简报'?1:0),1,1,1,1];
const compare=(name,actual,expected)=>{assert.deepEqual(actual,expected,name);rows.push([name,JSON.stringify(actual),JSON.stringify(expected),true]);};
function make(level,seed=1){
  const raw=read(`level-${level}.json.gz`);
  const get=k=>{const [p]=prepareProfiles([raw.profiles[raw.families[k][0][0][0][0][0]]],world);readyCombat(p);return p;};
  return new Day(world,[get(key),get('Fighter'),get('Rogue'),get('Bard')],level,level<5?0:5,0,0,seed);
}
function collision(level,surprised,continuation=false){
  const day=make(level),a=day.party[0],foe=enemy(day,'Goblin');
  foe.m={...foe.m,ac:3,immune:[],resist:[]};foe.hp=1000;
  day.rd[0].die=k=>Math.min(k,10);day.rd[0].sum=(n,k)=>n*Math.min(k,10);day.r.die=k=>Math.min(k,8);
  const openings=[];globalThis.observeAmbuscade=(_l,_id,_i,t,v)=>openings.push([t,v]);
  let ordinary=0;
  battle(day,[foe],{ids:[0],reach:5,rounds:1,wouldBeSurprised:surprised,ambuscadeContinuation:continuation,
    onTurn(){ordinary++;return false;},enemyAction:()=>true});
  return {ordinary,removed:1000-foe.hp,openings,attacks:a.p.atts};
}
for(const level of [1,5]){
  const normal=collision(level,true),early=collision(level,false),continued=collision(level,false,true);
  compare(`${level}级通常突袭免疫保留普通回合`,normal.ordinary,1);
  compare(`${level}级先行与原回合同时存在`,early.ordinary,1);
  compare(`${level}级仅一份新Attack`,early.openings.filter(([kind])=>kind==='Attack').length,1);
  compare(`${level}级正常回合的HP损失与先行独立`,early.removed-normal.removed,early.openings.find(([kind])=>kind==='opening HP actually removed')[1]);
  compare(`${level}级先行回合的实际命中`,early.removed>normal.removed,true);
  compare(`${level}级继续同一场不再触发`,continued.removed,normal.removed);
  compare(`${level}级受突袭时无先行`,normal.openings.map(([label])=>label),['surprised: no opening turn']);
  compare(`${level}级付费人物表的攻击次数`,early.attacks,level===5?2:1);
}
const d=make(5),a=d.party[0],foe=enemy(d,'Goblin'),opts={ids:[0],reach:900};
let hits=0,ended=0;
const h={attack(){hits++;},end(){ended++;}};
opening(d,opts,[foe],[[0,0]],h);
compare('900尺无合法射程，不能获得攻击或隐匿', [hits,!!a.special.ambuscadeHidden],[0,false]);
d.rd[0].die=()=>20;
opening(d,{...opts,ambuscadeCover:true},[foe],[[0,0]],h);
compare('900尺且有完全遮挡和足够隐匿检定', [hits,hiddenEdge(a),hiddenEdge(a)],[0,1,0]);
d.rd[0].die=()=>1;
opening(d,{...opts,ambuscadeCover:true},[foe],[[0,0]],h);
compare('有遮挡但未达DC的反例',hiddenEdge(a),0);
compare('每次特殊回合都独立结束',ended,3);
const order=[];const a1=d.party[1];d.party[1]=a;
opening(d,{ids:[0,1],reach:10,wouldBeSurprised:false},[foe],[[1,16],[16,13],[0,12]],{attack:(_d,i)=>order.push(i),end:()=>{}});
compare('两名有资格者按先攻次序且都在普通角色前',[...order],[1,0]);d.party[1]=a1;
const shots=fieldAttack(d,{ac:1},30,()=>10);
compare('五级独立岗真实Attack内两击',shots.hits,2);
compare('目标超出长射程加实际速度',fieldAttack(d,{ac:1},2000,()=>20).hits,0);
compare('不在该战斗席位的角色没有额外回合',(()=>{let n=0;opening(d,{ids:[1],reach:5},[foe],[[0,5],[1,4]],{attack(){n++;},end(){}});return n;})(),0);
fs.writeFileSync(path.join(work,'controls.json'),JSON.stringify(rows));
console.log(`${rows.length} paid initiative, reach and surprise controls`);
