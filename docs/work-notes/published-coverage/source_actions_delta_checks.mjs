import assert from 'node:assert/strict';
import fs from 'node:fs';
import {Dice} from '../tier-adventure-days/trial/actors.mjs';
import {beforeAction,afterStrike,fieldAid,directSkill,saveAdjust,enemySaveFlags,afterEnemySave,paySourceCast,offerSourceCast} from './source_actions_delta.mjs';

const rows=[],samples=8192;
const clamp=(x,lo=0,hi=1)=>Math.max(lo,Math.min(hi,x));
function fixture(name,l,features){
  const pb=2+Math.floor((l-1)/4),m=Math.min(5,3+Math.floor(l/6));
  return {p:{cls:name,short:'',level:l,pb,stat:[m,m,3,m,m,3],prime:m,atts:1,dc:8+pb+m,hp:100,floor:{Investigation:1},mod:{Investigation:0},trained:new Set(),adv:{},mode:'',save:[0,0,0,0,0,0],publication:{rules:features.map(n=>({name:n,kind:'fixture',deltaOwner:name})),chassis:{},form:name,weapon:[]}},w:{spells:{}},used:new Set(),prepared:new Set(),tab:{},slots:[0,1],hp:100,bonus:true,react:true,spent:0,policy:0,special:{ownerTurns:1},temp:0,exhaust:0};
}
function day(a,seed=2432){
  const r=new Dice(seed);return {id:0,t:4,party:[a],rd:[r],r,combatReach:30,battleIds:[0]};
}
function target(hp,size){
  return {m:{name:'fixture',size:[size],type:'fiend',hp,ac:16,save:[2,0,0,0,2,0],mr:false,condition:[]},hp};
}
function damage(e,n,type){const old=e.hp;e.hp=Math.max(0,old-Math.floor(Math.max(0,n)));return old-e.hp;}
function record(key,level,caseId,baseline,effect,unit,n){
  rows.push([key,level,caseId,typeof baseline==='number'?baseline.toFixed(5):baseline,typeof effect==='number'?effect.toFixed(5):effect,unit,n]);
}
for(const l of [3,5,10,16,20]){
  const p=fixture('Fighter',l,['Brute Force',...(l>=15?['Devastating Critical']:[])]),d=day(p),ac=16,bonus=3+p.p.pb;
  const hits=1+(l>=5)+(l>=11)+(l>=20),baseDamage=[0,0],passed=[0,0],dc=16;
  for(let i=0;i<samples;i++){
    const roll=new Dice(38273+i*53),save=new Dice(414134+i*51),e=target(1000,'M');
    let b=0;
    for(let j=0;j<hits;j++){
      const face=roll.die(20);if(face===1||face!==20&&face+bonus<ac)continue;
      const crit=face===20,old=e.hp,val=roll.sum(crit?2:1,8)+3;damage(e,val,'piercing');b+=val;
      afterStrike(d,0,e,true,{previousHP:old,first:j===0,critical:crit,damageType:'piercing'},{damage});
    }
    baseDamage[0]+=b;baseDamage[1]+=1000-e.hp;
    const first=save.die(20)+2;passed[0]+=Number(first>=dc);
    if(l>=7){const s=fixture('Fighter',l,['Brutish Durability']);passed[1]+=Number(saveAdjust(day(s),0,4,dc,first,save)>=dc);}
  }
  record('Fighter/Brute (UA)/UAThreeSubclasses',l,'相同原始攻击掷骰面对AC16、每命中逐颗附伤，日外控制',baseDamage[0]/samples,baseDamage[1]/samples,'HP/轮',samples);
  if(l>=7)record('Fighter/Brute (UA)/UAThreeSubclasses',l,'DC16、原豁免+2；威武耐性无须动作',100*passed[0]/samples,100*passed[1]/samples,'成功率%',samples);
}
{
  for(const [hp,size,blocked,want] of [[100,'L',false,true],[101,'H',false,false],[99,'M',false,false],[100,'G',true,false]]){
    const a=fixture('Ranger',15,['Finish the Hunt']),d=day(a),e=target(hp,size);e.invisible=blocked;
    const used=beforeAction(d,0,[e],false,{},{damage}),killed=e.hp===0;assert.equal(killed,want);
    record('Ranger/Big Game Hunter/PartneredDDDoD',15,'收猎，起始HP='+hp+'，体型='+size+'，遮挡='+blocked,0,killed?1:0,'本次动作击杀(0/1)',1);
    if(want){e.hp=100;assert.equal(beforeAction(d,0,[e],false,{},{damage}),false);}
  }
}
{
  const p=fixture('Monk',11,['Aid Not Given']);let hp=0;
  for(let i=0;i<samples;i++){
    p.bonus=true;const d=new Dice(1462+i*7),o=fieldAid(p,5,100,true,true,d);hp+=o.run();
    assert.equal(fieldAid(p,5,100,true,true,d),null);
  }
  record('Monk/Warrior of Regret/GrimHollowPG24',11,'相邻伤者、附赠动作、单轮确切治疗；场后可逐轮继续',0,hp/samples,'HP/次',samples);
  p.bonus=true;assert.equal(fieldAid(p,6,100,true,true,new Dice(27)),null);
}
{
  const a=fixture('Rogue',13,['Beyond Coincidence']),p=day(a),skill='Investigation',dc=17;let normal=0,special=0;
  for(let i=0;i<samples;i++){
    p.rd[0]=new Dice(452+i*31);normal+=Number(p.rd[0].test(dc,0));
    p.rd[0]=new Dice(452+i*31);a.special.pubUsed={};special+=Number(directSkill(p,[0],0,skill,dc,{}));
  }
  record('Rogue/Fortune Rogue/ObojimaTalesYatamon',13,'以魅力+3和专精替代未熟练0加值调查DC17；预先决定且不接受外加修正',100*normal/samples,100*special/samples,'成功率%',samples);
}
{
  const a=fixture('Cleric',17,['Bend Reality','Gestalt Anchor','Psychic Feedback']),ally=fixture('Fighter',17,[]),d=day(a);
  ally.p.save[4]=-1;d.party.push(ally);d.battleIds.push(1);d.geometry={distance(){return 5;}};
  record('Cleric/Mind Domain/ExploringEberron24',17,'邻近同伴智慧豁免原始总13，对DC18替换成20再加实际修正',13,saveAdjust(d,1,4,18,13,d.r),'掷骰总数',1);
  const i=saveAdjust(d,1,4,22,13,d.r);assert.equal(i,15);
  a.channel=1;a.react=true;const e=target(60,'M');e.m.save[4]=0;const zero={die(){return 1;}};
  assert.equal(afterEnemySave(d,e,4,14,true,zero,{distance:30}),false);assert.equal(a.channel,0);
  assert.equal(afterEnemySave(d,e,4,14,true,zero,{distance:30}),true);
}
{
  const a=fixture('Cleric',17,['Eclipse of Ill Omen']),d=day(a),e=target(100,'L');a.channel=1;a.con='';
  beforeAction(d,0,[e],false,{},{});assert.equal(a.bonus,false);assert.equal(enemySaveFlags(d,e,0,2,{distance:60}).disadvantage,true);
  assert.equal(enemySaveFlags(d,e,0,2,{distance:61}).disadvantage,false);a.con='';assert.equal(enemySaveFlags(d,e,0,2,{}).disadvantage,false);
  record('Cleric/Moon Domain/TalDoreiCampaignSettingReborn',17,'DC18对方+5，60尺月蚀已开、目标未获豁免、专注存续',60,84,'目标失豁率%',0);
}
{
  const a=fixture('Artificer',9,['Arcane Prototype']);a.p.publication.prototypes=[['Revivify',3],['Web',2]];
  a.w.spells.Revivify={level:3,time:{unit:'action'},material:{cost:30000,consume:true}};
  const pay=offerSourceCast(a,'Revivify');assert.deepEqual(pay,['deltaPrototype',3,'Revivify']);paySourceCast(a,'Revivify',pay);
  assert.equal(offerSourceCast(a,'Revivify'),null);record('Artificer/Maverick/ExploringEberron24',9,'已在长休锁定三环复活原型，未备材料；同一件物品的可用次数',0,1,'次数',1);
}
if(process.argv.includes('--write')){
  const enc=x=>'"'+String(x).replaceAll('"','""')+'"';
  fs.writeFileSync(new URL('./source-effects-delta-controls.csv',import.meta.url),'\ufeff'+[['身份','级','对照条件','底盘','加入差量','单位','抽样数(0=精算)'],...rows].map(row=>row.map(enc).join(',')).join('\n')+'\n');
}
console.log(rows.length+' paired source-delta controls passed');

