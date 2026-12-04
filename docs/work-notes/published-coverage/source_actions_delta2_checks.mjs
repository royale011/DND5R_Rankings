import assert from 'node:assert/strict';
import fs from 'node:fs';
import {Dice} from '../tier-adventure-days/trial/actors.mjs';
import {beforeAction,damageTaken,enemyStart,weaponAdjust,wolfTurn,teleportStopped,rescueCondition} from './source_actions_delta2.mjs';

const rows=[];function row(k,l,test,v0,v1){rows.push([k,l,test,v0,v1]);}
function actor(cls,l,list){
 return {p:{cls,level:l,stat:[3,3,2,1,4,4],dc:18,atts:1,pb:2+Math.floor((l-1)/4),hp:90,gear:new Set(),publication:{form:cls,rules:list.map(n=>({name:n,kind:'fixture',deltaTwo:cls})),chassis:{},weapon:[]}},hp:90,temp:0,channel:1,bonus:true,react:true,spent:0,focus:4,policy:0,used:new Set(),prepared:new Set(),special:{ownerTurns:1},exhaust:0,tab:{}};
}
function e(){return {m:{name:'test',ac:16,save:[0,0,0,0,3,0],mr:false,immune:[],condition:[],type:'giant',hp:400},hp:400};}
function scene(a,d=new Dice(12)){return {party:[a],rd:[d],r:d,lv:a.p.level,id:1,combatReach:20,battleIds:[0]};}
const normal=(e,n,t)=>{const old=e.hp;e.hp-=n;return old-e.hp;};
for(const l of [3,19,20]){
 const a=actor('Oath of Hexes',l,['Channel Divinity',...(l>=20?['Death Hex']:[])]),d=scene(a),victim=e();
 beforeAction(d,0,[victim],false,{},{});assert.equal(a.channel,0);assert(victim.oathCurse);
 const incoming=damageTaken(victim,17,'slashing');row('Paladin/Oath of Hexes/GuideDrakkenheim',l,'附赠诅咒后、首个复豁前，其他席位已结算17伤害',17,incoming);
 const saveFail={die(){return 1;},sum(){return 1;}};d.r=saveFail;
 let raw;enemyStart(d,victim,{damage(t,n,ty){raw=damageTaken(t,n,ty);return normal(t,raw,ty);}});
 row('Paladin/Oath of Hexes/GuideDrakkenheim',l,'遭诅咒敌人的首个回合开始，按次结算自有死灵伤害',0,raw);
 assert.equal(incoming,l>=20?34:17);assert.equal(raw,l*(l>=20?2:1));assert(victim.oathCurse);
 d.r={die(){return 20;}};enemyStart(d,victim,{damage(t,n,ty){return normal(t,damageTaken(t,n,ty));}});assert.equal(victim.oathCurse,null);
 assert.equal(damageTaken(victim,17,'slashing'),17);
}
{
 const a=actor('Druid',14,['Improved Shillelagh','Shillelagh Mastery','Nature Armor']);a.prepared.add('Shillelagh');
 const d=scene(a),t=e();beforeAction(d,0,[t],true,{},{});assert.equal(a.temp,7);assert.equal(a.bonus,false);
 const r=weaponAdjust(d,0,t,true,{weaponEnhancement:2});assert.equal(r.extraAttacks,1);assert.equal(r.hit,1);assert.equal(r.flat,1);
 row('Druid/Circle of the Unbroken/24GriffonsSaddlebag1',14,'当前实物已有+2，子职+3取高后真实增加的攻击/伤害固定值',0,r.hit);
 row('Druid/Circle of the Unbroken/24GriffonsSaddlebag1',14,'每回合开始实际获得的THP，不能与自身先前7THP相加',0,a.temp);
 beforeAction(d,0,[t],true,{},{});assert.equal(a.temp,7);
}
{
 const a=actor('Monk',11,['Warden of Harmony','Cosmic Restoration']),d=scene(a),target=e();
 assert.equal(teleportStopped(d,[0],target,61),false);assert.equal(a.focus,4);
 assert.equal(teleportStopped(d,[0],target,60),true);assert.equal(a.focus,3);assert.equal(a.react,false);
 assert.equal(teleportStopped(d,[0],target,60),false);
 assert.equal(rescueCondition(a,{willing:true},'petrified',6),false);
 assert.equal(rescueCondition(a,{willing:true},'petrified',5),true);assert.equal(a.bonus,false);
 row('Monk/Warrior of Cosmic Balance/CthulhuTorchlight',11,'60尺内第一次阻断传送花1专注点+反应，已耗反应的同轮第二次',1,0);
}
{
 const a=actor('Ranger (Revised)',5,["Companion's Bond","Coordinated Attack"]),d=scene(a),victim=e();
 const pet={p:{hp:22},hp:22,dead:false,canSeeOwner:true,ownerTookAttack:true,react:true,biteMod:2,distanceTo(){return 5;},packAllyAt(){return false;}};
 let attacks=0;const helpers={attack(){attacks++;return 1;},damage:normal};
 wolfTurn(d,0,pet,[victim],helpers,'own');wolfTurn(d,0,pet,[victim],helpers,'coordinated');wolfTurn(d,0,pet,[victim],helpers,'coordinated');
 assert.equal(attacks,2);pet.hp=0;wolfTurn(d,0,pet,[victim],helpers,'own');assert.equal(attacks,2);
 row('Ranger (Revised)/Beast Conclave/UATheRangerRevised',5,'实际存活且触及的同伴拥有自己的行动，主人攻击后同伴可交一次反应',0,attacks);
}
if(process.argv.includes('--write')){
 const col=['身份','级','固定控制场合','底盘/前值','增量后实际值'];
 const quote=v=>'"'+String(v).replaceAll('"','""')+'"';
 fs.writeFileSync(new URL('./source-effects-delta2-controls.csv',import.meta.url),'\ufeff'+[col,...rows].map(r=>r.map(quote).join(',')).join('\n')+'\n');
}
console.log(rows.length+' explicit second-wave controls passed');

