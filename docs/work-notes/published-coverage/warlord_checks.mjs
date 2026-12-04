/* Replay named edition-sensitive Warlord cases from the source table. */
import assert from 'node:assert/strict';
import fs from 'node:fs';
import * as W from './warlord_runtime.mjs';
const rows=JSON.parse(fs.readFileSync(new URL('./warlord_rules.json',import.meta.url),'utf8')).levels;
const base='base:Warlord/KT-CLL',check=[];
const dice={die(f){return f;},sum(n,f){return n*f;}};
function actor(l,owner=''){
 const k=owner?"Warlord/"+owner+"'s Presence/KT-CLL":base;
 const applied=[...rows[base],...(owner?rows[k]:[])].filter(v=>v.level<=l);
 return {p:{cls:'Warlord',short:owner,level:l,ac:16,atts:l>=5?2:1,hp:100,pb:Math.floor((l-1)/4)+2,speed:30,stat:[2,4,1,2,3,4],mod:{Investigation:4},publication:{form:owner+"'s Presence",rules:applied,warlordUnarmored:true,weapon:[null,{hit:4,dice:1,die:4,flat:1,range:5}]}},special:{ownerTurns:0},hp:100,temp:0,hd:0,bonus:true,react:true,policy:0,spent:0,used:new Set(),w:{spells:{Fear:{conc:true},'Cause Fear':{conc:true}}}};
}
function ally(){return {p:{cls:'Fighter',level:11,atts:2,ac:18,hp:100,pb:4,stat:[4,4,2,0,0,0]},hp:100,temp:0,hd:0,bonus:true,react:true,special:{},used:new Set()};}
function scene(a,others=[],distance=10){
 const party=[a,...others];
 return {party,rd:party.map(()=>dice),r:dice,at:0,hours:0,battleIds:party.map((v,i)=>i),combatReach:30,geometry:{distance(i,j){return i===j?0:distance;}}};
}
function enemy(){return {m:{name:'target',type:'fiend',condition:[],save:[0,0,0,0,0,0],ac:17,hp:1000},hp:1000};}
function damage(e,n){e.hp-=n;return n;}
function expect(label,actual,want,unit=''){
 assert.deepEqual(actual,want,label);check.push([label,JSON.stringify(actual),JSON.stringify(want),unit]);
}
for(const [l,k,oldFace,newFace] of [[1,0,0,0],[2,2,6,6],[9,9,6,8],[13,13,8,10],[17,17,10,12],[20,20,10,12]]){
 const a=actor(l);expect('L'+l+' 本职领导骰数量及骰面',[W.pool(a).total,W.pool(a).faces],[k,newFace],'枚/d面');
 if(l>=9)expect('L'+l+' 每枚领导骰的新旧期望差',(newFace-oldFace)/2,1,'HP或检定点/枚');
}
{
 const a=actor(11,'Noble'),p=[ally(),ally()],day=scene(a,p),e=enemy();
 expect('11级贵族含3/9级额外骰',W.pool(a).total,13);
 W.beginEncounter(day,[0,1,2]);expect('贵族首次攻击造优仅用一次',[W.nextAttackEdge(day,1,e),W.nextAttackEdge(day,1,e)],[1,0]);
 for(const ty of ['weapon','weapon','spell','weapon']){
   const old=e.hp;damage(e,10);W.afterDamage(day,1,e,{turnId:'fighter/1',seconds:1,actual:old-e.hp,weapon:ty==='weapon',type:'piercing'},{damage});
 }
 expect('贵族光环三击各+d4而非武器的施法不附伤',1000-e.hp,52,'固定d4=4');
 day.geometry.distance=()=>31;const before=e.hp;damage(e,10);W.afterDamage(day,1,e,{actual:10,weapon:true,turnId:'outside',seconds:8},{damage});
 expect('攻击者距贵族31尺',before-e.hp,10,'HP');
}
{
 const a=actor(9),attacker=ally(),second=ally(),e=enemy(),day=scene(a,[attacker,second]);
 attacker.hp=99;second.hp=50;a.policy=2;
 day.geometry.distance=(i,j)=>i===j?0:i===1&&j===2||i===2&&j===1?55:15;
 W.beginEncounter(day);W.beforeAction(day,0,[e],true,{round:1,turnId:'giver1',seconds:0});
 const old=e.hp;damage(e,10);W.afterDamage(day,1,e,{actual:old-e.hp,weapon:true,type:'piercing',turnId:'ally1',seconds:6},{damage});
 expect('9级集结：第一人确实只恢复了1，55尺内第二人花军阀反应及另一枚骰复制实际恢复',[attacker.hp,second.hp,a.react,W.available(a,{turnId:'fresh',seconds:12})],[100,51,false,2]);
}
{
 const a=actor(3,'Dancer'),b=ally(),c=ally(),victim=enemy(),d=scene(a,[b,c]);
 a.policy=2;a.hp=45;W.beginEncounter(d,[0,1,2],{graceEndpointDistances:{1:5,2:6},graceOtherCreatures:[{creature:victim,distance:5}]});
 expect('舞者先攻落点给实际5尺对象，6尺队友无收益，敌人也受益',[a.temp,b.temp,c.temp,victim.ktGraceTemp],[4,4,0,4]);
 expect('敌人仅用已得4THP吸收一次',[W.absorbGraceTemp(victim,5),W.absorbGraceTemp(victim,5)],[1,5]);
 const took=W.beforeAction(d,0,[victim],true,{round:1,turnId:'p0/1',seconds:0});expect('舞者无甲无盾使用Dodge替换主动作',took,true);
 expect('同一Dodge获免费1骰指令、额外授予一击支付真实骰',[a.bonus,a.special.ktWarlord.used],[false,1]);
 expect('队友首次实际攻击动作才领一击',[W.weaponAdjust(d,1,victim,true).extraAttacks,W.weaponAdjust(d,1,victim,true).extraAttacks],[1,0]);
 const ar=actor(3,'Dancer');ar.policy=2;ar.p.publication.warlordUnarmored=false;const d2=scene(ar,[ally(),ally()]);
 W.beforeAction(d2,0,[enemy()],true,{round:1,turnId:'armored',seconds:0});expect('穿甲舞者没有Dodge加强',!!ar.special.ktWarlord.mainSpentToDodge,false);
}
{
 const a=actor(11,'Dancer'),one=enemy(),two=enemy(),d=scene(a,[ally(),ally()]);
 a.policy=2;a.p.publication.warlordLightWeapon={hit:7,dice:1,die:4,flat:4,type:'piercing'};a.hp=40;W.beginEncounter(d);
 W.beforeAction(d,0,[one,two],true,{round:1,turnId:'dance',seconds:1});
 const n=W.endAction(d,0,[one,two],true,{attack:()=>1,damage},{round:1,turnId:'dance',seconds:1});
 expect('舞者旋棘一次BA攻击两只相邻敌人，不能两击同一目标',[n,1000-one.hp,1000-two.hp],[2,12,12]);
 const four=actor(15,'Dancer');expect('舞者闪避精确半伤',[W.applyEvasion(four,21,true,{dexForHalf:true}),W.applyEvasion(four,21,false,{dexForHalf:true})],[0,10]);
}
{
 const a=actor(17,'Dreadlord'),e=enemy(),d=scene(a,[ally(),ally()]);
 W.beginEncounter(d);W.markTarget(a,e,60);const hit={damage};
 for(const t of ['A/1','A/1','B/1']){
   damage(e,5);W.afterDamage(d,-1,e,{actual:5,weapon:false,turnId:t,seconds:5,type:'force'},hit);
 }
 expect('惩戒印记同一实际回合多段仅一次，不同回合再触发',1000-e.hp,31);
 e.fearFrom=a;e.fearUntil=40;const old=e.hp;damage(e,1);W.afterDamage(d,-1,e,{actual:1,turnId:'C/1',seconds:8},hit);
 expect('受惊标记的骰面由d8改成d12',old-e.hp,13);
 W.endEnemyTurn(e,61);expect('敌人在超过60尺处结束回合解除标记',e.ktWarlord.punisher,undefined);
 const r=actor(7,'Dreadlord');const q={turnId:'fear1',seconds:0};
 expect('7级恐惧术明文可支付3骰，超一般2骰限额',W.payCast(r,'Fear',W.offerCast(r,'Fear',0,q)),true);
 expect('一次长休内不能再次越限放恐惧术',W.offerCast(r,'Fear',0,q),null);
 expect('真实花3领导骰所得沮丧骰',r.special.ktWarlord.dread,3);
 W.available(r,{turnId:'expiry',seconds:60});expect('空闲整1分钟沮丧骰消失',r.special.ktWarlord.dread,0);
 const late=actor(18,'Dreadlord'),target=enemy(),q2={turnId:'par',seconds:0};target.fearFrom=late;
 W.spendLeadership(late,3,q2);expect('3实际沮丧骰及新获对本人恐惧才能瘫痪',W.fearTransition(late,target,q2),true);
 expect('瘫痪到自方下回合开始前',W.terrorState(target),'paralyze');late.special.ownerTurns++;expect('自方下回合开始时瘫痪消失',W.terrorState(target),null);
 const immune=actor(18,'Dreadlord'),tar=enemy();tar.fearFrom=immune;tar.m.condition=['paralyzed'];W.spendLeadership(immune,3,q2);
 expect('免疫瘫痪不产生强控',W.fearTransition(immune,tar,q2),false);
}
{
 const a=actor(20,'Dreadlord'),ctx={turnId:'free',seconds:0};W.spendLeadership(a,1,ctx,{free:true});
 expect('20级免费d4不会衍生沮丧骰',[a.special.ktWarlord.used,a.special.ktWarlord.dread],[0,0]);
}
if(process.argv.includes('--write')){
 const q=x=>'"'+String(x??'').replaceAll('"','""')+'"';
 fs.writeFileSync(new URL('./warlord-controls.csv',import.meta.url),'\ufeff'+[['控制场合','实际','规则预期','单位'],...check].map(r=>r.map(q).join(',')).join('\n')+'\n');
}
console.log(check.length+' Warlord controls passed');

