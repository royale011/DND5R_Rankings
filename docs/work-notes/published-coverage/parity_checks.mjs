/* Source and negative controls on real prepared expansion cards. */
import fs from 'node:fs';
import zlib from 'node:zlib';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {Day} from '../tier-adventure-days/trial/actions.mjs';
import {Actor,prepareProfiles,commoner} from '../tier-adventure-days/trial/actors.mjs';
import {readyCombat,reduceHP,attackRoll,battle} from '../tier-adventure-days/trial/combat.mjs';
import {fieldControl} from './parity_field_control.mjs';
import * as pa from './parity_actions.mjs';
import {left,feature} from './parity_pool.mjs';
const here=path.dirname(fileURLToPath(import.meta.url)),temp=path.resolve(here,'../../../tmp/published-coverage/parity-controls');
const read=n=>JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(temp,n))));
const world=read('world.json.gz');world.clericSet=new Set(world.clericList);world.window=Array(25).fill(0);
const records=read('profiles.json.gz'),tests=[];
function card(k,l,mode=null,stock='无相关配发'){
 const row=records.find(([code,level,form,gear])=>(code===k||code.startsWith(k))&&level===l&&(!mode||form===mode)&&stock===gear);
 if(!row)throw Error([k,l,mode,stock]);const p=prepareProfiles([row[4]],world)[0];readyCombat(p);return p;
}
function scene(key,l,mode,stock){
 const p=card(key,l,mode,stock),helpers=['Guard','Guide','Guide'].map(job=>commoner(p,job));
 for(const b of helpers){delete b.publication;readyCombat(b);}
 const d=new Day(world,[p,...helpers],l,0,1,'center',98765);
 d.battleIds=[0,1,2,3];d.combatReach=5;d.at=1;return d;
}
function dice(face=6){return {die:s=>Math.min(face,s),sum:(n,s)=>n*Math.min(face,s),test:(dc,mod)=>Math.min(20,face)+mod>=dc,uniform:()=>.3};}
function foe(opt={}){const m={name:'Test adversary',type:'humanoid',ac:15,hp:300,cr:12,save:[2,2,2,2,2,2],resist:[],immune:[],condition:[],size:['M'],dice:[[1,8,2]],hit:8,swings:1,...opt};
 return {m,hp:m.hp,lr:0,sight:true,stopped:0,lossLedger:{self:0,body:0}};}
