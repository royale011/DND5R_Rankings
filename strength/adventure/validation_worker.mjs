import {readFileSync,writeFileSync} from 'node:fs';
import {resolve,sep} from 'node:path';
import {pathToFileURL} from 'node:url';
import {createHash} from 'node:crypto';
const req=JSON.parse(readFileSync(process.argv[2],'utf8'));
const entry=resolve(req.bundle,req.entry);
if(!entry.startsWith(resolve(req.bundle)+sep))throw new Error('entry outside frozen bundle');
const manifest=readFileSync(resolve(req.bundle,'manifest.json'));
if(createHash('sha256').update(manifest).digest('hex')!==req.bundle_sha256)throw new Error('changed experiment manifest');
for(const [name,hash] of Object.entries(JSON.parse(manifest))){
  const path=resolve(req.bundle,name);
  if(!path.startsWith(resolve(req.bundle)+sep)||createHash('sha256').update(readFileSync(path)).digest('hex')!==hash)
    throw new Error('changed experiment source: '+name);
}
const program=await import(pathToFileURL(entry));
if(typeof program.run!=='function'||typeof program.summarizeRun!=='function')throw new Error('entry lacks run/summary contract');
const result=await program.run(req.parameters),summary=program.summarizeRun(result),raw=JSON.stringify(result);
writeFileSync(req.output+'.raw.json',raw);
writeFileSync(req.output+'.summary.json',JSON.stringify({case_id:req.case_id,bundle_sha256:req.bundle_sha256,
  parameters:req.parameters,raw_sha256:createHash('sha256').update(raw).digest('hex'),...summary}));
process.stdout.write(JSON.stringify({case_id:req.case_id,status:summary.status})+'\n');
