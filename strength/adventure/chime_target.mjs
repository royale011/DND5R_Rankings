import {gzipSync} from 'node:zlib';
import {expedition} from './dismantle_policy.mjs';
import {summarize} from './chime_base.mjs';

for (const q of JSON.parse(process.argv[2])){
  const r=expedition(q);
  const b=summarize(q,r);
  b.ops=r.report.notes.filter(v=>v.kind==='challenged');
  b.rx=r.report.notes.filter(v=>['fell-rebuke','dread-counterspell'].includes(v.kind))
    .map(v=>[v.kind,v.id,v.round,v.turn,v.reactions]);
  b.rolls=r.report.tape;
  console.log(JSON.stringify(gzipSync(JSON.stringify(b)).toString('base64')));
}
