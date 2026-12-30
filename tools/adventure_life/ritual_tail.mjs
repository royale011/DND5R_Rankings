// Reopen only an unfinished time window with identical choices, roster and dice.
import { strict as assert } from "node:assert";
import { readFileSync, writeFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
import { resolve } from "node:path";
import { gunzipSync } from "node:zlib";
import { createHash } from "node:crypto";

const root = process.env.PHASE;
const read = file => JSON.parse(readFileSync(resolve(root, file)));
const address=read("check-f/made.json").chapter;
const dir=resolve(root,"check-f",address);
const manifest=JSON.parse(readFileSync(resolve(dir,"manifest.json")));
const hash=b=>createHash('sha256').update(b).digest('hex');
assert.equal(hash(readFileSync(resolve(dir,"manifest.json"))),address);
for(const [name,stamp]of Object.entries(manifest))assert.equal(hash(readFileSync(resolve(dir,name))),stamp);
const { expedition }=await import(pathToFileURL(resolve(dir,"adventure/dismantle_policy.mjs")));
const { summarize }=await import(pathToFileURL(resolve(dir,"adventure/chime_base.mjs")));
const cases=read('bell/cases.json');
const focus=[];
for(let n=0;n<cases.length;n++){
 const pack=JSON.parse(gunzipSync(readFileSync(resolve(root,"chapter-window",n+".gz"))));
 for(const {report,id}of pack){
   if(report.stop!=="round-budget")continue;
   const q=report.q;
   assert.equal(q.seed,cases[n].seed);assert.equal(q.maxRounds,24);
   const r=expedition(q);
   assert.deepEqual(summarize(q,r),report);
   const longer={...q,maxRounds:96},v=expedition(longer),out=summarize(longer,v);
   const notes=r.report.notes;
   const a=notes.filter(x=>x.at<report.at);
   assert.deepEqual(v.report.notes.slice(0,a.length),a);
   assert.deepEqual(out.pay.slice(0,report.pay.length),report.pay);
   function snap(y){
     const doc=y.report;
     const e=doc.notes;
     return {clock:doc.at,won:doc.won,reason:doc.stopped,damage:e.filter(x=>x.kind==='damage-to-Vecna').length,
       npc:e.filter(x=>x.kind==='defender-start').length,
       party:Object.entries(doc.party).map(([id,w])=>[id,w.hp,w.dead]),
       entered:e.filter(x=>x.kind==='A2-ruby-used').map(x=>x.id),
       spell:e.filter(x=>x.kind==='counterspell-resolution').length,
       grounds:e.filter(x=>x.kind==='picked-item').length,stamp:hash(JSON.stringify(e))};
   }
   const result={n,id,earlier:snap(r),later:snap(v),confirmedPrefix:a.length};
   focus.push(result);console.log(JSON.stringify(result));
 }
}
assert.equal(focus.length,1);
writeFileSync(resolve(root,"tail-result.json"),JSON.stringify({address,focus,eligible:false}));
