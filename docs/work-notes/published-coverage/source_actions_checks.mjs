import assert from 'node:assert/strict';
import fs from 'node:fs';
import {Dice} from '../tier-adventure-days/trial/actors.mjs';
import {beforeAction,weaponAdjust,nextAttackEdge,afterStrike,beforeSkill,afterSkill,fieldAid,offerSourceCast,paySourceCast,sourceRest} from './source_actions_runtime.mjs';

function actor(cls,lv,rules,mode=''){
  const features=rules.map(r=>typeof r==='string'?{name:r,kind:'fixture'}:r);
  const mod=3+Number(lv>=8),pb=2+Math.floor((lv-1)/4);
  return {p:{cls,level:lv,atts:1,pb,dc:8+pb+mod,stat:[mod,mod,2,mod,mod,mod],prime:mod,ac:15,hp:60,mod:{Insight:4,Persuasion:4},adv:{},gear:new Set(),trained:new Set(['Persuasion','Insight']),floor:{},releasable:new Set(),longBook:[],mode,publication:{rules:features,chassis:{},form:cls,weapon:[{hit:5,dice:1,die:6,flat:3,crit:20,range:80},{hit:5,dice:1,die:8,flat:3,crit:20,range:5}]}},prepared:new Set(),slots:[1],w:{spells:{}},hp:40,temp:0,spent:0,shortCount:0,exhaust:0,bonus:true,react:true,used:new Set(),special:{ownerTurns:1},policy:0};
}
function target(immune=[]){return {m:{type:'fiend',name:'Printed test target',hp:160,ac:15,save:[2,2,2,2,2,2],immune,resist:[],condition:[]},hp:160};}
function damage(e,n,type){if(e.m.immune.includes(type))return 0;const before=e.hp;e.hp=Math.max(0,e.hp-n);return before-e.hp;}
function pair(p,d=888){
  return {lv:p[0].p.level,id:1,battleIds:p.map((_,j)=>j),party:p,rd:p.map((_,j)=>new Dice(d+11*j)),r:new Dice(d+9),combatReach:30,publicSite:{}};
}
function give(a,q){a.w.spells[q]={level:3,time:{unit:'action',number:1}};}
const receipts=[];
function record(name,observed,expect){assert.deepEqual(observed,expect,name);receipts.push([name,JSON.stringify(observed),JSON.stringify(expect)]);}

// The initial state is the same control whether or not one party member has
// a feature. Do not copy official class letters or preset seat scores here.
{
  const w=actor('Warlord',6,['Battlefield Presence']),ally=actor('Fighter',6,[]),enemy=target();
  w.p.publication.weapon[1]={hit:1,dice:1,die:4,flat:0,crit:20,range:5};
  w.p.atts=1;ally.p.atts=2;
  const day=pair([w,ally]),spent=beforeAction(day,0,[enemy],true,{},{});record('军阀确实放弃攻击',spent,true);
  record('下一次攻击动作领取一击',weaponAdjust(day,1,enemy,true,{}).extraAttacks,1);
  record('同一份授予不可再领取',weaponAdjust(day,1,enemy,true,{}).extraAttacks,0);
}
{
  const f=actor('Expert Sidekick',6,['Helpful','Coordinated Strike']),ally=actor('Fighter',6,[]),e=target(),d=pair([f,ally]);
  beforeAction(d,0,[e],true,{},{});record('专家助手双职能共用附赠动作',f.bonus,false);
  record('帮助只造优一击',[nextAttackEdge(d,1,e),nextAttackEdge(d,1,e)],[1,0]);
  const initial=++e.hp;damage(e,1,'piercing');afterStrike(d,0,e,true,{critical:false,first:true,previousHP:initial,damageType:'piercing'},{damage});
  const n=initial-e.hp;assert(n>=3&&n<=13);const prev=e.hp;damage(e,1,'piercing');
  afterStrike(d,0,e,true,{critical:false,first:false,previousHP:prev,damageType:'piercing'},{damage});record('专家协击同目标只附伤一次',prev-e.hp,1);
}
{
  const b=actor('Blood Hunter',7,['Rite Focus']),p=3;b.p.publication.patron='The Celestial';b.p.publication.chassis={hemo:6,maledict:1};
  const d=new Dice(8);record('无活跃仪式无法天界治疗',fieldAid(b,5,50,true,true,d),null);
  b.special.rite=false;record('天界治疗限制60尺',fieldAid(b,61,50,true,true,d),null);
  const got=fieldAid(b,60,50,true,true,d).run();assert(got>=1+b.p.prime&&got<=6+b.p.prime);b.bonus=true;
  record('天界治疗与血咒共享一次',fieldAid(b,5,50,true,true,d),null);
}
{
  const w=actor('Wizard',14,['Master of Magic']);w.slots=[0,0,1];give(w,'Revivify');
  w.w.spells.Revivify.material={cost:30000,consume:true};
  record('学识大师缺宝石无法复活',offerSourceCast(w,'Revivify'),null);
  const pay=offerSourceCast(w,'Revivify',0,{material:true});
  record('学识大师调用自身现有环位',pay[1],3);paySourceCast(w,'Revivify',pay);
  record('学识大师实际扣本轮附赠与三环',[w.bonus,w.slots[2],w.slotTurn],[false,0,true]);
}
{
  const a=actor('Fighter',15,['Bolstering Presence']);a.p.publication.rules[0].kind='heal';
  const d=pair([a,actor('Fighter',15,[]),actor('Fighter',15,[])]);
  const e=target();beforeAction(d,0,[e],false,{},{});
  const first=d.party.map(v=>v.hp);record('英豪一次给代表队内三位受伤者相同治疗',first[0]===first[1]&&first[1]===first[2]&&first[0]>40,true);
  const spent=a.spent;beforeAction(d,0,[e],false,{},{});record('同一回合开始不能重复英豪治疗',a.spent,spent);
}
{
  const x=actor('Warlord',13,["Warlord's Intuition"]);const d=pair([x]);
  record('已熟练且等级足以通过时可以判断前定骰',beforeSkill(d,[0],0,'Insight',17,{}).floor,13);
  record('判断前定骰每日一次',beforeSkill(d,[0],0,'Insight',17,{}).floor,1);
}
{
  const g=actor('Wizard',10,['Magic Missile Savant']);g.w.spells['Magic Missile']={level:1,time:{unit:'action'}};
  for(let i=0;i<g.p.prime;i++){const q=offerSourceCast(g,'Magic Missile');assert(q);paySourceCast(g,'Magic Missile',q);}
  record('奥术飞弹免费次数确实耗尽',offerSourceCast(g,'Magic Missile'),null);
  sourceRest(g);paySourceCast(g,'Magic Missile',offerSourceCast(g,'Magic Missile'));
  record('短休只恢复一次免费魔法飞弹',offerSourceCast(g,'Magic Missile'),null);
}
if(process.argv.includes('--write')){
  const enc=x=>'"'+String(x).replaceAll('"','""')+'"';
  const csv=[['控制项','观测','规则预期'],...receipts].map(r=>r.map(enc).join(',')).join('\n')+'\n';
  fs.writeFileSync(new URL('./source-effects-controls.csv',import.meta.url),'\ufeff'+csv);
}
console.log(receipts.length+' source action controls passed');

