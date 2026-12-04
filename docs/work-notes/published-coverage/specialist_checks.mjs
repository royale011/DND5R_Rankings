import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {gunzipSync} from 'node:zlib';
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'../../../tmp/published-coverage/specialist-actions');
const use=name=>import(pathToFileURL(path.join(root,'engine',name)).href);
const read=name=>JSON.parse(gunzipSync(fs.readFileSync(path.join(root,'production',name))));
const [{Day},{prepareProfiles},{battle,enemy,readyCombat,reduceHP},{bindShelves},{finishCommandedTurn},{restPublished},ss,kk,{barbsFace}]=await Promise.all([
  use('tier-adventure-days/trial/actions.mjs'),use('tier-adventure-days/trial/actors.mjs'),use('tier-adventure-days/trial/combat.mjs'),
  use('published-coverage/spell_permissions.mjs'),use('published-coverage/commanded_turn.mjs'),use('published-coverage/typed_actions.mjs'),
  use('published-coverage/specialist_site.mjs'),use('published-coverage/parity_kindred.mjs'),use('tier-adventure-days/trial/barbs.mjs')]);
const world=read('world.json.gz');world.clericSet=new Set(world.clericList);
world.window=world.cards.map(c=>c.briefing==='可过夜准备'?3:c.briefing==='事前简报'?1:0);
const sets=new Map(),rows=[],sp='Tamer/Splicer/HelianasGuidetoMonsterHunting',pa='Apothecary/Pathogenist/GuideDrakkenheim';
function test(name,actual,expected){assert.deepEqual(actual,expected,name);rows.push([name,actual,expected]);}
function deck(level){
 if(sets.has(level))return sets.get(level);
 const raw=read('level-'+level+'.json.gz');bindShelves(raw,world);
 const pp=prepareProfiles(raw.profiles,world);const out={raw,pp};sets.set(level,out);return out;
}
function make(k,lv,mode,w=1){
 const {raw,pp}=deck(lv);const id=k=>{const at=Object.values(raw.families[k]).flat(2).flatMap(x=>x[0]);return [...new Set(at.flat(Infinity))];};
 const get=(k,mode)=>{const p=id(k).map(ix=>pp[ix]).find(p=>p&&(!mode||p.mode===mode));if(!p)throw Error('missing '+[k,lv,mode]);readyCombat(p);return p;};
 world.window[0]=w;return new Day(world,[get(k,mode),get('Fighter'),get('Rogue'),get('Bard')],lv,0,0,'center',65853);
}
function foe(d,name='Goblin',x=40){const e=enemy(d,name);e.windowX=x;e.hp=200;e.m={...e.m,hp:200,ac:10,save:[0,0,0,0,0,0],immune:[],resist:[],condition:[]};return e;}
function handlers(d,pass=false){return {damage:reduceHP,bodyDamage:(e,n,type)=>reduceHP(e,n,type,'body'),
 save:()=>pass,partySave:()=>pass,check:()=>pass,estimate:()=>0};}
function encounter(d,enemies,reach=40){d.party.forEach(a=>{a.slotTurn=false;a.bonus=true;});
 d.battleIds=[0,1,2,3];d.combatReach=reach;ss.setup(d,enemies,{ids:d.battleIds,rounds:3,reach,spacing:5});}
