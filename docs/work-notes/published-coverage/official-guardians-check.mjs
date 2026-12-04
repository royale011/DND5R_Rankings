/* The ordinary combat entry, including repeated calls in one turn. */
import assert from 'node:assert/strict';
import fs from 'node:fs';import path from 'node:path';import zlib from 'node:zlib';import {fileURLToPath} from 'node:url';
import {prepareProfiles} from '../tier-adventure-days/trial/actors.mjs';
import {Day} from '../tier-adventure-days/trial/actions.mjs';
import {offense,enemy,object,readyCombat} from '../tier-adventure-days/trial/combat.mjs';
const folder=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'../../../tmp/published-coverage/official');
const read=n=>JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(folder,n))));
const w=read('world.json.gz');w.clericSet=new Set(w.clericList);w.window=[0];
const raw=read('level-7.json.gz').profiles.find(p=>p.cls==='Cleric'&&!p.short);
function sample(known){
  const pp=prepareProfiles([{...raw,known,free:[],flex:[],longBook:[],shortBook:[],readyDI:false,greater:false,arcanum:[],ritual:[]}],w);
  pp.forEach(readyCombat);
  const day=new Day(w,[pp[0],pp[0],pp[0],pp[0]],7,0,0,'center',687011);
  const count={pulse:0,nova:0};
  day.rd[0]={die:()=>4,sum:(n,s)=>{if(n===3&&s===8)count.pulse++;if(n===5&&s===6)count.nova++;return 3*n;},test:()=>false};
  day.r.test=()=>false;
  const guard=day.party[0];guard.round();
  for(const a of day.party)a.hp=1;
  const opponents=[enemy(day,'Orc',{hp:100}),enemy(day,'Orc',{hp:100})];
  return {day,guard,opponents,count};
}
const a=sample(['Spirit Guardians','Holy Nova']);
a.guard.con='Spirit Guardians';a.guard.spiritRank=3;
offense(a.day,0,a.opponents,true);
assert.equal(a.count.pulse,1);assert.equal(a.count.nova,1);assert.equal(a.guard.con,'Spirit Guardians');
offense(a.day,0,a.opponents,true);assert.equal(a.count.pulse,1);
a.guard.round();offense(a.day,0,a.opponents,true);assert.equal(a.count.pulse,2);
const b=sample(['Spirit Guardians']);offense(b.day,0,b.opponents,true);
assert.equal(b.count.pulse,1);assert.equal(b.guard.con,'Spirit Guardians');
offense(b.day,0,b.opponents,true);assert.equal(b.count.pulse,1);
b.guard.round();offense(b.day,0,[object(b.day,50,15)],true);assert.equal(b.count.pulse,1);
offense(b.day,0,b.opponents,false);assert.equal(b.count.pulse,1);
console.log('实入口验证通过：已部署卫士与新星同回合、首次入场一次、重复调用不重复同目标、远距和物件不触发。');
