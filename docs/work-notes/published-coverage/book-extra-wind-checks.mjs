import assert from 'node:assert/strict';
import fs from 'node:fs';
import zlib from 'node:zlib';
import {Actor,prepareProfiles} from '../tier-adventure-days/trial/actors.mjs';
import {betterArea,summerReady,summerPlan,summerCast,geometrySignature} from './book-extra-wind.mjs';
const logs=[],S='Summer Winds',records=[];
function rec(label,got,expected){assert.deepEqual(got,expected,label);records.push([label,JSON.stringify(got),JSON.stringify(expected)]);}
function actor(patch={}){
 const {scope='CrookedMoon24',books=[scope],prepared=true,named=[],domain=[],copy=null,slot=3}=patch;
 return {p:{short:'',hp:50,dc:16,publication:{source:scope,books,namedGrants:named,clericDomain:domain}},
 prepared:new Set(prepared?[S]:[]),w:{spells:{[S]:{level:2}}},special:{},hp:35,dead:false,
 slot,copy,used:0,can(n,min){
   if(this.dead||this.rageOn||n!==S)return null;
   if(this.prepared.has(n)&&this.slot>=min)return ['slot',this.slot];
   if(this.copy&&min<=2&&!this.used)return [this.copy,2];
   return null;
 },pay(n,q){if(q[0]==='slot')this.slot=0;else this.used++;logs.push(q.join('/'));}};
}
const unit=(x,y=0,more={})=>({x,y,ally:true,target:{hp:0,p:{hp:30},dead:false},...more});
const top={sum(n,f){return n*f;}},small={sum(n){return n;}};
{
 const a=actor(),front=unit(10),other=unit(12,1),back=unit(-10),far=unit(16),full=unit(11),corpse=unit(7),neutral=unit(10,0,{ally:false});
 full.target.hp=30;corpse.target.dead=true;const caster={x:0,y:0,target:a,ally:true};
 const undead={x:11,y:0,hostile:true,creatureType:'undead',target:{hp:30},save(){return true;},take(n){this.target.hp-=n;return n;}};
 const demon={...undead,creatureType:'fiend',target:{hp:30}};
 const plan=summerPlan(a,[front,other,back,far,full,corpse,neutral,caster],0,true,{enemies:[undead,demon]});
 rec('同向两名伤者，反向、16尺、阵亡、中立及施术者均排除',plan.patients.length,2);
 rec('同一锥只伤敌对不死',plan.enemies.length,1);
 const val=summerCast(a,plan,top);
 rec('3环4d6共享实疗，敌对不死成功豁免半伤',[val.healed,val.damage,front.target.hp,other.target.hp,back.target.hp,a.hp,undead.target.hp,demon.target.hp],[48,12,24,24,0,35,18,30]);
 rec('治疗和伤害合用一次法术位',a.slot,0);
 const rightAndLeft=geometrySignature([unit(-8),unit(8)],0);rec('轴线两侧不能都算同一锥',rightAndLeft.includes('11'),false);
 const friendlyUndead=unit(10,0,{creatureType:'undead'});const ua=actor({slot:2});
 rec('友方不死仍为盟友',summerCast(ua,summerPlan(ua,[friendlyUndead],0),top).healed,12);
}
{
 const a=actor({scope:'UAWizardRevisited',books:['UAWizardRevisited'],named:[S],slot:4}),b=actor({scope:'UAWizardRevisited',books:['UAWizardRevisited'],named:[S],prepared:false,copy:'wish'});
 rec('神圣奇术仅具名取得并已准备，四环实付能升至6d6',summerPlan(a,[unit(10)],0).dice,6);
 rec('仅具名未备的来源不能自动开整本书供复制',summerReady(b),false);
}
for(const type of ['intervention','wish','wishArcanum','grand']){
 const a=actor({prepared:false,copy:type,slot:9}),wind=summerPlan(a,[unit(10)],0);
 rec(type+' 使用者真的开放此书时，复制保持二环、2d6及高资源费用',[wind.pay[0],wind.rank,wind.dice,wind.price],[type,2,2,type==='intervention'?6:10]);
 const val=summerCast(a,wind,small);rec(type+' 只花特殊使用资格一次，不花本来不存在的二环位',[a.used,a.slot,val.healed],[1,9,2]);
 rec(type+' 用尽不能接着复制',summerReady(a),false);
 const wrong=actor({scope:'Other',books:['Other'],prepared:false,copy:type});rec(type+' 外书施术者不获许可',summerReady(wrong),false);
}
{
 const a=actor({prepared:false,copy:'wish'}),w=summerPlan(a,[unit(10)],0);
 rec('同实疗优先较低价格的普通群疗',betterArea({name:'other',value:w.value,price:3},w).name,'other');
 rec('即使有法术/权限，锁住主动作时仍不可施展',summerPlan(a,[unit(10)],0,false),null);
}
// Use the actual project Actor.can/pay for the three high-impact permission
// boundaries. The name metadata here is restricted to the one printed spell;
// profile choices/slots/book and possible Wish come from real frozen sheets.
if(process.argv.includes('--actual')){
 const gz=n=>JSON.parse(zlib.gunzipSync(fs.readFileSync(new URL('../../../tmp/published-coverage/release/'+n,import.meta.url))));
 const world=gz('world.json.gz'),print={...world.spells[S],source:'CrookedMoon24',cleric:true};
 world.spells[S]={...print,permissionBooks:{CrookedMoon24:print},officialBase:false};world.clericSet=new Set(world.clericList);world.window=[0];
 const raw=gz('level-17.json.gz'),ps=prepareProfiles(raw.profiles,world);
 function selected(key,find=()=>true){
  const ids=raw.families[key].flat(2).flatMap(pair=>pair[0]);
  return ids.map(i=>ps[i]).find(find);
 }
 function fresh(p,books,names){
  const copy={...p,plans:new Map(),fieldPlans:new Map(),publication:{...p.publication,books,namedGrants:names}};
  return new Actor(copy,world,0,0,0);
 }
 const wizard=selected('Wizard/Theurgy/Harvest Domain/CrookedMoon24',p=>p.longBook?.includes(S));
 assert(wizard);const th=fresh(wizard,['UAWizardRevisited'],[S]);th.prepared=new Set([S]);
 rec('真实Actor：法术书已收录、只具名许可且确有准备的神圣奇术可花普通槽',summerPlan(th,[unit(10)],0)?.pay[0],'slot');
 const cleric=selected('Cleric/Harvest Domain/CrookedMoon24');assert(cleric);
 const di=fresh(cleric,['CrookedMoon24'],[]);di.prepared=new Set();di.di=true;
 const used=summerPlan(di,[unit(10)],0);rec('真实Actor：未准备的合法牧师使用神圣干预，固定2环',used?.pay,['intervention',2]);
 summerCast(di,used,small);rec('真实Actor：本日神圣干预确实耗尽',di.di,false);
 const sorc=selected('Sorcerer/Crimson Sorcery/CrookedMoon24',p=>p.known.has('Wish'));
 assert(sorc);const wish=fresh(sorc,['CrookedMoon24'],[]);wish.prepared=new Set(['Wish']);wish.slots[8]=1;
 const wp=summerPlan(wish,[unit(10)],0);rec('真实Actor：合法同书而非夏风本表的术士可以祈愿复制',wp?.pay,['wish',2]);
 summerCast(wish,wp,small);rec('真实Actor：复制归二环效果，并实际扣去第九环位',wish.slots[8],0);
 const outside=fresh(sorc,['OtherBook'],[]);outside.prepared=new Set(['Wish']);outside.slots[8]=1;
 rec('真实Actor：另一书架不能用祈愿绕开同书授权',summerReady(outside),false);
}
if(process.argv.includes('--write')){
 const q=x=>'"'+String(x).replaceAll('"','""')+'"';fs.writeFileSync(new URL('./book-extra-wind-checks.csv',import.meta.url),'\ufeff'+[['控制','结果','原文预期'],...records].map(r=>r.map(q).join(',')).join('\n')+'\n');
}
console.log(records.length+' Summer Winds controls passed');

