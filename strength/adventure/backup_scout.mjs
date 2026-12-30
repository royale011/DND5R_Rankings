// Query after returning with B6. This branch ends with the newly paid
// action. The separate path audit cannot give the character any loot.
import assert from 'node:assert/strict';
import {isDeepStrictEqual as equal} from 'node:util';

const bard='warlock', guide='rogue';
const source='project:observed-B6-route';
export function alternative(h) {
  const {at,able,clock,operation,member,channelFree}=h;
  let told=null,cast=null;
  const together=()=>[bard,guide].every(id=>at(id)==='cove'&&able(id))&&h.holder('B6-gem')===guide;
  const explain=operation('show-approach',source,{
    propose:o=>!told&&o.actorId===guide&&together()?[{to:bard}]:[],
    precheck(o,d){
      assert.ok(!told&&o.actorId===guide&&together()&&d.to===bard);
      return {channel:'exclusive',duration:6,payment:null};
    },
    resolve:()=>({ok:together(),apply:together()}),
    apply(ctx){told={who:guide,to:bard,at:clock(),id:ctx.actionId};}
  });
  function offers(o){
    if(!told||cast||o.actorId!==bard||!together()||!h.leaseFor(bard)||!channelFree(bard,'main'))return [];
    const m=member(bard),a=m.actor;
    if(a.con||a.temp)return [];
    return m.sourceInventory.flatMap(g=>{
      const spell=g.resource;
      if(!['Polymorph','Invisibility'].includes(spell)||!g.families?.includes('slot')||!a.prepared.has(spell))return [];
      const claim={spell,grantId:g.grantId,route:'slot'};
      return m.io.enumerate({actorId:bard,claim},m.io.snapshot()).filter(x=>x.cost.duration===6&&
          x.cost.channel==='main'&&x.cost.rank===(spell==='Polymorph'?4:2)).map(x=>({
            target:bard,claim:{...claim,rank:x.cost.rank},
            form:spell==='Polymorph'?'Owl':null
          }));
    });
  }
  const prepare=operation('prepare-reconnaissance',source,{
    propose:offers,
    precheck(o,d){
      assert.ok(offers(o).some(q=>equal(d.claim,q.claim)&&d.target===bard&&q.form===d.form));
      return {channel:'main',duration:0,occupancy:0,turn:h.leaseFor(bard).token,
        payment:{timing:'start',claim:d.claim}};
    },
    resolve(ctx) {
      assert.ok(ctx.paid&&together()&&member(bard).actor.con===ctx.attempt.claim.spell);
      return {ok:true,apply:true};
    },
    apply(ctx){
      h.hidden.delete(bard);
      const a=member(bard).actor;
      if(ctx.attempt.form==='Owl')a.temp=1;
      cast={at:clock(),id:ctx.actionId,spell:ctx.attempt.claim.spell,form:ctx.attempt.form,until:clock()+3600};
    }
  });
  return {adapters:[explain,prepare],read:()=>structuredClone({told,cast})};
}

export function spend(s,spell){
  const pick=(id,name)=>s.view(id).attempts.find(v=>v.adapterId===name);
  const say=pick(guide,'show-approach');
  if(!say)return;
  s.execute(guide,say);
  s.sceneTurn(bard,v=>v.attempts.find(d=>d.adapterId==='prepare-reconnaissance'&&d.claim.spell===spell));
}
