// Only the signed 2E controller can enter here. Mode, program, start,
 // random streams and party are all bound before we open the first door.
const {settleCourt}=await load('doomvault_approach_policy');
const lateFields=new Set(['aid','bed','searchAfter']);
const groupId=t=>JSON.stringify([actual,t.modes,Object.entries(t.q).filter(([k])=>!lateFields.has(k))]);
const batch=JSON.parse(raw);
assert(batch.length&&batch.every(t=>t.resume&&t.modes.length===1&&groupId(t)===groupId(batch[0])),'unequal opening');
const mode=batch[0].modes[0];
const paid=performance.now();
meter=null;
delta.begin(mode,batch[0].q.seed);
const checked=new Proxy(batch[0].q,{get(o,k){assert(!lateFields.has(k),'early condition '+String(k));return o[k];}});
const link=trial(checked,null,true);
assert(link.hold&&link.branch.at(-1)?.stage==='after patrol','not the agreed cut');
const first=performance.now();
const events=link.day.session.totals().events;
const save=recovery.save();
const done=performance.now();
const prefixHash=hash(link.day.session.audit());
const costs=[];
for(const test of batch){
 const start=performance.now();
 save.rewind();
 link.restart();
 assert.equal(link.day.session.totals().events,events);
 if(process.env.SIGHT_CHECK==='yes')assert.equal(hash(link.day.session.audit()),prefixHash);
 const ready=performance.now();
 const record=trial(test.q,link,false);
 assert(!record.unbound,'new world required');
 const journal=delta.close();
 const after=performance.now();
 send(test.folder+'/'+mode+'.gz',{q:test.q,record,journal,changed:null});
 const out=performance.now();
 costs.push([ready-start,after-ready,out-after]);
}
console.log(JSON.stringify({queries:{court:1,issued:batch.length,before:events,prefixMS:first-paid,saveMS:done-first,nodes:save.nodes},prefixHash,costs}));
console.log(JSON.stringify({queries:(await load('terrain')).totals()}));
console.log(JSON.stringify({queries:principal.stats()}));
