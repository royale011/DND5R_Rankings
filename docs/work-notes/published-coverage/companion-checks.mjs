import fs from 'node:fs';
import zlib from 'node:zlib';
import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';
import {Dice,Actor,prepareProfiles} from '../tier-adventure-days/trial/actors.mjs';
import {Day} from '../tier-adventure-days/trial/actions.mjs';
import {battle,enemy,reduceHP,attackRoll} from '../tier-adventure-days/trial/combat.mjs';
import {encounterPets,companionTurn,intercept} from './companions.mjs';
import {finishCommandedTurn,restCompanion} from './commanded_turn.mjs';
import {alphaCommand,companionSurge,startCombo,useMainCommand,splitCompanionHarm,reserveDragon} from './tamer_commands.mjs';
import {publishCombatAction} from './typed_actions.mjs';
const here=new URL('./',import.meta.url),cache=new URL('../../../tmp/published-coverage/release/',here);
const read=(n)=>JSON.parse(zlib.gunzipSync(fs.readFileSync(new URL(n,cache))));
const world=read('world.json.gz');world.clericSet=new Set(world.clericList);world.window=[0];
const key={tamer:'base:Tamer/HelianasGuidetoMonsterHunting',leader:'Tamer/Leader/HelianasGuidetoMonsterHunting',ancient:'Wizard/Mage of Lorehold (UA)/UA2021MagesOfStrixhaven',wolf:'Ranger (Revised)/Beast Conclave/UATheRangerRevised'};
let memoryLv=-1,dataset=null;const compact=new Map(),checks=[],diffs=[];
function raw(l,k,mode=''){
 const str=l+'/'+k+'/'+mode;if(compact.has(str))return compact.get(str);
 if(memoryLv!==l){dataset=read('level-'+l+'.json.gz');memoryLv=l;}
 const family=dataset.families[k];assert(family,k);
 const ids=new Set(family.flat(2).flatMap(pair=>pair[0]));
 const rr=[...ids].map(i=>dataset.profiles[i]).filter(q=>q.publication);
 const chosen=rr.find(q=>q.mode===mode)||rr.find(q=>q.mode?.includes(mode))||rr[0];assert(chosen);
 const out=structuredClone(chosen);
 // A frozen proof may predate source delta2. Register only these actual
 // printed identifiers, at their own level, in that temporary test card.
 const all=out.publication.rules,add=(n,k,on,p={})=>{if(l>=on&&!all.some(e=>e.name===n&&e.kind===k))all.push({name:n,kind:k,level:on,...p});};
 if(k===key.leader){add('Companion Surge I','extraAction',7);add("Leader's Fortitude",'reduce',10);add('Combo','deploy',14);add('Companion Surge II','extraAction',18);}
 if(k===key.wolf){
  add("Companion's Bond",'deploy',3,{deltaTwo:k,actor:'independentInitiativeCompanion'});add('Coordinated Attack','bonusAttack',5,{deltaTwo:k});add('Storm of Claw and Fangs','bonusAttack',11,{deltaTwo:k});
 }
 compact.set(str,out);return out;
}
function actor(l,k,mode='',win=0){
 const row=structuredClone(raw(l,k,mode)),p=prepareProfiles([row],world)[0];
 return new Actor(p,world,0,win,0);
}
function fake({face=19,dieFaces=[],sumValue}={}){
 const queue=[...dieFaces];return {die(s){return queue.length?Math.min(s,queue.shift()):Math.min(s,face);},
  sum(n,s){return sumValue===undefined?n*s:sumValue;},test(dc,mod){return this.die(20)+mod>=dc;},uniform(){return .1;}};
}
function foe(hp=100,immune=[],ac=15){return {m:{name:'具名测试对象',type:'fiend',ac,hp,save:[0,0,0,0,0,0],resist:[],immune:[],condition:immune,dice:[[1,10,0]],hit:10,swings:1},hp,lossLedger:{self:0,body:0}};}
function sc(a,gap=5){
 return {party:[a],rd:[fake()],r:fake(),battleIds:[0],combatReach:gap,assigned(){},w:world,at:0};
}
const helpers=(out=[],result=1)=>({attack(d,h,ac,edge){out.push({h,ac,edge:edge??0});return result;},damage(t,v,ty){return reduceHP(t,v,ty,'body');}});
function rec(part,label,actual,expected){
 const passed=JSON.stringify(actual)===JSON.stringify(expected);checks.push([part,label,JSON.stringify(actual),JSON.stringify(expected),passed?'通过':'需修正']);
 if(!passed)diffs.push({label,actual,expected});
}
function active(a,d,name){
 a.special.summoned=true;a.special.petHP=a.p.publication.chassis.pet.hp;
 if(name)assert.equal(a.p.publication.chassis.pet.name,name);
 return encounterPets(d,{ids:[0],reach:d.combatReach},fake())[0];
}
const emptyHands={attack:attackRoll,damage:(e,n,ty)=>reduceHP(e,n,ty,'body')};
{
 const a=actor(5,key.tamer,'作战');const f=foe();const d=sc(a);encounterPets(d,{ids:[0],reach:5},fake());
 rec('召唤','未部署的树精先不攻击',finishCommandedTurn(d,0,[f],helpers()),0);
 a.bonus=false;
 rec('召唤','5级已花BA；本人用主动作召出',publishCombatAction(a,[f],true,d.rd[0],emptyHands,{round:1}),true);
 rec('召唤','5级没有Alpha，召出后自己的同伴回合只能闪避',[finishCommandedTurn(d,0,[f],helpers()),d.pets[0].dodge,a.bonus],[0,true,false]);
 a.bonus=true;const once=[];rec('召唤','下一轮BA可指挥树精且不把它的被禁施法算作第二击',[finishCommandedTurn(d,0,[f],helpers(once)),once.length,a.bonus],[12,1,false]);
}
{
 const a=actor(7,key.tamer,'作战');const f=foe();const d=sc(a,70);encounterPets(d,{ids:[0],reach:70},fake());
 a.bonus=false;
 const used=publishCombatAction(a,[f],false,d.rd[0],emptyHands,{round:1});const calls=[];
 rec('Alpha','7级用召出主动作附带指令，即使BA已占仍可攻击；出现30尺再移动30尺可用10尺藤鞭',[used,a.special.petMain,finishCommandedTurn(d,0,[f],helpers(calls)),calls.length,a.special.petMain],[true,true,12,1,false]);
 rec('Alpha','限次确实扣一次',(a.special.pubUsed??{})['lr/Alpha Strike'],1);
 const b=actor(7,key.tamer,'作战');b.bonus=false;b.special.pubUsed['lr/Alpha Strike']=Math.max(1,b.p.prime);alphaCommand(b);
 rec('Alpha','同一长休用尽之后不能免费再给指令',!!b.special.petMain,false);
 const c=actor(7,key.tamer,'作战');c.bonus=true;alphaCommand(c);
 rec('Alpha','已有普通BA即可发出指令，既有策略保留Alpha次数',!!c.special.petMain,false);
}
{
 const a=actor(7,key.tamer,'作战');const d=sc(a,71),f=foe();const p=active(a,d,'Dryad');a.special.placedPet=true;
 const loss=finishCommandedTurn(d,0,[f],helpers());rec('移动','部署30尺与移动30尺后尚距11尺；树精改用60尺荆刺而非藤鞭',[p.gap,loss],[11,10]);
 const b=actor(7,key.tamer,'侦察'),s=sc(b,90),v=foe(),hits=[];active(b,s,'Sprite');finishCommandedTurn(s,0,[v],helpers(hits));
 rec('移动','小妖精灵飞40尺后还距50尺，弓按40/160的远射劣势并作1点伤害',[s.pets[0].gap,hits[0]?.edge,v.lossLedger.body],[50,-1,1]);
 const p0=actor(7,key.tamer,'支援'),ps=sc(p0,91),v0=foe();active(p0,ps,'Pixie');
 rec('移动','小妖精飞30尺；61尺超出妖精尘60尺，保持BA和闪避',[finishCommandedTurn(ps,0,[v0],helpers()),ps.pets[0].gap,p0.bonus,ps.pets[0].dodge],[0,61,true,true]);
 p0.bonus=true;finishCommandedTurn(ps,0,[v0],helpers());
 rec('移动','下一轮再靠近才实际命中，妖精尘不立刻增加一次主人的攻击',[v0.lossLedger.body,v0.lossLedger.self,!!v0.pixiePoison],[1,0,true]);
 const pi=actor(7,key.tamer,'支援'),piDay=sc(pi,5),im=foe(10,['poisoned']);active(pi,piDay,'Pixie');finishCommandedTurn(piDay,0,[im],helpers());
 rec('状态','免疫中毒目标仍只受命中1光耀，附带中毒失效',[im.lossLedger.body,!!im.pixiePoison],[1,false]);
}
{
 const a=actor(3,key.tamer,'作战'),d=sc(a),f=foe(2);active(a,d,'Pseudodragon');
 const hit=[];const l=finishCommandedTurn(d,0,[f],helpers(hit));
 rec('归属','低级伪龙一击过杀只记实际2到部署，不把伤害再计主人',[hit.length,l,f.lossLedger.self,f.lossLedger.body],[1,2,0,2]);
 const b=actor(5,key.tamer,'作战');const d2=sc(b);active(b,d2,'Dryad');
 b.bonus=false;b.p.publication.rays=[];b.p.publication.weapon[1]={hit:0,die:1,flat:0,range:0};const ok=useMainCommand(b,foe(40),true,{round:2});
 const hp=finishCommandedTurn(d2,0,[foe()],helpers());
 rec('指令','普通主动作确实改为指挥，已占用的BA不妨碍树精行动',[ok,hp,b.special.petMain,b.bonus],[true,12,false,false]);
 const lo=actor(5,key.ancient,'warrior'),dl=sc(lo);active(lo,dl,'Ancient Companion');lo.bonus=false;
 rec('指令','衡鉴没有驯兽师的普通主动作代指挥权限',useMainCommand(lo,foe(),true,{round:2}),false);
 const independent=actor(5,key.ancient,'warrior'),di=sc(independent);active(independent,di,'Ancient Companion');independent.hp=0;independent.bonus=false;
 rec('指令','主人0HP失能但未死，古代伙伴可以自主一击',[finishCommandedTurn(di,0,[foe()],helpers()),independent.bonus],[13,false]);
 independent.dead=true;
 rec('指令','主人真正死亡后，古代伙伴不再行动',finishCommandedTurn(di,0,[foe()],helpers()),0);
 const five=actor(5,key.tamer,'作战'),fiveDay=sc(five);
 // A player can keep their initial eligible XMM pseudodragon. In this control
 // it remains the primary companion at L5 instead of rotating to the dryad.
 five.p.publication.chassis.pet={...five.p.publication.chassis.pet,name:'Pseudodragon',hit:five.p.pb+2,dice:1,die:4,flat:2,attacks:1,action:'Bite'};
 active(five,fiveDay);const two=[];finishCommandedTurn(fiveDay,0,[foe()],helpers(two));
 rec('指令','同一初始伪龙到5级才可选择原数据的两次啮咬，指令仍一次',[two.length,five.bonus],[2,false]);
}
{
 const a=actor(5,key.ancient,'warrior'),d=sc(a),f=foe(80);const p=active(a,d,'Ancient Companion');a.p.publication.chassis.transportStatue=false;
 a.special.petHP=3;p.dodge=false;
 intercept(d,f,[0],fake({dieFaces:[2,19,15],sumValue:7}));
 rec('雕像','非暴击归零时按DC5+实际伤害的体质豁免，成功退至1',a.special.petHP,1);
 intercept(d,f,[0],fake({dieFaces:[2,20],sumValue:10}));
 rec('雕像','暴击归零直接消逝，已无在场身体',[a.special.petHP,a.special.summoned],[0,false]);
 const res=publishCombatAction(a,[f],true,d.rd[0],emptyHands,{round:1});
 rec('雕像','战中普通召唤主动作不能重造古代伙伴',[res,a.special.summoned],[false,false]);
 a.publicSite={statue:false};a.rest(false,fake());rec('雕像','真正过一次短休但没有可用雕像，不会无条件复生',[a.special.petHP,a.special.summoned],[0,false]);
 a.publicSite={statue:true};a.rest(false,fake());rec('雕像','真正短休且10尺内有完整中型独立雕像，另结契回满',[a.special.petHP,a.special.summoned],[a.p.publication.chassis.pet.hp,true]);
 a.special.petHP=0;a.special.summoned=false;a.publicSite={statue:false};a.p.publication.chassis.transportStatue=false;restCompanion(a,true,{...a.special});
 rec('雕像','另一次长休也要求有实际可用雕像',[a.special.petHP,a.special.summoned],[0,false]);
 const fresh=actor(5,key.ancient,'warrior'),fd=sc(fresh);active(fresh,fd);fresh.p.publication.chassis.transportStatue=false;fresh.publicSite={statue:false};fresh.special.petHP=7;fresh.rest(false,fake());
 rec('雕像','未更换的既存活体不因普通短休丢失',[fresh.special.petHP,fresh.special.summoned],[7,true]);
}
{
 const a=actor(7,key.tamer,'作战'),d=sc(a),f=foe();
 active(a,d,'Dryad');a.special.petHP=0;a.bonus=true;finishCommandedTurn(d,0,[f],helpers());
 rec('生死','30尺可召回的濒死驯兽同伴进器皿后当即稳定',[a.special.petStable,a.special.summoned,a.bonus],[true,false,false]);
 a.rest(true,fake());rec('生死','稳定0HP的驯兽师同伴长休后回半最大值',a.special.petHP,Math.floor(a.p.publication.chassis.pet.hp/2));
 const b=actor(7,key.tamer,'作战');b.special.petDead=true;b.special.petHP=0;b.special.summoned=false;b.rest(true,fake());
 rec('生死','真正死亡的同伴不能靠休息或再召免费复活',[b.special.petDead,b.special.petHP],[true,0]);
 const c=actor(7,key.tamer,'作战');c.special.petHP=1;c.special.soulSpent=5*c.p.level-3;restCompanion(c,false);
 rec('生死','短休只剩3点魂契治疗池，真实1HP只回至4',[c.special.petHP,c.special.soulSpent],[4,5*c.p.level]);
 c.special.petHP=1;restCompanion(c,false);rec('生死','再短休不能重新填满同一个长休恢复池',c.special.petHP,1);
 const e=actor(7,key.tamer,'作战'),ed=sc(e,80);active(e,ed);e.special.petHP=0;e.bonus=false;ed.rd=[fake({face:1})];finishCommandedTurn(ed,0,[foe()],helpers());
 rec('生死','濒死同伴的自然1是两个失败',e.special.petFailures,2);
 const n=actor(7,key.tamer,'作战'),nd=sc(n);active(n,nd);n.hp=0;n.bonus=false;n.special.petHP=0;nd.rd=[fake({face:20})];const auto=[];
 finishCommandedTurn(nd,0,[foe()],helpers(auto));rec('生死','自然20从濒死恢复，主人也失能时在这个自己的回合可自主攻击',[n.special.petHP,auto.length],[1,1]);
 const knock=actor(7,key.tamer,'作战'),kd=sc(knock),[victim]=encounterPets(kd,{ids:[0],reach:5},fake());knock.special.summoned=true;knock.special.petHP=1;
 const cap=knock.p.publication.chassis.pet.hp;intercept(kd,foe(),[0],fake({dieFaces:[2,19],sumValue:1+cap}));
 restCompanion(knock,false);rec('生死','一次攻击的溢出达到该同伴完整生命上限；真正即死后无短休池治疗',[knock.special.petDead,knock.special.petHP],[true,0]);
}
{
 const a=actor(14,key.leader,'作战'),d=sc(a,5),f=foe(500);active(a,d,'Dryad');a.policy=1;
 rec('领袖','有健康树精和确切保留的初始伪龙，首轮支付主动作启动Combo',startCombo(a,{round:1,urgent:true}),true);
 let seen=[];a.policy=2;finishCommandedTurn(d,0,[f],helpers(seen));
 rec('领袖','同一个BA指挥树精一击和伪龙两击，同一已标定敌人的攻击均有优势',[seen.length,seen.map(v=>v.edge),a.bonus],[3,[1,1,1],false]);
 const r=actor(14,key.leader,'作战'),rd=sc(r);active(r,rd);r.policy=1;startCombo(r,{round:1,urgent:true});r.policy=2;
 const edges=[],fragile=foe(1),next=foe(500);finishCommandedTurn(rd,0,[fragile,next],helpers(edges));
 rec('领袖','树精先击倒被标定的1HP目标，伪龙转火后不能继承上一目标的优势',[edges.map(v=>v.edge),fragile.lossLedger.body,next.lossLedger.body],[[1,0,0],1,12]);
 for(let t=2;t<=10;t++){r.bonus=true;finishCommandedTurn(rd,0,[foe(400)],helpers());}
 rec('领袖','持续10次合法同行回合后，第二只不再活跃',r.special.reserveDragon.active,false);
 const far=actor(14,key.leader,'作战'),farDay=sc(far,200);active(far,farDay);far.policy=1;startCombo(far,{round:1,urgent:true});far.policy=2;
 finishCommandedTurn(farDay,0,[foe()],helpers());far.bonus=true;finishCommandedTurn(farDay,0,[foe()],helpers());
 rec('领袖','第二只离开主人100尺，超距后退场且保留自己的HP',[far.special.reserveDragon.active,far.special.reserveDragon.hp>0],[false,true]);
 const b=actor(14,key.leader,'作战'),bd=sc(b),ff=foe(999);active(b,bd,'Dryad');b.policy=1;startCombo(b,{round:1,urgent:true});
 const counts=[];for(let r=1;r<=3;r++){b.bonus=true;const h=[];finishCommandedTurn(bd,0,[ff],{...helpers(h),urgent:true});counts.push(h.length);}
 const bank=b.special.pubUsed;
 rec('领袖','7级提升：同时两人都在近距；三个指令回合各自的短休追加行动只能用一次',[bank['sr/companionSurge/Dryad']??0,bank['sr/companionSurge/Pseudodragon']??0,counts.reduce((sum,c)=>sum+c,0)],[1,1,12]);
 const l=actor(18,key.leader,'作战'),sp=foe(900);const q=sc(l);active(l,q);l.policy=1;startCombo(l,{round:1,urgent:true});
 for(let r=0;r<4;r++){l.bonus=true;finishCommandedTurn(q,0,[sp],{...helpers(),urgent:true});}
 rec('领袖','18级中央读法：所有同伴在本次休息间合计两次，明确另记宽读取值',l.special.pubUsed['sr/companionSurgeAll'],2);
 const live=reserveDragon(l);l.react=true;live.reaction=true;
 rec('领袖','减伤须主人和受击同伴两人的反应且见到攻击者',[splitCompanionHarm(l,live,15,true),l.react,live.reaction],[7,false,false]);
 rec('领袖','不能对下一击再用同一组反应',splitCompanionHarm(l,live,15,true),15);
 const only=actor(14,key.leader,'支援');only.special.summoned=true;only.special.petHP=50;only.policy=1;
 rec('领袖','只有小妖精的支援卡不能凭空生成第二只作战伪龙',startCombo(only,{round:1,urgent:true}),false);
 b.special.petHP=5;b.special.reserveDragon.hp=7;const reserveBefore=b.special.reserveDragon.hp;encounterPets(bd,{ids:[0],reach:30},fake());
 rec('领袖','下一场两只生命分别保留；已结束的第二身体不常驻',[b.special.petHP,b.special.reserveDragon.hp,b.special.reserveDragon.active],[5,reserveBefore,false]);
}
{
 const a=actor(5,key.wolf),d=sc(a,40),f=foe(400),[w]=encounterPets(d,{ids:[0],reach:40},fake({face:1}));
 rec('狼','独立先攻有自己的掷骰，未靠近时主人攻击不能使其隔40尺咬中',companionTurn(d,w,[f],helpers(),'coordinated'),0);
 const normal=[];companionTurn(d,w,[f],helpers(normal),'own');
 rec('狼','自身回合用40尺速度接敌并单独咬一次',[w.gap,normal.length,w.react],[5,1,true]);
 w.ownerTookAttack=true;w.canSeeOwner=false;rec('狼','看不到主人就不能协调攻击',companionTurn(d,w,[f],helpers(),'coordinated'),0);
 w.canSeeOwner=true;const off=[];companionTurn(d,w,[f],helpers(off),'coordinated');companionTurn(d,w,[f],helpers(off),'coordinated');
 rec('狼','同伴反应只换一次近战，不乘主人额外攻击次数',[off.length,w.react],[1,false]);
 a.hp=0;a.bonus=false;const independent=[];companionTurn(d,w,[f],helpers(independent),'own');const reaction=companionTurn(d,w,[f],helpers(),'coordinated');
 rec('狼','主人失能时狼自己的正常先攻仍攻击，协同反应不触发',[independent.length,reaction,w.react],[1,0,true]);
 a.away=true;a.hp=5;const absent=[];companionTurn(d,w,[f],helpers(absent),'own');rec('狼','主人暂时缺席同样保留狼自身回合',absent.length,1);
 w.hp=0;rec('狼','狼失去战斗力后两种回合都无攻击',[companionTurn(d,w,[f],helpers(),'own'),companionTurn(d,w,[f],helpers(),'coordinated')],[0,0]);
}
{
 const x=actor(14,key.tamer,'支援'),cantrip='Druidcraft',levelled='Detect Thoughts';
 assert(x.p.publication.chassis.petSpells.includes(cantrip)&&x.p.publication.chassis.petSpells.includes(levelled));
 for(const n of [cantrip,levelled]){x.prepared.add(n);x.p.publication.innateKnown=x.p.publication.innateKnown.filter(v=>v!==n);}
 x.p.publication.equipment=null;x.special.summoned=true;x.special.petDead=false;x.special.vesselHeld=true;x.special.petDistance=100;
 rec('借法','实召XMM小妖精、容器在手且恰100尺；借来戏法与环法均走自己的对应入口',[x.can(cantrip),x.can(levelled)],[['cantrip',0],['slot',2]]);
 x.special.petDistance=101;
 rec('借法','超过100尺，借来的戏法和环法一起失去入口',[x.can(cantrip),x.can(levelled)],[null,null]);
 x.special.petDistance=5;
 rec('借法','在5尺内但双手占用，不能借环法',x.can(levelled,0,{handsOccupied:true}),null);
 x.special.vesselHeld=false;rec('借法','没有持器皿，借来的零环戏法也不能施展',x.can(cantrip),null);
 x.special.vesselHeld=true;x.special.summoned=false;rec('借法','持有容器但同伴未在场，借来戏法仍无效',x.can(cantrip),null);
 const owl=actor(14,key.tamer,'作战'),spell='Detect Magic';
 // XMM Giant Owl is Large, CR 1/4. A level-14 Tamer can have this alternate
 // body after a paid vessel and actual bond. It is not a fourth member of the
 // horde fixture. Test both the borrowed and truly native same-name routes.
 owl.p.publication.chassis.petSpells=[spell];owl.p.publication.innateKnown=owl.p.publication.innateKnown.filter(n=>n!==spell);
 owl.prepared.add(spell);owl.p.ritual.delete(spell);owl.p.publication.equipment=null;owl.special.summoned=true;owl.special.vesselHeld=true;owl.special.petDistance=20;
 rec('借法','巨枭借来的侦测魔法在场可按真实仪式施展',owl.can(spell,0,{ritual:true}),['ritual',1]);
 owl.special.vesselHeld=false;
 rec('借法','借来仪式不能以仪式标记绕过手持容器',owl.can(spell,0,{ritual:true}),null);
 owl.p.publication.innateKnown.push(spell);
 rec('借法','同名法若也确实是本人已学会的驯兽师法术，空着可施法的手仍提供本人普通槽与仪式',[owl.can(spell),owl.can(spell,0,{ritual:true})],[['slot',1],['ritual',1]]);
 owl.p.publication.innateKnown=owl.p.publication.innateKnown.filter(n=>n!==spell);
 owl.p.publication.equipment={name:'Wand of Magic Detection',spell:[spell],charges:3};
 const q=owl.can(spell);rec('借法','同名独立物品仍按自身充能支付',q,['bookItem',1]);owl.pay(spell,q);
 rec('借法','施展侦测魔法的物品消耗一充，未借用同伴的施法次数',owl.special.itemChargesUsed,1);
}
{
 // The real battle loop executes the commanded body in finally{}, even if the
 // owner's onTurn consumed its action and returned early.
 const row=structuredClone(raw(5,key.tamer,'作战'));const ps=prepareProfiles([row],world);
 const d=new Day(world,[ps[0],ps[0],ps[0],ps[0]],5,0,0,'center',1234);d.publicParty=true;d.choices=Day.prototype.choices.bind(d);
 d.r=fake({face:1});d.rd=[fake({face:19}),fake(),fake(),fake()];d.party[0].special.summoned=false;d.party[0].bonus=true;const f=enemy(d,'Iron Golem');f.lossLedger={self:0,body:0};const log=[];
 battle(d,[f],{rounds:1,ids:[0],reach:5,onTurn(day,i,r,targets){
   const a=day.party[i];log.push(['主人开始',f.lossLedger.body]);const spent=publishCombatAction(a,targets,true,day.rd[i],emptyHands,{round:r});
   log.push(['召唤动作结束',spent,f.lossLedger.body]);return true;
 },enemyAction(){log.push(['敌人行动',f.lossLedger.body]);return true;}});
 rec('正常入口','真实battle次序：召唤用完主人主动作，树精在敌人前才实际致伤',log,[['主人开始',0],['召唤动作结束',true,0],['敌人行动',12]]);
 rec('正常入口','同一次召唤首轮，来源账本只计部署',[f.lossLedger.self,f.lossLedger.body],[0,12]);
}
if(process.argv.includes('--write')){
 const quote=v=>'"'+String(v).replaceAll('"','""')+'"';
 fs.writeFileSync(new URL('./companion-checks.events.csv',here),'\ufeff'+[['场合','规则控制','实际结果','原文预期','状态'],...checks].map(r=>r.map(quote).join(',')).join('\n')+'\n');
}
if(diffs.length){console.error(JSON.stringify(diffs));process.exitCode=1;}
console.log((checks.length-diffs.length)+'/'+checks.length+' companion integration controls passed');

