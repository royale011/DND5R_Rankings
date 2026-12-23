import test from 'node:test';
import assert from 'node:assert/strict';
import {conversation,doctrine} from '../strength/adventure/road_camp.mjs';
import {exposure} from '../strength/adventure/road_time.mjs';
import {response} from '../strength/adventure/road_meet.mjs';
import {execFileSync} from 'node:child_process';
import {mkdtempSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {pathToFileURL} from 'node:url';

const unit=(id,x,y,size='M')=>({id,xy:[x,y,0],size,height:size==='M'?6:18,width:size==='M'?5:15,area:'camp',actor:{hp:10}});
test('The answer goes only to those present. No route is part of that answer.',()=>{
 const team=[unit('cleric',0,5),unit('warlock',0,4),unit('rogue',100,0)];
 const npc=unit('guide',0,0);
 const s={map:false,asked:true,familiar:true,sameLanguage:true};
 const go=(p,m=npc)=>conversation(p,team,m,()=>true);
 const a=go(s);
 assert.deepEqual(a.recipients.map(m=>m.source),['guide','guide',null]);
 for(const prop of ['asked','sameLanguage','familiar'])assert.ok(go({...s,[prop]:false}).recipients.every(m=>!m.source));
 assert.ok(!go(s,null).reply);
 assert.ok(!go(s,{...npc,sleep:true}).reply);
 assert.ok(!conversation(s,team,npc,()=>false).reply);
 assert.ok(go({...s,asked:false,map:true}).recipients.every(m=>m.source==='map'));
});
test('Reassignment cannot consult a future sortie or someone else’s report',()=>{
 const observation={id:'rogue',at:4530,own:{able:true},knowledge:{haltedForces:['force1']},foes:[]};
 assert.equal(doctrine('rotate',true,observation),true);
 assert.equal(doctrine('rotate',false,observation),false);
 assert.equal(doctrine('rotate',true,{...observation,foes:[{visible:true,aliveObserved:true}]}),false);
 assert.equal(doctrine('rotate',true,{...observation,knowledge:{haltedForces:[]}}),false);
 const casualty={id:'wizard',visible:false,dead:true};
 const attempt=w=>response({...observation,allies:[w],spells:['Mage Hand']});
 assert.equal(attempt(casualty),'check');
 assert.equal(attempt({...casualty,visible:true,dead:false,down:true}),'aid');
 assert.equal(attempt({...casualty,visible:true}),'succeed');
});
test('Time accrues per occupied level, with no hourly reset on exit or penalty for extra visitors',()=>{
 const c=exposure(),hits=[];
 const step=(at,zones)=>c.tick(at,zones,(...v)=>hits.push(v));
 step(0,[]);step(10790,[]);step(10800,['upper','upper']);
 step(14389,['upper','lower']);step(18000,[]);
 assert.deepEqual(c.read(),{upper:3599,lower:3589});assert.deepEqual(hits,[]);
 step(18001,['upper']);step(18001,['upper']);step(18012,['lower']);
 assert.deepEqual(hits,[['upper',1],['lower',1]]);
 assert.throws(()=>step(12000,[]));
});
test('Footing changes sight without moving the body or reducing terrain costs',async t=>{
 // The previous edition intentionally retains the historical cover calculation.
 const work=mkdtempSync(join(tmpdir(),'steading-cover-'));
 t.after(()=>rmSync(work,{recursive:true,force:true}));
 const program=execFileSync(process.platform==='win32'?'python':'python3',['-B','-c',`
import sys
from pathlib import Path
from strength.adventure.road_report import programs
folder=Path(sys.argv[1])
print(folder/'units'/programs(folder)['rim']/'adventure')
`,work],{cwd:new URL('../',import.meta.url),encoding:'utf8',env:{...process.env,DND5R_SOURCE_ONLY_ROSTER:'1'}}).trim();
 const {creatureCover}=await import(pathToFileURL(join(program,'steading_geometry.mjs')));
 const {surface,stopBefore}=await import(pathToFileURL(join(program,'road_ground.mjs')));
 const c=unit('cleric',600,-25),w=unit('wizard',568.5007482484189,-29.166931198935956);
 const g=unit('giant',570,-29.811244945572017,'H');g.actor={dead:true,prone:true,hp:0};
 w.actor.prone=true;
 const all=[c,g,w],view=()=>creatureCover(c,w,all);
 const board=all.map(a=>a.xy.slice());
 assert.ok(view().total);
 surface(w,all,'surface',[],9724);
 assert.equal(w.surface,1);assert.ok(!view().total);
 assert.deepEqual(all.map(a=>a.xy),board);
 const k=unit('cleric',574.5,-30);
 assert.ok(stopBefore(k,[555,-30,0],[574,-30,0],[g],99,[],10));
 assert.ok(!stopBefore(k,[555,-30,0],[574,-30,0],[g],99,[],30));
 assert.ok(!stopBefore(k,[555,-30,0],[574,-30,0],[],99,[],10));
});
