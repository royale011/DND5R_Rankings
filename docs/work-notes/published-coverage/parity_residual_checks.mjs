import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import {pathToFileURL,fileURLToPath} from 'node:url';
import {gunzipSync} from 'node:zlib';
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'../../../tmp/published-coverage/parity-residual');
const read=n=>JSON.parse(gunzipSync(fs.readFileSync(path.join(root,'production',n))));
const at=n=>import(pathToFileURL(path.join(root,'engine',n)).href);
const [{Day},{prepareProfiles},{bindShelves},{battle,enemy,readyCombat,reduceHP},m,{finishCommandedTurn},{encounterPets},psi]=await Promise.all([
 at('tier-adventure-days/trial/actions.mjs'),at('tier-adventure-days/trial/actors.mjs'),at('published-coverage/spell_permissions.mjs'),
 at('tier-adventure-days/trial/combat.mjs'),at('published-coverage/residual_site.mjs'),at('published-coverage/commanded_turn.mjs'),
 at('published-coverage/companions.mjs'),at('published-coverage/parity_psion.mjs')]);
const world=read('world.json.gz');world.clericSet=new Set(world.clericList);world.window=world.cards.map(()=>1);
const cache=new Map(),results=[];
function check(title,value,expected){assert.deepEqual(value,expected,title);results.push([title,value,expected]);}
function setup(form,level,mode=null,w=1){
 let data=cache.get(level);
 if(!data){const raw=read('level-'+level+'.json.gz');bindShelves(raw,world);data=[raw,prepareProfiles(raw.profiles,world)];cache.set(level,data);}
 const [raw,all]=data,get=(k,mode=null)=>{
   const ids=raw.families[k].flat(2).flatMap(q=>q[0]);const p=ids.map(i=>all[i]).find(p=>!mode||p.mode===mode);
   assert(p,'missing fixture '+[k,mode]);readyCombat(p);return p;};
 const key=Object.keys(raw.families).find(k=>k===form||k.includes('/'+form+'/')||k.startsWith('base:'+form+'/'));
 assert(key,'missing named key '+[form,level]);world.window[0]=w;
 const day=new Day(world,[get(key,mode),get('Fighter'),get('Rogue'),get('Bard')],level,0,0,'center',431887);
 const e=enemy(day,'Fire Giant');e.m={...e.m,ac:12,condition:[],immune:[],resist:[]};e.hp=300;
 day.battleIds=[0,1,2,3];day.combatReach=15;
 m.setup(day,[e],{ids:day.battleIds,rounds:3,reach:15,spacing:5});
 return {d:day,a:day.party[0],e,k:key};
}
{
 const {d,a}=setup('Painkiller',15);const b=d.party[1];
 check('重甲实有资格且达到板甲和盾的AC',a.p.ac>=20,true);
 b.hp=0;check('距离31尺不能保1HP',m.protection.rescue(d,a,b,31,{justDropped:true}),false);
 b.deafened=true;check('盟友听不见',m.protection.rescue(d,a,b,10,{justDropped:true}),false);b.deafened=false;
 check('未命中当场早已濒死的目标',m.protection.rescue(d,a,b,10,{justDropped:false}),false);
 check('直接死亡',m.protection.rescue(d,a,b,10,{justDropped:true,killedOutright:true}),false);
 check('30尺听令保1HP共同反应',m.protection.rescue(d,a,b,30,{justDropped:true}),true);
 check('真实HP和反应',[b.hp,a.react],[1,false]);a.react=true;b.hp=0;
 check('同一短休前第二次不合法',m.protection.rescue(d,a,b,30,{justDropped:true}),false);
}
{
 const {d,a,e}=setup('Sanguine Knight',15);const patient=d.party[1];patient.temp=8;patient.special.parityBloodShield={owner:a,initial:8};
 const h={damage:reduceHP};const prev=e.hp;
 check('未命中的近战不能触发',m.protection.bloodstroke(d,patient,e,h,true,false,8),0);
 check('远射命中也不能触发',m.protection.bloodstroke(d,patient,e,h,false,true,8),0);
 m.protection.bloodstroke(d,patient,e,h,true,true,8);check('具名临时生命下的已命中近战返15点',prev-e.hp,15);
 patient.temp=27;check('另一来源的临时HP替代标记',!!patient.special.parityBloodShield,false);
 e.paritySeals=new Map([[a,[10]]]);d.residualStand=[0,5,65,90];d.rd[0].die=()=>4;
 check('封印还在60尺，消耗一枚/一个反应',m.choices.haemal(d,e,{important:true}),4);
 check('转给30尺内的唯一合法盟友，掷后清空',m.choices.beforeRoll(patient,{die:()=>5}).flat,5);
 check('同一份奖励不能重复',m.choices.beforeRoll(patient,{die:()=>5}).flat,0);
}
{
 const {d,a,e}=setup('Street Saint',15);m.protection.saintField(d,a,e,10,true);
 check('Dig Deep与10尺援护的附赠已付',a.bonus,false);
 check('10尺实际BPS减半且不叠第二抗性',[m.protection.auraFactor(d,a,10,'piercing'),m.protection.auraFactor(d,a,11,'piercing'),m.protection.auraFactor(d,a,5,'radiant')],[.5,1,1]);
 a.incapacitated=true;check('来源失能不提供援护',m.protection.auraFactor(d,a,5,'piercing'),1);
}
{
 const {d,a,e}=setup('Tamer',17,'作战');const pets=encounterPets(d,{ids:[0],reach:12},d.r);
 const pet=pets[0];pet.gap=6;a.special.petDistance=10;const extra={...e};
 d.residualSite.foes=[e,extra];d.residualSite.spacing=5;
 m.protection.commandPresence(d,0,[e,extra],true,false,false);
 check('主人未发令不能启动辉煌威仪',a.special.pubUsed['lr/Magnificent Presence']||0,0);
 m.protection.commandPresence(d,0,[e,extra],true,true,false);
 check('确已发令且第二个敌人确在15尺',a.special.pubUsed['lr/Magnificent Presence'],1);
 check('近旁对手打主人有劣势；自己攻击同伴无劣势',[m.protection.presenceEdge(d,e),m.protection.presenceEdge(d,e,pet)],[true,false]);
 e.sight=false;check('看不见同伴则无效',m.protection.presenceEdge(d,e),false);
}
{
 const {d,a,e}=setup('Metamorph',15,'控场');const before=psi.energy(a);
 const mode=m.psi.mutable(d,0,{type:'cold',activate:true});
 check('真实花一枚骰、一个附赠，只选一种10级改造',[before-psi.energy(a),a.bonus,mode.name],[1,false,'Stony Epidermis']);
 check('同一形态不能临时换抗性或顺带AC',[m.psi.resist(a,'cold'),m.psi.resist(a,'fire'),m.psi.ac(a)],[true,false,0]);
 const {d:sc,a:ac}=setup('Metamorph',15,'调研');m.psi.mutable(sc,0,{gap:true,activate:true});
 check('可弯身模式只取+2AC和独有通行',m.psi.ac(ac),2);
}
{
 const {d,a,e}=setup('Psykinetic',15);const amount=psi.energy(a);d.rd[0].die=()=>5;e.m.resist=['force'];
 const h={save:()=>true,damage:reduceHP};a.temp=0;
 check('未命中原AC或自然20均不能借Shield反弹',m.psi.rebound(d,0,e,2,2,12,h)||m.psi.rebound(d,0,e,20,2,12,h),false);
 m.psi.rebound(d,0,e,12,2,12,h);check('真实DEX减半再过力场抗性且所得THP等于实伤',[amount-psi.energy(a),300-e.hp,a.temp],[1,3,3]);
}
{
 const {d,a,e}=setup('Psi Warper',15);a.used.add('Misty Step');const energy=psi.energy(a);
 const pay=a.can('Misty Step');check('原免费次数用毕才动用能量骰',pay,['psiMisty',2]);a.pay('Misty Step',pay);
 check('一次真实支付',energy-psi.energy(a),1);
 const face=m.psi.swap(d,0,e,()=>31);check('交换距离超出30尺',face,0);
}
{
 const {d,a,e}=setup('Hand of Dread',15,'拳套进攻');check('两戏法与一环法术到手',
  ['Eldritch Blast','Minor Illusion','Hex','Misty Step'].every(n=>a.prepared.has(n)),true);
 check('一份已付Hex指向实体',m.dread.mark(d,0,e,{urgent:true}),true);
 const previo=e.hp;m.dread.damage(d,0,e,1,{damage:reduceHP});check('已标记者一次真实命中附伤',e.hp<previo,true);
 const foe={...e};const old=foe.hp;m.dread.damage(d,0,foe,1,{damage:reduceHP});check('同一法术不能同时覆盖另一名敌人',foe.hp,old);
}
{
 const {d,a,e}=setup('Mystic',15,'灵能支援',2);const max=a.p.hp;a.hp=max;
 const budget=m.choices.rationPsi(a,{available:0,spend(){return false;}});check('HP代价一次完整支付',budget.spend(4),true);
 check('当前/最大同减且不能第二次',[a.hp,a.p.hp,m.choices.rationPsi(a,{available:0}).available],[max-4,max-4,0]);
 const ward=d.party[1];m.setup(d,[e],{ids:[1],rounds:1,reach:20});check('同一物理的非参试场景不激活',!!d.residualSite,false);
}
{
 const {d,a}=setup('Gunslinger',18);a.bonus=false;
 check('普通附赠用过，额外行动只能做交了Risk的机动',m.choices.maneuver(d,a,'Dodge Roll'),true);
 check('同本人回合第二个额外机动不可用',m.choices.maneuver(d,a,'Bite the Bullet'),false);
}
{
 const {d,a,e}=setup('Hellspeaker',15);d.residualStand=[0,15,45,55];const ally=d.party[1];
 m.choices.beginDeal(d,0);const deal=m.choices.beforeRoll(ally,d.r,{edge:1});check('原有优势不会多掷，熟练加值正常', [deal.edge,deal.flat],[1,a.p.pb]);
 m.choices.endRoll(ally,deal,false);const next=m.choices.beforeRoll(ally,d.r,{edge:1});
 check('交易失败的下次劣势即使有其他优势仍成立',next.forced,true);
}
fs.writeFileSync(path.join(root,'controls.json'),JSON.stringify(results));console.log(results.length,'source-qualified residual controls');
