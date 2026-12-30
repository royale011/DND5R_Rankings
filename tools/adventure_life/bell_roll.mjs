import {expedition} from './dismantle_policy.mjs';
import {summarize} from './chime_base.mjs';
import {readFileSync,writeFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {gzipSync} from 'node:zlib';
const [entry,dest,from,until,policy,version,hand]=process.argv.slice(2);
const ruler=policy.endsWith('-alt')?'alternating':'square';
const decisions=JSON.parse(readFileSync(entry));
const seats=JSON.parse(readFileSync(new URL('./visit.json',import.meta.url)));
const all=[...Object.keys(seats.hand),'Ref:20:0:0:0:0'];
for(let j=Number(from);j<Number(until);j++){
 const rows=[];
 for(const seatPick of (hand?[hand]:all)){
   for(const behind of (seatPick.startsWith('Ref:')?[0]:[0,1])){
    const request={...decisions[j],seatPick,behind,edition:version??'updated',ruler,contactPlan:policy.replace(/-alt$/,'')};
    try{
     const r=expedition(request);
     const report=summarize(request,r);
     const outcome=r.report;
     if(outcome.rankEligible||outcome.contract.executionFaults.length)throw Error('fault');
     const seen=outcome.notes.filter(n=>['unreality-ejected','expended','touched','crowd-persuasion','chime-resolution','foresight-paid','neverember-pattern-save','outer-short-rest','balcony-conclusion','field-care','denied-care','long-cooldown','personal-short-rest','companion-touch','counterspell-resolution','injury','death-save','afterthought-ongoing','observed-no-recovery','wound-cleared','afterthought','dread-counterspell'].includes(n.kind));
     rows.push({id:seats.hand[seatPick]??'Ref',report,seen,roster:outcome.roster,tags:outcome.tags,window:outcome.windowResult,final:outcome.party,terms:outcome.contract.parts,afterSpell:outcome.tape?.length??0});
    }catch(e){console.error(j,request,e.stack);throw e;}
   }
 }
 writeFileSync(resolve(dest,j+'.gz'),gzipSync(JSON.stringify(rows),{level:1}),{flag:'wx'});
 if(j%5===0)console.log(j,rows.length,rows.filter(x=>x.report.won).length);
}
