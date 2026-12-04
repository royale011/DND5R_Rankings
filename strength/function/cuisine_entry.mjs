import fs from 'node:fs';
import {pathToFileURL} from 'node:url';
import path from 'node:path';
const q=JSON.parse(fs.readFileSync(0,'utf8')),url=n=>pathToFileURL(path.resolve(process.argv[2],n)).href;
const {prepareProfiles}=await import(url('tier-adventure-days/trial/actors.mjs'));
const {bindShelves}=await import(url('published-coverage/spell_permissions.mjs'));
const world={...q.world,sccBarbsMode:q.mode};
world.clericSet=new Set(world.clericList);
world.publishedTables=Object.fromEntries(Object.entries(q.identities).map(([k,s])=>[k,world.publishedTables?.[s]]));
const data={profiles:q.profiles,families:q.families};
bindShelves(data,world);
const actors=prepareProfiles(data.profiles,world);
const result={};
for(const [name,positions] of Object.entries(data.families)){
  const cells=[];
  for(let win=0;win<4;win++)for(let stock=0;stock<4;stock++){
    let branch=0,eligible=0,retained=0,barbs=0;
    const partial={};
    for(const [ids,p] of positions[win][stock]){
      for(const i of ids){const a=actors[i],f=a.publication?.helianaFunded,frac=p/ids.length;
        if(a.known.has('Silvery Barbs'))barbs+=frac;
        if(f?.style!=='Patissier')continue;
        branch+=frac;const priced=f.extra_spells??[];if(!priced.length)continue;eligible+=frac;
        if(priced.every(s=>a.known.has(s)&&!a.releasable.has(s)))retained+=frac;
        for(const s of priced){const n=partial[s]??=[0,0];n[0]+=frac;if(a.known.has(s)&&!a.releasable.has(s))n[1]+=frac;}
      }
    }
    cells.push({win,stock,branch,eligible,retained,barbs,spells:partial});
  } result[name]=cells;
}
process.stdout.write(JSON.stringify(result));