function setDie(d,n){d.rd[0].sum=(c,s)=>c*Math.min(n,s);d.rd[0].die=s=>Math.min(n,s);}
{
 const day=make(sp,7,'侦察'),a=day.party[0],p=a.p.publication.chassis.pet,targets=[foe(day),foe(day),foe(day)];
 encounter(day,targets);day.specialistPositions=[0,0,0,0];setDie(day,10);
 const victim=targets[0];victim.m.immune=['radiant'];
 const h=handlers(day),small={range:5,n:1,die:4,flat:0};
 const noAction=()=>ss.splicer.choose(day,0,targets,p,5,small);
 a.special.summoned=false;test('召回态没在场',noAction(),null);
 a.special.summoned=true;a.special.petHP=0;test('真实HP归零',noAction(),null);
 a.special.petHP=p.hp;
 test('射程外',ss.splicer.choose(day,0,targets,p,11,small),null);
 a.bonus=false;
 const petHandlers={attack:()=>1,damage:h.bodyDamage,specialist:h};
 day.pets=[{kind:'tamer',owner:0,gap:5}];
 test('附赠已用且没付主动作指令，同伴不能另打',finishCommandedTurn(day,0,targets,petHandlers),0);
 a.bonus=true;
 const before=targets.map(e=>e.hp);finishCommandedTurn(day,0,targets,petHandlers);
 test('一项同伴动作只结一次2d10，光耀免疫不扣HP',targets.map((e,i)=>before[i]-e.hp),[0,20,20]);
 test('失败盲目、下一次敌方回合末解除',targets[1].specialistBlind,true);ss.splicer.endBlind(targets[1]);
 test('解除后',ss.splicer.badAttack(targets[1]),false);
 test('7级每休一次、指令后没有第二附赠',[a.special.pubUsed['sr/Splicer/'+p.name],a.bonus],[1,false]);
 test('次数已用尽',noAction(),null);restPublished(a);test('合法过完短休',!!noAction(),true);
 day.specialistPositions=[35,35,35,35];test('球会误伤真实盟友，净收益不足时放弃',noAction(),null);
}
{
 const day=make(sp,18,'作战'),a=day.party[0],p=a.p.publication.chassis.pet,targets=[foe(day),foe(day),foe(day)];
 encounter(day,targets);day.specialistPositions=[0,0,0,0];setDie(day,8);
 const q=()=>ss.splicer.choose(day,0,targets,p,15,{range:5,n:1,die:4,flat:0});
 targets[0].concentrating=true;ss.splicer.use(day,0,p,q(),handlers(day));
 test('INT失败直接终止原已在维持的专注',targets[0].concentrating,false);
 ss.splicer.use(day,0,p,q(),handlers(day,true));
 test('18级同一真实同伴恰好两次，不分享主人动作',a.special.pubUsed['sr/Splicer/'+p.name],2);
 test('成功半伤且无第三次',[targets[1].hp,q()],[164,null]);
}
{
 const day=make(sp,18,'支援'),a=day.party[0],p=a.p.publication.chassis.pet,targets=[foe(day),foe(day)];
 encounter(day,targets);setDie(day,4);day.specialistPositions=[0,0,0,0];
 const q=ss.splicer.choose(day,0,targets,p,5,{range:5,n:0,die:1,flat:0}),h=handlers(day);
 ss.splicer.use(day,0,p,q,h);test('毒网放置时未到受网者自己的回合',targets[0].hp,200);
 day.specialistSite.pursuit=true;
 test('进入表面后真正束缚，挣脱占敌方主动作',ss.splicer.webStart(day,targets[0],h),true);
 test('第一次失败只记一份2d4',targets[0].hp,192);
 ss.splicer.webStart(day,targets[0],handlers(day,true));
 test('下次开始付一份2d4，本次STR胜出后释放',[targets[0].hp,!!targets[0].specialistWeb],[184,false]);
 const untouched=targets[1];untouched.airborne=true;ss.splicer.webStart(day,untouched,h);
 test('不接触表面的飞行生物',untouched.hp,200);
}
function apply(name,lv,mode,party,distance,pass=false){
 const day=make(pa,lv,mode),a=day.party[0],q=Array.from({length:party},()=>foe(day));encounter(day,q,distance);
 const pay=a.can(name);assert.ok(pay&&a.prepared.has(name));setDie(day,6);
 const noConc=name==='Infect',h=handlers(day,pass);
 ss.disease.cast(day,0,{name,pay,group:q.slice(0,name==='Pestilence'?3:1),incubation:noConc},h);
 return {day,a,q,h,pay};
}
{
 const {day,a,q,pay}=apply('Infect',15,'远征',1,60);const e=q[0];e.lossLedger={self:0,body:0};
 test('原卡最高实际五环、真实扣槽和回合只施放一环位法',[pay,a.slotTurn,a.p.slots[4]-a.slots[4]],[['slot',5],true,1]);
 test('施放当下未造成HP损失，Incubation每休仅一次',[e.hp,a.special.pubUsed['sr/Insidious Incubation'],a.con],[200,1,'']);
 let last=e.hp;reduceHP(e,6,'piercing');test('本人或同队实际穿刺翻倍',last-e.hp,12);
 last=e.hp;reduceHP(e,6,'radiant');test('光耀不翻倍',last-e.hp,6);
 e.m.immune=['piercing'];last=e.hp;reduceHP(e,6,'piercing');test('免疫不会被易伤穿透',last-e.hp,0);
 e.m.immune=[];ss.disease.enemyStart(day,e,handlers(day));test('实际五环Infect只掷3d12',[last-e.hp], [18]);
 for(let i=0;i<3;i++){day.at++;ss.disease.enemyStart(day,e,handlers(day,true));}
 test('三次成败分别记，第三次成功后结束易伤',ss.disease.physicalFactor(e,'slashing',1),1);
}
{
 const {day,a,q}=apply('Pestilence',18,'压制',3,65);const h=handlers(day);
 test('三个合格目标只有一个获得两种症状',q.map(e=>ss.disease.physicalFactor(e,'slashing',1)),[2,1,1]);
 q[0].m.resist=['slashing','fire'];test('18级实际同步Lesions去抗后物理翻倍',ss.disease.physicalFactor(q[0],'slashing',.5),2);
 test('混合流星只将钝击一半翻倍，火焰可受去抗影响',ss.disease.physicalFactor(q[0],'meteor',.75),1.5);
 const prior=a.con;a.con='';test('失去本人维持后清症状',ss.disease.physicalFactor(q[0],'slashing',.5),.5);a.con=prior;
 ss.disease.enemyStart(day,q[1],h);test('移动时钟上实际未过CON才有一层力竭',ss.disease.dicePenalty(q[1]),2);
}
{
 const {day,a,q}=apply('Blood Worm',18,'远征',1,25);const e=q[0],ally=day.party[1];ally.hp=Math.max(1,ally.p.hp-40);
 const before=ally.hp;ss.disease.wormHit(day,1,e,ally,handlers(day));let hp=e.hp;
 test('五环载体真实武器命中后5d6坏死并治疗命中者', [200-hp,ally.hp-before],[30,30]);
 ss.disease.wormHit(day,1,e,ally,handlers(day));test('同一回合第二击没有第二包',e.hp,hp);
 day.at++;ss.disease.wormHit(day,1,e,ally,handlers(day,true));test('下一回合首次命中可触发；CON一过便清去易伤', [hp-e.hp,ss.disease.physicalFactor(e,'slashing',1)],[30,1]);
 const none=make(pa,18,'临床').party[0];test('临床学派固定四个症状不含Dystrophy',ss.disease.enrolled(none),false);
}
{
 const day=make(pa,18,'远征'),a=day.party[0],e=foe(day);encounter(day,[e],61);
 const h=handlers(day),only=new Set(a.prepared);a.prepared=new Set(['Infect']);
 test('真实准备也超过60尺，不能施放Infect',ss.disease.choose(day,0,[e],false,{round:1,urgent:true},null,h),null);
 a.prepared=new Set();day.combatReach=5;test('未准备且不能靠看到对手补选',ss.disease.choose(day,0,[e],true,{round:1,urgent:true},null,h),null);
 a.prepared=only;a.slots.fill(0);test('无可付环位',ss.disease.choose(day,0,[e],true,{round:1,urgent:true},null,h),null);
}
{
 const raw=deck(15).raw;const k=Object.keys(raw.families).find(x=>x.startsWith('base:Kindred/'));
 const d=make(k,15),a=d.party[0];requireBeast();
 function requireBeast(){
   a.bonus=true;const opened=kk.beginBeast(a);assert.ok(opened);
   const faces=[2,16,5,17,3,18];const die={die(){return faces.shift();}};
   test('同一Beast期限的攻击、技能、豁免三次均有优势',[barbsFace(a,die),barbsFace(a,die),barbsFace(a,die)],[16,17,18]);
   a.round();test('下一次本人的回合开始到期',kk.beastAdvantage(a),false);
 }
}
fs.writeFileSync(path.join(root,'controls.json'),JSON.stringify(rows));
console.log(rows.length,'printed specialist-positive and negative controls');
