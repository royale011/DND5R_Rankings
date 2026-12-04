import fs from 'node:fs';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
const {barbsProfile}=await import(pathToFileURL(path.resolve(process.argv[2],'tier-adventure-days/trial/barbs-profiles.mjs')));
const rows=JSON.parse(fs.readFileSync(0,'utf8')),errs=[],paid=[];
const fs0=['known','releasable','ritual','longBook','shortBook','flex','free','mastery','arcanum'];
const sorted=x=>JSON.stringify(Array.from(new Set(x||[])).sort());
for(const [id,variant,level,base] of rows){
 if(base.known.includes('Silvery Barbs'))paid.push([id,variant,level]);
 for(const mode of ['on','off']){
   const x=barbsProfile(base,mode),y=barbsProfile(x,mode);
   if(fs0.some(k=>sorted(x[k])!==sorted(y[k]))||sorted(x.publication?.innateKnown)!==sorted(y.publication?.innateKnown))errs.push([id,variant,level,mode]);
 }
}
console.log(JSON.stringify({source_cards:rows.length,actually_carried_scc:paid,interactions:errs}));
