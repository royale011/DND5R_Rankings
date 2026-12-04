import assert from 'node:assert/strict';
import fs from 'node:fs';
import * as F from './warlord_fields.mjs';
import {available,pool} from './warlord_runtime.mjs';
const all=JSON.parse(fs.readFileSync(new URL('./warlord_rules.json',import.meta.url),'utf8')).levels;
const base='base:Warlord/KT-CLL',rows=[],dice={die(n){return n;},sum(k,n){return k*n;}};
function actor(l,short=''){
 const k=short?"Warlord/"+short+"'s Presence/KT-CLL":base;
 const rules=[...all[base],...(short?all[k]:[])].filter(e=>e.level<=l);
 return {p:{cls:'Warlord',level:l,short,pb:2+Math.floor((l-1)/4),hp:80,speed:30,save:[1,3,2,4,3,4],stat:[1,3,2,4,3,4],publication:{rules,form:short+"'s Presence"}},hp:60,temp:0,dead:false,special:{ownerTurns:1},react:true,bonus:true,spent:0,used:new Set()};
}
function record(id,title,got,wanted){
 assert.deepEqual(got,wanted,title);rows.push([id,title,JSON.stringify(got),JSON.stringify(wanted)]);
}
{
 const a=actor(15,'Tactician');
 record(3,'原骰[5,12,8]，敌18，军阀自己的总数26只能交换60尺内一名',
   F.fieldInitiative(a,[5,12,8],[5,30,70],18,dice,{ownerTotal:26}),[26,12,8]);
 record(3,'第三人超60尺时不能换掉其失败的8',F.fieldInitiative(a,[22,21,8],[5,30,70],18,dice,{ownerTotal:26}),[22,21,8]);
 const noble=actor(15,'Noble');
 record(3,'贵族只造首次攻击优势，不能改写队友先攻',F.fieldInitiative(noble,[5,12,8],[5,30,70],18,dice),[5,12,8]);
 const pack=actor(15,'Packleader');
 record(3,'首两人隐匿，处于5、31尺；第三人可见',F.fieldInitiative(pack,[5,12,8],[5,31,10],18,dice,{hidden:[true,true,false]}),[8,12,8]);
}
{
 const a=actor(15,'Commander'),q={dc:17,attr:'dex'};
 record(4,'军阀本人实际通过同一效应，真覆盖且在30尺内的盟友获得优势',F.fieldSavingEdges(a,[5,30,31],q,dice,{id:4,ownerAlsoAffected:true,sameEffect:[true,true,true],ownerBaseTotal:17}),[true,true,false]);
 record(4,'多个相似但不同的效果不能触发Bulwark',F.fieldSavingEdges(a,[5,30,10],q,dice,{id:4,ownerAlsoAffected:true,sameEffect:[false,false,false],ownerBaseTotal:18}),[false,false,false]);
 record(4,'军阀本人未通过',F.fieldSavingEdges(a,[5,30,5],q,dice,{id:4,ownerAlsoAffected:true,sameEffect:[true,true,true],ownerBaseTotal:16}),[false,false,false]);
 record(5,'仅指定一人进行的豁免不能借军阀并未面对的效果',F.fieldSavingEdges(a,[5,30,10],q,dice,{id:5,ownerAlsoAffected:false,sameEffect:[true,true,true],ownerBaseTotal:19}),[false,false,false]);
}
{
 const a=actor(9,'Noble'),ctx={turnId:'field9',seconds:0},h=F.fieldHelpAttack(a,dice,{enemyDist:30,allyDist:45,ctx});
 record(9,'贵族在攻击子场声明帮助，BA、+Cha及一次优势',[h.advantage,h.flat,a.bonus],[true,4,false]);
 record(9,'攻击自然1不花反应或另1枚骰试图补救',[h.afterVisibleRoll(2,1),a.react],[0,true]);
 record(9,'可挽回的攻击按原文另交领导骰与反应',[h.afterVisibleRoll(2,8),a.react],[8,false]);
 record(9,'同一判断不可再次叠同一反应',h.afterVisibleRoll(1,8),0);
 const b=actor(9,'Noble');record(9,'对象是豁免时不能用普通Helpful Word造优',F.fieldHelpAttack(b,dice,{eligibleAttack:false,initiateFirstAttack:true}).advantage,false);
 const c=actor(7,'Commander');F.fieldHelpAttack(c,dice,{enemyDist:5,ctx});record(9,'指挥官贴敌5尺可免耗发动，仍交BA',[c.bonus,available(c,ctx)],[false,2]);
}
{
 const a=actor(9),patient={p:{hp:30},hp:16,temp:0,dead:false};
 record(0,'未给足一分钟不能部署准备临时HP',F.fieldPreparation(a,[patient],dice,{minutes:.5}),[]);
 F.fieldPreparation(a,[patient],dice,{minutes:1,ctx:{turnId:'pre',seconds:0}});
 record(0,'有一分钟，未指定伤者生命骰时只进临时HP',[patient.temp,patient.hp],[8,16]);
 const b=actor(18,'Paragon'),down={p:{hp:30},hp:0,dead:false};
 record(1,'入场时本就在0HP不算刚倒下',F.fieldZero(b,down,10),false);
 record(0,'刚被打到0、未即死且可见时变为1',F.fieldZero(b,down,60,{justDropped:true}),true);
 down.hp=0;record(0,'同一受护人一长休只能触发一次',F.fieldZero(b,down,60,{justDropped:true}),false);
 const c=actor(18,'Dancer');
 record(2,'群体豁免伤害不能换位转为军阀独受',F.fieldRedirectToBody(c,10,{willing:true,singleTarget:false,area:true,beforeRoll:true}),false);
 record(2,'邻近单目标攻击在掷骰前换位，军阀实交反应',F.fieldRedirectToBody(c,15,{willing:true,singleTarget:true,beforeRoll:true}),true);
}
{
 const a=actor(14),body=(distance=20)=>({speed:30,seesOrHears:true,willing:true,reaction:true,distance});
 const group=[body(),body(45),body(80)];
 const add=F.fieldTravel(a,group,{kind:'urgent',routeAllowsWalking:true,d:dice,ctx:{turnId:'u',seconds:0}});
 record(10,'急令只能推动有距离、有反应、骰数允许的真实对象',add.map(x=>x.feet),[30,30]);
 record(10,'领受者反应实际上被消耗',group.map(t=>t.reaction),[false,false,true]);
 const b=actor(14);record(10,'断开的位面或水下不合法路径不能由普通移动填平',F.fieldTravel(b,[body()],{kind:'shift',mainAvailable:true,routeAllowsWalking:false}),[]);
 record(10,'要求军阀保留主动作时不能利用主动Shift the Field',F.fieldTravel(b,[body()],{kind:'shift',mainAvailable:true,mustKeepGiverAction:true,routeAllowsWalking:true}),[]);
}
{
 const a=actor(15,'Packleader');
 record(14,'实际有一分钟的本人潜行获感知修正',F.fieldSkill(a,'Stealth',4,{prepMinutes:1}).modifier,7);
 record(14,'没有一分钟，继承原值',F.fieldSkill(a,'Stealth',4,{prepMinutes:0}).modifier,4);
 const b=actor(5,'Tactician');
 record(12,'至少一分钟、自身熟练才有5的骰面下限',F.fieldSkill(b,'Investigation',6,{prepMinutes:1,trained:true}).floor,5);
}
if(process.argv.includes('--write')){
 const q=v=>'"'+String(v).replaceAll('"','""')+'"';
 fs.writeFileSync(new URL('./warlord-field-controls.csv',import.meta.url),'\ufeff'+[['岗位','控制条件','实际','预期'],...rows].map(r=>r.map(q).join(',')).join('\n')+'\n');
}
console.log(rows.length+' Warlord field controls passed');