function begin(d,fs=[foe()],round=1){
 d.at=round;pa.bind(d,fs,d.battleIds,{newEncounter:true,rounds:3,spacing:5,urgent:true});
 pa.beginTurn(d,0,round,fs,{urgent:true});d.party[0].round();pa.actorReady(d,0,fs,{urgent:true});return fs;
}
function check(group,title,actual,wanted){
 let yes=JSON.stringify(actual)===JSON.stringify(wanted);tests.push([group,title,JSON.stringify(actual),JSON.stringify(wanted),yes]);if(!yes)console.log(group,title,actual,wanted);
}
const h={attack:()=>1,save:()=>false,damage:reduceHP,estimate:()=>3};
{
 const d=scene('base:Pugilist',17,'拳套进攻','护卫物资'),a=d.party[0],e=foe(),b=a.p.publication.weapon[1];
 check('Pugilist','17+完整Fisticuffs骰',[b.dice,b.die],[2,6]);
 check('Pugilist','拳套为本人，未取得犬项圈',[b.pugilistWeapon,a.p.publication.equipment?.holder||'self'],[true,'self']);
 a.bonus=true;let hold=pa.pug.attackStart(a,b,{hit:12,ac:15});check('Pugilist','掷骰前先付1',a.special.pubUsed.moxie,1);
 check('Pugilist','命中退回',[pa.pug.attackOutcome(a,hold,1),a.special.pubUsed.moxie],[true,0]);
 hold=pa.pug.attackStart(a,b,{hit:12,ac:15});check('Pugilist','落空消耗',[pa.pug.attackOutcome(a,hold,0),a.special.pubUsed.moxie],[false,1]);
 const u=pa.pug.unarmed(a);check('Pugilist','附赠徒手没有命名武器加值',[u.hit,u.dice,u.die],[a.p.pb+a.p.stat[0],2,6]);
 check('Pugilist','徒手已经满骰，[2d6]暴击是24',pa.pug.rolledWeapon(a,u,dice(1),4,6,true),24);
 const dog=scene('Pugilist/Dog and Hound',17,'犬伴进攻','护卫物资').party[0];check('Pugilist','尖刺项圈穿在犬身上',[dog.p.publication.equipment.holder,dog.p.publication.parity.hound.hit>dog.p.pb+dog.p.stat[2]],[ 'hound',true ]);
 const a0=scene('base:Pugilist',17,'徒手守位').party[0];a0.special.pubUsed.moxie=5;a0.hp=Math.floor(a0.p.hp/3);
 pa.pug.injured(a0,a0.hp+5,5);check('Pugilist','苦战后反应回复气概与临时生命',[a0.react,a0.special.pubUsed.moxie,a0.temp],[false,0,68]);
 const st=scene('Pugilist/Piss and Vinegar',17,'徒手守位'),x=foe();begin(st,[x]);const w=pa.pug.unarmed(st.party[0]);
 check('Pugilist','Sucker Punch一次三倍，其余命中正常',[pa.pug.criticalCount(st,0,x,w,1),pa.pug.criticalCount(st,0,x,w,1)],[3,1]);
}
{
 const d=scene('base:Blood Hunter',10,'int/弓'),a=d.party[0],e=foe();d.rd[0]=dice(3);begin(d,[e]);
 const bow=a.p.publication.weapon[0],blade=a.p.publication.weapon[1];const hp=a.hp;
 check('Blood Hunter','弓线主武器+2命中和增强速度',[bow.name,bow.hit,a.p.speed,bow.primary,blade.primary],['Longbow',a.p.pb+a.p.stat[1]+2,35,true,false]);
 pa.bh.weaponRite(a,bow,false,d.rd[0],d);check('Blood Hunter','只对实际持用的弓开血祭',[hp-a.hp,a.bonus,pa.bh.activeRite(a,bow),pa.bh.activeRite(a,blade)],[3,false,'fire',null]);
 pa.bh.brand(a,e,bow,1);const before=e.hp;pa.bh.brandedDamage(d,e,0,5,reduceHP);
 check('Blood Hunter','本人受伤烙印反噬',before-e.hp,Math.max(1,a.p.prime));
 const g=scene('Blood Hunter/Order of the Ghostslayer',13,'int/弓'),hunter=g.party[0],undead=foe({type:'undead'});g.rd[0]=dice(2);begin(g,[undead]);
 const gw=hunter.p.publication.weapon[0];pa.bh.weaponRite(hunter,gw,false,g.rd[0],g);
 check('Blood Hunter','黎明对亡灵、11级再加一颗',[pa.bh.damage(hunter,undead,gw,1,g.rd[0],g)[0],hunter.p.publication.chassis.maledict],[[6,'radiant'],4]);
 const q=scene('base:Blood Hunter',10,'int/剑盾'),j=q.party[0];j.hp=1;
 check('Blood Hunter','无血目标放大代价不能忽略',pa.bh.curse(j,'Binding',foe({type:'construct'}),q,{action:'bonus'}),false);
}
{
 const d=scene('base:Illrigger',20,'魔刃'),a=d.party[0],e=foe();d.rd[0]=dice(3);begin(d,[e]);
 check('Illrigger','Lies指定长剑',[a.p.publication.weapon[1].name,a.p.publication.weapon[1].hit],['Longsword',a.p.pb+a.p.stat[5]]);
 check('Illrigger','本人一回合只贴一次',[pa.ill.mark(d,0,e,'weapon'),pa.ill.mark(d,0,e,'weapon')],[true,false]);
 d.parityActor=1;d.parityTurn='ally';const before=e.hp;reduceHP(e,5,'force');
 check('Illrigger','队友真实伤害烧印、无行动也无连环', [before-e.hp,pa.ill.amount(a,e),a.special.pubUsed.seals],[5+4*3,0,1]);
 check('Illrigger','不能在队友回合再贴',pa.ill.mark(d,0,e,'weapon'),false);
 const v=scene('base:Illrigger',20,'魔刃'),o=v.party[0],targets=[foe(),foe(),foe()];begin(v,targets);v.rd[0]=dice(7);
 check('Illrigger','可见三敌的单次Hellstorm',[pa.ill.startMain(v,0,targets,false,h,{urgent:true}),targets.map(e=>300-e.hp),o.used.has('parity/hellstorm')],[true,[70,70,70],true]);
 const pay=pa.ill.healChoice(a,5,18,true,true,dice(4),0),initial=a.hp+a.temp;check('Illrigger','导管须接触且花本人体力',[pa.ill.healChoice(a,10,18,true,true,dice(4),0),pay.run(),initial-a.hp-a.temp],[null,4,4]);
}
{
 const d=scene('base:Psion',17,'调研'),a=d.party[0],e=foe();d.rd[0]=dice(4);
 check('Psion','旧模式被删除',a.p.publication.rules.some(r=>['Attack Mode','Defense Mode'].includes(r.name)),false);
 check('Psion','九环固定一项与六种合法训法',[a.p.publication.parity.ninth,a.prepared.has('Power Word Heal'),a.p.publication.parity.disciplines.length],['Power Word Kill',false,6]);
 const original=pa.psi.energy(a);
 pa.psi.declareSkill(d,0,'Investigation',{action:'Study'});const success=pa.psi.skill(d,0,'Investigation',13,16);
 check('Psion','研习骰使失败变成功才扣',[success,pa.psi.energy(a)],[17,original-1]);
 d.at++;pa.psi.declareSkill(d,0,'Investigation',{action:'Study'});pa.psi.skill(d,0,'Investigation',8,16);
 check('Psion','没有救成功则不花',pa.psi.energy(a),original-1);
 a.special.pubUsed.psionicEnergy=5;check('Psion','不足一整分钟不冥想',pa.psi.restoration(a,{minutes:0}),false);
 check('Psion','真实一分钟每日冥想一次',[pa.psi.restoration(a,{minutes:1}),pa.psi.restoration(a,{minutes:1}),a.special.pubUsed.psionicEnergy],[true,false,0]);
 const c=scene('base:Psion',17,'控场'),p=c.party[0];check('Foresight','警报来不及支付一分钟',pa.psi.brief(c,0,0),false);
 check('Foresight','触及队友并实际支付9环',[pa.psi.brief(c,0,1,1,{gather:true}),p.slots[8],pa.psi.hasForesight(c.party[1],c)],[true,0,true]);
 p.slots[8]=1;p.round();c.at++;pa.psi.brief(c,0,1,2,{gather:true});check('Foresight','再施放终止前一名受益',[pa.psi.hasForesight(c.party[1],c),pa.psi.hasForesight(c.party[2],c)],[false,true]);
 c.hours=8;check('Foresight','八小时结束',pa.psi.hasForesight(c.party[2],c),false);
}
const solar=(daywalker,protectedBefore,startingHP=40)=>{
 const d=scene('base:Pugilist',17),a=d.party[0];a.p={...a.p,cls:'Kindred',publication:{...a.p.publication,chassis:{blood:10},parity:{family:'kindred',feats:daywalker?['Daywalker']:[]}}};
 a.hp=startingHP;a.temp=0;a.round();if(protectedBefore)pa.kindred.endureRadiance(a);
 return pa.kindred.startSunlight(a,dice(),{directSunlight:true,turnId:'first'});
};
check('Kindred','普通日照5再易伤',solar(false,false).hp,10);
check('Kindred','Daywalker先减2再易伤',solar(true,false).hp,6);
check('Kindred','已花血点去光耀易伤',solar(true,true).hp,3);
check('Kindred','光耀致零当场死亡',solar(false,false,8).dead,true);
{
 const d=scene('base:Psion',17,'杀伤'),a=d.party[0],e=foe(),harness={save:(day,mod,dc,opt={})=>{opt.onResolved?.(1,mod,dc);return false;},roll:()=>20};
 const base=pa.psi.energy(a);
 const moved=fieldControl(d,e.m,40,{...harness,turn:0,stationary:false});
 check('岗位7','无能量支出的5尺念动推动能阻路',[moved.stopped,a.bonus,pa.psi.energy(a)],[true,false,base]);
 a.round();
 const stationary=fieldControl(d,e.m,15,{...harness,turn:1,stationary:true,resist:()=>false});
 check('岗位7','同一念动推动不足以阻断原地操作',stationary.stopped,false);
 const f=scene('Blood Hunter/Order of the Lycan',20,'int/弓');
 const ctx={stationary:true,turn:0,mainAvailable:true,roll:()=>10,save:(_d,mod,dc,opt)=>{opt.onResolved(dc-mod-4,mod,dc);return false;},resist:()=>false};
 check('岗位7','血嚎只失败4仍只是恐惧',fieldControl(f,foe().m,20,ctx).stopped,false);
 const late=scene('Blood Hunter/Order of the Lycan',20,'int/弓');
 const stronger={...ctx,save:(_d,mod,dc,opt)=>{opt.onResolved(dc-mod-5,mod,dc);return false;}};
 check('岗位7','失败5才震慑',fieldControl(late,foe().m,20,stronger).stopped,true);
 const leg=scene('Blood Hunter/Order of the Lycan',20,'int/弓');let remaining=1;
 check('岗位7','确实耗掉一抗，首轮仍未阻止',[fieldControl(leg,foe().m,20,{...stronger,resist:()=>remaining--===1}).stopped,remaining],[false,0]);
 const f2=scene('base:Illrigger',13,'魔刃');check('岗位7','无具名失能手段的本职不能仅烧印阻断原地操作',fieldControl(f2,foe().m,10,ctx).stopped,false);
}
{
 const d=scene('Pugilist/Dog and Hound',17,'犬伴进攻','护卫物资'),a=d.party[0],e=foe();
 const dog=pa.hound.start(d,0,70);d.at=1;pa.beginTurn(d,0,1,[e],{});a.round();pa.actorReady(d,0,[e]);
 check('犬伴','70尺起点40尺移动仍够不到协同',[dog.gap,pa.hound.assist(a,e)],[30,false]);
 d.at=2;pa.beginTurn(d,0,2,[e],{});a.round();pa.actorReady(d,0,[e]);
 check('犬伴','到了5尺只借一次真实反应',[dog.gap,pa.hound.assist(a,e),pa.hound.assist(a,e)],[5,true,false]);
 check('犬伴','暴击的协同3d4变6d4，满骰24',pa.hound.coordinated(dice(1),2,true),24);
 const raw=e.hp;pa.hound.bite(d,0,e,{attack:()=>1,damage:reduceHP,save:()=>true});const after=e.hp;
 check('犬伴','独立犬牙实扣部署生命且同一行动不能再咬',[after<raw,e.lossLedger.body===raw-after,pa.hound.bite(d,0,e,h)],[true,true,null]);
}
{
 const a=scene('Pugilist/Street Saint',17).party[0];a.bonus=true;
 const pay=pa.pug.healChoice(a,5,15,true,0);const hp=pay.run();a.bonus=true;
 check('Street Saint','圣疗池实际减少，远端不能借触及',[hp,a.special.pubUsed['lr/saintHands'],pa.pug.healChoice(a,10,10,true,0)],[15,15,null]);
 const d=scene('Illrigger/Sanguine Knight',17);let m=pa.ill.healChoice(d.party[0],25,30,true,true,dice(),0);
 m.run();check('Sanguine Knight','群疗与Vitalize共用Invoke Hell',[d.party[0].special.pubUsed['sr/invokeHell'],pa.ill.vitalize(d,[0],0,20,'Stealth')],[1,0]);
}
{
 const data=JSON.parse(zlib.gunzipSync(fs.readFileSync(path.resolve(temp,'../production/level-20.json.gz'))));
 const raw=data.profiles.find(p=>p.cls!=='Psion'&&p.known.includes('Foresight')&&p.slots[8]>0);
 const p=prepareProfiles([raw],world)[0];readyCombat(p);
 const d=new Day(world,[p,p,p,p],20,0,1,'center',58102);
 check('Foresight','其他职业实际准备亦可施放，只花其自己的九环',[pa.psi.brief(d,0,1,1,{gather:true}),d.party[0].slots[8],pa.psi.hasForesight(d.party[1],d)],[true,0,true]);
}
fs.writeFileSync(path.join(temp,'checks.json'),JSON.stringify(tests));
console.log(tests.filter(x=>x[4]).length+'/'+tests.length+' printed rule controls');if(tests.some(x=>!x[4]))process.exitCode=1;
