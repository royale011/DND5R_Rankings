import fs from 'node:fs';
import assert from 'node:assert/strict';
import path from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {gunzipSync} from 'node:zlib';
const work=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'../../../tmp/published-coverage/parity-residual/final');
const f=await import(pathToFileURL(path.join(work,'engine/published-coverage/residual_mobility.mjs')).href);
const reports=[],test=(name,v,expected)=>{assert.deepEqual(v,expected,name);reports.push([name,v,expected]);};
const person=(cls,l)=>({p:{cls,level:l,speed:30,publication:{form:'',chassis:{risk:[4,8]}}},hp:10,special:{pubUsed:{}},bonus:true,spent:0});
for(const cls of ['Gunslinger','Expert Sidekick']){
 for(const lv of [6,7,18]){
    const a=person(cls,lv);test(cls+' '+lv+'级敏捷成功',f.dexHalf(a,true,19,'dex'),lv>=7?0:9);
    test(cls+' '+lv+'级敏捷失败',f.dexHalf(a,false,19,'dex'),lv>=7?9:19);
    test(cls+' '+lv+'级体质成功',f.dexHalf(a,true,19,'con'),9);a.incapacitated=true;
    test(cls+' '+lv+'级失能',f.dexHalf(a,true,19,'dex'),9);
 }
}
const testBody=()=>({...person('Psion',3),p:{...person('Psion',3).p,publication:{form:'Psi Warper'}}});
const a=testBody(),origin={x:0,y:0,z:0};
const ally={size:'M',x:0,y:0,z:0,willing:true,visible:true,voluntarilyFails:true};
const land={x:30,y:0,z:0,empty:true,visible:true};
for(const [name,target,space,ctx] of [
 ['超出30尺',[{x:31}],[],{}],['巨型乘员',[{size:'H'}],[],{}],['目标不愿失败',[{voluntarilyFails:false}],[],{}],
 ['无法看见乘员',[{visible:false}],[],{}],['落点不可见',[],[{visible:false}],{}],['高一层的落点',[],[{z:5}],{}],
 ['落点占据',[],[{empty:false}],{}],['禁传送',[],[],{teleportBlocked:true}]
 ])test(name,f.warp(testBody(),Object.assign({},ally,...target),Object.assign({},land,...space),origin,ctx),false);
test('30尺立足点，一名自愿者水平转移',f.warp(a,ally,land,origin),true);
test('实际落点与附赠', [ally.x,a.bonus],[30,false]);
test('同一附赠不能再转第二名',f.warp(a,{...ally},land,origin),false);
test('从可见高处移至与施者齐平的空位',f.warp(testBody(),{...ally,x:0,z:10},land,origin),true);
test('本人不能取代乘员',f.warp(a,a,land,origin),false);
test('三人小组只记一人',f.field(testBody(),1,50,0,{passedAccess:true}),1/3);
test('没有合法呼吸，保持0',f.field(testBody(),2,75,0,{passedAccess:false}),0);
test('80尺以上水准仍保留常规更优手段',f.field(testBody(),3,95,1,{passedAccess:true}),1);
const gun=person('Gunslinger',2);
test('只需普通移动与疾走时不花Risk',f.paidDodgeRoll(gun,55,1),false);
test('2级要用普通附赠，才额外冲滚15尺',f.paidDodgeRoll(gun,75,1),true);
test('真实附赠竞争、一次Risk', [gun.bonus,gun.special.pubUsed.risk],[false,1]);
test('尚无专用附赠，不能在同一回合重做',f.paidDodgeRoll(gun,75,1),false);
const raw=JSON.parse(gunzipSync(fs.readFileSync(path.join(work,'inputs/production/level-7.json.gz'))));
test('两种7级真实印本身份在同档同题',
 ['base:Gunslinger/ValdaGunslinger','base:Expert Sidekick/TCE'].every(k=>Object.hasOwn(raw.families,k)),true);
fs.writeFileSync(path.join(work,'rule-controls.json'),JSON.stringify(reports));console.log(reports.length,'officially gated movement and half-damage checks');
