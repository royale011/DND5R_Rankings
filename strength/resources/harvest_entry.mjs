// Exercise the same source projection and constructor as the scenario worker.
import fs from 'node:fs';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
const engine=process.argv[2],imp=n=>import(pathToFileURL(path.resolve(engine,n)));
const {bindShelves}=await imp('published-coverage/spell_permissions.mjs');
const {prepareProfiles,Actor}=await imp('tier-adventure-days/trial/actors.mjs');
const {summerReady}=await imp('published-coverage/book-extra-wind.mjs');
const q=JSON.parse(fs.readFileSync(0,'utf8')),spell='Summer Winds',scc='Silvery Barbs';
const world={...q.world,sccBarbsMode:q.mode,window:[0],publishedSetting:'',clericSet:new Set(q.world.clericList)};
const rows=q.profiles;
const scopes=Object.fromEntries(Object.entries(q.identities).map(([role,k])=>[role,world.publishedTables?.[k]]));
bindShelves({profiles:rows,families:q.families},{...world,publishedTables:scopes});
const actors=prepareProfiles(rows,world);
const answer=[];
for(let window=0;window<4;window++)for(let stock=0;stock<4;stock++){
 const t={window,stock,known:0,releasable:0,cold_prepared:0,can_pay_slot:0,scc:0,has_book:0};
 for(const [ids,weight]of q.families.candidate[window][stock])for(const i of ids){
   const p=actors[i],a=new Actor(p,world,0,0,0),m=weight/ids.length; // no extra rest or task-specific replacement
   if(p.known.has(spell))t.known+=m;if(p.releasable.has(spell))t.releasable+=m;
   if(a.prepared.has(spell))t.cold_prepared+=m;
   if(summerReady(a)&&a.can(spell,2)?.[0]==='slot')t.can_pay_slot+=m;
   if(p.known.has(scc))t.scc+=m;
   if(p.shortBook.includes(spell)&&p.longBook.includes(spell))t.has_book+=m;
 }
 answer.push(t);
}
console.log(JSON.stringify(answer));
