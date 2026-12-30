// Replay to the last H6 choice. Count actual turn payments separately for
// the road and den. Never ask for an extra action to improve the sign.
import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
import {createHash} from 'node:crypto';
const [folder,requests]=process.argv.slice(2);
const fetchPart=key=>import(pathToFileURL(resolve(folder,'adventure',key+'.mjs')));
const {openAmbush,playAmbush}=await fetchPart('ambush');
const {during}=await fetchPart('field_picker');
const digest=v=>createHash('sha256').update(JSON.stringify(v)).digest('hex');
for(const q of JSON.parse(requests)){
  const {result}=during(q.seed,'1A',()=>{
    const t=openAmbush({...q,policy:'parley',returnMode:'adaptive',deal:{...q,guard:'day',fall:true,equip:true,resources:true}});
    const x=playAmbush(t,{finish:false,returnGuide:true}),a=t.session.audit();
    assert.deepEqual(x.coverage.executionFaults,[]);
    const action=e=>e.detail?.action;
    const begin=a.findIndex(e=>action(e)==='encounter-start'&&e.detail.room==='h6');
    const first=a.findIndex(e=>e.adapterId==='self-mage-armor');
    const receipt=a.filter(e=>e.type==='native-step');
    const spell=(ev,name)=>ev.filter(e=>e.type==='native-step').flatMap(e=>e.payments.filter(p=>p.actorId==='wizard'&&p.spell===name).map(p=>[e.at,p.rank]));
    const tail=begin<0?[]:a.slice(begin);
    const parts=begin<0?a:a.slice(0,begin);
    const count=spell(tail,'Magic Missile');
    const attacks=tail.filter(e=>action(e)==='Magic Missile'&&e.actorId==='wizard');
    assert.equal(attacks.length,count.length);
    return {q,before:digest(parts.filter(e=>e.type==='native-step'&&(begin<0||e.at<a[begin].at)).map(e=>[e.at,e.payments.map(p=>[p.spell,p.rank,p.actorId]),e.after.wizard.state.hp,e.after.wizard.state.slots])),
      entered:begin>=0,opened:tail[0]?.at??null,armor:first<0?null:a[first].at,
      missiles:count,slot:tail[0]?.after?.wizard.state.slots??null,road:spell(parts,'Magic Missile'),
      shield:spell(tail,'Shield'),actions:tail.filter(e=>e.actorId==='wizard'&&e.type==='completion').map(e=>[e.at,action(e)]),
      strikes:attacks.map(e=>[e.at,e.detail.target,e.detail.damage.hpBefore,e.detail.darts,e.detail.damage.hpAfter]),
      kills:attacks.filter(e=>e.detail.damage?.hpAfter===0).length,
      out:t.referee.registry.signs().seenLosses,warning:tail.find(e=>action(e)==='Threaten hostage')?.at??null,
      answer:tail.find(e=>action(e)==='parley-unbound')?.at??null,latest:receipt.at(-1).at};
  });
  console.log(JSON.stringify(result));
}
